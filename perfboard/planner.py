"""Top-level pipeline: placement and routing optimised together.

1. Simulated-annealing placements (several seeds and area weights, flat and
   shorter lead spans), each routed quickly on two board margins.
2. The best few are refined by local search *with routing in the loop*: move a
   part by a hole or two, rotate it, swap two parts, or change the lead span of
   an axial part (shorter, or standing upright). A move is kept when the routed
   layout scores no worse.
3. A power/ground bus (a rail along one board edge) is tried for GND-like and
   supply nets; it is kept only when it scores better.

With a maximum board size the limit is a hard constraint: placements are pulled
inside it, margins of 0-2 holes are tried, layouts that don't fit score far
worse than any that does (and refinement moves out of the limit are dropped
without routing). If nothing fits and routes cleanly the result says so
(`PlanResult.fits` is False) and carries the best legal layout found anyway.

The score (router.score) counts jumpers, bare wires (count, length, turns),
solder bridges, leg bends, upright parts and, as a secondary goal, board area."""
from __future__ import annotations

import math
import random
import re
import time
from dataclasses import dataclass, replace

from .checker import CheckResult, check
from .constraints import (ConstraintError, Constraints, apply_to_specs, report_items,
                          soft_penalty, validate)
from .layout import Layout, PlacedPart
from .netlist import Netlist
from .parts import PartSpec, parts_conflict
from .placement import oversize, place
from .router import route, score

AREA_WEIGHTS = (0.08, 0.02, 0.15, 0.04)
REFINE_T0, REFINE_T1 = 6.0, 0.3
EDGES = ("bottom", "top", "left", "right")
OVERSIZE = 100000.0       # added to the score of a board that exceeds the size limit
OVERSIZE_STEP = 1000.0    # ... plus this per hole of excess
BUS_NAME = re.compile(r"^(gnd|agnd|dgnd|vss|0|v-|-v|com|vcc|vdd|v\+|\+v|\+?\d+v\d*|vin|vbat|vout|vraw)$",
                      re.I)


@dataclass
class PlanResult:
    layout: Layout
    check: CheckResult
    score: float
    tried: int
    seconds: float = 0.0
    bus: tuple | None = None   # (net, edge) when a power/ground rail was used
    max_size: tuple | None = None   # (columns, rows) limit, if one was given
    fits: bool = True          # False: no layout inside max_size passed the checker
    rotated: bool = False      # the board fits the limit only turned by 90 degrees
    reason: str = ""           # why it doesn't fit (when fits is False)
    smallest: str = ""         # smallest board of a legal (fully routed) layout seen
    constraints: list | None = None   # report_items(): every constraint, met or not
    constraints_ok: bool = True       # False: the pinned parts leave connections unrouted
    constraint_reason: str = ""
    unconstrained: str = ""    # board size a quick search without the constraints routed


@dataclass
class _Cand:
    pos: dict          # ref -> (x, y, rot), any origin
    spans: dict        # ref -> span (axial parts with options)
    margin: int
    bus: tuple | None  # (net, edge) or None
    score: float = math.inf
    layout: Layout | None = None
    fits: bool = True


class _Planner:
    def __init__(self, netlist: Netlist, specs: dict[str, PartSpec], effort: int, log,
                 max_size=None, rotate: bool = True, constraints: Constraints | None = None):
        self.nl = netlist
        self.cons = constraints if constraints else None
        self.fixed = self.cons.fixed() if self.cons else {}
        self.rot_fixed = self.cons.rot_fixed() if self.cons else {}
        self.absolute = bool(self.fixed)   # pinned parts: coordinates are board holes
        self._oob = False
        # soft edge constraints: the board margin decides how far a part is from the edge
        self.edge_margin = bool(self.cons) and any(c.edge for c in self.cons.parts.values())
        self.max_size = tuple(max_size) if max_size else None
        self.rotate = rotate
        self.smallest_legal: _Cand | None = None   # smallest fully routed layout (any size)
        self.specs = specs
        self.effort = max(1, effort)
        self.log = log
        self._spec_cache: dict = {}
        self.tried = 0
        self.quick = dict(iterations=6, passes=2)
        self.full = dict(iterations=16, passes=4)

    # ------------------------------------------------------------ geometry
    def spec(self, ref: str, span: int) -> PartSpec:
        base = self.specs[ref]
        if span == base.span:
            return base
        key = (ref, span)
        s = self._spec_cache.get(key)
        if s is None:
            s = replace(base, span=span)
            if span == 1:
                s.height = max(s.height, 3)
            self._spec_cache[key] = s
        return s

    def build(self, c: _Cand):
        parts = {r: PlacedPart(r, self.spec(r, c.spans.get(r, self.specs[r].span)), x, y, rot)
                 for r, (x, y, rot) in c.pos.items()}
        b = {r: p.bounds() for r, p in parts.items()}
        minx = min(math.floor(v[0] + 0.5) for v in b.values())
        miny = min(math.floor(v[1] + 0.5) for v in b.values())
        if self.absolute:
            # pinned parts: the board's top-left hole is (0, 0), it grows right and down,
            # and the margin applies to the right and bottom edges only
            self._oob = minx < 0 or miny < 0
            W = math.ceil(max(v[2] for v in b.values()) - 0.5) + 1 + c.margin
            H = math.ceil(max(v[3] for v in b.values()) - 0.5) + 1 + c.margin
            return parts, W, H
        dx, dy = c.margin - minx, c.margin - miny
        for p in parts.values():
            p.x += dx
            p.y += dy
        maxx = max(v[2] for v in b.values()) + dx
        maxy = max(v[3] for v in b.values()) + dy
        W = math.ceil(maxx - 0.5) + 1 + c.margin
        H = math.ceil(maxy - 0.5) + 1 + c.margin
        return parts, W, H

    @staticmethod
    def collides(parts: dict[str, PlacedPart], moved) -> bool:
        geo = {r: (p.shape(), list(p.pads().values())) for r, p in parts.items()}
        for r in moved:
            for o in parts:
                if o != r and (o not in moved or o < r):
                    if parts_conflict(*geo[r], *geo[o]):
                        return True
        return False

    def bus_holes(self, bus, W: int, H: int):
        if not bus:
            return None
        net, edge = bus
        if edge == "bottom":
            holes = [(x, H - 1) for x in range(W)]
        elif edge == "top":
            holes = [(x, 0) for x in range(W)]
        elif edge == "left":
            holes = [(0, y) for y in range(H)]
        else:
            holes = [(W - 1, y) for y in range(H)]
        return (net, holes)

    def excess(self, W: int, H: int) -> int:
        return oversize((W, H), self.max_size, self.rotate) if self.max_size else 0

    # ------------------------------------------------------------ evaluation
    def evaluate(self, c: _Cand, settings=None) -> float:
        parts, W, H = self.build(c)
        res = route(self.nl, parts, W, H, bus=self.bus_holes(c.bus, W, H), **(settings or self.quick))
        self.tried += 1
        c.layout = res.layout
        raw = score(res.layout)
        ex = self.excess(W, H)
        c.fits = ex == 0
        c.score = raw if c.fits else raw + OVERSIZE + OVERSIZE_STEP * ex
        if self.cons:
            c.score += soft_penalty(self.cons, res.layout)
            if self._oob:   # a part before hole (0, 0): never a valid board
                c.score += 2 * OVERSIZE
        if self.max_size:
            s = self.smallest_legal
            if not res.layout.unrouted and (s is None or (ex, W * H, raw) < (
                    self.excess(s.layout.width, s.layout.height),
                    s.layout.width * s.layout.height, s.score)):
                self.smallest_legal = _Cand(c.pos, c.spans, c.margin, c.bus, raw, res.layout)
        return c.score

    # ------------------------------------------------------------ phases
    def initial(self, seeds: int, margins, iterations) -> list[_Cand]:
        cands = []
        for seed in range(seeds):
            area_w = AREA_WEIGHTS[seed % len(AREA_WEIGHTS)]
            # odd seeds start from the second (shorter) span option of axial parts
            spans = {}
            for r, s in self.specs.items():
                ch = s.span_choices()
                if len(ch) > 1:
                    spans[r] = ch[1] if seed % 2 and ch[1] != 1 else ch[0]
            sp = {r: self.spec(r, spans.get(r, s.span)) for r, s in self.specs.items()}
            dims = None
            if self.max_size:
                # aim for a margin of 1 hole on even seeds and 0 on odd ones
                m0 = 0 if seed % 2 else 1
                m2 = m0 if self.absolute else 2 * m0   # absolute: right/bottom margin only
                dims = (self.max_size[0] - m2, self.max_size[1] - m2)
            if self.cons:
                pos = place(self.nl, sp, seed=seed, iterations=iterations, area_w=area_w,
                            max_dims=dims, rotate=self.rotate, fixed=self.fixed,
                            rot_fixed=self.rot_fixed, constraints=self.cons)
            else:
                pos = place(self.nl, sp, seed=seed, iterations=iterations, area_w=area_w,
                            max_dims=dims, rotate=self.rotate)
            for m in margins:
                if self.max_size:
                    _, W, H = self.build(_Cand(pos, spans, m, None))
                    if self.excess(W, H) and m != min(margins):
                        continue   # a wider margin only makes it worse
                c = _Cand(dict(pos), dict(spans), m, None)
                self.evaluate(c)
                cands.append(c)
            if self.log:
                b = min(cands, key=lambda c: c.score)
                self.log(f"  seed {seed}: best so far {b.score:.1f} ({_brief(b.layout)})")
        return cands

    def costly_parts(self, c: _Cand) -> list[str]:
        """Parts on nets that currently need a bare wire or a jumper, or failed."""
        bad = {k.net for k in c.layout.conductors if k.kind in ("wire", "jumper")}
        bad |= {u.split(":")[0] for u in c.layout.unrouted}
        return sorted({ref for n in self.nl.routable_nets() if n.name in bad for ref, _ in n.nodes
                       if ref not in self.fixed})

    def moves(self, c: _Cand, rng: random.Random, focus: list[str]) -> tuple[_Cand, list[str]] | None:
        refs = [r for r in c.pos if r not in self.fixed]   # pinned parts never move
        if not refs:
            return None
        pos = dict(c.pos)
        spans = dict(c.spans)
        pick = (lambda: rng.choice(focus)) if focus and rng.random() < 0.6 else (lambda: rng.choice(refs))
        kind = rng.random()
        if kind < 0.40:
            r = pick()
            x, y, rot = pos[r]
            dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)))
            pos[r] = (x + dx, y + dy, rot)
            moved = [r]
        elif kind < 0.62:
            r = pick()
            if r in self.rot_fixed:
                return None
            x, y, rot = pos[r]
            pos[r] = (x, y, (rot + rng.choice((1, 2, 3))) % 4)
            moved = [r]
        elif (self.max_size or self.edge_margin) and kind < 0.66:
            ms = [m for m in (0, 1, 2) if m != c.margin]
            return _Cand(pos, spans, rng.choice(ms), c.bus), []
        elif kind < 0.80 and len(refs) > 1:
            a = pick()
            b = rng.choice([r for r in refs if r != a])
            (xa, ya, ra), (xb, yb, rb) = pos[a], pos[b]
            pos[a], pos[b] = (xb, yb, ra), (xa, ya, rb)
            moved = [a, b]
        else:
            opts = [r for r in refs if len(self.specs[r].span_choices()) > 1]
            if not opts:
                return None
            r = rng.choice(opts)
            ch = [s for s in self.specs[r].span_choices() if s != spans.get(r, self.specs[r].span)]
            spans[r] = rng.choice(ch)
            moved = [r]
        return _Cand(pos, spans, c.margin, c.bus), moved

    def refine(self, c: _Cand, steps: int, rng: random.Random, deadline: float) -> _Cand:
        """Annealed local search with routing in the loop (`steps` routed
        evaluations); worse moves are sometimes accepted early on, the best
        layout seen is returned."""
        cur = best = c
        focus = self.costly_parts(cur)
        done = attempts = 0
        while done < steps and attempts < steps * 20 and time.time() < deadline:
            attempts += 1
            mv = self.moves(cur, rng, focus)
            if mv is None:
                continue
            cand, moved = mv
            parts, W, H = self.build(cand)
            if self.collides(parts, moved) or self._oob:
                continue
            if cur.fits and self.excess(W, H):
                continue   # never leave the size limit once inside it
            t = REFINE_T0 * (REFINE_T1 / REFINE_T0) ** (done / max(1, steps)) if REFINE_T0 > 0 else 0
            done += 1
            d = self.evaluate(cand) - cur.score
            if d <= 0 or (REFINE_T0 > 0 and rng.random() < math.exp(-d / t)):
                if d != 0:
                    focus = self.costly_parts(cand)
                cur = cand
                if cur.score < best.score:
                    best = cur
        return best

    def bus_variants(self, c: _Cand) -> list[_Cand]:
        nets = [n for n in self.nl.routable_nets() if len(n.nodes) >= 4 and BUS_NAME.match(n.name)]
        nets.sort(key=lambda n: -len(n.nodes))
        out = []
        for net in nets[:2]:
            for edge in EDGES:
                out.append(_Cand(dict(c.pos), dict(c.spans), c.margin, (net.name, edge)))
        return out


def _brief(layout: Layout) -> str:
    st = layout.stats()
    return (f"{st['width']}x{st['height']}, {st['jumpers']} jumpers, {st['bare_wires']} wires/"
            f"{st['bare_wire_length']} holes, {len(layout.unrouted)} unrouted")


def plan(netlist: Netlist, specs: dict[str, PartSpec], seeds: int = 8, effort: int = 4,
         margins=(1, 2), iterations: int | None = None, bus: bool = True,
         time_limit: float | None = None, log=None, random_orders: int | None = None,
         steps: int | None = None, max_size: tuple[int, int] | None = None,
         rotate: bool = True, deadline_at: float | None = None,
         constraints: Constraints | None = None) -> PlanResult:
    """Place and route. `effort` > 1 keeps refining the effort-1 result for
    (effort - 1) more rounds, so it never scores worse; `time_limit` (seconds)
    stops the refinement early. `max_size` = (columns, rows) in holes is a hard
    limit on the board (either orientation when `rotate`).
    `constraints` (constraints.Constraints): pinned parts never move (their coordinates
    are board holes, and the size limit is then used as given, without turning), locked
    rotations and spans are kept, soft constraints are scored. Conflicts raise
    ConstraintError before any work is done.
    `random_orders` is accepted for backwards compatibility and ignored."""
    t0 = time.time()
    deadline = t0 + time_limit if time_limit else math.inf
    if deadline_at is not None:
        deadline = min(deadline, deadline_at)
    cons = constraints if constraints else None
    free_specs = specs
    if cons:
        errors = validate(cons, netlist, specs, max_size)
        if errors:
            raise ConstraintError(errors, conflict=True)
        specs = apply_to_specs(specs, cons)
        if cons.has_fixed:
            rotate = False
        if any(c.edge and c.within == 0 for c in cons.parts.values()):
            margins = tuple(sorted(set(margins) | {0}))
    p = _Planner(netlist, specs, effort, log, max_size, rotate, cons)
    if max_size:
        margins = tuple(sorted(set(margins) | {0, 1}))
    cands = p.initial(seeds, margins, iterations)
    cands.sort(key=lambda c: c.score)
    keep = cands[:min(len(cands), 2)]
    n_parts = len(netlist.components)
    if steps is None:
        steps = 18 + 2 * n_parts
    rng = random.Random(12345)
    refined = []
    for i, c in enumerate(keep):
        # the best start gets the most work
        r = p.refine(c, steps if i == 0 else steps // 2, rng, deadline)
        refined.append(r)
        if log:
            log(f"  refine #{i}: {c.score:.1f} -> {r.score:.1f} ({_brief(r.layout)})")
    best = min(refined, key=lambda c: c.score)
    if bus:
        # A rail changes what a good placement looks like, so the most promising
        # rail gets its own short refinement before it is compared.
        variants = p.bus_variants(best)
        for v in variants:
            p.evaluate(v)
        if variants:
            v = min(variants, key=lambda c: c.score)
            extra = max(6, steps // 3)
            r = p.refine(v, extra, rng, deadline)
            best = p.refine(best, extra, rng, deadline)   # same extra work without a bus: fair test
            if log:
                log(f"  bus {v.bus[0]} along the {v.bus[1]} edge: {v.score:.1f} -> {r.score:.1f} "
                    f"after refinement, vs {best.score:.1f} without a bus")
            if r.score < best.score:
                best = r
    # final polish with more negotiation rounds; keep whichever is better
    final = _Cand(best.pos, best.spans, best.margin, best.bus)
    p.evaluate(final, p.full)
    if final.score < best.score:
        best = final
    # Extra effort continues from the effort-1 result, so it can only improve on it.
    if effort > 1:
        more = p.refine(best, steps * (effort - 1), rng, deadline)
        final = _Cand(more.pos, more.spans, more.margin, more.bus)
        p.evaluate(final, p.full)
        for c in (more, final):
            if c.score < best.score:
                best = c
    layout = best.layout
    res = PlanResult(layout=layout, check=check(layout, netlist, cons), score=best.score, tried=p.tried,
                     seconds=time.time() - t0, bus=best.bus, max_size=p.max_size)
    if cons:
        return _with_constraints(_size_limit(res, p, best, netlist, specs, seeds, bus, deadline,
                                             steps, t0, cons),
                                 netlist, free_specs, cons, seeds, bus, deadline, steps,
                                 max_size, t0)
    return _size_limit(res, p, best, netlist, specs, seeds, bus, deadline, steps, t0, None)


def _size_limit(res, p, best, netlist, specs, seeds, bus, deadline, steps, t0, cons):
    """With a size limit: whether the result fits, and why not (see plan)."""
    layout = res.layout
    if not p.max_size:
        return res
    a, b = p.max_size
    W, H = layout.width, layout.height
    res.rotated = not (W <= a and H <= b)
    small = p.smallest_legal
    if small is not None:
        res.smallest = f"{small.layout.width}x{small.layout.height}"
    if best.fits and res.check.ok:
        return res
    res.fits = False
    if not best.fits:
        res.reason = (f"no placement of the parts was found that fits inside {a}x{b} holes "
                      f"(the closest needs {W}x{H})")
    else:
        bad = res.check
        what = []
        if layout.unrouted:
            what.append(f"{len(layout.unrouted)} connection(s) could not be routed without a short "
                        f"({', '.join(layout.unrouted[:4])}{', ...' if len(layout.unrouted) > 4 else ''})")
        if bad.shorts or bad.rule_errors:
            what.append(f"{len(bad.shorts)} short(s), {len(bad.rule_errors)} rule error(s)")
        res.reason = (f"the parts fit inside {a}x{b} holes, but there is not enough room to route: "
                      + "; ".join(what or bad.lines()[:1]))
    if small is None:
        # nothing was fully routed under the squeeze: a quick search without the
        # limit gives the size that does work and a best-effort layout
        free = plan(netlist, specs, seeds=max(2, seeds // 2), effort=1, margins=(1,), bus=bus,
                    deadline_at=deadline, steps=steps, constraints=cons)
        if not free.layout.unrouted:
            small = _Cand({}, {}, 1, free.bus, free.score, free.layout)
            res.smallest = f"{free.layout.width}x{free.layout.height}"
        res.tried += free.tried
    # hand back the fully routed layout closest to the limit, if there is one
    if small is not None and check(small.layout, netlist, cons).ok:
        res.layout = small.layout
        res.check = check(res.layout, netlist, cons)
        res.score = small.score
        res.bus = small.bus
        res.rotated = not (res.layout.width <= a and res.layout.height <= b)
    res.seconds = time.time() - t0
    return res


def _with_constraints(res, netlist, free_specs, cons, seeds, bus, deadline, steps, max_size, t0):
    """Report every constraint on the final layout; when parts are pinned and the layout
    doesn't pass the checker, say so and find out whether the pins are the reason."""
    res.constraints = report_items(cons, res.layout)
    hard_bad = [i for i in res.constraints if i["hard"] and not i["ok"]]
    if hard_bad:   # never expected: every candidate honours them
        res.constraints_ok = False
        res.constraint_reason = "hard constraint(s) not met: " + "; ".join(
            f"{i['ref']} {i['kind']} ({i['detail']})" for i in hard_bad)
    elif cons.has_fixed and not res.check.ok and res.fits:
        res.constraints_ok = False
        lay = res.layout
        pinned = sorted(r for r in cons.fixed())
        what = (f"{len(lay.unrouted)} connection(s) could not be routed without a short "
                f"({', '.join(lay.unrouted[:4])}{', ...' if len(lay.unrouted) > 4 else ''})"
                if lay.unrouted else res.check.summary())
        res.constraint_reason = (f"with {', '.join(pinned)} pinned, {what}")
        free = plan(netlist, free_specs, seeds=max(2, seeds // 2), effort=1, margins=(1,),
                    bus=bus, deadline_at=deadline, steps=steps, max_size=max_size)
        res.tried += free.tried
        if free.check.ok and free.fits:
            res.unconstrained = f"{free.layout.width}x{free.layout.height}"
    res.seconds = time.time() - t0
    return res


def build_parts(netlist: Netlist, specs: dict[str, PartSpec],
                placement: dict[str, tuple[int, int, int]], margin: int):
    """Placed parts and board size for a placement from `place` (kept for scripts/tests)."""
    p = _Planner(netlist, specs, 1, None)
    return p.build(_Cand(placement, {}, margin, None))
