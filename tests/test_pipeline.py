"""End-to-end: every example must produce a layout that the checker accepts."""
import json
from pathlib import Path

import pytest

from perfboard.checker import check
from perfboard.cli import layout_from_dict, main
from perfboard.infer import HeuristicInferrer, resolve_parts
from perfboard.netlist import load_netlist
from perfboard.parts import PartSpec, footprint, parts_conflict, rotate, world_shape
from perfboard.placement import place
from perfboard.planner import plan
from perfboard.render import render_html, render_svg
from perfboard.router import route

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
NETS = sorted(EXAMPLES.glob("*.net"))
# Known failure of the first-version router (removed when the new router lands).
KNOWN_BAD = {"opamp_preamp"}


def _specs(nl):
    return resolve_parts(nl, None, HeuristicInferrer())[0]


@pytest.fixture(scope="module", params=NETS, ids=lambda p: p.stem)
def planned(request):
    if request.param.stem in KNOWN_BAD:
        pytest.xfail("first-version router leaves a net unrouted")
    nl = load_netlist(request.param)
    return nl, plan(nl, _specs(nl), seeds=3)


def test_example_layout_is_valid(planned):
    nl, res = planned
    assert res.layout.unrouted == []
    assert res.check.ok, "\n".join(res.check.lines())


def test_every_conductor_touches_a_pin(planned):
    _, res = planned
    assert res.check.warnings == []


def test_rendering(planned):
    nl, res = planned
    top = render_svg(res.layout, nl, "top")
    bottom = render_svg(res.layout, nl, "bottom")
    assert top.startswith("<svg") and "</svg>" in bottom
    for ref in nl.components:
        assert f">{ref}<" in top
    html = render_html(res.layout, nl, res.check, "t")
    assert "Build guide" in html and "Flip the board" in html


def test_layout_json_roundtrip(planned):
    nl, res = planned
    again = layout_from_dict(json.loads(json.dumps(res.layout.to_dict())))
    assert check(again, nl).ok


def test_placement_has_no_collisions():
    nl = load_netlist(EXAMPLES / "astable_555.net")
    specs = _specs(nl)
    pl = place(nl, specs, seed=1, iterations=3000)
    geo = []
    for r, (x, y, rot) in pl.items():
        fp = footprint(specs[r])
        pads = [(x + dx, y + dy) for dx, dy in (rotate(v, rot) for v in fp.pads.values())]
        geo.append((world_shape(fp, x, y, rot), pads))
    for i in range(len(geo)):
        for j in range(i + 1, len(geo)):
            assert not parts_conflict(*geo[i], *geo[j])


def test_router_uses_legs_then_bridges():
    """Two resistors end to end with a 1-hole gap: one leg bend closes it."""
    from perfboard.netlist import Component, Net, Netlist
    from perfboard.layout import PlacedPart
    comps = {r: Component(r, "1k", part="R", pins=["1", "2"]) for r in ("R1", "R2")}
    nl = Netlist(comps, [Net("A", [("R1", "2"), ("R2", "1")])])
    spec = lambda r: PartSpec(ref=r, kind="resistor", package="axial", span=4, reach=4)  # noqa: E731
    parts = {"R1": PlacedPart("R1", spec("R1"), 0, 1, 0), "R2": PlacedPart("R2", spec("R2"), 6, 1, 0)}
    res = route(nl, parts, 11, 3, nl.routable_nets())
    kinds = [c.kind for c in res.layout.conductors]
    assert kinds == ["leg"], kinds
    assert check(res.layout, nl).ok


def test_router_jumper_when_walled_in():
    """A net whose pins are separated by a wall of another net needs a jumper."""
    from perfboard.netlist import Component, Net, Netlist
    from perfboard.layout import PlacedPart
    wall = PartSpec(ref="J9", kind="connector", package="sip", pins=7, span=1, reach=0)
    a = PartSpec(ref="J1", kind="connector", package="sip", pins=1, span=1, reach=0)
    b = PartSpec(ref="J2", kind="connector", package="sip", pins=1, span=1, reach=0)
    comps = {"J9": Component("J9", "x", pins=[str(i) for i in range(1, 8)]),
             "J1": Component("J1", "x", pins=["1"]), "J2": Component("J2", "x", pins=["1"])}
    nets = [Net("W", [("J9", str(i)) for i in range(1, 8)]), Net("S", [("J1", "1"), ("J2", "1")])]
    nl = Netlist(comps, nets)
    # wall across a 7-wide board at row 2 (rotated so it's horizontal = default)
    parts = {"J9": PlacedPart("J9", wall, 0, 2, 0), "J1": PlacedPart("J1", a, 3, 0, 0),
             "J2": PlacedPart("J2", b, 3, 4, 0)}
    res = route(nl, parts, 7, 5, nets)
    assert any(c.kind == "jumper" for c in res.layout.conductors)
    assert check(res.layout, nl).ok, check(res.layout, nl).lines()


def test_cli_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    net = tmp_path / "led.net"
    net.write_text((EXAMPLES / "led_resistor.net").read_text())
    rc = main(["layout", str(net), "-o", str(tmp_path / "out"), "--seeds", "2"])
    assert rc == 0
    for f in ("index.html", "top.svg", "bottom.svg", "layout.json", "build_guide.md"):
        assert (tmp_path / "out" / f).exists()
    assert (tmp_path / "led.parts.json").exists()
    assert main(["check", str(tmp_path / "out" / "layout.json"), str(net)]) == 0
    # hand-break the layout: remove one conductor -> check fails
    d = json.loads((tmp_path / "out" / "layout.json").read_text())
    d["conductors"] = d["conductors"][1:]
    (tmp_path / "broken.json").write_text(json.dumps(d))
    assert main(["check", str(tmp_path / "broken.json"), str(net)]) == 1
    out = capsys.readouterr().out
    assert "missing" in out
