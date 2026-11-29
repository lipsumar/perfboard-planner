// Pure helpers for the UI (no DOM): parsing/formatting table cells, diffing edits,
// describing jobs and results. Tested with node in tests/test_ui_js.py.

// Fields of a parts-file entry the table edits (same names as the parts file).
export const EDITABLE = ["kind", "package", "pins", "span", "span_options", "lead_span_mm", "row_spacing",
  "body_mm", "reach", "reach_per_pin", "height", "polarized", "pin_labels", "pin_map",
  "custom_pins", "notes", "confirmed", "confidence"];

// "1=3, 2=1" -> {"1": 3, "2": 1} (numbers when numeric = true). Throws on bad syntax.
export function parseDict(text, numeric = false) {
  const out = {};
  const t = String(text ?? "").trim();
  if (!t) return out;
  for (const item of t.split(/[,;]/)) {
    const s = item.trim();
    if (!s) continue;
    const m = s.match(/^([A-Za-z0-9_+~-]+)\s*(?:=|:|->|→)\s*([A-Za-z0-9_+~-]+)$/);
    if (!m) throw new Error(`"${s}": write pin=value, for example 1=3`);
    let v = m[2];
    if (numeric) {
      if (!/^\d+$/.test(v)) throw new Error(`"${s}": the value must be a whole number`);
      v = Number(v);
    }
    out[m[1]] = v;
  }
  return out;
}

export function formatDict(d) {
  return Object.entries(d || {}).map(([k, v]) => `${k}=${v}`).join(", ");
}

// "4, 3, 1" -> [4, 3, 1]
export function parseIntList(text) {
  const t = String(text ?? "").trim();
  if (!t) return [];
  return t.split(/[\s,;]+/).filter(Boolean).map((s) => {
    if (!/^\d+$/.test(s) || Number(s) < 1) throw new Error(`"${s}": use whole numbers ≥ 1`);
    return Number(s);
  });
}

export function parseWhole(text, min = 0) {
  const s = String(text ?? "").trim();
  if (!/^\d+$/.test(s) || Number(s) < min) throw new Error(`"${s}": a whole number ≥ ${min}`);
  return Number(s);
}

const MM = 2.54;
// Human label for span options: [4, 3, 1] -> "flat 10.16 mm, flat 7.62 mm, upright"
export function spanOptionsLabel(opts) {
  if (!opts || !opts.length) return "fixed span";
  return opts.map((s) => (s === 1 ? "upright" : `flat ${(s * MM).toFixed(2)} mm`)).join(", ");
}

function same(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

// Only the fields that differ from the loaded entry; null when nothing changed.
export function diffEntry(original, edited) {
  const out = {};
  for (const k of EDITABLE) {
    if (k in edited && !same(edited[k], original[k])) out[k] = edited[k];
  }
  return Object.keys(out).length ? { ref: original.ref, ...out } : null;
}

// "20x30", "20 x 30", "50.8x76.2" (mm only) -> [a, b] or throws.
export function parseSize(text, mm = false) {
  const m = String(text ?? "").match(/^\s*(\d+(?:\.\d+)?)\s*[xX×*,]\s*(\d+(?:\.\d+)?)\s*$/);
  if (!m) throw new Error(`expected COLUMNSxROWS such as 20x30, got "${text}"`);
  let a = Number(m[1]), b = Number(m[2]);
  if (mm) {
    a = Math.floor(a / MM + 1e-9);
    b = Math.floor(b / MM + 1e-9);
  } else if (!Number.isInteger(a) || !Number.isInteger(b)) {
    throw new Error("hole counts must be whole numbers");
  }
  if (a < 1 || b < 1) throw new Error("that board is too small");
  return [a, b];
}

// Options object for the API from raw form values (strings / booleans).
export function buildOptions(f) {
  const opts = {
    seeds: parseWhole(f.seeds, 1),
    effort: parseWhole(f.effort, 1),
    time_limit: null,
    no_bus: !!f.no_bus,
    no_rotate: !!f.no_rotate,
    allow_oversize: !!f.allow_oversize,
    allow_unrouted: !!f.allow_unrouted,
    title: String(f.title ?? "").trim(),
    inference: f.inference || "auto",
    max_size: "",
    max_size_mm: "",
  };
  const tl = String(f.time_limit ?? "").trim();
  if (tl) {
    const v = Number(tl);
    if (!(v >= 1 && v <= 3600)) throw new Error("time limit: between 1 and 3600 seconds, or empty");
    opts.time_limit = v;
  }
  const size = String(f.max_size ?? "").trim();
  if (size) {
    parseSize(size, f.size_unit === "mm");
    opts[f.size_unit === "mm" ? "max_size_mm" : "max_size"] = size;
  }
  return opts;
}

// What the size limit means, for the hint under the field.
export function sizeHint(text, unit, noRotate) {
  if (!String(text ?? "").trim()) return "no limit: the board is as large as the best layout needs";
  try {
    const [a, b] = parseSize(text, unit === "mm");
    const turned = !noRotate && a !== b ? ` (or ${b} × ${a} turned)` : "";
    const mm = `${(a * MM).toFixed(1)} × ${(b * MM).toFixed(1)} mm`;
    return `at most ${a} × ${b} holes${turned}, ${mm}`;
  } catch (e) {
    return "⚠ " + e.message;
  }
}

export const JOB_TEXT = {
  running: ["run", "Running…"],
  done: ["ok", "Done: the layout passed the connectivity check."],
  failed: ["bad", "The layout was written, but it FAILED the connectivity check."],
  oversize: ["bad", "No layout fits the maximum board size (exit code 3)."],
  constraints: ["bad", "The placement constraints can't be met (exit code 4)."],
  cancelled: ["warn", "Cancelled."],
  error: ["bad", "The layout stopped with an error."],
};

export function describeJob(job) {
  const [cls, text] = JOB_TEXT[job.state] || ["bad", job.state];
  return { cls, text, detail: job.message || "" };
}

export function formatSeconds(s) {
  if (s == null) return "";
  s = Number(s);
  return s < 60 ? `${s.toFixed(1)} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`;
}

// Stat cards for a result: [value, label] pairs.
export function statCards(result) {
  const st = result.stats, r = result.report || {};
  const cards = [
    [`${st.width} × ${st.height}`, `holes (${result.board_mm[0]} × ${result.board_mm[1]} mm)`],
    [String(result.parts.length), "parts"],
    [String(st.leg_bends), "leg bends"],
    [String(st.solder_bridges), "solder bridges"],
    [String(st.bare_wires), `bare wires (${st.bare_wire_length} holes, ${(st.bare_wire_length * MM).toFixed(1)} mm)`],
    [String(st.jumpers), "insulated jumpers"],
  ];
  if (r.seconds != null) cards.push([formatSeconds(r.seconds), `runtime (${r.tried} layouts tried)`]);
  return cards;
}

// Extra notes about a result: fit to the size limit, rotation, bus rail.
export function resultNotes(result) {
  const r = result.report || {};
  const notes = [];
  if (r.max_size) {
    const [a, b] = r.max_size;
    if (r.fits) notes.push(["ok", `Fits the ${a}×${b} limit${r.rotated ? " (turned by 90°)" : " (as given)"}.`]);
    else notes.push(["bad", `Does NOT fit the ${a}×${b} limit: ${r.reason}. Written anyway because “allow oversize” is on.`]);
  }
  if (r.bus) notes.push(["info", `A ${r.bus[0]} rail runs along the ${r.bus[1]} edge.`]);
  const c = r.constraints;
  if (c && c.items) {
    const missed = c.items.filter((i) => !i.ok);
    notes.push([missed.length ? (c.hard_ok ? "warn" : "bad") : "ok",
      `Placement ${(c.summary || "constraints").replace(/^constraints: /, "constraints: ")}` +
      (missed.length ? ` Not met: ${missed.map((i) => `${i.ref} ${i.kind} (${i.detail})`).join("; ")}.` : "")]);
  }
  return notes;
}

// ------------------------------------------------------------------ placement constraints
// Coordinates are board holes, 0-based, seen from the top: column 0 = left edge, row 0 = top.
export const ROTATIONS = [0, 90, 180, 270];
export const EDGES = ["left", "right", "top", "bottom"];

// (4, 3) -> "E4", like the build guide.
export function holeName(x, y) {
  let col = "", n = x + 1;
  while (n > 0) { const r = (n - 1) % 26; col = String.fromCharCode(65 + r) + col; n = Math.floor((n - 1) / 26); }
  return `${col}${y + 1}`;
}

function shiftShape(b, x, y) {
  return b[0] === "circle" ? ["circle", b[1] + x, b[2] + y, b[3]] : ["rect", b[1] + x, b[2] + y, b[3] + x, b[4] + y];
}

// A part's footprint (server geometry: per rotation, pads relative to pad 1) placed with
// pad 1 at (x, y): {pads: [[name, x, y]...], body: shape}.
export function placeGeom(geom, x, y, rot) {
  const g = geom[((rot || 0) / 90) % 4];
  return { pads: g.pads.map(([k, dx, dy]) => [k, x + dx, y + dy]), body: shiftShape(g.body, x, y) };
}

// Hole-rounded extent [x0, y0, x1, y1] of a placed footprint (pads and body).
export function placedExtent(p) {
  const b = p.body;
  const [bx0, by0, bx1, by1] = b[0] === "circle" ? [b[1] - b[3], b[2] - b[3], b[1] + b[3], b[2] + b[3]] : b.slice(1);
  const xs = p.pads.map((q) => q[1]), ys = p.pads.map((q) => q[2]);
  return [Math.floor(Math.min(bx0, ...xs) + 0.5), Math.floor(Math.min(by0, ...ys) + 0.5),
    Math.ceil(Math.max(bx1, ...xs) - 0.5), Math.ceil(Math.max(by1, ...ys) - 0.5)];
}

export function isLocked(c) { return !!(c && Array.isArray(c.at)); }

// One-line summary of a constraint entry.
export function describeConstraint(c) {
  if (!c) return "free";
  const bits = [];
  if (isLocked(c)) bits.push(`locked at ${holeName(c.at[0], c.at[1])} (${c.at[0]}, ${c.at[1]}), ${c.rot || 0}°`);
  else if (c.rot != null) bits.push(`rotation ${c.rot}°`);
  if (c.span != null) bits.push(c.span === 1 ? "upright" : `span ${c.span}`);
  if (c.mount) bits.push(c.mount);
  if (c.edge) bits.push(`${c.edge} edge${(c.within ?? 1) === 0 ? "" : ` ≤ ${c.within ?? 1}`}`);
  if (c.region) bits.push(`in ${holeName(c.region[0], c.region[1])}–${holeName(c.region[2], c.region[3])}`);
  if (c.near) bits.push(`near ${c.near} ≤ ${c.distance ?? 3}`);
  return bits.join(" · ") || "free";
}

// "0,0, 5,4" -> [0, 0, 5, 4]; "" -> null.
export function parseRegion(text) {
  const t = String(text ?? "").trim();
  if (!t) return null;
  const v = t.split(/[\s,;]+/).filter(Boolean);
  if (v.length !== 4 || v.some((s) => !/^\d+$/.test(s))) throw new Error("region: four whole numbers col0, row0, col1, row1");
  const [x0, y0, x1, y1] = v.map(Number);
  if (x1 < x0 || y1 < y0) throw new Error("region: the second corner must be right of and below the first");
  return [x0, y0, x1, y1];
}

export function formatRegion(r) { return r ? r.join(", ") : ""; }

// Constraint entry from the form's raw values; {} = no constraint. Throws on bad input.
export function constraintFromForm(f) {
  const c = {};
  const whole = (v, what, min = 0) => {
    const s = String(v ?? "").trim();
    if (!/^\d+$/.test(s) || Number(s) < min) throw new Error(`${what}: a whole number ≥ ${min}`);
    return Number(s);
  };
  if (f.locked) {
    c.at = [whole(f.col, "column"), whole(f.row, "row")];
    c.rot = f.rot === "" || f.rot == null ? 0 : Number(f.rot);
  } else if (f.rot !== "" && f.rot != null) c.rot = Number(f.rot);
  if (String(f.span ?? "").trim()) c.span = whole(f.span, "span", 1);
  if (f.mount) c.mount = f.mount;
  if (f.edge) { c.edge = f.edge; c.within = String(f.within ?? "").trim() ? whole(f.within, "within") : 1; }
  const rg = parseRegion(f.region);
  if (rg) c.region = rg;
  if (f.near) { c.near = f.near; c.distance = String(f.distance ?? "").trim() ? whole(f.distance, "distance", 1) : 3; }
  if (String(f.note ?? "").trim()) c.note = String(f.note).trim().slice(0, 200);
  return c;
}

export function formFromConstraint(c) {
  c = c || {};
  return {
    locked: isLocked(c), col: isLocked(c) ? String(c.at[0]) : "", row: isLocked(c) ? String(c.at[1]) : "",
    rot: c.rot != null ? String(c.rot) : "", span: c.span != null ? String(c.span) : "", mount: c.mount || "",
    edge: c.edge || "", within: c.edge ? String(c.within ?? 1) : "", region: formatRegion(c.region),
    near: c.near || "", distance: c.near ? String(c.distance ?? 3) : "", note: c.note || "",
  };
}

// Lock a part where the last result put it (and its lead span, so the footprint matches).
export function pinFromResult(existing, resultPart, part) {
  const c = { ...(existing || {}), at: [resultPart.x, resultPart.y], rot: resultPart.rot };
  if (part && part.axial && part.span_choices.length > 1 && !c.mount) c.span = resultPart.span;
  return c;
}

// Constraint entries without empty ones, for saving / comparing.
export function cleanConstraints(cons) {
  const out = {};
  for (const [ref, c] of Object.entries(cons || {})) if (c && Object.keys(c).length) out[ref] = c;
  return out;
}

export function sameConstraints(a, b) {
  const norm = (o) => JSON.stringify(Object.keys(o).sort().map((k) => [k, Object.keys(o[k]).sort().map((q) => [q, o[k][q]])]));
  return norm(cleanConstraints(a)) === norm(cleanConstraints(b));
}

export function clampStep(n, total) {
  return Math.min(Math.max(1, n), Math.max(1, total));
}

// Download names shown for the output files.
export const FILE_LABELS = {
  "index.html": "Full page (HTML)", "top.svg": "Top view (SVG)", "bottom.svg": "Bottom view (SVG)",
  "build_guide.md": "Build guide (Markdown)", "layout.json": "Layout (JSON)",
  "report.json": "Run report (JSON)", "log.txt": "Run log",
};
