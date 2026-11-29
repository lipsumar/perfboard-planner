"""Generate the KiCad-like example netlists in examples/ (no KiCad on this machine).

Pin numbers follow KiCad's standard symbols:
  R, C, C_Polarized (1 = +), LED (1 = K, 2 = A), D (1 = K, 2 = A),
  BC547 (1 = C, 2 = B, 3 = E), NE555 (1 GND, 2 TRIG, 3 OUT, 4 RESET, 5 CV, 6 THR,
  7 DIS, 8 VCC), L7805 (1 IN, 2 GND, 3 OUT), Conn_01xNN (1..N)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from perfboard.netlist import write_kicad_netlist  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "examples"


def comp(ref, value, part, desc="", lib="Device"):
    return {"ref": ref, "value": value, "part": part, "description": desc, "lib": lib}


EXAMPLES = {
    "led_resistor": (
        [comp("J1", "PWR", "Conn_01x02", "Generic connector", "Connector_Generic"),
         comp("R1", "330", "R", "Resistor"),
         comp("D1", "LED red", "LED", "Light emitting diode")],
        {"VCC": [("J1", "1"), ("R1", "1")],
         "N_LED": [("R1", "2"), ("D1", "2")],
         "GND": [("D1", "1"), ("J1", "2")]},
    ),
    "astable_555": (
        [comp("U1", "NE555P", "NE555P", "Precision Timers, 555 compatible", "Timer"),
         comp("R1", "1k", "R", "Resistor"),
         comp("R2", "10k", "R", "Resistor"),
         comp("R3", "470", "R", "Resistor"),
         comp("C1", "10uF", "C_Polarized", "Polarized capacitor"),
         comp("C2", "10nF", "C", "Unpolarized capacitor"),
         comp("C3", "100nF", "C", "Unpolarized capacitor"),
         comp("D1", "LED", "LED", "Light emitting diode"),
         comp("J1", "9V", "Conn_01x02", "Generic connector", "Connector_Generic")],
        {"VCC": [("J1", "1"), ("U1", "8"), ("U1", "4"), ("R1", "1"), ("C3", "1")],
         "GND": [("J1", "2"), ("U1", "1"), ("C1", "2"), ("C2", "2"), ("C3", "2"), ("D1", "1")],
         "DIS": [("U1", "7"), ("R1", "2"), ("R2", "1")],
         "THR": [("U1", "6"), ("U1", "2"), ("R2", "2"), ("C1", "1")],
         "CV": [("U1", "5"), ("C2", "1")],
         "OUT": [("U1", "3"), ("R3", "1")],
         "LED_A": [("R3", "2"), ("D1", "2")]},
    ),
    "ce_amplifier": (
        [comp("Q1", "BC547", "BC547", "0.1A Ic, 45V Vce, Small Signal NPN Transistor, TO-92", "Transistor_BJT"),
         comp("R1", "47k", "R", "Resistor"),
         comp("R2", "10k", "R", "Resistor"),
         comp("R3", "4k7", "R", "Resistor"),
         comp("R4", "1k", "R", "Resistor"),
         comp("C1", "1uF", "C_Polarized", "Polarized capacitor"),
         comp("C2", "10uF", "C_Polarized", "Polarized capacitor"),
         comp("C3", "47uF", "C_Polarized", "Polarized capacitor"),
         comp("J1", "IN", "Conn_01x02", "Generic connector", "Connector_Generic"),
         comp("J2", "OUT", "Conn_01x02", "Generic connector", "Connector_Generic"),
         comp("J3", "PWR", "Conn_01x02", "Generic connector", "Connector_Generic")],
        {"VCC": [("J3", "1"), ("R1", "1"), ("R3", "1")],
         "GND": [("J3", "2"), ("J1", "2"), ("J2", "2"), ("R2", "2"), ("R4", "2"), ("C3", "2")],
         "IN": [("J1", "1"), ("C1", "2")],
         "BASE": [("C1", "1"), ("R1", "2"), ("R2", "1"), ("Q1", "2")],
         "COLL": [("Q1", "1"), ("R3", "2"), ("C2", "1")],
         "EMIT": [("Q1", "3"), ("R4", "1"), ("C3", "1")],
         "OUT": [("C2", "2"), ("J2", "1")]},
    ),
    "regulator_7805": (
        [comp("J1", "IN 9-12V", "Conn_01x02", "Generic connector", "Connector_Generic"),
         comp("D1", "1N4007", "1N4007", "1000V 1A General Purpose Rectifier Diode", "Diode"),
         comp("C1", "100uF", "C_Polarized", "Polarized capacitor"),
         comp("C2", "330nF", "C", "Unpolarized capacitor"),
         comp("U1", "L7805", "L7805", "Positive 1.5A 35V Linear Regulator, Fixed Output 5V, TO-220", "Regulator_Linear"),
         comp("C3", "100nF", "C", "Unpolarized capacitor"),
         comp("C4", "10uF", "C_Polarized", "Polarized capacitor"),
         comp("R1", "1k", "R", "Resistor"),
         comp("D2", "LED green", "LED", "Light emitting diode"),
         comp("J2", "OUT 5V", "Conn_01x02", "Generic connector", "Connector_Generic")],
        {"VIN": [("J1", "1"), ("D1", "2")],
         "VRAW": [("D1", "1"), ("C1", "1"), ("C2", "1"), ("U1", "1")],
         "GND": [("J1", "2"), ("C1", "2"), ("C2", "2"), ("U1", "2"), ("C3", "2"), ("C4", "2"),
                 ("D2", "1"), ("J2", "2")],
         "5V": [("U1", "3"), ("C3", "1"), ("C4", "1"), ("R1", "1"), ("J2", "1")],
         "LED_A": [("R1", "2"), ("D2", "2")]},
    ),
}


def main():
    OUT.mkdir(exist_ok=True)
    for name, (comps, nets) in EXAMPLES.items():
        text = write_kicad_netlist(comps, nets, source=f"{name}.kicad_sch")
        (OUT / f"{name}.net").write_text(text, encoding="utf-8")
        print(f"wrote examples/{name}.net")


if __name__ == "__main__":
    main()
