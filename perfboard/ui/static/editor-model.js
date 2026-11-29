// Physical model of the manual editor: footprints, placement rules, conductor rules,
// connectivity checker, ratsnest. A port of perfboard/parts.py, layout.py and checker.py
// (same numbers, same rules, same messages where it matters), with no DOM so it runs in node
// too. tests/test_editor.py checks that both implementations agree on every example layout and
// on many mutated ones.

// ------------------------------------------------------------------ grid
export const GRID_MM = 2.54;
export const BODY_TOUCH_TOL = 0.06;
export const PAD_IN_BODY_SHRINK = 0.15;

export function holeName(x, y) {
  let col = "";
  let n = x + 1;
  while (n > 0) {
    const r = (n - 1) % 26;
    n = Math.floor((n - 1) / 26);
    col = String.fromCharCode(65 + r) + col;
  }
  return `${col}${y + 1}`;
}

export const key = (h) => h[0] + "," + h[1];
export const unkey = (k) => k.split(",").map(Number);
export const same = (a, b) => a[0] === b[0] && a[1] === b[1];
const adjacent = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) === 1;

// ------------------------------------------------------------------ specs
export function padFor(spec, pin) {
  return (spec.pin_map && spec.pin_map[pin]) || pin;
}

export function pinReach(spec, pad) {
  const r = spec.reach_per_pin && spec.reach_per_pin[pad];
  return r != null ? Number(r) : Number(spec.reach || 0);
}

export function spanChoices(spec) {
  const opts = spec.package === "axial" ? (spec.span_options || []).map(Number) : [];
  return opts.length ? opts : [spec.span];
}

/** Two-lead parts whose leads may go in any two holes (diagonal placement). */
export const canAngle = (spec) => (spec.package === "axial" || spec.package === "radial") && spec.pins === 2;

/** Allowed hole-to-hole distance (mm) of a freely placed two-lead part (parts.py lead_span_range). */
export function leadSpanRange(spec) {
  const r = spec.lead_span_mm;
  if (r && r.length) return [Number(r[0]), Number(r[1])];
  if (spec.package === "axial") {
    const body = spec.body_mm || 6.3;
    const longest = Math.max(...spanChoices(spec)) * GRID_MM;
    return [body + 1.2, Math.max(body + 8.7, longest)];
  }
  return [spec.span * GRID_MM, spec.span * GRID_MM + 2.6];
}

export const LEAD_CLEAR = 0.3;
export const LEAD_HALF_W = 0.1;

function segDist(px, py, x0, y0, x1, y1) {
  const dx = x1 - x0, dy = y1 - y0;
  let t = ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy);
  t = Math.min(Math.max(t, 0.0), 1.0);
  const ex = px - (x0 + t * dx), ey = py - (y0 + t * dy);
  return Math.sqrt(ex * ex + ey * ey);
}

function orectLocal(pt, sh) {
  const [, cx, cy, ux, uy] = sh;
  const px = pt[0] - cx, py = pt[1] - cy;
  return [px * ux + py * uy, -px * uy + py * ux];
}

/** Hole distance in mm between pad 1 at (0,0) and pad 2 at (dx, dy). */
export const spanMM = (dx, dy) => Math.sqrt(dx * dx + dy * dy) * GRID_MM;

/** Two-lead part, pad 1 at (0, 0), pad 2 at (dx, dy), any angle (parts.py free_footprint). */
export function freeFootprint(spec, dx, dy) {
  const n = Math.sqrt(dx * dx + dy * dy);
  const pads = { 1: [0, 0], 2: [dx, dy] };
  let body, cells = [], lead = null;
  if (spec.package === "axial") {
    const ux = dx / n, uy = dy / n;
    const length = Math.min((spec.body_mm || 6.3) / GRID_MM, n - 0.6);
    body = ["orect", dx / 2, dy / 2, ux, uy, length / 2, 0.45];
    lead = [0, 0, dx, dy];
    for (let x = Math.min(0, dx) - 1; x < Math.max(0, dx) + 2; x++)
      for (let y = Math.min(0, dy) - 1; y < Math.max(0, dy) + 2; y++) {
        if ((x === 0 && y === 0) || (x === dx && y === dy)) continue;
        const [s, t] = orectLocal([x, y], body);
        if ((Math.abs(s) <= body[5] - 0.12 && Math.abs(t) <= body[6] - 0.12) || segDist(x, y, 0, 0, dx, dy) < LEAD_CLEAR)
          cells.push([x, y]);
      }
  } else {
    const r = (spec.body_mm || 5.0) / GRID_MM / 2;
    body = ["circle", dx / 2, dy / 2, r];
    cells = cellsInCircle(dx / 2, dy / 2, r);
  }
  return { pads, body, cells, lead };
}

// ------------------------------------------------------------------ footprints
function cellsInRect(x0, y0, x1, y1, shrink = 0.12) {
  const out = [];
  for (let x = Math.floor(x0); x <= Math.ceil(x1); x++)
    for (let y = Math.floor(y0); y <= Math.ceil(y1); y++)
      if (x0 + shrink <= x && x <= x1 - shrink && y0 + shrink <= y && y <= y1 - shrink) out.push([x, y]);
  return out;
}

function cellsInCircle(cx, cy, r, shrink = 0.12) {
  const out = [];
  const rr = r - shrink;
  for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++)
    for (let y = Math.floor(cy - r); y <= Math.ceil(cy + r); y++)
      if (Math.hypot(x - cx, y - cy) <= rr) out.push([x, y]);
  return out;
}

/** Geometry at rotation 0, origin = pad 1. {pads: {name: [x, y]}, body, cells}. */
export function footprint(spec) {
  const p = spec.package;
  let pads, body, cells;
  if (p === "axial" && spec.span === 1) {
    body = ["circle", 0.0, 0.0, 0.5];
    pads = { 1: [0, 0], 2: [1, 0] };
    cells = cellsInCircle(0, 0, 0.5);
  } else if (p === "axial") {
    const s = spec.span;
    let length = (spec.body_mm || 6.3) / GRID_MM;
    length = Math.min(length, s - 0.6);
    const c = s / 2;
    body = ["rect", c - length / 2, -0.45, c + length / 2, 0.45];
    pads = { 1: [0, 0], 2: [s, 0] };
    cells = cellsInRect(body[1], body[2], body[3], body[4]);
    return { pads, body, cells, lead: [0, 0, s, 0] };
  } else if (p === "radial") {
    const s = spec.span;
    const r = (spec.body_mm || 5.0) / GRID_MM / 2;
    body = ["circle", s / 2, 0.0, r];
    pads = { 1: [0, 0], 2: [s, 0] };
    cells = cellsInCircle(s / 2, 0, r);
  } else if (p === "to92") {
    pads = { 1: [0, 0], 2: [1, 0], 3: [2, 0] };
    body = ["to92", 1.0, 0.0, 0.95];
    cells = [];
  } else if (p === "to220") {
    pads = { 1: [0, 0], 2: [1, 0], 3: [2, 0] };
    body = ["rect", -0.97, -0.75, 2.97, 0.35];
    cells = cellsInRect(body[1], body[2], body[3], body[4]);
  } else if (p === "dip") {
    const half = spec.pins / 2;
    const rs = spec.row_spacing;
    pads = {};
    for (let i = 0; i < half; i++) {
      pads[String(i + 1)] = [0, i];
      pads[String(spec.pins - i)] = [rs, i];
    }
    body = ["rect", 0.3, -0.55, rs - 0.3, half - 1 + 0.55];
    cells = cellsInRect(body[1], body[2], body[3], body[4]);
  } else if (p === "sip") {
    const pitch = spec.span;
    pads = {};
    for (let i = 0; i < spec.pins; i++) pads[String(i + 1)] = [i * pitch, 0];
    body = ["rect", -0.5, -0.5, (spec.pins - 1) * pitch + 0.5, 0.5];
    cells = pitch > 1 ? cellsInRect(body[1], body[2], body[3], body[4], 0.0).filter((c) => c[1] === 0) : [];
  } else if (p === "custom") {
    pads = {};
    for (const [k, v] of Object.entries(spec.custom_pins || {})) pads[k] = [Math.trunc(v[0]), Math.trunc(v[1])];
    const xs = Object.values(pads).map((v) => v[0]);
    const ys = Object.values(pads).map((v) => v[1]);
    body = ["rect", Math.min(...xs) - 0.4, Math.min(...ys) - 0.4, Math.max(...xs) + 0.4, Math.max(...ys) + 0.4];
    cells = [];
  } else {
    throw new Error(`unknown package ${p}`);
  }
  return { pads, body, cells, lead: null };
}

export function rotate(pt, rot) {
  let [x, y] = pt;
  for (let i = 0; i < ((rot % 4) + 4) % 4; i++) [x, y] = [-y, x];
  return [x + 0, y + 0];   // no -0
}

function collisionShape(fp) {
  const b = fp.body;
  if (b[0] === "to92") {
    const [, cx, cy, r] = b;
    return ["rect", cx - r, cy - 0.75, cx + r, cy + 0.35];
  }
  return b;
}

/** A placed part: {ref, spec, x, y, rot (0..3)}. Cached geometry per (spec, span, x, y, rot). */
export function geom(pp) {
  const to = pp.to || null;
  const k = `${pp.spec.package}|${pp.spec.span}|${pp.spec.pins}|${pp.spec.row_spacing}|${pp.spec.body_mm}|${pp.x}|${pp.y}|${pp.rot}|${to}`;
  if (pp._g && pp._gk === k) return pp._g;
  const fp = to ? freeFootprint(pp.spec, to[0] - pp.x, to[1] - pp.y) : footprint(pp.spec);
  const rot = to ? 0 : pp.rot;   // a free part's geometry is not rotated
  const pads = {};
  for (const [n, v] of Object.entries(fp.pads)) {
    const [dx, dy] = rotate(v, rot);
    pads[n] = [pp.x + dx, pp.y + dy];
  }
  const b = collisionShape(fp);
  let shape;
  if (b[0] === "orect") {
    shape = ["orect", pp.x + b[1], pp.y + b[2], b[3], b[4], b[5], b[6]];
  } else if (b[0] === "circle") {
    const [cx, cy] = rotate([b[1], b[2]], rot);
    shape = ["circle", pp.x + cx, pp.y + cy, b[3]];
  } else {
    const [x0, y0] = rotate([b[1], b[2]], rot);
    const [x1, y1] = rotate([b[3], b[4]], rot);
    shape = ["rect", pp.x + Math.min(x0, x1), pp.y + Math.min(y0, y1), pp.x + Math.max(x0, x1), pp.y + Math.max(y0, y1)];
  }
  const cells = fp.cells.map((c) => { const [dx, dy] = rotate(c, rot); return [pp.x + dx, pp.y + dy]; });
  let lead = null;
  if (fp.lead) {
    const [a0, a1] = rotate([fp.lead[0], fp.lead[1]], rot), [b0, b1] = rotate([fp.lead[2], fp.lead[3]], rot);
    lead = [pp.x + a0, pp.y + a1, pp.x + b0, pp.y + b1];
  }
  const g = { fp, pads, shape, cells, lead, free: !!to };
  Object.defineProperty(pp, "_g", { value: g, writable: true, enumerable: false, configurable: true });
  Object.defineProperty(pp, "_gk", { value: k, writable: true, enumerable: false, configurable: true });
  return g;
}

function asOrect(sh) {
  if (sh[0] === "orect") return sh;
  const [, x0, y0, x1, y1] = sh;
  return ["orect", (x0 + x1) / 2, (y0 + y1) / 2, 1.0, 0.0, (x1 - x0) / 2, (y1 - y0) / 2];
}

/** A lying lead as a thin oriented rectangle from hole centre to hole centre. */
export function leadShape(lead) {
  const [x0, y0, x1, y1] = lead;
  const dx = x1 - x0, dy = y1 - y0;
  const n = Math.sqrt(dx * dx + dy * dy);
  return ["orect", (x0 + x1) / 2, (y0 + y1) / 2, dx / n, dy / n, n / 2, LEAD_HALF_W];
}

function orectsOverlap(a, b, tol) {
  for (const [ux, uy] of [[a[3], a[4]], [-a[4], a[3]], [b[3], b[4]], [-b[4], b[3]]]) {
    const ra = a[5] * Math.abs(a[3] * ux + a[4] * uy) + a[6] * Math.abs(-a[4] * ux + a[3] * uy);
    const rb = b[5] * Math.abs(b[3] * ux + b[4] * uy) + b[6] * Math.abs(-b[4] * ux + b[3] * uy);
    const d = Math.abs((a[1] - b[1]) * ux + (a[2] - b[2]) * uy);
    if (ra + rb - d <= tol) return false;
  }
  return true;
}

export function shapesOverlap(a, b, tol = BODY_TOUCH_TOL) {
  if (a[0] === "orect" || b[0] === "orect") {
    if (a[0] === "circle") [a, b] = [b, a];
    if (b[0] === "circle") {
      a = asOrect(a);
      const [s, t] = orectLocal([b[1], b[2]], a);
      const ns = Math.min(Math.max(s, -a[5]), a[5]), nt = Math.min(Math.max(t, -a[6]), a[6]);
      const es = s - ns, et = t - nt;
      return Math.sqrt(es * es + et * et) < b[3] - tol;
    }
    return orectsOverlap(asOrect(a), asOrect(b), tol);
  }
  if (a[0] === "circle" && b[0] === "circle")
    return Math.hypot(a[1] - b[1], a[2] - b[2]) < a[3] + b[3] - tol;
  if (a[0] === "rect" && b[0] === "rect")
    return Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > tol && Math.min(a[4], b[4]) - Math.max(a[2], b[2]) > tol;
  if (a[0] === "circle") [a, b] = [b, a];
  const [, x0, y0, x1, y1] = a;
  const [, cx, cy, r] = b;
  const nx = Math.min(Math.max(cx, x0), x1), ny = Math.min(Math.max(cy, y0), y1);
  return Math.hypot(cx - nx, cy - ny) < r - tol;
}

export function pointInShape(pt, sh, shrink = PAD_IN_BODY_SHRINK) {
  const [x, y] = pt;
  if (sh[0] === "orect") {
    const [s, t] = orectLocal(pt, sh);
    return Math.abs(s) <= sh[5] - shrink && Math.abs(t) <= sh[6] - shrink;
  }
  if (sh[0] === "circle") return Math.hypot(x - sh[1], y - sh[2]) <= sh[3] - shrink;
  return sh[1] + shrink <= x && x <= sh[3] - shrink && sh[2] + shrink <= y && y <= sh[4] - shrink;
}

function leadHits(lead, shape, pads) {
  if (pads.some((p) => segDist(p[0], p[1], ...lead) < LEAD_CLEAR)) return true;
  return shapesOverlap(leadShape(lead), shape);
}

/** leadA/leadB: lying lead lines, given when one of the parts is free (parts.py parts_conflict). */
export function partsConflict(shapeA, padsA, shapeB, padsB, leadA = null, leadB = null) {
  const kb = new Set(padsB.map(key));
  if (padsA.some((p) => kb.has(key(p)))) return true;
  if (shapesOverlap(shapeA, shapeB)) return true;
  if (padsA.some((p) => pointInShape(p, shapeB)) || padsB.some((p) => pointInShape(p, shapeA))) return true;
  if (leadA && leadHits(leadA, shapeB, padsB)) return true;
  if (leadB && leadHits(leadB, shapeA, padsA)) return true;
  return !!(leadA && leadB && shapesOverlap(leadShape(leadA), leadShape(leadB)));
}

/** Do two placed parts collide (geom() of each)? Leads count when one of them is free. */
export function geomsConflict(ga, gb) {
  const leads = ga.free || gb.free;
  return partsConflict(ga.shape, Object.values(ga.pads), gb.shape, Object.values(gb.pads),
    leads ? ga.lead : null, leads ? gb.lead : null);
}

export function shapeBounds(sh) {
  if (sh[0] === "orect") {
    const [, cx, cy, ux, uy, hl, hw] = sh;
    const ex = hl * Math.abs(ux) + hw * Math.abs(uy), ey = hl * Math.abs(uy) + hw * Math.abs(ux);
    return [cx - ex, cy - ey, cx + ex, cy + ey];
  }
  if (sh[0] === "circle") return [sh[1] - sh[3], sh[2] - sh[3], sh[1] + sh[3], sh[2] + sh[3]];
  return sh.slice(1);
}

// ------------------------------------------------------------------ conductors
export function corners(path) {
  let n = 0;
  for (let i = 0; i + 2 < path.length; i++) {
    const [a, b, c] = [path[i], path[i + 1], path[i + 2]];
    if (b[0] - a[0] !== c[0] - b[0] || b[1] - a[1] !== c[1] - b[1]) n++;
  }
  return n;
}

export function condLength(c) {
  if (c.kind === "jumper") {
    const [a, b] = c.path;
    const dx = a[0] - b[0], dy = a[1] - b[1];
    if (dx === 0 || dy === 0) return Math.abs(dx) + Math.abs(dy);
    return round2(Math.sqrt(dx * dx + dy * dy));   // straight length at any angle (layout.py)
  }
  return c.path.length - 1;
}

const round2 = (v) => Math.round(v * 100) / 100;

export const describe = (c) => c.path.map((h) => holeName(h[0], h[1])).join(" -> ");

/** Holes from a to b, straight (a and b share a row or a column). */
export function straight(a, b) {
  const out = [[a[0], a[1]]];
  const dx = Math.sign(b[0] - a[0]), dy = Math.sign(b[1] - a[1]);
  if (dx && dy) return null;
  let [x, y] = a;
  while (x !== b[0] || y !== b[1]) { x += dx; y += dy; out.push([x, y]); }
  return out;
}

/** Orthogonal path a -> b with at most one corner; xFirst: horizontal leg first. */
export function lPath(a, b, xFirst = true) {
  if (a[0] === b[0] || a[1] === b[1]) return straight(a, b);
  const mid = xFirst ? [b[0], a[1]] : [a[0], b[1]];
  return straight(a, mid).concat(straight(mid, b).slice(1));
}

// ------------------------------------------------------------------ union-find
export class UnionFind {
  constructor() { this.parent = new Map(); }
  find(a) {
    if (!this.parent.has(a)) this.parent.set(a, a);
    while (this.parent.get(a) !== a) {
      const g = this.parent.get(this.parent.get(a));
      this.parent.set(a, g);
      a = g;
    }
    return a;
  }
  union(a, b) {
    const ra = this.find(a), rb = this.find(b);
    if (ra !== rb) this.parent.set(ra, rb);
  }
}

// ------------------------------------------------------------------ the board state
/**
 * state = {width, height, parts: {ref: {ref, spec, x, y, rot}}, conductors: [{kind, path, net, pin}]}
 * nl = {components: {ref: {value, pins: [..]}}, nets: [{name, nodes: [[ref, pin]]}]}
 */
export function pinNet(nl) {
  const m = new Map();
  for (const n of nl.nets) for (const [r, p] of n.nodes) m.set(r + "\u0000" + p, n.name);
  return m;
}

/** (ref, netlist pin) -> hole, for placed parts only. Returns Map "ref\0pin" -> hole. */
export function pinHoles(state, nl) {
  const out = new Map();
  for (const [ref, comp] of Object.entries(nl.components)) {
    const pp = state.parts[ref];
    if (!pp) continue;
    const pads = geom(pp).pads;
    for (const pin of comp.pins) {
      const h = pads[padFor(pp.spec, pin)];
      if (h) out.set(ref + "\u0000" + pin, h);
    }
  }
  return out;
}

export function leadHoles(state) {
  const out = new Map();
  for (const [ref, pp] of Object.entries(state.parts))
    for (const [pad, h] of Object.entries(geom(pp).pads))
      if (!out.has(key(h))) out.set(key(h), [ref, pad]);
  return out;
}

/** Ref of a part whose body the straight top-side jumper a-b (any angle) passes over, or null.
 *  Allowed (a checker warning, not an error): the insulated wire has to go over that part. */
export function jumperOver(a, b, state) {
  const n = Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1])) * 4;
  const shapes = Object.entries(state.parts).map(([ref, pp]) => [ref, geom(pp).shape]);
  for (let i = 1; i < n; i++) {
    const t = i / n;
    const pt = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    for (const [ref, sh] of shapes) if (pointInShape(pt, sh, 0.05)) return ref;
  }
  return null;
}

const splitNode = (n) => n.split("\u0000");
const nodeLabel = (n) => splitNode(n).join(".");
const sortNodes = (arr) => [...arr].sort((a, b) => {
  const [ra, pa] = splitNode(a), [rb, pb] = splitNode(b);
  return ra < rb ? -1 : ra > rb ? 1 : pa < pb ? -1 : pa > pb ? 1 : 0;
});

/**
 * The checker: same rules and the same verdicts as perfboard/checker.py. Unplaced parts are
 * left out (their pins are reported as `unplaced`); Python checks the same layout against the
 * netlist reduced to the placed parts. Every item carries `holes` so the page can locate it.
 */
export function check(state, nl) {
  const res = { missing: [], shorts: [], rule_errors: [], warnings: [], unplaced: [] };
  const W = state.width, H = state.height;
  const onBoard = (h) => h[0] >= 0 && h[0] < W && h[1] >= 0 && h[1] < H;
  const err = (text, holes = [], extra = {}) => res.rule_errors.push({ text, holes, ...extra });
  for (const ref of Object.keys(nl.components)) if (!state.parts[ref]) res.unplaced.push(ref);

  // placement rules
  const leadOwner = new Map();
  const bodyCells = new Set();
  for (const [ref, pp] of Object.entries(state.parts)) {
    const g = geom(pp);
    for (const [pad, h] of Object.entries(g.pads)) {
      if (!onBoard(h)) err(`${ref} pad ${pad} at (${h[0]}, ${h[1]}) is off the board`, [h], { ref });
      if (leadOwner.has(key(h))) err(`two leads in hole ${holeName(...h)}: ${leadOwner.get(key(h))} and ${ref}.${pad}`, [h], { ref });
      leadOwner.set(key(h), `${ref}.${pad}`);
    }
    for (const c of g.cells) bodyCells.add(key(c));
    if (g.free) {
      const [lo, hi] = leadSpanRange(pp.spec);
      const d = spanMM(pp.to[0] - pp.x, pp.to[1] - pp.y);
      if (d < lo - 1e-9 || d > hi + 1e-9)
        err(`${ref}: its leads are ${d.toFixed(2)} mm apart, outside its lead span range ${lo.toFixed(2)}-${hi.toFixed(2)} mm`, [[pp.x, pp.y], pp.to], { ref });
    }
  }
  const refs = Object.keys(state.parts);
  for (let i = 0; i < refs.length; i++) {
    const ga = geom(state.parts[refs[i]]);
    for (const b of refs.slice(i + 1)) {
      const gb = geom(state.parts[b]);
      if (geomsConflict(ga, gb))
        err(`${refs[i]} and ${b} collide (bodies overlap or a lead goes through a body)`,
          [[state.parts[refs[i]].x, state.parts[refs[i]].y]], { ref: refs[i] });
    }
  }

  // conductor rules
  const ph = pinHoles(state, nl);
  const legsSeen = new Set();
  state.conductors.forEach((c, i) => {
    const tag = `${c.kind} #${i} (${describe(c)})`;
    const e = (t) => err(t, c.path, { cond: i });
    if (c.path.some((h) => !onBoard(h))) e(`${tag} leaves the board`);
    if (c.kind === "jumper") {
      if (c.path.length !== 2 || same(c.path[0], c.path[1])) { e(`${tag}: a jumper needs two distinct end holes`); return; }
      for (const h of c.path) {
        if (leadOwner.has(key(h))) e(`${tag}: end ${holeName(...h)} already holds lead ${leadOwner.get(key(h))}`);
        if (bodyCells.has(key(h))) e(`${tag}: end ${holeName(...h)} is under a part body`);
      }
      const over = jumperOver(c.path[0], c.path[1], state);
      if (over) res.warnings.push({ text: `${tag}: runs over a part body (${over}) on the top side`, holes: c.path, cond: i });
      return;
    }
    if (c.path.length < 2) { e(`${tag}: needs at least 2 holes`); return; }
    if (!c.path.slice(1).every((h, j) => adjacent(c.path[j], h))) e(`${tag}: steps must be between adjacent holes along the grid`);
    if (new Set(c.path.map(key)).size !== c.path.length) e(`${tag}: path revisits a hole`);
    if (c.kind === "bridge" && c.path.length !== 2) e(`${tag}: a solder bridge joins exactly two adjacent pads`);
    if (c.kind === "leg") {
      const pk = c.pin ? c.pin[0] + "\u0000" + c.pin[1] : null;
      if (!pk || !ph.has(pk)) { e(`${tag}: leg without a valid pin`); return; }
      const [ref, pin] = c.pin;
      const spec = state.parts[ref].spec;
      const reach = pinReach(spec, padFor(spec, pin));
      if (!same(c.path[0], ph.get(pk))) e(`${tag}: leg of ${ref}.${pin} must start at its own hole`);
      if (condLength(c) > reach) e(`${tag}: leg of ${ref}.${pin} is ${condLength(c)} long, reach is ${reach}`);
      if (corners(c.path) > 1) e(`${tag}: a bent leg can have at most one corner`);
      if (legsSeen.has(pk)) e(`${tag}: ${ref}.${pin} has more than one leg bend`);
      legsSeen.add(pk);
    }
  });

  // electrical connectivity
  const conn = connectivity(state, nl, ph);
  const { uf, groups, allPads } = conn;
  const pn = pinNet(nl);
  for (const net of nl.nets) {
    const nodes = net.nodes.map(([r, p]) => r + "\u0000" + p).filter((n) => ph.has(n));
    const roots = new Set(nodes.map((n) => uf.find(key(ph.get(n)))));
    if (roots.size > 1) {
      const pieces = [...roots].map((r) => "{" + sortNodes([...groups.get(r)].filter((n) => pn.get(n) === net.name)).map(nodeLabel).join(", ") + "}");
      res.missing.push({ text: `net ${net.name} is split into ${roots.size} pieces: ${pieces.join(" ")}`, net: net.name,
        holes: nodes.map((n) => ph.get(n)) });
    }
  }
  for (const [, nodes] of groups) {
    const nets = [...new Set([...nodes].map((n) => pn.get(n) ?? `<unconnected ${nodeLabel(n)}>`))].sort();
    if (nets.length > 1)
      res.shorts.push({ text: "nets " + nets.join(" + ") + " are connected via " + sortNodes([...nodes]).map(nodeLabel).join(", "),
        nets, holes: [...nodes].map((n) => allPads.get(n)) });
  }
  const pinRoots = new Set([...allPads.values()].map((h) => uf.find(key(h))));
  state.conductors.forEach((c, i) => {
    if (!pinRoots.has(uf.find(key(c.path[0]))))
      res.warnings.push({ text: `${c.kind} #${i} (${describe(c)}) is not connected to any pin`, holes: c.path, cond: i });
  });
  res.ok = !(res.missing.length || res.shorts.length || res.rule_errors.length);
  res.complete = res.ok && !res.unplaced.length;
  return res;
}

/** Union-find over holes + the pads in each group. allPads: node -> hole, including the pads
 *  that no netlist pin maps to (as "ref\0pad<n>"), exactly like the Python checker. */
export function connectivity(state, nl, ph = pinHoles(state, nl), extra = null) {
  const uf = new UnionFind();
  for (const c of state.conductors.concat(extra ? [extra] : []))
    for (let i = 0; i + 1 < c.path.length; i++) uf.union(key(c.path[i]), key(c.path[i + 1]));
  const allPads = new Map(ph);
  const used = new Set([...ph.values()].map(key));
  for (const [ref, pp] of Object.entries(state.parts))
    for (const [pad, h] of Object.entries(geom(pp).pads))
      if (!used.has(key(h))) allPads.set(ref + "\u0000pad" + pad, h);
  const groups = new Map();
  for (const [node, h] of allPads) {
    const r = uf.find(key(h));
    if (!groups.has(r)) groups.set(r, new Set());
    groups.get(r).add(node);
  }
  return { uf, groups, allPads };
}

// ------------------------------------------------------------------ editor rules
/** The placed part with pad 1 at p1 and pad 2 at p2. Axis-aligned with one of the part's own
 *  spans: an ordinary part (span + rotation, as the planner writes it); otherwise a free one. */
export function twoLeadPart(ref, spec, p1, p2) {
  const dx = p2[0] - p1[0], dy = p2[1] - p1[1];
  if (dx === 0 || dy === 0) {
    const d = Math.abs(dx + dy);
    const straight = spec.package === "axial" ? spanChoices(spec) : [spec.span];
    if (d && straight.includes(d)) {
      const rot = dx > 0 ? 0 : dy > 0 ? 1 : dx < 0 ? 2 : 3;
      return { ref, spec: { ...spec, span: d }, x: p1[0], y: p1[1], rot };
    }
  }
  return { ref, spec, x: p1[0], y: p1[1], rot: 0, to: [p2[0], p2[1]] };
}

/** A free part (pp.to set): null, or why its two holes don't suit it (span range, kind). */
export function spanProblem(pp) {
  if (!pp.to) return null;
  if (!canAngle(pp.spec)) return `${pp.ref} can't be placed at an angle (only two-lead axial/radial parts)`;
  if (same(pp.to, [pp.x, pp.y])) return "both leads can't go in the same hole";
  const [lo, hi] = leadSpanRange(pp.spec);
  const d = spanMM(pp.to[0] - pp.x, pp.to[1] - pp.y);
  if (d > hi + 1e-9) return `too long: the leads of ${pp.ref} stretch to ${hi.toFixed(1)} mm, this is ${d.toFixed(1)} mm`;
  if (d < lo - 1e-9) return `too short: ${pp.ref} needs at least ${lo.toFixed(1)} mm between its holes, this is ${d.toFixed(1)} mm`;
  return null;
}

/** Can this part go at (x, y, rot) (or between (x, y) and pp.to)? Returns null or the reason it can't. */
export function placementProblem(state, pp) {
  const sp = spanProblem(pp);
  if (sp) return sp;
  const g = geom(pp);
  const offs = Object.entries(g.pads).filter(([, h]) => h[0] < 0 || h[1] < 0 || h[0] >= state.width || h[1] >= state.height);
  if (offs.length) return `${pp.ref} would have a lead off the board (pad ${offs[0][0]})`;
  for (const [ref, other] of Object.entries(state.parts)) {
    if (ref === pp.ref) continue;
    const go = geom(other);
    if (geomsConflict(g, go))
      return `${pp.ref} would collide with ${ref} (` + (g.free || go.free
        ? "bodies overlap, a lead goes through a body, or a lying lead passes over a lead or a body)"
        : "bodies overlap or a lead goes through a body)");
  }
  const leads = new Set(Object.values(g.pads).map(key));
  const cells = new Set(g.cells.map(key));
  for (const c of state.conductors) {
    if (c.kind !== "jumper") continue;
    // a jumper only needs its two end holes; one flying over the new body is just a warning
    for (const h of c.path) {
      if (leads.has(key(h))) return `hole ${holeName(...h)} holds a jumper end`;
      if (cells.has(key(h))) return `the body would sit on the jumper end at ${holeName(...h)}`;
    }
  }
  return null;
}

/** Net label of each electrical group: Map root -> {nets: [...], nodes: Set}. */
function groupNets(conn, pn) {
  const out = new Map();
  for (const [root, nodes] of conn.groups) {
    const nets = [...new Set([...nodes].map((n) => pn.get(n) ?? `<unconnected ${nodeLabel(n)}>`))].sort();
    out.set(root, nets);
  }
  return out;
}

/**
 * Can conductor `c` be added? Returns null or a human-readable reason (the same rules the
 * checker applies, plus: no new short, one leg per pin). A jumper is a straight insulated
 * wire between any two holes (any angle): only its ends matter, it may fly over holes, pads,
 * leads and conductors; over a part body it is allowed (see jumperOver: a warning).
 */
export function conductorProblem(state, nl, c) {
  const W = state.width, H = state.height;
  const off = c.path.find((h) => h[0] < 0 || h[1] < 0 || h[0] >= W || h[1] >= H);
  if (off) return `hole ${off} is off the board`;
  const leads = leadHoles(state);
  if (c.kind === "jumper") {
    const [a, b] = c.path;
    if (c.path.length !== 2 || same(a, b)) return "a jumper needs two different holes";
    const why = jumperEndProblem(state, leads, a) || jumperEndProblem(state, leads, b);
    if (why) return why;
  } else {
    if (c.path.length < 2) return "needs at least 2 holes";
    for (let i = 0; i + 1 < c.path.length; i++)
      if (!adjacent(c.path[i], c.path[i + 1])) return "steps must go between neighbouring holes along the grid";
    if (new Set(c.path.map(key)).size !== c.path.length) return "the path goes back over itself";
    if (c.kind === "bridge" && c.path.length !== 2) return "a solder bridge joins exactly two neighbouring pads";
    if (c.kind === "leg") {
      const ph = pinHoles(state, nl);
      const pk = c.pin ? c.pin[0] + "\u0000" + c.pin[1] : null;
      if (!pk || !ph.has(pk)) return "a leg starts at a component pin";
      const [ref, pin] = c.pin;
      const spec = state.parts[ref].spec;
      const reach = pinReach(spec, padFor(spec, pin));
      if (!same(c.path[0], ph.get(pk))) return `the leg of ${ref}.${pin} must start at its own hole`;
      if (reach === 0) return `${ref}.${pin} can't be bent (reach 0: ${spec.package === "dip" ? "IC pin" : "too short or stiff"})`;
      if (condLength(c) > reach) return `too long: the leg of ${ref}.${pin} reaches ${reach} hole${reach > 1 ? "s" : ""}, this is ${condLength(c)}`;
      if (corners(c.path) > 1) return "a bent leg has at most one corner";
      if (state.conductors.some((d) => d.kind === "leg" && d.pin && d.pin[0] === ref && d.pin[1] === pin))
        return `${ref}.${pin} is already bent`;
    }
  }
  // electrical: no new short
  const ph = pinHoles(state, nl);
  const pn = pinNet(nl);
  const before = connectivity(state, nl, ph);
  const after = connectivity(state, nl, ph, c);
  const beforeNets = groupNets(before, pn);
  const root = after.uf.find(key(c.path[0]));
  const nodes = after.groups.get(root);
  if (nodes) {
    const nets = [...new Set([...nodes].map((n) => pn.get(n) ?? `<unconnected ${nodeLabel(n)}>`))].sort();
    if (nets.length > 1) {
      // a short that already exists is only refused if this adds another net to it
      const already = [...beforeNets.values()].some((ns) => nets.every((n) => ns.includes(n)));
      if (!already) {
        const ex = (net) => sortNodes([...nodes].filter((n) => (pn.get(n) ?? `<unconnected ${nodeLabel(n)}>`) === net))[0];
        return `short: this would connect ${nets.map((n) => `${n} (${nodeLabel(ex(n))})`).join(" and ")}`;
      }
    }
  }
  return null;
}

/** The net a hole belongs to electrically right now ("" if none, or "?" if shorted). */
export function holeNets(state, nl) {
  const ph = pinHoles(state, nl);
  const pn = pinNet(nl);
  const conn = connectivity(state, nl, ph);
  const gn = groupNets(conn, pn);
  const out = new Map();
  const visit = (h) => {
    const k = key(h);
    if (out.has(k)) return;
    const nets = gn.get(conn.uf.find(k));
    out.set(k, nets ? (nets.length === 1 ? nets[0] : "?") : "");
  };
  for (const h of conn.allPads.values()) visit(h);
  for (const c of state.conductors) for (const h of c.path) visit(h);
  return { nets: out, conn, ph, pn };
}

// ------------------------------------------------------------------ ratsnest
/**
 * Per net with >= 2 placed pins: a minimum spanning tree over the pins (Kruskal, pins already
 * joined electrically cost 0, so they're linked first). Edges inside one electrical group are
 * `done`; the others are the connections still to make (exactly groups - 1 per net).
 */
export function ratsnest(state, nl) {
  const ph = pinHoles(state, nl);
  const conn = connectivity(state, nl, ph);
  const lines = [];
  let total = 0, done = 0;
  for (const net of nl.nets) {
    const nodes = net.nodes.map(([r, p]) => r + "\u0000" + p).filter((n) => ph.has(n));
    // pins on the same hole can't happen (two leads in a hole is a rule error), but be safe
    const all = net.nodes.length;
    total += Math.max(0, all - 1);
    if (nodes.length < 2) continue;
    const root = (n) => conn.uf.find(key(ph.get(n)));
    const edges = [];
    for (let i = 0; i < nodes.length; i++)
      for (let j = i + 1; j < nodes.length; j++) {
        const a = ph.get(nodes[i]), b = ph.get(nodes[j]);
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        const joined = root(nodes[i]) === root(nodes[j]);
        edges.push({ i, j, w: joined ? 0 : d, d, joined });
      }
    edges.sort((p, q) => p.w - q.w || p.d - q.d || p.i - q.i || p.j - q.j);
    const uf = new UnionFind();
    for (const e of edges) {
      if (uf.find(e.i) === uf.find(e.j)) continue;
      uf.union(e.i, e.j);
      if (e.joined) done++;
      lines.push({ net: net.name, a: ph.get(nodes[e.i]), b: ph.get(nodes[e.j]),
        from: nodeLabel(nodes[e.i]), to: nodeLabel(nodes[e.j]), done: e.joined });
    }
  }
  return { lines, total, done };
}

// ------------------------------------------------------------------ targets (smart help)
/** Every legal bent-leg path for a pin: Map holeKey -> path (straight preferred, then the
 *  first legal of the two L shapes). */
export function legTargets(state, nl, ref, pin) {
  const pp = state.parts[ref];
  const start = geom(pp).pads[padFor(pp.spec, pin)];
  const reach = pinReach(pp.spec, padFor(pp.spec, pin));
  const out = new Map();
  for (let dx = -reach; dx <= reach; dx++)
    for (let dy = -reach; dy <= reach; dy++) {
      if ((!dx && !dy) || Math.abs(dx) + Math.abs(dy) > reach) continue;
      const t = [start[0] + dx, start[1] + dy];
      for (const xFirst of [true, false]) {
        const path = lPath(start, t, xFirst);
        const c = { kind: "leg", path, pin: [ref, pin] };
        if (!conductorProblem(state, nl, c)) { out.set(key(t), path); break; }
      }
    }
  return out;
}

export function bridgeTargets(state, nl, a) {
  const out = new Map();
  for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    const b = [a[0] + dx, a[1] + dy];
    const c = { kind: "bridge", path: [a, b] };
    if (!conductorProblem(state, nl, c)) out.set(key(b), c.path);
  }
  return out;
}

/** Why hole h can't take a jumper end (a lead in it, or under a body), or null. */
export function jumperEndProblem(state, leads, h) {
  if (leads.has(key(h))) return `jumper end ${holeName(...h)} already holds the lead ${leads.get(key(h)).join(".")}`;
  for (const [ref, pp] of Object.entries(state.parts))
    if (geom(pp).cells.some((x) => same(x, h))) return `jumper end ${holeName(...h)} is under the body of ${ref}`;
  return null;
}

/** Every hole a jumper from a can end at (any angle): Map holeKey -> [a, b]. The same verdicts
 *  as conductorProblem (valid ends, no new short), computed with one connectivity pass. */
export function jumperTargets(state, nl, a) {
  const out = new Map();
  const leads = leadHoles(state);
  if (jumperEndProblem(state, leads, a)) return out;
  const cells = new Set();
  for (const pp of Object.values(state.parts)) for (const c of geom(pp).cells) cells.add(key(c));
  const ph = pinHoles(state, nl);
  const pn = pinNet(nl);
  const conn = connectivity(state, nl, ph);
  const gn = groupNets(conn, pn);
  const existing = [...gn.values()];
  const netsAt = (h) => gn.get(conn.uf.find(key(h))) || [];
  const na = netsAt(a);
  for (let y = 0; y < state.height; y++)
    for (let x = 0; x < state.width; x++) {
      const b = [x, y], k = key(b);
      if (same(a, b) || leads.has(k) || cells.has(k)) continue;
      const nets = [...new Set(na.concat(netsAt(b)))];
      if (nets.length > 1 && !existing.some((ns) => nets.every((n) => ns.includes(n)))) continue;
      out.set(k, [a, b]);
    }
  return out;
}

// ------------------------------------------------------------------ layout JSON
export function stats(state) {
  const by = (k) => state.conductors.filter((c) => c.kind === k);
  return {
    board: `${state.width} x ${state.height} holes (${(state.width * 2.54).toFixed(1)} x ${(state.height * 2.54).toFixed(1)} mm)`,
    width: state.width, height: state.height,
    leg_bends: by("leg").length, solder_bridges: by("bridge").length,
    bare_wires: by("wire").length, bare_wire_length: by("wire").reduce((s, c) => s + condLength(c), 0),
    jumpers: by("jumper").length, jumper_length: by("jumper").reduce((s, c) => s + condLength(c), 0),
  };
}

/** The planner's layout.json format (+ an "editor" block the planner ignores). */
export function toLayoutJSON(state, nl) {
  const hn = holeNets(state, nl);
  return {
    width: state.width, height: state.height,
    parts: Object.values(state.parts).map((pp) => ({
      ref: pp.ref, x: pp.x, y: pp.y, rot: pp.rot * 90,
      ...(pp.to ? { to: [pp.to[0], pp.to[1]] } : {}),
      pads: Object.fromEntries(Object.entries(geom(pp).pads).map(([k, h]) => [k, holeName(...h)])),
      spec: pp.spec,
    })),
    conductors: state.conductors.map((c) => {
      const n = hn.nets.get(key(c.path[0])) || "";
      return { kind: c.kind, net: n === "?" ? "" : n, pin: c.pin ? [...c.pin] : null,
        path: c.path.map((h) => [h[0], h[1]]), holes: c.path.map((h) => holeName(...h)) };
    }),
    unrouted: [],
    stats: stats(state),
    editor: { version: 1, unplaced: Object.keys(nl.components).filter((r) => !state.parts[r]) },
  };
}

/** Load a layout.json (planner's or editor's). Specs from the file win (they carry the span
 *  the planner chose); missing ones come from `specs`. Unknown refs are refused. */
export function fromLayoutJSON(d, nl, specs = {}) {
  if (!d || typeof d !== "object" || !Number.isInteger(d.width) || !Number.isInteger(d.height))
    throw new Error("not a layout file (width/height missing)");
  if (d.width < 1 || d.height < 1 || d.width > 200 || d.height > 200) throw new Error("board size out of range");
  const parts = {};
  for (const p of d.parts || []) {
    if (!nl.components[p.ref]) throw new Error(`part ${p.ref} is not in this netlist`);
    const spec = p.spec || specs[p.ref];
    if (!spec) throw new Error(`no physical data for ${p.ref}`);
    const pp = { ref: p.ref, spec: { ...spec }, x: p.x, y: p.y, rot: (((p.rot / 90) % 4) + 4) % 4 };
    if (p.to != null) {
      if (!Array.isArray(p.to) || p.to.length !== 2 || !p.to.every(Number.isInteger)) throw new Error(`${p.ref}: bad "to" hole`);
      if (!canAngle(pp.spec)) throw new Error(`${p.ref}: only two-lead axial/radial parts can have their leads in any two holes`);
      if (p.to[0] === p.x && p.to[1] === p.y) throw new Error(`${p.ref}: both leads in the same hole`);
      pp.to = [p.to[0], p.to[1]];
    }
    parts[p.ref] = pp;
  }
  const conductors = (d.conductors || []).map((c) => {
    if (!["leg", "bridge", "wire", "jumper"].includes(c.kind)) throw new Error(`unknown conductor kind ${c.kind}`);
    return { kind: c.kind, path: c.path.map((h) => [h[0], h[1]]), net: c.net || "", pin: c.pin ? [String(c.pin[0]), String(c.pin[1])] : null };
  });
  return { width: d.width, height: d.height, parts, conductors };
}

export function cloneState(s) {
  return {
    width: s.width, height: s.height,
    parts: Object.fromEntries(Object.entries(s.parts).map(([r, p]) => [r, { ref: p.ref, spec: p.spec, x: p.x, y: p.y, rot: p.rot, ...(p.to ? { to: [...p.to] } : {}) }])),
    conductors: s.conductors.map((c) => ({ kind: c.kind, path: c.path.map((h) => [h[0], h[1]]), net: c.net, pin: c.pin ? [...c.pin] : null })),
  };
}
