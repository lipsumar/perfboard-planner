// Manual perfboard editor: place parts, then make every connection by hand. All the physics
// (footprints, reach, bridges, shorts, connectivity) is in editor-model.js and runs here, in
// the browser; the server only loads the project and saves the layout (and re-checks it with
// the Python checker on save).
import * as M from "./editor-model.js";

const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const COL = {
  board: "#e9dfc6", boardEdge: "#c9b994", hole: "#bfb6a2", pad: "#c8893d", padEdge: "#8a5a22",
  lead: "#3a3a3a", leg: "#ef7d1a", bridge: "#8d99a6", wire: "#2f6fd6", jumper: "#d63b3b",
  body: "#f4efe4", bodyEdge: "#5b5346", hl: "#ff2bd6", ok: "#1f9d55", bad: "#d0342c", warn: "#d98a00",
};
const TOOL_HINT = {
  select: "Click a part or a conductor to select it. M moves the selected part, R rotates it, Del deletes. Drag the board to pan, wheel to zoom.",
  place: "Click to drop the part (its pad 1 goes under the cursor). R rotates, S changes the lead span, Esc cancels.",
  place2: "Two-lead part: click the hole for lead 1, then the hole for lead 2 (any angle; click the same hole twice for the orientation shown). R rotates, S changes the span, Esc cancels.",
  leg: "Click a component pin with a bendable leg; the holes it can reach light up. Then click where the leg goes.",
  bridge: "Click a pad, then one of its neighbours to join them with a blob of solder.",
  wire: "Click the start hole, then each corner; click the last hole again (or press Enter) to finish. Backspace undoes a corner, Esc cancels.",
  jumper: "Click a free hole (no lead, not under a body), then any other free hole: the insulated jumper goes straight between them, at any angle, over anything in between. Jumpers go on the top side.",
};
const VIEW_FOR_TOOL = { select: null, place: "top", leg: "bottom", bridge: "bottom", wire: "bottom", jumper: "top" };

// ------------------------------------------------------------------ state
const E = {
  pid: null, name: "", nl: null, specs: {}, state: null,
  view: "top", tool: "select",
  undo: [], redo: [], dirty: false, savedFile: "",
  sel: null,            // {type: "part", ref} | {type: "cond", index}
  ghost: null,          // placing: {ref, spec, rot, moving: {x, y, rot, to, spec, legs: [...]} | null,
  //                       off: pad 2 offset of a free part being moved, anchor: the fixed lead's hole
  //                       while stretching a two-lead part, fixedPad: "1" | "2", keepLegs: [...]}
  start: null,          // tool start: {hole, targets: Map, pin?}
  wire: null,           // wire in progress: [holes]
  hover: null,          // [x, y]
  hoverNet: "",
  result: null, rats: null, holeNets: null,
  vb: null,             // viewBox [x, y, w, h]
};
window.__ed = E;       // for the browser tests

// ------------------------------------------------------------------ helpers
async function api(method, path, body) {
  const opt = { method, headers: {} };
  if (method !== "GET") {
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(body || {});
  }
  const r = await fetch("/api/" + path, opt);
  let data = null;
  try { data = await r.json(); } catch { data = null; }
  if (!r.ok) throw new Error((data && data.error) || `${r.status} ${r.statusText}`);
  return data;
}

function s(tag, attrs = {}, ...kids) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) e.setAttribute(k, v);
  for (const c of kids) if (c != null) e.append(c);
  return e;
}

function h(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null) e.append(c);
  return e;
}

let msgTimer;
function say(text, cls = "") {
  const m = $("msg");
  m.textContent = text;
  m.className = "msg " + cls;
  m.hidden = false;
  m.dataset.kind = cls;
  clearTimeout(msgTimer);
  msgTimer = setTimeout(() => (m.hidden = true), cls === "bad" ? 7000 : 3000);
}
const refuse = (why) => say("Refused: " + why, "bad");

const hn = (hole) => M.holeName(hole[0], hole[1]);
const vx = (x) => (E.view === "bottom" ? E.state.width - 1 - x : x);
const pt = (hole) => [vx(hole[0]), hole[1]];
const pathD = (path) => path.map((hh, i) => `${i ? "L" : "M"}${vx(hh[0])} ${hh[1]}`).join(" ");
const onBoard = (hh) => hh && hh[0] >= 0 && hh[1] >= 0 && hh[0] < E.state.width && hh[1] < E.state.height;

// ------------------------------------------------------------------ history
function commit(mutate) {
  const before = M.cloneState(E.state);
  mutate(E.state);
  E.undo.push(before);
  if (E.undo.length > 200) E.undo.shift();
  E.redo = [];
  E.dirty = true;
  refresh();
}

function undo() {
  cancelAction(false);
  if (!E.undo.length) return say("Nothing to undo");
  E.redo.push(M.cloneState(E.state));
  E.state = E.undo.pop();
  E.sel = null;
  E.dirty = true;
  refresh();
  say("Undone");
}

function redo() {
  cancelAction(false);
  if (!E.redo.length) return say("Nothing to redo");
  E.undo.push(M.cloneState(E.state));
  E.state = E.redo.pop();
  E.sel = null;
  E.dirty = true;
  refresh();
  say("Redone");
}

// ------------------------------------------------------------------ analysis
function analyse() {
  E.result = M.check(E.state, E.nl);
  E.rats = M.ratsnest(E.state, E.nl);
  E.holeNets = M.holeNets(E.state, E.nl);
  E.leadAt = M.leadHoles(E.state);
  E.pinAt = new Map();   // hole key -> [ref, netlist pin]
  for (const [node, hole] of E.holeNets.ph) E.pinAt.set(M.key(hole), node.split("\u0000"));
}

function netOfHole(hole) {
  return E.holeNets.nets.get(M.key(hole)) || "";
}

/** The net a pin belongs to in the netlist ("" if none). */
function pinNetName(ref, pin) {
  return E.holeNets.pn.get(ref + "\u0000" + pin) || "";
}

// ------------------------------------------------------------------ rendering
function refresh() {
  analyse();
  render();
  renderParts();
  renderStatus();
  renderProblems();
  $("btn-undo").disabled = !E.undo.length;
  $("btn-redo").disabled = !E.redo.length;
  $("board-w").value = E.state.width;
  $("board-h").value = E.state.height;
}

function render() {
  renderBoard();
  renderBodies();
  renderConductors();
  renderPads();
  renderLabels();
  renderRats();
  renderOverlay();
}

function renderBoard() {
  const W = E.state.width, H = E.state.height;
  const gb = $("g-board"), gh = $("g-holes");
  const bottom = E.view === "bottom";
  gb.replaceChildren(
    s("rect", { x: -0.6, y: -0.6, width: W + 0.2, height: H + 0.2, rx: 0.25, fill: bottom ? "#d8c9a3" : COL.board, stroke: COL.boardEdge, "stroke-width": 0.06 }));
  for (let x = 0; x < W; x++) {
    const t = M.holeName(x, 0).replace(/\d+$/, "");
    gb.append(s("text", { x: vx(x), y: -0.95, class: "lbl s-axis" }, t), s("text", { x: vx(x), y: H - 0.05, class: "lbl s-axis" }, t));
  }
  for (let y = 0; y < H; y++) {
    gb.append(s("text", { x: -1.0, y, class: "lbl s-axis" }, String(y + 1)), s("text", { x: W, y, class: "lbl s-axis" }, String(y + 1)));
  }
  gb.append(s("text", { x: (W - 1) / 2, y: H + 0.5, class: "lbl s-axis", "font-size": 0.4 },
    bottom ? "BOTTOM (copper side, mirrored: seen with the board flipped left-right)" : "TOP (component side)"));
  const frag = document.createDocumentFragment();
  for (let x = 0; x < W; x++)
    for (let y = 0; y < H; y++) {
      if (bottom) frag.append(s("circle", { cx: vx(x), cy: y, r: 0.27, fill: "#e2bb84", stroke: "#c4975a", "stroke-width": 0.03 }),
        s("circle", { cx: vx(x), cy: y, r: 0.09, fill: "#8c7556" }));
      else frag.append(s("circle", { cx: vx(x), cy: y, r: 0.11, fill: COL.hole }));
    }
  gh.replaceChildren(frag);
}

function partBody(pp, opts = {}) {
  const g = M.geom(pp);
  const fp = g.fp;
  const bottom = E.view === "bottom";
  let angle = pp.rot * 90, b = fp.body, pads = Object.values(fp.pads), span = pp.spec.span;
  if (g.free) {   // drawn as a straight part of length n, turned to its angle
    const [dx, dy] = pads[1];
    const n = Math.sqrt(dx * dx + dy * dy);
    angle = Math.round(Math.atan2(dy, dx) * 180 / Math.PI * 1000) / 1000;
    pads = [[0, 0], [n, 0]];
    b = b[0] === "orect" ? ["rect", n / 2 - b[5], -b[6], n / 2 + b[5], b[6]] : ["circle", n / 2, 0, b[3]];
    span = n;
  }
  const tr = `translate(${vx(pp.x)} ${pp.y})${bottom ? " scale(-1 1)" : ""} rotate(${angle})`;
  const stroke = opts.stroke || COL.bodyEdge;
  const sw = opts.sw || 0.05;
  const kind = pp.spec.kind, pkg = pp.spec.package;
  const out = s("g", { transform: tr, opacity: opts.opacity ?? (bottom ? 0.25 : 1), "data-ref": pp.ref, "data-free": g.free ? "1" : null });
  if (pkg === "axial" && span > 1)
    out.append(s("line", { x1: 0, y1: 0, x2: pads[1][0], y2: 0, stroke: "#8a8a8a", "stroke-width": 0.08 }));
  if (pkg === "axial" && span === 1)
    out.append(s("path", { d: "M0 0 C 0.4 -0.6, 0.8 -0.4, 1 0", fill: "none", stroke: "#8a8a8a", "stroke-width": 0.07 }));
  if (pkg === "radial" && g.free)   // splayed leads, from the holes up to the body
    out.append(s("path", { d: `M0 0 L ${b[1] - b[3] * 0.4} 0 M ${pads[1][0]} 0 L ${b[1] + b[3] * 0.4} 0`, stroke: "#8a8a8a", "stroke-width": 0.08 }));
  const fill = opts.fill || (kind === "resistor" ? "#d9c7a5" : kind === "diode" ? "#333" :
    (pkg === "dip" || pkg === "to220" || pkg === "to92") ? "#2b2b2b" : pkg === "sip" ? "#3b3b3b" :
      ({ led: "#ffb3b3", electrolytic: "#3d5a80", capacitor: "#e8b04a" }[kind] || COL.body));
  if (b[0] === "rect") {
    out.append(s("rect", { x: b[1], y: b[2], width: b[3] - b[1], height: b[4] - b[2], rx: pkg === "axial" ? 0.3 : 0.08, fill, stroke, "stroke-width": sw, "fill-opacity": 0.92 }));
    if (pkg === "dip") out.append(s("path", { d: `M ${(b[1] + b[3]) / 2 - 0.2} ${b[2]} A 0.2 0.2 0 0 0 ${(b[1] + b[3]) / 2 + 0.2} ${b[2]}`, fill: "#888" }));
    if (kind === "diode") out.append(s("rect", { x: b[1] + 0.12, y: b[2], width: 0.15, height: b[4] - b[2], fill: "#ddd" }));
    if (pkg === "to220") out.append(s("rect", { x: b[1], y: b[2], width: b[3] - b[1], height: 0.2, fill: "#aaa" }));
  } else if (b[0] === "circle") {
    out.append(s("circle", { cx: b[1], cy: b[2], r: b[3], fill, "fill-opacity": 0.85, stroke, "stroke-width": sw }));
    if (kind === "led") out.append(s("line", { x1: b[1] - b[3] * 0.85, y1: -b[3] * 0.5, x2: b[1] - b[3] * 0.85, y2: b[3] * 0.5, stroke, "stroke-width": 0.08 }));
    if (kind === "electrolytic") out.append(s("path", { d: `M ${b[1] + b[3] * 0.55} ${-b[3] * 0.83} A ${b[3]} ${b[3]} 0 0 1 ${b[1] + b[3] * 0.55} ${b[3] * 0.83}`, fill: "none", stroke: "#ddd", "stroke-width": 0.15 }));
  } else if (b[0] === "to92") {
    const cx = b[1], r = b[3];
    out.append(s("path", { d: `M ${cx - r} 0.35 L ${cx + r} 0.35 A ${r} 1.1 0 0 0 ${cx - r} 0.35 Z`, fill, "fill-opacity": 0.88, stroke, "stroke-width": sw }));
  }
  return out;
}

function renderBodies() {
  const g = $("g-bodies");
  g.replaceChildren();
  for (const pp of Object.values(E.state.parts)) {
    const sel = E.sel && E.sel.type === "part" && E.sel.ref === pp.ref;
    if (E.ghost && E.ghost.moving && E.ghost.ref === pp.ref) continue;
    g.append(partBody(pp, sel ? { stroke: COL.hl, sw: 0.12 } : {}));
  }
}

function condEl(c, i, opts = {}) {
  const bottom = E.view === "bottom";
  const d = pathD(c.path);
  const g = s("g", { "data-cond": i, "data-kind": c.kind });
  const sel = opts.sel;
  if (sel) g.append(s("path", { d, fill: "none", stroke: COL.hl, "stroke-width": 0.5, "stroke-opacity": 0.4, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  const faint = !bottom && c.kind !== "jumper";
  const op = opts.opacity ?? (faint ? 0.22 : 1);
  if (c.kind === "leg") g.append(s("path", { d, fill: "none", stroke: opts.color || COL.leg, "stroke-width": 0.2, "stroke-linecap": "round", "stroke-linejoin": "round", opacity: op }));
  else if (c.kind === "bridge") g.append(s("path", { d, fill: "none", stroke: opts.color || COL.bridge, "stroke-width": 0.46, "stroke-linecap": "round", opacity: op }));
  else if (c.kind === "wire") {
    g.append(s("path", { d, fill: "none", stroke: opts.color || COL.wire, "stroke-width": 0.13, "stroke-linecap": "round", "stroke-linejoin": "round", opacity: op }));
    for (const hh of c.path) g.append(s("circle", { cx: vx(hh[0]), cy: hh[1], r: 0.13, fill: opts.color || COL.wire, opacity: op }));
  } else if (c.kind === "jumper") {
    const [a, b] = c.path;
    const attrs = { d, fill: "none", stroke: opts.color || COL.jumper, "stroke-width": bottom ? 0.1 : 0.17, "stroke-linecap": "round", opacity: opts.opacity ?? (bottom ? 0.55 : 1) };
    if (bottom) attrs["stroke-dasharray"] = "0.25 0.18";
    g.append(s("path", attrs));
    for (const hh of [a, b]) g.append(s("circle", { cx: vx(hh[0]), cy: hh[1], r: 0.16, fill: opts.color || COL.jumper, opacity: attrs.opacity }));
  }
  return g;
}

function renderConductors() {
  const g = $("g-conductors");
  g.replaceChildren();
  // jumpers last on top, first on the bottom view
  const order = E.state.conductors.map((c, i) => [c, i]);
  order.sort((a, b) => ((a[0].kind === "jumper") - (b[0].kind === "jumper")) * (E.view === "top" ? 1 : -1));
  for (const [c, i] of order) g.append(condEl(c, i, { sel: E.sel && E.sel.type === "cond" && E.sel.index === i }));
}

function renderPads() {
  const g = $("g-pads");
  g.replaceChildren();
  const bottom = E.view === "bottom";
  const net = E.hoverNet;
  for (const pp of Object.values(E.state.parts)) {
    if (E.ghost && E.ghost.moving && E.ghost.ref === pp.ref) continue;
    for (const [pad, hole] of Object.entries(M.geom(pp).pads)) {
      const [x, y] = pt(hole);
      const pinEntry = E.pinAt.get(M.key(hole));
      const pnet = pinEntry ? pinNetName(pinEntry[0], pinEntry[1]) : "";
      const lit = net && pnet === net;
      const attrs = { "data-pad": `${pp.ref}.${pad}` };
      if (pad === "1" && Object.keys(M.geom(pp).pads).length > 1) g.append(s("rect", { x: x - 0.3, y: y - 0.3, width: 0.6, height: 0.6, rx: 0.06, fill: bottom ? COL.pad : "none", stroke: bottom ? COL.padEdge : "#777", "stroke-width": 0.05, ...attrs }));
      else if (bottom) g.append(s("circle", { cx: x, cy: y, r: 0.33, fill: COL.pad, stroke: COL.padEdge, "stroke-width": 0.06, ...attrs }));
      g.append(s("circle", { cx: x, cy: y, r: bottom ? 0.14 : 0.15, fill: bottom ? "#9da3a8" : "#9a9a9a", stroke: "#4a4a4a", "stroke-width": 0.035 }));
      if (lit) g.append(s("circle", { cx: x, cy: y, r: 0.42, fill: "none", stroke: COL.hl, "stroke-width": 0.09 }));
    }
  }
}

function renderLabels() {
  const g = $("g-labels");
  g.replaceChildren();
  const bottom = E.view === "bottom";
  for (const pp of Object.values(E.state.parts)) {
    if (E.ghost && E.ghost.moving && E.ghost.ref === pp.ref) continue;
    const gm = M.geom(pp);
    const sh = M.shapeBounds(gm.shape);
    const cx = vx((sh[0] + sh[2]) / 2), cy = (sh[1] + sh[3]) / 2;
    const val = (E.nl.components[pp.ref] || {}).value || "";
    g.append(s("text", { x: cx, y: cy - (bottom ? 0 : 0.12), class: "lbl s-ref", opacity: bottom ? 0.75 : 1 }, pp.ref));
    if (!bottom && val && (sh[2] - sh[0] >= 1.6 || sh[3] - sh[1] >= 1.6))
      g.append(s("text", { x: cx, y: cy + 0.3, class: "lbl s-val" }, val.length > 10 ? val.slice(0, 9) + "…" : val));
    if (bottom) {
      for (const [pad, hole] of Object.entries(gm.pads)) {
        const lab = (pp.spec.pin_labels || {})[pad];
        if (lab) g.append(s("text", { x: vx(hole[0]) + 0.38, y: hole[1] - 0.36, class: "lbl s-pin" }, lab));
      }
    }
  }
}

function renderRats() {
  const g = $("g-rats");
  g.replaceChildren();
  const showDone = $("show-done").checked;
  for (const l of E.rats.lines) {
    if (l.done && !showDone) continue;
    const cls = ["rat"];
    if (l.done) cls.push("done");
    if (E.hoverNet) cls.push(l.net === E.hoverNet ? "hl" : "dim");
    const [x1, y1] = pt(l.a), [x2, y2] = pt(l.b);
    g.append(s("line", { x1, y1, x2, y2, class: cls.join(" "), "data-net": l.net, "data-done": l.done ? "1" : "0" },
      s("title", {}, `${l.net}: ${l.from} – ${l.to}${l.done ? " (connected)" : ""}`)));
  }
}

function renderOverlay() {
  const g = $("g-overlay");
  g.replaceChildren();
  // highlighted net: conductors of the hovered net
  if (E.hoverNet) {
    E.state.conductors.forEach((c, i) => {
      if (netOfHole(c.path[0]) === E.hoverNet) {
        const el = condEl(c, i, { color: COL.hl, opacity: 0.55 });
        el.setAttribute("pointer-events", "none");
        g.append(el);
      }
    });
  }
  // tool targets
  if (E.start) {
    const [sx, sy] = pt(E.start.hole);
    g.append(s("circle", { cx: sx, cy: sy, r: 0.45, fill: "none", stroke: COL.ok, "stroke-width": 0.1, class: "start" }));
    for (const [k, path] of E.start.targets) {
      const t = M.unkey(k);
      const [x, y] = pt(t);
      const strong = E.start.net && isNetTarget(t, E.start.net);
      g.append(s("circle", strong ? { cx: x, cy: y, r: 0.36, fill: "rgba(31,157,85,.18)", stroke: COL.ok, "stroke-width": 0.08, class: "target strong", "data-hole": k }
        : { cx: x, cy: y, r: 0.15, fill: COL.ok, "fill-opacity": 0.75, class: "target", "data-hole": k }));
    }
    if (E.hover && E.start.targets.has(M.key(E.hover))) {
      const path = E.start.targets.get(M.key(E.hover));
      const over = E.tool === "jumper" && M.jumperOver(path[0], path[1], E.state);
      g.append(condEl({ kind: E.tool, path }, -1, over ? { opacity: 0.85, color: COL.warn } : { opacity: 0.75 }));
      if (E.tool === "jumper")
        $("hint").textContent = `Jumper ${hn(path[0])} -> ${hn(path[1])}, ${(M.condLength({ kind: "jumper", path }) * 2.54).toFixed(1)} mm` +
          (over ? `: ⚠ passes over the body of ${over} (allowed, listed as a warning)` : "");
    } else if (E.tool === "jumper" && E.start.hint) $("hint").textContent = E.start.hint;
  }
  if (E.wire) {
    g.append(condEl({ kind: "wire", path: E.wire }, -1, { opacity: 0.85 }));
    if (E.hover && onBoard(E.hover) && !M.same(E.hover, E.wire[E.wire.length - 1])) {
      const seg = M.lPath(E.wire[E.wire.length - 1], E.hover, true);
      const path = E.wire.concat(seg.slice(1));
      const why = M.conductorProblem(E.state, E.nl, { kind: "wire", path });
      g.append(condEl({ kind: "wire", path }, -1, { color: why ? COL.bad : COL.ok, opacity: 0.6 }));
      $("hint").textContent = why ? "✗ " + why : `Wire: ${path.length} holes. Click the last hole again or press Enter to finish.`;
    }
  }
  // ghost part
  if (E.ghost && E.hover) {
    const pp = ghostPart();
    const why = M.placementProblem(E.state, pp);
    E.ghost.why = why;
    // the ratsnest of the part in hand: where its pins want to go
    const tmp = { ...E.state, parts: { ...E.state.parts, [pp.ref]: pp } };
    for (const l of M.ratsnest(tmp, E.nl).lines) {
      if (l.done || !(l.from.startsWith(pp.ref + ".") || l.to.startsWith(pp.ref + "."))) continue;
      const [x1, y1] = pt(l.a), [x2, y2] = pt(l.b);
      g.append(s("line", { x1, y1, x2, y2, class: "rat ghost-rat", "data-net": l.net }));
    }
    const body = partBody(pp, { opacity: 0.6, stroke: why ? COL.bad : COL.ok, sw: 0.1 });
    body.setAttribute("class", "ghost");
    g.append(body);
    for (const hole of Object.values(M.geom(pp).pads)) {
      const [x, y] = pt(hole);
      g.append(s("circle", { cx: x, cy: y, r: 0.2, fill: why ? COL.bad : COL.ok }));
    }
    if (E.ghost.anchor) {
      const [ax, ay] = pt(E.ghost.anchor);
      g.append(s("circle", { cx: ax, cy: ay, r: 0.42, fill: "none", stroke: COL.ok, "stroke-width": 0.08, class: "anchor" }));
    }
    $("hint").textContent = ghostHint(pp, why);
    $("hint").dataset.ok = why ? "0" : "1";
  }
  // a selected two-lead part: its ends can be picked up to change its angle / span
  if (!E.ghost && E.tool === "select" && E.sel && E.sel.type === "part" && E.state.parts[E.sel.ref] && M.canAngle(E.state.parts[E.sel.ref].spec)) {
    for (const [pad, hole] of Object.entries(M.geom(E.state.parts[E.sel.ref]).pads)) {
      const [x, y] = pt(hole);
      g.append(s("circle", { cx: x, cy: y, r: 0.4, fill: "rgba(255,43,214,.12)", stroke: COL.hl, "stroke-width": 0.07, "stroke-dasharray": "0.15 0.1", class: "end-handle", "data-pad": pad }));
    }
  }
  // hover cursor
  if (E.hover && onBoard(E.hover)) {
    const [x, y] = pt(E.hover);
    g.append(s("rect", { x: x - 0.5, y: y - 0.5, width: 1, height: 1, fill: "none", stroke: "#1f1d1a", "stroke-width": 0.04, "stroke-opacity": 0.5, rx: 0.1 }));
  }
  // flashed problem location
  if (E.flash) for (const hole of E.flash) {
    const [x, y] = pt(hole);
    g.append(s("circle", { cx: x, cy: y, r: 0.55, fill: "none", stroke: COL.bad, "stroke-width": 0.12, class: "flash" }));
  }
}

/** Live description of the part in hand: where, the lead span (mm and holes), and the verdict. */
function spanText(pp) {
  const pads = M.geom(pp).pads;
  if (!pads["2"] || !M.canAngle(pp.spec)) return "";
  const [a, b] = [pads["1"], pads["2"]];
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const mm = M.spanMM(dx, dy);
  const holes = dx && dy ? `${Math.abs(dx)} × ${Math.abs(dy)} holes` : `${Math.abs(dx + dy)} hole${Math.abs(dx + dy) > 1 ? "s" : ""}`;
  const [lo, hi] = M.leadSpanRange(pp.spec);
  const upright = !pp.to && pp.spec.package === "axial" && pp.spec.span === 1;
  return `${hn(a)} → ${hn(b)}, ${mm.toFixed(1)} mm (${holes})` + (upright ? ", upright" : pp.to ? `, allowed ${lo.toFixed(1)}–${hi.toFixed(1)} mm` : "");
}

function ghostHint(pp, why) {
  const g = E.ghost;
  const where = spanText(pp) || `at ${hn([pp.x, pp.y])}, ${pp.rot * 90}°`;
  if (why) return `✗ ${pp.ref} ${where}: ${why}`;
  if (g.anchor) return `✓ ${pp.ref} ${where}. Click to ${g.keepLegs ? "move the lead there" : "place it"}${M.same(E.hover, g.anchor) && !g.keepLegs ? " (this orientation)" : ""}; Esc cancels.`;
  if (M.canAngle(pp.spec) && !g.moving) return `${pp.ref} ${where}. Click: lead 1 goes here, then click the hole for lead 2 (any angle).`;
  return `${pp.ref} ${where}${pp.spec.package === "axial" && !pp.to ? `, span ${pp.spec.span}` : ""}. Click to drop.`;
}

function isNetTarget(hole, net) {
  if (netOfHole(hole) === net) return true;
  const pin = E.pinAt.get(M.key(hole));
  return !!pin && pinNetName(pin[0], pin[1]) === net;
}

// ------------------------------------------------------------------ side panels
function renderParts() {
  const ul = $("parts");
  ul.replaceChildren();
  const refs = Object.keys(E.nl.components);
  let placed = 0;
  for (const ref of refs) {
    const isPlaced = !!E.state.parts[ref];
    placed += isPlaced;
    const spec = (E.state.parts[ref] || {}).spec || E.specs[ref];
    const sel = (E.sel && E.sel.type === "part" && E.sel.ref === ref) || (E.ghost && E.ghost.ref === ref);
    ul.append(h("li", { class: (isPlaced ? "placed" : "") + (sel ? " sel" : ""), "data-ref": ref, title: isPlaced ? "Placed: click to select it" : "Not placed: click to pick it up",
      onclick: () => partClicked(ref) },
    h("span", { class: "dot" }), h("span", { class: "ref", text: ref }),
    h("span", { class: "val", text: E.nl.components[ref].value || "" }),
    h("span", { class: "pk", text: spec ? spec.package + (spec.reach ? ` r${spec.reach}` : "") : "" })));
  }
  $("parts-count").textContent = `${placed}/${refs.length} placed`;
}

function renderStatus() {
  const r = E.result, rats = E.rats;
  const st = $("status");
  const shorts = r.shorts.length, rules = r.rule_errors.length;
  st.className = "status" + (r.complete ? " complete" : shorts ? " shorted" : "");
  st.dataset.done = rats.done;
  st.dataset.total = rats.total;
  st.dataset.shorts = shorts;
  st.dataset.complete = r.complete ? "1" : "0";
  const pct = rats.total ? Math.round(100 * rats.done / rats.total) : 100;
  const fill = h("div");
  fill.style.width = pct + "%";   // CSSOM: allowed by the page's CSP, a style attribute is not
  st.replaceChildren(
    h("div", { class: "big", text: r.complete ? "✓ Complete" : `${rats.done}/${rats.total} connections` }),
    h("div", { class: "bar" }, fill),
    h("div", { class: "row" }, h("span", { text: "connections done" }), h("b", { text: `${rats.done} / ${rats.total}` })),
    h("div", { class: "row" }, h("span", { text: "shorts" }), h("b", { class: shorts ? "bad" : "", text: String(shorts) })),
    h("div", { class: "row" }, h("span", { text: "rule errors" }), h("b", { class: rules ? "bad" : "", text: String(rules) })),
    h("div", { class: "row" }, h("span", { text: "parts placed" }), h("b", { text: `${Object.keys(E.state.parts).length} / ${Object.keys(E.nl.components).length}` })),
    h("div", { class: "row small muted" }, h("span", { text: statsLine() })),
  );
}

function statsLine() {
  const t = M.stats(E.state);
  return `${t.leg_bends} legs · ${t.solder_bridges} bridges · ${t.bare_wires} wires · ${t.jumpers} jumpers`;
}

function renderProblems() {
  const r = E.result;
  const items = [];
  for (const x of r.shorts) items.push(["short", "Short: " + x.text, x.holes]);
  for (const x of r.rule_errors) items.push(["rule", "Rule: " + x.text, x.holes]);
  const open = E.rats.lines.filter((l) => !l.done);
  for (const l of open) items.push(["open", `Open: ${l.net}: ${l.from} – ${l.to}`, [l.a, l.b]]);
  for (const ref of r.unplaced) items.push(["unplaced", `Not placed: ${ref} (${E.nl.components[ref].value || ""})`, []]);
  for (const x of r.warnings) items.push(["warn", "Warning: " + x.text, x.holes]);
  $("problems-count").textContent = items.length ? `(${items.length})` : "";
  const ul = $("problems");
  ul.replaceChildren(...items.map(([cls, text, holes]) => h("li", { class: cls, text, title: "Click to show it on the board",
    onclick: () => (holes.length ? locate(holes) : cls === "unplaced" && partClicked(text.split(" ")[2])) })));
  if (!items.length) ul.append(h("li", { class: "warn", text: "Nothing left to do: every connection is made, no shorts, all rules pass." }));
}

function locate(holes) {
  E.flash = holes;
  const xs = holes.map((p) => vx(p[0])), ys = holes.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const w = Math.max(E.vb[2], 1), hgt = Math.max(E.vb[3], 1);
  // keep the zoom; just center on it if it is off screen
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  if (cx < E.vb[0] || cx > E.vb[0] + w || cy < E.vb[1] || cy > E.vb[1] + hgt) setVB([cx - w / 2, cy - hgt / 2, w, hgt]);
  renderOverlay();
  clearTimeout(E.flashTimer);
  E.flashTimer = setTimeout(() => { E.flash = null; renderOverlay(); }, 2500);
}

function renderInfo() {
  const box = $("info");
  const hh = E.hover;
  if (!hh || !onBoard(hh)) { box.textContent = "Hover a hole or a part."; return; }
  const lines = [h("div", {}, h("b", { text: `Hole ${hn(hh)}` }), h("span", { class: "muted", text: `  (column ${hh[0]}, row ${hh[1]})` }))];
  const lead = E.leadAt.get(M.key(hh));
  if (lead) {
    const [ref, pad] = lead;
    const pp = E.state.parts[ref];
    const pin = E.pinAt.get(M.key(hh));
    const lab = (pp.spec.pin_labels || {})[pad];
    lines.push(h("div", {}, h("b", { text: `${ref}` }), ` ${E.nl.components[ref].value || ""} · ${pp.spec.package}`));
    if (M.canAngle(pp.spec)) lines.push(h("div", { class: "muted", text: `leads ${spanText(pp)}` + (pp.to ? " (at an angle)" : "") }));
    lines.push(h("div", { text: `pin ${pin ? pin[1] : pad}${lab ? ` (${lab})` : ""} · reach ${M.pinReach(pp.spec, pad)}` +
      (pin && E.state.conductors.some((c) => c.kind === "leg" && c.pin && c.pin[0] === ref && c.pin[1] === pin[1]) ? " · bent" : "") }));
    lines.push(h("div", {}, "net ", h("b", { text: pin ? (pinNetName(pin[0], pin[1]) || "(none)") : "(unused pin)" })));
  }
  const n = netOfHole(hh);
  if (n && !lead) lines.push(h("div", {}, "connected to net ", h("b", { text: n === "?" ? "several nets (short!)" : n })));
  const conds = E.state.conductors.filter((c) => c.path.some((p) => M.same(p, hh)));
  for (const c of conds) lines.push(h("div", { class: "muted", text: `${c.kind}${c.pin ? ` of ${c.pin.join(".")}` : ""}: ${M.describe(c)}` }));
  box.replaceChildren(...lines);
}

// ------------------------------------------------------------------ view (zoom/pan)
function setVB(vb) {
  E.vb = vb;
  $("board").setAttribute("viewBox", vb.join(" "));
}

function fit() {
  const W = E.state.width, H = E.state.height;
  const svg = $("board");
  const r = svg.getBoundingClientRect();
  const bw = W + 2.6, bh = H + 4.0;   // room below for the view label and the hint line
  const ar = r.width / Math.max(r.height, 1);
  let w = bw, hh = bh;
  if (bw / bh < ar) w = bh * ar; else hh = bw / ar;
  setVB([-1.6 - (w - bw) / 2, -1.6 - (hh - bh) / 2, w, hh]);
}

function toUser(ev) {
  const svg = $("board");
  const p = svg.createSVGPoint();
  p.x = ev.clientX;
  p.y = ev.clientY;
  return p.matrixTransform(svg.getScreenCTM().inverse());
}

function holeAt(ev) {
  const u = toUser(ev);
  const gx = Math.round(u.x), gy = Math.round(u.y);
  return [E.view === "bottom" ? E.state.width - 1 - gx : gx, gy];
}

/** Client coordinates of a hole's centre (the browser tests click there). */
E.toClient = (x, y) => {
  const svg = $("board");
  const p = svg.createSVGPoint();
  p.x = vx(x);
  p.y = y;
  const q = p.matrixTransform(svg.getScreenCTM());
  return { x: q.x, y: q.y };
};

// ------------------------------------------------------------------ tools
function setTool(tool, { keepView = false } = {}) {
  cancelAction(false);
  E.tool = tool;
  for (const b of document.querySelectorAll("#tools button")) b.classList.toggle("active", b.dataset.tool === tool);
  if (!keepView && VIEW_FOR_TOOL[tool] && VIEW_FOR_TOOL[tool] !== E.view) setView(VIEW_FOR_TOOL[tool]);
  $("hint").textContent = TOOL_HINT[tool];
  render();
}

function setView(v) {
  E.view = v;
  $("view-name").textContent = v;
  render();
}

/** Drop whatever is in progress (a start pad, a wire, a part being placed). */
function cancelAction(redraw = true) {
  if (E.ghost && E.ghost.moving) {
    // put a part being moved back where it was, with its legs
    const m = E.ghost.moving;
    E.state.parts[E.ghost.ref] = { ref: E.ghost.ref, spec: m.spec, x: m.x, y: m.y, rot: m.rot, ...(m.to ? { to: [...m.to] } : {}) };
    E.state.conductors.push(...m.legs);
    E.undo.pop();
    analyse();
  }
  E.ghost = null;
  E.start = null;
  E.wire = null;
  if (redraw) { render(); renderParts(); renderStatus(); renderProblems(); $("hint").textContent = TOOL_HINT[E.tool]; }
}

function ghostPart() {
  const g = E.ghost, hv = E.hover;
  if (g.anchor) {
    if (M.same(hv, g.anchor) || (g.origEnd && M.same(hv, g.origEnd))) {
      if (g.keepLegs) return { ...g.moving, ref: g.ref, ...(g.moving.to ? { to: [...g.moving.to] } : {}) };
      return { ref: g.ref, spec: g.spec, x: hv[0], y: hv[1], rot: g.rot };
    }
    const base = E.specs[g.ref] || g.spec;
    return g.fixedPad === "1" ? M.twoLeadPart(g.ref, base, g.anchor, hv) : M.twoLeadPart(g.ref, base, hv, g.anchor);
  }
  if (g.off) return { ref: g.ref, spec: g.spec, x: hv[0], y: hv[1], rot: 0, to: [hv[0] + g.off[0], hv[1] + g.off[1]] };
  return { ref: g.ref, spec: g.spec, x: hv[0], y: hv[1], rot: g.rot };
}

function partClicked(ref) {
  if (E.state.parts[ref]) {
    if (E.tool !== "select") setTool("select");
    E.sel = { type: "part", ref };
    const pp = E.state.parts[ref];
    locate(Object.values(M.geom(pp).pads));
    render();
    renderParts();
    return;
  }
  startPlacing(ref);
}

function startPlacing(ref) {
  cancelAction(false);
  const spec = { ...E.specs[ref] };
  E.tool = "place";
  for (const b of document.querySelectorAll("#tools button")) b.classList.remove("active");
  if (E.view !== "top") setView("top");
  E.ghost = { ref, spec, rot: 0, moving: null };
  E.sel = null;
  $("hint").textContent = M.canAngle(spec) ? TOOL_HINT.place2 : TOOL_HINT.place;
  render();
  renderParts();
}

/** Pick up one end (pad) of a placed two-lead part: the other end stays, the picked lead
 *  follows the cursor (any angle) until a click sets it. The bent leg of the other end stays. */
function startMovingEnd(ref, pad) {
  const pp = E.state.parts[ref];
  cancelAction(false);
  E.undo.push(M.cloneState(E.state));
  const pads = M.geom(pp).pads;
  const legs = E.state.conductors.filter((c) => c.kind === "leg" && c.pin && c.pin[0] === ref);
  const pinOf = (c) => M.padFor(pp.spec, c.pin[1]);
  const keep = legs.filter((c) => pinOf(c) !== pad);
  E.state.conductors = E.state.conductors.filter((c) => !legs.includes(c));
  delete E.state.parts[ref];
  E.tool = "place";
  for (const b of document.querySelectorAll("#tools button")) b.classList.remove("active");
  if (E.view !== "top") setView("top");
  const fixedPad = pad === "1" ? "2" : "1";
  E.ghost = { ref, spec: pp.spec, rot: pp.rot, anchor: pads[fixedPad], fixedPad, keepLegs: keep, origEnd: pads[pad],
    moving: { x: pp.x, y: pp.y, rot: pp.rot, spec: pp.spec, legs, ...(pp.to ? { to: [...pp.to] } : {}) } };
  E.sel = null;
  analyse();
  $("hint").textContent = `Moving lead ${pad} of ${ref}: click its new hole (any angle). Esc puts it back.` +
    (legs.length > keep.length ? " Its bent leg is straightened." : "");
  render();
  renderParts();
}

/** Pick up a placed part (its legs are straightened: they are removed with it). */
function startMoving(ref) {
  const pp = E.state.parts[ref];
  cancelAction(false);
  E.undo.push(M.cloneState(E.state));
  const legs = E.state.conductors.filter((c) => c.kind === "leg" && c.pin && c.pin[0] === ref);
  E.state.conductors = E.state.conductors.filter((c) => !legs.includes(c));
  delete E.state.parts[ref];
  E.tool = "place";
  for (const b of document.querySelectorAll("#tools button")) b.classList.remove("active");
  if (E.view !== "top") setView("top");
  E.ghost = { ref, spec: pp.spec, rot: pp.rot, moving: { x: pp.x, y: pp.y, rot: pp.rot, spec: pp.spec, legs, ...(pp.to ? { to: [...pp.to] } : {}) },
    off: pp.to ? [pp.to[0] - pp.x, pp.to[1] - pp.y] : null };
  E.sel = null;
  analyse();
  $("hint").textContent = TOOL_HINT.place + (legs.length ? ` (its ${legs.length} bent leg${legs.length > 1 ? "s were" : " was"} straightened)` : "");
  render();
  renderParts();
}

function dropPart(hole) {
  E.hover = hole;
  const g = E.ghost;
  if (!g.anchor && !g.moving && M.canAngle(g.spec)) {
    // a two-lead part: this click fixes lead 1, the next one lead 2
    if (!onBoard(hole)) return refuse("lead 1 must go in a hole on the board");
    const lead = E.leadAt.get(M.key(hole));
    if (lead) return refuse(`${g.ref} would collide with ${lead[0]}: hole ${hn(hole)} holds its lead ${lead.join(".")}`);
    const under = Object.values(E.state.parts).find((pp) => M.pointInShape(hole, M.geom(pp).shape));
    if (under) return refuse(`${g.ref} would collide with ${under.ref}: hole ${hn(hole)} is under its body`);
    g.anchor = hole;
    g.fixedPad = "1";
    renderOverlay();
    return;
  }
  if (g.keepLegs && (M.same(hole, g.anchor) || M.same(hole, g.origEnd))) { cancelAction(); return say(`${g.ref} left as it was`); }
  const pp = ghostPart();
  const why = M.placementProblem(E.state, pp);
  if (why) return refuse(why);
  const moving = g.moving;
  E.ghost = null;
  if (moving) {
    // the undo snapshot was taken when the part was picked up
    E.redo = [];
    E.state.parts[pp.ref] = pp;
    // moving one end keeps the bent leg of the other one
    if (g.keepLegs) E.state.conductors.push(...g.keepLegs);
    E.dirty = true;
    refresh();
  } else {
    commit((st) => { st.parts[pp.ref] = pp; });
  }
  E.sel = { type: "part", ref: pp.ref };
  const span = spanText(pp);
  say(`${pp.ref} placed at ${hn([pp.x, pp.y])}` + (span ? ` (${span})` : ""), "ok");
  // keep placing: pick the next unplaced part automatically? No: back to select.
  setTool("select", { keepView: true });
  renderParts();
}

function rotateSelected() {
  if (E.ghost) { E.ghost.rot = (E.ghost.rot + 1) % 4; renderOverlay(); return; }
  if (!(E.sel && E.sel.type === "part")) return say("Select a part first (or pick one up) to rotate it");
  const pp = E.state.parts[E.sel.ref];
  // a free part turns by 90 degrees around its lead 1
  const np = pp.to ? { ...pp, to: [pp.x - (pp.to[1] - pp.y), pp.y + (pp.to[0] - pp.x)] } : { ...pp, rot: (pp.rot + 1) % 4 };
  const others = { ...E.state, parts: { ...E.state.parts }, conductors: E.state.conductors.filter((c) => !(c.kind === "leg" && c.pin && c.pin[0] === pp.ref)) };
  delete others.parts[pp.ref];
  const why = M.placementProblem(others, np);
  if (why) return refuse(why);
  const nlegs = E.state.conductors.length - others.conductors.length;
  commit((st) => {
    st.conductors = st.conductors.filter((c) => !(c.kind === "leg" && c.pin && c.pin[0] === pp.ref));
    st.parts[pp.ref] = { ref: pp.ref, spec: pp.spec, x: pp.x, y: pp.y, rot: np.rot, ...(np.to ? { to: np.to } : {}) };
  });
  say(`${pp.ref} rotated ${np.to ? "by 90° around lead 1" : `to ${np.rot * 90}°`}` + (nlegs ? ` (its bent legs were straightened)` : ""), "ok");
}

function cycleSpan() {
  if (!E.ghost) return say("Pick up an axial part to change its lead span (S)");
  const choices = M.spanChoices(E.specs[E.ghost.ref] || E.ghost.spec);
  if (choices.length < 2) return say(`${E.ghost.ref} has a single lead span (${E.ghost.spec.span})`);
  const i = choices.indexOf(E.ghost.spec.span);
  E.ghost.spec = { ...E.ghost.spec, span: choices[(i + 1) % choices.length] };
  say(`${E.ghost.ref}: lead span ${E.ghost.spec.span}${E.ghost.spec.span === 1 ? " (standing upright)" : ""}`);
  renderOverlay();
}

function deleteSelected() {
  if (!E.sel) return say("Select a part or a conductor first");
  if (E.sel.type === "part") {
    const ref = E.sel.ref;
    commit((st) => {
      delete st.parts[ref];
      st.conductors = st.conductors.filter((c) => !(c.kind === "leg" && c.pin && c.pin[0] === ref));
    });
    say(`${ref} removed from the board`);
  } else {
    const c = E.state.conductors[E.sel.index];
    commit((st) => { st.conductors.splice(E.sel.index, 1); });
    say(`${c.kind} ${M.describe(c)} removed`);
  }
  E.sel = null;
  refresh();
}

function addConductor(c, what) {
  const why = M.conductorProblem(E.state, E.nl, c);
  if (why) { refuse(why); return false; }
  const before = E.rats.done;
  commit((st) => { st.conductors.push(c); });
  const gained = E.rats.done - before;
  const over = c.kind === "jumper" && M.jumperOver(c.path[0], c.path[1], E.state);
  say(`${what} ${M.describe(c)}` + (gained > 0 ? ` · ${gained} connection${gained > 1 ? "s" : ""} made` : "") +
    (over ? ` · warning: it passes over the body of ${over}` : ""), over ? "warn" : "ok");
  return true;
}

// what each click does, per tool
function clickHole(hole, ev) {
  if (E.tool === "place") return E.ghost && dropPart(hole);
  if (!onBoard(hole)) { if (E.tool === "select") { E.sel = null; render(); renderParts(); } return; }
  if (E.tool === "select") return selectAt(hole, ev);
  if (E.tool === "leg") return legClick(hole);
  if (E.tool === "bridge") return pairClick(hole, "bridge");
  if (E.tool === "jumper") return pairClick(hole, "jumper");
  if (E.tool === "wire") return wireClick(hole);
}

/** The pad of the selected two-lead part at this hole, if any. */
function selectedEndAt(hole) {
  if (!(E.sel && E.sel.type === "part")) return null;
  const pp = E.state.parts[E.sel.ref];
  if (!pp || !M.canAngle(pp.spec)) return null;
  const hit = Object.entries(M.geom(pp).pads).find(([, hh]) => M.same(hh, hole));
  return hit ? hit[0] : null;
}

function selectAt(hole, ev) {
  const end = selectedEndAt(hole);
  if (end) return startMovingEnd(E.sel.ref, end);
  const u = toUser(ev);
  const fx = E.view === "bottom" ? E.state.width - 1 - u.x : u.x;
  const partHit = () => {
    const lead = E.leadAt.get(M.key(hole));
    if (lead) return lead[0];
    for (const [ref, pp] of Object.entries(E.state.parts)) if (M.pointInShape([fx, u.y], M.geom(pp).shape, 0)) return ref;
    return null;
  };
  const condHit = () => {
    for (let i = E.state.conductors.length - 1; i >= 0; i--) if (E.state.conductors[i].path.some((p) => M.same(p, hole))) return i;
    return null;
  };
  const order = E.view === "bottom" ? [condHit, partHit] : [partHit, condHit];
  for (const f of order) {
    const r = f();
    if (r != null) {
      E.sel = typeof r === "number" ? { type: "cond", index: r } : { type: "part", ref: r };
      const pp = E.sel.type === "part" && E.state.parts[r];
      const what = pp ? `${r} selected${spanText(pp) ? ` (${spanText(pp)})` : ""}: M move · R rotate · Del delete` +
        (M.canAngle(pp.spec) ? " · click one of its ringed ends to move that lead to any hole" : "")
        : `${E.state.conductors[r].kind} selected: Del deletes it`;
      $("hint").textContent = what;
      render();
      renderParts();
      return;
    }
  }
  E.sel = null;
  $("hint").textContent = TOOL_HINT.select;
  render();
  renderParts();
}

function legClick(hole) {
  if (E.start) {
    const path = E.start.targets.get(M.key(hole));
    if (path) {
      if (addConductor({ kind: "leg", path, pin: E.start.pin, net: "" }, `Leg of ${E.start.pin.join(".")}:`)) E.start = null;
      renderOverlay();
      return;
    }
    if (M.same(hole, E.start.hole)) { E.start = null; renderOverlay(); return; }
    // clicked another pin: start from there instead, else explain
    if (!E.pinAt.has(M.key(hole))) {
      const c = { kind: "leg", path: M.lPath(E.start.hole, hole, true), pin: E.start.pin };
      return refuse(M.conductorProblem(E.state, E.nl, c) || M.conductorProblem(E.state, E.nl, { ...c, path: M.lPath(E.start.hole, hole, false) }) || "not a reachable hole");
    }
  }
  const pin = E.pinAt.get(M.key(hole));
  if (!pin) return refuse(`no component pin at ${hn(hole)}: a leg starts at a pin`);
  const [ref, p] = pin;
  const pp = E.state.parts[ref];
  const reach = M.pinReach(pp.spec, M.padFor(pp.spec, p));
  if (reach === 0) return refuse(`${ref}.${p} can't be bent (reach 0${pp.spec.package === "dip" ? ": IC pins are too short" : ""}). Use a bridge or a wire from this pad.`);
  if (E.state.conductors.some((c) => c.kind === "leg" && c.pin && c.pin[0] === ref && c.pin[1] === p))
    return refuse(`${ref}.${p} is already bent (select its leg and delete it to redo it)`);
  const targets = M.legTargets(E.state, E.nl, ref, p);
  E.start = { hole, pin, targets, net: pinNetName(ref, p) };
  $("hint").textContent = `${ref}.${p} (net ${E.start.net || "none"}, reach ${reach}): ${targets.size} holes reachable; the ringed ones complete a connection. Esc cancels.`;
  if (!targets.size) say(`${ref}.${p}: no legal place to bend this leg to`, "bad");
  renderOverlay();
}

function pairClick(hole, kind) {
  if (E.start) {
    const path = E.start.targets.get(M.key(hole));
    if (path) {
      if (addConductor({ kind, path, pin: null, net: "" }, kind === "bridge" ? "Bridge" : "Jumper")) E.start = null;
      renderOverlay();
      return;
    }
    if (M.same(hole, E.start.hole)) { E.start = null; renderOverlay(); return; }
    const why = M.conductorProblem(E.state, E.nl, { kind, path: [E.start.hole, hole] });
    return refuse(why || "not a valid end");
  }
  if (kind === "jumper") {
    const lead = E.leadAt.get(M.key(hole));
    if (lead) return refuse(`a jumper end needs a hole without a lead (${hn(hole)} holds ${lead.join(".")})`);
    const under = Object.values(E.state.parts).find((pp) => M.geom(pp).cells.some((c) => M.same(c, hole)));
    if (under) return refuse(`${hn(hole)} is under the body of ${under.ref}`);
  }
  const targets = kind === "bridge" ? M.bridgeTargets(E.state, E.nl, hole) : M.jumperTargets(E.state, E.nl, hole);
  const net = netOfHole(hole) || (E.pinAt.get(M.key(hole)) ? pinNetName(...E.pinAt.get(M.key(hole))) : "");
  E.start = { hole, targets, net: net === "?" ? "" : net };
  E.start.hint = `${kind === "bridge" ? "Bridge" : "Jumper"} from ${hn(hole)}${E.start.net ? ` (net ${E.start.net})` : ""}: ${targets.size} possible end${targets.size === 1 ? "" : "s"}` +
    (kind === "jumper" ? " (any angle; it may fly over leads, pads and wires)" : "") + ". Esc cancels.";
  $("hint").textContent = E.start.hint;
  if (!targets.size) say(`no legal ${kind} from ${hn(hole)}`, "bad");
  renderOverlay();
}

function wireClick(hole) {
  if (!E.wire) {
    E.wire = [hole];
    $("hint").textContent = TOOL_HINT.wire;
    renderOverlay();
    return;
  }
  const last = E.wire[E.wire.length - 1];
  if (M.same(hole, last)) return finishWire();
  const seg = M.lPath(last, hole, true);
  const path = E.wire.concat(seg.slice(1));
  const why = M.conductorProblem(E.state, E.nl, { kind: "wire", path });
  if (why) return refuse(why);
  E.wire = path;
  renderOverlay();
}

function finishWire() {
  if (!E.wire || E.wire.length < 2) { E.wire = null; renderOverlay(); return refuse("a wire needs at least two holes"); }
  if (addConductor({ kind: "wire", path: E.wire, pin: null, net: "" }, "Wire")) E.wire = null;
  $("hint").textContent = TOOL_HINT.wire;
  renderOverlay();
}

// ------------------------------------------------------------------ input
function setupInput() {
  const svg = $("board");
  let drag = null;
  svg.addEventListener("pointerdown", (ev) => {
    svg.focus();
    const hole = holeAt(ev);
    const panBtn = ev.button === 1 || (ev.button === 0 && (ev.shiftKey || E.space));
    const emptySelect = ev.button === 0 && E.tool === "select" && !partOrCondAt(hole);
    if (panBtn || emptySelect) {
      drag = { x: ev.clientX, y: ev.clientY, vb: [...E.vb], moved: false, click: emptySelect && !panBtn, hole, ev };
      svg.setPointerCapture(ev.pointerId);
      ev.preventDefault();
      return;
    }
    if (ev.button === 2) { ev.preventDefault(); cancelAction(); return; }
    if (ev.button === 0) {
      const dragEnd = E.tool === "select" && selectedEndAt(hole);
      clickHole(hole, ev);
      if (dragEnd) E.endDrag = { from: hole };   // releasing on another hole drops the lead there
    }
  });
  svg.addEventListener("pointermove", (ev) => {
    if (drag) {
      const r = svg.getBoundingClientRect();
      const k = E.vb[2] / r.width;
      const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) { drag.moved = true; svg.classList.add("panning"); }
      if (drag.moved) setVB([drag.vb[0] - dx * k, drag.vb[1] - dy * k, E.vb[2], E.vb[3]]);
      return;
    }
    const hole = holeAt(ev);
    if (!E.hover || !M.same(hole, E.hover)) {
      E.hover = hole;
      const pin = E.pinAt.get(M.key(hole));
      const net = pin ? pinNetName(pin[0], pin[1]) : netOfHole(hole);
      const newNet = net === "?" ? "" : net;
      if (newNet !== E.hoverNet) { E.hoverNet = newNet; renderPads(); renderRats(); }
      renderOverlay();
      renderInfo();
    }
  });
  svg.addEventListener("pointerup", (ev) => {
    if (E.endDrag) {
      const from = E.endDrag.from;
      E.endDrag = null;
      const hole = holeAt(ev);
      if (E.ghost && E.ghost.anchor && !M.same(hole, from)) clickHole(hole, ev);
      return;
    }
    if (!drag) return;
    svg.classList.remove("panning");
    const d = drag;
    drag = null;
    if (!d.moved && d.click) clickHole(d.hole, d.ev);
  });
  svg.addEventListener("pointerleave", () => {
    if (drag) return;
    E.hover = null;
    if (E.hoverNet) { E.hoverNet = ""; renderPads(); renderRats(); }
    renderOverlay();
    renderInfo();
  });
  svg.addEventListener("contextmenu", (ev) => ev.preventDefault());
  svg.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const u = toUser(ev);
    const f = Math.exp(Math.sign(ev.deltaY) * Math.min(Math.abs(ev.deltaY), 120) / 600);
    const [x, y, w, hh] = E.vb;
    const nw = Math.min(Math.max(w * f, 4), 400), nh = hh * nw / w;
    setVB([u.x - (u.x - x) * nw / w, u.y - (u.y - y) * nh / hh, nw, nh]);
  }, { passive: false });

  document.addEventListener("keydown", (ev) => {
    if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLTextAreaElement) return;
    const k = ev.key.toLowerCase();
    if ((ev.ctrlKey || ev.metaKey) && k === "z") { ev.preventDefault(); return ev.shiftKey ? redo() : undo(); }
    if ((ev.ctrlKey || ev.metaKey) && k === "y") { ev.preventDefault(); return redo(); }
    if ((ev.ctrlKey || ev.metaKey) && k === "s") { ev.preventDefault(); return save(); }
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    if (ev.key === " ") { E.space = true; return; }
    if (ev.key === "Escape" && E.ghost && E.ghost.anchor && !E.ghost.moving) { E.ghost.anchor = null; $("hint").textContent = TOOL_HINT.place2; return renderOverlay(); }
    if (ev.key === "Escape") { cancelAction(); if (E.tool === "place") setTool("select", { keepView: true }); return; }
    if (ev.key === "Enter" && E.wire) return finishWire();
    if (ev.key === "Backspace" && E.wire) { ev.preventDefault(); E.wire = E.wire.length > 1 ? E.wire.slice(0, -1) : null; return renderOverlay(); }
    if (ev.key === "Delete" || ev.key === "Backspace") { ev.preventDefault(); return deleteSelected(); }
    const tools = { v: "select", l: "leg", b: "bridge", w: "wire", j: "jumper" };
    if (tools[k]) return setTool(tools[k]);
    if (k === "r") return rotateSelected();
    if (k === "s") return cycleSpan();
    if (k === "m") return E.sel && E.sel.type === "part" ? startMoving(E.sel.ref) : say("Select a part to move it");
    if (k === "f") return setView(E.view === "top" ? "bottom" : "top");
    if (k === "0") return fit();
  });
  document.addEventListener("keyup", (ev) => { if (ev.key === " ") E.space = false; });
}

function partOrCondAt(hole) {
  if (!onBoard(hole)) return false;
  if (E.leadAt.get(M.key(hole))) return true;
  if (E.state.conductors.some((c) => c.path.some((p) => M.same(p, hole)))) return true;
  return Object.values(E.state.parts).some((pp) => M.pointInShape(hole, M.geom(pp).shape, 0));
}

// ------------------------------------------------------------------ files
async function save() {
  cancelAction();
  const layout = M.toLayoutJSON(E.state, E.nl);
  try {
    const r = await api("PUT", `projects/${encodeURIComponent(E.pid)}/editor/layout`, { layout });
    E.dirty = false;
    const agree = r.ok === E.result.ok;
    $("server-check").textContent = `Saved as ${r.saved}. Python checker: ${r.lines[0]}` + (agree ? "" : " (the editor disagrees: please report this)");
    $("server-check").dataset.ok = r.ok ? "1" : "0";
    $("server-check").dataset.agree = agree ? "1" : "0";
    say(`Saved (${r.complete ? "complete" : r.ok ? "consistent so far" : "with problems"})`, "ok");
  } catch (e) {
    say("Save failed: " + e.message, "bad");
  }
}

function loadLayout(d, what) {
  let st;
  try {
    st = M.fromLayoutJSON(d, E.nl, E.specs);
  } catch (e) {
    return say(`Can't load ${what}: ${e.message}`, "bad");
  }
  // the parts file wins over the specs in the layout file, except the span that was chosen
  for (const pp of Object.values(st.parts)) {
    const f = E.specs[pp.ref];
    if (f && f.package === pp.spec.package && f.pins === pp.spec.pins) {
      const span = M.spanChoices(f).includes(pp.spec.span) || f.span === pp.spec.span ? pp.spec.span : f.span;
      pp.spec = { ...f, span };
    }
  }
  cancelAction(false);
  if (E.state) { E.undo.push(M.cloneState(E.state)); E.redo = []; }
  E.state = st;
  E.sel = null;
  refresh();
  fit();
  say(`Loaded ${what}`, "ok");
}

async function loadAuto() {
  try {
    const r = await fetch(`/api/projects/${encodeURIComponent(E.pid)}/files/layout.json`);
    if (!r.ok) throw new Error("no automatic result yet (run a layout in the planner UI first)");
    loadLayout(await r.json(), "the automatic result");
    E.dirty = true;
  } catch (e) { say(e.message, "bad"); }
}

function download() {
  const blob = new Blob([JSON.stringify(M.toLayoutJSON(E.state, E.nl), null, 1)], { type: "application/json" });
  const a = h("a", { href: URL.createObjectURL(blob), download: `${E.name}.layout.json` });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function resize() {
  const w = Number($("board-w").value), hh = Number($("board-h").value);
  if (!Number.isInteger(w) || !Number.isInteger(hh) || w < 2 || hh < 2 || w > 200 || hh > 200) return refuse("the board size is 2 to 200 holes each way");
  const out = [];
  for (const pp of Object.values(E.state.parts)) if (Object.values(M.geom(pp).pads).some((p) => p[0] >= w || p[1] >= hh)) out.push(pp.ref);
  if (E.state.conductors.some((c) => c.path.some((p) => p[0] >= w || p[1] >= hh))) out.push("some conductors");
  if (out.length) { $("board-w").value = E.state.width; $("board-h").value = E.state.height; return refuse(`${out.join(", ")} would be off the board`); }
  commit((st) => { st.width = w; st.height = hh; });
  fit();
}

// ------------------------------------------------------------------ project
async function openProject(pid) {
  const d = await api("GET", `projects/${encodeURIComponent(pid)}/editor`);
  E.pid = pid;
  E.name = d.name;
  E.nl = d.netlist;
  E.specs = d.specs;
  E.undo = [];
  E.redo = [];
  E.state = { width: d.board.width, height: d.board.height, parts: {}, conductors: [] };
  history.replaceState(null, "", `#p=${encodeURIComponent(pid)}`);
  $("project-name").textContent = d.name;
  $("link-planner").href = `/#p=${encodeURIComponent(pid)}&t=result`;
  $("link-parts").href = `/#p=${encodeURIComponent(pid)}&t=parts`;
  $("btn-load-auto").disabled = !d.has_result;
  $("btn-load-saved").disabled = !d.layout;
  if (d.layout) {
    loadLayout(d.layout, "the saved layout");
    E.undo = [];
    E.dirty = false;
  } else {
    refresh();
    fit();
  }
  setTool("select");
  setView("top");
}

async function showPicker() {
  const dlg = $("picker");
  const [{ projects }, info] = await Promise.all([api("GET", "projects"), api("GET", "info")]);
  $("picker-projects").replaceChildren(...projects.map((p) => h("li", {}, h("button", { type: "button", text: p.name, onclick: async () => { dlg.close(); await openProject(p.id); } }),
    h("span", { class: "small muted", text: ` ${p.parts} parts, ${p.nets} nets · ${p.id}` }))));
  if (!projects.length) $("picker-projects").append(h("li", { class: "muted small", text: "(none yet)" }));
  $("picker-examples").replaceChildren(...info.examples.map((e) => h("li", {}, h("button", { type: "button", text: e.name, onclick: async () => {
    const p = await api("POST", "projects", { example: e.name });
    dlg.close();
    await openProject(p.id);
  } }), h("span", { class: "small muted", text: ` ${e.parts} parts, ${e.nets} nets` }))));
  dlg.showModal();
}

function setupButtons() {
  for (const b of document.querySelectorAll("#tools button")) b.addEventListener("click", () => setTool(b.dataset.tool));
  $("btn-view").addEventListener("click", () => setView(E.view === "top" ? "bottom" : "top"));
  $("show-done").addEventListener("change", renderRats);
  $("btn-undo").addEventListener("click", undo);
  $("btn-redo").addEventListener("click", redo);
  $("btn-resize").addEventListener("click", resize);
  $("btn-fit").addEventListener("click", fit);
  $("btn-save").addEventListener("click", save);
  const closeMenu = () => document.querySelector(".menu").removeAttribute("open");
  $("btn-load-saved").addEventListener("click", async () => {
    closeMenu();
    if (E.dirty && !confirm("Replace the board with the saved layout? Unsaved changes stay in Undo.")) return;
    const d = await api("GET", `projects/${encodeURIComponent(E.pid)}/editor`);
    if (d.layout) { loadLayout(d.layout, "the saved layout"); E.dirty = false; } else say("Nothing saved yet", "bad");
  });
  $("btn-load-auto").addEventListener("click", () => { closeMenu(); loadAuto(); });
  $("btn-clear").addEventListener("click", () => {
    closeMenu();
    commit((st) => { st.parts = {}; st.conductors = []; });
    say("Board cleared (Undo brings it back)");
  });
  $("btn-download").addEventListener("click", () => { closeMenu(); download(); });
  $("upload").addEventListener("change", async (ev) => {
    closeMenu();
    const f = ev.target.files[0];
    ev.target.value = "";
    if (!f) return;
    try { loadLayout(JSON.parse(await f.text()), f.name); E.dirty = true; } catch (e) { say(`Can't read ${f.name}: ${e.message}`, "bad"); }
  });
  $("btn-projects").addEventListener("click", showPicker);
  window.addEventListener("beforeunload", (ev) => { if (E.dirty) { ev.preventDefault(); ev.returnValue = ""; } });
  window.addEventListener("resize", () => E.state && fit());
}

async function main() {
  setupButtons();
  setupInput();
  const pid = new URLSearchParams(location.hash.slice(1)).get("p");
  try {
    if (pid) await openProject(pid);
    else await showPicker();
  } catch (e) {
    say(e.message, "bad");
    await showPicker();
  }
  document.body.dataset.ready = "1";
  window.addEventListener("hashchange", async () => {
    const p = new URLSearchParams(location.hash.slice(1)).get("p");
    if (!p || p === E.pid) return;
    if (E.dirty && !confirm("Open another project? Unsaved changes to this board will be lost.")) {
      history.replaceState(null, "", `#p=${encodeURIComponent(E.pid)}`);
      return;
    }
    document.body.dataset.ready = "0";
    try { await openProject(p); } catch (e) { say(e.message, "bad"); }
    document.body.dataset.ready = "1";
  });
}

main();
