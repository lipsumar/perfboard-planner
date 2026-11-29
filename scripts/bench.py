"""Benchmark: lay out every example netlist and print a quality table.

    .venv/bin/python scripts/bench.py                       # all examples
    .venv/bin/python scripts/bench.py --save bench/after.json --compare bench/before.json
    .venv/bin/python scripts/bench.py --effort 3 astable_555

The connectivity checker is the judge: a layout that fails it is reported as FAIL."""
from __future__ import annotations

import argparse
import inspect
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from perfboard.infer import HeuristicInferrer, resolve_parts  # noqa: E402
from perfboard.netlist import load_netlist  # noqa: E402
from perfboard.planner import plan  # noqa: E402
from perfboard.router import score  # noqa: E402

COLS = [("board", "Board"), ("parts", "Parts"), ("legs", "Legs"), ("bridges", "Bridges"),
        ("wires", "Wires"), ("wire_len", "Wire len"), ("wire_turns", "Wire turns"),
        ("jumpers", "Jumpers"), ("time", "Time (s)"), ("check", "Check")]
EXTRA = [("upright", "Upright"), ("short_span", "7.62 mm"), ("bus", "Bus")]


def run(name: str, **kw) -> dict:
    net = ROOT / "examples" / f"{name}.net"
    nl = load_netlist(net)
    specs, _ = resolve_parts(nl, ROOT / "examples" / f"{name}.parts.json", HeuristicInferrer())
    accepted = inspect.signature(plan).parameters
    t = time.time()
    res = plan(nl, specs, **{k: v for k, v in kw.items() if k in accepted and v is not None})
    dt = time.time() - t
    lay = res.layout
    st = lay.stats()
    wires = [c for c in lay.conductors if c.kind == "wire"]
    return {"name": name, "board": f"{lay.width}x{lay.height}", "area": lay.width * lay.height,
            "parts": len(nl.components), "legs": st["leg_bends"], "bridges": st["solder_bridges"],
            "wires": st["bare_wires"], "wire_len": st["bare_wire_length"],
            "wire_turns": sum(c.corners() for c in wires), "jumpers": st["jumpers"],
            "time": round(dt, 1),
            "check": ("OK" if res.check.ok else "FAIL") + ("" if res.fits else " (too big)"),
            "score": round(score(lay), 1),
            "upright": sum(1 for p in lay.parts.values() if p.spec.upright),
            "short_span": sum(1 for p in lay.parts.values() if p.spec.package == "axial" and 1 < p.spec.span < 4),
            "bus": "/".join(res.bus) if res.bus else "-"}


def table(rows: list[dict], before: dict | None = None) -> str:
    cols = COLS + (EXTRA if before is None else [])
    head = ["Example"] + [h for _, h in cols]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        cells = [r["name"]]
        for k, _ in cols:
            v = r.get(k, "")
            b = (before or {}).get(r["name"], {}).get(k)
            cells.append(f"{b} → {v}" if b is not None and b != v else f"{v}")
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--seeds", type=int)
    ap.add_argument("--effort", type=int)
    ap.add_argument("--max-size", help="board size limit for every example, e.g. 12x12")
    ap.add_argument("--save")
    ap.add_argument("--compare", help="earlier --save file: show before → after")
    a = ap.parse_args()
    names = a.names or sorted(p.stem for p in (ROOT / "examples").glob("*.net"))
    rows = []
    for n in names:
        lim = tuple(int(v) for v in a.max_size.lower().split("x")) if a.max_size else None
        r = run(n, seeds=a.seeds, effort=a.effort, max_size=lim)
        print(f"{n}: {r}", file=sys.stderr)
        rows.append(r)
    before = None
    if a.compare:
        before = {r["name"]: r for r in json.loads(Path(a.compare).read_text())}
    print(table(rows, before))
    if a.save:
        Path(a.save).parent.mkdir(parents=True, exist_ok=True)
        Path(a.save).write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
