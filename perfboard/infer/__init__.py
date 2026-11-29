"""Pluggable inference of physical part data + the editable parts.json cache.

Rule: an entry already present in parts.json always wins. A component is
(re-)inferred only if it is missing from the file, or if its fingerprint
(value/symbol/footprint) changed and the entry isn't marked "confirmed"."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from ..netlist import Component, Netlist
from ..parts import PartSpec
from .claude import ClaudeInferrer
from .heuristic import infer_heuristic

__all__ = ["Inferrer", "HeuristicInferrer", "ClaudeInferrer", "resolve_parts",
           "fingerprint", "make_inferrer"]


class Inferrer(Protocol):
    def infer(self, comps: list[Component]) -> dict[str, PartSpec]: ...


class HeuristicInferrer:
    def infer(self, comps: list[Component]) -> dict[str, PartSpec]:
        return {c.ref: infer_heuristic(c) for c in comps}


def make_inferrer(mode: str = "auto", log=None) -> Inferrer:
    """mode: 'auto' (Claude if ANTHROPIC_API_KEY is set, else heuristic),
    'claude' or 'heuristic'."""
    if mode == "heuristic" or (mode == "auto" and not ClaudeInferrer.available()):
        return HeuristicInferrer()
    return ClaudeInferrer(log=log)


def fingerprint(c: Component) -> str:
    return f"{c.value}|{c.lib}:{c.part}|{c.footprint}|pins={','.join(c.pins)}"


def resolve_parts(netlist: Netlist, parts_path: str | Path | None, inferrer: Inferrer,
                  reinfer: bool = False) -> tuple[dict[str, PartSpec], dict[str, str]]:
    """Returns (specs by ref, status by ref: 'file' | 'inferred' | 're-inferred').
    Writes the merged result back to parts_path (if given)."""
    existing: dict[str, dict] = {}
    path = Path(parts_path) if parts_path else None
    if path and path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        existing = {d["ref"]: d for d in data.get("parts", [])}

    specs: dict[str, PartSpec] = {}
    status: dict[str, str] = {}
    todo: list[Component] = []
    for ref, comp in netlist.components.items():
        d = existing.get(ref)
        if d is not None:
            stale = d.get("fingerprint") != fingerprint(comp)
            user_owned = d.get("confirmed") or d.get("source") == "user" or _edited(d)
            if user_owned or not (stale or reinfer):
                spec = PartSpec.from_dict(d)
                if _edited(d):
                    spec.source = "user"
                specs[ref] = spec
                status[ref] = "file"
                continue
            status[ref] = "re-inferred"
        else:
            status[ref] = "inferred"
        todo.append(comp)

    if todo:
        for ref, spec in inferrer.infer(todo).items():
            spec.fingerprint = fingerprint(netlist.components[ref])
            specs[ref] = spec

    if path:
        ordered = [specs[r].to_dict() for r in netlist.components]
        for d in ordered:
            d["_inferred"] = _signature(d)
        path.write_text(json.dumps({"_help": HELP, "parts": ordered}, indent=1) + "\n",
                        encoding="utf-8")
    return specs, status


HELP = ("Physical data per component, inferred automatically. Edit freely: entries in this "
        "file always win over inference. Set \"confirmed\": true to keep an entry even if the "
        "netlist value changes. Units are 2.54 mm grid steps. 'reach' = how far a lead can be "
        "bent along the back. 'span_options' (axial only) = lead spacings the planner may choose "
        "from, 1 = standing upright; [] = always 'span'. 'lead_span_mm' (optional, two-lead axial/radial) "
        "= [min, max] distance in mm between the two holes when the part is placed at an angle in "
        "the manual editor. Packages: axial, radial, to92, to220, "
        "dip, sip, custom.")

_SIG_FIELDS = ("kind", "package", "pins", "span", "row_spacing", "body_mm", "reach",
               "reach_per_pin", "pin_map", "custom_pins")
_SIG_OPTIONAL = ("span_options", "lead_span_mm")


def _signature(d: dict) -> str:
    sig = {k: d.get(k) for k in _SIG_FIELDS}
    for k in _SIG_OPTIONAL:  # newer fields: only when present, so older files still match
        if k in d:
            sig[k] = d[k]
    return json.dumps(sig, sort_keys=True)


def _edited(d: dict) -> bool:
    """True if the user changed geometry fields since we wrote the entry."""
    sig = d.get("_inferred")
    return sig is not None and sig != _signature(d)
