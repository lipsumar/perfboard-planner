# Manual editor (first version)

An interactive editor where you place the parts and make **every connection by hand**, with the
tool knowing the perfboard physics. It sits next to the automatic planner and reads and writes
the same files, so you can start from an automatic result and finish by hand, or build the board
by hand and run the checker on it.

Open it from the web UI (`perfboard ui`, then **Manual editor →** in the header once a project is
open), or go to `http://127.0.0.1:8765/editor#p=<project id>` directly.

![Leg targets on a transistor](img/editor_leg_targets.png)

## What it does

* **Parts palette** (left): every netlist component, placed or not. Click one to pick it up. A
  ghost follows the cursor, snapped to the grid (pad 1 under the cursor), drawn green or red with
  the reason it can't go there. Its **ratsnest** lines show where its pins need to go. `R`
  rotates it, `S` changes an axial part's lead span (its `span_options`, 1 = upright), click
  drops it, `Esc` cancels. Placed parts: click to select, `M` to move, `R` to rotate, `Del` to
  remove. Moving or rotating a part straightens its bent legs (they are removed with it).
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
  * **Jumper** (`J`): a straight insulated wire on the top side, between two lead-free holes that
    are not under a body. It may not pass over a part body. The valid end holes light up.
  Anything that would touch another net's pad or conductor is refused: *“short: this would connect
  GND (J1.2) and VCC (J1.1)”*. The same goes for a leg that is too long, a second bend on the
  same pin, a jumper over a body, overlapping parts, a lead in a jumper hole, and so on.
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
  `conductorProblem`: no new short, straight jumpers, one bend per pin), the ratsnest and the
  valid-target search (`legTargets`, `bridgeTargets`, `jumperTargets`) are built on top of it.
* **Both implementations must agree** (`tests/test_editor.py`): footprints for every example part,
  every span and rotation; the checker's verdict (ok, split nets, shorted nets, every rule error
  message, warning count) on every example layout and 360 mutated ones (moved, rotated or
  removed parts, dropped conductors, over-long legs, legs with 2 corners, duplicate bends, random
  bridges and wires, jumpers over bodies, a shrunk board); a layout built click by click with the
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
four tools. On the way it checks the leg targets and gets four refusals: a leg out of reach, a
bridge to a non-neighbour, a VCC/GND short, and a jumper over R1. Then it tests undo/redo, the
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
* A "which pads still need something" overlay per part, and a per-net checklist.
* Optional suggestions per connection (the router's single-connection search, run on demand) and
  a build guide generated from a hand-made layout (`guide.py` already works on any `Layout`).
