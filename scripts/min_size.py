"""Find (roughly) the smallest board each example fits on, using --max-size.

    .venv/bin/python scripts/min_size.py [names...] [--effort N]

Greedy: start from the unconstrained layout, then keep asking for one hole less
on the longer side (then the shorter side) until neither works. A size counts as
feasible only when the layout passes the connectivity checker. Board orientation
is free (a 9x11 limit also accepts 11x9)."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from perfboard.infer import HeuristicInferrer, resolve_parts  # noqa: E402
from perfboard.netlist import load_netlist  # noqa: E402
from perfboard.planner import plan  # noqa: E402


def smallest(name: str, effort: int, log=print) -> dict:
    nl = load_netlist(ROOT / "examples" / f"{name}.net")
    specs, _ = resolve_parts(nl, ROOT / "examples" / f"{name}.parts.json", HeuristicInferrer())
    t = time.time()
    res = plan(nl, specs, effort=effort)
    free = (res.layout.width, res.layout.height)
    best = tuple(sorted(free, reverse=True))
    log(f"{name}: unconstrained {free[0]}x{free[1]}")
    failed = set()
    while True:
        tries = [(best[0] - 1, best[1]), (best[0], best[1] - 1)]
        tries = [tuple(sorted(s, reverse=True)) for s in tries if min(s) >= 1]
        tries = [s for s in dict.fromkeys(tries) if s not in failed]
        progress = False
        for lim in tries:
            r = plan(nl, specs, effort=effort, max_size=lim)
            ok = r.fits and r.check.ok
            log(f"  {lim[0]}x{lim[1]}: {'fits as ' + f'{r.layout.width}x{r.layout.height}' if ok else 'no: ' + r.reason}")
            if ok:
                best = tuple(sorted((r.layout.width, r.layout.height), reverse=True))
                progress = True
                break
            failed.add(lim)
        if not progress:
            break
    return {"name": name, "free": f"{free[0]}x{free[1]}", "smallest": f"{best[0]}x{best[1]}",
            "area_free": free[0] * free[1], "area_min": best[0] * best[1],
            "seconds": round(time.time() - t)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--effort", type=int, default=4)
    a = ap.parse_args()
    names = a.names or sorted(p.stem for p in (ROOT / "examples").glob("*.net"))
    rows = [smallest(n, a.effort) for n in names]
    print("| Example | Default board | Smallest found | Area |")
    print("|---|---|---|---|")
    for r in rows:
        print(f"| {r['name']} | {r['free']} | {r['smallest']} | {r['area_free']} → {r['area_min']} holes |")


if __name__ == "__main__":
    main()
