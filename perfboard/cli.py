"""Command line interface: perfboard {infer,layout,check}."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

from .checker import check
from .constraints import ConstraintError, Constraints, default_path, load_constraints, validate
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


def _constraints(args, netlist_path) -> Constraints:
    """--constraints FILE, else <netlist>.constraints.json when it exists (--no-constraints:
    none). Raises ConstraintError for a malformed file."""
    if getattr(args, "no_constraints", False):
        return Constraints()
    if getattr(args, "constraints", None):
        return load_constraints(args.constraints)
    p = default_path(netlist_path)
    return load_constraints(p) if p.exists() else Constraints()


def _print_conflicts(title: str, cons: Constraints, errors: list[str]) -> None:
    _log(f"{title}: the placement constraints in {cons.source} can't be met:")
    for e in errors:
        _log(f"  - {e}")
    _log("  Nothing written. Fix the constraints file (perfboard constraints <netlist> shows "
         "them); exit code 4.")


def cmd_constraints(args) -> int:
    """Print the effective constraints and any conflict, without planning."""
    netlist, specs, _, _ = _resolve(args)
    try:
        cons = _constraints(args, args.netlist)
    except ConstraintError as exc:
        for m in exc.messages:
            _log(f"error: {m}")
        return 2
    if not cons.source:
        print(f"No constraints: {default_path(args.netlist)} doesn't exist and --constraints "
              "wasn't given. Every part is placed freely.")
        return 0
    print(f"Constraints from {cons.source} (holes, 0-based, top view; column 0 = left edge, "
          "row 0 = top edge):")
    if not cons:
        print("  (none)")
    for ref, c in cons.parts.items():
        if c.is_empty():
            continue
        kind = "hard" if (c.at or c.rot is not None or c.span or c.mount) else "soft"
        if (c.at or c.rot is not None or c.span or c.mount) and (c.edge or c.region or c.near):
            kind = "hard+soft"
        print(f"  {ref:6} {kind:9} {c.describe()}" + (f"   # {c.note}" if c.note else ""))
    max_size = args.max_size
    errors = validate(cons, netlist, specs, max_size)
    if cons.has_fixed:
        print("Pinned parts: the board's top-left hole is column 0, row 0; the board grows to "
              "the right and down as needed" + (f", up to {max_size[0]}x{max_size[1]} (as given, "
                                                "not turned)" if max_size else "") + ".")
    if errors:
        _print_conflicts(Path(args.netlist).stem, cons, errors)
        return 4
    print("No conflicts found.")
    return 0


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
    title = report["title"]
    try:
        cons = _constraints(args, args.netlist)
    except ConstraintError as exc:
        for m in exc.messages:
            _log(f"error: {m}")
        report["constraints"] = {"file": args.constraints, "errors": exc.messages}
        return 2
    if cons.source:
        report["constraints"] = {"file": cons.source, "lines": cons.lines()}
        _log(f"Constraints from {cons.source}: " + ("; ".join(cons.lines()) or "none"))
        errors = validate(cons, netlist, specs, max_size)
        if errors:
            report["constraints"].update(ok=False, errors=errors)
            _print_conflicts(title, cons, errors)
            return 4
        if cons.has_fixed and max_size and not args.no_rotate and max_size[0] != max_size[1]:
            _log(f"Pinned parts: the {max_size[0]}x{max_size[1]} limit is used as given (not "
                 "turned), since the positions are relative to the board.")
    _log(f"Planning {len(netlist.components)} parts, {len(netlist.routable_nets())} nets...")
    res = plan(netlist, specs, seeds=args.seeds, effort=args.effort, bus=not args.no_bus,
               time_limit=args.time_limit, log=_log if args.verbose else None,
               max_size=max_size, rotate=not args.no_rotate,
               constraints=cons if cons else None)
    st = res.layout.stats()
    report.update(fits=res.fits, rotated=res.rotated, reason=res.reason, smallest=res.smallest,
                  seconds=round(res.seconds, 2), tried=res.tried, bus=res.bus, stats=st,
                  check={"ok": res.check.ok, "lines": res.check.lines()}, written=False)
    if cons:
        hard = [i for i in res.constraints if i["hard"]]
        report["constraints"].update(
            ok=res.constraints_ok, items=res.constraints, reason=res.constraint_reason,
            unconstrained=res.unconstrained, hard_ok=all(i["ok"] for i in hard),
            summary=res.check.constraint_summary(),
            pinned={r: list(v[:2]) + [v[2] * 90] for r, v in cons.fixed().items()})
    if cons and not res.constraints_ok and res.fits:
        _log(f"{title}: cannot be laid out with these placement constraints: "
             f"{res.constraint_reason}.")
        if res.unconstrained:
            _log(f"  Without the constraints, a quick search routes everything on a "
                 f"{res.unconstrained} board: move or unpin some parts.")
        if not args.allow_unrouted:
            _log("  Nothing written (exit code 4). Loosen the constraints, or use "
                 "--allow-unrouted to write the best layout found anyway.")
            return 4
        _log("  --allow-unrouted: writing the best layout found, which fails the check.")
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
    if cons and res.check.ok and res.constraints:
        soft_bad = [i for i in res.constraints if not i["hard"] and not i["ok"]]
        if soft_bad:
            print("  (soft constraints are wishes: they are scored heavily but may be missed "
                  "when routing needs it)")
    print(f"Output: {out / 'index.html'} (also top.svg, bottom.svg, build_guide.md, layout.json)")
    return 0 if res.check.ok else 1


def layout_from_dict(d: dict) -> Layout:
    parts = {}
    for p in d["parts"]:
        spec = PartSpec.from_dict(p["spec"])
        parts[p["ref"]] = PlacedPart(p["ref"], spec, p["x"], p["y"], (p["rot"] // 90) % 4,
                                     tuple(p["to"]) if p.get("to") is not None else None)
    conds = [Conductor(c["kind"], [tuple(h) for h in c["path"]], c.get("net", ""),
                       tuple(c["pin"]) if c.get("pin") else None) for c in d["conductors"]]
    return Layout(d["width"], d["height"], parts, conds, d.get("unrouted", []))


def cmd_check(args) -> int:
    netlist = load_netlist(args.netlist)
    layout = layout_from_dict(json.loads(Path(args.layout).read_text(encoding="utf-8")))
    try:
        cons = _constraints(args, args.netlist)
    except ConstraintError as exc:
        for m in exc.messages:
            _log(f"error: {m}")
        return 2
    if cons.source:
        print(f"(with the constraints from {cons.source})")
    res = check(layout, netlist, cons if cons else None)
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
    p.add_argument("--constraints", metavar="FILE",
                   help="placement constraints (default: <netlist>.constraints.json if it exists)")
    p.add_argument("--no-constraints", action="store_true",
                   help="ignore <netlist>.constraints.json")
    p.add_argument("--allow-unrouted", action="store_true",
                   help="if the pinned parts leave connections unrouted, still write the best "
                        "layout found (exit code 1 instead of 4)")
    p.add_argument("--title")
    p.add_argument("--report", metavar="FILE",
                   help="also write a JSON summary of the run (exit code, fit, stats, runtime)")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_layout)

    p = sub.add_parser("check", help="re-check a (possibly hand-edited) layout.json against a netlist")
    p.add_argument("layout")
    p.add_argument("netlist")
    p.add_argument("--constraints", metavar="FILE",
                   help="also check these placement constraints (default: "
                        "<netlist>.constraints.json if it exists)")
    p.add_argument("--no-constraints", action="store_true")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("constraints", help="print the effective placement constraints and "
                                           "any conflict (no planning)")
    common(p)
    p.add_argument("--constraints", metavar="FILE",
                   help="constraints file (default: <netlist>.constraints.json)")
    p.add_argument("--max-size", type=parse_size, metavar="COLSxROWS",
                   help="also check pinned parts against this board size")
    p.set_defaults(fn=cmd_constraints)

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
