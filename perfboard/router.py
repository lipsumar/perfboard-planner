"""Perfboard router: leg bends, solder bridges, bare wires, insulated jumpers.

Each net is grown as a Steiner tree (Prim style): connect the nearest
unconnected pin to the tree with Dijkstra on the hole grid, where a hole is
usable if it is free or already belongs to the same net. The found path is
then split into physical elements (leg bend prefix/suffix, bridges, wire).
If no path exists, an insulated jumper (top side) closes the gap."""
from __future__ import annotations

import heapq
import random
from dataclasses import dataclass

from .layout import Conductor, Hole, Layout, PlacedPart
from .netlist import Netlist
from .parts import point_in_shape

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

MAX_BRIDGE_CHAIN = 2   # middle runs up to this many steps become solder bridges

STEP = 1.0
LEG_STEP = 0.55        # steps that a leg can cover are cheaper
TURN = 0.35
NEAR_FOREIGN_PIN = 0.8  # taking a hole next to another net's unrouted pin
LOW_LIBERTY = 4.0
LAST_LIBERTY = 60.0
JUMPER_OVER_BODY = 1.5   # per quarter-pitch sample over a body
JUMPER_OVER_LEAD = 4.0


@dataclass
class RouteResult:
    layout: Layout
    unrouted: list[str]


class Router:
    def __init__(self, netlist: Netlist, parts: dict[str, PlacedPart], width: int, height: int):
        self.netlist = netlist
        self.parts = parts
        self.W, self.H = width, height
        self.layout = Layout(width, height, parts)
        self.pin_hole = self.layout.pin_holes(netlist)
        self.pin_net = netlist.pin_net()
        self.owner: dict[Hole, str] = {}
        self.lead_holes = set(self.layout.lead_holes())
        self.body = set()
        for pp in parts.values():
            self.body |= pp.body_cells()
        self.shapes = [pp.shape() for pp in parts.values()]
        used = set(self.pin_hole.values())
        for node, h in self.pin_hole.items():
            self.owner[h] = self.pin_net.get(node, f"NC:{node[0]}.{node[1]}")
        for ref, pp in parts.items():
            for pad, h in pp.pads().items():
                if h not in used:
                    self.owner[h] = f"NC:{ref}.pad{pad}"
        self.hole_pins: dict[Hole, tuple[str, str]] = {h: n for n, h in self.pin_hole.items()}
        self.leg_free = set()
        for node in self.pin_hole:
            spec = parts[node[0]].spec
            if spec.pin_reach(spec.pad_for(node[1])) > 0:
                self.leg_free.add(node)
        self.done_pins: set[tuple[str, str]] = set()

    # ------------------------------------------------------------ helpers
    def reach(self, node) -> int:
        spec = self.parts[node[0]].spec
        return spec.pin_reach(spec.pad_for(node[1]))

    def usable(self, h: Hole, net: str) -> bool:
        x, y = h
        if not (0 <= x < self.W and 0 <= y < self.H):
            return False
        o = self.owner.get(h)
        return o is None or o == net

    def _foreign_penalty(self, h: Hole, net: str) -> float:
        """Discourage taking free holes next to other nets' unrouted pins, strongly
        so when the hole is one of the pin's last free neighbours (its 'liberties')."""
        pen = 0.0
        for dx, dy in DIRS:
            n = (h[0] + dx, h[1] + dy)
            node = self.hole_pins.get(n)
            if not node or node in self.done_pins:
                continue
            other = self.pin_net.get(node)
            if other is None or other == net:
                continue
            libs = 0
            for ex, ey in DIRS:
                q = (n[0] + ex, n[1] + ey)
                if q != h and self.usable(q, other):
                    libs += 1
            pen += LAST_LIBERTY if libs == 0 else LOW_LIBERTY if libs == 1 else NEAR_FOREIGN_PIN
        return pen

    def dijkstra(self, sources: dict[Hole, float], net: str, targets: set[Hole] | None,
                 leg_reach: int = 0):
        """Multi-source Dijkstra. State = (hole, direction, leg steps used, corners).
        Returns (dist by hole, parent map by state, best target state or None)."""
        start_states = []
        for h, d0 in sources.items():
            st = (h, -1, 0, 0) if leg_reach > 0 else (h, -1, -1, 0)
            start_states.append((d0, st))
        dist = {}
        best_hole = {}
        parent = {}
        heap = []
        for d0, st in start_states:
            dist[st] = d0
            heapq.heappush(heap, (d0, st))
            parent[st] = None
        while heap:
            d, st = heapq.heappop(heap)
            if d > dist.get(st, 1e18):
                continue
            h, di, legs, corners = st
            if h not in best_hole or d < best_hole[h][0]:
                best_hole[h] = (d, st)
            if targets is not None and h in targets and parent[st] is not None:
                return best_hole, parent, st
            for k, (dx, dy) in enumerate(DIRS):
                n = (h[0] + dx, h[1] + dy)
                if not self.usable(n, net):
                    continue
                turn = di != -1 and k != di
                nl, nc = legs, corners
                if legs >= 0:
                    nc = corners + (1 if turn else 0)
                    if legs + 1 <= leg_reach and nc <= 1:
                        nl = legs + 1
                        cost = LEG_STEP
                    else:
                        nl, nc = -1, 0
                        cost = STEP + (TURN if turn else 0)
                else:
                    cost = STEP + (TURN if turn else 0)
                if self.owner.get(n) is None:
                    cost += self._foreign_penalty(n, net)
                ns = (n, k, nl, nc)
                nd = d + cost
                if nd < dist.get(ns, 1e18):
                    dist[ns] = nd
                    parent[ns] = st
                    heapq.heappush(heap, (nd, ns))
        return best_hole, parent, None

    @staticmethod
    def _path(parent, st) -> list[Hole]:
        out = []
        while st is not None:
            out.append(st[0])
            st = parent[st]
        return out[::-1]

    @staticmethod
    def _leg_prefix(path: list[Hole], reach: int) -> int:
        """Longest prefix (in steps) with <= reach steps and <= 1 corner."""
        k, corners = 0, 0
        for i in range(1, len(path)):
            if i >= 2:
                d0 = (path[i - 1][0] - path[i - 2][0], path[i - 1][1] - path[i - 2][1])
                d1 = (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1])
                if d0 != d1:
                    corners += 1
            if i > reach or corners > 1:
                break
            k = i
        return k

    def _emit(self, path: list[Hole], net: str, start_node=None, end_node=None):
        """Split a hole path into leg / bridges / wire and claim the holes."""
        n = len(path) - 1
        k = 0
        if start_node is not None and start_node in self.leg_free:
            k = self._leg_prefix(path, self.reach(start_node))
        m = 0
        if end_node is not None and end_node in self.leg_free and end_node != start_node:
            m = self._leg_prefix(path[::-1], self.reach(end_node))
            m = min(m, n - k)
        if k:
            self.layout.conductors.append(Conductor("leg", path[:k + 1], net, start_node))
            self.leg_free.discard(start_node)
        mid = path[k:n - m + 1]
        steps = len(mid) - 1
        if 1 <= steps <= MAX_BRIDGE_CHAIN:
            for a, b in zip(mid, mid[1:]):
                self.layout.conductors.append(Conductor("bridge", [a, b], net))
        elif steps > MAX_BRIDGE_CHAIN:
            self.layout.conductors.append(Conductor("wire", list(mid), net))
        if m:
            self.layout.conductors.append(Conductor("leg", path[n - m:][::-1], net, end_node))
            self.leg_free.discard(end_node)
        for h in path:
            self.owner[h] = net

    def _over_bodies(self, a: Hole, b: Hole) -> float:
        """Penalty for a top-side jumper passing over part bodies."""
        n = max(abs(a[0] - b[0]), abs(a[1] - b[1])) * 4
        pen = 0.0
        for i in range(1, n):
            t = i / n
            pt = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if any(point_in_shape(pt, sh, 0.0) for sh in self.shapes):
                pen += JUMPER_OVER_BODY
            if i % 4 == 0 and (round(pt[0]), round(pt[1])) in self.lead_holes:  # over a lead (top)
                pen += JUMPER_OVER_LEAD
        for c in self.layout.conductors:  # don't stack jumpers along the same line
            if c.kind != "jumper":
                continue
            (p0, p1) = c.path
            for axis in (0, 1):
                o = 1 - axis
                if a[o] == b[o] == p0[o] == p1[o]:
                    lo, hi = sorted((a[axis], b[axis]))
                    lo2, hi2 = sorted((p0[axis], p1[axis]))
                    if min(hi, hi2) > max(lo, lo2):
                        pen += 20.0
        return pen

    def _leg_reach_of(self, node) -> int:
        return self.reach(node) if node in self.leg_free else 0

    # ------------------------------------------------------------ nets
    def route_net(self, net_name: str, nodes: list[tuple[str, str]]) -> list[str]:
        """Returns a list of problems (empty on success)."""
        problems = []
        holes = {n: self.pin_hole[n] for n in nodes}
        first = min(nodes, key=lambda n: (holes[n][0], holes[n][1]))
        tree: set[Hole] = {holes[first]}
        connected = {first}
        while len(connected) < len(nodes):
            rest = [n for n in nodes if n not in connected]
            # nearest pin to the tree (Manhattan)
            nxt = min(rest, key=lambda n: min(abs(holes[n][0] - t[0]) + abs(holes[n][1] - t[1])
                                              for t in tree))
            src = holes[nxt]
            if src in tree:  # two pins in the same hole can't happen, but be safe
                connected.add(nxt)
                continue
            _, parent, hit = self.dijkstra({src: 0.0}, net_name, tree, self._leg_reach_of(nxt))
            if hit is not None:
                path = self._path(parent, hit)
                end_node = self.hole_pins.get(path[-1])
                if end_node is not None and self.pin_net.get(end_node) != net_name:
                    end_node = None
                self._emit(path, net_name, nxt, end_node)
                tree.update(path)
            else:
                added = self._jumper(net_name, nxt, src, tree)
                if added is None:
                    problems.append(f"{net_name}: could not connect {nxt[0]}.{nxt[1]}")
                else:
                    tree.update(added)
            connected.add(nxt)
            self.done_pins.add(nxt)
        self.done_pins.update(nodes)
        return problems

    def _jumper(self, net: str, node, src: Hole, tree: set[Hole]) -> set[Hole] | None:
        """Connect `node` to the tree via an insulated jumper; returns the holes added."""
        a_best, a_parent, _ = self.dijkstra({src: 0.0}, net, None, self._leg_reach_of(node))
        t_best, t_parent, _ = self.dijkstra({h: 0.0 for h in tree}, net, None, 0)

        def ok_end(h):
            return h not in self.lead_holes and h not in self.body

        A = sorted(((d, h, st) for h, (d, st) in a_best.items() if ok_end(h)), key=lambda t: t[0])[:150]
        T = sorted(((d, h, st) for h, (d, st) in t_best.items() if ok_end(h)), key=lambda t: t[0])[:150]
        best = None
        for da, ha, sa in A:
            for dt, ht, stt in T:
                if ha == ht:
                    continue
                ln = abs(ha[0] - ht[0]) + abs(ha[1] - ht[1])
                cost = da + dt + 1.0 * ln + (0 if ha[0] == ht[0] or ha[1] == ht[1] else 2.0)
                if best is not None and cost >= best[0]:
                    continue
                cost += self._over_bodies(ha, ht)
                if best is None or cost < best[0]:
                    best = (cost, ha, sa, ht, stt)
        if best is None:
            return None
        _, ha, sa, ht, stt = best
        pa = self._path(a_parent, sa)
        pt = self._path(t_parent, stt)  # from a tree hole to ht
        if len(pa) > 1:
            self._emit(pa, net, node, None)
        if len(pt) > 1:
            start = self.hole_pins.get(pt[0])
            if start is not None and self.pin_net.get(start) != net:
                start = None
            self._emit(pt, net, start, None)
        self.owner[ha] = net
        self.owner[ht] = net
        self.layout.conductors.append(Conductor("jumper", [ha, ht], net))
        self.lead_holes.update((ha, ht))
        return set(pa) | set(pt) | {ha, ht}


def net_orders(netlist: Netlist, parts: dict[str, PlacedPart], n_random: int, rng: random.Random):
    """A few net orderings to try: short nets first, long first, shuffles."""
    tmp = Layout(0, 0, parts)
    ph = tmp.pin_holes(netlist)
    nets = netlist.routable_nets()

    def hp(net):
        xs = [ph[n][0] for n in net.nodes]
        ys = [ph[n][1] for n in net.nodes]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    orders = [sorted(nets, key=lambda n: (hp(n), len(n.nodes))),
              sorted(nets, key=lambda n: (len(n.nodes), hp(n))),
              sorted(nets, key=lambda n: -hp(n))]
    for _ in range(n_random):
        o = list(nets)
        rng.shuffle(o)
        orders.append(o)
    return orders


def route_once(netlist: Netlist, parts: dict[str, PlacedPart], width: int, height: int,
               order) -> tuple[Layout, set[str]]:
    r = Router(netlist, parts, width, height)
    problems, failed = [], set()
    for net in order:
        p = r.route_net(net.name, list(net.nodes))
        if p:
            failed.add(net.name)
        problems += p
    r.layout.unrouted = problems
    return r.layout, failed


def route(netlist: Netlist, parts: dict[str, PlacedPart], width: int, height: int,
          order, passes: int = 4) -> RouteResult:
    """Route in `order`; nets that fail (or need a jumper) are ripped up and
    promoted to the front of the order for the next pass. Best pass wins."""
    order = list(order)
    best = None
    for _ in range(passes):
        layout, failed = route_once(netlist, parts, width, height, order)
        s = score(layout)
        if best is None or s < best[0]:
            best = (s, layout)
        jumpered = {c.net for c in layout.conductors if c.kind == "jumper"}
        promote = failed | jumpered
        if not promote:
            break
        order = [n for n in order if n.name in failed] + \
                [n for n in order if n.name in jumpered and n.name not in failed] + \
                [n for n in order if n.name not in promote]
    return RouteResult(best[1], best[1].unrouted)


def score(layout: Layout) -> float:
    s = layout.stats()
    return (1000 * len(layout.unrouted) + 40 * s["jumpers"] + 6 * s["bare_wires"]
            + s["bare_wire_length"] + 2 * s["solder_bridges"] + 0.3 * s["width"] * s["height"]
            + 0.5 * s["jumper_length"])
