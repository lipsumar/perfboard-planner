# Perfboard layout planner: design note (first version)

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
* **Body keep-out**: the holes covered by the body on the top side. No other part's lead
  can go there, and bodies can't overlap. The back side under a body is still free for
  wiring.

### Default lead spacing and leg reach (heuristic table, editable per part)

| Kind | Package | Lead spacing (grid) | Leg reach (grid) | Rationale |
|---|---|---|---|---|
| Resistor 1/4 W, diode 1N4148/1N400x, inductor | `axial` | 4 (10.16 mm), lying flat | 4 | ~25 mm leads; ≥10 mm left after going through the hole |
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

A bent leg follows grid lines, has **at most one 90° corner**, and covers at most `r` grid
steps. It touches (and gets soldered to) every pad it passes over.

### Back-side conductors

All of them follow grid lines (orthogonal steps between neighbouring holes):

| Element | Rule |
|---|---|
| **Leg bend** | starts at its own pin's hole, at most `r` steps long, at most one corner. One bend per pin. |
| **Solder bridge** | joins exactly two **adjacent** (orthogonal, distance 1) pads. A short chain of bridges (≤ 2 steps) is allowed and is listed as separate bridges. |
| **Bare wire** | tinned copper wire laid along the grid on the back, soldered to every pad it passes over. Used when a run is ≥ 3 steps and can't be covered by legs. |
| **Insulated jumper** | goes on the top side, through two holes that hold no lead and sit outside every body. Jumpers may cross anything. Each end joins whatever is on its pad on the back. |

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

### Placement

Simulated annealing over `(x, y, rotation)` per part. The cost function adds up:

* half-perimeter wire length of every net (keeps connected parts close);
* a hard penalty when keep-outs overlap (lead holes and body cells must not collide);
* a small penalty for board area.

Several random seeds are tried. Each placement is routed, and the best routed result wins.

### Routing

For each net, a Prim-style Steiner tree is grown one connection at a time:

1. Start from one pin's hole. Repeatedly take the closest unconnected pin and run Dijkstra
   from its hole to *any* hole already in the net's tree. A hole is allowed when it has no
   net yet or the same net. Small costs for corners and for taking holes right next to
   other nets' unrouted pins (to leave them a way out).
2. Turn the path into physical elements:
   * the first steps become the **leg bend** of the starting pin (if its leg is unused,
     ≤ reach, ≤ 1 corner);
   * the last steps become the leg bend of the target pin, if the target is a pin with a
     free leg;
   * the rest: 1–2 steps -> **solder bridges**, ≥ 3 steps -> **bare wire**.
3. If no path exists, add an **insulated jumper**: find the holes reachable from the pin
   and the holes reachable from the tree, pick a pair of lead-free, body-free holes (X, Y)
   that minimises (route to X) + (route to Y) + jumper length, route both halves as above,
   and join X–Y with the jumper.
4. Every hole used is claimed for that net, so later nets can't use it.

Nets are routed in a few different orders (short nets first, long first, shuffled). The
best (placement, order) combination is kept, scored lexicographically-ish:
`1000·unrouted + 40·jumpers + 6·wires + wire length + 2·bridges + 0.3·area`.

### Validation (connectivity checker)

`check(layout, netlist)` works **only** from the physical layout (lead holes, leg bends,
bridges, wires, jumpers), independently of the router's net labels:

* union-find over holes: each conductor joins every hole it passes over, a jumper joins its
  two ends;
* each pin is mapped to the set its hole ends up in, and the resulting partition of pins is
  compared to the netlist: a netlist net whose pins are split across several sets is a
  **missing connection**; a set that holds pins of two nets is a **short**;
* physical design rules: a leg starts at its own pin, stays within reach, has ≤ 1 corner, one
  per pin; bridges join adjacent pads; wires take unit orthogonal steps; jumper ends are
  lead-free and outside bodies; everything is on the board; no two leads in one hole; bodies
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

## 5. Open questions (with the defaults used; please correct)

1. **Where do jumpers go?** Default: insulated jumpers on the **top** side, through free
   holes. Alternative: lap-soldered on the back.
2. **Leg reach values** in the table above. Default: conservative (axial 4, radial 3, TO-92 2,
   TO-220 1, DIP/headers 0). Are your parts' leads longer or shorter? Do you use IC sockets?
3. **Longest solder bridge chain.** Default: up to 2 adjacent bridges in a row (3 pads), and
   bare wire for anything longer. Some builders bridge longer rows of pads.
4. **Resistor mounting.** Default: lying flat at 4 holes (10.16 mm). Standing upright (1 hole)
   is denser but harder to route around. Should both be offered?
5. **Pin-numbering convention.** Default: KiCad symbol pin numbers match the standard
   footprint pad order (for example BC547: 1=C, 2=B, 3=E; DIP counter-clockwise from pin 1).
   Parts with odd pinouts need a `pins` override in `parts.json`.
