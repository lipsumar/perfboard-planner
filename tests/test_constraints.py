"""Placement constraints: file format, validation (conflicts found early), planning around
pinned parts, soft region constraints, the checker's verdict, size-limit interplay, CLI."""
import json
from pathlib import Path

import pytest

from perfboard.checker import check
from perfboard.cli import main
from perfboard.constraints import (ConstraintError, Constraints, apply_to_specs, load_constraints,
                                   parse_constraints, parse_hole, report_items, validate)
from perfboard.infer import HeuristicInferrer, resolve_parts
from perfboard.netlist import load_netlist
from perfboard.planner import plan

EX = Path(__file__).resolve().parent.parent / "examples"
QUICK = dict(seeds=3, steps=10, effort=1)


def _load(name):
    nl = load_netlist(EX / f"{name}.net")
    specs, _ = resolve_parts(nl, EX / f"{name}.parts.json", HeuristicInferrer())
    return nl, specs


def C(parts):
    return parse_constraints({"parts": parts})


# ------------------------------------------------------------------ format

def test_parse_full_entry_and_hole_names():
    c = C({"U1": {"at": "F4", "rot": 90}, "R1": {"at": [2, 3], "span": 3},
           "J1": {"edge": "left", "within": 0, "note": "input"},
           "C1": {"region": [0, 0, 5, 4]}, "C2": {"near": "U1", "distance": 2},
           "R2": {"mount": "upright"}})
    assert parse_hole("F4") == (5, 3) and parse_hole("AA1") == (26, 0)
    assert c.parts["U1"].at == (5, 3) and c.parts["U1"].rot == 90
    assert c.fixed() == {"U1": (5, 3, 1), "R1": (2, 3, 0)}
    assert c.rot_fixed() == {"U1": 1, "R1": 0}
    assert c.has_fixed and c.has_soft
    # round trip through the file format
    again = parse_constraints(json.loads(json.dumps(c.to_dict())))
    assert again.to_dict() == c.to_dict()
    assert "fixed at F4" in c.parts["U1"].describe()


@pytest.mark.parametrize("entry, msg", [
    ({"rot": 45}, "rot must be 0, 90, 180 or 270"),
    ({"at": [1]}, "at must be"),
    ({"at": "Z"}, "not a hole name"),
    ({"edge": "middle"}, "edge must be"),
    ({"region": [5, 5, 1, 1]}, "second corner"),
    ({"mirror": True}, "unknown key"),
    ({"mount": "sideways"}, "mount must be"),
    ({"span": 0}, "span must be a whole number >= 1"),
])
def test_malformed_entries_are_rejected(entry, msg):
    with pytest.raises(ConstraintError) as e:
        C({"R1": entry})
    assert msg in str(e.value) and not e.value.conflict


def test_load_errors(tmp_path):
    f = tmp_path / "c.json"
    f.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConstraintError, match="not valid JSON"):
        load_constraints(f)
    with pytest.raises(ConstraintError, match="no such constraints file"):
        load_constraints(tmp_path / "missing.json")
    assert not Constraints() and not load_constraints(None)


# ------------------------------------------------------------------ conflicts

@pytest.mark.parametrize("parts, max_size, msg", [
    ({"X9": {"at": [0, 0]}}, None, "X9: no such part"),
    ({"R1": {"near": "Q7"}}, None, "near Q7, which is not in the netlist"),
    ({"R1": {"near": "R1"}}, None, "near itself"),
    ({"R1": {"at": [2, 2]}, "D1": {"at": [3, 2]}}, None, "both pinned and overlap"),
    ({"R1": {"at": [-1, 2]}}, None, "out of bounds"),
    ({"R1": {"at": [2, 2], "rot": 180}}, None, "out of bounds"),   # pad 2 at column -2
    ({"R1": {"at": [2, 2]}}, (5, 8), "outside the 5x8 size limit"),
    ({"R1": {"region": [0, 0, 2, 2]}}, None, "too small"),
    ({"R1": {"region": [10, 10, 14, 14]}}, (8, 8), "outside the 8x8 size limit"),
    ({"J1": {"span": 2}}, None, "only be locked for axial parts"),
    ({"R1": {"at": [6, 2], "edge": "left", "within": 1}}, None, "from the left edge"),
    ({"R1": {"at": [6, 2], "region": [0, 0, 5, 9]}}, None, "outside its own region"),
    ({"R1": {"span": 1, "mount": "flat"}}, None, "contradicts"),
])
def test_conflicts_are_detected_before_planning(parts, max_size, msg):
    nl, specs = _load("led_resistor")
    errors = validate(C(parts), nl, specs, max_size)
    assert any(msg in e for e in errors), errors
    with pytest.raises(ConstraintError) as e:
        plan(nl, specs, max_size=max_size, constraints=C(parts), **QUICK)
    assert e.value.conflict


def test_span_and_mount_locks():
    _, specs = _load("led_resistor")
    out = apply_to_specs(specs, C({"R1": {"mount": "upright"}}))
    assert out["R1"].span == 1 and out["R1"].span_choices() == [1]
    out = apply_to_specs(specs, C({"R1": {"mount": "flat"}}))
    assert 1 not in out["R1"].span_choices()
    out = apply_to_specs(specs, C({"R1": {"span": 3}}))
    assert out["R1"].span_choices() == [3]
    assert specs["R1"].span_choices() == [4, 3, 1]       # the input is not modified


# ------------------------------------------------------------------ planning

def _assert_hard_met(res, cons):
    assert res.check.ok, res.check.lines()
    for ref, (x, y, rot) in cons.fixed().items():
        pp = res.layout.parts[ref]
        assert (pp.x, pp.y, pp.rot) == (x, y, rot)
    assert all(i["ok"] for i in res.constraints if i["hard"]), res.constraints


def test_pinned_parts_do_not_move():
    nl, specs = _load("led_resistor")
    cons = C({"R1": {"at": [3, 1], "rot": 90}, "J1": {"at": [0, 3], "rot": 90}})
    res = plan(nl, specs, constraints=cons, **QUICK)
    _assert_hard_met(res, cons)
    assert res.constraints_ok
    # the board's top-left hole is (0, 0): J1 is in the leftmost column
    assert res.layout.parts["J1"].pads()["1"] == (0, 3)
    assert res.check.constraints is not None
    assert any(l.startswith("constraints: 4 of 4 hard") for l in res.check.lines())


def test_locked_parts_survive_refinement_on_a_larger_board():
    nl, specs = _load("astable_555")
    cons = C({"U1": {"at": [4, 3]}, "J1": {"at": [0, 6], "rot": 90}, "R1": {"mount": "upright"}})
    res = plan(nl, specs, seeds=2, steps=40, effort=2, constraints=cons)
    _assert_hard_met(res, cons)
    assert res.layout.parts["R1"].spec.span == 1


def test_rotation_only_constraint():
    nl, specs = _load("led_resistor")
    cons = C({"R1": {"rot": 90}})
    res = plan(nl, specs, constraints=cons, **QUICK)
    assert res.layout.parts["R1"].rot == 1 and res.check.ok


def test_soft_edge_and_near_constraints_are_met():
    nl, specs = _load("led_resistor")
    cons = C({"J1": {"edge": "left", "within": 0}, "D1": {"near": "J1", "distance": 2}})
    res = plan(nl, specs, constraints=cons, **QUICK)
    assert res.check.ok
    soft = [i for i in res.constraints if not i["hard"]]
    assert len(soft) == 2 and all(i["ok"] for i in soft), soft
    assert min(p[0] for p in res.layout.parts["J1"].pads().values()) == 0


def test_soft_region_constraint_is_met():
    nl, specs = _load("led_resistor")
    cons = C({"D1": {"region": [0, 0, 3, 2]}})
    res = plan(nl, specs, constraints=cons, **QUICK)
    assert res.check.ok
    assert all(0 <= x <= 3 and 0 <= y <= 2 for x, y in res.layout.parts["D1"].pads().values())


def test_unroutable_pins_are_reported():
    nl, specs = _load("led_resistor")
    # J1.1 (VCC, reach 0) in the corner, walled in by J1.2 (GND) and R1.2 (N_LED)
    cons = C({"J1": {"at": [0, 0], "rot": 0}, "R1": {"at": [0, 5], "rot": 270, "span": 4}})
    assert validate(cons, nl, specs) == []
    res = plan(nl, specs, constraints=cons, **QUICK)
    assert not res.constraints_ok and not res.check.ok
    assert "with J1, R1 pinned" in res.constraint_reason and "could not be routed" in res.constraint_reason
    assert res.unconstrained   # a quick search without the pins does route it
    _assert_hard_met_positions(res, cons)


def _assert_hard_met_positions(res, cons):
    for ref, (x, y, rot) in cons.fixed().items():
        pp = res.layout.parts[ref]
        assert (pp.x, pp.y, pp.rot) == (x, y, rot)


def test_max_size_interplay():
    nl, specs = _load("led_resistor")
    cons = C({"J1": {"at": [0, 4], "rot": 270}})
    res = plan(nl, specs, max_size=(5, 8), constraints=cons, **QUICK)
    assert res.fits and res.check.ok, res.reason
    assert res.layout.width <= 5 and res.layout.height <= 8 and not res.rotated
    _assert_hard_met(res, cons)
    # pinned positions are relative to the board as given, so the limit is not turned
    with pytest.raises(ConstraintError, match="outside the 8x5 size limit"):
        plan(nl, specs, max_size=(8, 5), constraints=C({"J1": {"at": [0, 6], "rot": 270}}), **QUICK)


def test_no_constraints_gives_the_same_layout():
    nl, specs = _load("led_resistor")
    a = plan(nl, specs, **QUICK).layout.to_dict()
    b = plan(nl, specs, constraints=Constraints(), **QUICK).layout.to_dict()
    c = plan(nl, specs, constraints=C({}), **QUICK).layout.to_dict()
    assert a == b == c


def test_checker_flags_a_moved_part():
    nl, specs = _load("led_resistor")
    cons = C({"R1": {"at": [3, 1], "rot": 90}})
    res = plan(nl, specs, constraints=cons, **QUICK)
    lay = res.layout
    assert check(lay, nl, cons).ok
    wrong = C({"R1": {"at": [3, 2], "rot": 90}})
    r = check(lay, nl, wrong)
    assert not r.ok and len(r.constraint_errors) == 1
    assert "R1 must be at D3" in r.constraint_errors[0]
    items = report_items(wrong, lay)
    assert [i["ok"] for i in items if i["kind"] == "position"] == [False]


def test_example_constraint_files_are_valid():
    for f, name in (("opamp_preamp.pinned.json", "opamp_preamp"), ("lm317_psu.edges.json", "lm317_psu")):
        nl, specs = _load(name)
        cons = load_constraints(EX / "constraints" / f)
        assert cons and validate(cons, nl, specs) == []


# ------------------------------------------------------------------ CLI

def _cli(tmp_path, *extra):
    return ["layout", str(EX / "led_resistor.net"), "--seeds", "2", "--effort", "1",
            "-o", str(tmp_path / "o"), "--report", str(tmp_path / "r.json"), *extra]


def test_cli_conflict_exit_4_and_report(tmp_path, capsys):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"parts": {"R1": {"at": [2, 2]}, "D1": {"at": [3, 2]}}}), encoding="utf-8")
    assert main(_cli(tmp_path, "--constraints", str(f))) == 4
    err = capsys.readouterr().err
    assert "can't be met" in err and "D1 and R1 are both pinned and overlap" in err
    assert not (tmp_path / "o" / "layout.json").exists()
    rep = json.loads((tmp_path / "r.json").read_text())
    assert rep["exit_code"] == 4 and rep["constraints"]["errors"]


def test_cli_malformed_exit_2(tmp_path, capsys):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"parts": {"R1": {"rot": 45}}}), encoding="utf-8")
    assert main(_cli(tmp_path, "--constraints", str(f))) == 2
    assert "rot must be" in capsys.readouterr().err


def test_cli_unroutable_exit_4_then_allow(tmp_path, capsys):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"parts": {"J1": {"at": [0, 0]}, "R1": {"at": [0, 5], "rot": 270, "span": 4}}}),
                 encoding="utf-8")
    assert main(_cli(tmp_path, "--constraints", str(f))) == 4
    err = capsys.readouterr().err
    assert "cannot be laid out with these placement constraints" in err and "Without the constraints" in err
    assert not (tmp_path / "o" / "layout.json").exists()
    assert main(_cli(tmp_path, "--constraints", str(f), "--allow-unrouted")) == 1
    assert (tmp_path / "o" / "layout.json").exists()


def test_cli_default_file_report_and_check(tmp_path, capsys):
    net = tmp_path / "board.net"
    net.write_text((EX / "led_resistor.net").read_text())
    (tmp_path / "board.parts.json").write_text((EX / "led_resistor.parts.json").read_text())
    (tmp_path / "board.constraints.json").write_text(
        json.dumps({"parts": {"R1": {"at": [3, 1], "rot": 90}, "J1": {"edge": "left"}}}))
    out, rep = tmp_path / "o", tmp_path / "r.json"
    assert main(["layout", str(net), "--seeds", "2", "--effort", "1", "-o", str(out),
                 "--report", str(rep)]) == 0
    o = capsys.readouterr()
    assert "Constraints from" in o.err and "constraints: 2 of 2 hard" in o.out
    r = json.loads(rep.read_text())["constraints"]
    assert r["ok"] and r["hard_ok"] and r["pinned"] == {"R1": [3, 1, 90]}
    assert {i["kind"] for i in r["items"]} == {"position", "rotation", "edge"}
    assert main(["check", str(out / "layout.json"), str(net)]) == 0
    assert "constraints: 2 of 2 hard" in capsys.readouterr().out
    # print the effective constraints
    assert main(["constraints", str(net)]) == 0
    o = capsys.readouterr().out
    assert "R1" in o and "fixed at D2" in o and "No conflicts found." in o
    # --no-constraints ignores the file
    assert main(["layout", str(net), "--seeds", "2", "--effort", "1", "-o", str(out),
                 "--no-constraints"]) == 0
    assert "Constraints from" not in capsys.readouterr().err


def test_default_run_still_matches_the_committed_example(tmp_path):
    """No constraints file: the CLI reproduces the committed layout byte for byte (all seven
    examples were checked this way when constraints were added; this one is quick)."""
    out = tmp_path / "o"
    assert main(["layout", str(EX / "led_resistor.net"), "--inference", "heuristic",
                 "-o", str(out), "--title", "led_resistor"]) == 0
    assert (out / "layout.json").read_bytes() == (EX / "out" / "led_resistor" / "layout.json").read_bytes()
