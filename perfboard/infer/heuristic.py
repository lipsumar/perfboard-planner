"""Offline rule-based inference of physical part data from ref/value/part names."""
from __future__ import annotations

import re

from ..netlist import Component
from ..parts import GRID_MM, PartSpec

_TO220 = re.compile(r"^(L?M?78\d\d|L?M?79\d\d|LM317|LM337|TIP\d+|IRF\w+|IRL\w+|BD\d+|LM338|7[89]\d\d)", re.I)
_TO92_REG = re.compile(r"^(L?78L\d\d|L?79L\d\d|LM?385|TL431|LM335|DS18B20|LP2950)", re.I)
_TO92 = re.compile(r"^(BC\d+|2N\d+|2SC\d+|2SA\d+|PN\d+|MPSA?\d+|J\d+|BS1\d+|BS2\d+|S90\d\d|S80\d\d)", re.I)
_REGULATOR = re.compile(r"(78\d\d|79\d\d|LM317|LM337|1117|regulator)", re.I)


def parse_capacitance(value: str) -> float | None:
    """'10uF' -> 1e-5, '100n' -> 1e-7, '4u7' -> 4.7e-6. None if not a capacitance."""
    v = value.strip().replace("µ", "u").replace("μ", "u")
    m = re.match(r"^(\d+(?:[.,]\d+)?)\s*([pnumPNUM])?([0-9]*)\s*[fF]?", v)
    if not m:
        return None
    num = float(m.group(1).replace(",", "."))
    unit = (m.group(2) or "").lower()
    if m.group(3) and unit:
        num = float(f"{m.group(1)}.{m.group(3)}")
    scale = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "": 1e-6 if num < 1 else 1e-12}[unit]
    return num * scale


def _footprint_hints(fp: str) -> dict:
    """Extract package hints from a KiCad footprint name, if one was given."""
    out = {}
    if not fp:
        return out
    f = fp.lower()
    m = re.search(r"dip-(\d+)", f)
    if m:
        out["package"] = "dip"
        out["pins"] = int(m.group(1))
        out["row_spacing"] = 6 if "w15.24" in f else 3
    elif "to-92" in f:
        out["package"] = "to92"
    elif "to-220" in f:
        out["package"] = "to220"
    elif "axial" in f:
        out["package"] = "axial"
    elif "radial" in f or "_disc" in f or "cp_radial" in f:
        out["package"] = "radial"
    elif "pinheader" in f or "pinsocket" in f or "terminalblock" in f:
        out["package"] = "sip"
        m2 = re.search(r"_1x(\d+)", f)
        if m2:
            out["pins"] = int(m2.group(1))
    m = re.search(r"_p(\d+(?:\.\d+)?)mm", f)
    if m:
        out["span"] = max(1, round(float(m.group(1)) / GRID_MM))
    m = re.search(r"_d(\d+(?:\.\d+)?)mm", f)
    if m:
        out["body_mm"] = float(m.group(1))
    return out


def _ref_prefix(ref: str) -> str:
    m = re.match(r"^[A-Za-z_]+", ref)
    return (m.group(0) if m else "").upper()


def infer_heuristic(comp: Component) -> PartSpec:
    prefix = _ref_prefix(comp.ref)
    part = (comp.part or "").strip()
    value = (comp.value or "").strip()
    text = f"{part} {value} {comp.description}".lower()
    numeric = [int(p) for p in comp.pins if p.isdigit()]
    npins = max([len(comp.pins), 1] + numeric)
    spec = PartSpec(ref=comp.ref, pins=npins, source="heuristic")
    notes = []

    def two_pin(kind, package, span, reach, height, body=0.0, polarized=False, labels=None):
        spec.kind, spec.package, spec.pins, spec.span = kind, package, 2, span
        spec.reach, spec.height, spec.body_mm, spec.polarized = reach, height, body, polarized
        spec.pin_labels = labels or {}

    is_led = prefix in ("LED",) or "led" in part.lower() or re.search(r"\bled\b", text)
    if prefix in ("R",) and npins <= 2:
        two_pin("resistor", "axial", 4, 4, 1)
        spec.span_options = [4, 3, 1]
        spec.confidence = "high"
        notes.append("1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright")
    elif is_led and npins == 2:
        two_pin("led", "radial", 1, 3, 3, body=5.0, polarized=True, labels={"1": "K", "2": "A"})
        spec.confidence = "high"
        notes.append("5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side)")
    elif prefix in ("D", "Z", "ZD") and npins == 2:
        two_pin("diode", "axial", 4, 4, 1, polarized=True, labels={"1": "K", "2": "A"})
        spec.span_options = [4, 3, 1]
        spec.confidence = "high"
        notes.append("axial diode; pin 1 = cathode (stripe); flat or standing upright")
    elif prefix in ("C",) and npins == 2:
        farads = parse_capacitance(value)
        polar = (re.search(r"(?<!un)(?<!non)(?<!non-)\bpolari[sz]ed", text) is not None
                 or part.upper() in ("CP", "C_POLARIZED", "CP1", "CP_SMALL", "C_POLARIZED_SMALL")
                 or "elec" in text or (farads is not None and farads >= 1e-6))
        if polar:
            f = farads or 1e-5
            body = 5.0 if f <= 22e-6 else 6.3 if f <= 100e-6 else 8.0 if f <= 470e-6 else 10.0
            span = 1 if f <= 220e-6 else 2
            two_pin("electrolytic", "radial", span, 3, 4, body=body, polarized=True,
                    labels={"1": "+", "2": "-"})
            spec.confidence = "high" if farads else "medium"
            notes.append(f"radial electrolytic, ~{body} mm body; pin 1 = +")
        else:
            two_pin("capacitor", "radial", 1, 3, 2, body=4.0)
            spec.confidence = "high" if farads is not None else "medium"
            notes.append("ceramic/film radial, 2.54 mm")
    elif prefix in ("L",) and npins == 2:
        two_pin("inductor", "axial", 4, 4, 1)
        spec.confidence = "medium"
    elif prefix in ("Y", "X", "XTAL") and npins == 2:
        two_pin("crystal", "radial", 2, 2, 3, body=4.0)
        notes.append("HC-49 crystal, 4.88 mm")
    elif prefix in ("RV", "VR", "POT", "TR") or "potentiometer" in text or "trimmer" in text:
        spec.kind, spec.package, spec.pins, spec.span = "pot", "sip", max(npins, 3), 2
        spec.reach, spec.height = 0, 5
        notes.append("pot/trimmer modelled as 3 inline pins at 5.08 mm")
    elif prefix in ("Q", "T") or _TO92.match(value) or _TO92.match(part):
        name = value or part
        if _TO220.match(name) or _TO220.match(part):
            spec.kind, spec.package, spec.pins, spec.reach, spec.height = "transistor", "to220", 3, 1, 4
        else:
            spec.kind, spec.package, spec.pins, spec.reach, spec.height = "transistor", "to92", 3, 2, 3
        if re.match(r"^BC\d", name, re.I):
            spec.pin_labels = {"1": "C", "2": "B", "3": "E"}
            spec.confidence = "high"
        elif re.match(r"^2N(3904|3906|2222)", name, re.I):
            spec.pin_labels = {"1": "E", "2": "B", "3": "C"}
            spec.confidence = "high"
        else:
            spec.confidence = "medium"
            notes.append("check the pinout against the datasheet")
    elif prefix in ("U", "IC") and npins == 3 and (_TO92_REG.match(value) or _TO92_REG.match(part)):
        spec.kind, spec.package, spec.pins, spec.reach, spec.height = "regulator", "to92", 3, 2, 3
        spec.confidence = "medium"
    elif prefix in ("U", "IC", "VR") and npins <= 3 and (_TO220.match(value) or _TO220.match(part)
                                                          or _REGULATOR.search(text)):
        spec.kind, spec.package, spec.pins, spec.reach, spec.height = "regulator", "to220", 3, 1, 4
        spec.pin_labels = ({"1": "IN", "2": "GND", "3": "OUT"} if re.search(r"78\d\d", text)
                           else {"1": "ADJ", "2": "OUT", "3": "IN"} if re.search(r"lm317", text) else {})
        spec.confidence = "high" if spec.pin_labels else "medium"
        notes.append("TO-220 standing upright")
    elif prefix in ("U", "IC"):
        n = npins + (npins % 2)
        for std in (4, 6, 8, 14, 16, 18, 20, 24, 28, 40):
            if std >= n:
                n = std
                break
        spec.kind, spec.package, spec.pins, spec.row_spacing = "ic", "dip", n, 6 if n >= 32 else 3
        spec.reach, spec.height = 0, 2
        spec.confidence = "high" if re.search(r"555|741|358|324|4\d{3}|74\w+|tl0\d\d|ne5532|lm386|atmega|attiny|pic", text) else "medium"
        notes.append(f"DIP-{n} (use a socket); pins can't be bent")
    elif prefix in ("J", "P", "CN", "CON", "X", "BT", "F", "SW", "S", "K"):
        spec.kind = "switch" if prefix in ("SW", "S") else "connector"
        terminal = "screw" in text or "terminal" in text
        spec.package, spec.pins, spec.span = "sip", npins, 2 if terminal else 1
        spec.reach, spec.height = 0, 5
        spec.confidence = "medium"
        notes.append("screw terminal, 5.08 mm" if terminal else "pin header, 2.54 mm")
    else:
        if npins == 2:
            two_pin("other", "axial", 3, 2, 3)
        else:
            spec.kind, spec.package, spec.pins, spec.span, spec.reach = "other", "sip", npins, 1, 0
        spec.confidence = "low"
        notes.append("unknown part type: guessed, please check")

    # A footprint name in the netlist, when present, overrides the guesses.
    hints = _footprint_hints(comp.footprint)
    for k, v in hints.items():
        setattr(spec, k, v)
    if hints:
        notes.append(f"from footprint {comp.footprint}")
    if spec.package == "dip" and spec.pins % 2:
        spec.pins += 1

    # Netlist pins that aren't plain 1..n (e.g. "A"/"K") are mapped by order.
    pads = [str(i + 1) for i in range(spec.pins)]
    nonnum = [p for p in comp.pins if not p.isdigit()]
    if nonnum:
        free = [p for p in pads if p not in comp.pins]
        for p, pad in zip(nonnum, free):
            spec.pin_map[p] = pad
        notes.append("non-numeric pins mapped by order: " + ", ".join(f"{k}->{v}" for k, v in spec.pin_map.items()))
    spec.notes = "; ".join(notes)
    spec.validate()
    return spec
