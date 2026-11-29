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
            "warnings": len(res.warnings)}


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
                     "corner", "dupleg", "shrink"])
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


def test_examples_load_fully_connected_in_the_editor():
    cases = [{"kind": "check", "netlist": nl.to_dict(), "layout": d, "roundtrip": True}
             for _, nl, d in example_cases()]
    for (name, nl, d), j in zip(example_cases(), run_js(cases)):
        assert j["ok"] and not j["unplaced"], name
        # and what the editor would save is still the planner's format: the Python checker passes it
        lay = layout_from_dict(j["json"])
        assert check(lay, nl).ok, name
        assert j["json"]["stats"] == {k: v for k, v in d["stats"].items() if k in j["json"]["stats"]}, name
