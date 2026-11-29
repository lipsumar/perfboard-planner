"""Two-lead parts placed at any angle (pad 2 in any hole): geometry, span range, collisions,
checker rules, layout JSON round trip."""
import json
import math
from pathlib import Path

import pytest

from perfboard.checker import check
from perfboard.cli import layout_from_dict
from perfboard.layout import Conductor, Layout, PlacedPart
from perfboard.netlist import load_netlist
from perfboard.parts import PartSpec, parts_conflict, point_in_shape, shape_bounds, shapes_overlap

ROOT = Path(__file__).resolve().parent.parent


def res(ref="R1", **kw):
    return PartSpec(ref=ref, kind="resistor", package="axial", span=4, span_options=[4, 3, 1],
                    reach=4, **kw)


def cap(ref="C1"):
    return PartSpec(ref=ref, kind="capacitor", package="radial", span=1, body_mm=4.0, reach=3)


def test_default_span_ranges():
    assert res().lead_span_range() == pytest.approx((7.5, 15.0))
    assert res(body_mm=9.0).lead_span_range() == pytest.approx((10.2, 17.7))
    assert cap().lead_span_range() == pytest.approx((2.54, 5.14))
    # editable in the parts file
    s = PartSpec.from_dict(dict(res().to_dict(), lead_span_mm=[8, 12]))
    assert s.lead_span_range() == (8.0, 12.0)
    assert "lead_span_mm" not in res().to_dict()   # not written unless set
    for bad in ([12, 8], [0, 5], [5], ["a", 5]):
        with pytest.raises(ValueError):
            PartSpec.from_dict(dict(res().to_dict(), lead_span_mm=bad))
    with pytest.raises(ValueError):
        PartSpec.from_dict(dict(ref="U1", package="dip", pins=8, lead_span_mm=[5, 9]))


def test_free_geometry():
    pp = PlacedPart("R1", res(), 2, 3, 0, (6, 5))
    assert pp.pads() == {"1": (2, 3), "2": (6, 5)}
    assert pp.span_mm() == pytest.approx(math.sqrt(20) * 2.54)
    sh = pp.shape()
    assert sh[0] == "orect" and sh[1:3] == (4.0, 4.0)
    assert sh[3:5] == pytest.approx((4 / math.sqrt(20), 2 / math.sqrt(20)))
    assert sh[5] == pytest.approx(6.3 / 2.54 / 2) and sh[6] == 0.45
    assert point_in_shape((4, 4), sh) and not point_in_shape((4, 3), sh)
    # holes under the body and close to the lying leads; not the pads
    cells = pp.body_cells()
    assert (4, 4) in cells and (3, 3) not in cells and (2, 3) not in cells and (6, 5) not in cells
    assert (5, 4) not in cells  # 0.45 from the lead line
    x0, y0, x1, y1 = shape_bounds(sh)
    assert x0 < 3 < 5 < x1 and y0 < 4 < y1
    # a rotation value is ignored for a free part
    assert PlacedPart("R1", res(), 2, 3, 3, (6, 5)).pads() == pp.pads()
    # radial: body circle in the middle
    c = PlacedPart("C1", cap(), 0, 0, 0, (1, 1))
    assert c.shape() == ("circle", 0.5, 0.5, pytest.approx(4 / 2.54 / 2))
    with pytest.raises(ValueError):
        PlacedPart("U1", PartSpec(ref="U1", package="dip", pins=8), 0, 0, 0, (3, 3))
    with pytest.raises(ValueError):
        PlacedPart("R1", res(), 1, 1, 0, (1, 1))


def test_oriented_overlap():
    a = PlacedPart("R1", res(), 0, 0, 0, (4, 4)).shape()     # 45 degrees, centre (2, 2)
    # a small square body right next to the diagonal body, but in the corner it leaves free
    corner = ("rect", 2.9, 0.1, 3.9, 1.1)
    assert not shapes_overlap(a, corner)
    assert shapes_overlap(a, ("rect", 1.5, 1.5, 2.5, 2.5))
    assert shapes_overlap(a, ("circle", 2.6, 1.6, 0.5))
    assert not shapes_overlap(a, ("circle", 3.5, 0.5, 0.5))
    # its axis-aligned bounding box would have collided with both
    bx0, by0, bx1, by1 = shape_bounds(a)
    assert bx1 > 2.9 and by0 < 1.1
    # two parallel diagonals one hole apart don't overlap; crossing ones do
    b = PlacedPart("R2", res("R2"), 2, 0, 0, (6, 4)).shape()
    assert not shapes_overlap(a, b)
    c = PlacedPart("R3", res("R3"), 4, 0, 0, (0, 4)).shape()
    assert shapes_overlap(a, c)


def test_leads_conflict():
    a = PlacedPart("R1", res(), 0, 0, 0, (5, 1))
    # another part's lead just beside the lying lead (0.2 from it): refused; 0.78 away: fine
    near = PlacedPart("C2", cap("C2"), 0, 1, 0)   # pads (0,1) (1,1)
    assert not parts_conflict(a.shape(), list(a.pads().values()), near.shape(),
                              list(near.pads().values()), a.lead(), None)
    lead_on = PlacedPart("C3", cap("C3"), 1, 0, 1)   # pads (1,0) and (1,1): (1,0) is 0.2 from the lead
    assert parts_conflict(a.shape(), list(a.pads().values()), lead_on.shape(),
                          list(lead_on.pads().values()), a.lead(), None)
    # two lying leads crossing: refused
    x = PlacedPart("R2", res("R2"), 0, 3, 0, (5, -2))
    y = PlacedPart("R3", res("R3"), 0, 6, 0, (6, 6))
    assert parts_conflict(a.shape(), list(a.pads().values()), x.shape(), list(x.pads().values()),
                          a.lead(), x.lead())
    assert not parts_conflict(a.shape(), list(a.pads().values()), y.shape(), list(y.pads().values()),
                              a.lead(), y.lead())


NET = ROOT / "examples" / "led_resistor.net"


def _lay(parts, conds=(), w=12, h=10):
    return Layout(w, h, {p.ref: p for p in parts}, list(conds))


def _specs():
    nl = load_netlist(NET)
    parts = json.loads((ROOT / "examples/led_resistor.parts.json").read_text())["parts"]
    return nl, {e["ref"]: PartSpec.from_dict({k: v for k, v in e.items() if not k.startswith("_")})
                for e in parts}


def test_checker_on_a_diagonal_resistor():
    nl, sp = _specs()
    # J1.1 VCC, J1.2 GND; R1.1 VCC, R1.2 N_LED; D1.1 (cathode) GND, D1.2 N_LED
    j1 = PlacedPart("J1", sp["J1"], 1, 1, 0)                    # (1,1) (2,1)
    r1 = PlacedPart("R1", sp["R1"], 1, 3, 0, (4, 6))            # diagonal, 10.78 mm
    d1 = PlacedPart("D1", sp["D1"], 6, 6, 0)                    # (6,6) (7,6)
    lay = _lay([j1, r1, d1])
    r = check(lay, nl)
    assert not r.rule_errors and r.missing and not r.shorts
    # connect: R1.1 leg up to J1.1; R1.2 -> D1 by a wire; D1.2 -> J1.2 by a wire
    lay.conductors = conductors_for(nl, lay)
    r = check(lay, nl)
    assert r.ok, r.lines()
    # the same layout survives the JSON round trip, with "to" in it
    d = json.loads(json.dumps(lay.to_dict()))
    p = next(p for p in d["parts"] if p["ref"] == "R1")
    assert p["to"] == [4, 6] and p["pads"] == {"1": "B4", "2": "E7"}
    assert check(layout_from_dict(d), nl).ok
    # too long, too short
    for to, word in (((8, 8), "outside"), ((3, 4), "outside")):
        bad = _lay([j1, PlacedPart("R1", sp["R1"], 1, 3, 0, to), d1])
        assert any(word in e and "R1" in e for e in check(bad, nl).rule_errors), to
    # a jumper end in a hole the diagonal body covers: refused
    lay2 = _lay([j1, r1, d1], [Conductor("jumper", [(2, 4), (0, 4)])])
    assert any("under a part body" in e for e in check(lay2, nl).rule_errors)
    # a jumper across the body: a warning, not an error; across the bare lead: nothing
    lay3 = _lay([j1, r1, d1], [Conductor("jumper", [(0, 5), (5, 5)])])
    r3 = check(lay3, nl)
    assert not any("R1" in e for e in r3.rule_errors)
    assert any("runs over a part body (R1)" in w for w in r3.warnings)
    lay4 = _lay([j1, r1, d1], [Conductor("jumper", [(0, 3), (0, 8)]), Conductor("jumper", [(3, 7), (3, 9)])])
    assert not any("R1" in e for e in check(lay4, nl).rule_errors)
    # D1 moved onto the diagonal's lead line: collision
    lay5 = _lay([j1, r1, PlacedPart("D1", sp["D1"], 2, 4, 0)])
    assert any("R1 and D1 collide" in e or "D1 and R1 collide" in e for e in check(lay5, nl).rule_errors)


def conductors_for(nl, lay):
    """A fixed hand routing for test_checker_on_a_diagonal_resistor."""
    ph = lay.pin_holes(nl)
    by_net = {n.name: [ph[x] for x in n.nodes] for n in nl.nets}
    out = []
    r11 = ph[("R1", "1")]
    out.append(Conductor("leg", [r11, (1, 2), (1, 1)], pin=("R1", "1")))
    out.append(Conductor("wire", [(4, 6), (4, 7), (5, 7), (6, 7), (7, 7), (7, 6)]))   # N_LED
    out.append(Conductor("wire", [(6, 6), (6, 5), (6, 4), (6, 3), (6, 2), (6, 1), (5, 1), (4, 1),
                                  (3, 1), (2, 1)]))                                    # GND
    assert by_net
    return out


def test_render_and_guide_of_a_diagonal_part():
    from perfboard.guide import build_steps
    from perfboard.render import render_svg
    nl, sp = _specs()
    lay = _lay([PlacedPart("J1", sp["J1"], 1, 1, 0), PlacedPart("R1", sp["R1"], 1, 3, 0, (4, 6)),
                PlacedPart("D1", sp["D1"], 6, 6, 0)])
    lay.conductors = conductors_for(nl, lay)
    for side in ("top", "bottom"):
        svg = render_svg(lay, nl, side)
        assert "rotate(45.0)" in svg
    text = "\n".join(line for st in build_steps(lay, nl) for line in st.lines)
    assert "at an angle, leads 10.8 mm apart" in text and "B4" in text and "E7" in text
