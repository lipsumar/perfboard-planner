from pathlib import Path

import pytest

from perfboard.netlist import SexprError, load_netlist, parse_kicad_netlist, parse_sexpr

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

# Shape of a real KiCad 6+ export (trimmed), including libparts and quoting.
KICAD_REAL = r'''(export (version "E")
  (design
    (source "/home/x/led.kicad_sch")
    (date "2026-11-28T10:00:00")
    (tool "Eeschema 8.0.4")
    (sheet (number "1") (name "/") (tstamps "/")
      (title_block (title) (company) (rev) (date) (source "led.kicad_sch"))))
  (components
    (comp (ref "D1")
      (value "LED")
      (footprint "LED_THT:LED_D5.0mm")
      (fields (field (name "Footprint") "LED_THT:LED_D5.0mm") (field (name "Datasheet") "~"))
      (libsource (lib "Device") (part "LED") (description "Light emitting diode"))
      (property (name "Sheetname") (value "Root"))
      (sheetpath (names "/") (tstamps "/"))
      (tstamps "0b1c"))
    (comp (ref "R1")
      (value "1k")
      (libsource (lib "Device") (part "R") (description "Resistor"))
      (tstamps "0b1d")))
  (libparts
    (libpart (lib "Device") (part "LED")
      (pins (pin (num "1") (name "K") (type "passive")) (pin (num "2") (name "A") (type "passive"))))
    (libpart (lib "Device") (part "R")
      (pins (pin (num "1") (name "~") (type "passive")) (pin (num "2") (name "~") (type "passive")))))
  (nets
    (net (code "1") (name "Net-(D1-A)")
      (node (ref "D1") (pin "2") (pinfunction "A") (pintype "passive"))
      (node (ref "R1") (pin "1") (pintype "passive")))
    (net (code "2") (name "unconnected-(D1-K-Pad1)")
      (node (ref "D1") (pin "1") (pinfunction "K") (pintype "passive")))))
'''

# KiCad 5 style: unquoted atoms.
KICAD5 = '''(export (version D)
  (components
    (comp (ref U1) (value NE555) (libsource (lib Timer) (part NE555)))
    (comp (ref C1) (value 10n) (libsource (lib Device) (part C))))
  (nets
    (net (code 1) (name GND) (node (ref U1) (pin 1)) (node (ref C1) (pin 2)))
    (net (code 2) (name /CV) (node (ref U1) (pin 5)) (node (ref C1) (pin 1)))))
'''


def test_sexpr_basic():
    assert parse_sexpr('(a "b c" (d e) "q\\"x")') == ["a", "b c", ["d", "e"], 'q"x']
    with pytest.raises(SexprError):
        parse_sexpr("(a (b)")


def test_quoted_parens_are_atoms():
    assert parse_sexpr('(name "Net-(D1-A)")') == ["name", "Net-(D1-A)"]


def test_parse_real_kicad_export():
    nl = parse_kicad_netlist(KICAD_REAL)
    assert set(nl.components) == {"D1", "R1"}
    assert nl.components["D1"].footprint == "LED_THT:LED_D5.0mm"
    assert nl.components["D1"].part == "LED"
    assert nl.components["D1"].pins == ["1", "2"]
    assert [n.name for n in nl.nets] == ["Net-(D1-A)", "unconnected-(D1-K-Pad1)"]
    assert len(nl.routable_nets()) == 1


def test_parse_kicad5_unquoted():
    nl = parse_kicad_netlist(KICAD5)
    assert nl.components["U1"].value == "NE555"
    assert nl.pin_net()[("C1", "1")] == "/CV"


def test_unknown_ref_in_net_is_an_error():
    bad = KICAD5.replace("(node (ref C1) (pin 1))", "(node (ref C9) (pin 1))")
    with pytest.raises(SexprError):
        parse_kicad_netlist(bad)


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.net")), ids=lambda p: p.stem)
def test_examples_parse(path):
    nl = load_netlist(path)
    assert nl.components and nl.nets
