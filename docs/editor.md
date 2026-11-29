# Manual editor (first version)

An interactive editor where you place the parts and make **every connection by hand**, with the
tool knowing the perfboard physics. It sits next to the automatic planner and reads and writes
the same files, so you can start from an automatic result and finish by hand, or build the board
by hand and run the checker on it.

Open it from the web UI (`perfboard ui`, or `uv run perfboard ui --open` from a clone, then **Manual editor →** in the header once a project is
open), or go to `http://127.0.0.1:8765/editor#p=<project id>` directly.

![Leg targets on a transistor](img/editor_leg_targets.png)

## What it does

* **Parts palette** (left): every netlist component, placed or not. Click one to pick it up. A
  ghost follows the cursor, snapped to the grid (pad 1 under the cursor), drawn green or red with
  the reason it can't go there. Its **ratsnest** lines show where its pins need to go. `R`
  rotates it, `S` changes an axial part's lead span (its `span_options`, 1 = upright), click
  drops it, `Esc` cancels. Placed parts: click to select, `M` to move, `R` to rotate, `Del` to
  remove. Moving or rotating a part straightens its bent legs (they are removed with it).
* **Two-lead parts at any angle** (resistors, diodes, inductors, capacitors, LEDs: every
  two-pin `axial` or `radial` part). Picking one up shows the usual ghost. The **first click**
  puts lead 1 in the hole under the cursor. Then the ghost **stretches** from that hole to the
  cursor, and the **second click** puts lead 2 there, at whatever angle that gives. Clicking
  the same hole twice drops the orientation the ghost showed (`R`/`S` as usual). `Esc` lets go of
  lead 1 only (a second `Esc` puts the part back). The hint line shows the span live:
  “✓ R1 B4 → E7, 10.8 mm (3 × 3 holes), allowed 7.5–15.0 mm”. It is red with the reason when
  the span is too long or too short for the part, or when the part would collide.
  * **Moving one end**: select a placed two-lead part (its two ends get dashed rings), then
    click one end and click its new hole, or drag the end there. The other end stays, with its
    bent leg. Clicking the original hole again, or `Esc`, leaves the part as it was.
  * `R` turns an angled part by 90° around lead 1. `M` moves it without changing its angle.
  * A part that ends up along a row or column at one of its own spans (`span_options`) is
    stored as an ordinary part (span + rotation, as the planner writes it). Any other position
    is stored as an **angled part** (`to`, below).
  * Allowed spans: the part's `lead_span_mm` in the parts file, or the default: an axial part
    lies flat, from body length + 1.2 mm (room to bend the leads at the body) to body length
    + 8.7 mm, or its longest span option if that is more. That is 7.5 to 15 mm for a
    1/4 W resistor. A radial part goes from its lead spacing to 2.6 mm more (leads splayed),
    so 2.54 to 5.14 mm for a disc capacitor or an LED: one hole straight, one diagonal, or two
    holes straight.
* **Ratsnest**: one thin line per connection the netlist still needs (minimum spanning tree per
  net, between the actual pads). Lines turn dashed green when the pads are joined electrically.
  Hovering a pad highlights its whole net: pads, ratsnest and conductors.
* **Four connection tools**, with the rules checked on every click:
  * **Bend leg** (`L`): click a pin. Every hole its leg can reach lights up (reach from the
    parts file, at most one corner, no short on the way). Ringed holes complete a connection.
    Click one to bend the leg there. Pins with reach 0 (IC pins, headers) are refused, with the
    reason.
  * **Bridge** (`B`): click a pad, then a neighbouring one.
  * **Bare wire** (`W`): click the start, then each corner (a click that isn't in line makes an
    L, horizontal first). Click the last hole again or press Enter to finish. Backspace removes
    the last corner. The preview is green or red with the reason.
  * **Jumper** (`J`): a straight insulated wire on the top side between **any two holes**, at any
    angle (rows, columns, diagonals, any slope). Only its two end holes matter: each must be
    free of leads and not under a body, and the jumper must not short two nets. In between it
    flies over anything: holes, pads, leads, legs, bridges, wires, other jumpers. Every valid
    end hole lights up, and hovering one shows the jumper with its length. One that passes over
    a part body is allowed but drawn orange and listed as a **warning** (see below).
  Anything that would touch another net's pad or conductor is refused: *“short: this would connect
  GND (J1.2) and VCC (J1.1)”*. The same goes for a leg that is too long, a second bend on the
  same pin, overlapping parts, a lead in a jumper hole, and so on.
* **Views**: top (component side) and bottom (copper side, mirrored left-right as you see it
  when you flip the board). `F` flips. Connection tools switch to the bottom view (jumper: top),
  and placing switches to the top.
* **Status** (right): connections done / total, shorts, rule errors, parts placed, and the
  conductor counts. **Problems** lists shorts, rule errors, open connections, unplaced parts and
  dangling conductors. Click one to show it on the board.
* **Under the cursor**: hole name, part, value, pin (and its label, e.g. B for a transistor
  base), reach, net, and the conductors on that hole.
* **Undo/redo** (Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z) of every change, 200 steps deep.
* **Board size**: width × height in holes, then **Resize**. Shrinking is refused if something
  would end up off the board.
* **Zoom/pan**: mouse wheel zooms around the cursor. Drag an empty spot (Select tool), or
  Shift/middle-drag, to pan. `0` or **Fit** shows the whole board.
* **Files**: **Save** (Ctrl+S) writes `<name>.layout.json` into the project. The server checks it
  again with the Python checker and shows the verdict next to the status (“Python checker: OK
  ...”). **File ▸** can load the saved layout, load the **automatic result** of the last planner run
  (to continue by hand), start over, download the layout, or upload a `layout.json`.

![Short refused](img/editor_short_refused.png)

![A resistor placed at an angle](img/editor_diagonal_ghost.png)

### The physics of an angled part

* **Body**: an oriented rectangle (`["orect", cx, cy, ux, uy, half_length, half_width]`, in
  holes) centred between the two holes along their axis. It has the part's body length
  (`body_mm`, 6.3 mm by default, shortened if the holes are too close) and the usual width
  (0.9 hole). A radial part's body is its circle, centred between the holes. Collisions use
  these exact shapes: oriented rectangle against rectangle, circle or oriented rectangle (a
  separating-axis test with the same 0.06-hole touching tolerance as before). Grid cells are
  not used for collisions, so a diagonal resistor can pass right next to a part that its
  bounding box would have hit.
* **Lying leads**: an axial part's bare leads lie on the top side from each hole to the body.
  For an angled part, the whole hole-to-hole line counts as a keep-out: no other part's lead
  within 0.3 hole of it (a lead standing in a hole would touch it), no other body over it, and
  no other lying lead crossing it. Insulated jumpers may cross it, as they cross leads anywhere.
  Holes under the body or within 0.3 hole of the leads can't take a jumper end. A jumper over
  the body is a warning, as over any body (sampled at quarter-hole steps).
* **Legs, bridges, wires** on the back are unchanged: they start at the part's holes, which
  are ordinary grid holes, so bending reach (counted in holes along rows and columns, at most
  one corner), bridges between neighbours and wires all work the same.
* **Checker rule**: an angled part whose holes are farther apart than its range, or closer, is a
  rule error: “R1: its leads are 17.78 mm apart, outside its lead span range 7.50-15.00 mm”.
  Python (`parts.py`, `layout.py`, `checker.py`) and JS (`editor-model.js`) implement the same
  geometry and the same messages. `tests/test_editor.py` compares them on the footprint of
  every example two-lead part at every offset within ±6 holes, and on 270 layouts where one
  or two parts of every example were turned to random angles (in range or not, colliding or
  not, some with a jumper across the body).
* **Drawing and build guide**: the SVG render (`render.py`) and the editor draw the part as a
  straight one of the right length, turned to its angle (mirrored on the bottom view). The
  build guide says “axial, lying flat, at an angle, leads 10.8 mm apart” with both holes.

### Jumpers

![A diagonal jumper over an occupied hole](img/editor_jumper_any_angle.png)

An insulated jumper is a straight piece of insulated wire on the component side, soldered in
two holes. So the editor (and the Python checker) only look at those two holes:

* **Refused** (a rule error): an end off the board, both ends in one hole, an end in a hole
  that holds a lead, an end under a part body (or within 0.3 hole of an angled part's lying
  lead), and anything that would short two nets. An end may share a hole with a wire, a leg or
  a bridge of the right net: that's how it connects.
* **Allowed**: any direction and length; passing over holes, pads, leads, bent legs, bridges,
  bare wires and other jumpers (it is insulated, so it connects nothing it flies over).
* **Allowed with a warning**: passing over a part body (“jumper #4 (E8 -> E3): runs over a part
  body (R1) on the top side”). It is buildable (the wire goes over or around the part), but it is
  untidy and awkward over a tall part, and the planner never does it: its router keeps this as a
  hard rule, and a test checks that no example layout has the warning. A warning doesn't stop a
  layout from being complete or from passing `perfboard check`.

A jumper's length is its straight length (layout stats and the build guide): 4 holes along a
row, 2.83 holes (7.2 mm) for E4 → G6. The file format is unchanged: a jumper is still `"path":
[[x1, y1], [x2, y2]]`, so every older layout and every planner output loads and checks as before.

## Architecture

* `perfboard/ui/static/editor.html`, `editor.css`, `editor.js` (page and interaction) and
  `editor-model.js` (the physics). They are plain ES modules served by the existing
  `perfboard ui` server (same CSP, same guards). There is no build step, no CDN and no
  dependency, so it works offline.
* **SVG, not canvas**: boards are at most a few thousand holes. With SVG the page gets crisp
  zoom through the `viewBox`, CSS styling, and elements that tests can query
  (`#g-overlay .target.strong[data-hole="1,1"]`), and the drawing is the same as the existing
  renderer's. Hit-testing is plain arithmetic (inverse screen transform, then round to the
  nearest hole), so it needs no per-hole hit rectangles. The hole layer is rebuilt only when the
  view changes. Hover only redraws the overlay.
* **The physics runs in the browser** (`editor-model.js`, no DOM, also runs in node): it is a port
  of `parts.py` (footprints, rotation, body shapes, collision), `layout.py` (stats) and
  `checker.py` (all design rules, union-find connectivity, missing connections, shorts,
  warnings), with the same numbers and messages. The editor's extra rules (`placementProblem`,
  `conductorProblem`: no new short, one bend per pin), the ratsnest and the valid-target search
  (`legTargets`, `bridgeTargets`, `jumperTargets`) are built on top of it. `jumperTargets` scores
  every hole of the board with one connectivity pass (a test checks it gives exactly the ends
  `conductorProblem` allows).
* **Both implementations must agree** (`tests/test_editor.py`): footprints for every example part,
  every span and rotation; the checker's verdict (ok, split nets, shorted nets, every rule error
  message, warning count) on every example layout and 360 mutated ones (moved, rotated or
  removed parts, dropped conductors, over-long legs, legs with 2 corners, duplicate bends, random
  bridges and wires, jumpers over bodies, jumpers between random holes at any angle, a shrunk
  board), warnings included word for word; a layout built click by click with the
  editor's rules passes the Python checker. Every automatic example layout loads in the editor
  as complete, and what the editor would save from it passes the Python checker again.
* **Server**: `GET /api/projects/{id}/editor` (netlist, part data from the parts file, the saved
  layout, whether an automatic result exists) and `PUT /api/projects/{id}/editor/layout` (save,
  then the Python check against the netlist reduced to the placed parts). See [`ui.md`](ui.md).

## File format

The editor saves the **planner's `layout.json`** format (`width`, `height`, `parts` with `x`, `y`,
`rot` in degrees, `pads` and `spec`, `conductors` with `kind`, `path`, `pin` for legs, `net`, `holes`,
`stats`). It adds two keys the planner and `perfboard check` ignore: `editor` (`version`, the
`unplaced` refs) and `check` (the Python verdict at save time). So:

* **Angled parts** carry one more key, `"to": [x, y]`: the hole of pad 2. `x`, `y` stay the hole
  of pad 1, and `rot` is 0 (it is ignored when `to` is present). `pads` names both holes as
  usual. Without `to`, a part is exactly what it was before, so every older layout, planner
  output and constraints file reads the same. `perfboard check` and `layout_from_dict` read
  `to` too. A `to` on a part that isn't a two-lead axial/radial one, or in pad 1's hole, is
  refused when the file is loaded;
* `perfboard check <name>.layout.json <name>.net` works on an editor file once every part is
  placed (until then, the server checks the placed part of the board);
* the planner's `layout.json` loads in the editor (**File ▸ Load the automatic result**, or
  upload).

When a layout is loaded, each placed part takes its physical data from the **parts file** (it
wins, as everywhere else), keeping the lead span the layout chose if that span is allowed. A
conductor's `net` is informational (recomputed from the copper on save), as in the planner.

## Browser tests (Playwright)

`tests/test_editor_e2e.py` runs `tests/e2e/editor_e2e.mjs` in headless Chromium against a real
server. The script places the parts of `led_resistor` (rotation, a refused overlap), rotates and
moves with undo, checks the hover info and net highlight, and makes every connection with the
four tools. On the way it checks the leg targets and gets three refusals: a leg out of reach, a
bridge to a non-neighbour, a VCC/GND short; a jumper over R1 is accepted with a warning (and
undone). On a second project it places
R1 **at an angle** between two chosen holes (B4 → E7, after refusing a 17.8 mm span and a
position lying over D1's lead), connects it, gets a warning for a jumper across its body, moves one end by
click and by drag (and back to a straight span, which becomes an ordinary part), then saves
and reloads. On a third one it closes GND with a **diagonal jumper flying over an occupied
hole** (E4 → G6, over R1.2's lead and the bridge on it), after refusing an end on that lead and
a short onto the N_LED leg; no warning, saved and reloaded. Then it tests undo/redo, the
problems list, saving (the Python checker agrees), reloading, deleting a conductor, and loading
the automatic result of another project (complete). The saved file is then checked by the
Python checker and by `perfboard check`. The test is **skipped** when Playwright or the browser
isn't installed, so a normal `pytest` run needs nothing extra.

Setup (once, no root, nothing global, nothing in git):

```bash
scripts/setup_browser.sh          # -> tools/playwright/ (git-ignored)
.venv/bin/python -m pytest -q tests/test_editor_e2e.py
.venv/bin/python scripts/editor_screenshots.py   # regenerates docs/img/editor_*.png
```

The script installs the `playwright` npm package into `tools/playwright/node_modules` and
Chromium's headless shell into `tools/playwright/browsers` (`PLAYWRIGHT_BROWSERS_PATH`). If the
system lacks the libraries Chromium needs, or any font, it fetches the Ubuntu packages with
`apt-get download` (no root) and unpacks them into `tools/playwright/sysroot`, with a local
`fonts.conf`. On this box that was: libatk1.0-0t64, libatk-bridge2.0-0t64, libatspi2.0-0t64,
libxcomposite1, libxdamage1, libxfixes3, libxrandr2, libxrender1, libxi6, libxres1, libgbm1,
libasound2t64, fonts-dejavu-core, fonts-liberation. Installing those with
`sudo apt-get install` (or `npx playwright install-deps chromium`) makes the sysroot unnecessary.
`source tools/pw-env.sh` sets the variables for running the scripts by hand. Elsewhere, set
`PERFBOARD_PLAYWRIGHT` to a folder holding `node_modules/playwright` and `browsers/`.

## Rough edges (first version)

* Angled parts: only in the editor. The automatic planner still places every part along a row
  or column, and constraints files have no way to ask for an angle (a `span` constraint on an
  angled part fails). An axial part at an angle always lies flat (standing upright stays an
  axis-aligned choice with `S`). Leads are assumed straight from hole to body: no
  bent-around-an-obstacle leads. The planner's Placement tab (constraints) draws parts
  axis-aligned only.

* No net-aware “finish this connection” helper, and no automatic routing (by design for now).
* Wires: corners are made by clicking. An L between two clicks always goes horizontal first.
  Click the corner yourself for the other way. A leg with two possible L shapes takes the first
  legal one.
* Moving a part removes its bent legs instead of trying to keep them.
* Selecting a conductor that shares a hole with another selects the last one drawn. There is no
  multi-select and no box select.
* The parts' physical data is edited in the planner UI's Parts tab (link in the header), and the
  editor reloads it when the project is opened again.
* Constraints files are ignored by the editor (they are for the planner).
* Tested in headless Chromium only (not Safari/Firefox). It uses nothing exotic: SVG, pointer
  events and ES modules.

## Notes for the next steps

* Drag-to-move (currently pick up with `M`, then click), and keeping legs when a part moves a
  little.
* Angled parts in the planner: as an extra move in the placement search (two-lead parts only,
  with the oriented collision shapes already in `parts.py`). The router would need nothing new,
  since the holes stay on the grid.
* A "which pads still need something" overlay per part, and a per-net checklist.
* Optional suggestions per connection (the router's single-connection search, run on demand) and
  a build guide generated from a hand-made layout (`guide.py` already works on any `Layout`).
