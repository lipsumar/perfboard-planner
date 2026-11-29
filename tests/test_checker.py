"""The checker must catch every kind of physical mistake, independently of the router."""
from perfboard.checker import check
from perfboard.layout import Conductor, Layout, PlacedPart
from perfboard.netlist import Component, Net, Netlist
from perfboard.parts import PartSpec


def setup():
    """R1 at (0,0)-(4,0) and R2 at (0,2)-(4,2) on a 6x4 board.
    Nets: A = R1.2 + R2.2 ; B = R1.1 ; C = R2.1."""
    comps = {r: Component(r, "1k", part="R", pins=["1", "2"]) for r in ("R1", "R2")}
    nl = Netlist(comps, [Net("A", [("R1", "2"), ("R2", "2")]), Net("B", [("R1", "1")]),
                         Net("C", [("R2", "1")])])
    spec = lambda r: PartSpec(ref=r, kind="resistor", package="axial", span=4, reach=2)  # noqa: E731
    parts = {"R1": PlacedPart("R1", spec("R1"), 0, 0, 0), "R2": PlacedPart("R2", spec("R2"), 0, 2, 0)}
    return nl, parts


def test_good_layout_passes():
    nl, parts = setup()
    lay = Layout(6, 4, parts, [Conductor("leg", [(4, 0), (4, 1)], "A", ("R1", "2")),
                               Conductor("bridge", [(4, 1), (4, 2)], "A")])
    res = check(lay, nl)
    assert res.ok, res.lines()


def test_missing_connection_detected():
    nl, parts = setup()
    res = check(Layout(6, 4, parts, [Conductor("leg", [(4, 0), (4, 1)], "A", ("R1", "2"))]), nl)
    assert not res.ok and res.missing and "net A" in res.missing[0]


def test_short_detected_even_if_labels_lie():
    nl, parts = setup()
    # A wire labelled "A" that actually touches R2 pin 1 (net C).
    lay = Layout(6, 4, parts, [Conductor("wire", [(4, 0), (4, 1), (3, 1), (2, 1), (1, 1), (0, 1), (0, 2)], "A"),
                               Conductor("bridge", [(4, 1), (4, 2)], "A")])
    res = check(lay, nl)
    assert res.shorts and "C" in res.shorts[0] and "A" in res.shorts[0]


def test_crossing_bare_runs_are_shorts():
    """Two bare runs crossing share a pad -> short; an insulated jumper may cross."""
    refs = ("J1", "J2", "J3", "J4")
    comps = {r: Component(r, "x", part="Conn", pins=["1"]) for r in refs}
    nl = Netlist(comps, [Net("H", [("J1", "1"), ("J2", "1")]), Net("V", [("J3", "1"), ("J4", "1")])])
    spec = lambda r: PartSpec(ref=r, kind="connector", package="sip", pins=1, span=1)  # noqa: E731
    at = {"J1": (0, 2), "J2": (4, 2), "J3": (2, 0), "J4": (2, 4)}
    parts = {r: PlacedPart(r, spec(r), *at[r], 0) for r in refs}
    h = Conductor("wire", [(0, 2), (1, 2), (2, 2), (3, 2), (4, 2)], "H")
    v = Conductor("wire", [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)], "V")
    res = check(Layout(5, 5, parts, [h, v]), nl)
    assert res.shorts and not res.rule_errors
    res = check(Layout(5, 5, parts, [h, Conductor("bridge", [(2, 0), (2, 1)], "V"),
                                      Conductor("jumper", [(2, 1), (2, 3)], "V"),
                                      Conductor("bridge", [(2, 3), (2, 4)], "V")]), nl)
    assert res.ok, res.lines()


def test_rule_violations():
    nl, parts = setup()
    bad = [
        Conductor("leg", [(4, 0), (4, 1), (4, 2), (4, 3)], "A", ("R1", "2")),   # too long (reach 2)
        Conductor("bridge", [(4, 1), (5, 1), (5, 2)], "A"),                      # bridge of 2 steps
        Conductor("wire", [(0, 3), (2, 3)], "X"),                                # not adjacent
        Conductor("jumper", [(4, 2), (5, 3)], "A"),                              # end on a lead
        Conductor("leg", [(5, 0), (5, 1)], "B", ("R1", "1")),                    # not from its hole
        Conductor("wire", [(5, 3), (6, 3)], "X"),                                # off board
    ]
    res = check(Layout(6, 4, parts, bad), nl)
    text = "\n".join(res.rule_errors)
    assert "reach is 2" in text
    assert "exactly two adjacent pads" in text
    assert "adjacent holes" in text
    assert "holds lead" in text
    assert "own hole" in text
    assert "leaves the board" in text


def test_leg_corner_limit():
    nl, parts = setup()
    parts["R1"].spec.reach = 5
    zig = Conductor("leg", [(4, 0), (5, 0), (5, 1), (4, 1)], "A", ("R1", "2"))
    res = check(Layout(6, 4, parts, [zig]), nl)
    assert any("one corner" in e for e in res.rule_errors)


def test_body_collision_detected():
    nl, parts = setup()
    parts["R2"].y = 0
    parts["R2"].x = 1
    res = check(Layout(6, 4, parts, []), nl)
    assert any("collide" in e for e in res.rule_errors)


def test_touching_unused_pad_is_a_short():
    comps = {"U1": Component("U1", "NE555", part="NE555", pins=["1", "2"]),
             "R1": Component("R1", "1k", part="R", pins=["1", "2"])}
    nl = Netlist(comps, [Net("A", [("U1", "1"), ("R1", "1")])])
    u = PartSpec(ref="U1", kind="ic", package="dip", pins=8, reach=0)
    r = PartSpec(ref="R1", kind="resistor", package="axial", span=4, reach=4)
    parts = {"U1": PlacedPart("U1", u, 0, 0, 0), "R1": PlacedPart("R1", r, 5, 0, 0)}
    # U1 pin 8 is at (3,0), unused; a wire from R1.1 (5,0) to U1.1 must not pass over it.
    w = Conductor("wire", [(5, 0), (4, 0), (3, 0), (3, -1)], "A")
    res = check(Layout(10, 5, parts, [w]), nl)
    assert any("U1.pad8" in s for s in res.shorts)


def test_jumper_any_angle_flies_over_everything():
    """An insulated jumper is a straight wire between any two holes: only its ends connect. Here a
    diagonal one crosses the H wire right over one of its holes (C3): no short. One over a part
    body is a warning, not an error; its ends still must be free holes."""
    refs = ("J1", "J2", "J3", "J4")
    comps = {r: Component(r, "x", part="Conn", pins=["1"]) for r in refs}
    nl = Netlist(comps, [Net("H", [("J1", "1"), ("J2", "1")]), Net("V", [("J3", "1"), ("J4", "1")])])
    spec = lambda r: PartSpec(ref=r, kind="connector", package="sip", pins=1, span=1)  # noqa: E731
    at = {"J1": (0, 2), "J2": (4, 2), "J3": (0, 0), "J4": (4, 4)}
    parts = {r: PlacedPart(r, spec(r), *at[r], 0) for r in refs}
    h = Conductor("wire", [(0, 2), (1, 2), (2, 2), (3, 2), (4, 2)], "H")
    v = [Conductor("bridge", [(0, 0), (1, 0)], "V"), Conductor("jumper", [(1, 0), (3, 4)], "V"),
         Conductor("bridge", [(3, 4), (4, 4)], "V")]
    lay = Layout(5, 5, parts, [h] + v)
    res = check(lay, nl)
    assert res.ok and not res.warnings, res.lines()
    assert v[1].length() == 4.47 and lay.stats()["jumper_length"] == 4.47
    # over J1's body: a warning (and this one is dangling)
    lay.conductors.append(Conductor("jumper", [(0, 1), (0, 3)], ""))
    res = check(lay, nl)
    assert res.ok and any("runs over a part body (J1)" in w for w in res.warnings), res.lines()
    # an end on a lead: an error
    lay.conductors[-1] = Conductor("jumper", [(0, 2), (3, 0)], "")
    assert any("already holds lead J1.1" in e for e in check(lay, nl).rule_errors)


def test_planner_examples_never_jump_over_a_body():
    """The planner keeps the stricter rule (router.jumper_ok): no example has that warning."""
    import json
    from pathlib import Path
    from perfboard.cli import layout_from_dict
    from perfboard.netlist import load_netlist
    ex = Path(__file__).resolve().parent.parent / "examples"
    n = 0
    for lay_path in sorted((ex / "out").glob("*/layout.json")):
        name = lay_path.parent.name.split("_edges")[0].split("_pinned")[0]
        res = check(layout_from_dict(json.loads(lay_path.read_text())), load_netlist(ex / f"{name}.net"))
        assert res.ok and not any("over a part body" in w for w in res.warnings), lay_path
        n += 1
    assert n >= 5
