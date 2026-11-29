# Perfboard layout planner: design note

## 1. Stack

**Python 3 (stdlib only at runtime) + pytest, CLI producing SVG and one self-contained HTML page.**

Why: the core of the problem is grid geometry, graph search (Dijkstra / union-find) and
text parsing. Python keeps that code short and easy to test, needs no build step, and the
official `anthropic` SDK is first-class in Python. The only runtime dependency is optional:
`anthropic` is imported lazily, and only when Claude inference is requested. Everything else
(S-expression parser, router, checker, SVG writer) is plain stdlib, so the tool runs
without a key and without network access. Dependencies live in a project-local `.venv`.

## 2. Physical model

* **Board**: standard bare perfboard. Holes on a 2.54 mm (0.1") grid, and every hole has its
  own **isolated** copper pad on the back (no strips). Holes are addressed `(x, y)` in grid
  units, and named like a breadboard for humans: column letters `A, B, ... Z, AA...`, rows
  `1, 2, ...` (for example `C7`). The *top* is the component side. The *bottom* (copper) side
  is drawn **mirrored left/right**, the way you see it when you flip the board over its
  vertical axis.
* **Parts** are through-hole. Each part has a *package* (footprint geometry generated from a
  few parameters), a placement `(x, y, rotation in 90° steps)`, and per pin:
  * the hole the lead goes through (one lead per hole, never two);
  * a **leg reach** `r` in grid units: how many grid steps the lead can be bent flat
    along the back after it goes through its hole.
* **Body**: a rectangle or circle in grid units (for example a 5 mm LED is a circle of
  ⌀ 1.97 pitches). Two bodies must not overlap, beyond a 0.06-pitch touching tolerance, and
  no lead may go through another part's body. Shape-based collision matters because round
  bodies extend between holes. The back side under a body is still free for wiring, but
  jumper ends can't go in holes under a body.

### Default lead spacing and leg reach (heuristic table, editable per part)

| Kind | Package | Lead spacing (grid) | Leg reach (grid) | Rationale |
|---|---|---|---|---|
| Resistor 1/4 W, diode 1N4148/1N400x | `axial` | 4 (10.16 mm) flat; `span_options` [4, 3, 1]: 7.62 mm flat or upright | 4 | ~25 mm leads; ≥10 mm left after going through the hole |
| Inductor | `axial` | 4 | 4 | |
| LED 3/5 mm | `radial` | 1 | 3 | ~25 mm leads, mounted a few mm above the board |
| Ceramic/film capacitor < 1 µF | `radial` | 1 (2.54 mm) | 3 | |
| Electrolytic capacitor | `radial` | 1 (≤ ~220 µF), 2 above | 3 | |
| Crystal HC-49 | `radial` | 2 | 2 | |
| Small transistor, 78Lxx | `to92` | 1, three inline | 2 | short leads that are close together |
| TO-220 (78xx, LM317, TIP, IRF) | `to220` | 1, three inline | 1 | thick, short leads |
| IC | `dip` (row spacing 3, or 6 for wide) | 1 | 0 | DIP/socket pins are too short to bend |
| Pin header / connector | `sip` pitch 1 | 1 | 0 | |
| Screw terminal | `sip` pitch 2 | 2 | 0 | |
| Potentiometer / trimmer | `sip` pitch 2 (3 pins) | 2 | 0 | |

**Angled two-lead parts** (manual editor only): a two-pin axial or radial part may have its
leads in any two holes (`to` = pad 2's hole). The distance between them must be in the part's
`lead_span_mm` range (default: axial body + 1.2 mm to body + 8.7 mm, or the longest span
option; radial: span to span + 2.6 mm). Its body is an oriented rectangle (axial, lying flat)
or a circle (radial) centred between the holes, and collisions use that exact shape. The
lying lead line is a keep-out for other leads (0.3 hole), bodies, other lying leads and jumper
ends. Jumpers may cross it. Details in [`editor.md`](editor.md).

A bent leg follows grid lines, has **at most one 90° corner**, and covers at most `r` grid
steps. It touches (and gets soldered to) every pad it passes over.

### Back-side conductors

All of them follow grid lines (orthogonal steps between neighbouring holes):

| Element | Rule |
|---|---|
| **Leg bend** | starts at its own pin's hole, at most `r` steps long, at most one corner. One bend per pin. |
| **Solder bridge** | joins exactly two **adjacent** (orthogonal, distance 1) pads. A short chain of bridges (≤ 2 steps) is allowed and is listed as separate bridges. |
| **Bare wire** | tinned copper wire laid along the grid on the back, soldered to every pad it passes over. Used when a run is ≥ 3 steps and can't be covered by legs. |
| **Insulated jumper** | goes on the top side, straight between two holes that hold no lead and sit outside every body; only its two ends connect (each joins whatever is on its pad on the back). It may cross other conductors, pads and leads. The **planner** only makes jumpers along a row or column and **never over a part body** (a hard rule in the router, sampled at quarter pitch). The checker and the manual editor accept any angle, and treat a jumper over a body as a **warning**, not an error (it can be built, just untidily; see [`editor.md`](editor.md#jumpers)). |

**No-short / no-crossing rule** (this is what the checker enforces): every pad belongs to at
most one net. Any bare conductor (leg, bridge, bare wire) that passes over a pad
connects to it electrically. Two bare runs can only cross or touch on a shared pad, and that
pad must then be of a single net. Since bare conductors only run along grid lines,
"never cross" means exactly "never share a pad with another net". Insulated jumpers are
excluded from this rule.

## 3. Pipeline

```
KiCad .net  ->  Netlist  ->  PartSpec per component  ->  Footprint geometry
   (sexpr)               (inference: parts.json cache;
                          user edits win; Claude or heuristic)
            ->  Placement (simulated annealing)  ->  Routing  ->  Checker  ->  SVG/HTML + build guide
```

### Inference layer (pluggable)

`Inferrer` interface: `infer(components) -> {ref: PartSpec}`.

* `HeuristicInferrer` (offline): rules on the reference prefix (R, C, D, LED, Q, U, J...),
  the KiCad lib part / description / value (for example `NE555` -> DIP-8, `BC547` -> TO-92,
  `7805` -> TO-220, `100uF` -> electrolytic), and the footprint name if the netlist happens
  to have one (`DIP-8_W7.62mm`, `P10.16mm`...).
* `ClaudeInferrer`: one Messages API call (`claude-opus-5-5`, structured JSON output through
  `output_config.format`) that gets the component list and returns one PartSpec per
  component. The key is read from `ANTHROPIC_API_KEY` by the SDK and is never stored. Each
  returned entry is validated. Invalid or missing entries fall back to the heuristic, and
  so does any API error. The client is injected, so tests use a mock.
* **Confirm / correct**: results are cached in `parts.json` next to the netlist. On every
  run an existing entry is reused as is: **the file always wins**. New components get
  inferred. An entry is re-inferred only when its fingerprint (value + part + footprint)
  changed *and* it isn't `"confirmed": true`. `perfboard infer` prints a review table. You
  edit the JSON (package, span, reach...), set `confirmed`, and run again.

### Placement and routing, optimised together

**Cost model.** One set of weights drives both the router's search and the score of a whole
layout (`perfboard/router.py`), and it follows how people build perfboards:

| Element | Cost |
|---|---|
| Bent leg | 0.3 per leg + 0.15 per hole (the material is free) |
| Solder bridge | 1.5 each (runs of 1–2 steps) |
| Bare wire | 8 per run + 1 per hole + 2.5 per 90° turn |
| Jumper | 40 + 0.7 per hole, +2 per lead it passes over, +20 if stacked on another jumper |
| Unrouted connection | 1000 |
| Upright part | 2 (mechanically a bit less robust) |
| Board area | 0.2 per hole (secondary goal) |

**Initial placements.** Simulated annealing over `(x, y, rotation)` per part. The cost adds up
the rectilinear minimum-spanning-tree length of every net, 40 per colliding pair of parts (with a
final legalisation pass), `w × board area` (w varies per seed between 0.02 and 0.15), and a pad
adjacency term: +1.2 for each pair of side-by-side pads of different nets (they steal each
other's free holes; without it, the op-amp placements left DIP pins walled in) and −0.8 for
same-net neighbours (one solder bridge joins them). There are 8 seeds; odd seeds start axial
parts on their second span option (7.62 mm). Each placement is routed on margins of 1 and 2 holes.

**Routing one connection.** A net is grown as a Steiner tree (Prim style): the nearest
unconnected pin is joined to the tree by a Dijkstra search. The state is (hole, direction, leg
steps used, leg corners, middle-run code), so the search knows when it is still bending the
starting pin's leg (≤ reach, ≤ 1 corner), when it's laying 1 or 2 bridges, and when the run has
become a wire (from the 3rd step; its turns then cost extra). The target side counts too: every
hole that a connected pin's free leg can reach is a possible end, at the leg's cost. A jumper is
an extra move: a straight hop of 2–12 holes from a lead-free, body-free hole that never passes
over a body. Hops are expanded lazily (only if the search gets as far as their cost). Holes next
to another net's unrouted pin cost a little extra, and a lot if it is that pin's last free
neighbour.

**All nets together (negotiated congestion).** In a first phase every net is routed while
sharing free holes is allowed but priced (PathFinder): each round, holes used by several nets get
a growing history cost, and the present-sharing price rises by 1.6×. Up to 6 rounds are run for
quick evaluations and 16 for the final layout. Then the nets are committed under the hard rule
(one net per hole): nets whose negotiated route is conflict-free go first and keep their route
if it is still legal. The others are re-routed, guided by the history costs. Up to 2 (quick) or
4 (final) commit passes move nets that failed or needed a jumper to the front, and the best pass
is kept.

**Refinement with routing in the loop** (`perfboard/planner.py`). The two best starting layouts
are improved by hill climbing. Each move shifts a part by 1–2 holes, rotates it, swaps two parts,
or changes an axial part's lead span (one of its `span_options`, 1 = standing upright). The
layout is then re-routed and the move is kept if the score is no worse. 60% of the moves pick a
part on a net that currently needs a wire or a jumper. An A/B run with annealed acceptance
(temperature 6 → 0.3) scored worse or equal on every example, so plain hill climbing is used.

**Ground/power bus.** For nets named like GND/VCC/+V… with ≥ 4 pins, a rail along each of the 4
board edges is tried. The rail's holes start as part of that net's tree, so pins hook onto it with
legs or bridges. Afterwards it is trimmed to the stretch actually used, and it never runs over
another net's pad (it is clipped to the longest free stretch). The best rail variant gets its own
short refinement, and the layout without a rail gets the same extra work, so the comparison is
fair. The rail is kept only if it scores better. It is used on 2 of the 7 examples.

**Maximum board size** (`--max-size COLSxROWS`, `--max-size-mm WxH`). The limit is a hard
constraint, not a weight:

* Placement: the annealing cost gets 25 per hole by which the parts' extent exceeds the limit
  (in the better orientation unless `--no-rotate`); even seeds aim for a 1-hole margin, odd seeds
  for none. Margins of 0, 1 and 2 holes are routed.
* Scoring: a board that exceeds the limit scores +100000 (+1000 per hole of excess), so any
  layout inside the limit beats every layout outside it. Refinement also gets a "change margin"
  move, and once the current layout fits, moves that would leave the limit are dropped before
  routing (no time is spent on them).
* Result: the layout must fit and pass the checker. Otherwise `plan` returns `fits=False` with a
  reason (no placement fits at all, or the parts fit but N connections can't be routed without
  shorts), the smallest fully routed board seen during the search, and that layout as a best
  effort. The CLI exits with code 3 and writes nothing unless `--allow-oversize` is given.
* Orientation: a board fits an `AxB` limit as `AxB` or turned as `BxA`; the CLI says which one.
  Millimetres are converted at 2.54 mm per hole, rounded down.

**Placement constraints** (`perfboard/constraints.py`; file `<netlist>.constraints.json` or
`--constraints`). A separate file keeps the parts file's format and merge rules untouched, and
the CLI and the UI read and write the same file.

* Coordinates: board holes, 0-based, top view (column 0 = left edge, row 0 = top edge). A part's
  position is its anchor, pad 1 (`PlacedPart.x/y`). `rot` is clockwise from the top in 90° steps,
  the same convention as `parts.rotate` and the SVG `rotate()`. No mirroring: a through-hole part
  can't be mounted mirrored.
* Hard: `at` (+ `rot`, default 0) pins a part; `rot` alone locks the rotation; `span` / `mount`
  lock an axial part's lead span (applied by narrowing `span_options` before planning, so the
  existing span moves simply don't touch it). Soft: `edge` + `within`, `region`, `near` + `distance`.
* Frame: with pinned parts the planner works in absolute board coordinates. `build` doesn't shift
  anything, the board's top-left hole is (0, 0), and the board grows to the right and down (margin
  0–2 on those sides only). Free parts may use column/row 0; a candidate that puts a part before
  (0, 0) is never chosen. Keeping a one-hole left/top margin for free parts was tried: on the pinned
  op-amp example it went from 2 to 7 jumpers (less room around the pinned DIP), so it was dropped.
  With `--max-size` the limit is used as given (not turned), because the positions are relative
  to it.
* Search: annealing starts pinned parts at their position and never picks them for a move or a
  swap; rotation moves skip locked rotations (also in legalisation). Absolute mode adds 25 per hole a
  free part goes before (0, 0), and soft misses add 25 per hole. In refinement, pinned parts are
  excluded from moves, swaps and the "focus" list, and rotation moves skip locked parts. Soft
  constraints add 300 + 30 per hole missed to the layout score (more than several jumpers, less
  than one unrouted connection, which costs 1000). With an edge constraint, the refinement also
  gets the "change margin" move, and `within: 0` adds margin 0 to the starts.
* Conflicts before planning (`validate`): unknown references, near itself or an unknown part,
  span/mount on a non-axial part, pinned parts that overlap (`parts_conflict`), a part off the
  board or outside the size limit, a region too small (in any allowed rotation) or outside the
  limit, a pinned part outside its own region or left/top edge, two pinned "near" parts too far
  apart. The CLI exits with code 4 and writes nothing. A malformed file gives code 2.
* Unroutable pins: if parts are pinned and the best layout doesn't pass the checker, the result
  says which connections failed. A quick effort-1 search without the constraints tells whether
  they are the cause, and on what board everything routes. The CLI exits with code 4
  (`--allow-unrouted` writes it anyway, exit 1). Nothing changes without a constraints file. The
  code path is the same, the random number streams are the same, and all example layouts were
  verified byte-identical.

**Effort.** `effort` (default 4) = 1 + extra refinement rounds that continue from the effort-1
result, so more effort never scores worse. The largest example (17 parts) takes about 26 s at the
default. Results are deterministic (any float sum over a set is done in sorted order).

### Validation (connectivity checker)

`check(layout, netlist)` works **only** from the physical layout (lead holes, leg bends,
bridges, wires, jumpers), independently of the router's net labels:

* union-find over holes: each conductor joins every hole it passes over, a jumper joins its
  two ends;
* each pin is mapped to the set its hole ends up in, and the resulting partition of pins is
  compared to the netlist: a netlist net whose pins are split across several sets is a
  **missing connection**; a set that holds pins of two nets is a **short**;
* with constraints (`check(layout, netlist, constraints)`): the hard ones are checked again
  directly from the placed parts (pad 1 hole, rotation, span, upright). A miss is an error and
  fails the check. Soft ones are measured and listed as met or not (a warning). The summary line
  `constraints: N of M hard ... met` goes into the check output and the `--report` JSON;
* physical design rules: a leg starts at its own pin, stays within reach, has ≤ 1 corner, one
  per pin; bridges join adjacent pads; wires take unit orthogonal steps; jumper ends are
  two distinct holes, lead-free and outside bodies (any angle; one over a body is a warning); everything is on the board; no two leads in one hole; bodies
  don't overlap; nothing is dangling on a pad that a conductor merely touches.

Tests run every example's layout through the checker.

## 4. Output

* `top.svg`: component side, with bodies, leads, refs and values, and pin-1 / polarity marks.
* `bottom.svg`: mirrored copper side. Pads are shown; lead holes are darker; leg bends are
  orange, solder bridges grey blobs, bare wires blue, and jumpers red dashed (they're on top,
  so drawn semi-transparent). Every element has a `<title>` with its net name.
* `index.html`: both views, the parts table (with inference source), the connectivity report,
  and the **step-by-step build guide**. Each step has its own small bottom-view snapshot with
  the current element highlighted. Order: jumpers, then parts from low to tall, then flip the
  board, leg bends, bridges, bare wires, trim, and per-net continuity checks.
* `layout.json`: the full machine-readable layout.

## 5. Web UI

`perfboard ui` (`perfboard/ui/`) is a local web front end over the same pipeline. It adds no
planning logic. The API is described in [`ui.md`](ui.md).

* **Stack**: `http.server` (`ThreadingHTTPServer`) with vanilla HTML/CSS/JS shipped in the
  package (`perfboard/ui/static/`, as package data). There is no runtime dependency, no build step
  and no CDN, so it works offline. A framework would have added a dependency and a build for five
  screens.
* **Layers**: `server.py` only routes requests and applies the guards. `workspace.py` is the
  service layer (projects, parts table, edits, options, results), and it calls the existing
  functions: `parse_kicad_netlist`, `resolve_parts`/`make_inferrer`, `PartSpec.validate`,
  `parse_size`, `layout_from_dict`, `build_steps`, `step_snapshot`. The front end only calls the
  API. Its pure helpers (`logic.js`) are tested with node.
* **Runs = the CLI**: a layout job runs `python -m perfboard layout ... -v --report report.json` in
  a subprocess. Options, exit codes (3 = doesn't fit the size limit) and outputs are exactly the
  CLI's. Cancelling terminates the process, which needs no hook in the planner. The live log is
  the CLI's `-v` output. `--report` (new and also useful on its own) writes a JSON summary:
  exit code, fit, reason, smallest size, runtime, layouts tried, bus, stats, check lines. One
  job runs at a time.
* **Parts edits** go into the same `<netlist>.parts.json`. Changed fields are type-checked and
  validated with `PartSpec`, written with the entry's previous `_inferred` signature kept, then
  normalised by `resolve_parts`. So an edit is detected exactly like a hand edit of the file
  (`source: "user"`, never re-inferred), and the CLI and the UI can be used on the same project
  in turn.
* **Security of a local tool**: it binds to 127.0.0.1 by default. On a loopback bind, requests
  with another `Host` are refused (DNS rebinding). Writes must be `application/json` (a cross-site
  form can't send that without a CORS preflight, which is never granted), and a foreign `Origin`
  is refused. Bodies are capped at about 2.3 MB and netlists at 2 MB. File names are reduced to
  `[A-Za-z0-9_-]`, project ids are random, every path is built from validated ids and an
  allow-list of output names, and uploads are only parsed. Strict CSP: the page loads only its own
  scripts, and the generated HTML/SVG load nothing. The API key is never sent to the page; any text
  that could contain it (logs, errors) goes through `redact`.
* **Placement tab**: one more entry in the tab registry. `GET /placement` sends each part's
  footprint in the 4 rotations (pads relative to pad 1, body shape, computed by `PlacedPart` so
  it is the planner's geometry), the saved constraints, the conflicts from the CLI's `validate`, a
  board size to show (the max-size option, else the last result, else 16x12), and where the last
  run put each part. The page draws an SVG grid (hit rectangles per hole, so click-to-place needs
  no coordinate maths and works in jsdom). Locking, typing, rotation, span/mount and edge/region/near
  edit a local copy, and **Save** writes `<name>.constraints.json` through
  `parse_constraints`/`save_constraints`. Malformed entries are refused (400). Conflicts are saved
  and listed, so they can be fixed one at a time. "Pin here" copies the last result's position,
  rotation and (for axial parts with options) span. Runs pass `--constraints` (or
  `--no-constraints`) explicitly, and exit code 4 is a job state of its own (`constraints`).

## 6. Manual editor

`/editor` (`perfboard/ui/static/editor*.{html,css,js}`, details in [`editor.md`](editor.md)) is
a browser page for placing parts and making every connection by hand. It is served by the same
server and uses the same project files.

* **Physics in the browser**: `editor-model.js` is a DOM-free port of the footprint geometry,
  collision shapes and the checker (rules, union-find connectivity, splits, shorts, warnings).
  On top of it come the editor's own refusals (placement, each conductor, no new short), the
  ratsnest (an MST per net, where pins that are already joined cost 0, so “done” edges come
  first and exactly `groups - 1` stay open) and the valid-target search for each tool. Feedback
  is instant, with no server round trip.
* **Two implementations, one truth**: `tests/test_editor.py` compares the JS and Python models
  on footprints, on every example layout and on 360 mutated ones (same verdict, same rule
  messages). On save, the server runs the Python checker on the file again (against the netlist
  reduced to the placed parts) and the page shows both verdicts.
* **Format**: the planner's `layout.json` plus `editor` (unplaced refs) and `check` keys, so
  `perfboard check` and `layout_from_dict` read it. The planner's output loads in the editor.
  The parts file wins over the specs stored in a layout, apart from the span the layout chose.
* **Angled two-lead parts** (`to` = pad 2's hole): oriented-rectangle bodies and lying-lead
  keep-outs in both models, a span range per part (`lead_span_mm`), the two-click gesture and
  movable ends in the page. The planner still places axis-aligned parts only.
* **SVG** for the drawing: small boards, crisp zoom with the viewBox, testable DOM. The page
  is plain ES modules with no build step and stays under the app's strict CSP (styles through
  the CSSOM, never `style=` attributes).

## 7. Open questions (with the defaults used; please correct)

1. **Where do jumpers go?** Default: insulated jumpers on the **top** side, through free
   holes. Alternative: lap-soldered on the back.
2. **Leg reach values** in the table above. Default: conservative (axial 4, radial 3, TO-92 2,
   TO-220 1, DIP/headers 0). Are your parts' leads longer or shorter? Do you use IC sockets?
3. **Longest solder bridge chain.** Default: up to 2 adjacent bridges in a row (3 pads), and
   bare wire for anything longer. Some builders bridge longer rows of pads.
4. **Resistor mounting.** Answered by an option: `span_options` ([4, 3, 1] by default for
   resistors and diodes) lets the planner choose flat at 10.16 mm, flat at 7.62 mm, or upright,
   with a small penalty for upright. Set `[]` to force `span`.
5. **Pin-numbering convention.** Default: KiCad symbol pin numbers match the standard
   footprint pad order (for example BC547: 1=C, 2=B, 3=E; DIP counter-clockwise from pin 1).
   Parts with odd pinouts need a `pins` override in `parts.json`.

## 8. Known limitations

* The search is heuristic (negotiated routing + hill climbing), not optimal. On the samples, the
  555 still needs 1 jumper at the default effort, and boards are often a little larger than a
  human would make them, because a clean back side is weighted above area.
* The planner generates only row/column jumpers (no diagonal ones; the editor allows them).
* A wire's turns made during its first two steps are counted only approximately in the search
  (the layout score counts them exactly).
* Unused pins of a DIP are blocked (never touched).
* The bus is only tried along the existing board edges. Adding a dedicated extra row is not tried.
* Placement constraints: soft constraints are wishes (heavily weighted, not guaranteed). The
  board only grows right and down from pinned parts, never left or up. Runs with pinned parts
  take longer (35 s instead of 26 s on the op-amp board at the default effort), and pinning
  usually costs some wire or jumpers. The Placement tab shows footprints, not routing, and it
  checks conflicts on save, not while you click.
* The Claude backend is implemented and tested against a mocked client only. There was no API
  key on the development machine.
* The planner's web UI was tested through its API and by driving the page in jsdom. The manual
  editor is tested in headless Chromium (Playwright, installed project-locally) but not yet in
  Safari or Firefox.
