# perfboard-planner

Turns a KiCad netlist into a **buildable layout for bare perfboard** (2.54 mm grid, isolated pads):
it places the parts, then plans how every connection is physically made on the back of the board,
the way people actually build perfboards:

* **bent component legs** run along the grid to the next pads (orange),
* **solder bridges** join adjacent pads (grey),
* **bare wire** runs along the grid on the back where needed (blue),
* **insulated jumpers** on the top side as a last resort (red); only these may cross anything.

Bare runs never cross and never touch another net. An **independent connectivity checker**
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
`--seeds N` (number of placement attempts, default 8; more is slower and sometimes better),
`--inference heuristic|claude|auto`, `--parts FILE`, `-v`.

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

**3. Lay out, route and check** (about 9 s):

```console
$ .venv/bin/python -m perfboard layout examples/astable_555.net -o out/555
Planning 9 parts, 7 nets...
astable_555: board 9 x 12 holes (22.9 x 30.5 mm); 12 leg bends, 3 solder bridges, 4 bare wires (26 holes), 1 jumpers  [96 candidate layouts tried]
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

**5. Build guide.** It has 25 steps, each with a snapshot that highlights what to do in that step.
Three of them:

| Step 8: mount U1 | Step 13: bend the legs of R1 | Step 21: bare wire, net GND |
|---|---|---|
| <img src="docs/img/astable_555_step1.png" width="260" alt="step 8"> | <img src="docs/img/astable_555_step2.png" width="260" alt="step 13"> | <img src="docs/img/astable_555_step3.png" width="260" alt="step 21"> |
| Insert U1 (NE555P, DIP-8, use a socket) from the top: pin 1 → F10 [GND]; pin 2 → F9 [THR]; … Solder all pins and trim them. | R1 pin 2 (net DIS) at B10: bend the leg flat along B10 → B9 → C9 (2 holes, one 90° corner). Solder it at B10, B9, C9 and cut it just after C9. | Lay tinned bare wire flat on the back along F10 → H10 → H5 → E5 (10 holes, 25.4 mm). Solder it to every pad it crosses. |

The full guide is [`examples/out/astable_555/build_guide.md`](examples/out/astable_555/build_guide.md)
(Markdown), or `index.html` (all steps with snapshots, see [Viewing the output](#viewing-the-output)).
To regenerate these images: `.venv/bin/python scripts/make_readme_images.py`, which writes SVGs
to `docs/img/`. The PNGs were rasterised from them with resvg and the DejaVu Sans font.

The results for all four examples are in the table below.

## Examples

The `examples/*.net` files are KiCad-style netlists, generated by `scripts/make_examples.py` (no
KiCad on this machine). The pre-rendered results are in `examples/out/<name>/`:

| Example | Parts | Board (holes) | Leg bends | Bridges | Bare wires (holes) | Jumpers | Check |
|---|---|---|---|---|---|---|---|
| `led_resistor` | 3 | 7 × 5 | 3 | 0 | 0 | 0 | OK |
| `astable_555` (NE555 + LED) | 9 | 9 × 12 | 12 | 3 | 4 (26) | 1 | OK |
| `ce_amplifier` (BC547 common emitter) | 11 | 11 × 10 | 14 | 2 | 2 (9) | 0 | OK |
| `regulator_7805` (+ reverse diode, LED) | 10 | 10 × 10 | 16 | 6 | 1 (4) | 0 | OK |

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
the checker (shorts, splits, every design rule), router unit cases, and end-to-end runs where
**every example layout must pass the checker**.

## Layout of the code

```
perfboard/netlist.py     KiCad .net S-expression parser (+ writer used for examples)
perfboard/parts.py       PartSpec, footprint geometry, collision shapes, hole names
perfboard/infer/         heuristic.py, claude.py, parts-file merge (__init__.py)
perfboard/placement.py   simulated-annealing placement
perfboard/router.py      leg/bridge/wire/jumper router
perfboard/checker.py     independent connectivity + design-rule checker
perfboard/planner.py     tries placements x net orders, keeps the best
perfboard/guide.py       build steps;  perfboard/render.py  SVG + HTML
perfboard/cli.py         `python -m perfboard ...`
```
