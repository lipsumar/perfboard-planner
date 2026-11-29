# Web UI: JSON API

Start it with `perfboard ui --open` (`uv run perfboard ui --open` from a clone, no venv needed;
`uv run --extra claude perfboard ui` with the Anthropic client; see the README's Setup section).

`perfboard ui` serves the page (`perfboard/ui/static/`), the manual editor at `/editor`, and a JSON API under `/api/`. The page
calls only this API. The API calls the existing pipeline (`perfboard/ui/workspace.py`), and a
layout run is the CLI itself, `python -m perfboard layout ... --report report.json -v`, started
in a subprocess (`perfboard/ui/jobs.py`). Requests and responses are JSON. Errors come back as
`{"error": "..."}` with status 400 (bad input), 404 (unknown project, file or endpoint), 413
(body over about 2.3 MB), 415 (a write that is not `application/json`) or 421/403 (wrong `Host`
or cross-site `Origin`).

| Method and path | What it does |
|---|---|
| `GET /api/info` | Claude status (`key_set`, `sdk_installed`, `usable`), bundled examples, the running job, the meaning of each exit code |
| `GET /api/projects` | projects in the workspace, newest first |
| `POST /api/projects` | `{"example": "astable_555"}` or `{"filename": "x.net", "text": "..."}` (max 2 MB): new project, returns its summary (`id`, `name`, `options`...) |
| `GET /api/projects/{id}` · `DELETE ...` | project summary · delete the project folder |
| `GET /api/projects/{id}/parts` | the parts table (infers missing entries with the heuristic first): `parts` = parts-file entries plus `netlist` (value, symbol, pins) and `status` |
| `PUT /api/projects/{id}/parts` | `{"parts": [{"ref": "R1", "reach": 3, ...}]}`: only the fields that changed. They are validated and written to the parts file, and edited entries become `source: "user"` |
| `POST /api/projects/{id}/infer` | `{"mode": "heuristic"\|"claude"\|"auto"}`: inference runs again on the entries you have not edited or confirmed |
| `DELETE /api/projects/{id}/parts/{ref}` | forget one entry, which is then inferred again |
| `PUT /api/projects/{id}/options` | `{seeds, effort, time_limit, no_bus, max_size, max_size_mm, no_rotate, allow_oversize, allow_unrouted, title, inference}`, checked as the CLI would check them |
| `GET /api/projects/{id}/placement` | the Placement tab's data: `parts` (ref, value, package, `span_choices`, `geom` = per rotation 0/90/180/270 the pads `[name, dx, dy]` relative to pad 1 and the body shape), `constraints` (the saved file's `parts`), `conflicts` (what the CLI would refuse with exit code 4), `board` (size to show and where it comes from), `max_size`, `result` (last run: board size and per part `x`, `y`, `rot`, `span`, `pads`, `body`), `file` |
| `PUT /api/projects/{id}/constraints` | `{"parts": {"R1": {"at": [3, 1], "rot": 90}, "J1": {"edge": "left"}}}`: the whole set (the constraints file's format). Malformed entries or unknown parts: 400. Conflicts are saved and returned in `conflicts`. An empty set deletes the file. Returns the same as `GET .../placement` |
| `GET /api/projects/{id}/editor` | the manual editor's data: `netlist` (`components` with value and pins, `nets` with their nodes), `specs` (each part's physical data from the parts file, inferred first if needed), `layout` (the editor's saved `<name>.layout.json`, or null), `has_result` (an automatic result exists), `board` (default size: the max-size option, else 20x14) |
| `PUT /api/projects/{id}/editor/layout` | `{"layout": {...}}` in the planner's `layout.json` format: saved to `<name>.layout.json` after a structural check (400 if it isn't a layout, has unknown parts or a size outside 1–200), then checked by the Python checker against the netlist reduced to the placed parts. Returns `saved`, `ok`, `complete` (ok and every part placed), `unplaced`, `lines` |
| `POST /api/projects/{id}/run` | optional options body (saved first). Starts the layout job and returns `202` with the job. Only one job runs at a time |
| `GET /api/jobs/{job}?since=N` | `state` (`running`, `done`, `failed`, `oversize`, `constraints`, `cancelled`, `error`), `exit_code`, `message`, `elapsed`, log lines from N on, and `report` once finished |
| `POST /api/jobs/{job}/cancel` | stop the run. Nothing from it is kept |
| `GET /api/projects/{id}/result` | latest layout: `stats`, `check`, `check_lines`, `report` (runtime, fit, rotation, bus), `steps` (title, lines, side), `files` |
| `GET /api/projects/{id}/steps/{n}.svg` | snapshot of build step n |
| `GET /api/projects/{id}/files/{name}` | `top.svg`, `bottom.svg`, `index.html`, `build_guide.md`, `layout.json`, `report.json`, `log.txt`. Add `?download=1` for an attachment, or `?job=` for a specific run |
| `GET /api/projects/{id}/source/netlist` · `.../source/parts` · `.../source/constraints` · `.../source/layout` | the netlist, the parts file, the constraints file or the editor's layout |

Exit codes of a run: 0 = written and the check passes; 1 = written but the check fails; 2 = the
CLI rejected the options (or the constraints file is malformed); 3 = no layout fits the maximum
size; 4 = the placement constraints can't be met (a conflict, or the pinned parts leave
connections unrouted). Nothing is written for 2, 3 and 4.

Workspace (default `./perfboard-workspace/`, git-ignored, set with `--workspace`):
`<id>/project.json`, `<id>/<name>.net`, `<id>/<name>.parts.json`, `<id>/<name>.constraints.json` (the CLI's formats, so
`perfboard layout <id>/<name>.net` works on it too), and `<id>/runs/<job>/`. Only the newest run
that wrote a layout is kept, plus the last run's log.
