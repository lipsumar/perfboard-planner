// Drives the manual editor in a real browser (Playwright + Chromium) against a running
// `perfboard ui` server: place the three parts of led_resistor, make every connection with the
// four tools (bent leg, solder bridge, bare wire, insulated jumper), get refusals (short,
// jumper over a body, overlapping parts, too-far leg), undo/redo, save, reload, and load the
// automatic result. Writes screenshots to OUT.
//   usage: node tests/e2e/editor_e2e.mjs BASE_URL PROJECT_ID AUTO_PROJECT_ID OUT_DIR
// Playwright comes from NODE_PATH (project-local install, see docs/editor.md).
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";

const require = createRequire((process.env.NODE_PATH || ".") + "/");
const { chromium } = require("playwright");
const [BASE, PID, AUTO_PID, OUT] = process.argv.slice(2);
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
await click(1, 4);
await expectOk(/R1 placed/);
await page.click('#parts li[data-ref="D1"]');
await click(3, 4);
await expectRefused(/collide with R1/);
await hover(6, 6);
await shot("01-placing-ghost");
await click(6, 6);
await expectOk(/D1 placed at G7/);
assert.equal(await page.locator("#parts li.placed").count(), 3);
assert.equal(await page.locator("#g-rats line[data-done='0']").count(), 3);

step("rotate D1 (R), then undo");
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

step("wire from D1.1 to a free hole, then a jumper over R1 (refused) and a good jumper");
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
await click(4, 2);
await expectRefused(/over a part body \(R1\)/);
await page.keyboard.press("Escape");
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

assert.deepEqual(errors, [], "page errors: " + errors.join(" | "));
await browser.close();
console.log("editor e2e: all steps passed");
