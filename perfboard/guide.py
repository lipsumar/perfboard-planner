"""Step-by-step build guide generated from a layout."""
from __future__ import annotations

from dataclasses import dataclass, field

from .layout import Layout
from .netlist import Netlist
from .parts import hole_name

HEIGHT_NAMES = {1: "flat parts", 2: "low parts (IC sockets, small caps)",
                3: "small upright parts", 4: "tall parts", 5: "connectors and controls"}


@dataclass
class Step:
    title: str
    lines: list[str]
    side: str = "bottom"                       # which view the snapshot shows
    show: set = field(default_factory=set)     # element keys added in this step
    phase: str = ""


def _path_text(path) -> str:
    return " → ".join(hole_name(*h) for h in path)


def _run_text(path) -> str:
    """Human description of a straight/L-shaped run."""
    segs = []
    start = path[0]
    prev_dir = None
    for a, b in zip(path, path[1:]):
        d = (b[0] - a[0], b[1] - a[1])
        if prev_dir is not None and d != prev_dir:
            segs.append(a)
        prev_dir = d
    segs.append(path[-1])
    pts = [start] + segs
    return " → ".join(hole_name(*p) for p in pts)


def build_steps(layout: Layout, netlist: Netlist) -> list[Step]:
    steps: list[Step] = []
    pin_hole = layout.pin_holes(netlist)
    pin_net = netlist.pin_net()
    conds = list(enumerate(layout.conductors))
    legs_by_pin = {c.pin: (i, c) for i, c in conds if c.kind == "leg"}

    steps.append(Step(
        "Prepare the board",
        [f"Cut a piece of bare perfboard of at least {layout.width} × {layout.height} holes "
         f"({layout.width * 2.54:.1f} × {layout.height * 2.54:.1f} mm).",
         "Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, "
         "as seen from the component (top) side. Mark A1 on both sides of the board.",
         "Bottom-side views are mirrored left/right: that's what you see after flipping the board "
         "over its vertical axis."],
        side="top", phase="prepare"))

    jumpers = [(i, c) for i, c in conds if c.kind == "jumper"]
    for i, c in jumpers:
        a, b = c.path
        steps.append(Step(
            f"Insulated jumper {hole_name(*a)}–{hole_name(*b)}",
            [f"On the top side, lay an insulated wire from {hole_name(*a)} to {hole_name(*b)} "
             f"(net {c.net}, ~{c.length() * 2.54 + 5:.0f} mm). Solder both ends on the back "
             "and trim them flush."],
            side="top", show={("cond", i)}, phase="jumpers"))

    order = sorted(layout.parts.values(), key=lambda p: (p.spec.height, p.ref))
    for p in order:
        spec = p.spec
        comp = netlist.components[p.ref]
        pads = p.pads()
        pin_txt = []
        keep_long = []
        for pin in comp.pins:
            pad = spec.pad_for(pin)
            lab = spec.pin_labels.get(pad)
            net = pin_net.get((p.ref, pin), "not connected")
            pin_txt.append(f"pin {pin}{f' ({lab})' if lab else ''} → {hole_name(*pads[pad])} [{net}]")
            if (p.ref, pin) in legs_by_pin:
                keep_long.append(f"pin {pin}")
        how = spec.package
        if p.free:
            how = (f"{spec.package}, {'lying flat, ' if spec.package == 'axial' else ''}at an angle, "
                   f"leads {p.span_mm():.1f} mm apart")
        elif spec.upright:
            how = "axial, standing upright"
        elif spec.package == "axial":
            how = f"axial, flat, leads bent at {spec.span * 2.54:.2f} mm"
        lines = [f"Insert {p.ref} ({comp.value}, {spec.kind}, {how}) from the top: "
                 + "; ".join(pin_txt) + "."]
        if spec.upright and not p.free:
            lines.append(f"Stand it upright with the body over {hole_name(*pads['1'])}; fold the "
                         f"top lead down into {hole_name(*pads['2'])}.")
        if spec.polarized:
            lines.append("Polarized: double-check the orientation (pin labels above).")
        if spec.notes:
            lines.append(f"Note: {spec.notes}.")
        if keep_long and len(keep_long) == len(comp.pins):
            lines.append("Leave all legs long: they get bent on the back later (step "
                         "'Bend legs'). Bend them slightly outward to hold the part.")
        elif keep_long:
            lines.append("Leave " + " and ".join(keep_long) + " long (bent on the back later). "
                         "Solder the other pin(s) now and trim them.")
        else:
            lines.append("Solder all pins and trim them.")
        steps.append(Step(f"Mount {p.ref} – {HEIGHT_NAMES.get(spec.height, '')}", lines,
                          side="top", show={("part", p.ref)}, phase="parts"))

    steps.append(Step("Flip the board",
                      ["Turn the board over its vertical (left/right) axis. All the next steps "
                       "follow the mirrored bottom view: column letters now run right to left."],
                      side="bottom", phase="flip"))

    for p in order:
        mine = [(i, c) for i, c in conds if c.kind == "leg" and c.pin[0] == p.ref]
        if not mine:
            continue
        lines = []
        for i, c in sorted(mine, key=lambda t: t[1].pin[1]):
            lines.append(
                f"{p.ref} pin {c.pin[1]} (net {c.net}) at {hole_name(*c.path[0])}: bend the leg flat "
                f"along {_run_text(c.path)} ({c.length()} hole{'s' if c.length() > 1 else ''}"
                f"{', one 90° corner' if c.corners() else ''}). Solder it at "
                f"{', '.join(hole_name(*h) for h in c.path)} and cut it just after "
                f"{hole_name(*c.path[-1])}.")
        steps.append(Step(f"Bend legs of {p.ref}", lines, side="bottom",
                          show={("cond", i) for i, _ in mine}, phase="legs"))

    bridges: dict[str, list] = {}
    for i, c in conds:
        if c.kind == "bridge":
            bridges.setdefault(c.net, []).append((i, c))
    for net, items in bridges.items():
        steps.append(Step(
            f"Solder bridges – net {net}",
            [f"Make a solder bridge between adjacent pads {hole_name(*c.path[0])} and "
             f"{hole_name(*c.path[1])}." for _, c in items],
            side="bottom", show={("cond", i) for i, _ in items}, phase="bridges"))

    for i, c in conds:
        if c.kind == "wire":
            steps.append(Step(
                f"Bare wire – net {c.net}",
                [f"Lay tinned bare wire flat on the back along {_run_text(c.path)} "
                 f"({c.length()} holes, {c.length() * 2.54:.1f} mm). Solder it to every pad it "
                 f"crosses ({_path_text(c.path)})."],
                side="bottom", show={("cond", i)}, phase="wires"))

    check_lines = ["Trim any remaining leg ends. Look for solder splashes between neighbouring pads.",
                   "With a multimeter in continuity mode, check each net:"]
    for net in netlist.nets:
        if len(net.nodes) < 2:
            continue
        holes = ", ".join(f"{r}.{p}@{hole_name(*pin_hole[(r, p)])}" for r, p in net.nodes)
        check_lines.append(f"{net.name}: {holes}")
    check_lines.append("Then check that neighbouring nets are NOT connected (especially power vs GND).")
    steps.append(Step("Inspect and test", check_lines, side="bottom", phase="test"))
    return steps
