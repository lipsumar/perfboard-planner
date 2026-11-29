# perfboard-planner – notes for Claude

- Python, stdlib-only at runtime; `anthropic` is optional (lazy import). Venv: `.venv` (created with
  `--without-pip`; install with `python3 -m pip --python .venv/bin/python install ...`).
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
