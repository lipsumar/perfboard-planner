"""Grid placement by simulated annealing.

Cost = half-perimeter wire length (HPWL) of every net
     + a heavy penalty per colliding pair of parts (body/body overlap, a lead
       through another part's body, two leads in one hole)
     + a small penalty for the board area."""
from __future__ import annotations

import math
import random

from .netlist import Netlist
from .constraints import soft_misses
from .parts import PartSpec, footprint, parts_conflict, rotate, shape_bounds, world_shape

CONFLICT_W = 40.0
AREA_W = 0.08
LIMIT_W = 25.0        # per hole the parts' extent exceeds a board-size limit
FOREIGN_ADJ_W = 1.2   # pads of different nets side by side: they steal each other's free holes
SAME_ADJ_W = -0.8     # pads of the same net side by side: one solder bridge joins them


class _Part:
    def __init__(self, ref, spec: PartSpec, pins_used):
        self.ref = ref
        self.fp = footprint(spec)
        self.pad_of_pin = {pin: spec.pad_for(pin) for pin in pins_used}
        self.rot_pads = [{k: rotate(v, r) for k, v in self.fp.pads.items()} for r in range(4)]
        self.rot_shape = [world_shape(self.fp, 0, 0, r) for r in range(4)]

    def shape(self, x, y, rot):
        sh = self.rot_shape[rot]
        if sh[0] == "circle":
            return ("circle", sh[1] + x, sh[2] + y, sh[3])
        return ("rect", sh[1] + x, sh[2] + y, sh[3] + x, sh[4] + y)

    def pads(self, x, y, rot):
        return [(x + dx, y + dy) for dx, dy in self.rot_pads[rot].values()]

    def bounds(self, x, y, rot):
        bx0, by0, bx1, by1 = shape_bounds(self.shape(x, y, rot))
        pads = self.pads(x, y, rot)
        return (min(bx0, min(p[0] for p in pads)), min(by0, min(p[1] for p in pads)),
                max(bx1, max(p[0] for p in pads)), max(by1, max(p[1] for p in pads)))


def place(netlist: Netlist, specs: dict[str, PartSpec], seed: int = 0,
          iterations: int | None = None, area_w: float = AREA_W,
          max_dims: tuple[int, int] | None = None, rotate: bool = True,
          fixed: dict | None = None, rot_fixed: dict | None = None,
          constraints=None) -> dict[str, tuple[int, int, int]]:
    """Returns ref -> (x, y, rot); coordinates are shifted so that every pad and
    body is at x, y >= 0 (body edges may sit up to half a pitch before a hole).
    `max_dims` (columns, rows, in holes, margins excluded) adds a heavy penalty per
    hole the parts' extent goes beyond it; with `rotate` either orientation counts.

    Placement constraints: `fixed` (ref -> (x, y, rot)) parts never move and are never
    swapped, and coordinates are then absolute board holes (nothing is shifted; the other
    parts are pulled to x, y >= 0 and, with `max_dims`, inside [0, max_dims)); `rot_fixed`
    (ref -> rot) parts keep that rotation; the soft constraints of `constraints` (edge,
    region, near) add a heavy penalty per hole they are missed by."""
    rng = random.Random(seed)
    refs = list(netlist.components)
    fixed = dict(fixed or {})
    rot_fixed = dict(rot_fixed or {})
    absolute = bool(fixed)
    movable = [r for r in refs if r not in fixed]
    soft = constraints if constraints is not None and constraints.has_soft else None
    parts = {r: _Part(r, specs[r], netlist.components[r].pins) for r in refs}
    nets = [list(n.nodes) for n in netlist.routable_nets()]
    nets_of = {r: [i for i, n in enumerate(nets) if any(ref == r for ref, _ in n)] for r in refs}
    pin_net = netlist.pin_net()
    pad_keys = {}
    for r in refs:
        p = parts[r]
        by_pad = {p.pad_of_pin[pin]: pin_net.get((r, pin)) for pin in p.pad_of_pin}
        pad_keys[r] = [by_pad.get(k) or f"NC:{r}.{k}" for k in p.fp.pads]

    area_est = 0.0
    for p in parts.values():
        x0, y0, x1, y1 = p.bounds(0, 0, 0)
        area_est += (x1 - x0 + 1) * (y1 - y0 + 1)
    side = max(8, int(math.sqrt(area_est * 3.0)) + 3)

    pos = {r: [rng.randrange(side), rng.randrange(side), rng.randrange(4)] for r in refs}
    for r, rot in rot_fixed.items():
        if r in pos:
            pos[r][2] = rot
    for r, (x, y, rot) in fixed.items():
        pos[r] = [x, y, rot]
    geo = {}

    oob: dict = {}   # absolute frame: holes by which a movable part sits before (0, 0)

    def update_geo(r):
        x, y, rot = pos[r]
        p = parts[r]
        geo[r] = (p.shape(x, y, rot), p.pads(x, y, rot), p.bounds(x, y, rot))
        if absolute and r not in fixed:
            b = geo[r][2]
            oob[r] = max(0, -math.floor(b[0] + 0.5)) + max(0, -math.floor(b[1] + 0.5))

    for r in refs:
        update_geo(r)

    occ: dict = {}   # hole -> list of (ref, net)

    def occ_add(r):
        for h, net in zip(geo[r][1], pad_keys[r]):
            occ.setdefault(h, []).append((r, net))

    def occ_remove(r):
        for h in geo[r][1]:
            lst = occ[h]
            for i, (rr, _) in enumerate(lst):
                if rr == r:
                    del lst[i]
                    break
            if not lst:
                del occ[h]

    for r in refs:
        occ_add(r)

    def adj(changed):
        """Adjacency score of every pad pair that involves a part in `changed`."""
        tot = 0.0
        for r in sorted(changed):   # fixed order: float sums must not depend on set hashing
            for (x, y), net in zip(geo[r][1], pad_keys[r]):
                for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    for o, onet in occ.get(q, ()):
                        if o == r or (o in changed and o < r):
                            continue
                        tot += SAME_ADJ_W if onet == net else FOREIGN_ADJ_W
        return tot

    adj_total = adj(set(refs)) / 1.0

    conflicts: set[frozenset] = set()

    def recompute_conflicts(r):
        for o in refs:
            if o == r:
                continue
            key = frozenset((r, o))
            ba, bb = geo[r][2], geo[o][2]
            if ba[2] < bb[0] or bb[2] < ba[0] or ba[3] < bb[1] or bb[3] < ba[1]:
                conflicts.discard(key)
            elif parts_conflict(geo[r][0], geo[r][1], geo[o][0], geo[o][1]):
                conflicts.add(key)
            else:
                conflicts.discard(key)

    for r in refs:
        recompute_conflicts(r)

    def pin_xy(ref, pin):
        x, y, rot = pos[ref]
        p = parts[ref]
        dx, dy = p.rot_pads[rot][p.pad_of_pin[pin]]
        return x + dx, y + dy

    def hpwl(i):
        """Net length estimate: rectilinear minimum spanning tree over the pins."""
        pts = [pin_xy(ref, pin) for ref, pin in nets[i]]
        if len(pts) == 2:
            (x0, y0), (x1, y1) = pts
            return abs(x0 - x1) + abs(y0 - y1)
        best = {j: abs(pts[0][0] - p[0]) + abs(pts[0][1] - p[1]) for j, p in enumerate(pts[1:], 1)}
        total = 0
        while best:
            j = min(best, key=best.get)
            total += best.pop(j)
            pj = pts[j]
            for k in best:
                d = abs(pj[0] - pts[k][0]) + abs(pj[1] - pts[k][1])
                if d < best[k]:
                    best[k] = d
        return total

    soft_refs = sorted({r for r, c in soft.parts.items() if r in parts} |
                       {c.near for c in soft.parts.values() if c.near in parts}) if soft else []

    def area():
        x0 = min(g[2][0] for g in geo.values())
        y0 = min(g[2][1] for g in geo.values())
        x1 = max(g[2][2] for g in geo.values())
        y1 = max(g[2][3] for g in geo.values())
        if soft is not None:
            extent[:] = [x0, y0, x1, y1]
        if absolute:   # the board starts at hole (0, 0); parts may not go before it
            out = sum(oob.values())
            w = math.ceil(x1 - 0.5) + 1
            h = math.ceil(y1 - 0.5) + 1
            a = w * h + LIMIT_W / max(area_w, 1e-9) * out
            if max_dims:
                a += LIMIT_W / max(area_w, 1e-9) * oversize((w, h), max_dims, False)
            return a
        a = (x1 - x0 + 1) * (y1 - y0 + 1)
        if max_dims:
            w = math.ceil(x1 - 0.5) - math.floor(x0 + 0.5) + 1
            h = math.ceil(y1 - 0.5) - math.floor(y0 + 0.5) + 1
            a += LIMIT_W / max(area_w, 1e-9) * oversize((w, h), max_dims, rotate)
        return a

    net_len = [hpwl(i) for i in range(len(nets))]

    extent = [0, 0, 0, 0]   # parts' bounds, set by area()

    def soft_cost():
        """Holes by which the soft constraints are missed, on the parts' current extent
        (call after area())."""
        pads = {r: geo[r][1] for r in soft_refs}
        bx0, by0, bx1, by1 = extent
        x0 = 0 if absolute else math.floor(bx0 + 0.5)
        y0 = 0 if absolute else math.floor(by0 + 0.5)
        W = math.ceil(bx1 - 0.5) + 1 - x0
        H = math.ceil(by1 - 0.5) + 1 - y0
        return sum(m for _, _, m in soft_misses(soft, pads, W, H, x0, y0))

    def total():  # noqa: E306
        t = sum(net_len) + CONFLICT_W * len(conflicts) + area_w * area() + adj_total
        if soft is not None:
            t += LIMIT_W * soft_cost()
        return t

    cost = total()
    n_iter = iterations or min(50000, 2500 * len(refs))
    if not movable:
        n_iter = 0
    t0, t1 = 6.0, 0.03
    for it in range(n_iter):
        t = t0 * (t1 / t0) ** (it / n_iter)
        move = rng.random()
        if move < 0.15 and len(movable) > 1:
            a, b = rng.sample(movable, 2)
            changed = [a, b]
            old = {r: list(pos[r]) for r in changed}
            pos[a][0], pos[b][0] = old[b][0], old[a][0]
            pos[a][1], pos[b][1] = old[b][1], old[a][1]
        else:
            r = rng.choice(movable)
            changed = [r]
            old = {r: list(pos[r])}
            if move < 0.35 and r not in rot_fixed:
                pos[r][2] = rng.randrange(4)
            else:
                span = max(1, int(3 * t / t0 * side / 4) + 1)
                pos[r][0] += rng.randint(-span, span)
                pos[r][1] += rng.randint(-span, span)
        old_conf = set(conflicts)
        cs = set(changed)
        old_adj = adj_total
        adj_total -= adj(cs)
        for r in changed:
            occ_remove(r)
        for r in changed:
            update_geo(r)
            occ_add(r)
        adj_total += adj(cs)
        for r in changed:
            recompute_conflicts(r)
        touched = set()
        for r in changed:
            touched.update(nets_of[r])
        old_len = {i: net_len[i] for i in touched}
        for i in touched:
            net_len[i] = hpwl(i)
        new_cost = total()
        d = new_cost - cost
        if d <= 0 or rng.random() < math.exp(-d / t):
            cost = new_cost
        else:
            for r in changed:
                occ_remove(r)
            for r in changed:
                pos[r] = old[r]
                update_geo(r)
                occ_add(r)
            adj_total = old_adj
            conflicts.clear()
            conflicts.update(old_conf)
            for i, v in old_len.items():
                net_len[i] = v

    if absolute:
        _legalize(refs, pos, parts, geo, update_geo, fixed, rot_fixed, max_dims)
        return {r: tuple(pos[r]) for r in refs}
    if conflicts:
        _legalize(refs, pos, parts, geo, update_geo, rot_fixed=rot_fixed)

    minx = min(math.floor(g[2][0] + 0.5) for g in geo.values())
    miny = min(math.floor(g[2][1] + 0.5) for g in geo.values())
    return {r: (pos[r][0] - minx, pos[r][1] - miny, pos[r][2]) for r in refs}


def oversize(dims, limit, rotate: bool = True) -> int:
    """Holes by which a (columns, rows) extent exceeds `limit`, in its better
    orientation when the board may be rotated."""
    (w, h), (a, b) = dims, limit
    ex = max(0, w - a) + max(0, h - b)
    if rotate:
        ex = min(ex, max(0, w - b) + max(0, h - a))
    return ex


def _legalize(refs, pos, parts, geo, update_geo, fixed=None, rot_fixed=None, max_dims=None):
    """Move colliding parts to the nearest collision-free spot (ring search). Pinned parts
    (`fixed`) stay put; with them, the others must also stay at x, y >= 0 (and inside
    `max_dims` when it is given, if possible)."""
    fixed = fixed or {}
    rot_fixed = rot_fixed or {}

    strict = [bool(max_dims)]

    def outside(r):
        if not fixed:
            return False
        b = geo[r][2]
        if math.floor(b[0] + 0.5) < 0 or math.floor(b[1] + 0.5) < 0:
            return True
        return strict[0] and (math.ceil(b[2] - 0.5) >= max_dims[0] or
                              math.ceil(b[3] - 0.5) >= max_dims[1])

    def clashes(r, placed):
        return outside(r) or any(parts_conflict(geo[r][0], geo[r][1], geo[o][0], geo[o][1])
                                 for o in placed)

    def search(r, placed, x, y):
        for radius in range(1, 80):
            ring = [(dx, dy) for dx in range(-radius, radius + 1) for dy in range(-radius, radius + 1)
                    if max(abs(dx), abs(dy)) == radius]
            for dx, dy in ring:
                for rr in ([rot_fixed[r]] if r in rot_fixed else range(4)):
                    pos[r] = [x + dx, y + dy, rr]
                    update_geo(r)
                    if not clashes(r, placed):
                        return True
        return False

    placed = [r for r in refs if r in fixed]
    for r in refs:
        if r in fixed:
            continue
        if not clashes(r, placed):
            placed.append(r)
            continue
        x, y, _ = pos[r]
        if not search(r, placed, x, y) and strict[0]:
            strict[0] = False   # no room inside the limit: at least avoid collisions
            search(r, placed, x, y)
            strict[0] = True
        placed.append(r)
