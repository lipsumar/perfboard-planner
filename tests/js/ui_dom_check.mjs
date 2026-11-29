// Drives the real UI page (index.html + app.js + logic.js) in jsdom against a running
// `perfboard ui` server: load an example, edit and save a part, run a layout that hits the
// size limit (exit 3), run a normal one, browse the results and the build guide, cancel a run.
//   usage: NODE_PATH=<dir with jsdom> node tests/js/ui_dom_check.mjs http://127.0.0.1:PORT
// jsdom is not a project dependency; tests/test_ui.py runs this only when it can find it.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const { JSDOM } = require("jsdom");
const BASE = process.argv[2];
const STATIC = new URL("../../perfboard/ui/static/", import.meta.url);

const html = await (await fetch(BASE + "/")).text();
const dom = new JSDOM(html, { url: BASE + "/", runScripts: "outside-only", pretendToBeVisual: true });
const w = dom.window, d = w.document;
w.fetch = (u, o) => fetch(new URL(u, BASE), o);
w.confirm = () => true;
w.structuredClone = structuredClone;
w.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
w.HTMLDialogElement.prototype.close = function () { this.open = false; };
const errors = [];
w.addEventListener("error", (e) => errors.push(e.message));

// jsdom can't run ES modules: inline logic.js as an object, then run app.js.
const logic = readFileSync(new URL("logic.js", STATIC), "utf8");
const names = [...logic.matchAll(/^export (?:const|function|let) (\w+)/gm)].map((m) => m[1]);
const app = readFileSync(new URL("app.js", STATIC), "utf8")
  .replace(/^import \* as L from "\.\/logic\.js";$/m, "");
w.eval(`(() => { const L = (() => { ${logic.replace(/^export /gm, "")}; return { ${names.join(", ")} }; })();\n${app}\n})()`);

const $ = (id) => d.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(what, fn, ms = 60000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { if (fn()) return; } catch { /* not yet */ }
    await sleep(100);
  }
  throw new Error(`timed out waiting for: ${what} (toast: ${$("toast").textContent})`);
}
const click = (e) => e.dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
const setInput = (e, v, ev = "change") => { e.value = v; e.dispatchEvent(new w.Event(ev, { bubbles: true })); };
const visible = (id) => !$(id).hidden;
const step = (msg) => console.log("ok -", msg);

// 1. netlist tab: examples listed, Claude status shown
await until("examples listed", () => $("examples").querySelectorAll("button").length >= 7);
assert.match($("claude-chip").textContent, /Claude/);
assert.ok(visible("tab-load"));
step("examples listed; Claude status: " + $("claude-chip").textContent);

// 2. open an example -> parts tab with the table
click([...$("examples").querySelectorAll("button")].find((b) => b.textContent === "led_resistor"));
await until("parts table", () => $("parts-table").querySelectorAll("tbody tr").length === 3);
assert.ok(visible("tab-parts") && !visible("tab-load"));
assert.match($("project-chip").textContent, /led_resistor · 3 parts/);
step("example loaded; parts table has 3 rows");

// 3. edit R1's reach (and an invalid value elsewhere), save -> source becomes "user"
const r1 = $("parts-table").querySelector('tr[data-ref="R1"]');
const inputs = r1.querySelectorAll("input[type=text]");
// columns with text inputs: pins, span, span options, reach, reach/pin, pin map
setInput(inputs[0], "x");
assert.ok(inputs[0].classList.contains("invalid"));
assert.ok($("parts-save").disabled, "an invalid cell is not an edit");
setInput(inputs[0], "2");
setInput(inputs[3], "3");
assert.ok(!$("parts-save").disabled);
assert.match($("parts-dirty").textContent, /1 part/);
click($("parts-save"));
await until("saved", () => /Saved 1 part/.test($("toast").textContent));
const r1b = $("parts-table").querySelector('tr[data-ref="R1"]');
assert.match(r1b.textContent, /user/);
assert.equal(r1b.querySelectorAll("input[type=text]")[3].value, "3");
step("R1 reach edited and saved (source = user)");

// 3b. a server-side validation error is shown (axial part with 3 pins)
setInput(r1b.querySelectorAll("input[type=text]")[0], "3");
click($("parts-save"));
await until("validation error", () => /axial parts have 2 pins/.test($("toast").textContent));
click($("parts-discard"));
step("invalid edit rejected by the server with a clear message");

// 3c. re-run inference keeps the user edit
click($("parts-infer"));
await until("inference done", () => /Inference done/.test($("toast").textContent));
assert.match($("parts-table").querySelector('tr[data-ref="R1"]').textContent, /user/);
step("re-run inference kept the edited entry");

// 4. options + run with a size that can't fit -> exit 3 explained
click([...$("tabs").children].find((b) => /Options/.test(b.textContent)));
await until("options tab", () => visible("tab-run"));
const f = $("options").elements;
f.effort.value = "1"; f.seeds.value = "2";
setInput(f.max_size, "3x3", "input");
assert.match($("size-hint").textContent, /at most 3 × 3 holes/);
click($("run"));
await until("oversize message", () => visible("job-error") && /Exit code 3/.test($("job-error").textContent));
assert.match($("job-error").textContent, /smallest fully routed board/);
assert.match($("log").textContent, /cannot be laid out within 3x3/);
assert.match($("job-status").textContent, /maximum board size/);
step("max-size failure shown: " + $("job-error").textContent.slice(0, 90) + "…");

// 5. normal run -> results tab
setInput(f.max_size, "", "input");
click($("run"));
await until("results", () => visible("tab-result") && visible("result") &&
  $("stats").children.length >= 7, 90000);
assert.match($("check").textContent, /OK: physical connectivity matches/);
assert.match($("stats").textContent, /leg bends/);
assert.match($("stats").textContent, /runtime/);
assert.match($("view-top").src, /files\/top\.svg\?job=/);
assert.match($("view-bottom").src, /files\/bottom\.svg\?job=/);
for (const img of [$("view-top"), $("view-bottom")]) {
  const r = await fetch(img.src);
  assert.equal(r.status, 200);
  assert.match(await r.text(), /^<svg/);
}
step("results: " + [...$("stats").children].map((c) => c.textContent).join(" | "));

// 6. build guide navigation
const nSteps = $("step-select").options.length;
assert.ok(nSteps > 3);
assert.match($("step-title").textContent, /Step 1 of/);
assert.ok($("step-prev").disabled);
click($("step-next"));
assert.match($("step-title").textContent, /Step 2 of/);
let snapSeen = false;
for (let i = 2; i <= nSteps; i++) {
  if (!$("step-img").hidden) {
    const r = await fetch($("step-img").src);
    assert.equal(r.status, 200);
    assert.match(await r.text(), /<svg/);
    snapSeen = true;
  }
  if (i < nSteps) click($("step-next"));
}
assert.ok(snapSeen);
assert.ok($("step-next").disabled);
d.dispatchEvent(new w.KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
assert.match($("step-title").textContent, new RegExp(`Step ${nSteps - 1} of`));
step(`build guide: ${nSteps} steps, prev/next/keys work, snapshots load`);

// 7. downloads
const links = [...$("downloads").querySelectorAll("a")];
assert.ok(links.length >= 5);
for (const a of links) {
  const r = await fetch(new URL(a.getAttribute("href"), BASE));
  assert.equal(r.status, 200, a.href);
}
step("downloads: " + links.map((a) => a.textContent.trim()).join(", "));

// 7b. placement tab: lock a part by clicking the grid, save, run, pin another part here
click([...$("tabs").children].find((b) => /Placement/.test(b.textContent)));
await until("placement tab", () => visible("tab-place") && $("place-table").querySelectorAll("tbody tr").length === 3);
assert.ok($("place-svg").querySelectorAll("rect.hit").length > 20, "grid of holes drawn");
assert.ok($("place-svg").querySelectorAll("g.fp.ghost").length === 3, "last result shown as ghosts");
click($("place-table").querySelector('tr[data-ref="R1"] button'));
assert.ok(!$("place-form").hidden);
assert.match($("pf-title").textContent, /^R1/);
const pf = $("place-form").elements;
setInput(pf.rot, "90");
click($("pf-arm"));
assert.match($("place-hint").textContent, /Click the hole for pad 1 of R1/);
click($("place-svg").querySelector('rect.hit[data-x="3"][data-y="1"]'));
assert.match($("place-table").querySelector('tr[data-ref="R1"]').textContent, /locked at D2 \(3, 1\), 90°/);
assert.ok($("place-svg").querySelector('g.fp.locked[data-ref="R1"]'), "locked part drawn");
assert.ok(!$("place-save").disabled);
// a soft constraint from the form
click($("place-table").querySelector('tr[data-ref="J1"] button'));
setInput(pf.edge, "left"); setInput(pf.within, "0");
click($("pf-apply"));
assert.match($("place-table").querySelector('tr[data-ref="J1"]').textContent, /left edge/);
click($("place-save"));
await until("saved", () => $("place-save").disabled && /2 part\(s\) constrained/.test($("place-dirty").textContent));
const saved = await (await fetch(BASE + `/api/projects/${w.location.hash.match(/p=([^&]+)/)[1]}/source/constraints`)).text();
assert.deepEqual(JSON.parse(saved).parts.R1, { at: [3, 1], rot: 90 });
step("placement: R1 locked by clicking a hole, J1 on the left edge, saved to the constraints file");
click($("place-run"));
await until("placement run done, result reloaded", () => /Done/.test($("place-job").textContent) &&
  /D2 90°/.test($("place-table").querySelector('tr[data-ref="R1"]').textContent), 90000);
assert.equal($("place-svg").querySelectorAll("g.fp.ghost").length, 2);
// pin D1 where the planner put it, then unlock R1
click($("place-table").querySelector('tr[data-ref="D1"] td.actions button'));
assert.match($("place-table").querySelector('tr[data-ref="D1"]').textContent, /locked at/);
click($("place-table").querySelector('tr[data-ref="R1"] td.actions button'));
assert.doesNotMatch($("place-table").querySelector('tr[data-ref="R1"]').textContent, /locked/);
click($("place-save"));
await until("saved again", () => $("place-save").disabled);
step("placement run honoured the lock; D1 pinned from the result, R1 unlocked");
click([...$("tabs").children].find((b) => /Results/.test(b.textContent)));
await until("results with constraints", () => visible("result") && /Placement constraints/.test($("result-notes").textContent));
step("results: " + $("result-notes").textContent.slice(0, 100));

// 8. cancel a long run
click($("tab-load") && [...$("tabs").children][0]);
await until("load tab", () => visible("tab-load"));
click([...$("examples").querySelectorAll("button")].find((b) => b.textContent === "opamp_preamp"));
await until("opamp parts", () => $("parts-table").querySelectorAll("tbody tr").length === 16);
click([...$("tabs").children].find((b) => /Options/.test(b.textContent)));
await until("options tab", () => visible("tab-run"));
assert.equal($("log").textContent, "", "log of the other project was cleared");
click($("run"));
await until("running", () => /Running/.test($("job-status").textContent));
await sleep(1500);
assert.ok(!$("cancel").disabled);
click($("cancel"));
await until("cancelled", () => /Cancelled/.test($("job-status").textContent), 20000);
assert.ok(!$("run").disabled);
step("long run cancelled: " + $("job-status").textContent);

assert.deepEqual(errors, []);
console.log("UI DOM check passed");
w.close();
process.exit(0);
