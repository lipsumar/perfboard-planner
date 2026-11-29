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
};

// Tabs are a registry, so a later step (e.g. placement constraints) is one more entry here
// plus a <section id="tab-...">.
const TABS = [
  { id: "load", ready: () => true, enter: renderProjects },
  { id: "parts", ready: () => !!S.project, enter: loadParts },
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
}

async function setProject(p, tab = "parts") {
  S.project = p; S.edits = {}; S.result = null; S.parts = [];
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

// ------------------------------------------------------------------ 3. options & run
function form() { return $("options").elements; }

function showOptions() {
  const o = S.project.options, f = form();
  f.title.value = o.title || ""; f.effort.value = o.effort; f.seeds.value = o.seeds;
  f.time_limit.value = o.time_limit ?? "";
  f.max_size.value = o.max_size || o.max_size_mm || "";
  f.size_unit.value = o.max_size_mm ? "mm" : "holes";
  for (const k of ["no_bus", "no_rotate", "allow_oversize"]) f[k].checked = !!o[k];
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
    no_rotate: f.no_rotate.checked, allow_oversize: f.allow_oversize.checked, inference: f.inference.value,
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
  } else if (j.state === "error" || j.state === "failed") {
    err.textContent = `${j.message}${j.exit_code != null ? ` (exit code ${j.exit_code})` : ""}. See the log below.`;
    err.hidden = false;
  }
  if (j.state === "done" || j.state === "failed") {
    S.result = null;
    toast(j.state === "done" ? "Layout done." : "Layout written, but the check failed.", j.state === "done" ? "ok" : "bad");
    if (S.active === "run") go("result");
  }
}

function renderJob() {
  const j = S.job, st = $("job-status");
  const running = j && j.state === "running";
  $("run").disabled = running; $("cancel").disabled = !running;
  if (!j) { st.textContent = ""; st.className = "status"; return; }
  const d = L.describeJob(j);
  st.className = "status " + d.cls;
  st.textContent = `${d.text} ${L.formatSeconds(j.elapsed)}` + (running ? " (the largest example takes about 26 s at effort 4)" : "");
}

async function cancel(btn) {
  if (!S.job) return;
  await guarded(async () => { S.job = await api("POST", `jobs/${encodeURIComponent(S.job.id)}/cancel`); renderJob(); }, btn);
}

// ------------------------------------------------------------------ 4. results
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
  window.addEventListener("beforeunload", (ev) => { if (Object.keys(S.edits).length) ev.preventDefault(); });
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
