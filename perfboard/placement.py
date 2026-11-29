"""Grid placement by simulated annealing.

Cost = half-perimeter wire length (HPWL) of every net + a heavy penalty per
overlapping keep-out cell (lead holes + body cells) + a small area penalty."""
from __future__ import annotations

import math
import random

from .netlist import Netlist
from .parts import PartSpec, footprint, rotate

OVERLAP_W = 40.0
AREA_W = 0.08


class _Part:
    def __init__(self, ref, spec: PartSpec, pins_used):
        self.ref = ref
        fp = footprint(spec)
        self.pad_of_pin = {pin: spec.pad_for(pin) for pin in pins_used}
        self.rot_pads = []
        self.rot_keep = []
        for r in range(4):
            self.rot_pads.append({k: rotate(v, r) for k, v in fp.pads.items()})
            self.rot_keep.append([rotate(c, r) for c in fp.keepout()])
        # 2-terminal symmetric parts don't need 4 rotations, but keeping all is harmless.


def place(netlist: Netlist, specs: dict[str, PartSpec], seed: int = 0,
          iterations: int | None = None, adjacency_w: float = 0.0) -> dict[str, tuple[int, int, int]]:
    """Returns ref -> (x, y, rot) with all keep-outs at x, y >= 0."""
    rng = random.Random(seed)
    refs = list(netlist.components)
    parts = {r: _Part(r, specs[r], netlist.components[r].pins) for r in refs}
    nets = [[(ref, pin) for ref, pin in n.nodes] for n in netlist.routable_nets()]
    nets_of = {r: [i for i, n in enumerate(nets) if any(ref == r for ref, _ in n)] for r in refs}

    total_cells = sum(len(p.rot_keep[0]) for p in parts.values())
    side = max(8, int(math.sqrt(total_cells * 4.0)) + 4)

    pos = {}
    for r in refs:
        pos[r] = [rng.randrange(side), rng.randrange(side), rng.randrange(4)]

    occ: dict[tuple[int, int], int] = {}

    def cells(r):
        x, y, rot = pos[r]
        return [(x + dx, y + dy) for dx, dy in parts[r].rot_keep[rot]]

    def add(r, sign):
        ov = 0
        for c in cells(r):
            n = occ.get(c, 0)
            if sign > 0:
                if n >= 1:
                    ov += 1
                occ[c] = n + 1
            else:
                if n >= 2:
                    ov += 1
                if n == 1:
                    del occ[c]
                else:
                    occ[c] = n - 1
        return ov

    def pin_xy(ref, pin):
        x, y, rot = pos[ref]
        p = parts[ref]
        dx, dy = p.rot_pads[rot][p.pad_of_pin[pin]]
        return x + dx, y + dy

    def hpwl(i):
        xs, ys = [], []
        for ref, pin in nets[i]:
            x, y = pin_xy(ref, pin)
            xs.append(x)
            ys.append(y)
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    def bbox_area():
        xs = [c[0] for c in occ]
        ys = [c[1] for c in occ]
        return (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1)

    overlap = 0
    for r in refs:
        overlap += add(r, +1)
    net_len = [hpwl(i) for i in range(len(nets))]

    def total():
        return sum(net_len) + OVERLAP_W * overlap + AREA_W * bbox_area()

    cost = total()
    n_iter = iterations or min(60000, 2500 * len(refs))
    t0, t1 = 6.0, 0.03
    for it in range(n_iter):
        t = t0 * (t1 / t0) ** (it / n_iter)
        move = rng.random()
        if move < 0.15 and len(refs) > 1:
            a, b = rng.sample(refs, 2)
            changed = [a, b]
            old = {r: list(pos[r]) for r in changed}
            for r in changed:
                overlap -= add(r, -1)
            pos[a][0], pos[b][0] = old[b][0], old[a][0]
            pos[a][1], pos[b][1] = old[b][1], old[a][1]
        else:
            r = rng.choice(refs)
            changed = [r]
            old = {r: list(pos[r])}
            overlap -= add(r, -1)
            if move < 0.35:
                pos[r][2] = rng.randrange(4)
            else:
                span = max(1, int(3 * t / t0 * side / 4) + 1)
                pos[r][0] += rng.randint(-span, span)
                pos[r][1] += rng.randint(-span, span)
        for r in changed:
            overlap += add(r, +1)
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
                overlap -= add(r, -1)
            for r in changed:
                pos[r] = old[r]
            for r in changed:
                overlap += add(r, +1)
            for i, v in old_len.items():
                net_len[i] = v

    if overlap:
        _legalize(refs, pos, parts, occ, add)

    minx = min(c[0] for c in occ)
    miny = min(c[1] for c in occ)
    return {r: (pos[r][0] - minx, pos[r][1] - miny, pos[r][2]) for r in refs}


def _legalize(refs, pos, parts, occ, add):
    """Move overlapping parts to the nearest free spot (spiral search)."""
    for r in refs:
        x, y, rot = pos[r]
        mine = [(x + dx, y + dy) for dx, dy in parts[r].rot_keep[rot]]
        if all(occ.get(c, 0) == 1 for c in mine):
            continue
        add(r, -1)
        best = None
        for radius in range(1, 60):
            for dx in range(-radius, radius + 1):
                for dy in (-radius, radius) if abs(dx) != radius else range(-radius, radius + 1):
                    for rr in range(4):
                        cand = [(x + dx + cx, y + dy + cy) for cx, cy in parts[r].rot_keep[rr]]
                        if all(c not in occ for c in cand):
                            best = (x + dx, y + dy, rr)
                            break
                    if best:
                        break
                if best:
                    break
            if best:
                break
        pos[r] = list(best)
        add(r, +1)
