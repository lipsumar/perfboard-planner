# perfboard-planner – notes for Claude

- Python, stdlib-only at runtime; `anthropic` is optional (lazy import). Venv: `.venv` (created with
  `--without-pip`; install with `python3 -m pip --python .venv/bin/python install ...`).
- uv: `uv run perfboard ui` works from a fresh clone (pyproject has [build-system], [dependency-groups]
  dev, extra `claude`; uv.lock committed). Don't `uv run` inside this repo's hand-made .venv casually
  (uv sync would manage it). uv binary for tests: tools/uv/uv (git-ignored).
- Tests: `.venv/bin/python -m pytest -q`. Every example layout must pass `perfboard.checker.check`.
- Regenerate examples: `scripts/render_examples.sh` (outputs committed in `examples/out/`).
- Design decisions and the physical model live in `docs/design.md` (keep it in sync).
- Key decisions: grid unit = 2.54 mm; bare conductors connect every pad they pass over; a pad
  belongs to at most one net; jumpers are insulated, on the top side, ends in lead-free holes
  outside bodies; legs ≤ reach with ≤ 1 corner; bridges only between adjacent pads (router uses
  ≤ 2 in a row); parts file entries edited by the user always win over inference.
- Claude inference model: `claude-opus-5-5`, structured JSON output; key only from
  `ANTHROPIC_API_KEY`, never written anywhere.
- Branch: work on `master` (Emmanuel allowed direct pushes to master for this repo; never force-push).
- README images: `scripts/make_readme_images.py` writes SVGs to `docs/img/`; PNGs are rasterised
  outside the project (resvg + DejaVu Sans), since the box has no fonts or browser.
- Routing/placement (see docs/design.md §3): one cost model in `router.py` (legs ≈ free, bridges
  cheap, wire = base + length + turns, jumper = last resort) scores both search and layouts.
  Jumpers are straight and never over a body (hard rule, checked). Negotiated congestion then
  legal commit; planner = SA starts + routed hill climbing (annealing lost an A/B) + bus rail
  tried fairly. Default `effort` 4 (~26 s on the largest example); keep it under ~30 s.
- Benchmark: `scripts/bench.py` (`bench/before.json` = first-version router, `bench/after.json`).
  Results must stay deterministic: never sum floats in set-iteration order.
- Max board size (`--max-size`/`--max-size-mm`): hard constraint (huge score penalty + placement
  pull + margins 0-2), either orientation unless `--no-rotate`; failure = exit 3, nothing written
  unless `--allow-oversize`. Smallest sizes per example: `bench/min_size.md` (`scripts/min_size.py`).
- Web UI (`perfboard ui`, `perfboard/ui/`, API in docs/ui.md, design §5): stdlib http.server + vanilla
  JS, no build/CDN. Thin API over workspace.py; layout runs = the CLI in a subprocess
  (`--report` JSON), so CLI/UI share options, exit codes, parts file. Tabs are a registry in app.js.
- Placement constraints (`constraints.py`, design §3): separate file `<netlist>.constraints.json`
  (or `--constraints`), never in the parts file. Coords = holes 0-based, top view, anchor = pad 1,
  rot clockwise. Hard: at/rot/span/mount (checker verifies); soft: edge/region/near (score
  300+30/hole). Pinned parts => absolute frame, origin top-left, board grows right/down, max-size
  not rotated. Exit 4 = conflict or unroutable pins. No constraints file => byte-identical results
  (keep it so: the no-constraint path must not consume RNG differently). Page test: `PERFBOARD_JSDOM=<node_modules>`
  enables tests/js/ui_dom_check.mjs (jsdom isn't a project dependency).
- Manual editor (`/editor`, docs/editor.md, design §6): `perfboard/ui/static/editor*.{html,css,js}`;
  physics in `editor-model.js` (DOM-free port of parts/checker); keep it in sync with the Python
  model: `tests/test_editor.py` compares both (footprints, checker verdicts on examples + mutations).
  Saves the planner's layout.json (+ `editor`, `check` keys) as `<name>.layout.json`. No style=
  attributes (CSP): use the CSSOM. SVG classes are prefixed `s-` (HTML `.ref` etc. collided).
- Angled two-lead parts (editor only, docs/editor.md): placed part `to` = pad 2's hole (rot ignored);
  body "orect" (oriented rect) / circle at the midpoint, lying-lead keep-out only checked when one of
  the two parts is free (legacy results stay byte-identical); span range `lead_span_mm` (dropped from
  to_dict when empty). Planner never produces `to`. Keep Python and editor-model.js identical
  (sqrt, not hypot, in new geometry).
- Jumpers (docs/editor.md#jumpers): straight between ANY two holes (any angle); only the two ends
  matter (no lead, not under a body, no short). Over a part body = checker WARNING (not error),
  same in editor-model.js; the planner/router still never does it (hard rule there, test on
  examples). Jumper length = Euclidean holes (int on a row/column, else round 2). Format unchanged.
- Browser tests: `scripts/setup_browser.sh` installs Playwright + chromium-headless-shell into
  git-ignored `tools/playwright/` (missing system libs/fonts extracted from .debs into a sysroot, no
  root); `source tools/pw-env.sh`. `tests/test_editor_e2e.py` skips when absent. Screenshots:
  `scripts/editor_screenshots.py` -> docs/img/editor_*.png (Read them to check the visuals).
