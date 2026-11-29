"""Command line interface: perfboard {infer,layout,check}."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checker import check
from .infer import make_inferrer, resolve_parts
from .layout import Conductor, Layout, PlacedPart
from .netlist import load_netlist
from .parts import PartSpec
from .planner import plan
from .render import write_outputs


def _log(msg):
    print(msg, file=sys.stderr)


def default_parts_path(net: Path) -> Path:
    return net.with_suffix(".parts.json")


def _parts_table(specs, status) -> str:
    hdr = f"{'ref':6} {'kind':12} {'package':8} {'pins':>4} {'spacing':>7} {'reach':>5}  {'source':10} {'conf':6} status"
    out = [hdr, "-" * len(hdr)]
    for ref, s in specs.items():
        spacing = s.row_spacing if s.package == "dip" else s.span
        src = s.source + ("*" if s.confirmed else "")
        out.append(f"{ref:6} {s.kind:12} {s.package:8} {s.pins:>4} {spacing:>7} {s.reach:>5}  "
                   f"{src:10} {s.confidence:6} {status.get(ref, '')}")
    return "\n".join(out)


def _resolve(args):
    net = Path(args.netlist)
    netlist = load_netlist(net)
    parts_path = Path(args.parts) if args.parts else default_parts_path(net)
    specs, status = resolve_parts(netlist, parts_path, make_inferrer(args.inference, log=_log),
                                  reinfer=getattr(args, "reinfer", False))
    return netlist, specs, status, parts_path


def cmd_infer(args) -> int:
    netlist, specs, status, parts_path = _resolve(args)
    print(_parts_table(specs, status))
    print(f"\nWrote {parts_path}. Review it, correct anything wrong (your edits always win), "
          "optionally set \"confirmed\": true, then run `perfboard layout`.")
    low = [r for r, s in specs.items() if s.confidence == "low"]
    if low:
        print("Low-confidence guesses, please check: " + ", ".join(low))
    return 0


def cmd_layout(args) -> int:
    netlist, specs, status, parts_path = _resolve(args)
    inferred = [r for r, st in status.items() if st != "file"]
    if inferred:
        _log(f"Inferred physical data for {', '.join(inferred)} -> {parts_path} (review/edit it)")
    _log(f"Planning {len(netlist.components)} parts, {len(netlist.routable_nets())} nets...")
    res = plan(netlist, specs, seeds=args.seeds, effort=args.effort, bus=not args.no_bus,
               time_limit=args.time_limit, log=_log if args.verbose else None)
    out = Path(args.output) if args.output else Path(args.netlist).with_suffix("")
    title = args.title or Path(args.netlist).stem
    write_outputs(out, res.layout, netlist, res.check, title)
    st = res.layout.stats()
    print(f"{title}: board {st['board']}; {st['leg_bends']} leg bends, {st['solder_bridges']} solder "
          f"bridges, {st['bare_wires']} bare wires ({st['bare_wire_length']} holes), "
          f"{st['jumpers']} jumpers  [{res.tried} routed layouts tried in {res.seconds:.1f} s]")
    for line in res.check.lines():
        print("  " + line)
    print(f"Output: {out / 'index.html'} (also top.svg, bottom.svg, build_guide.md, layout.json)")
    return 0 if res.check.ok else 1


def layout_from_dict(d: dict) -> Layout:
    parts = {}
    for p in d["parts"]:
        spec = PartSpec.from_dict(p["spec"])
        parts[p["ref"]] = PlacedPart(p["ref"], spec, p["x"], p["y"], (p["rot"] // 90) % 4)
    conds = [Conductor(c["kind"], [tuple(h) for h in c["path"]], c.get("net", ""),
                       tuple(c["pin"]) if c.get("pin") else None) for c in d["conductors"]]
    return Layout(d["width"], d["height"], parts, conds, d.get("unrouted", []))


def cmd_check(args) -> int:
    netlist = load_netlist(args.netlist)
    layout = layout_from_dict(json.loads(Path(args.layout).read_text(encoding="utf-8")))
    res = check(layout, netlist)
    for line in res.lines():
        print(line)
    return 0 if res.ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="perfboard", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("netlist", help="KiCad netlist (.net, S-expression export)")
        p.add_argument("--parts", help="parts file (default: <netlist>.parts.json)")
        p.add_argument("--inference", choices=["auto", "claude", "heuristic"], default="auto",
                       help="auto = Claude if ANTHROPIC_API_KEY is set, else offline heuristic")

    p = sub.add_parser("infer", help="infer physical part data into the editable parts file")
    common(p)
    p.add_argument("--reinfer", action="store_true",
                   help="re-infer entries that are neither confirmed nor edited by you")
    p.set_defaults(fn=cmd_infer)

    p = sub.add_parser("layout", help="place, route, check and render")
    common(p)
    p.add_argument("-o", "--output", help="output directory (default: next to the netlist)")
    p.add_argument("--seeds", type=int, default=8, help="number of initial placements (default 8)")
    p.add_argument("--effort", type=int, default=4,
                   help="refinement effort (default 4, about 25 s for 16 parts); 1 = quick, "
                        "higher = longer refinement, never worse than effort 1")
    p.add_argument("--time-limit", type=float, help="stop refining after this many seconds")
    p.add_argument("--no-bus", action="store_true", help="don't try a GND/power rail along an edge")
    p.add_argument("--title")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_layout)

    p = sub.add_parser("check", help="re-check a (possibly hand-edited) layout.json against a netlist")
    p.add_argument("layout")
    p.add_argument("netlist")
    p.set_defaults(fn=cmd_check)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
