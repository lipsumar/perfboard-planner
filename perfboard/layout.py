"""The physical layout: placed parts + back-side conductors + jumpers."""
from __future__ import annotations

from dataclasses import dataclass, field

from .netlist import Netlist
from .parts import (PartSpec, footprint, hole_name, placed_body_cells, placed_pads,
                    shape_bounds, world_shape)

Hole = tuple[int, int]

KINDS = ("leg", "bridge", "wire", "jumper")


@dataclass
class PlacedPart:
    ref: str
    spec: PartSpec
    x: int
    y: int
    rot: int

    @property
    def fp(self):
        key = (id(self.spec), self.spec.span, self.spec.package)
        if getattr(self, "_fp_key", None) != key:
            self._fp, self._fp_key = footprint(self.spec), key
        return self._fp

    def pads(self) -> dict[str, Hole]:
        return placed_pads(self.fp, self.x, self.y, self.rot)

    def shape(self) -> tuple:
        """Body collision shape in board grid coordinates."""
        return world_shape(self.fp, self.x, self.y, self.rot)

    def bounds(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = shape_bounds(self.shape())
        pads = list(self.pads().values())
        return (min([x0] + [p[0] for p in pads]), min([y0] + [p[1] for p in pads]),
                max([x1] + [p[0] for p in pads]), max([y1] + [p[1] for p in pads]))

    def body_cells(self) -> set[Hole]:
        return placed_body_cells(self.fp, self.x, self.y, self.rot)


@dataclass
class Conductor:
    kind: str                     # leg | bridge | wire | jumper
    path: list[Hole]              # holes in order; jumper: exactly its 2 ends
    net: str = ""                 # informational label (the checker ignores it)
    pin: tuple[str, str] | None = None  # legs: (ref, netlist pin)

    def edges(self):
        return list(zip(self.path, self.path[1:]))

    def length(self) -> int:
        if self.kind == "jumper":
            (x0, y0), (x1, y1) = self.path
            return abs(x0 - x1) + abs(y0 - y1)
        return len(self.path) - 1

    def corners(self) -> int:
        n = 0
        for a, b, c in zip(self.path, self.path[1:], self.path[2:]):
            if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                n += 1
        return n

    def describe(self) -> str:
        return " -> ".join(hole_name(*h) for h in self.path)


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
            "jumper_length": sum(c.length() for c in by["jumper"]),
        }

    def to_dict(self) -> dict:
        return {
            "width": self.width, "height": self.height,
            "parts": [{"ref": p.ref, "x": p.x, "y": p.y, "rot": p.rot * 90,
                       "pads": {k: hole_name(*v) for k, v in p.pads().items()},
                       "spec": p.spec.to_dict()} for p in self.parts.values()],
            "conductors": [{"kind": c.kind, "net": c.net, "pin": list(c.pin) if c.pin else None,
                            "path": [list(h) for h in c.path],
                            "holes": [hole_name(*h) for h in c.path]} for c in self.conductors],
            "unrouted": self.unrouted,
            "stats": self.stats(),
        }
