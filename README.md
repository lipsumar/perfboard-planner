# perfboard-planner

Turns a KiCad netlist into a **buildable layout for bare perfboard** (2.54 mm grid, isolated pads):
it places the parts, then plans how every connection is physically made on the back of the board,
the way people actually build perfboards:

* **bent component legs** run along the grid to the next pads (orange),
* **solder bridges** join adjacent pads (grey),
* **bare wire** runs along the grid on the back where needed (blue),
* **insulated jumpers** on the top side as a last resort (red); only these may cross other
  conductors, and never over a part body.

Bare runs never cross and never touch another net. All nets are routed together (negotiated
congestion, then a legal commit with rip-up), and the placement is refined *with the router in
the loop*: parts are moved, rotated, swapped, put on a shorter lead span or stood upright, and a
GND/supply rail along a board edge is tried, keeping whatever gives the cheapest build. An **independent connectivity checker**
rebuilds the nets from the physical layout alone (union-find over pads) and compares them with the
netlist: missing connections, shorts, and design-rule violations (leg reach, bridge length,
lead holes, body collisions...).

Output: a top view, a mirrored bottom view, and a **step-by-step build guide** (HTML page with a
snapshot per step, plus Markdown), and `layout.json`.

See [`docs/design.md`](docs/design.md) for the physical model, the algorithms, and the open questions.

## Setup

Python ≥ 3.10. There are no runtime dependencies for the offline mode.

```bash
python3 -m venv .venv                     # if ensurepip is missing: python3 -m venv --without-pip .venv
.venv/bin/python -m pip install pytest    #   then: python3 -m pip --python .venv/bin/python install pytest
.venv/bin/python -m pip install anthropic # optional, for Claude-based part inference
```

## Web interface

For using the tool without the command line, there is a small local web UI. It needs nothing
beyond Python's standard library, has no build step and no CDN, and works offline:

```bash
.venv/bin/python -m perfboard ui --open        # or: python3 -m perfboard ui --port 8765
# perfboard UI on http://127.0.0.1:8765/  (workspace: ./perfboard-workspace)
```

On a Mac: install Python 3.10 or later (from python.org or `brew install python`; the system
`python3` may be too old), clone the repository, `cd` into it, and run `python3 -m perfboard ui --open`.
That opens the page in your default browser. To enable Claude inference, start it with
`ANTHROPIC_API_KEY=... python3 -m perfboard ui --open` (and `python3 -m pip install anthropic`).
Stop it with Ctrl+C.

The page has four steps:

1. **Netlist**: pick one of the bundled examples, upload a KiCad `.net` file, or paste one. Each
   one becomes a project in the workspace folder (`./perfboard-workspace/`, change it with
   `--workspace`), and recent projects can be opened again.
2. **Parts**: the inferred parts in an editable table: kind, package, pins, lead span (or DIP row
   spacing), span options (`1` = upright), leg reach, reach per pin, pin map, confirmed, and the
   source (heuristic, Claude, user) with the confidence. `JSON…` edits every field of an entry, for
   example `custom_pins`. **Save** writes the parts file that the CLI uses too, with the same rule:
   your edits always win. **Re-run inference** refreshes the entries you haven't touched, with the
   heuristic, or with Claude when `ANTHROPIC_API_KEY` is set in the server's environment (the page
   says whether it is). **Reset** forgets one entry and infers it again.
3. **Options & run**: the `layout` options (title, effort, seeds, time limit, maximum size in holes
   or mm, fixed orientation, allow oversize, no bus rail). **Run** starts the layout in the
   background with a live log and a **Cancel** button. Errors are shown with their meaning, for
   example exit code 3: no layout fits the maximum size, with the smallest size that worked.
4. **Results**: stats (board size, leg bends, bridges, bare wires and their length, jumpers,
   runtime), the connectivity check, top and mirrored bottom views, and the build guide one step at
   a time (Previous/Next or the arrow keys) with the snapshot of each step. Download links cover
   the SVG, HTML, Markdown and JSON outputs.

The server listens on 127.0.0.1 only, unless you pass `--host`. Uploaded files are only parsed,
never executed, and the API key never appears in a page or a log. The JSON API the page uses is
described in [`docs/ui.md`](docs/ui.md).

## Usage

```bash
# 1. Infer physical part data (package, lead spacing, leg reach) -> editable parts file
.venv/bin/python -m perfboard infer examples/astable_555.net
#    writes examples/astable_555.parts.json and prints a review table

# 2. Edit the parts file if anything is wrong (your edits always win), then lay out:
.venv/bin/python -m perfboard layout examples/astable_555.net -o out/555
#    -> out/555/index.html, top.svg, bottom.svg, build_guide.md, layout.json
#    exit code 1 if the connectivity check fails

# 3. Optional: re-check a layout.json, for example after editing it by hand
.venv/bin/python -m perfboard check out/555/layout.json examples/astable_555.net
```

`layout` runs `infer` automatically if the parts file doesn't exist yet. Useful options:

* `--effort N`: refinement work (default 4: about 10–26 s on the examples). Higher values keep
  refining the same layout (for example `--effort 8` adds a few seconds) and never score worse
  than `--effort 1` (the quick setting, about 20% faster).
* `--time-limit SECONDS`: stop refining after that long and keep the best layout so far.
* `--seeds N`: number of initial placements (default 8).
* `--no-bus`: don't try a GND/supply rail along an edge.
* `--max-size COLSxROWS` (holes) or `--max-size-mm WxH` (millimetres, converted at 2.54 mm and
  rounded down): a hard limit on the board, see below. `--no-rotate` fixes the orientation, and
  `--allow-oversize` writes the best layout found when nothing fits.
* `--inference heuristic|claude|auto`, `--parts FILE`, `-v` (prints the search progress),
  `--report FILE` (a JSON summary of the run: exit code, fit, stats, check, runtime).

Results are deterministic: the same inputs and options give the same layout.

### Maximum board size

By default the board is as large as the best layout needs. To fit a board you already have, give
a limit. A board turned by 90° counts too, so `--max-size 8x9` also accepts a 9x8 layout, and the
output says which orientation was used:

```bash
.venv/bin/python -m perfboard layout examples/astable_555.net --max-size 9x8 -o out/555-small
# astable_555: board 9 x 8 holes (22.9 x 20.3 mm); 13 leg bends, 6 solder bridges,
#   5 bare wires (22 holes), 3 jumpers  [204 routed layouts tried in 11.5 s]
#   fits the 9x8 limit (as given)
#   OK: physical connectivity matches the netlist; no shorts; all design rules pass.

.venv/bin/python -m perfboard layout examples/astable_555.net --max-size 8x8 -o out/555-small
# astable_555: cannot be laid out within 8x8 holes: the parts fit inside 8x8 holes, but there is
#   not enough room to route: 3 connection(s) could not be routed without a short (...).
#   smallest fully routed board found in this run: 12x10 holes (about 30 x 25 mm); ...
#   Nothing written. Use a larger --max-size, or --allow-oversize to write the best layout found anyway.
# (exit code 3)
```

The limit is never traded against anything else. Placement is pulled inside it, margins of 0–2
holes are tried, and the search spends its effort on layouts that fit. A smaller board usually
costs more wire and jumpers: the 555 goes from 2 wires and 1 jumper at 13x11 to 5 wires and
3 jumpers at 9x8. If no layout fits and passes the checker, nothing is written and the exit code
is 3. Smallest boards found per example (`scripts/min_size.py`):

| Example | Default board | Smallest found | Area (holes) |
|---|---|---|---|
| astable_555 | 13x11 | 9x8 | 143 → 72 |
| ce_amplifier | 9x13 | 8x8 | 117 → 64 |
| led_resistor | 4x8 | 4x3 | 32 → 12 |
| lm317_psu | 15x12 | 11x10 | 180 → 110 |
| multivibrator | 11x12 | 8x7 | 132 → 56 |
| opamp_preamp | 13x15 | 12x10 | 195 → 120 |
| regulator_7805 | 12x9 | 8x7 | 108 → 56 |

### Part inference: Claude or offline

* `--inference auto` (default) uses Claude if the `ANTHROPIC_API_KEY` environment variable is set,
  and the offline heuristic otherwise. The key is never stored or written anywhere.
* The Claude backend (`perfboard/infer/claude.py`) sends the component list (ref, value, symbol,
  description, pins) and gets structured JSON back. Any invalid answer or API error falls back to
  the heuristic for that component.
* The heuristic recognises R, C (ceramic vs electrolytic from the value or symbol), L, D, LED,
  transistors (TO-92 / TO-220 by part name), regulators, DIP ICs, headers, terminals, pots, crystals,
  and KiCad footprint names if the netlist has them.

### The parts file (confirm / correct)

`<netlist>.parts.json` holds one entry per component, for example:

```json
{"ref": "R1", "kind": "resistor", "package": "axial", "pins": 2, "span": 4, "reach": 4, ...}
```

* `package`: `axial`, `radial`, `to92`, `to220`, `dip`, `sip`, `custom` (with `custom_pins`).
* `span`: lead spacing (or SIP pitch) in grid steps. `row_spacing`: for DIP.
* `span_options` (axial parts only): the spans the planner may choose from, for example
  `[4, 3, 1]` for a 1/4 W resistor: flat at 10.16 mm, flat at 7.62 mm, or **standing upright**
  (`1`). The heuristic sets this for resistors and diodes. Use `[]` (or a single value) to force
  `span`, for example for a power resistor that must lie flat.
* `reach`: how many grid steps a lead can be bent along the back (`reach_per_pin` to override a
  single pin).
* `pin_map`: maps netlist pin names to pad numbers, for odd pinouts.

Entries you edit are detected and kept (`source` becomes `user`). Set `"confirmed": true` to freeze
an entry even if the netlist value changes later. `infer --reinfer` refreshes only entries you
haven't touched.

## Worked example: a 555 astable LED flasher

**1. Input.** A KiCad netlist (*File → Export → Netlist* in Eeschema). Excerpt of
[`examples/astable_555.net`](examples/astable_555.net):

```lisp
(export (version "E")
  (components
    (comp (ref "U1") (value "NE555P")
      (libsource (lib "Timer") (part "NE555P") (description "Precision Timers, 555 compatible")))
    (comp (ref "C1") (value "10uF")
      (libsource (lib "Device") (part "C_Polarized") (description "Polarized capacitor")))
    ...)
  (nets
    (net (code "4") (name "THR")
      (node (ref "U1") (pin "6"))
      (node (ref "U1") (pin "2"))
      (node (ref "R2") (pin "2"))
      (node (ref "C1") (pin "1")))
    ...))
```

**2. Infer the physical parts.** Without `ANTHROPIC_API_KEY`, the offline heuristic is used:

```console
$ .venv/bin/python -m perfboard infer examples/astable_555.net
ref    kind         package  pins spacing reach  source     conf   status
-------------------------------------------------------------------------
U1     ic           dip         8       3     0  heuristic  high   inferred
R1     resistor     axial       2       4     4  heuristic  high   inferred
...
C1     electrolytic radial      2       1     3  heuristic  high   inferred
D1     led          radial      2       1     3  heuristic  high   inferred
J1     connector    sip         2       1     0  heuristic  medium inferred

Wrote examples/astable_555.parts.json. Review it, correct anything wrong (your edits always win), ...
```

Excerpt of the generated parts file, [`examples/astable_555.parts.json`](examples/astable_555.parts.json)
(spacing and reach are in 2.54 mm grid steps; edit them and they're kept):

```json
{"ref": "U1", "kind": "ic", "package": "dip", "pins": 8, "row_spacing": 3, "reach": 0, "height": 2,
 "notes": "DIP-8 (use a socket); pins can't be bent", "source": "heuristic", "confirmed": false, ...}
{"ref": "C1", "kind": "electrolytic", "package": "radial", "pins": 2, "span": 1, "body_mm": 5.0,
 "reach": 3, "polarized": true, "pin_labels": {"1": "+", "2": "-"}, "source": "heuristic", ...}
```

**3. Lay out, route and check** (about 13 s):

```console
$ .venv/bin/python -m perfboard layout examples/astable_555.net -o out/555
Planning 9 parts, 7 nets...
astable_555: board 13 x 11 holes (33.0 x 27.9 mm); 13 leg bends, 9 solder bridges, 2 bare wires (7 holes), 1 jumpers  [212 routed layouts tried in 13.3 s]
  OK: physical connectivity matches the netlist; no shorts; all design rules pass.
Output: out/555/index.html (also top.svg, bottom.svg, build_guide.md, layout.json)
```

The last line of the check comes from the independent checker. You can rerun it on its own:
`perfboard check out/555/layout.json examples/astable_555.net`. If anything is wrong, it lists
each missing connection (`missing: net THR is split into 2 pieces: ...`) or short, and exits with code 1.

**4. Result.** In the top view, the red line is the insulated jumper on the component side. The
bottom view is mirrored, as you see it after flipping the board. Orange lines are bent legs,
grey ones solder bridges, blue ones bare wire, and the dashed red line is the jumper seen
through the board.

| Top (component side) | Bottom (copper side, mirrored) |
|---|---|
| <img src="docs/img/astable_555_top.png" width="360" alt="555 top view"> | <img src="docs/img/astable_555_bottom.png" width="360" alt="555 bottom view, mirrored"> |

**5. Build guide.** It has 27 steps, each with a snapshot that highlights what to do in that step.
Three of them:

| Step 8: mount U1 | Step 13: bend the legs of R1 | Step 25: bare wire, net GND |
|---|---|---|
| <img src="docs/img/astable_555_step1.png" width="260" alt="step 8"> | <img src="docs/img/astable_555_step2.png" width="260" alt="step 13"> | <img src="docs/img/astable_555_step3.png" width="260" alt="step 25"> |
| Insert U1 (NE555P, DIP-8, use a socket) from the top: pin 1 → F7 [GND]; pin 2 → F6 [THR]; … Solder all pins and trim them. | R1 pin 1 (net VCC) at G10: bend the leg flat along G10 → E10 → E8 (4 holes, one 90° corner). Solder it at G10, F10, E10, E9, E8 and cut it just after E8. | Lay tinned bare wire flat on the back along I4 → I8 (4 holes, 10.2 mm). Solder it to every pad it crosses. |

The full guide is [`examples/out/astable_555/build_guide.md`](examples/out/astable_555/build_guide.md)
(Markdown), or `index.html` (all steps with snapshots, see [Viewing the output](#viewing-the-output)).
To regenerate these images: `.venv/bin/python scripts/make_readme_images.py`, which writes SVGs
to `docs/img/`. The PNGs were rasterised from them with resvg and the DejaVu Sans font.

The results for all seven examples are in the table below.

## Examples

The `examples/*.net` files are KiCad-style netlists, generated by `scripts/make_examples.py` (no
KiCad on this machine). The pre-rendered results are in `examples/out/<name>/`:

| Example | Parts | Board (holes) | Leg bends | Bridges | Bare wires (holes) | Jumpers | Upright / 7.62 mm parts | Bus | Time | Check |
|---|---|---|---|---|---|---|---|---|---|---|
| `led_resistor` | 3 | 4 × 8 | 3 | 1 | 0 | 0 | 0 / 1 | – | 1.6 s | OK |
| `astable_555` (NE555 + LED) | 9 | 13 × 11 | 13 | 9 | 2 (7) | 1 | 0 / 1 | – | 13 s | OK |
| `ce_amplifier` (BC547 common emitter) | 11 | 9 × 13 | 15 | 10 | 0 | 0 | 1 / 3 | – | 12 s | OK |
| `regulator_7805` (+ reverse diode, LED) | 10 | 12 × 9 | 15 | 3 | 0 | 0 | 0 / 2 | – | 11 s | OK |
| `multivibrator` (2 × BC547, 2 LEDs) | 11 | 11 × 12 | 18 | 2 | 1 (9) | 0 | 0 / 2 | – | 13 s | OK |
| `opamp_preamp` (LM358, 7 R, 5 C) | 16 | 13 × 15 | 21 | 17 | 3 (22) | 0 | 0 / 5 | GND, bottom edge | 26 s | OK |
| `lm317_psu` (bridge rectifier, LM317, LED) | 17 | 15 × 12 | 26 | 9 | 1 (4) | 0 | 1 / 3 | VOUT, right edge | 24 s | OK |

| `opamp_preamp`, bottom (GND rail along the bottom edge) | `lm317_psu`, top (R2 stands upright) |
|---|---|
| <img src="docs/img/opamp_preamp_bottom.png" width="360" alt="op-amp bottom view"> | <img src="docs/img/lm317_psu_top.png" width="360" alt="LM317 PSU top view"> |

### Benchmark: before and after the routing rework

`scripts/bench.py` lays out every example and prints the table (add `--save FILE` and
`--compare FILE` for before → after). The connectivity checker is the judge. "Before" is the
first-version router, which routed net by net greedily and allowed jumpers over part bodies:

| Example | Board | Legs | Bridges | Bare wires | Wire holes | Wire turns | Jumpers | Time (s) | Check |
|---|---|---|---|---|---|---|---|---|---|
| astable_555 | 9x12 → 13x11 | 12 → 13 | 3 → 9 | 4 → 2 | 26 → 7 | 7 → 1 | 1 | 9.3 → 13.2 | OK |
| ce_amplifier | 11x10 → 9x13 | 14 → 15 | 2 → 10 | 2 → 0 | 9 → 0 | 2 → 0 | 0 | 8.3 → 11.6 | OK |
| led_resistor | 7x5 → 4x8 | 3 | 0 → 1 | 0 | 0 | 0 | 0 | 0.9 → 1.6 | OK |
| lm317_psu | 16x14 → 15x12 | 27 → 26 | 7 → 9 | 4 → 1 | 19 → 4 | 5 → 0 | 0 | 21.4 → 24.5 | OK |
| multivibrator | 10x9 → 11x12 | 18 | 2 | 1 | 11 → 9 | 2 | 0 | 9.6 → 12.9 | OK |
| opamp_preamp | 13x14 → 13x15 | 22 → 21 | 7 → 17 | 6 → 3 | 58 → 22 | 9 → 4 | 4 → 0 | 20.8 → 25.9 | **FAIL → OK** |
| regulator_7805 | 10x10 → 12x9 | 16 → 15 | 6 → 3 | 1 → 0 | 4 → 0 | 1 → 0 | 0 | 7.2 → 10.6 | OK |

In total, bare wire went from 18 runs / 127 holes to 7 runs / 42 holes, wire turns from 26 to 7,
and jumpers from 5 to 1. Solder bridges went up (27 → 51): they're the cheap way to join
neighbouring pads. The op-amp board used to fail the check (a net was left unrouted). What got
worse: boards are about 7% larger in total (smaller on 2 examples, larger on 5), because the cost
puts a clean back side ahead of area, and runs take up to 4 s longer. The 555 still needs one jumper.
The raw numbers are in [`bench/`](bench/).

To regenerate them all: `scripts/render_examples.sh`.

### Viewing the output

**On GitHub:** the SVG views (`top.svg`, `bottom.svg`) and the Markdown build guide render
directly; open them from `examples/out/<name>/`, for example [`examples/out/astable_555/build_guide.md`](examples/out/astable_555/build_guide.md).
Each example folder has `top.svg`, `bottom.svg`, `build_guide.md`, `index.html` and `layout.json`.

**Full HTML page** (both views, parts table, check report, and a build guide with a snapshot per step):
GitHub shows HTML files as source, so download `examples/out/<name>/index.html` (or clone the repo)
and open it in any browser. It's a single self-contained file. On a remote box, serve it with
`.venv/bin/python -m http.server -d examples/out 8000` and browse to `http://<host>:8000/astable_555/`.

## Tests

```bash
.venv/bin/python -m pytest -q
```

The tests cover the netlist parser (including a real KiCad 8 export shape and KiCad 5 unquoted
atoms), heuristic inference, the parts file merge rules, the Claude inferrer with a mocked client,
the checker (shorts, splits, every design rule, jumpers over bodies), router and planner unit
cases (cost model, jumpers, bus rail, upright parts, span options), and end-to-end runs where
**every example layout must pass the checker**. `tests/test_ui.py` starts the web server on a
free port and runs layouts through the API: a normal run, a run that doesn't fit the size
limit, a cancelled run, parts edits shared with the CLI, and the request guards. It also runs
the page's JS logic tests with `node`, if node is installed. If jsdom is available
(`PERFBOARD_JSDOM=<node_modules folder>`), it also drives the real page through the whole
workflow (`tests/js/ui_dom_check.mjs`).

## Layout of the code

```
perfboard/netlist.py     KiCad .net S-expression parser (+ writer used for examples)
perfboard/parts.py       PartSpec, footprint geometry, collision shapes, hole names
perfboard/infer/         heuristic.py, claude.py, parts-file merge (__init__.py)
perfboard/placement.py   simulated-annealing placement (initial placements)
perfboard/router.py      leg/bridge/wire/jumper router, negotiated congestion, bus rail
perfboard/checker.py     independent connectivity + design-rule checker
perfboard/planner.py     initial placements, routed local search (moves, spans, upright), bus
scripts/bench.py         benchmark table over all examples
perfboard/guide.py       build steps;  perfboard/render.py  SVG + HTML
perfboard/cli.py         `python -m perfboard ...`
perfboard/ui/            `perfboard ui`: server.py (HTTP + JSON API), workspace.py (projects,
                         parts edits, results), jobs.py (layout runs), static/ (the page)
```
