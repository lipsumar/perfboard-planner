"""Manual editor: its JS physical model (perfboard/ui/static/editor-model.js) must agree with the
Python one. Footprints, and the checker's verdict on every example layout and on many mutated
ones (moved parts, removed/added conductors, over-long legs, jumpers over bodies...)."""
import copy
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from perfboard.checker import check
from perfboard.cli import layout_from_dict
from perfboard.layout import PlacedPart
from perfboard.netlist import load_netlist
from perfboard.parts import PartSpec

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="node is not installed")


def run_js(cases):
    r = subprocess.run([NODE, str(ROOT / "tests/js/editor_crosscheck.mjs")], input=json.dumps(cases),
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def py_verdict(layout_d, nl):
    lay = layout_from_dict(layout_d)
    sub = nl.restricted(lay.parts)
    res = check(lay, sub)
    nets_of_short = []
    for s in res.shorts:   # "nets A + B are connected via ..."
        nets_of_short.append("+".join(s[len("nets "):s.index(" are connected via ")].split(" + ")))
    return {"ok": res.ok, "missing": sorted(m.split(" ")[1] for m in res.missing),
            "shorts": sorted(nets_of_short), "rule_errors": sorted(res.rule_errors),
            "warnings": sorted(res.warnings)}


def example_cases():
    for d in sorted((EXAMPLES / "out").iterdir()):
        lay = d / "layout.json"
        if not lay.is_file():
            continue
        net = EXAMPLES / (d.name.split("_edges")[0].split("_pinned")[0] + ".net")
        yield d.name, load_netlist(net), json.loads(lay.read_text())


def mutate(d, rng):
    d = copy.deepcopy(d)
    W, H = d["width"], d["height"]
    op = rng.choice(["drop", "drop", "shift", "rotate", "bridge", "wire", "longleg", "jumper", "unplace",
                     "corner", "dupleg", "shrink", "anyjumper", "anyjumper"])
    conds = d["conductors"]
    if op == "drop" and conds:
        conds.pop(rng.randrange(len(conds)))
    elif op == "shift":
        p = rng.choice(d["parts"])
        p["x"] += rng.choice([-1, 1])
        p["y"] += rng.choice([-1, 0, 1])
    elif op == "rotate":
        p = rng.choice(d["parts"])
        p["rot"] = (p["rot"] + 90) % 360
    elif op == "bridge":
        x, y = rng.randrange(W - 1), rng.randrange(H)
        conds.append({"kind": "bridge", "path": [[x, y], [x + 1, y]], "pin": None})
    elif op == "wire":
        x, y = rng.randrange(W), rng.randrange(H)
        path = [[x, y]]
        for _ in range(rng.randint(2, 6)):
            dx, dy = rng.choice([(1, 0), (0, 1), (-1, 0), (0, -1)])
            path.append([path[-1][0] + dx, path[-1][1] + dy])
        conds.append({"kind": "wire", "path": path, "pin": None})
    elif op == "longleg":
        legs = [c for c in conds if c["kind"] == "leg"]
        if legs:
            c = rng.choice(legs)
            a, b = c["path"][-2], c["path"][-1]
            c["path"].append([2 * b[0] - a[0], 2 * b[1] - a[1]])
    elif op == "corner":
        legs = [c for c in conds if c["kind"] == "leg" and len(c["path"]) >= 2]
        if legs:
            c = rng.choice(legs)
            b = c["path"][-1]
            c["path"].append([b[0], b[1] + 1] if c["path"][-2][1] == b[1] else [b[0] + 1, b[1]])
            c["path"].append([c["path"][-1][0] + 1, c["path"][-1][1] + 1])
    elif op == "dupleg":
        legs = [c for c in conds if c["kind"] == "leg"]
        if legs:
            conds.append(copy.deepcopy(rng.choice(legs)))
    elif op == "jumper":
        p = rng.choice(d["parts"])
        y = p["y"]
        conds.append({"kind": "jumper", "path": [[max(0, p["x"] - 2), y], [min(W - 1, p["x"] + 3), y]], "pin": None})
    elif op == "anyjumper":   # any two holes, any angle (sometimes the same hole, or off the board)
        a = [rng.randrange(W), rng.randrange(H)]
        b = [rng.randrange(-1, W + 1), rng.randrange(H)] if rng.random() < 0.9 else list(a)
        conds.append({"kind": "jumper", "path": [a, b], "pin": None})
    elif op == "unplace" and len(d["parts"]) > 1:
        gone = d["parts"].pop(rng.randrange(len(d["parts"])))["ref"]
        d["conductors"] = [c for c in conds if not (c.get("pin") and c["pin"][0] == gone)]
    elif op == "shrink":
        d["width"] -= 1
    return d


def test_footprints_match():
    cases, py = [], []
    for parts in sorted(EXAMPLES.glob("*.parts.json")):
        for e in json.loads(parts.read_text())["parts"]:
            e = {k: v for k, v in e.items() if not k.startswith("_")}
            spans = sorted(set(PartSpec.from_dict(e).span_choices()) | {e["span"]})
            for span in spans:
                spec = PartSpec.from_dict(dict(e, span=span))
                for rot in range(4):
                    pp = PlacedPart(spec.ref, spec, 0, 0, rot)
                    cases.append({"kind": "geom", "spec": spec.to_dict(), "rot": rot})
                    py.append((pp.pads(), pp.shape(), sorted(f"{x},{y}" for x, y in pp.body_cells())))
    js = run_js(cases)
    assert len(js) == len(py) > 100
    for c, j, (pads, shape, cells) in zip(cases, js, py):
        what = f"{c['spec']['ref']} span {c['spec']['span']} rot {c['rot']}"
        assert {k: list(v) for k, v in pads.items()} == j["pads"], what
        assert shape[0] == j["shape"][0] and all(abs(a - b) < 1e-9 for a, b in zip(shape[1:], j["shape"][1:])), what
        assert cells == j["cells"], what


def test_checker_agrees_on_examples_and_mutations():
    rng = random.Random(1234)
    cases, py = [], []
    for name, nl, d in example_cases():
        variants = [d] + [mutate(d, rng) for _ in range(40)]
        for v in variants:
            cases.append({"kind": "check", "netlist": nl.to_dict(), "layout": v})
            py.append((name, py_verdict(v, nl)))
    js = run_js(cases)
    ok_count = 0
    for (name, p), j in zip(py, js):
        for k in ("ok", "missing", "shorts", "rule_errors", "warnings"):
            assert p[k] == j[k], f"{name}: {k}: python {p[k]!r} vs js {j[k]!r}"
        ok_count += p["ok"]
    # the unmutated examples are all fine; the mutations break most of them
    assert len(list(example_cases())) <= ok_count < len(py) * 0.6
    # some free-angle jumpers fly over a body (a warning), some are diagonal and fine
    assert any("runs over a part body" in w for _, p in py for w in p["warnings"])
    assert any(p["ok"] and any(c["kind"] == "jumper" and c["path"][0][0] != c["path"][1][0]
                               and c["path"][0][1] != c["path"][1][1] for c in v["conductors"])
               for (_, p), v in zip(py, (c["layout"] for c in cases)))


def test_examples_load_fully_connected_in_the_editor():
    cases = [{"kind": "check", "netlist": nl.to_dict(), "layout": d, "roundtrip": True}
             for _, nl, d in example_cases()]
    for (name, nl, d), j in zip(example_cases(), run_js(cases)):
        assert j["ok"] and not j["unplaced"], name
        # and what the editor would save is still the planner's format: the Python checker passes it
        lay = layout_from_dict(j["json"])
        assert check(lay, nl).ok, name
        assert j["json"]["stats"] == {k: v for k, v in d["stats"].items() if k in j["json"]["stats"]}, name


def _specs(name):
    from perfboard.infer import HeuristicInferrer, resolve_parts
    import tempfile
    nl = load_netlist(EXAMPLES / f"{name}.net")
    with tempfile.TemporaryDirectory() as d:
        parts = Path(d) / "p.json"
        shutil.copy(EXAMPLES / f"{name}.parts.json", parts)
        specs, _ = resolve_parts(nl, parts, HeuristicInferrer())
    return nl, {r: s.to_dict() for r, s in specs.items()}


def test_layout_built_with_the_editor_rules_passes_the_python_checker():
    """The editor's click-by-click rules (placement, each conductor, no new short) on the
    led_resistor board; refusals are the expected ones, the result passes the Python checker."""
    nl, specs = _specs("led_resistor")
    ops = [
        {"op": "place", "ref": "J1", "x": 1, "y": 1},
        {"op": "place", "ref": "R1", "x": 1, "y": 4},
        {"op": "place", "ref": "D1", "x": 3, "y": 4},                       # on R1: refused
        {"op": "place", "ref": "D1", "x": 6, "y": 6},
        {"op": "leg", "path": [[1, 4], [1, 3], [1, 2], [1, 1]], "pin": ["R1", "1"]},
        {"op": "leg", "path": [[7, 6], [7, 5], [7, 4], [6, 4], [5, 4]], "pin": ["D1", "2"]},  # reach 3: refused
        {"op": "leg", "path": [[7, 6], [7, 5], [7, 4], [6, 4]], "pin": ["D1", "2"]},
        {"op": "leg", "path": [[7, 6], [7, 7]], "pin": ["D1", "2"]},          # second bend: refused
        {"op": "bridge", "path": [[5, 4], [6, 4]]},
        {"op": "bridge", "path": [[1, 1], [2, 1]]},                          # VCC-GND short: refused
        {"op": "wire", "path": [[6, 6], [6, 7], [7, 7], [8, 7]]},
        {"op": "jumper", "path": [[4, 7], [4, 2]]},                          # over R1: a warning
        {"op": "jumper", "path": [[8, 7], [8, 1]]},
        {"op": "wire", "path": [[8, 1], [7, 1], [6, 1], [5, 1], [4, 1], [3, 1], [2, 1]]},
    ]
    [r] = run_js([{"kind": "build", "netlist": nl.to_dict(), "specs": specs, "width": 10, "height": 8,
                   "ops": ops}])
    refused = [i for i, why in enumerate(r["refusals"]) if why]
    assert refused == [2, 5, 7, 9], r["refusals"]
    assert "collide with R1" in r["refusals"][2]
    assert "too long" in r["refusals"][5]
    assert "already bent" in r["refusals"][7]
    assert r["refusals"][9].startswith("short:") and "GND" in r["refusals"][9] and "VCC" in r["refusals"][9]
    assert r["ok"] and r["complete"] and r["rats"]["done"] == r["rats"]["total"] == 3
    assert "jumper #4 (E8 -> E3): runs over a part body (R1) on the top side" in r["warnings"]
    lay = layout_from_dict(r["json"])
    assert check(lay, nl).ok
    assert sorted(check(lay, nl).warnings) == sorted(r["warnings"])
    assert {c.kind for c in lay.conductors} == {"leg", "bridge", "wire", "jumper"}


def test_editor_api(tmp_path):
    import threading
    from test_ui import call
    from perfboard.ui.server import make_server
    srv = make_server(tmp_path / "ws", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        st, p, _ = call(srv, "POST", "/api/projects", {"example": "led_resistor"})
        pid = p["id"]
        st, d, _ = call(srv, "GET", f"/api/projects/{pid}/editor")
        assert st == 200 and d["layout"] is None and not d["has_result"]
        assert set(d["specs"]) == {"J1", "R1", "D1"} and d["specs"]["R1"]["reach"] == 4
        assert d["netlist"]["nets"][0] == {"name": "VCC", "nodes": [["J1", "1"], ["R1", "1"]]}
        # the editor page and its scripts are served, under the app's CSP
        for f in ("editor", "editor.html", "editor.js", "editor-model.js", "editor.css"):
            st, body, r = call(srv, "GET", "/" + f)
            assert st == 200 and "script-src 'self'" in r.getheader("Content-Security-Policy"), f
        # a partial layout (one part placed) saves, and the Python check covers what's placed
        lay = json.loads((EXAMPLES / "out/led_resistor/layout.json").read_text())
        part = dict(lay, parts=[p for p in lay["parts"] if p["ref"] == "J1"], conductors=[])
        st, r, _ = call(srv, "PUT", f"/api/projects/{pid}/editor/layout", {"layout": part})
        assert st == 200 and r["ok"] and not r["complete"] and r["unplaced"] == ["D1", "R1"]
        # the full one is complete; it is reloaded by GET editor, and downloadable
        st, r, _ = call(srv, "PUT", f"/api/projects/{pid}/editor/layout", {"layout": lay})
        assert st == 200 and r["complete"] and r["saved"] == "led_resistor.layout.json"
        st, d, _ = call(srv, "GET", f"/api/projects/{pid}/editor")
        assert d["layout"]["check"]["ok"] and len(d["layout"]["conductors"]) == len(lay["conductors"])
        st, body, _ = call(srv, "GET", f"/api/projects/{pid}/source/layout")
        assert st == 200 and json.loads(body)["width"] == lay["width"]
        # bad input
        for bad in ({"layout": {"width": 5}}, {"layout": dict(lay, parts=[dict(lay["parts"][0], ref="X9")])},
                    {"layout": dict(lay, width=0)}, {}):
            st, r, _ = call(srv, "PUT", f"/api/projects/{pid}/editor/layout", bad)
            assert st == 400, (bad, r)
    finally:
        srv.shutdown()
        srv.server_close()


# ------------------------------------------------------------ diagonal (free) two-lead parts

def _two_lead_specs():
    for parts in sorted(EXAMPLES.glob("*.parts.json")):
        for e in json.loads(parts.read_text())["parts"]:
            spec = PartSpec.from_dict({k: v for k, v in e.items() if not k.startswith("_")})
            if spec.can_angle():
                yield spec


def test_free_footprints_match():
    cases, py = [], []
    seen = set()
    for spec in _two_lead_specs():
        k = (spec.package, spec.span, spec.body_mm, tuple(spec.span_options))
        if k in seen:
            continue
        seen.add(k)
        for dx in range(-6, 7):
            for dy in range(-6, 7):
                if (dx, dy) == (0, 0):
                    continue
                pp = PlacedPart(spec.ref, spec, 3, 2, 0, (3 + dx, 2 + dy))
                cases.append({"kind": "geom", "spec": spec.to_dict(), "rot": 0, "x": 3, "y": 2,
                              "to": [3 + dx, 2 + dy]})
                py.append((pp.pads(), pp.shape(), sorted(f"{x},{y}" for x, y in pp.body_cells()),
                           pp.lead(), spec.lead_span_range()))
    js = run_js(cases)
    assert len(js) == len(py) > 500
    for c, j, (pads, shape, cells, lead, rng) in zip(cases, js, py):
        what = f"{c['spec']['ref']} to {c['to']}"
        assert {k: list(v) for k, v in pads.items()} == j["pads"], what
        assert shape[0] == j["shape"][0] and all(abs(a - b) < 1e-12 for a, b in zip(shape[1:], j["shape"][1:])), what
        assert cells == j["cells"], what
        assert (lead is None and j["lead"] is None) or list(lead) == j["lead"], what
        assert list(rng) == j["range"], what


def diagonalize(d, rng, valid_bias=True):
    """Turn some two-lead parts of an example layout into freely placed (diagonal) ones, with
    pad 2 moved anywhere near: many of these collide, are out of range, or break connections."""
    d = copy.deepcopy(d)
    two = [p for p in d["parts"] if PartSpec.from_dict(p["spec"]).can_angle()]
    for p in rng.sample(two, k=min(len(two), rng.randint(1, 2))):
        pads = PlacedPart(p["ref"], PartSpec.from_dict(p["spec"]), p["x"], p["y"], p["rot"] // 90).pads()
        x2, y2 = pads["2"]
        if rng.random() < 0.5:   # pad 1 stays, pad 2 moves (keeps pad 2's net only by luck)
            p["to"] = [x2 + rng.randint(-3, 3), y2 + rng.randint(-3, 3)]
        else:                    # pad 2 stays, pad 1 moves
            p["to"] = [x2, y2]
            p["x"] += rng.randint(-3, 3)
            p["y"] += rng.randint(-3, 3)
        if p["to"] == [p["x"], p["y"]]:
            p["to"][0] += 1
        p["rot"] = 0
    if rng.random() < 0.3:   # and sometimes a jumper across a diagonal body
        p = rng.choice([p for p in d["parts"] if p.get("to")])
        mx, my = (p["x"] + p["to"][0]) // 2, (p["y"] + p["to"][1]) // 2
        d["conductors"].append({"kind": "jumper", "path": [[max(0, mx - 3), my], [min(d["width"] - 1, mx + 3), my]],
                                "pin": None})
    return d


def test_checker_agrees_on_diagonal_parts():
    rng = random.Random(77)
    cases, py = [], []
    for name, nl, d in example_cases():
        for _ in range(30):
            v = diagonalize(d, rng)
            cases.append({"kind": "check", "netlist": nl.to_dict(), "layout": v, "roundtrip": True})
            py.append((name, v, py_verdict(v, nl)))
    js = run_js(cases)
    kinds = set()
    for (name, v, p), j in zip(py, js):
        for k in ("ok", "missing", "shorts", "rule_errors", "warnings"):
            assert p[k] == j[k], f"{name}: {k}: python {p[k]!r} vs js {j[k]!r}"
        # the editor writes "to" back unchanged
        assert [q.get("to") for q in j["json"]["parts"]] == [q.get("to") for q in v["parts"]]
        for e in p["rule_errors"]:
            kinds.add("range" if "lead span range" in e else "collide" if "collide" in e else
                      "jumper" if "jumper" in e else "other")
        kinds.add("ok" if p["ok"] else "missing" if p["missing"] else "x")
    # the variants exercise every new rule, and some of them are fine
    assert {"range", "collide", "jumper", "ok", "missing"} <= kinds, kinds


def test_diagonal_resistor_built_with_the_editor_rules():
    """led_resistor with R1 at 45 degrees, made click by click with the editor's rules."""
    nl, specs = _specs("led_resistor")
    ops = [
        {"op": "place", "ref": "J1", "x": 1, "y": 1},
        {"op": "place", "ref": "D1", "x": 6, "y": 6},
        {"op": "place", "ref": "R1", "x": 1, "y": 3, "to": [8, 3]},     # 17.8 mm: refused
        {"op": "place", "ref": "R1", "x": 1, "y": 3, "to": [2, 4]},     # 3.6 mm: refused
        {"op": "place", "ref": "R1", "x": 3, "y": 3, "to": [7, 7]},     # lies over D1's lead: refused
        {"op": "place", "ref": "R1", "x": 1, "y": 3, "to": [4, 6]},
        {"op": "leg", "path": [[1, 3], [1, 2], [1, 1]], "pin": ["R1", "1"]},
        {"op": "wire", "path": [[4, 6], [4, 7], [5, 7], [6, 7], [7, 7], [7, 6]]},
        {"op": "jumper", "path": [[0, 5], [5, 5]]},                      # over R1's body: a warning
        {"op": "wire", "path": [[6, 6], [6, 5], [6, 4], [6, 3], [6, 2], [6, 1], [5, 1], [4, 1], [3, 1], [2, 1]]},
    ]
    [r] = run_js([{"kind": "build", "netlist": nl.to_dict(), "specs": specs, "width": 10, "height": 9, "ops": ops}])
    refused = [i for i, why in enumerate(r["refusals"]) if why]
    assert refused == [2, 3, 4], r["refusals"]
    assert "too long" in r["refusals"][2] and "too short" in r["refusals"][3]
    assert "collide with D1" in r["refusals"][4]
    assert any("runs over a part body (R1)" in w for w in r["warnings"])
    assert r["ok"] and r["complete"]
    lay = layout_from_dict(r["json"])
    assert lay.parts["R1"].to == (4, 6)
    assert check(lay, nl).ok


def test_jumper_at_any_angle_over_an_occupied_hole():
    """A jumper is a straight insulated wire between any two holes: here a diagonal one closes
    GND right over R1.2's lead hole and the bridge on it. Only its ends count: a lead or a body
    under an end, or a new short, is refused; flying over a body is a warning (other tests)."""
    nl, specs = _specs("led_resistor")
    ops = [
        {"op": "place", "ref": "J1", "x": 1, "y": 1},
        {"op": "place", "ref": "R1", "x": 1, "y": 4},
        {"op": "place", "ref": "D1", "x": 6, "y": 6},
        {"op": "leg", "path": [[1, 4], [1, 3], [1, 2], [1, 1]], "pin": ["R1", "1"]},
        {"op": "leg", "path": [[7, 6], [7, 5], [7, 4], [6, 4]], "pin": ["D1", "2"]},
        {"op": "bridge", "path": [[5, 4], [6, 4]]},
        {"op": "wire", "path": [[2, 1], [3, 1], [4, 1], [4, 2], [4, 3]]},
        {"op": "jumper", "path": [[4, 3], [5, 4]]},     # 7: end on R1.2's lead: refused
        {"op": "jumper", "path": [[4, 3], [3, 4]]},     # 8: end under R1's body: refused
        {"op": "jumper", "path": [[4, 3], [7, 5]]},     # 9: GND onto the N_LED leg: short, refused
        {"op": "jumper", "path": [[4, 3], [4, 3]]},     # 10: one hole: refused
        {"op": "jumper", "path": [[4, 3], [6, 5]]},     # 11: diagonal over E5 (R1.2 + bridge): fine
        {"op": "bridge", "path": [[6, 5], [6, 6]]},
    ]
    [r] = run_js([{"kind": "build", "netlist": nl.to_dict(), "specs": specs, "width": 10, "height": 8, "ops": ops}])
    refused = [i for i, why in enumerate(r["refusals"]) if why]
    assert refused == [7, 8, 9, 10], r["refusals"]
    assert "already holds the lead R1.2" in r["refusals"][7]
    assert "under the body of R1" in r["refusals"][8]
    assert r["refusals"][9].startswith("short:") and "GND" in r["refusals"][9] and "N_LED" in r["refusals"][9]
    assert r["ok"] and r["complete"] and not r["warnings"], r
    lay = layout_from_dict(r["json"])
    res = check(lay, nl)
    assert res.ok and not res.warnings, res.lines()
    [j] = [c for c in lay.conductors if c.kind == "jumper"]
    assert j.path == [(4, 3), (6, 5)] and j.length() == 2.83
    assert lay.stats()["jumper_length"] == 2.83 == r["json"]["stats"]["jumper_length"]
    # the same diagonal jumper ending on R1.2 instead is a rule error for the Python checker too
    lay.conductors[-2].path[1] = (5, 4)
    assert any("already holds lead R1.2" in e for e in check(lay, nl).rule_errors)


def test_jumper_targets_match_the_rule():
    """jumperTargets (fast, one connectivity pass) gives exactly the ends conductorProblem allows,
    from several start holes on every example board, minus a few conductors."""
    rng = random.Random(5)
    cases = []
    for name, nl, d in example_cases():
        d = copy.deepcopy(d)
        for _ in range(3):
            if d["conductors"]:
                d["conductors"].pop(rng.randrange(len(d["conductors"])))
        starts = [[rng.randrange(d["width"]), rng.randrange(d["height"])] for _ in range(3)]
        cases.append({"kind": "jtargets", "netlist": nl.to_dict(), "layout": d, "starts": starts})
    res = run_js(cases)
    assert all(not j["bad"] for j in res), [j["bad"][:3] for j in res if j["bad"]]
    assert sum(j["found"] for j in res) > 100
