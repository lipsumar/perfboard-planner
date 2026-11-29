"""The physical layout: placed parts + back-side conductors + jumpers."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .netlist import Netlist
from .parts import (GRID_MM, PartSpec, footprint, free_footprint, hole_name, placed_body_cells,
                    placed_pads, shape_bounds, world_lead, world_shape)

Hole = tuple[int, int]

KINDS = ("leg", "bridge", "wire", "jumper")


@dataclass
class PlacedPart:
    ref: str
    spec: PartSpec
    x: int
    y: int
    rot: int
    to: Hole | None = None   # free two-lead part: the hole of pad 2 (any angle; rot is ignored)

    def __post_init__(self):
        if self.to is not None:
            self.to = (int(self.to[0]), int(self.to[1]))
            if not self.spec.can_angle():
                raise ValueError(f"{self.ref}: only two-lead axial/radial parts can have their "
                                 "leads in any two holes")
            if self.to == (self.x, self.y):
                raise ValueError(f"{self.ref}: both leads in the same hole")

    @property
    def free(self) -> bool:
        return self.to is not None

    @property
    def r(self) -> int:
        """Effective rotation (a free part's geometry is not rotated)."""
        return 0 if self.to is not None else self.rot

    @property
    def fp(self):
        key = (id(self.spec), self.spec.span, self.spec.package, self.spec.body_mm, self.to)
        if getattr(self, "_fp_key", None) != key:
            fp = (free_footprint(self.spec, self.to[0] - self.x, self.to[1] - self.y)
                  if self.to is not None else footprint(self.spec))
            self._fp, self._fp_key = fp, key
        return self._fp

    def span_mm(self) -> float:
        """Distance between the two lead holes (two-lead parts)."""
        (x0, y0), (x1, y1) = self.pads()["1"], self.pads()["2"]
        dx, dy = x1 - x0, y1 - y0
        return math.sqrt(dx * dx + dy * dy) * GRID_MM

    def pads(self) -> dict[str, Hole]:
        return placed_pads(self.fp, self.x, self.y, self.r)

    def shape(self) -> tuple:
        """Body collision shape in board grid coordinates."""
        return world_shape(self.fp, self.x, self.y, self.r)

    def lead(self) -> tuple | None:
        """Flat axial parts: the lead line pad 1 -> pad 2 lying on the top side."""
        return world_lead(self.fp, self.x, self.y, self.r)

    def bounds(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = shape_bounds(self.shape())
        pads = list(self.pads().values())
        return (min([x0] + [p[0] for p in pads]), min([y0] + [p[1] for p in pads]),
                max([x1] + [p[0] for p in pads]), max([y1] + [p[1] for p in pads]))

    def body_cells(self) -> set[Hole]:
        """Holes under the body (and, for a free axial part, under its lying leads)."""
        return placed_body_cells(self.fp, self.x, self.y, self.r)


@dataclass
class Conductor:
    kind: str                     # leg | bridge | wire | jumper
    path: list[Hole]              # holes in order; jumper: exactly its 2 ends (any angle)
    net: str = ""                 # informational label (the checker ignores it)
    pin: tuple[str, str] | None = None  # legs: (ref, netlist pin)

    def edges(self):
        return list(zip(self.path, self.path[1:]))

    def length(self) -> int | float:
        """Holes stepped (leg, bridge, wire); a jumper: its straight length in holes (an int
        along a row or column, else rounded to 0.01)."""
        if self.kind == "jumper":
            (x0, y0), (x1, y1) = self.path
            dx, dy = x0 - x1, y0 - y1
            if dx == 0 or dy == 0:
                return abs(dx) + abs(dy)
            return round(math.sqrt(dx * dx + dy * dy), 2)
        return len(self.path) - 1

    def corners(self) -> int:
        n = 0
        for a, b, c in zip(self.path, self.path[1:], self.path[2:]):
            if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                n += 1
        return n

    def describe(self) -> str:
        return " -> ".join(hole_name(*h) for h in self.path)


def _total(lengths) -> int | float:
    """Sum in list order; an int while every length is one, else rounded to 0.01."""
    t = sum(lengths)
    return t if isinstance(t, int) else round(t, 2)


@dataclass
class Layout:
    width: int
    height: int
    parts: dict[str, PlacedPart]
    conductors: list[Conductor] = field(default_factory=list)
    unrouted: list[str] = field(default_factory=list)  # router's own report

    def pin_holes(self, netlist: Netlist) -> dict[tuple[str, str], Hole]:
        """(ref, netlist pin) -> hole."""
        out = {}
        for ref, comp in netlist.components.items():
            pp = self.parts[ref]
            pads = pp.pads()
            for pin in comp.pins:
                out[(ref, pin)] = pads[pp.spec.pad_for(pin)]
        return out

    def lead_holes(self) -> dict[Hole, tuple[str, str]]:
        """Every hole that holds a component lead -> (ref, pad)."""
        out = {}
        for ref, pp in self.parts.items():
            for pad, h in pp.pads().items():
                out.setdefault(h, (ref, pad))
        return out

    def stats(self) -> dict:
        by = {k: [c for c in self.conductors if c.kind == k] for k in KINDS}
        return {
            "board": f"{self.width} x {self.height} holes "
                     f"({self.width * 2.54:.1f} x {self.height * 2.54:.1f} mm)",
            "width": self.width, "height": self.height,
            "leg_bends": len(by["leg"]),
            "solder_bridges": len(by["bridge"]),
            "bare_wires": len(by["wire"]),
            "bare_wire_length": sum(c.length() for c in by["wire"]),
            "jumpers": len(by["jumper"]),
            "jumper_length": _total(c.length() for c in by["jumper"]),
        }

    def to_dict(self) -> dict:
        return {
            "width": self.width, "height": self.height,
            "parts": [{"ref": p.ref, "x": p.x, "y": p.y, "rot": p.rot * 90,
                       **({"to": list(p.to)} if p.to is not None else {}),
                       "pads": {k: hole_name(*v) for k, v in p.pads().items()},
                       "spec": p.spec.to_dict()} for p in self.parts.values()],
            "conductors": [{"kind": c.kind, "net": c.net, "pin": list(c.pin) if c.pin else None,
                            "path": [list(h) for h in c.path],
                            "holes": [hole_name(*h) for h in c.path]} for c in self.conductors],
            "unrouted": self.unrouted,
            "stats": self.stats(),
        }
