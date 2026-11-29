"""Perfboard router: leg bends, solder bridges, bare wires, insulated jumpers.

Each net is grown as a Steiner tree (Prim style): connect the nearest
unconnected pin to the tree with a Dijkstra search whose cost model follows
how people build perfboards (see the constants below): bent legs are almost
free, 1-2 solder bridges are cheap, a bare wire run costs a fixed amount plus
its length plus its turns, and a top-side jumper (a straight hop between two
free holes that never passes over a part body) is the last resort.

All nets are routed together by negotiated congestion (PathFinder): first
every net is routed while sharing free holes is allowed but priced, and the
price of holes that several nets want rises each round. Then the nets are
committed one by one under the hard rule (a hole belongs to one net), with a
few rip-up-and-retry passes that move nets which failed or needed a jumper to
the front. The best committed layout wins.

A "bus" (an edge row reserved for one net, typically GND) can be given: its
holes start as part of that net's tree, and the rail is trimmed afterwards to
the stretch that is actually used."""
from __future__ import annotations

import heapq
import random
from dataclasses import dataclass, field
from itertools import count

from .layout import Conductor, Hole, Layout, PlacedPart
from .netlist import Netlist
from .parts import point_in_shape, shape_bounds

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

MAX_BRIDGE_CHAIN = 2   # middle runs up to this many steps become solder bridges

# ---- cost model (also used to score whole layouts) ----
LEG_STEP = 0.15        # a bent leg is free material; only a little effort
LEG_BASE = 0.3         # per bent leg (fewer pieces to bend is simpler)
BRIDGE = 1.5           # per solder bridge between adjacent pads
WIRE_BASE = 8.0        # per bare wire run: cut, tin, lay, solder both ends
WIRE_STEP = 1.0        # per hole of bare wire
WIRE_TURN = 2.5        # per 90 degree bend of a bare wire
JUMPER_BASE = 40.0     # an insulated top-side jumper: last resort
JUMPER_STEP = 0.7
JUMPER_MAX = 12        # longest jumper considered (holes)
JUMPER_OVER_LEAD = 2.0
JUMPER_STACK = 20.0
UNROUTED = 1000.0
UPRIGHT = 2.0          # per part stood upright (a bit less robust than flat)
AREA = 0.2             # per board hole: smaller boards are a secondary goal

NEAR_FOREIGN_PIN = 0.4  # taking a hole next to another net's unrouted pin
LOW_LIBERTY = 3.0
LAST_LIBERTY = 60.0

# mid-run codes in the search state
M0, M1, M2, M2T, MW = 0, 1, 2, 4, 3   # none, 1 step, 2 straight, 2 with a turn, wire

BODY_SHRINK = 0.05     # a jumper may graze a body outline, not pass over it


@dataclass
class RouteResult:
    layout: Layout
    unrouted: list[str]


@dataclass
class NetRoute:
    net: str
    conductors: list[Conductor] = field(default_factory=list)
    holes: set = field(default_factory=set)
    problems: list[str] = field(default_factory=list)
    cost: float = 0.0


class Router:
    def __init__(self, netlist: Netlist, parts: dict[str, PlacedPart], width: int, height: int,
                 bus: tuple[str, list[Hole]] | None = None):
        self.netlist = netlist
        self.parts = parts
        self.W, self.H = width, height
        self.layout = Layout(width, height, parts)
        self.pin_hole = self.layout.pin_holes(netlist)
        self.pin_net = netlist.pin_net()
        self.lead_holes = set(self.layout.lead_holes())
        self.body = set()
        for pp in parts.values():
            self.body |= pp.body_cells()
        self.shapes = [pp.shape() for pp in parts.values()]
        self.fixed: dict[Hole, str] = {}
        used = set(self.pin_hole.values())
        for node, h in self.pin_hole.items():
            self.fixed[h] = self.pin_net.get(node, f"NC:{node[0]}.{node[1]}")
        for ref, pp in parts.items():
            for pad, h in pp.pads().items():
                if h not in used:
                    self.fixed[h] = f"NC:{ref}.pad{pad}"
        self.bus = None
        if bus:
            self.bus = self._clip_bus(*bus)
            if self.bus:
                for h in self.bus[1]:
                    self.fixed[h] = self.bus[0]
        self.owner: dict[Hole, str] = dict(self.fixed)
        self.hole_pins: dict[Hole, tuple[str, str]] = {h: n for n, h in self.pin_hole.items()}
        self.reach_of = {}
        for node in self.pin_hole:
            spec = parts[node[0]].spec
            self.reach_of[node] = spec.pin_reach(spec.pad_for(node[1]))
        self.done_pins: set[tuple[str, str]] = set()
        self._edge_block = self._body_edges()
        self._hops: dict[Hole, list] = {}
        self.jumpers: list[tuple[Hole, Hole]] = []
        # negotiation state
        self.history: dict[Hole, float] = {}
        self.occ: dict[Hole, int] = {}
        self.pres = 0.0
        self.soft = False

    # ------------------------------------------------------------ helpers
    def _on(self, h: Hole) -> bool:
        return 0 <= h[0] < self.W and 0 <= h[1] < self.H

    def _clip_bus(self, net: str, holes: list[Hole]):
        """Longest contiguous stretch of the rail free of other nets' pads."""
        best, cur = [], []
        for h in holes:
            if self._on(h) and self.fixed.get(h, net) == net:
                cur.append(h)
                if len(cur) > len(best):
                    best = list(cur)
            else:
                cur = []
        return (net, best) if len(best) >= 3 else None

    def usable(self, h: Hole, net: str) -> bool:
        if not (0 <= h[0] < self.W and 0 <= h[1] < self.H):
            return False
        o = self.owner.get(h)
        return o is None or o == net

    def _extra(self, h: Hole, net: str, mine: set) -> float:
        """Price of taking a hole: congestion (negotiation) and blocking other pins."""
        if h in mine or self.owner.get(h) == net:
            return 0.0
        c = self.history.get(h, 0.0)
        if self.soft:
            o = self.occ.get(h, 0)
            if o:
                c += self.pres * o * (1.0 + c)
        return c + self._foreign_penalty(h, net)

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
            if self.soft:
                pen += NEAR_FOREIGN_PIN
                continue
            libs = 0
            for ex, ey in DIRS:
                q = (n[0] + ex, n[1] + ey)
                if q != h and self.usable(q, other):
                    libs += 1
            pen += LAST_LIBERTY if libs == 0 else LOW_LIBERTY if libs == 1 else NEAR_FOREIGN_PIN
        return pen

    # ------------------------------------------------------------ jumpers
    def _body_edges(self) -> set:
        """Grid edges ((x, y), axis) and holes ((x, y), 2) that lie under a part body,
        sampled at quarter pitch: a top-side jumper may not use them."""
        out = set()
        for sh in self.shapes:
            x0, y0, x1, y1 = shape_bounds(sh)
            for x in range(int(x0) - 1, int(x1) + 2):
                for y in range(int(y0) - 1, int(y1) + 2):
                    if point_in_shape((x, y), sh, BODY_SHRINK):
                        out.add(((x, y), 2))
                    for axis, (dx, dy) in ((0, (1, 0)), (1, (0, 1))):
                        for t in (0.25, 0.5, 0.75):
                            if point_in_shape((x + dx * t, y + dy * t), sh, BODY_SHRINK):
                                out.add(((x, y), axis))
                                break
        return out

    def jumper_ok(self, a: Hole, b: Hole) -> bool:
        """Hard rule: a straight top-side jumper never passes over a part body."""
        if a[0] != b[0] and a[1] != b[1]:
            n = max(abs(a[0] - b[0]), abs(a[1] - b[1])) * 4
            for i in range(1, n):
                t = i / n
                pt = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                if any(point_in_shape(pt, sh, BODY_SHRINK) for sh in self.shapes):
                    return False
            return True
        axis = 0 if a[1] == b[1] else 1
        lo, hi = sorted((a, b))
        h = lo
        while h != hi:
            if ((h, axis) in self._edge_block) or (h != lo and (h, 2) in self._edge_block):
                return False
            h = (h[0] + 1, h[1]) if axis == 0 else (h[0], h[1] + 1)
        return True

    def _hop_list(self, h: Hole) -> list:
        """Straight jumper hops from h: [(end, length, over-lead count, direction)]."""
        hops = self._hops.get(h)
        if hops is not None:
            return hops
        hops = []
        for k, (dx, dy) in enumerate(DIRS):
            axis = 0 if dy == 0 else 1
            cur, leads = h, 0
            for L in range(1, JUMPER_MAX + 1):
                nxt = (cur[0] + dx, cur[1] + dy)
                if not self._on(nxt):
                    break
                edge_start = cur if (dx > 0 or dy > 0) else nxt
                if (edge_start, axis) in self._edge_block:
                    break
                if L >= 2 and nxt not in self.body and nxt not in self.lead_holes:
                    hops.append((nxt, L, leads, k))
                if (nxt, 2) in self._edge_block:
                    break
                if nxt in self.lead_holes:
                    leads += 1
                cur = nxt
        self._hops[h] = hops
        return hops

    def _stack_penalty(self, a: Hole, b: Hole) -> float:
        pen = 0.0
        for p0, p1 in self.jumpers:  # don't stack jumpers along the same line
            for axis in (0, 1):
                o = 1 - axis
                if a[o] == b[o] == p0[o] == p1[o]:
                    lo, hi = sorted((a[axis], b[axis]))
                    lo2, hi2 = sorted((p0[axis], p1[axis]))
                    if min(hi, hi2) > max(lo, lo2):
                        pen += JUMPER_STACK
        return pen

    # ------------------------------------------------------------ search
    def _search(self, net: str, sources: dict[Hole, tuple[float, int]], finish: dict[Hole, float],
                mine: set, jumpers: bool = True):
        """Dijkstra over states (hole, dir, leg steps, leg corners, mid code, reach).

        sources: hole -> (start cost, leg reach of the pin there or 0).
        finish: hole -> cost to end there (tree holes 0, ends of a target pin's
        leg > 0). A jumper hop ends the current run; a new run starts at its far
        end. Returns (cost, end state, parent) or None."""
        heap = []
        tick = count()
        dist = {}
        parent = {}
        for h, (d0, reach) in sources.items():
            st = (h, -1, 0, 0, M0, reach) if reach > 0 else (h, -1, -1, 0, M0, 0)
            dist[st] = d0
            parent[st] = None
            heap.append((d0, next(tick), st, 0, d0))
        heapq.heapify(heap)
        price = {}
        W, H = self.W, self.H
        owner = self.owner
        lead_holes, body = self.lead_holes, self.body
        push, pop = heapq.heappush, heapq.heappop
        hop_min = JUMPER_BASE + 2 * JUMPER_STEP
        INF = 1e18
        while heap:
            d, _, st, kind, d_st = pop(heap)
            if kind == 1:   # terminal
                return d, st, parent
            if kind == 2:   # deferred jumper hops from st (cost so far d_st)
                h = st[0]
                for e, L, leads, k in self._hop_list(h):
                    o = owner.get(e)
                    if (o is not None and o != net) or e in lead_holes:
                        continue
                    ex = price.get(e)
                    if ex is None:
                        ex = price[e] = self._extra(e, net, mine)
                    nd = d_st + JUMPER_BASE + JUMPER_STEP * L + JUMPER_OVER_LEAD * leads + ex
                    if self.jumpers:
                        nd += self._stack_penalty(h, e)
                    ns = (e, -1, -1, 0, M0, 0)
                    if nd < dist.get(ns, INF):
                        dist[ns] = nd
                        parent[ns] = st
                        push(heap, (nd, next(tick), ns, 0, nd))
                continue
            if d > dist.get(st, INF):
                continue
            h, di, legs, corners, mid, reach = st
            if h in finish and parent[st] is not None:
                push(heap, (d + finish[h], next(tick), st, 1, d))
                if finish[h] == 0.0:
                    continue  # reached the tree: never extend through it
            back = di ^ 1 if di != -1 else -1
            for k, (dx, dy) in enumerate(DIRS):
                if k == back:
                    continue
                n = (h[0] + dx, h[1] + dy)
                if not (0 <= n[0] < W and 0 <= n[1] < H):
                    continue
                o = owner.get(n)
                if o is not None and o != net:
                    continue
                turn = di != -1 and k != di
                ex = price.get(n)
                if ex is None:
                    ex = price[n] = self._extra(n, net, mine)
                if legs >= 0:
                    nc = corners + (1 if turn else 0)
                    if legs + 1 <= reach and nc <= 1:
                        ns = (n, k, legs + 1, nc, M0, reach)
                        nd = d + LEG_STEP + (LEG_BASE if legs == 0 else 0.0) + ex
                        if nd < dist.get(ns, INF):
                            dist[ns] = nd
                            parent[ns] = st
                            push(heap, (nd, next(tick), ns, 0, nd))
                    ns = (n, k, -1, 0, M1, 0)
                    nd = d + BRIDGE + ex
                elif mid == M0:
                    ns = (n, k, -1, 0, M1, 0)
                    nd = d + BRIDGE + ex
                elif mid == M1:
                    ns = (n, k, -1, 0, M2T if turn else M2, 0)
                    nd = d + BRIDGE + ex
                elif mid == M2 or mid == M2T:
                    ns = (n, k, -1, 0, MW, 0)
                    nd = d + WIRE_BASE + 3 * WIRE_STEP - 2 * BRIDGE + WIRE_TURN * ((mid == M2T) + turn) + ex
                else:
                    ns = (n, k, -1, 0, MW, 0)
                    nd = d + WIRE_STEP + (WIRE_TURN if turn else 0.0) + ex
                if nd < dist.get(ns, INF):
                    dist[ns] = nd
                    parent[ns] = st
                    push(heap, (nd, next(tick), ns, 0, nd))
            if jumpers and h not in lead_holes and h not in body:
                push(heap, (d + hop_min, next(tick), st, 2, d))
        return None

    @staticmethod
    def _states(parent, st) -> list:
        out = []
        while st is not None:
            out.append(st)
            st = parent[st]
        return out[::-1]

    def _leg_ends(self, net: str, node, mine: set) -> dict[Hole, tuple[float, list[Hole]]]:
        """Every hole the (free) leg of `node` can reach: hole -> (cost, path from the pin)."""
        reach = self.reach_of.get(node, 0)
        start = self.pin_hole[node]
        out: dict[Hole, tuple[float, list[Hole]]] = {}
        if reach <= 0:
            return out
        for dx, dy in DIRS:
            path = [start]
            cost = LEG_BASE
            for i in range(1, reach + 1):
                h = (start[0] + dx * i, start[1] + dy * i)
                if not self.usable(h, net):
                    break
                path = path + [h]
                cost += LEG_STEP + self._extra(h, net, mine)
                if h not in out or cost < out[h][0]:
                    out[h] = (cost, path)
                for ex, ey in ((dy, dx), (-dy, -dx)):  # one corner
                    p2, c2 = path, cost
                    for j in range(1, reach - i + 1):
                        q = (h[0] + ex * j, h[1] + ey * j)
                        if not self.usable(q, net):
                            break
                        p2 = p2 + [q]
                        c2 += LEG_STEP + self._extra(q, net, mine)
                        if q not in out or c2 < out[q][0]:
                            out[q] = (c2, p2)
        return out

    def _emit(self, states: list, net: str, start_node, end_leg: tuple | None, route: NetRoute,
              legs_free: set):
        """Turn a state path into a source leg, bridges or wires, jumpers and a target leg."""
        segs, cur = [], [states[0]]
        for s in states[1:]:
            a, b = cur[-1][0], s[0]
            if abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1:
                cur.append(s)
            else:
                segs.append(cur)
                cur = [s]
        segs.append(cur)
        for idx, seg in enumerate(segs):
            path = [s[0] for s in seg]
            k = 0
            if idx == 0:
                for i, s in enumerate(seg):
                    if s[2] >= 1:
                        k = i
                if k and start_node is not None and start_node in legs_free:
                    route.conductors.append(Conductor("leg", path[:k + 1], net, start_node))
                    legs_free.discard(start_node)
                else:
                    k = 0
            mid = path[k:]
            steps = len(mid) - 1
            if 1 <= steps <= MAX_BRIDGE_CHAIN:
                for a, b in zip(mid, mid[1:]):
                    route.conductors.append(Conductor("bridge", [a, b], net))
            elif steps > MAX_BRIDGE_CHAIN:
                route.conductors.append(Conductor("wire", list(mid), net))
            route.holes.update(path)
            if idx + 1 < len(segs):
                route.conductors.append(Conductor("jumper", [path[-1], segs[idx + 1][0][0]], net))
        if end_leg is not None:
            node, lpath = end_leg
            route.conductors.append(Conductor("leg", list(lpath), net, node))
            legs_free.discard(node)
            route.holes.update(lpath)

    def _connect(self, net: str, node, tree: set, connected: list, legs_free: set,
                 route: NetRoute, jumpers: bool) -> bool:
        src = self.pin_hole[node]
        mine = route.holes
        finish: dict[Hole, float] = {h: 0.0 for h in tree}
        leg_end_of: dict[Hole, tuple] = {}
        for other in connected:
            if other in legs_free:
                for h, (c, p) in self._leg_ends(net, other, mine).items():
                    if h not in finish or c < finish[h]:
                        finish[h] = c
                        leg_end_of[h] = (other, p)
        reach = self.reach_of[node] if node in legs_free else 0
        found = self._search(net, {src: (0.0, reach)}, finish, mine, jumpers)
        if found is None:
            return False
        cost, st, parent = found
        states = self._states(parent, st)
        end = states[-1][0]
        end_leg = leg_end_of.get(end) if end not in tree else None
        self._emit(states, net, node, end_leg, route, legs_free)
        for c in route.conductors:
            if c.kind == "jumper" and tuple(c.path) not in self.jumpers:
                self.jumpers.append(tuple(c.path))
        route.cost += cost
        return True

    def route_net(self, net_name: str, nodes: list[tuple[str, str]], jumpers: bool = True) -> NetRoute:
        """Route one net against the current hole owners; nothing is committed."""
        route = NetRoute(net_name)
        n_jump = len(self.jumpers)
        holes = {n: self.pin_hole[n] for n in nodes}
        legs_free = {n for n in nodes if self.reach_of[n] > 0}
        tree: set[Hole] = set()
        connected: list = []
        if self.bus and self.bus[0] == net_name:
            tree |= set(self.bus[1])
            route.holes |= set(self.bus[1])
        else:
            first = min(nodes, key=lambda n: (holes[n][0], holes[n][1]))
            tree.add(holes[first])
            connected.append(first)
            route.holes.add(holes[first])
        while len(connected) < len(nodes):
            rest = [n for n in nodes if n not in connected]
            for n in rest:
                if holes[n] in route.holes:
                    tree.add(holes[n])
            nxt = min(rest, key=lambda n: min(abs(holes[n][0] - t[0]) + abs(holes[n][1] - t[1])
                                              for t in tree))
            if holes[nxt] in tree:
                connected.append(nxt)
                continue
            before = set(route.holes)
            if not self._connect(net_name, nxt, tree, connected, legs_free, route, jumpers):
                route.problems.append(f"{net_name}: could not connect {nxt[0]}.{nxt[1]}")
            tree |= route.holes - before
            tree.add(holes[nxt])
            connected.append(nxt)
        if self.soft:  # soft jumpers are only priced, not recorded
            del self.jumpers[n_jump:]
        return route

    def commit(self, route: NetRoute, nodes) -> None:
        self.layout.conductors += route.conductors
        for h in route.holes:
            self.owner[h] = route.net
        for c in route.conductors:
            if c.kind == "jumper":
                self.lead_holes.update(c.path)
                if tuple(c.path) not in self.jumpers:
                    self.jumpers.append(tuple(c.path))
        self.done_pins.update(nodes)

    def still_legal(self, route: NetRoute) -> bool:
        if not all(self.usable(h, route.net) for h in route.holes):
            return False
        for c in route.conductors:
            if c.kind == "jumper" and (set(c.path) & self.lead_holes or self._stack_penalty(*c.path)):
                return False
        return True

    # ------------------------------------------------------------ bus
    def trim_bus(self) -> None:
        """Cut the reserved rail down to the stretch the net actually uses."""
        if not self.bus:
            return
        net, holes = self.bus
        on_rail = set(holes)
        touched = set()
        for c in self.layout.conductors:
            if c.net == net:
                touched |= set(c.path) & on_rail
        for node, h in self.pin_hole.items():
            if h in on_rail and self.pin_net.get(node) == net:
                touched.add(h)
        idx = [i for i, h in enumerate(holes) if h in touched]
        if len(idx) < 2:
            return
        rail = holes[idx[0]:idx[-1] + 1]
        if len(rail) - 1 > MAX_BRIDGE_CHAIN:
            self.layout.conductors.insert(0, Conductor("wire", rail, net))
        else:
            for a, b in zip(rail, rail[1:]):
                self.layout.conductors.insert(0, Conductor("bridge", [a, b], net))


# ---------------------------------------------------------------- driver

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


def _bus_first(order, bus):
    if not bus:
        return list(order)
    return [n for n in order if n.name == bus[0]] + [n for n in order if n.name != bus[0]]


def negotiate(router: Router, nets, iterations: int):
    """PathFinder rounds on `router` (soft mode). Returns (routes by net, clean nets)."""
    router.soft = True
    router.pres = 0.6
    hist_inc = 1.5
    routes: dict[str, NetRoute] = {}
    users: dict[Hole, set] = {}
    for _ in range(iterations):
        for net in _bus_first(nets, router.bus):
            old = routes.get(net.name)
            if old is not None:
                for h in old.holes:
                    if router.fixed.get(h) is None:
                        users[h].discard(net.name)
                        router.occ[h] = len(users[h])
            r = router.route_net(net.name, list(net.nodes))
            routes[net.name] = r
            for h in r.holes:
                if router.fixed.get(h) is None:
                    users.setdefault(h, set()).add(net.name)
                    router.occ[h] = len(users[h])
        over = [h for h, u in users.items() if len(u) > 1]
        if not over:
            break
        for h in over:
            router.history[h] = router.history.get(h, 0.0) + hist_inc * (len(users[h]) - 1)
        router.pres *= 1.6
    bad = set()
    for u in users.values():
        if len(u) > 1:
            bad |= u
    clean = {n for n, r in routes.items() if n not in bad and not r.problems}
    router.soft = False
    return routes, clean


def route(netlist: Netlist, parts: dict[str, PlacedPart], width: int, height: int,
          order=None, iterations: int = 10, bus=None, passes: int = 3) -> RouteResult:
    """Negotiated-congestion routing of all nets, then a legal commit with rip-up.

    iterations: negotiation rounds (0 = plain sequential routing in `order`).
    passes: commit passes; after each, nets that failed or needed a jumper are
    moved to the front. The best committed layout is kept."""
    nets = list(order) if order is not None else netlist.routable_nets()
    soft_routes: dict[str, NetRoute] = {}
    clean: set[str] = set()
    history: dict = {}
    if iterations:
        probe = Router(netlist, parts, width, height, bus)
        soft_routes, clean = negotiate(probe, nets, iterations)
        history = probe.history
        # conflict-free nets first (they keep their negotiated route), then the rest
        nets = [n for n in nets if n.name in clean] + [n for n in nets if n.name not in clean]
    best = None
    od = nets
    for _ in range(max(1, passes)):
        r = Router(netlist, parts, width, height, bus)
        r.history = history
        od = _bus_first(od, r.bus)
        problems, trouble = [], set()
        for net in od:
            sr = soft_routes.get(net.name)
            if sr is not None and net.name in clean and r.still_legal(sr):
                nr = sr
            else:
                nr = r.route_net(net.name, list(net.nodes))
            r.commit(nr, net.nodes)
            problems += nr.problems
            if nr.problems or any(c.kind == "jumper" for c in nr.conductors):
                trouble.add(net.name)
        r.trim_bus()
        r.layout.unrouted = problems
        s = score(r.layout)
        if best is None or s < best[0]:
            best = (s, r.layout)
        if not trouble:
            break
        clean -= trouble
        od = [n for n in od if n.name in trouble] + [n for n in od if n.name not in trouble]
    return RouteResult(best[1], best[1].unrouted)


def score(layout: Layout) -> float:
    s = layout.stats()
    turns = sum(c.corners() for c in layout.conductors if c.kind == "wire")
    legs = sum(c.length() for c in layout.conductors if c.kind == "leg")
    upright = sum(1 for p in layout.parts.values()
                  if p.spec.package == "axial" and p.spec.span == 1)
    return (UNROUTED * len(layout.unrouted) + JUMPER_BASE * s["jumpers"]
            + JUMPER_STEP * s["jumper_length"]
            + WIRE_BASE * s["bare_wires"] + WIRE_STEP * s["bare_wire_length"] + WIRE_TURN * turns
            + BRIDGE * s["solder_bridges"] + LEG_STEP * legs + LEG_BASE * s["leg_bends"]
            + UPRIGHT * upright + AREA * s["width"] * s["height"])
