"""Command line interface: perfboard {infer,layout,check}."""
from __future__ import annotations

import argparse
import json
import math
import re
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


def _mm(size: str) -> str:
    w, h = (int(v) for v in size.split("x"))
    return f"about {w * PITCH_MM:.0f} x {h * PITCH_MM:.0f} mm"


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


PITCH_MM = 2.54


def parse_size(text: str, mm: bool = False) -> tuple[int, int]:
    """'20x30' -> (20, 30) holes; with mm=True the numbers are millimetres and are
    converted to whole holes at the 2.54 mm pitch, rounding down."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[xX×*,]\s*(\d+(?:\.\d+)?)\s*", text)
    if not m:
        raise argparse.ArgumentTypeError(f"expected COLUMNSxROWS such as 20x30, got {text!r}")
    a, b = float(m.group(1)), float(m.group(2))
    if mm:
        a, b = math.floor(a / PITCH_MM + 1e-9), math.floor(b / PITCH_MM + 1e-9)
    elif a != int(a) or b != int(b):
        raise argparse.ArgumentTypeError(f"hole counts must be whole numbers, got {text!r}")
    if a < 1 or b < 1:
        raise argparse.ArgumentTypeError(f"board size {text!r} is too small")
    return int(a), int(b)


def cmd_layout(args) -> int:
    if args.max_size and args.max_size_mm:
        _log("error: give either --max-size or --max-size-mm, not both")
        return 2
    max_size = args.max_size or args.max_size_mm
    if args.max_size_mm:
        _log(f"Size limit {args.max_size_mm_text} mm = {max_size[0]}x{max_size[1]} holes "
             f"at the {PITCH_MM} mm pitch")
    report = {"title": args.title or Path(args.netlist).stem, "max_size": max_size}
    code = _layout(args, max_size, report)
    if args.report:
        report["exit_code"] = code
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return code


def _layout(args, max_size, report: dict) -> int:
    netlist, specs, status, parts_path = _resolve(args)
    inferred = [r for r, st in status.items() if st != "file"]
    if inferred:
        _log(f"Inferred physical data for {', '.join(inferred)} -> {parts_path} (review/edit it)")
    _log(f"Planning {len(netlist.components)} parts, {len(netlist.routable_nets())} nets...")
    res = plan(netlist, specs, seeds=args.seeds, effort=args.effort, bus=not args.no_bus,
               time_limit=args.time_limit, log=_log if args.verbose else None,
               max_size=max_size, rotate=not args.no_rotate)
    title = report["title"]
    st = res.layout.stats()
    report.update(fits=res.fits, rotated=res.rotated, reason=res.reason, smallest=res.smallest,
                  seconds=round(res.seconds, 2), tried=res.tried, bus=res.bus, stats=st,
                  check={"ok": res.check.ok, "lines": res.check.lines()}, written=False)
    if max_size and not res.fits:
        a, b = max_size
        _log(f"{title}: cannot be laid out within {a}x{b} holes"
             f"{'' if args.no_rotate or a == b else f' (or {b}x{a})'}: {res.reason}.")
        if res.smallest:
            _log(f"  smallest fully routed board found in this run: {res.smallest} holes "
                 f"({_mm(res.smallest)}); that is the layout --allow-oversize writes.")
        if not args.allow_oversize:
            _log("  Nothing written. Use a larger --max-size, or --allow-oversize to write the "
                 "best layout found anyway.")
            return 3
        _log("  --allow-oversize: writing the best layout found, which exceeds the limit.")
    out = Path(args.output) if args.output else Path(args.netlist).with_suffix("")
    write_outputs(out, res.layout, netlist, res.check, title)
    report.update(written=True, output=str(out))
    print(f"{title}: board {st['board']}; {st['leg_bends']} leg bends, {st['solder_bridges']} solder "
          f"bridges, {st['bare_wires']} bare wires ({st['bare_wire_length']} holes), "
          f"{st['jumpers']} jumpers  [{res.tried} routed layouts tried in {res.seconds:.1f} s]")
    if max_size and res.fits:
        a, b = max_size
        how = (f"rotated: its {st['width']} columns run along the {b}-hole side"
               if res.rotated else "as given")
        print(f"  fits the {a}x{b} limit ({how})")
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


def cmd_ui(args) -> int:
    from .ui.server import serve
    return serve(args.workspace, args.host, args.port, open_browser=args.open,
                 verbose=args.verbose)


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
    p.add_argument("--max-size", type=parse_size, metavar="COLSxROWS",
                   help="maximum board size in holes, e.g. 20x30 (hard limit; the board may be "
                        "turned, so 30x20 also fits, unless --no-rotate)")
    p.add_argument("--max-size-mm", metavar="WxH",
                   help="maximum board size in millimetres, e.g. 50x70 (2.54 mm pitch, rounded down)")
    p.add_argument("--no-rotate", action="store_true",
                   help="the --max-size orientation is fixed (columns x rows exactly)")
    p.add_argument("--allow-oversize", action="store_true",
                   help="if nothing fits the limit, still write the best layout found")
    p.add_argument("--title")
    p.add_argument("--report", metavar="FILE",
                   help="also write a JSON summary of the run (exit code, fit, stats, runtime)")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_layout)

    p = sub.add_parser("check", help="re-check a (possibly hand-edited) layout.json against a netlist")
    p.add_argument("layout")
    p.add_argument("netlist")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("ui", help="start the local web interface")
    p.add_argument("--host", default="127.0.0.1",
                   help="address to listen on (default 127.0.0.1: this machine only)")
    p.add_argument("--port", type=int, default=8765, help="port (default 8765; 0 = any free port)")
    p.add_argument("--workspace", default="perfboard-workspace",
                   help="folder for uploaded netlists, parts files and outputs "
                        "(default ./perfboard-workspace)")
    p.add_argument("--open", action="store_true", help="open the page in the default browser")
    p.add_argument("-v", "--verbose", action="store_true", help="log every request")
    p.set_defaults(fn=cmd_ui)

    args = ap.parse_args(argv)
    if getattr(args, "max_size_mm", None):
        args.max_size_mm_text = args.max_size_mm
        try:
            args.max_size_mm = parse_size(args.max_size_mm, mm=True)
        except argparse.ArgumentTypeError as e:
            ap.error(f"argument --max-size-mm: {e}")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
