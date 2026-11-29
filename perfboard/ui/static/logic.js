// Pure helpers for the UI (no DOM): parsing/formatting table cells, diffing edits,
// describing jobs and results. Tested with node in tests/test_ui_js.py.

// Fields of a parts-file entry the table edits (same names as the parts file).
export const EDITABLE = ["kind", "package", "pins", "span", "span_options", "row_spacing",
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
  return notes;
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
