// perfboard planner UI. Talks only to the JSON API (/api/...); all logic lives on the server.
import * as L from "./logic.js";

const $ = (id) => document.getElementById(id);
const S = {               // UI state
  info: null,
  project: null,          // project summary
  parts: [],              // rows as loaded from the server
  edits: {},              // ref -> edited copy of the row (only rows touched)
  job: null,              // current/last job
  result: null,
  step: 1,
  place: null,            // placement tab: {data, cons, sel, armed}
};

// Tabs are a registry: one entry here plus a <section id="tab-...">.
const TABS = [
  { id: "load", ready: () => true, enter: renderProjects },
  { id: "parts", ready: () => !!S.project, enter: loadParts },
  { id: "place", ready: () => !!S.project, enter: loadPlacement },
  { id: "run", ready: () => !!S.project, enter: showOptions },
  { id: "result", ready: () => !!S.project, enter: loadResult },
];

// ------------------------------------------------------------------ helpers
async function api(method, path, body) {
  const opt = { method, headers: {} };
  if (method !== "GET" && body === undefined) body = {};   // the server takes JSON writes only
  if (body !== undefined) {
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(body);
  }
  const r = await fetch("/api/" + path, opt);
  let data = null;
  try { data = await r.json(); } catch { data = null; }
  if (!r.ok) throw new Error((data && data.error) || `${r.status} ${r.statusText}`);
  return data;
}

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "text") e.textContent = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c != null) e.append(c instanceof Node ? c : String(c));
  return e;
}

let toastTimer;
function toast(msg, cls = "") {
  const t = $("toast");
  t.textContent = msg;
  t.className = "toast " + cls;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), cls === "bad" ? 9000 : 3500);
}

async function guarded(fn, button) {
  if (button) button.disabled = true;
  try { return await fn(); }
  catch (e) { toast(e.message, "bad"); }
  finally { if (button) button.disabled = false; }
}

const pq = () => encodeURIComponent(S.project.id);
const jobq = () => (S.result ? `job=${encodeURIComponent(S.result.job)}` : "");

// ------------------------------------------------------------------ tabs
function renderTabs(active) {
  const nav = $("tabs");
  nav.replaceChildren();
  for (const t of TABS) {
    const sec = $("tab-" + t.id);
    nav.append(el("button", {
      type: "button", class: t.id === active ? "active" : "", disabled: !t.ready(),
      text: sec.dataset.title, onclick: () => go(t.id),
    }));
  }
}

async function go(id) {
  if (S.active === "parts" && id !== "parts" && Object.keys(S.edits).length &&
      !confirm("You have unsaved part edits. Leave them unsaved?")) return;
  if (S.active === "parts" && id !== "parts") S.edits = {};
  if (S.active === "place" && id !== "place" && placeDirty() &&
      !confirm("You have unsaved placement constraints. Leave them unsaved?")) return;
  S.active = id;
  for (const t of TABS) $("tab-" + t.id).hidden = t.id !== id;
  renderTabs(id);
  if (S.project) history.replaceState(null, "", `#p=${S.project.id}&t=${id}`);
  const t = TABS.find((x) => x.id === id);
  if (t.enter) await guarded(t.enter);
}

// ------------------------------------------------------------------ 1. netlist
function renderInfo() {
  const c = S.info.claude;
  $("claude-chip").textContent = c.usable ? "Claude inference available"
    : "Claude: off (no ANTHROPIC_API_KEY)";
  $("claude-chip").className = "chip " + (c.usable ? "ok" : "muted");
  $("claude-note").textContent = c.usable
    ? "ANTHROPIC_API_KEY is set in the server's environment: Claude inference is available (it sends the component list to the API; any failure falls back to the heuristic)."
    : !c.key_set
      ? "Claude inference is off: ANTHROPIC_API_KEY is not set in the environment of the server. Start `perfboard ui` with it set to enable it. The offline heuristic always works."
      : "ANTHROPIC_API_KEY is set, but the anthropic package isn't installed in this Python environment.";
  const claudeOpt = $("infer-mode").querySelector('option[value="claude"]');
  claudeOpt.disabled = !c.usable;
  const ex = $("examples");
  ex.replaceChildren(...S.info.examples.map((e) =>
    el("li", {}, el("button", { type: "button", onclick: (ev) => openExample(e.name, ev.target) }, e.name),
      el("span", { class: "muted small", text: ` ${e.parts} parts, ${e.nets} nets` }))));
  if (!S.info.examples.length) ex.append(el("li", { class: "muted", text: "(no examples folder next to the package)" }));
}

async function renderProjects() {
  const { projects } = await api("GET", "projects");
  const ul = $("projects");
  ul.replaceChildren(...projects.map((p) => el("li", {},
    el("button", { type: "button", onclick: () => openProject(p.id) }, p.name),
    el("span", { class: "muted small", text: ` ${p.parts} parts · ${p.source} · ${new Date(p.created * 1000).toLocaleString()}` +
      (p.last_run ? ` · last run: ${p.last_run.state}` : "") }),
    el("button", { type: "button", class: "link danger", title: "delete this project folder",
      onclick: async () => { if (confirm(`Delete project ${p.name}?`)) await guarded(async () => {
        await api("DELETE", `projects/${encodeURIComponent(p.id)}`);
        if (S.project && S.project.id === p.id) { S.project = null; renderHeader(); renderTabs("load"); }
        await renderProjects(); }); } }, "delete"))));
  if (!projects.length) ul.append(el("li", { class: "muted", text: "none yet" }));
}

async function openExample(name, btn) {
  await guarded(async () => setProject(await api("POST", "projects", { example: name })), btn);
}

async function uploadText(filename, text) {
  if (new Blob([text]).size > S.info.max_netlist_bytes) throw new Error("that file is too large");
  setProject(await api("POST", "projects", { filename, text }));
}

async function openProject(id) {
  await guarded(async () => setProject(await api("GET", `projects/${encodeURIComponent(id)}`)));
}

function renderHeader() {
  const chip = $("project-chip");
  chip.hidden = !S.project;
  if (S.project) chip.textContent = `${S.project.name} · ${S.project.parts} parts, ${S.project.nets} nets`;
  const ed = $("editor-link");
  ed.hidden = !S.project;
  if (S.project) ed.href = `editor.html#p=${encodeURIComponent(S.project.id)}`;
}

async function setProject(p, tab = "parts") {
  S.project = p; S.edits = {}; S.result = null; S.parts = []; S.place = null;
  if (S.job && S.job.project !== p.id) { clearTimeout(pollTimer); S.job = null; $("log").textContent = ""; $("job-error").hidden = true; }
  renderHeader();
  await go(tab);
}

// ------------------------------------------------------------------ 2. parts
async function loadParts(data) {
  data = data || await api("GET", `projects/${pq()}/parts`);
  S.parts = data.parts; S.edits = {}; S.kinds = data.kinds; S.packages = data.packages;
  const msgs = $("parts-messages");
  msgs.replaceChildren(...(data.messages || []).map((m) => el("div", { class: "msg warn", text: m })));
  $("parts-download").href = `/api/projects/${pq()}/source/parts`;
  renderParts();
}

const COLUMNS = [ // [title, help]
  ["Ref", ""], ["Value", "from the netlist"], ["Kind", ""], ["Package", ""], ["Pins", ""],
  ["Span", "lead spacing, SIP pitch, or DIP row spacing (grid steps)"],
  ["Span options", "axial: spans the planner may choose, 1 = upright"],
  ["Reach", "how far a leg can be bent along the back (grid steps)"],
  ["Reach per pin", "pin=steps, e.g. 1=2"], ["Pin map", "netlist pin=pad, for odd pinouts"],
  ["Confirmed", "never re-infer this entry"], ["Source", ""], ["", ""],
];

function row(ref) { return S.edits[ref] || S.parts.find((p) => p.ref === ref); }

function edit(ref, field, value) {
  const base = S.parts.find((p) => p.ref === ref);
  const cur = S.edits[ref] || structuredClone(base);
  cur[field] = value;
  S.edits[ref] = cur;
  if (!L.diffEntry(base, cur)) delete S.edits[ref];
  markDirty();
}

function markDirty() {
  const n = Object.keys(S.edits).length;
  $("parts-save").disabled = $("parts-discard").disabled = !n;
  $("parts-dirty").textContent = n ? `${n} part(s) changed, not saved yet` : "";
  for (const tr of $("parts-table").querySelectorAll("tr[data-ref]"))
    tr.classList.toggle("dirty", !!S.edits[tr.dataset.ref]);
}

function cellInput(ref, field, value, parse, format = (v) => v, attrs = {}) {
  const inp = el("input", { type: "text", value: format(value), ...attrs });
  inp.addEventListener("change", () => {
    try {
      edit(ref, field, parse(inp.value));
      inp.classList.remove("invalid"); inp.title = attrs.title || "";
    } catch (e) {
      inp.classList.add("invalid"); inp.title = e.message; toast(`${ref} ${field}: ${e.message}`, "bad");
    }
  });
  return inp;
}

function select(ref, field, value, options) {
  const s = el("select", { onchange: (ev) => { edit(ref, field, ev.target.value); renderParts(); } },
    options.map((o) => el("option", { value: o, selected: o === value }, o)));
  return s;
}

function renderParts() {
  const t = $("parts-table");
  const head = el("tr", {}, COLUMNS.map(([c, h]) => el("th", { title: h || null }, c)));
  const body = S.parts.map((orig) => {
    const r = row(orig.ref), ref = r.ref, nl = r.netlist;
    const spanField = r.package === "dip" ? "row_spacing" : "span";
    const axial = r.package === "axial";
    const conf = el("span", { class: `badge ${r.confidence}`, title: "confidence" }, r.confidence);
    const src = el("span", { class: `badge src-${r.source}` }, r.source);
    return el("tr", { "data-ref": ref, class: S.edits[ref] ? "dirty" : "" },
      el("td", { class: "ref" }, ref, r.status && r.status !== "file" ? el("span", { class: "badge new" }, r.status) : null),
      el("td", { title: [nl.symbol, nl.description, nl.footprint].filter(Boolean).join(" · ") }, nl.value),
      el("td", {}, select(ref, "kind", r.kind, S.kinds)),
      el("td", {}, select(ref, "package", r.package, S.packages)),
      el("td", {}, cellInput(ref, "pins", r.pins, (v) => L.parseWhole(v, 1), String, { class: "num" })),
      el("td", {}, cellInput(ref, spanField, r[spanField], (v) => L.parseWhole(v, 1), String,
        { class: "num", title: r.package === "dip" ? "row spacing (3 = 7.62 mm)" : "lead spacing" })),
      el("td", {}, axial
        ? cellInput(ref, "span_options", r.span_options, L.parseIntList, (v) => (v || []).join(", "),
          { title: L.spanOptionsLabel(r.span_options), placeholder: "fixed" })
        : el("span", { class: "muted" }, "–")),
      el("td", {}, cellInput(ref, "reach", r.reach, (v) => L.parseWhole(v, 0), String, { class: "num" })),
      el("td", {}, cellInput(ref, "reach_per_pin", r.reach_per_pin, (v) => L.parseDict(v, true), L.formatDict, { placeholder: "–" })),
      el("td", {}, cellInput(ref, "pin_map", r.pin_map, (v) => L.parseDict(v), L.formatDict, { placeholder: "–" })),
      el("td", { class: "center" }, el("input", { type: "checkbox", checked: !!r.confirmed,
        onchange: (ev) => edit(ref, "confirmed", ev.target.checked) })),
      el("td", {}, src, " ", conf, r.notes ? el("div", { class: "small muted", text: r.notes }) : null),
      el("td", { class: "actions" },
        el("button", { type: "button", class: "link", onclick: () => openJson(ref) }, "JSON…"),
        el("button", { type: "button", class: "link", title: "forget this entry (and your edits) and infer it again",
          onclick: () => resetPart(ref) }, "Reset")));
  });
  t.replaceChildren(el("thead", {}, head), el("tbody", {}, body));
  markDirty();
}

async function saveParts() {
  const changes = S.parts.map((p) => S.edits[p.ref] && L.diffEntry(p, S.edits[p.ref])).filter(Boolean);
  if (!changes.length) return;
  const data = await api("PUT", `projects/${pq()}/parts`, { parts: changes });
  await loadParts(data);
  toast(`Saved ${changes.length} part(s) to the parts file.`, "ok");
}

async function resetPart(ref) {
  if (!confirm(`Forget ${ref}'s entry (including your edits) and infer it again?`)) return;
  await guarded(async () => { await loadParts(await api("DELETE", `projects/${pq()}/parts/${encodeURIComponent(ref)}`)); toast(`${ref} inferred again.`, "ok"); });
}

function openJson(ref) {
  const r = row(ref), obj = {};
  for (const k of L.EDITABLE) if (k in r) obj[k] = r[k];
  // two-lead parts: the allowed hole distance when placed at an angle in the editor ([] = default)
  if ((r.package === "axial" || r.package === "radial") && r.pins === 2 && !obj.lead_span_mm) obj.lead_span_mm = [];
  $("json-title").textContent = `Edit ${ref}`;
  $("json-text").value = JSON.stringify(obj, null, 1);
  $("json-error").hidden = true;
  $("json-dialog").dataset.ref = ref;
  $("json-dialog").showModal();
}

function applyJson() {
  const ref = $("json-dialog").dataset.ref;
  try {
    const obj = JSON.parse($("json-text").value);
    if (typeof obj !== "object" || Array.isArray(obj) || obj === null) throw new Error("expected an object");
    for (const k of Object.keys(obj)) if (!L.EDITABLE.includes(k)) throw new Error(`"${k}" is not an editable field`);
    for (const [k, v] of Object.entries(obj)) edit(ref, k, v);
    $("json-dialog").close();
    renderParts();
  } catch (e) {
    $("json-error").textContent = e.message; $("json-error").hidden = false;
  }
}

async function reinfer(btn) {
  if (Object.keys(S.edits).length && !confirm("Unsaved edits will be dropped. Continue?")) return;
  const mode = $("infer-mode").value;
  await guarded(async () => {
    btn.textContent = mode === "heuristic" ? "Inferring…" : "Asking Claude…";
    try {
      await loadParts(await api("POST", `projects/${pq()}/infer`, { mode, reinfer: true }));
    } finally { btn.textContent = "Re-run inference"; }
    toast("Inference done: entries you edited or confirmed were kept.", "ok");
  }, btn);
}


// ------------------------------------------------------------------ 3. placement
const SVG = "http://www.w3.org/2000/svg";
const PP = 22, PM = 26;   // px per hole, margin for the labels

function sv(tag, attrs = {}, ...kids) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) e.setAttribute(k, v);
  for (const c of kids.flat()) if (c != null) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}

async function loadPlacement(data) {
  data = data || await api("GET", `projects/${pq()}/placement`);
  const keep = S.place && S.place.data && S.place.pid === S.project.id ? S.place : null;
  S.place = { pid: S.project.id, data, cons: structuredClone(data.constraints), sel: keep ? keep.sel : null, armed: false };
  if (!data.parts.some((p) => p.ref === S.place.sel)) S.place.sel = null;
  $("place-board").value = `${data.board.width}x${data.board.height}`;
  $("place-board").title = `display only (${data.board.source})`;
  $("place-file").textContent = `${S.project.name}.constraints.json`;
  const near = $("place-form").elements.near;
  near.replaceChildren(el("option", { value: "" }, "none"), ...data.parts.map((p) => el("option", { value: p.ref }, p.ref)));
  renderConflicts();
  renderPlacement();
}

function placeDirty() {
  return !!(S.place && S.place.data && !L.sameConstraints(S.place.cons, S.place.data.constraints));
}

function renderConflicts() {
  const c = S.place.data.conflicts;
  $("place-conflicts").replaceChildren(...(c.length ? [el("div", { class: "msg bad" },
    el("b", {}, "These saved constraints conflict (a run would stop with exit code 4):"),
    el("ul", {}, c.map((m) => el("li", {}, m))))] : []));
}

function partOf(ref) { return S.place.data.parts.find((p) => p.ref === ref); }

function boardDims() {
  let w = S.place.data.board.width, h = S.place.data.board.height;
  try { [w, h] = L.parseSize($("place-board").value); } catch { /* keep the default */ }
  // always show every locked part and the last result
  for (const [ref, c] of Object.entries(S.place.cons)) {
    if (!L.isLocked(c) || !partOf(ref)) continue;
    const e = L.placedExtent(L.placeGeom(partOf(ref).geom, c.at[0], c.at[1], c.rot || 0));
    w = Math.max(w, e[2] + 2); h = Math.max(h, e[3] + 2);
  }
  const r = S.place.data.result;
  if (r && $("place-ghost").checked) { w = Math.max(w, r.width); h = Math.max(h, r.height); }
  return [Math.min(w, 80), Math.min(h, 80)];
}

const px = (x) => PM + x * PP;

function shapeEl(body, cls) {
  if (body[0] === "circle") return sv("circle", { cx: px(body[1]), cy: px(body[2]), r: body[3] * PP, class: cls });
  const [x0, y0, x1, y1] = body.slice(1);
  return sv("rect", { x: px(x0), y: px(y0), width: (x1 - x0) * PP, height: (y1 - y0) * PP, rx: 3, class: cls });
}

function partEl(ref, placed, cls) {
  const g = sv("g", { class: `fp ${cls}${S.place.sel === ref ? " sel" : ""}`, "data-ref": ref });
  g.append(shapeEl(placed.body, "body"));
  for (const [k, x, y] of placed.pads) g.append(sv("circle", { cx: px(x), cy: px(y), r: 5, class: k === "1" ? "pad pad1" : "pad" }));
  const [x0, y0] = [Math.min(...placed.pads.map((q) => q[1])), Math.min(...placed.pads.map((q) => q[2]))];
  g.append(sv("text", { x: px(x0) + 7, y: px(y0) - 7, class: "lbl" }, ref + (cls === "locked" ? " 🔒" : "")));
  g.append(sv("title", {}, `${ref}: ${L.describeConstraint(S.place.cons[ref])}`));
  return g;
}

function renderPlacement() {
  const P = S.place, [W, H] = boardDims();
  const svg = $("place-svg");
  const width = 2 * PM + (W - 1) * PP, height = 2 * PM + (H - 1) * PP;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", width); svg.setAttribute("height", height);
  const kids = [sv("rect", { x: PM - PP / 2, y: PM - PP / 2, width: W * PP, height: H * PP, class: "board" })];
  for (let x = 0; x < W; x++) kids.push(sv("text", { x: px(x), y: PM - PP / 2 - 3, class: "axis" }, x));
  for (let y = 0; y < H; y++) kids.push(sv("text", { x: PM - PP / 2 - 3, y: px(y) + 4, class: "axis end" }, y));
  const lim = P.data.max_size;
  if (lim) kids.push(sv("rect", { x: PM - PP / 2, y: PM - PP / 2, width: lim[0] * PP, height: lim[1] * PP, class: "limit" }));
  const sel = P.sel && P.cons[P.sel];
  if (sel && sel.region) {
    const [x0, y0, x1, y1] = sel.region;
    kids.push(sv("rect", { x: px(x0) - PP / 2, y: px(y0) - PP / 2, width: (x1 - x0 + 1) * PP, height: (y1 - y0 + 1) * PP, class: "region" }));
  }
  if (sel && sel.edge) {
    const n = (sel.within ?? 1) + 1;
    const r = { left: [0, 0, n, H], right: [W - n, 0, n, H], top: [0, 0, W, n], bottom: [0, H - n, W, n] }[sel.edge];
    kids.push(sv("rect", { x: px(r[0]) - PP / 2, y: px(r[1]) - PP / 2, width: r[2] * PP, height: r[3] * PP, class: "region" }));
  }
  for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) kids.push(sv("circle", { cx: px(x), cy: px(y), r: 2.6, class: "hole" }));
  const res = P.data.result;
  if (res && $("place-ghost").checked) {
    for (const [ref, rp] of Object.entries(res.parts)) if (!L.isLocked(P.cons[ref])) kids.push(partEl(ref, rp, "ghost"));
  }
  for (const [ref, c] of Object.entries(P.cons)) {
    if (!L.isLocked(c) || !partOf(ref)) continue;
    kids.push(partEl(ref, L.placeGeom(partOf(ref).geom, c.at[0], c.at[1], c.rot || 0), "locked"));
  }
  // hit targets on top: one per hole
  for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) {
    kids.push(sv("rect", { x: px(x) - PP / 2, y: px(y) - PP / 2, width: PP, height: PP, class: "hit", "data-x": x, "data-y": y }));
  }
  svg.replaceChildren(...kids);
  svg.classList.toggle("armed", !!P.armed);
  renderPlaceTable();
  renderPlaceForm();
  const n = Object.keys(L.cleanConstraints(P.cons)).length;
  $("place-save").disabled = $("place-discard").disabled = !placeDirty();
  $("place-dirty").textContent = placeDirty() ? "changed, not saved yet" : (n ? `${n} part(s) constrained` : "no constraints: every part is placed freely");
  $("place-hint").textContent = P.armed ? `Click the hole for pad 1 of ${P.sel} (rotation ${P.armRot || 0}°). Esc cancels.`
    : P.sel ? `${P.sel} selected. “Click to place…”, then click a hole, or type the column and row.` : "Select a part in the list or on the board.";
}

function renderPlaceTable() {
  const P = S.place, res = P.data.result;
  const head = el("tr", {}, ["Ref", "Value", "Constraints", "Last result", ""].map((h) => el("th", {}, h)));
  const rows = P.data.parts.map((p) => {
    const c = P.cons[p.ref], rp = res && res.parts[p.ref];
    const soft = c && (c.edge || c.region || c.near);
    return el("tr", { "data-ref": p.ref, class: (P.sel === p.ref ? "sel " : "") + (L.isLocked(c) ? "locked" : soft ? "soft" : "") },
      el("td", { class: "ref" }, el("button", { type: "button", class: "link", onclick: () => selectPart(p.ref) }, p.ref)),
      el("td", {}, p.value, el("span", { class: "muted small" }, ` ${p.package}`)),
      el("td", {}, L.describeConstraint(c)),
      el("td", { class: "small muted" }, rp ? `${L.holeName(rp.x, rp.y)} ${rp.rot}°` : "–"),
      el("td", { class: "actions" },
        L.isLocked(c) ? el("button", { type: "button", class: "link", onclick: () => unlock(p.ref) }, "Unlock")
          : rp ? el("button", { type: "button", class: "link", title: "lock it where the last run put it", onclick: () => pinHere(p.ref) }, "Pin here") : null));
  });
  $("place-table").replaceChildren(el("thead", {}, head), el("tbody", {}, rows));
}

function renderPlaceForm() {
  const P = S.place, f = $("place-form");
  f.hidden = !P.sel;
  if (!P.sel) return;
  const part = partOf(P.sel), v = L.formFromConstraint(P.cons[P.sel]), e = f.elements;
  if (f.dataset.ref !== P.sel || !f.dataset.editing) {
    for (const k of Object.keys(v)) { if (e[k].type === "checkbox") e[k].checked = v[k]; else e[k].value = v[k]; }
    f.dataset.ref = P.sel;
  }
  $("pf-title").textContent = `${P.sel} · ${part.value} (${part.package}${part.axial ? `, spans ${part.span_choices.join("/")}` : ""})`;
  $("pf-axial").hidden = !part.axial;
  const rp = P.data.result && P.data.result.parts[P.sel];
  $("pf-pin").disabled = !rp;
  $("pf-unlock").disabled = !L.isLocked(P.cons[P.sel]);
  $("pf-arm").textContent = P.armed ? "Cancel placing" : "Click to place…";
}

function readPlaceForm() {
  const e = $("place-form").elements, f = {};
  for (const k of ["col", "row", "rot", "span", "mount", "edge", "within", "region", "near", "distance", "note"]) f[k] = e[k].value;
  f.locked = e.locked.checked;
  return L.constraintFromForm(f);
}

function setCons(ref, c) {
  const P = S.place;
  if (c && Object.keys(c).length) P.cons[ref] = c; else delete P.cons[ref];
  delete $("place-form").dataset.editing;
  renderPlacement();
}

function selectPart(ref) {
  S.place.sel = ref; S.place.armed = false;
  delete $("place-form").dataset.editing;
  renderPlacement();
}

function unlock(ref) {
  const c = { ...(S.place.cons[ref] || {}) };
  delete c.at; delete c.rot;
  setCons(ref, c);
}

function pinHere(ref) {
  const rp = S.place.data.result && S.place.data.result.parts[ref];
  if (!rp) return;
  S.place.sel = ref;
  setCons(ref, L.pinFromResult(S.place.cons[ref], rp, partOf(ref)));
  toast(`${ref} locked at ${L.holeName(rp.x, rp.y)}, ${rp.rot}° (where the last run put it). Save to keep it.`, "ok");
}

function boardClick(ev) {
  const t = ev.target;
  if (!t || t.dataset == null || t.dataset.x == null) return;
  const x = Number(t.dataset.x), y = Number(t.dataset.y), P = S.place;
  if (P.armed && P.sel) {
    const c = { ...(P.cons[P.sel] || {}), at: [x, y], rot: Number(P.armRot || 0) };
    P.armed = false;
    setCons(P.sel, c);
    return;
  }
  // otherwise: select the part (locked, or from the last result) that has a pad or body here
  const hit = (placed) => placed.pads.some((q) => q[1] === x && q[2] === y) ||
    (() => { const b = L.placedExtent(placed); return x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]; })();
  for (const [ref, c] of Object.entries(P.cons)) {
    if (L.isLocked(c) && partOf(ref) && hit(L.placeGeom(partOf(ref).geom, c.at[0], c.at[1], c.rot || 0))) return selectPart(ref);
  }
  const res = P.data.result;
  if (res && $("place-ghost").checked) {
    for (const [ref, rp] of Object.entries(res.parts)) if (!L.isLocked(P.cons[ref]) && hit(rp)) return selectPart(ref);
  }
}

async function savePlacement() {
  const data = await api("PUT", `projects/${pq()}/constraints`, { parts: L.cleanConstraints(S.place.cons) });
  await loadPlacement(data);
  toast(data.conflicts.length ? "Saved, but the constraints conflict: see the list." : "Constraints saved.", data.conflicts.length ? "bad" : "ok");
}

async function runFromPlacement(btn) {
  await guarded(async () => {
    if (placeDirty()) await savePlacement();
    if (S.place.data.conflicts.length) throw new Error("fix the conflicting constraints first");
    const job = await api("POST", `projects/${pq()}/run`);
    S.job = job; S.logTotal = 0;
    $("log").textContent = ""; $("job-error").hidden = true;
    renderJob(); poll();
  }, btn);
}

function wirePlacement() {
  $("place-svg").addEventListener("click", boardClick);
  $("place-save").addEventListener("click", () => { $("place-save").disabled = true; guarded(savePlacement).finally(() => { if (S.place) renderPlacement(); }); });
  $("place-discard").addEventListener("click", () => { S.place.cons = structuredClone(S.place.data.constraints); S.place.armed = false; delete $("place-form").dataset.editing; renderPlacement(); });
  $("place-board").addEventListener("change", renderPlacement);
  $("place-ghost").addEventListener("change", renderPlacement);
  $("place-run").addEventListener("click", (ev) => runFromPlacement(ev.target));
  for (const ev of ["input", "change"]) $("place-form").addEventListener(ev, () => { $("place-form").dataset.editing = "1"; });
  $("place-form").addEventListener("submit", (ev) => ev.preventDefault());
  $("pf-apply").addEventListener("click", () => {
    try { setCons(S.place.sel, readPlaceForm()); } catch (e) { toast(e.message, "bad"); }
  });
  $("pf-clear").addEventListener("click", () => setCons(S.place.sel, {}));
  $("pf-unlock").addEventListener("click", () => unlock(S.place.sel));
  $("pf-pin").addEventListener("click", () => pinHere(S.place.sel));
  $("pf-arm").addEventListener("click", () => {
    S.place.armed = !S.place.armed;
    S.place.armRot = $("place-form").elements.rot.value || (S.place.cons[S.place.sel] || {}).rot || 0;
    renderPlacement();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && S.active === "place" && S.place && S.place.armed) { S.place.armed = false; renderPlacement(); }
  });
}

// ------------------------------------------------------------------ 4. options & run
function form() { return $("options").elements; }

function showOptions() {
  const o = S.project.options, f = form();
  f.title.value = o.title || ""; f.effort.value = o.effort; f.seeds.value = o.seeds;
  f.time_limit.value = o.time_limit ?? "";
  f.max_size.value = o.max_size || o.max_size_mm || "";
  f.size_unit.value = o.max_size_mm ? "mm" : "holes";
  for (const k of ["no_bus", "no_rotate", "allow_oversize", "allow_unrouted"]) f[k].checked = !!o[k];
  f.inference.value = o.inference;
  f.inference.querySelector('option[value="claude"]').disabled = !S.info.claude.usable;
  updateSizeHint();
  if (S.info.running_job && S.info.running_job.project === S.project.id && !S.job) {
    S.job = S.info.running_job; $("log").textContent = ""; S.logTotal = 0; poll();
  }
  renderJob();
}

function readOptions() {
  const f = form();
  return L.buildOptions({
    title: f.title.value, effort: f.effort.value, seeds: f.seeds.value, time_limit: f.time_limit.value,
    max_size: f.max_size.value, size_unit: f.size_unit.value, no_bus: f.no_bus.checked,
    no_rotate: f.no_rotate.checked, allow_oversize: f.allow_oversize.checked,
    allow_unrouted: f.allow_unrouted.checked, inference: f.inference.value,
  });
}

function updateSizeHint() {
  const f = form();
  $("size-hint").textContent = L.sizeHint(f.max_size.value, f.size_unit.value, f.no_rotate.checked);
}

async function run(btn) {
  let opts;
  try { opts = readOptions(); } catch (e) { toast(e.message, "bad"); return; }
  await guarded(async () => {
    const job = await api("POST", `projects/${pq()}/run`, opts);
    S.project.options = opts;
    S.job = job; S.logTotal = 0;
    $("log").textContent = ""; $("job-error").hidden = true;
    renderJob(); poll();
  }, btn);
}

let pollTimer;
async function poll() {
  clearTimeout(pollTimer);
  if (!S.job) return;
  try {
    const j = await api("GET", `jobs/${encodeURIComponent(S.job.id)}?since=${S.logTotal || 0}`);
    if (j.log.length) {
      $("log").textContent += j.log.join("\n") + "\n";
      $("log").scrollTop = $("log").scrollHeight;
    }
    S.logTotal = j.log_total; S.job = j;
    renderJob();
    if (j.state === "running") { pollTimer = setTimeout(poll, 700); return; }
    finished(j);
  } catch (e) {
    toast("lost contact with the server: " + e.message, "bad");
    pollTimer = setTimeout(poll, 3000);
  }
}

function finished(j) {
  S.info.running_job = null;
  const err = $("job-error");
  err.hidden = true;
  if (j.state === "oversize" && j.report) {
    const r = j.report, [a, b] = r.max_size;
    err.replaceChildren(
      el("b", {}, `Exit code 3: no layout fits ${a}×${b} holes.`), el("br"), r.reason + ".",
      r.smallest ? el("div", {}, `The smallest fully routed board found in this run is ${r.smallest} holes. ` +
        "Give at least that size, or tick “allow oversize” to write that layout anyway.") : null,
      el("div", { class: "small" }, "Nothing was written (the previous result, if any, is kept)."));
    err.hidden = false;
  } else if (j.state === "constraints" && j.report) {
    const c = j.report.constraints || {};
    err.replaceChildren(el("b", {}, "Exit code 4: the placement constraints can't be met."),
      (c.errors || []).length ? el("ul", {}, c.errors.map((e) => el("li", {}, e))) : el("div", {}, (c.reason || "") + "."),
      c.unconstrained ? el("div", {}, `Without the constraints, a quick search routes everything on a ${c.unconstrained} board: move or unlock some parts.`) : null,
      el("div", { class: "small" }, "Nothing was written (the previous result, if any, is kept). Fix them in the Placement tab."));
    err.hidden = false;
  } else if (j.state === "error" || j.state === "failed") {
    err.textContent = `${j.message}${j.exit_code != null ? ` (exit code ${j.exit_code})` : ""}. See the log below.`;
    err.hidden = false;
  }
  if (S.active === "place") {
    $("place-conflicts").replaceChildren(...(err.hidden ? [] : [el("div", { class: "msg bad" }, ...[...err.childNodes].map((n) => n.cloneNode(true)))]));
    if (j.state === "done" || j.state === "failed") guarded(() => loadPlacement());
  }
  if (j.state === "done" || j.state === "failed") {
    S.result = null;
    toast(j.state === "done" ? "Layout done." : "Layout written, but the check failed.", j.state === "done" ? "ok" : "bad");
    if (S.active === "run") go("result");
  }
}

function renderJob() {
  const j = S.job, st = $("job-status"), pst = $("place-job");
  const running = j && j.state === "running";
  $("run").disabled = running; $("cancel").disabled = !running; $("place-run").disabled = running;
  if (!j) { st.textContent = pst.textContent = ""; st.className = pst.className = "status"; return; }
  const d = L.describeJob(j);
  st.className = pst.className = "status " + d.cls;
  pst.textContent = `${d.text} ${L.formatSeconds(j.elapsed)}`;
  st.textContent = pst.textContent + (running ? " (the largest example takes about 26 s at effort 4)" : "");
}

async function cancel(btn) {
  if (!S.job) return;
  await guarded(async () => { S.job = await api("POST", `jobs/${encodeURIComponent(S.job.id)}/cancel`); renderJob(); }, btn);
}

// ------------------------------------------------------------------ 5. results
async function loadResult() {
  let res = null;
  try { res = await api("GET", `projects/${pq()}/result`); }
  catch (e) { if (!/no layout yet/.test(e.message)) throw e; }
  S.result = res;
  $("result").hidden = !res; $("result-empty").hidden = !!res;
  if (!res) return;
  $("result-title").textContent = `Results: ${res.title}`;
  $("result-notes").replaceChildren(...L.resultNotes(res).map(([c, t]) => el("div", { class: "msg " + c, text: t })));
  $("stats").replaceChildren(...L.statCards(res).map(([v, l]) => el("div", { class: "stat" }, el("b", {}, v), el("span", {}, l))));
  const chk = $("check");
  chk.className = "msg " + (res.check.ok ? "ok" : "bad");
  const lines = res.check_lines.length ? res.check_lines : [res.check.ok ? "OK" : "FAIL"];
  chk.replaceChildren(el("b", {}, "Connectivity check: "), lines[0],
    lines.length > 1 ? el("ul", {}, lines.slice(1).map((l) => el("li", {}, l))) : null);
  const base = `/api/projects/${pq()}/files/`;
  $("view-top").src = `${base}top.svg?${jobq()}`;
  $("view-bottom").src = `${base}bottom.svg?${jobq()}`;
  $("downloads").replaceChildren(...res.files.map((f) => el("li", {},
    el("a", { href: `${base}${f}?${jobq()}&download=1` }, L.FILE_LABELS[f] || f),
    f === "index.html" ? el("a", { href: `${base}${f}?${jobq()}`, target: "_blank", rel: "noopener", class: "small" }, " (open)") : null)));
  $("step-select").replaceChildren(...res.steps.map((s) => el("option", { value: s.n }, `${s.n}. ${s.title}`)));
  showStep(1);
}

function showStep(n) {
  const steps = S.result.steps;
  S.step = L.clampStep(n, steps.length);
  const s = steps[S.step - 1];
  $("step-title").textContent = `Step ${s.n} of ${steps.length}: ${s.title}`;
  $("step-side").textContent = s.has_snapshot ? (s.side === "top" ? "top view" : "bottom view (mirrored)") : "";
  $("step-lines").replaceChildren(...s.lines.map((l) => el("li", {}, l)));
  const img = $("step-img");
  img.hidden = !s.has_snapshot;
  if (s.has_snapshot) img.src = `/api/projects/${pq()}/steps/${s.n}.svg?${jobq()}`;
  $("step-select").value = String(S.step);
  $("step-prev").disabled = S.step <= 1;
  $("step-next").disabled = S.step >= steps.length;
}

// ------------------------------------------------------------------ wiring
function wire() {
  wirePlacement();
  $("upload").addEventListener("change", async (ev) => {
    const f = ev.target.files[0];
    ev.target.value = "";
    if (!f) return;
    await guarded(async () => {
      if (f.size > S.info.max_netlist_bytes) throw new Error(`${f.name} is larger than ${S.info.max_netlist_bytes >> 20} MB`);
      await uploadText(f.name, await f.text());
    });
  });
  $("paste-go").addEventListener("click", (ev) => guarded(() => uploadText($("paste-name").value, $("paste-text").value), ev.target));
  $("parts-save").addEventListener("click", (ev) => guarded(saveParts, ev.target));
  $("parts-discard").addEventListener("click", () => { S.edits = {}; renderParts(); });
  $("parts-infer").addEventListener("click", (ev) => reinfer(ev.target));
  $("json-apply").addEventListener("click", applyJson);
  $("json-cancel").addEventListener("click", () => $("json-dialog").close());
  $("run").addEventListener("click", (ev) => run(ev.target));
  $("cancel").addEventListener("click", (ev) => cancel(ev.target));
  $("options").addEventListener("input", updateSizeHint);
  $("options").addEventListener("submit", (ev) => ev.preventDefault());
  $("step-prev").addEventListener("click", () => showStep(S.step - 1));
  $("step-next").addEventListener("click", () => showStep(S.step + 1));
  $("step-select").addEventListener("change", (ev) => showStep(Number(ev.target.value)));
  document.addEventListener("keydown", (ev) => {
    if (S.active !== "result" || !S.result || /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return;
    if (ev.key === "ArrowLeft") showStep(S.step - 1);
    if (ev.key === "ArrowRight") showStep(S.step + 1);
  });
  window.addEventListener("beforeunload", (ev) => { if (Object.keys(S.edits).length || placeDirty()) ev.preventDefault(); });
}

async function init() {
  wire();
  try {
    S.info = await api("GET", "info");
  } catch (e) {
    toast("cannot reach the server: " + e.message, "bad");
    return;
  }
  $("infer-mode").value = S.info.claude.usable ? "claude" : "heuristic";
  renderInfo();
  const h = new URLSearchParams(location.hash.slice(1));
  let opened = false;
  if (h.get("p")) {
    try {
      S.project = await api("GET", `projects/${encodeURIComponent(h.get("p"))}`);
      renderHeader();
      opened = true;
      await go(TABS.some((t) => t.id === h.get("t")) ? h.get("t") : "parts");
    } catch { S.project = null; }
  }
  if (!opened) await go("load");
}

init();
