"""Placement constraints: parts pinned in advance, and softer region wishes.

Stored in a constraints file next to the netlist, `<netlist>.constraints.json` (or any file
given with `--constraints`), so the parts file keeps its format and its merge rules:

    {"parts": {
       "U1": {"at": [4, 3], "rot": 90},          # fixed position + rotation (hard)
       "J1": {"edge": "left", "within": 0},      # on the left edge (soft)
       "R2": {"mount": "upright"},               # locked mount (hard)
       "C1": {"near": "U1", "distance": 2},      # close to another part (soft)
       "D1": {"region": [10, 0, 14, 4]}          # inside a rectangle of holes (soft)
    }}

Coordinates: board holes, 0-based, seen from the TOP (component side, not mirrored):
column 0 is the left edge, row 0 the top edge, so [4, 3] is the hole named E4. A part's
position is the hole of its anchor pad (pad 1; for a `custom` package the (0, 0) point of
`custom_pins`). `rot` turns the part clockwise (as seen from the top) about that pad, in
steps of 90 degrees; 0 is the footprint's natural orientation (pads in a row to the right,
DIP pin 1 top left with the pins running down).

Hard constraints (`at`, `rot`, `span`, `mount`) are met exactly or the run fails. Soft ones
(`edge`, `region`, `near`) are scored heavily, so a layout meeting them beats any that
doesn't, but they may be missed when routing can't be done otherwise; every one is reported.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .parts import PartSpec, footprint, hole_name, parts_conflict, placed_pads, shape_bounds, world_shape

EDGES = ("left", "right", "top", "bottom")
MOUNTS = ("upright", "flat")
KEYS = ("at", "rot", "span", "mount", "edge", "within", "region", "near", "distance", "note")
DEFAULT_WITHIN = 1      # holes between the edge and the part's nearest pad ("at the edge" = 0)
DEFAULT_DISTANCE = 3    # holes (along the grid) between the nearest pads of two "near" parts
SOFT_BASE = 300.0       # score added per soft constraint that is not met (an unrouted net: 1000)
SOFT_STEP = 30.0        # ... plus this per hole it is missed by

HELP = ("Placement constraints, by part reference. Coordinates are board holes, 0-based, seen "
        "from the top (column 0 = left edge, row 0 = top edge): [4, 3] is hole E4. 'at' fixes "
        "the hole of the part's pad 1 and 'rot' (0/90/180/270, clockwise from the top) its "
        "rotation; 'span' (lead spacing) and 'mount' (upright|flat) lock an axial part's "
        "mounting. These are hard. Soft: 'edge' (left|right|top|bottom) with 'within' N holes "
        "(default 1, 0 = outermost column/row), 'region' [col0, row0, col1, row1] (inclusive), "
        "'near' REF with 'distance' N (default 3). Without --max-size the board's top-left hole "
        "is (0, 0) and it grows to the right and down as needed.")

HOLE_NAME = re.compile(r"^([A-Za-z]{1,3})(\d{1,4})$")


class ConstraintError(ValueError):
    """The constraints file is malformed (exit code 2) or conflicts (exit code 4)."""

    def __init__(self, messages: list[str], conflict: bool = False):
        self.messages = list(messages)
        self.conflict = conflict
        super().__init__("; ".join(messages))


def parse_hole(text: str) -> tuple[int, int]:
    """'E4' -> (4, 3)."""
    m = HOLE_NAME.match(text.strip())
    if not m:
        raise ValueError(f"{text!r} is not a hole name like E4")
    col = 0
    for ch in m.group(1).upper():
        col = col * 26 + (ord(ch) - ord("A") + 1)
    return col - 1, int(m.group(2)) - 1


@dataclass
class PartConstraint:
    ref: str
    at: tuple[int, int] | None = None
    rot: int | None = None            # degrees, clockwise from the top
    span: int | None = None
    mount: str | None = None          # upright | flat
    edge: str | None = None
    within: int = DEFAULT_WITHIN
    region: tuple[int, int, int, int] | None = None
    near: str | None = None
    distance: int = DEFAULT_DISTANCE
    note: str = ""

    @property
    def fixed(self) -> bool:
        return self.at is not None

    def rot_steps(self) -> int | None:
        return None if self.rot is None else (self.rot // 90) % 4

    def to_dict(self) -> dict:
        d: dict = {}
        if self.at is not None:
            d["at"] = list(self.at)
        for k in ("rot", "span", "mount", "edge"):
            if getattr(self, k) is not None:
                d[k] = getattr(self, k)
        if self.edge is not None:
            d["within"] = self.within
        if self.region is not None:
            d["region"] = list(self.region)
        if self.near is not None:
            d["near"], d["distance"] = self.near, self.distance
        if self.note:
            d["note"] = self.note
        return d

    def is_empty(self) -> bool:
        return not self.to_dict()

    def describe(self) -> str:
        bits = []
        if self.at is not None:
            bits.append(f"fixed at {hole_name(*self.at)} (column {self.at[0]}, row {self.at[1]})")
        if self.rot is not None:
            bits.append(f"rotation {self.rot}°")
        if self.span is not None:
            bits.append("upright" if self.span == 1 else f"lead span {self.span}")
        if self.mount:
            bits.append(f"mounted {self.mount}")
        if self.edge:
            bits.append(f"{'at' if self.within == 0 else f'within {self.within} of'} the {self.edge} edge")
        if self.region:
            x0, y0, x1, y1 = self.region
            bits.append(f"inside {hole_name(x0, y0)}-{hole_name(x1, y1)}")
        if self.near:
            bits.append(f"within {self.distance} holes of {self.near}")
        return ", ".join(bits) or "no constraint"


@dataclass
class Constraints:
    parts: dict[str, PartConstraint] = field(default_factory=dict)
    source: str = ""                  # file it was read from ("" = none)

    def __bool__(self) -> bool:
        return any(not c.is_empty() for c in self.parts.values())

    @property
    def has_fixed(self) -> bool:
        return any(c.fixed for c in self.parts.values())

    @property
    def has_soft(self) -> bool:
        return any(c.edge or c.region or c.near for c in self.parts.values())

    def fixed(self) -> dict[str, tuple[int, int, int]]:
        """ref -> (x, y, rotation in 90-degree steps) of every pinned part."""
        return {r: (c.at[0], c.at[1], c.rot_steps() or 0) for r, c in self.parts.items() if c.fixed}

    def rot_fixed(self) -> dict[str, int]:
        """ref -> rotation steps, for every part whose rotation is locked (pinned or not)."""
        return {r: (c.rot_steps() or 0) for r, c in self.parts.items()
                if c.rot is not None or c.fixed}

    def to_dict(self) -> dict:
        return {"_help": HELP,
                "parts": {r: c.to_dict() for r, c in self.parts.items() if not c.is_empty()}}

    def lines(self) -> list[str]:
        return [f"{r}: {c.describe()}" for r, c in self.parts.items() if not c.is_empty()]


# ------------------------------------------------------------------ parsing

def _whole(v, what, lo=0):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or v < lo:
        raise ValueError(f"{what} must be a whole number >= {lo}, got {v!r}")
    return int(v)


def parse_constraints(data, source: str = "") -> Constraints:
    """From the file's JSON. Raises ConstraintError (malformed) listing every problem."""
    errors: list[str] = []
    if not isinstance(data, dict) or not isinstance(data.get("parts", {}), dict):
        raise ConstraintError(['expected {"parts": {"REF": {...}, ...}}'])
    unknown_top = {k for k in data if not k.startswith("_") and k != "parts"}
    if unknown_top:
        errors.append(f"unknown top-level key(s): {', '.join(sorted(unknown_top))}")
    out = Constraints(source=source)
    for ref, d in data.get("parts", {}).items():
        if not isinstance(d, dict):
            errors.append(f"{ref}: expected an object")
            continue
        c = PartConstraint(ref=str(ref))
        try:
            bad = set(d) - set(KEYS) - {k for k in d if k.startswith("_")}
            if bad:
                raise ValueError(f"unknown key(s) {', '.join(sorted(bad))} (known: {', '.join(KEYS)})")
            if "mirror" in d:
                raise ValueError("mirror is not supported (a through-hole part can't be mounted mirrored)")
            if d.get("at") is not None:
                at = d["at"]
                if isinstance(at, str):
                    c.at = parse_hole(at)
                elif isinstance(at, (list, tuple)) and len(at) == 2:
                    c.at = (_whole(at[0], "at column", -10**6), _whole(at[1], "at row", -10**6))
                else:
                    raise ValueError(f"at must be [column, row] or a hole name like E4, got {at!r}")
            if d.get("rot") is not None:
                r = _whole(d["rot"], "rot", 0)
                if r % 90 or r >= 360:
                    raise ValueError(f"rot must be 0, 90, 180 or 270, got {d['rot']!r}")
                c.rot = r
            if d.get("span") is not None:
                c.span = _whole(d["span"], "span", 1)
            if d.get("mount") is not None:
                if d["mount"] not in MOUNTS:
                    raise ValueError(f"mount must be upright or flat, got {d['mount']!r}")
                c.mount = d["mount"]
            if d.get("edge") is not None:
                if d["edge"] not in EDGES:
                    raise ValueError(f"edge must be one of {', '.join(EDGES)}, got {d['edge']!r}")
                c.edge = d["edge"]
            if d.get("within") is not None:
                c.within = _whole(d["within"], "within", 0)
            if d.get("region") is not None:
                rg = d["region"]
                if not isinstance(rg, (list, tuple)) or len(rg) != 4:
                    raise ValueError("region must be [col0, row0, col1, row1]")
                x0, y0, x1, y1 = (_whole(v, "region corner", 0) for v in rg)
                if x1 < x0 or y1 < y0:
                    raise ValueError(f"region {list(rg)}: the second corner must be right of and below the first")
                c.region = (x0, y0, x1, y1)
            if d.get("near") is not None:
                if not isinstance(d["near"], str) or not d["near"]:
                    raise ValueError("near must be a part reference")
                c.near = d["near"]
            if d.get("distance") is not None:
                c.distance = _whole(d["distance"], "distance", 1)
            if d.get("note") is not None:
                c.note = str(d["note"])[:200]
        except ValueError as exc:
            errors.append(f"{ref}: {exc}")
            continue
        out.parts[c.ref] = c
    if errors:
        raise ConstraintError(errors)
    return out


def load_constraints(path: str | Path | None) -> Constraints:
    if not path:
        return Constraints()
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConstraintError([f"{p}: no such constraints file"]) from None
    except json.JSONDecodeError as exc:
        raise ConstraintError([f"{p}: not valid JSON ({exc})"]) from None
    return parse_constraints(data, str(p))


def save_constraints(cons: Constraints, path: str | Path) -> None:
    Path(path).write_text(json.dumps(cons.to_dict(), indent=1) + "\n", encoding="utf-8")


def default_path(netlist_path: str | Path) -> Path:
    return Path(netlist_path).with_suffix(".constraints.json")


# ------------------------------------------------------------------ specs

def apply_to_specs(specs: dict[str, PartSpec], cons: Constraints) -> dict[str, PartSpec]:
    """Specs with locked spans / mounts applied (span_options narrowed). Raises a conflict
    ConstraintError for a lock that the part can't take."""
    from dataclasses import replace
    out = dict(specs)
    errors = []
    for ref, c in cons.parts.items():
        if ref not in specs or (c.span is None and c.mount is None):
            continue
        s = specs[ref]
        if s.package != "axial":
            errors.append(f"{ref}: span/mount can only be locked for axial parts ({ref} is "
                          f"{s.package}; its spacing comes from the parts file)")
            continue
        if c.span is not None:
            if c.mount == "upright" and c.span != 1 or c.mount == "flat" and c.span == 1:
                errors.append(f"{ref}: span {c.span} contradicts mount {c.mount}")
                continue
            out[ref] = replace(s, span=c.span, span_options=[])
        elif c.mount == "upright":
            out[ref] = replace(s, span=1, span_options=[])
        else:
            flat = [v for v in s.span_choices() if v != 1]
            if not flat:
                errors.append(f"{ref}: mount flat, but its only span is 1 (upright); give a span")
                continue
            out[ref] = replace(s, span=flat[0], span_options=flat if len(flat) > 1 else [])
        if out[ref].span == 1:
            out[ref].height = max(out[ref].height, 3)
    if errors:
        raise ConstraintError(errors, conflict=True)
    return out


# ------------------------------------------------------------------ geometry helpers

def _extent(spec: PartSpec, x: int, y: int, rot: int):
    """(pads, body shape, hole-rounded bounds x0, y0, x1, y1) of a placed part."""
    fp = footprint(spec)
    pads = placed_pads(fp, x, y, rot)
    sh = world_shape(fp, x, y, rot)
    bx0, by0, bx1, by1 = shape_bounds(sh)
    xs, ys = [p[0] for p in pads.values()], [p[1] for p in pads.values()]
    b = (min(bx0, *xs), min(by0, *ys), max(bx1, *xs), max(by1, *ys))
    return pads, sh, (math.floor(b[0] + 0.5), math.floor(b[1] + 0.5),
                      math.ceil(b[2] - 0.5), math.ceil(b[3] - 0.5))


def validate(cons: Constraints, netlist, specs: dict[str, PartSpec],
             max_size: tuple[int, int] | None = None) -> list[str]:
    """Conflicts found before planning: unknown references, locks a part can't take, pinned
    parts that overlap or leave the board, regions that can't hold their part."""
    errors: list[str] = []
    refs = set(netlist.components)
    for ref, c in cons.parts.items():
        if ref not in refs:
            errors.append(f"{ref}: no such part in the netlist")
        if c.near is not None:
            if c.near == ref:
                errors.append(f"{ref}: near itself")
            elif c.near not in refs:
                errors.append(f"{ref}: near {c.near}, which is not in the netlist")
    if errors:
        return errors
    try:
        specs = apply_to_specs(specs, cons)
    except ConstraintError as exc:
        errors += exc.messages
    a, b = max_size if max_size else (None, None)
    placed = {}
    for ref, (x, y, rot) in cons.fixed().items():
        pads, sh, (x0, y0, x1, y1) = _extent(specs[ref], x, y, rot)
        placed[ref] = (sh, list(pads.values()))
        where = f"{ref} at {hole_name(x, y) if x >= 0 and y >= 0 else (x, y)} rot {rot * 90}"
        if x0 < 0 or y0 < 0:
            errors.append(f"{where}: out of bounds, it reaches column {x0}, row {y0} "
                          "(the board starts at column 0, row 0)")
        if max_size and (x1 >= a or y1 >= b):
            errors.append(f"{where}: outside the {a}x{b} size limit (it reaches column {x1}, "
                          f"row {y1}; the last ones are {a - 1} and {b - 1})")
        c = cons.parts[ref]
        if c.region:
            m = region_miss(list(pads.values()), c.region)
            if m:
                errors.append(f"{where}: is pinned outside its own region {list(c.region)}")
        if c.edge in ("left", "top"):
            d = min(p[0] if c.edge == "left" else p[1] for p in pads.values())
            if d > c.within:
                errors.append(f"{where}: is pinned {d} holes from the {c.edge} edge, but must "
                              f"be within {c.within}")
    fx = sorted(placed)
    for i, r in enumerate(fx):
        for o in fx[i + 1:]:
            if parts_conflict(*placed[r], *placed[o]):
                errors.append(f"{r} and {o} are both pinned and overlap (bodies collide or a "
                              "lead goes through a body or into the other's hole)")
    for ref, c in cons.parts.items():
        if c.region and not c.fixed:
            x0, y0, x1, y1 = c.region
            if max_size and (x0 >= a or y0 >= b):
                errors.append(f"{ref}: region {list(c.region)} is outside the {a}x{b} size limit")
                continue
            rots = [c.rot_steps()] if c.rot is not None else range(4)
            fits = False
            for rot in rots:
                pads, _, _ = _extent(specs[ref], 0, 0, rot)
                xs, ys = [p[0] for p in pads.values()], [p[1] for p in pads.values()]
                if max(xs) - min(xs) <= x1 - x0 and max(ys) - min(ys) <= y1 - y0:
                    fits = True
            if not fits:
                errors.append(f"{ref}: region {list(c.region)} is too small for its pads in "
                              f"{'its fixed rotation' if c.rot is not None else 'any rotation'}")
        if c.near and cons.parts.get(c.near) and c.fixed and cons.parts[c.near].fixed:
            d = pad_gap(placed[ref][1], placed[c.near][1])
            if d > c.distance:
                errors.append(f"{ref}: near {c.near} (within {c.distance}), but both are pinned "
                              f"{d} holes apart")
        if c.edge and max_size and c.within >= max(a, b):
            pass   # always met; nothing to report
    return errors


# ------------------------------------------------------------------ measuring

def region_miss(pads, region) -> int:
    """Holes by which the farthest pad lies outside the rectangle (0 = all inside)."""
    x0, y0, x1, y1 = region
    return max(max(0, x0 - x, x - x1) + max(0, y0 - y, y - y1) for x, y in pads)


def edge_distance(pads, edge: str, W: int, H: int) -> int:
    if edge == "left":
        return min(p[0] for p in pads)
    if edge == "right":
        return W - 1 - max(p[0] for p in pads)
    if edge == "top":
        return min(p[1] for p in pads)
    return H - 1 - max(p[1] for p in pads)


def pad_gap(pads_a, pads_b) -> int:
    """Grid distance (rows + columns) between the nearest pads of two parts."""
    return min(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p in pads_a for q in pads_b)


def soft_misses(cons: Constraints, pads: dict[str, list], W: int, H: int,
                x0: int = 0, y0: int = 0) -> list[tuple[str, str, int]]:
    """(ref, kind, holes missed by) of every soft constraint, given each part's pad list and
    the board [x0, x0 + W) x [y0, y0 + H). Kinds: edge, region, near. 0 = met."""
    out = []
    for ref in sorted(cons.parts):
        c = cons.parts[ref]
        p = pads.get(ref)
        if not p:
            continue
        if c.edge:
            q = [(x - x0, y - y0) for x, y in p]
            out.append((ref, "edge", max(0, edge_distance(q, c.edge, W, H) - c.within)))
        if c.region:
            q = [(x - x0, y - y0) for x, y in p]
            out.append((ref, "region", region_miss(q, c.region)))
        if c.near and pads.get(c.near):
            out.append((ref, "near", max(0, pad_gap(p, pads[c.near]) - c.distance)))
    return out


def soft_penalty(cons: Constraints, layout) -> float:
    """Score added to a layout for the soft constraints it misses."""
    if not cons or not cons.has_soft:
        return 0.0
    pads = {r: list(pp.pads().values()) for r, pp in layout.parts.items()}
    tot = 0.0
    for _, _, miss in soft_misses(cons, pads, layout.width, layout.height):
        if miss:
            tot += SOFT_BASE + SOFT_STEP * miss
    return tot


def report_items(cons: Constraints, layout) -> list[dict]:
    """Every constraint with whether the layout meets it: {ref, kind, hard, ok, detail}."""
    items = []
    pads = {r: list(pp.pads().values()) for r, pp in layout.parts.items()}
    for ref in cons.parts:
        c = cons.parts[ref]
        pp = layout.parts.get(ref)
        if pp is None:
            items.append({"ref": ref, "kind": "part", "hard": True, "ok": False,
                          "detail": f"{ref} is not in the layout"})
            continue
        if c.at is not None:
            ok = (pp.x, pp.y) == tuple(c.at)
            items.append({"ref": ref, "kind": "position", "hard": True, "ok": ok,
                          "detail": f"pad 1 at {hole_name(pp.x, pp.y)}, wanted {hole_name(*c.at)}"})
        if c.rot is not None or c.at is not None:
            want = c.rot or 0
            items.append({"ref": ref, "kind": "rotation", "hard": True, "ok": pp.rot * 90 == want,
                          "detail": f"rotation {pp.rot * 90}°, wanted {want}°"})
        if c.span is not None:
            items.append({"ref": ref, "kind": "span", "hard": True, "ok": pp.spec.span == c.span,
                          "detail": f"lead span {pp.spec.span}, wanted {c.span}"})
        if c.mount is not None:
            up = pp.spec.package == "axial" and pp.spec.span == 1
            items.append({"ref": ref, "kind": "mount", "hard": True,
                          "ok": up == (c.mount == "upright"),
                          "detail": f"{'upright' if up else 'flat'}, wanted {c.mount}"})
    for ref, kind, miss in soft_misses(cons, pads, layout.width, layout.height):
        c = cons.parts[ref]
        if kind == "edge":
            d = edge_distance(pads[ref], c.edge, layout.width, layout.height)
            detail = f"{d} hole(s) from the {c.edge} edge, wanted at most {c.within}"
        elif kind == "region":
            detail = (f"inside {list(c.region)}" if not miss else
                      f"{miss} hole(s) outside {list(c.region)}")
        else:
            detail = (f"{pad_gap(pads[ref], pads[c.near])} hole(s) from {c.near}, wanted at most "
                      f"{c.distance}")
        items.append({"ref": ref, "kind": kind, "hard": False, "ok": miss == 0, "detail": detail})
    return items
