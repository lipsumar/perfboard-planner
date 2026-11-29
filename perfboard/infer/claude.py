"""Claude-backed inference of physical part data.

The API key is read from the ANTHROPIC_API_KEY environment variable by the
Anthropic SDK; it is never stored by this program. Any failure (no key, network,
refusal, invalid answer) falls back to the offline heuristic per component."""
from __future__ import annotations

import json
import os
import sys

from ..netlist import Component
from ..parts import KINDS, PACKAGES, PartSpec
from .heuristic import infer_heuristic

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """You are an electronics assembly expert helping plan a hand-built \
perfboard (bare 2.54 mm grid, isolated round pads, through-hole parts only).
For every component you are given (reference, value, KiCad symbol, description, optional \
footprint name, netlist pin numbers), return the physical data needed to place and wire it:
- package: axial (2 leads, lying flat), radial (2 leads, standing), to92, to220, dip, sip \
(single row: headers, terminals, pots), or custom.
- pins: total physical pin count (DIP: the full package, e.g. 8 for a 555).
- span: lead spacing in grid units (1 unit = 2.54 mm) for axial/radial, or the pitch for sip. \
A 1/4 W resistor lying flat is 4; a 5 mm LED or a small ceramic cap is 1; a 5.08 mm screw \
terminal is 2.
- span_options: for axial resistors and small diodes, the lead spacings that work for this \
part, preferred first; 1 means standing upright (e.g. [4, 3, 1] for a 1/4 W resistor). \
Empty for other packages or for parts that must lie flat (large power resistors).
- row_spacing: DIP row distance in grid units (3 = 7.62 mm, 6 = 15.24 mm).
- body_mm: body diameter for radial parts or body length for axial parts, 0 if unsure.
- reach: how many grid steps each lead can realistically be bent flat along the back of the \
board after going through its hole (long leads of resistors/diodes: about 4; LEDs and radial \
caps: about 3; TO-92: 2; TO-220: 1; IC, header and pot pins: 0).
- height: assembly order class, 1 = flattest (axial parts), 2 = IC sockets, 3 = small \
upright parts, 4 = electrolytics/TO-220, 5 = connectors, pots.
- polarized, and pin_labels giving the function of physical pins (e.g. LED 1=K 2=A, \
electrolytic 1=+, BC547 1=C 2=B 3=E). Assume KiCad's standard pin numbering matches the \
standard footprint pad order.
- confidence (low/medium/high) and a short note on anything the builder must check.
Answer for every component, using exactly the reference given."""

_PART_SCHEMA = {
    "type": "object",
    "properties": {
        "ref": {"type": "string"},
        "kind": {"type": "string", "enum": list(KINDS)},
        "package": {"type": "string", "enum": list(PACKAGES)},
        "pins": {"type": "integer"},
        "span": {"type": "integer"},
        "span_options": {"type": "array", "items": {"type": "integer"}},
        "row_spacing": {"type": "integer"},
        "body_mm": {"type": "number"},
        "reach": {"type": "integer"},
        "height": {"type": "integer"},
        "polarized": {"type": "boolean"},
        "pin_labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"pin": {"type": "string"}, "label": {"type": "string"}},
                "required": ["pin", "label"],
                "additionalProperties": False,
            },
        },
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "notes": {"type": "string"},
    },
    "required": ["ref", "kind", "package", "pins", "span", "span_options", "row_spacing", "body_mm", "reach",
                 "height", "polarized", "pin_labels", "confidence", "notes"],
    "additionalProperties": False,
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {"parts": {"type": "array", "items": _PART_SCHEMA}},
    "required": ["parts"],
    "additionalProperties": False,
}


def _component_payload(comps: list[Component]) -> str:
    return json.dumps([
        {"ref": c.ref, "value": c.value, "symbol": f"{c.lib}:{c.part}".strip(":"),
         "description": c.description, "footprint": c.footprint or None, "netlist_pins": c.pins}
        for c in comps], indent=1)


def _sanity(spec: PartSpec, comp: Component) -> PartSpec:
    """Clamp clearly implausible values; validate the geometry."""
    spec.reach = max(0, min(spec.reach, 8))
    spec.height = max(1, min(spec.height, 5))
    spec.span = max(1, min(spec.span, 12))
    if spec.package != "axial":
        spec.span_options = []
    spec.span_options = [max(1, min(int(s), 12)) for s in spec.span_options]
    if spec.package == "dip" and spec.pins % 2:
        spec.pins += 1
    if spec.pins < len([p for p in comp.pins if p.isdigit()]):
        raise ValueError("fewer pins than the netlist uses")
    spec.validate()
    return spec


class ClaudeInferrer:
    """Infers PartSpecs with one structured-output Messages API call.

    `client` may be injected (tests use a mock). By default an anthropic.Anthropic()
    client is created lazily; it reads ANTHROPIC_API_KEY from the environment."""

    def __init__(self, client=None, model: str = MODEL, log=None):
        self._client = client
        self.model = model
        self.log = log or (lambda msg: print(msg, file=sys.stderr))

    @staticmethod
    def available() -> bool:
        return bool(os.environ.get("ANTHROPIC_API_KEY"))

    def _get_client(self):
        if self._client is None:
            import anthropic  # optional dependency, imported only when used
            self._client = anthropic.Anthropic()
        return self._client

    def _call(self, comps: list[Component]) -> list[dict]:
        client = self._get_client()
        response = client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low",
                           "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content":
                       "Components of the circuit:\n" + _component_payload(comps)}],
        )
        if getattr(response, "stop_reason", None) in ("refusal", "max_tokens"):
            raise RuntimeError(f"Claude stopped: {response.stop_reason}")
        text = next(b.text for b in response.content if getattr(b, "type", "") == "text")
        return json.loads(text)["parts"]

    def infer(self, comps: list[Component]) -> dict[str, PartSpec]:
        out: dict[str, PartSpec] = {}
        answers: dict[str, dict] = {}
        if comps:
            try:
                answers = {a.get("ref"): a for a in self._call(comps)}
            except Exception as exc:  # noqa: BLE001 - any failure -> offline fallback
                self.log(f"Claude inference failed ({type(exc).__name__}: {exc}); "
                         "using the offline heuristic")
        for comp in comps:
            a = answers.get(comp.ref)
            if a is not None:
                try:
                    d = dict(a)
                    d["pin_labels"] = {str(x["pin"]): x["label"] for x in d.get("pin_labels", [])}
                    d.update(ref=comp.ref, source="claude")
                    spec = _sanity(PartSpec.from_dict(d), comp)
                    # Keep the heuristic's mapping of non-numeric netlist pins.
                    spec.pin_map = infer_heuristic(comp).pin_map
                    out[comp.ref] = spec
                    continue
                except Exception as exc:  # noqa: BLE001
                    self.log(f"{comp.ref}: invalid answer from Claude ({exc}); using heuristic")
            out[comp.ref] = infer_heuristic(comp)
        return out
