"""Top-level pipeline: try several placements x net orders x margins, keep the best."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .checker import CheckResult, check
from .layout import Layout, PlacedPart
from .netlist import Netlist
from .parts import PartSpec
from .placement import place
from .router import net_orders, route, score

AREA_WEIGHTS = (0.08, 0.02, 0.15, 0.04)


@dataclass
class PlanResult:
    layout: Layout
    check: CheckResult
    score: float
    tried: int


def build_parts(netlist: Netlist, specs: dict[str, PartSpec],
                placement: dict[str, tuple[int, int, int]], margin: int):
    parts = {r: PlacedPart(r, specs[r], x + margin, y + margin, rot)
             for r, (x, y, rot) in placement.items()}
    maxx = maxy = 0.0
    for p in parts.values():
        x0, y0, x1, y1 = p.bounds()
        maxx, maxy = max(maxx, x1), max(maxy, y1)
    W = math.ceil(maxx - 0.5) + 1 + margin
    H = math.ceil(maxy - 0.5) + 1 + margin
    return parts, W, H


def plan(netlist: Netlist, specs: dict[str, PartSpec], seeds: int = 6, random_orders: int = 3,
         margins=(1, 2), iterations: int | None = None, log=None) -> PlanResult:
    best = None
    tried = 0
    for seed in range(seeds):
        # Diversity: alternate between compact and roomier placements.
        area_w = AREA_WEIGHTS[seed % len(AREA_WEIGHTS)]
        placement = place(netlist, specs, seed=seed, iterations=iterations, area_w=area_w)
        rng = random.Random(1000 + seed)
        for margin in margins:
            parts, W, H = build_parts(netlist, specs, placement, margin)
            for order in net_orders(netlist, parts, random_orders, rng):
                res = route(netlist, parts, W, H, order)
                tried += 1
                s = score(res.layout)
                if best is None or s < best[0]:
                    best = (s, res.layout)
        if log:
            st = best[1].stats()
            log(f"  seed {seed}: best so far score {best[0]:.1f} ({st['board']}, "
                f"{st['jumpers']} jumpers, {st['bare_wires']} wires, {len(best[1].unrouted)} unrouted)")
    s, layout = best
    return PlanResult(layout=layout, check=check(layout, netlist), score=s, tried=tried)
