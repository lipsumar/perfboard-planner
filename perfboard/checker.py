"""Independent connectivity + design-rule checker.

Works only from the physical layout (lead holes, leg bends, bridges, bare wires,
jumpers). A jumper is an insulated straight wire between any two holes (any angle); only its
two end holes connect, and one passing over a part body is a warning, not an error. It recomputes electrical nets with union-find over holes and compares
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
    constraints: list[dict] | None = None   # with constraints: every one, met or not
    constraint_errors: list[str] = field(default_factory=list)    # hard ones not met
    constraint_warnings: list[str] = field(default_factory=list)  # soft ones not met

    @property
    def ok(self) -> bool:
        return not (self.missing or self.shorts or self.rule_errors or self.constraint_errors)

    def summary(self) -> str:
        if self.ok:
            s = "OK: physical connectivity matches the netlist; no shorts; all design rules pass."
        else:
            s = (f"FAIL: {len(self.missing)} missing connection(s), {len(self.shorts)} short(s), "
                 f"{len(self.rule_errors)} rule error(s)"
                 + (f", {len(self.constraint_errors)} hard constraint(s) not met."
                    if self.constraint_errors else "."))
        return s

    def constraint_summary(self) -> str:
        if self.constraints is None:
            return ""
        hard = [i for i in self.constraints if i["hard"]]
        soft = [i for i in self.constraints if not i["hard"]]
        out = (f"constraints: {sum(i['ok'] for i in hard)} of {len(hard)} hard constraint(s) met "
               "(positions, rotations, spans)" if hard else "constraints: no hard ones")
        if soft:
            out += f"; {sum(i['ok'] for i in soft)} of {len(soft)} soft (edge/region/near) met"
        return out + "."

    def lines(self) -> list[str]:
        out = [self.summary()]
        out += [f"missing: {m}" for m in self.missing]
        out += [f"short: {s}" for s in self.shorts]
        out += [f"rule: {r}" for r in self.rule_errors]
        out += [f"warning: {w}" for w in self.warnings]
        if self.constraints is not None:
            out.append(self.constraint_summary())
            out += [f"constraint: {e}" for e in self.constraint_errors]
            out += [f"constraint (soft, not met): {w}" for w in self.constraint_warnings]
        return out


def _adjacent(a, b) -> bool:
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1


def _jumper_over(a, b, layout: Layout) -> str | None:
    """Ref of a part whose body a straight top-side jumper a-b (any direction) passes over."""
    n = max(abs(a[0] - b[0]), abs(a[1] - b[1])) * 4
    shapes = [(ref, pp.shape()) for ref, pp in layout.parts.items()]
    for i in range(1, n):
        t = i / n
        pt = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        for ref, sh in shapes:
            if point_in_shape(pt, sh, 0.05):
                return ref
    return None


def check(layout: Layout, netlist: Netlist, constraints=None) -> CheckResult:
    """`constraints` (constraints.Constraints, optional): also verify that the layout honours
    them. Hard ones (position, rotation, span, mount) are checked here from the placed parts
    alone; a miss is an error. Soft ones (edge, region, near) are measured and reported."""
    res = _check(layout, netlist)
    if constraints:
        _check_constraints(layout, constraints, res)
    return res


def _check_constraints(layout: Layout, cons, res: CheckResult) -> None:
    from .constraints import report_items
    items = report_items(cons, layout)
    for ref, c in cons.parts.items():
        pp = layout.parts.get(ref)
        if pp is None:
            continue
        # independent re-statement of the hard rules, straight from the placed part
        if c.at is not None and ((pp.x, pp.y) != tuple(c.at) or pp.rot * 90 != (c.rot or 0)):
            res.constraint_errors.append(
                f"{ref} must be at {hole_name(*c.at)} rotated {c.rot or 0}°, but its pad 1 is at "
                f"{hole_name(pp.x, pp.y) if pp.x >= 0 and pp.y >= 0 else (pp.x, pp.y)} rotated {pp.rot * 90}°")
        elif c.rot is not None and pp.rot * 90 != c.rot:
            res.constraint_errors.append(f"{ref} must be rotated {c.rot}°, it is {pp.rot * 90}°")
        upright = pp.spec.package == "axial" and pp.spec.span == 1 and not pp.free
        if c.span is not None and pp.free:
            res.constraint_errors.append(f"{ref} must have lead span {c.span}, its leads are placed "
                                         f"freely ({pp.span_mm():.2f} mm apart)")
        elif c.span is not None and pp.spec.span != c.span:
            res.constraint_errors.append(f"{ref} must have lead span {c.span}, it has {pp.spec.span}")
        if c.mount is not None and upright != (c.mount == "upright"):
            res.constraint_errors.append(f"{ref} must be mounted {c.mount}, it is "
                                         f"{'upright' if upright else 'flat'}")
    res.constraints = items
    res.constraint_warnings += [f"{i['ref']} {i['kind']}: {i['detail']}" for i in items
                                if not i["hard"] and not i["ok"]]


def _check(layout: Layout, netlist: Netlist) -> CheckResult:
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
        if pp.free:
            lo, hi = pp.spec.lead_span_range()
            d = pp.span_mm()
            if d < lo - 1e-9 or d > hi + 1e-9:
                res.rule_errors.append(f"{ref}: its leads are {d:.2f} mm apart, outside its lead "
                                       f"span range {lo:.2f}-{hi:.2f} mm")
    refs = list(layout.parts)
    for i, a in enumerate(refs):
        pa = layout.parts[a]
        for b in refs[i + 1:]:
            pb = layout.parts[b]
            la, lb = (pa.lead(), pb.lead()) if (pa.free or pb.free) else (None, None)
            if parts_conflict(pa.shape(), list(pa.pads().values()), pb.shape(), list(pb.pads().values()),
                              la, lb):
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
            # insulated: it may fly over holes, pads, leads and other conductors; only its two
            # ends connect. Over a part body it is allowed but flagged (the planner never does it).
            over = _jumper_over(c.path[0], c.path[1], layout)
            if over:
                res.warnings.append(f"{tag}: runs over a part body ({over}) on the top side")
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
