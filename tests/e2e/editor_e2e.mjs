// Drives the manual editor in a real browser (Playwright + Chromium) against a running
// `perfboard ui` server: place the three parts of led_resistor, make every connection with the
// four tools (bent leg, solder bridge, bare wire, insulated jumper), get refusals (short,
// jumper over a body, overlapping parts, too-far leg), undo/redo, save, reload, and load the
// automatic result. Writes screenshots to OUT.
// Then, on a second led_resistor project, R1 goes diagonally between two chosen holes (a too-long
// span and a collision refused), gets connected, has one end moved (click, then drag), and the
// board is saved and reloaded.
// On a third one (JUMP_PROJECT_ID), GND is closed by a diagonal jumper flying over R1.2's lead
// hole and the bridge on it (Emmanuel's case: a jumper over an occupied hole); its ends' rules
// are still enforced, and one over a body is only a warning.
//   usage: node tests/e2e/editor_e2e.mjs BASE_URL PROJECT_ID AUTO_PROJECT_ID OUT_DIR [DIAG_PROJECT_ID [JUMP_PROJECT_ID]]
// Playwright comes from NODE_PATH (project-local install, see docs/editor.md).
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";

const require = createRequire((process.env.NODE_PATH || ".") + "/");
const { chromium } = require("playwright");
const [BASE, PID, AUTO_PID, OUT, DIAG_PID, JUMP_PID] = process.argv.slice(2);
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("dialog", (d) => d.accept());

const step = (name) => console.log("step:", name);
const shot = (name) => page.screenshot({ path: `${OUT}/${name}.png` });
const ed = (fn, arg) => page.evaluate(fn, arg);
async function click(x, y) {
  const c = await ed(([x, y]) => window.__ed.toClient(x, y), [x, y]);
  await page.mouse.click(c.x, c.y);
}
async function hover(x, y) {
  const c = await ed(([x, y]) => window.__ed.toClient(x, y), [x, y]);
  await page.mouse.move(c.x, c.y);
}
const status = () => page.$eval("#status", (e) => ({ ...e.dataset }));
const msg = () => page.$eval("#msg", (e) => ({ text: e.textContent, kind: e.dataset.kind || "", hidden: e.hidden }));
const nConds = () => ed(() => window.__ed.state.conductors.length);
async function expectRefused(re) {
  const m = await msg();
  assert.equal(m.kind, "bad", `expected a refusal, got: ${m.text}`);
  assert.match(m.text, re);
}
async function expectWarn(re) {
  const m = await msg();
  assert.equal(m.kind, "warn", `expected a warning, got: ${m.text}`);
  assert.match(m.text, re);
}
async function expectOk(re) {
  const m = await msg();
  assert.equal(m.kind, "ok", `expected success, got: ${m.text}`);
  if (re) assert.match(m.text, re);
}

// ------------------------------------------------------------------ open
step("open");
await page.goto(`${BASE}/editor#p=${PID}`);
await page.waitForSelector("body[data-ready='1']");
assert.equal((await status()).total, "3");
assert.equal(await page.locator("#parts li").count(), 3);

step("resize the board to 10 x 8");
await page.fill("#board-w", "10");
await page.fill("#board-h", "8");
await page.click("#btn-resize");
assert.deepEqual(await ed(() => [window.__ed.state.width, window.__ed.state.height]), [10, 8]);

// ------------------------------------------------------------------ place
step("place J1 (ghost rotation with R x4)");
await page.click('#parts li[data-ref="J1"]');
await hover(1, 1);
for (let i = 0; i < 4; i++) await page.keyboard.press("r");
assert.equal(await ed(() => window.__ed.ghost.rot), 0);
await click(1, 1);
await expectOk(/J1 placed at B2/);

step("place R1, then try to drop D1 on it (refused)");
await page.click('#parts li[data-ref="R1"]');
await click(1, 4);      // two-lead part: lead 1 here; the same hole again = the orientation shown
await click(1, 4);
await expectOk(/R1 placed/);
await page.click('#parts li[data-ref="D1"]');
await click(3, 4);
await expectRefused(/collide with R1/);
await hover(6, 6);
await shot("01-placing-ghost");
await click(6, 6);
await click(6, 6);
await expectOk(/D1 placed at G7/);
assert.equal(await page.locator("#parts li.placed").count(), 3);
assert.equal(await page.locator("#g-rats line[data-done='0']").count(), 3);

step("rotate D1 (R), then undo");
await click(9, 7);   // deselect D1 (a click on an end of the selected part would pick that end up)
await click(6, 6);   // select tool: selects D1
assert.deepEqual(await ed(() => window.__ed.sel), { type: "part", ref: "D1" });
await page.keyboard.press("r");
assert.equal(await ed(() => window.__ed.state.parts.D1.rot), 1);
await page.keyboard.press("Control+z");
assert.equal(await ed(() => window.__ed.state.parts.D1.rot), 0);

step("move R1 (M) one row down, then undo");
await click(1, 4);
await page.keyboard.press("m");
await click(1, 5);
assert.equal(await ed(() => window.__ed.state.parts.R1.y), 5);
await page.keyboard.press("Control+z");
assert.equal(await ed(() => window.__ed.state.parts.R1.y), 4);

step("hover info and net highlight");
await hover(1, 1);
assert.match(await page.textContent("#info"), /J1.*pin 1.*net VCC/s);
assert.ok(await page.locator("#g-rats line.hl").count() >= 1);

// ------------------------------------------------------------------ connect
step("leg: R1.1 up to J1.1 (targets shown)");
await page.keyboard.press("l");
assert.equal(await ed(() => window.__ed.view), "bottom");
await click(1, 4);
const nTargets = await page.locator("#g-overlay .target").count();
assert.ok(nTargets > 5, `leg targets: ${nTargets}`);
assert.equal(await page.locator('#g-overlay .target.strong[data-hole="1,1"]').count(), 1);
await hover(1, 1);
await shot("02-leg-targets");
await click(6, 0);   // too far for a reach of 4
await expectRefused(/too long|reach/);
await click(1, 1);
await expectOk(/connection/);
assert.equal((await status()).done, "1");

step("leg: D1.2 to beside R1.2, then a bridge");
await click(7, 6);
await click(6, 4);
await expectOk(/Leg of D1.2/);
await page.keyboard.press("b");
await click(5, 4);
await click(7, 4);   // not a neighbour
await expectRefused(/neighbouring|not a valid end/);
await click(6, 4);
await expectOk(/Bridge/);
assert.equal((await status()).done, "2");

step("bridge that would short VCC and GND is refused");
await click(1, 1);
await click(2, 1);
await expectRefused(/short: this would connect GND .*VCC|short: this would connect/);
await shot("03-short-refused");
await page.keyboard.press("Escape");
const before = await nConds();

step("wire from D1.1 to a free hole, then a jumper over R1 (allowed with a warning, undone) and a good jumper");
await page.keyboard.press("w");
await click(6, 6);
await click(6, 7);
await click(8, 7);
await click(8, 7);   // the last hole again: finish
await expectOk(/Wire/);
assert.equal(await nConds(), before + 1);
await page.keyboard.press("j");
assert.equal(await ed(() => window.__ed.view), "top");
await click(4, 7);
await hover(4, 2);
assert.match(await page.textContent("#hint"), /passes over the body of R1/);
await click(4, 2);
await expectWarn(/passes over the body of R1/);
assert.equal(await page.locator("#problems li.warn", { hasText: "runs over a part body (R1)" }).count(), 1);
await page.keyboard.press("Control+z");
assert.equal(await nConds(), before + 1);
await click(8, 7);
await click(8, 1);
await expectOk(/Jumper/);

step("last wire along row 2 to J1.2");
await page.keyboard.press("w");
await click(8, 1);
await click(2, 1);
await page.keyboard.press("Enter");
await expectOk(/Wire/);
let st = await status();
assert.equal(st.done, "3");
assert.equal(st.complete, "1");
assert.equal(st.shorts, "0");
assert.match(await page.textContent("#status"), /Complete/);
await page.mouse.move(5, 5);
await shot("04-complete-bottom");
await page.keyboard.press("f");
await shot("05-complete-top");

step("undo / redo");
await page.keyboard.press("Control+z");
st = await status();
assert.equal(st.done, "2");
assert.equal(st.complete, "0");
await page.keyboard.press("Control+y");
assert.equal((await status()).complete, "1");

step("problems list locates an open connection");
await page.keyboard.press("Control+z");
await page.click("#problems li.open");
assert.ok(await page.locator("#g-overlay .flash").count() >= 2);
await page.keyboard.press("Control+Shift+z");
assert.equal((await status()).complete, "1");

step("save: the Python checker agrees");
await page.click("#btn-save");
await page.waitForFunction(() => document.querySelector("#server-check").dataset.ok !== undefined);
const sc = await page.$eval("#server-check", (e) => ({ ...e.dataset, text: e.textContent }));
assert.equal(sc.ok, "1", sc.text);
assert.equal(sc.agree, "1", sc.text);

step("reload: the saved layout comes back complete");
await page.reload();
await page.waitForSelector("body[data-ready='1']");
assert.equal((await status()).complete, "1");
assert.equal(await nConds(), before + 3);

step("delete a conductor (select it on the bottom, Del)");
await page.keyboard.press("v");
await page.keyboard.press("f");
await click(7, 7);     // on the first wire
assert.equal(await ed(() => window.__ed.sel && window.__ed.sel.type), "cond");
await page.keyboard.press("Delete");
assert.equal((await status()).complete, "0");
await page.keyboard.press("Control+z");
assert.equal((await status()).complete, "1");

// ------------------------------------------------------------------ automatic result
if (AUTO_PID && AUTO_PID !== "-") {
  step("load the automatic result of another project, continue by hand");
  await page.goto(`${BASE}/editor#p=${AUTO_PID}`);   // same page, new hash
  await page.waitForFunction((pid) => window.__ed.pid === pid && document.body.dataset.ready === "1", AUTO_PID);
  await page.click(".menu summary");
  await page.click("#btn-load-auto");
  await page.waitForFunction(() => window.__ed.state && Object.keys(window.__ed.state.parts).length > 0);
  st = await status();
  assert.equal(st.complete, "1", "automatic result not complete in the editor");
  assert.equal(st.shorts, "0");
  await page.keyboard.press("f");
  await page.mouse.move(5, 5);
  await shot("06-auto-result-bottom");
}

// ------------------------------------------------------------------ diagonal part
if (DIAG_PID) {
  step("diagonal: open a fresh led_resistor project, 10 x 9");
  await page.goto(`${BASE}/editor#p=${DIAG_PID}`);
  await page.waitForFunction((pid) => window.__ed.pid === pid && document.body.dataset.ready === "1", DIAG_PID);
  await page.fill("#board-w", "10");
  await page.fill("#board-h", "9");
  await page.click("#btn-resize");
  await page.click('#parts li[data-ref="J1"]');
  await click(1, 1);
  await page.click('#parts li[data-ref="D1"]');
  await click(6, 6);
  await click(6, 6);
  await expectOk(/D1 placed at G7/);

  step("diagonal: R1 from B4: too long to I4, refused");
  await page.click('#parts li[data-ref="R1"]');
  await click(1, 3);
  assert.deepEqual(await ed(() => window.__ed.ghost.anchor), [1, 3]);
  await hover(8, 3);
  assert.match(await page.textContent("#hint"), /✗ R1 B4 → I4, 17\.8 mm \(7 holes\).*too long/);
  await click(8, 3);
  await expectRefused(/too long: the leads of R1 stretch to 15\.0 mm, this is 17\.8 mm/);
  await page.keyboard.press("Escape");   // drops lead 1 only; the part is still in hand
  assert.equal(await ed(() => window.__ed.ghost && window.__ed.ghost.anchor), null);

  step("diagonal: D4 -> H8 would lie over D1's lead, refused");
  await click(3, 3);
  await hover(7, 7);
  assert.equal(await page.$eval("#hint", (e) => e.dataset.ok), "0");
  await click(7, 7);
  await expectRefused(/collide with D1/);
  await page.keyboard.press("Escape");

  step("diagonal: B4 -> E7, 45 degrees, 10.8 mm");
  await click(1, 3);
  await hover(4, 6);
  const hint = await page.textContent("#hint");
  assert.match(hint, /✓ R1 B4 → E7, 10\.8 mm \(3 × 3 holes\), allowed 7\.5–15\.0 mm/);
  await ed(() => { document.getElementById("msg").hidden = true; });
  await shot("07-diagonal-ghost");
  await click(4, 6);
  await expectOk(/R1 placed at B4 \(B4 → E7, 10\.8 mm/);
  assert.deepEqual(await ed(() => window.__ed.state.parts.R1.to), [4, 6]);
  assert.equal(await page.locator('#g-bodies g[data-ref="R1"][data-free="1"]').count(), 1);

  step("diagonal: connect it (leg, two wires)");
  await page.keyboard.press("l");
  await click(1, 3);
  await click(1, 1);
  await expectOk(/Leg of R1.1/);
  await page.keyboard.press("w");
  for (const [x, y] of [[4, 6], [4, 7], [7, 7], [7, 6]]) await click(x, y);
  await page.keyboard.press("Enter");
  await expectOk(/Wire/);
  for (const [x, y] of [[6, 6], [6, 1], [2, 1]]) await click(x, y);
  await page.keyboard.press("Enter");
  await expectOk(/Wire/);
  assert.equal((await status()).complete, "1");
  await page.keyboard.press("v");
  await click(9, 8);   // nothing selected
  await page.mouse.move(5, 5);
  await ed(() => { document.getElementById("msg").hidden = true; });
  await shot("09-diagonal-complete-bottom");
  await page.keyboard.press("f");
  await shot("08-diagonal-complete-top");

  step("diagonal: a jumper over the angled body is allowed with a warning (undone)");
  await page.keyboard.press("j");
  await click(0, 5);
  await click(5, 5);
  await expectWarn(/passes over the body of R1/);
  await page.keyboard.press("Control+z");

  step("diagonal: select R1, click its end E7, then F7: lead 2 moves, the leg of lead 1 stays");
  await page.keyboard.press("v");
  await click(9, 8);   // deselect (clicking an end of the selected part would pick that end up)
  await click(1, 3);
  assert.deepEqual(await ed(() => window.__ed.sel), { type: "part", ref: "R1" });
  assert.equal(await page.locator("#g-overlay .end-handle").count(), 2);
  const n0 = await nConds();
  await click(4, 6);
  assert.deepEqual(await ed(() => window.__ed.ghost.anchor), [1, 3]);
  await hover(5, 6);
  assert.match(await page.textContent("#hint"), /R1 B4 → F7, 12\.7 mm \(4 × 3 holes\)/);
  await click(5, 6);
  assert.deepEqual(await ed(() => window.__ed.state.parts.R1.to), [5, 6]);
  assert.equal(await nConds(), n0);               // the leg of R1.1 is kept
  assert.equal((await status()).complete, "0");   // the wire still ends at E7
  await page.keyboard.press("Control+z");
  assert.deepEqual(await ed(() => window.__ed.state.parts.R1.to), [4, 6]);
  assert.equal((await status()).complete, "1");

  step("diagonal: drag the end E7 to F6, then undo");
  await click(1, 3);
  let c = await ed(([x, y]) => window.__ed.toClient(x, y), [4, 6]);
  await page.mouse.move(c.x, c.y);
  await page.mouse.down();
  c = await ed(([x, y]) => window.__ed.toClient(x, y), [5, 5]);
  await page.mouse.move(c.x, c.y, { steps: 4 });
  await page.mouse.up();
  assert.deepEqual(await ed(() => window.__ed.state.parts.R1.to), [5, 5]);
  await page.keyboard.press("Control+z");
  assert.deepEqual(await ed(() => window.__ed.state.parts.R1.to), [4, 6]);

  step("diagonal: an end back on a straight span becomes an ordinary part (B4 -> F4, span 4)");
  await click(1, 3);
  await click(4, 6);
  await click(5, 3);
  assert.deepEqual(await ed(() => { const p = window.__ed.state.parts.R1; return [p.to || null, p.rot, p.spec.span]; }), [null, 0, 4]);
  await page.keyboard.press("Control+z");

  step("diagonal: save, the Python checker agrees; reload");
  await page.click("#btn-save");
  await page.waitForFunction(() => document.querySelector("#server-check").dataset.ok !== undefined);
  const dc = await page.$eval("#server-check", (e) => ({ ...e.dataset, text: e.textContent }));
  assert.equal(dc.ok, "1", dc.text);
  assert.equal(dc.agree, "1", dc.text);
  await page.reload();
  await page.waitForSelector("body[data-ready='1']");
  assert.equal((await status()).complete, "1");
  assert.deepEqual(await ed(() => window.__ed.state.parts.R1.to), [4, 6]);
}

if (JUMP_PID) {
  step("jumper: open a third led_resistor project, place J1, R1, D1");
  await page.goto(`${BASE}/editor#p=${JUMP_PID}`);
  await page.waitForFunction((pid) => window.__ed.pid === pid && document.body.dataset.ready === "1", JUMP_PID);
  await page.fill("#board-w", "10");
  await page.fill("#board-h", "8");
  await page.click("#btn-resize");
  for (const [ref, x, y] of [["J1", 1, 1], ["R1", 1, 4], ["D1", 6, 6]]) {
    await page.click(`#parts li[data-ref="${ref}"]`);
    await click(x, y);
    if (ref !== "J1") await click(x, y);
    await expectOk(new RegExp(`${ref} placed`));
  }
  step("jumper: VCC and N_LED with legs and a bridge (bridge on R1.2 at F5), GND wire to E4");
  await page.keyboard.press("l");
  await click(1, 4);
  await click(1, 1);
  await click(7, 6);
  await click(6, 4);
  await page.keyboard.press("b");
  await click(5, 4);
  await click(6, 4);
  await expectOk(/Bridge/);
  await page.keyboard.press("w");
  await click(2, 1);
  await click(4, 1);
  await click(4, 3);
  await click(4, 3);
  await expectOk(/Wire/);
  assert.equal((await status()).done, "2");

  step("jumper: from E4, the end holes are checked (a lead, a short), not what lies between");
  await page.keyboard.press("j");
  await click(4, 3);
  // any angle: holes off its row and column are offered
  assert.equal(await page.locator('#g-overlay .target[data-hole="6,5"]').count(), 1);
  assert.equal(await page.locator('#g-overlay .target[data-hole="9,7"]').count(), 1);
  await click(5, 4);   // R1.2's own hole as an end: refused
  await expectRefused(/already holds the lead R1\.2/);
  await click(7, 5);   // onto the N_LED leg: short
  await expectRefused(/short: this would connect GND .*N_LED|short: this would connect N_LED .*GND/);
  await hover(6, 5);   // diagonal E4 -> G6, right over F5 (R1.2's lead and the bridge)
  assert.match(await page.textContent("#hint"), /Jumper E4 -> G6, 7\.2 mm$/);
  await ed(() => { document.getElementById("msg").hidden = true; });
  await shot("10-jumper-over-occupied-hole");
  await click(6, 5);
  await expectOk(/Jumper E4 -> G6/);
  await page.keyboard.press("b");
  await click(6, 5);
  await click(6, 6);
  await expectOk(/connection/);
  let js = await status();
  assert.equal(js.complete, "1");
  assert.equal(js.shorts, "0");
  assert.equal(await page.locator("#problems li.warn", { hasText: "Warning:" }).count(), 0);
  await page.keyboard.press("f");
  await page.mouse.move(5, 5);
  await shot("11-jumper-diagonal-top");

  step("jumper: save, the Python checker agrees; reload");
  await page.click("#btn-save");
  await page.waitForFunction(() => document.querySelector("#server-check").dataset.ok !== undefined);
  const jc = await page.$eval("#server-check", (e) => ({ ...e.dataset, text: e.textContent }));
  assert.equal(jc.ok, "1", jc.text);
  assert.equal(jc.agree, "1", jc.text);
  await page.reload();
  await page.waitForSelector("body[data-ready='1']");
  assert.equal((await status()).complete, "1");
  assert.deepEqual(await ed(() => window.__ed.state.conductors.filter((c) => c.kind === "jumper").map((c) => c.path)),
    [[[4, 3], [6, 5]]]);
}

assert.deepEqual(errors, [], "page errors: " + errors.join(" | "));
await browser.close();
console.log("editor e2e: all steps passed");
