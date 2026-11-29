"""Physical part data (PartSpec) and footprint geometry on the 2.54 mm grid."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

GRID_MM = 2.54

PACKAGES = ("axial", "radial", "to92", "to220", "dip", "sip", "custom")
KINDS = ("resistor", "capacitor", "electrolytic", "inductor", "diode", "led", "transistor",
         "regulator", "ic", "connector", "pot", "crystal", "switch", "other")


@dataclass
class PartSpec:
    """Physical data for one component. Everything a user may need to correct."""
    ref: str
    kind: str = "other"
    package: str = "axial"
    pins: int = 2
    span: int = 4               # axial/radial lead spacing, sip pitch (grid units)
    span_options: list[int] = field(default_factory=list)  # axial: spans the planner may pick (1 = upright)
    row_spacing: int = 3        # dip only: distance between pin rows (3 = 7.62 mm)
    body_mm: float = 0.0        # radial: body diameter; axial: body length (0 = default)
    reach: int = 0              # default leg reach in grid units for all pins
    reach_per_pin: dict[str, int] = field(default_factory=dict)
    height: int = 3             # build order class: 1 = flattest ... 5 = tallest
    polarized: bool = False
    pin_labels: dict[str, str] = field(default_factory=dict)  # "1" -> "K" etc.
    pin_map: dict[str, str] = field(default_factory=dict)     # netlist pin -> physical pad no.
    custom_pins: dict[str, list[int]] = field(default_factory=dict)  # package == custom
    notes: str = ""
    source: str = "heuristic"   # heuristic | claude | user
    confidence: str = "medium"  # low | medium | high
    confirmed: bool = False     # user confirmed: never re-inferred
    fingerprint: str = ""       # value/part/footprint the entry was inferred from

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "PartSpec":
        known = {f for f in cls.__dataclass_fields__}
        spec = cls(**{k: v for k, v in d.items() if k in known})
        spec.validate()
        return spec

    def validate(self) -> None:
        if self.package not in PACKAGES:
            raise ValueError(f"{self.ref}: unknown package {self.package!r} (use one of {PACKAGES})")
        if self.pins < 1:
            raise ValueError(f"{self.ref}: pins must be >= 1")
        if self.package == "dip" and self.pins % 2:
            raise ValueError(f"{self.ref}: a DIP needs an even pin count")
        if self.package in ("axial", "radial") and self.pins != 2:
            raise ValueError(f"{self.ref}: {self.package} parts have 2 pins")
        if self.package in ("to92", "to220") and self.pins != 3:
            raise ValueError(f"{self.ref}: {self.package} parts have 3 pins")
        if self.package in ("axial", "radial", "sip") and self.span < 1:
            raise ValueError(f"{self.ref}: span must be >= 1")
        if self.package == "custom" and len(self.custom_pins) != self.pins:
            raise ValueError(f"{self.ref}: custom package needs custom_pins for each pin")
        if self.span_options and (self.package != "axial" or any(int(s) < 1 for s in self.span_options)):
            raise ValueError(f"{self.ref}: span_options are for axial parts, each >= 1 (1 = upright)")
        if self.reach < 0 or any(v < 0 for v in self.reach_per_pin.values()):
            raise ValueError(f"{self.ref}: reach must be >= 0")

    def span_choices(self) -> list[int]:
        """Lead spacings the planner may choose from (the first is the preferred one)."""
        opts = [int(s) for s in self.span_options] if self.package == "axial" else []
        return opts or [self.span]

    @property
    def upright(self) -> bool:
        return self.package == "axial" and self.span == 1

    def pin_reach(self, pad: str) -> int:
        return int(self.reach_per_pin.get(pad, self.reach))

    def pad_for(self, netlist_pin: str) -> str:
        return self.pin_map.get(netlist_pin, netlist_pin)


# ---------------------------------------------------------------- geometry

@dataclass
class Footprint:
    """Geometry at rotation 0, origin = pad 1 position. Units: grid."""
    pads: dict[str, tuple[int, int]]
    body: tuple                  # ("rect", x0, y0, x1, y1) | ("circle", cx, cy, r) | ("to92", cx, cy, r)
    body_cells: set[tuple[int, int]]

    def keepout(self) -> set[tuple[int, int]]:
        return set(self.pads.values()) | self.body_cells


def _cells_in_rect(x0, y0, x1, y1, shrink=0.12):
    out = set()
    for x in range(math.floor(x0), math.ceil(x1) + 1):
        for y in range(math.floor(y0), math.ceil(y1) + 1):
            if x0 + shrink <= x <= x1 - shrink and y0 + shrink <= y <= y1 - shrink:
                out.add((x, y))
    return out


def _cells_in_circle(cx, cy, r, shrink=0.12):
    out = set()
    rr = r - shrink
    for x in range(math.floor(cx - r), math.ceil(cx + r) + 1):
        for y in range(math.floor(cy - r), math.ceil(cy + r) + 1):
            if math.hypot(x - cx, y - cy) <= rr:
                out.add((x, y))
    return out


def footprint(spec: PartSpec) -> Footprint:
    p = spec.package
    if p == "axial" and spec.span == 1:
        # standing upright: body over pad 1, the other lead folded down into pad 2
        body = ("circle", 0.0, 0.0, 0.5)
        pads = {"1": (0, 0), "2": (1, 0)}
        cells = _cells_in_circle(0.0, 0.0, 0.5)
    elif p == "axial":
        s = spec.span
        length = (spec.body_mm or 6.3) / GRID_MM
        length = min(length, s - 0.6)
        half_w = 0.45
        c = s / 2
        body = ("rect", c - length / 2, -half_w, c + length / 2, half_w)
        pads = {"1": (0, 0), "2": (s, 0)}
        cells = _cells_in_rect(*body[1:])
    elif p == "radial":
        s = spec.span
        r = (spec.body_mm or 5.0) / GRID_MM / 2
        body = ("circle", s / 2, 0.0, r)
        pads = {"1": (0, 0), "2": (s, 0)}
        cells = _cells_in_circle(s / 2, 0.0, r)
    elif p == "to92":
        pads = {"1": (0, 0), "2": (1, 0), "3": (2, 0)}
        body = ("to92", 1.0, 0.0, 0.95)   # drawn as a "D"; collides as its bounding rect
        cells = set()
    elif p == "to220":
        pads = {"1": (0, 0), "2": (1, 0), "3": (2, 0)}
        body = ("rect", -0.97, -0.75, 2.97, 0.35)
        cells = _cells_in_rect(*body[1:])
    elif p == "dip":
        half = spec.pins // 2
        rs = spec.row_spacing
        pads = {}
        for i in range(half):
            pads[str(i + 1)] = (0, i)
            pads[str(spec.pins - i)] = (rs, i)
        body = ("rect", 0.3, -0.55, rs - 0.3, half - 1 + 0.55)
        cells = _cells_in_rect(*body[1:])
    elif p == "sip":
        pitch = spec.span
        pads = {str(i + 1): (i * pitch, 0) for i in range(spec.pins)}
        body = ("rect", -0.5, -0.5, (spec.pins - 1) * pitch + 0.5, 0.5)
        cells = _cells_in_rect(*body[1:], shrink=0.0) if pitch > 1 else set()
        cells = {c for c in cells if c[1] == 0}
    elif p == "custom":
        pads = {k: (int(v[0]), int(v[1])) for k, v in spec.custom_pins.items()}
        xs = [v[0] for v in pads.values()]
        ys = [v[1] for v in pads.values()]
        body = ("rect", min(xs) - 0.4, min(ys) - 0.4, max(xs) + 0.4, max(ys) + 0.4)
        cells = set()
    else:  # pragma: no cover - validate() prevents this
        raise ValueError(p)
    return Footprint(pads=pads, body=body, body_cells=cells)


def rotate(pt: tuple[int, int], rot: int) -> tuple[int, int]:
    x, y = pt
    for _ in range(rot % 4):
        x, y = -y, x
    return x, y


def placed_pads(fp: Footprint, x: int, y: int, rot: int) -> dict[str, tuple[int, int]]:
    out = {}
    for k, v in fp.pads.items():
        dx, dy = rotate(v, rot)
        out[k] = (x + dx, y + dy)
    return out


def placed_keepout(fp: Footprint, x: int, y: int, rot: int) -> set[tuple[int, int]]:
    out = set()
    for c in fp.keepout():
        dx, dy = rotate(c, rot)
        out.add((x + dx, y + dy))
    return out


def placed_body_cells(fp: Footprint, x: int, y: int, rot: int) -> set[tuple[int, int]]:
    out = set()
    for c in fp.body_cells:
        dx, dy = rotate(c, rot)
        out.add((x + dx, y + dy))
    return out


def hole_name(x: int, y: int) -> str:
    """Breadboard-style name: column letters (A..Z, AA..) + 1-based row."""
    col = ""
    n = x + 1
    while n:
        n, r = divmod(n - 1, 26)
        col = chr(ord("A") + r) + col
    return f"{col}{y + 1}"


# ---------------------------------------------------------------- collision

BODY_TOUCH_TOL = 0.06   # grid units of overlap tolerated between bodies (they may touch)
PAD_IN_BODY_SHRINK = 0.15


def collision_shape(fp: Footprint) -> tuple:
    b = fp.body
    if b[0] == "to92":
        cx, cy, r = b[1:]
        return ("rect", cx - r, cy - 0.75, cx + r, cy + 0.35)
    return b


def world_shape(fp: Footprint, x: int, y: int, rot: int) -> tuple:
    b = collision_shape(fp)
    if b[0] == "circle":
        cx, cy = _rot_f((b[1], b[2]), rot)
        return ("circle", x + cx, y + cy, b[3])
    x0, y0 = _rot_f((b[1], b[2]), rot)
    x1, y1 = _rot_f((b[3], b[4]), rot)
    return ("rect", x + min(x0, x1), y + min(y0, y1), x + max(x0, x1), y + max(y0, y1))


def _rot_f(pt, rot):
    x, y = pt
    for _ in range(rot % 4):
        x, y = -y, x
    return x, y


def shape_bounds(sh) -> tuple[float, float, float, float]:
    if sh[0] == "circle":
        _, cx, cy, r = sh
        return cx - r, cy - r, cx + r, cy + r
    return sh[1:]


def shapes_overlap(a, b, tol: float = BODY_TOUCH_TOL) -> bool:
    if a[0] == "circle" and b[0] == "circle":
        return math.hypot(a[1] - b[1], a[2] - b[2]) < a[3] + b[3] - tol
    if a[0] == "rect" and b[0] == "rect":
        return (min(a[3], b[3]) - max(a[1], b[1]) > tol and
                min(a[4], b[4]) - max(a[2], b[2]) > tol)
    if a[0] == "circle":
        a, b = b, a
    _, x0, y0, x1, y1 = a
    _, cx, cy, r = b
    nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
    return math.hypot(cx - nx, cy - ny) < r - tol


def point_in_shape(pt, sh, shrink: float = PAD_IN_BODY_SHRINK) -> bool:
    x, y = pt
    if sh[0] == "circle":
        return math.hypot(x - sh[1], y - sh[2]) <= sh[3] - shrink
    return sh[1] + shrink <= x <= sh[3] - shrink and sh[2] + shrink <= y <= sh[4] - shrink


def parts_conflict(shape_a, pads_a, shape_b, pads_b) -> bool:
    """Two placed parts collide if bodies overlap, a lead goes through the other's
    body, or two leads share a hole."""
    if set(pads_a) & set(pads_b):
        return True
    if shapes_overlap(shape_a, shape_b):
        return True
    return (any(point_in_shape(p, shape_b) for p in pads_a) or
            any(point_in_shape(p, shape_a) for p in pads_b))
