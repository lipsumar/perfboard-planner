"""Router / planner features: bus rail, upright parts, span options, cost model."""
import pytest

from perfboard.checker import check
from perfboard.infer import _edited, _signature
from perfboard.layout import PlacedPart
from perfboard.netlist import Component, Net, Netlist
from perfboard.parts import PartSpec, footprint
from perfboard.planner import _Cand, _Planner
from perfboard.router import route, score


def _pins(*names):
    spec = {n: PartSpec(ref=n, kind="connector", package="sip", pins=1, span=1, reach=0) for n in names}
    comps = {n: Component(n, "x", pins=["1"]) for n in names}
    return spec, comps


def test_bus_rail_is_used_and_trimmed():
    """Four GND pins one row above the bottom edge: with a bus the rail joins them,
    and it is cut down to the stretch between the outer pins."""
    names = ["G1", "G2", "G3", "G4"]
    spec, comps = _pins(*names)
    nl = Netlist(comps, [Net("GND", [(n, "1") for n in names])])
    parts = {n: PlacedPart(n, spec[n], 1 + 2 * i, 2, 0) for i, n in enumerate(names)}
    rail = ("GND", [(x, 3) for x in range(10)])
    res = route(nl, parts, 10, 4, bus=rail)
    assert check(res.layout, nl).ok, check(res.layout, nl).lines()
    wires = [c for c in res.layout.conductors if c.kind == "wire"]
    assert len(wires) == 1
    xs = sorted(h[0] for h in wires[0].path)
    assert xs[0] >= 1 and xs[-1] <= 7 and all(h[1] == 3 for h in wires[0].path)


def test_bus_rail_stops_at_foreign_pads():
    """A rail never runs over another net's pad: it is clipped to a free stretch."""
    spec, comps = _pins("A", "B", "X", "Y")
    nl = Netlist(comps, [Net("GND", [("A", "1"), ("B", "1")]), Net("S", [("X", "1"), ("Y", "1")])])
    pos = {"A": (1, 2), "B": (3, 2), "X": (5, 3), "Y": (5, 0)}
    parts = {r: PlacedPart(r, spec[r], x, y, 0) for r, (x, y) in pos.items()}
    res = route(nl, parts, 9, 4, bus=("GND", [(x, 3) for x in range(9)]))
    assert check(res.layout, nl).ok, check(res.layout, nl).lines()
    for c in res.layout.conductors:
        if c.net == "GND":
            assert (5, 3) not in c.path and all(h[0] < 5 for h in c.path)


def test_upright_footprint_and_span_options():
    flat = PartSpec(ref="R1", kind="resistor", package="axial", span=4, reach=4, span_options=[4, 3, 1])
    assert flat.span_choices() == [4, 3, 1] and not flat.upright
    up = PartSpec(ref="R1", kind="resistor", package="axial", span=1, reach=4)
    fp = footprint(up)
    assert up.upright and fp.pads == {"1": (0, 0), "2": (1, 0)} and fp.body[0] == "circle"
    with pytest.raises(ValueError):
        PartSpec.from_dict({"ref": "C1", "package": "radial", "span": 1, "span_options": [1, 2]})
    with pytest.raises(ValueError):
        PartSpec.from_dict({"ref": "R1", "package": "axial", "span": 4, "span_options": [0]})


def test_planner_spec_for_span_is_upright_and_taller():
    spec = PartSpec(ref="R1", kind="resistor", package="axial", span=4, reach=4, height=1,
                    span_options=[4, 3, 1])
    nl = Netlist({"R1": Component("R1", "1k", pins=["1", "2"])}, [])
    p = _Planner(nl, {"R1": spec}, 1, None)
    s1 = p.spec("R1", 1)
    assert s1.upright and s1.height >= 3 and spec.span == 4   # the original is untouched
    assert p.spec("R1", 1) is s1                               # cached
    parts, W, H = p.build(_Cand({"R1": (5, 5, 0)}, {"R1": 1}, 1, None))
    assert parts["R1"].pads() == {"1": (1, 1), "2": (2, 1)}


def test_old_parts_files_are_not_flagged_as_edited():
    """Entries written before span_options existed keep matching their signature."""
    d = {"kind": "resistor", "package": "axial", "pins": 2, "span": 4, "reach": 4}
    d["_inferred"] = _signature(d)
    assert not _edited(d)
    d2 = dict(d, span_options=[4, 1])
    assert _edited(d2)


def test_cost_prefers_bridges_and_legs_over_wire():
    """Two pads three holes apart on a free board: a leg bend plus a bridge or two
    beat a bare wire, and no jumper is used."""
    spec = {r: PartSpec(ref=r, kind="resistor", package="axial", span=4, reach=1) for r in ("R1", "R2")}
    comps = {r: Component(r, "1k", pins=["1", "2"]) for r in ("R1", "R2")}
    nl = Netlist(comps, [Net("A", [("R1", "2"), ("R2", "1")])])
    parts = {"R1": PlacedPart("R1", spec["R1"], 0, 1, 0), "R2": PlacedPart("R2", spec["R2"], 7, 1, 0)}
    res = route(nl, parts, 12, 3)
    kinds = sorted(c.kind for c in res.layout.conductors)
    assert "wire" not in kinds and "jumper" not in kinds, kinds
    assert check(res.layout, nl).ok
    assert score(res.layout) < 20
