"""Independent connectivity + design-rule checker.

Works only from the physical layout (lead holes, leg bends, bridges, bare wires,
jumpers). It recomputes electrical nets with union-find over holes and compares
the resulting pin partition with the netlist. The router's net labels are ignored."""
from __future__ import annotations

from dataclasses import dataclass, field

from .layout import Layout
from .netlist import Netlist
from .parts import hole_name, parts_conflict, point_in_shape


class UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, a):
        self.parent.setdefault(a, a)
        while self.parent[a] != a:
            self.parent[a] = self.parent[self.parent[a]]
            a = self.parent[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


@dataclass
class CheckResult:
    missing: list[str] = field(default_factory=list)   # nets split into several pieces
    shorts: list[str] = field(default_factory=list)    # different nets joined
    rule_errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.missing or self.shorts or self.rule_errors)

    def summary(self) -> str:
        if self.ok:
            s = "OK: physical connectivity matches the netlist; no shorts; all design rules pass."
        else:
            s = (f"FAIL: {len(self.missing)} missing connection(s), {len(self.shorts)} short(s), "
                 f"{len(self.rule_errors)} rule error(s).")
        return s

    def lines(self) -> list[str]:
        out = [self.summary()]
        out += [f"missing: {m}" for m in self.missing]
        out += [f"short: {s}" for s in self.shorts]
        out += [f"rule: {r}" for r in self.rule_errors]
        out += [f"warning: {w}" for w in self.warnings]
        return out


def _adjacent(a, b) -> bool:
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1


def _jumper_over(a, b, layout: Layout) -> str | None:
    """Ref of a part whose body a straight top-side jumper a-b passes over, if any."""
    n = max(abs(a[0] - b[0]), abs(a[1] - b[1])) * 4
    shapes = [(ref, pp.shape()) for ref, pp in layout.parts.items()]
    for i in range(1, n):
        t = i / n
        pt = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        for ref, sh in shapes:
            if point_in_shape(pt, sh, 0.05):
                return ref
    return None


def check(layout: Layout, netlist: Netlist) -> CheckResult:
    res = CheckResult()
    W, H = layout.width, layout.height

    def on_board(h):
        return 0 <= h[0] < W and 0 <= h[1] < H

    # --- placement rules -------------------------------------------------
    lead_owner: dict = {}
    body_cells: set = set()
    for ref, pp in layout.parts.items():
        for pad, h in pp.pads().items():
            if not on_board(h):
                res.rule_errors.append(f"{ref} pad {pad} at {h} is off the board")
            if h in lead_owner:
                res.rule_errors.append(f"two leads in hole {hole_name(*h)}: "
                                       f"{lead_owner[h]} and {ref}.{pad}")
            lead_owner[h] = f"{ref}.{pad}"
        body_cells |= pp.body_cells()
    refs = list(layout.parts)
    for i, a in enumerate(refs):
        pa = layout.parts[a]
        for b in refs[i + 1:]:
            pb = layout.parts[b]
            if parts_conflict(pa.shape(), list(pa.pads().values()), pb.shape(), list(pb.pads().values())):
                res.rule_errors.append(f"{a} and {b} collide (bodies overlap or a lead goes through a body)")

    # --- conductor rules --------------------------------------------------
    pin_holes = layout.pin_holes(netlist)
    legs_seen = set()
    for i, c in enumerate(layout.conductors):
        tag = f"{c.kind} #{i} ({c.describe()})"
        if any(not on_board(h) for h in c.path):
            res.rule_errors.append(f"{tag} leaves the board")
        if c.kind == "jumper":
            if len(c.path) != 2 or c.path[0] == c.path[1]:
                res.rule_errors.append(f"{tag}: a jumper needs two distinct end holes")
                continue
            for h in c.path:
                if h in lead_owner:
                    res.rule_errors.append(f"{tag}: end {hole_name(*h)} already holds lead {lead_owner[h]}")
                if h in body_cells:
                    res.rule_errors.append(f"{tag}: end {hole_name(*h)} is under a part body")
            over = _jumper_over(c.path[0], c.path[1], layout)
            if over:
                res.rule_errors.append(f"{tag}: runs over a part body ({over}) on the top side")
            continue
        if len(c.path) < 2:
            res.rule_errors.append(f"{tag}: needs at least 2 holes")
            continue
        if not all(_adjacent(a, b) for a, b in c.edges()):
            res.rule_errors.append(f"{tag}: steps must be between adjacent holes along the grid")
        if len(set(c.path)) != len(c.path):
            res.rule_errors.append(f"{tag}: path revisits a hole")
        if c.kind == "bridge" and len(c.path) != 2:
            res.rule_errors.append(f"{tag}: a solder bridge joins exactly two adjacent pads")
        if c.kind == "leg":
            if c.pin is None or c.pin not in pin_holes:
                res.rule_errors.append(f"{tag}: leg without a valid pin")
                continue
            ref, pin = c.pin
            spec = layout.parts[ref].spec
            reach = spec.pin_reach(spec.pad_for(pin))
            if c.path[0] != pin_holes[c.pin]:
                res.rule_errors.append(f"{tag}: leg of {ref}.{pin} must start at its own hole")
            if c.length() > reach:
                res.rule_errors.append(f"{tag}: leg of {ref}.{pin} is {c.length()} long, reach is {reach}")
            if c.corners() > 1:
                res.rule_errors.append(f"{tag}: a bent leg can have at most one corner")
            if c.pin in legs_seen:
                res.rule_errors.append(f"{tag}: {ref}.{pin} has more than one leg bend")
            legs_seen.add(c.pin)

    # --- electrical connectivity (union-find over holes) ------------------
    uf = UnionFind()
    for c in layout.conductors:
        for a, b in zip(c.path, c.path[1:]):
            uf.union(a, b)
    groups: dict = {}
    all_pads = dict(pin_holes)  # plus physical pads no netlist pin maps to (unused pins)
    used = set(pin_holes.values())
    for ref, pp in layout.parts.items():
        for pad, h in pp.pads().items():
            if h not in used:
                all_pads[(ref, f"pad{pad}")] = h
    for node, h in all_pads.items():
        groups.setdefault(uf.find(h), set()).add(node)

    pin_net = netlist.pin_net()
    for net in netlist.nets:
        roots = {uf.find(pin_holes[n]) for n in net.nodes}
        if len(roots) > 1:
            pieces = []
            for r in roots:
                pieces.append("{" + ", ".join(f"{a}.{b}" for a, b in sorted(groups[r]) if pin_net.get((a, b)) == net.name) + "}")
            res.missing.append(f"net {net.name} is split into {len(roots)} pieces: " + " ".join(pieces))
    for root, nodes in groups.items():
        nets = sorted({pin_net.get(n, f"<unconnected {n[0]}.{n[1]}>") for n in nodes})
        if len(nets) > 1:
            res.shorts.append("nets " + " + ".join(nets) + " are connected via "
                              + ", ".join(f"{a}.{b}" for a, b in sorted(nodes)))

    # --- warnings: conductors not reaching any pin -------------------------
    pin_roots = {uf.find(h) for h in all_pads.values()}
    for i, c in enumerate(layout.conductors):
        if uf.find(c.path[0]) not in pin_roots:
            res.warnings.append(f"{c.kind} #{i} ({c.describe()}) is not connected to any pin")
    return res
