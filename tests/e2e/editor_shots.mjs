// Extra screenshots for the docs: the transistor amplifier with its parts placed (no wiring),
// a bent-leg tool started on the transistor's base, net highlighted.
//   usage: node tests/e2e/editor_shots.mjs BASE_URL PROJECT_ID PARTS_ONLY_LAYOUT OUT_DIR
import { createRequire } from "node:module";
const require = createRequire((process.env.NODE_PATH || ".") + "/");
const { chromium } = require("playwright");
const [BASE, PID, LAYOUT, OUT] = process.argv.slice(2);
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1360, height: 820 } });
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
await p.goto(`${BASE}/editor#p=${PID}`);
await p.waitForSelector("body[data-ready='1']");
await p.setInputFiles("#upload", LAYOUT);
await p.waitForFunction(() => Object.keys(window.__ed.state.parts).length > 0);
const at = (x, y) => p.evaluate(([x, y]) => window.__ed.toClient(x, y), [x, y]);
const click = async (x, y) => { const c = await at(x, y); await p.mouse.click(c.x, c.y); };
const hover = async (x, y) => { const c = await at(x, y); await p.mouse.move(c.x, c.y); };
await p.waitForTimeout(3500);            // let the "Loaded" message go
await hover(4, 6);                       // Q1 base: net BASE highlighted
await p.screenshot({ path: `${OUT}/editor_ratsnest_top.png` });
await p.keyboard.press("l");
await click(4, 6);
await hover(5, 7);
await p.screenshot({ path: `${OUT}/editor_leg_targets.png` });
await b.close();
if (errors.length) { console.error(errors); process.exit(1); }
