// Unit tests for perfboard/ui/static/logic.js (run by tests/test_ui.py when node is installed).
import assert from "node:assert/strict";
const L = await import(new URL("../../perfboard/ui/static/logic.js", import.meta.url));

assert.deepEqual(L.parseDict("1=3, 2 = 1", true), { 1: 3, 2: 1 });
assert.deepEqual(L.parseDict(""), {});
assert.deepEqual(L.parseDict("B=2; C->1"), { B: "2", C: "1" });
assert.throws(() => L.parseDict("1=x", true));
assert.throws(() => L.parseDict("nonsense"));
assert.equal(L.formatDict({ 1: 3, 2: 1 }), "1=3, 2=1");
assert.deepEqual(L.parseDict(L.formatDict({ 3: 2 }), true), { 3: 2 });

assert.deepEqual(L.parseIntList("4, 3 1"), [4, 3, 1]);
assert.deepEqual(L.parseIntList(" "), []);
assert.throws(() => L.parseIntList("4, 0"));
assert.equal(L.parseWhole("7", 1), 7);
assert.throws(() => L.parseWhole("-1"));
assert.throws(() => L.parseWhole("2.5"));
assert.equal(L.spanOptionsLabel([4, 3, 1]), "flat 10.16 mm, flat 7.62 mm, upright");
assert.equal(L.spanOptionsLabel([]), "fixed span");

const orig = { ref: "R1", reach: 4, span_options: [4, 3, 1], pin_map: {}, value: "10k" };
assert.equal(L.diffEntry(orig, { ...orig }), null);
assert.deepEqual(L.diffEntry(orig, { ...orig, reach: 3, span_options: [4, 3, 1] }), { ref: "R1", reach: 3 });
assert.deepEqual(L.diffEntry(orig, { ...orig, pin_map: { 1: "2" } }), { ref: "R1", pin_map: { 1: "2" } });

assert.deepEqual(L.parseSize("20x30"), [20, 30]);
assert.deepEqual(L.parseSize("50 × 70", true), [19, 27]);   // 50/2.54 = 19.7 -> 19
assert.throws(() => L.parseSize("20.5x3"));
assert.throws(() => L.parseSize("abc"));
assert.match(L.sizeHint("9x8", "holes", false), /at most 9 × 8 holes \(or 8 × 9 turned\)/);
assert.doesNotMatch(L.sizeHint("9x8", "holes", true), /turned/);
assert.match(L.sizeHint("", "holes"), /no limit/);
assert.match(L.sizeHint("9y8", "holes"), /^⚠/);

const base = { seeds: "8", effort: "4", time_limit: "", max_size: "", size_unit: "holes", title: " t " };
assert.deepEqual(L.buildOptions(base), { seeds: 8, effort: 4, time_limit: null, no_bus: false,
  no_rotate: false, allow_oversize: false, allow_unrouted: false, title: "t", inference: "auto", max_size: "", max_size_mm: "" });
assert.equal(L.buildOptions({ ...base, max_size: "50x70", size_unit: "mm" }).max_size_mm, "50x70");
assert.equal(L.buildOptions({ ...base, max_size: "9x8" }).max_size, "9x8");
assert.equal(L.buildOptions({ ...base, time_limit: "12.5" }).time_limit, 12.5);
assert.throws(() => L.buildOptions({ ...base, effort: "0" }));
assert.throws(() => L.buildOptions({ ...base, time_limit: "0.5" }));
assert.throws(() => L.buildOptions({ ...base, max_size: "big" }));

assert.equal(L.describeJob({ state: "oversize", message: "m" }).cls, "bad");
assert.equal(L.describeJob({ state: "done" }).cls, "ok");
assert.equal(L.formatSeconds(26.04), "26.0 s");
assert.equal(L.formatSeconds(75), "1 min 15 s");
assert.equal(L.clampStep(0, 5), 1);
assert.equal(L.clampStep(9, 5), 5);

const result = { stats: { width: 13, height: 11, leg_bends: 13, solder_bridges: 9, bare_wires: 2,
  bare_wire_length: 7, jumpers: 1 }, board_mm: [33, 27.9], parts: new Array(9),
  report: { seconds: 13.3, tried: 212, max_size: [13, 11], fits: true, rotated: false, bus: ["GND", "bottom"] } };
const cards = L.statCards(result);
assert.deepEqual(cards[0], ["13 × 11", "holes (33 × 27.9 mm)"]);
assert.match(cards[4][1], /7 holes, 17.8 mm/);
assert.deepEqual(cards.at(-1), ["13.3 s", "runtime (212 layouts tried)"]);
const notes = L.resultNotes(result);
assert.match(notes[0][1], /Fits the 13×11 limit \(as given\)/);
assert.match(notes[1][1], /GND rail runs along the bottom edge/);

// placement constraints
assert.equal(L.holeName(4, 3), "E4");
assert.equal(L.holeName(26, 0), "AA1");
const geom = [0, 1, 2, 3].map((r) => ({ pads: [["1", 0, 0], ["2", [4, 0, -4, 0][r], [0, 4, 0, -4][r]]],
  body: ["rect", 0.5, -0.45, 3.5, 0.45] }));
const placed = L.placeGeom(geom, 2, 3, 90);
assert.deepEqual(placed.pads, [["1", 2, 3], ["2", 2, 7]]);
assert.deepEqual(L.placedExtent(L.placeGeom(geom, 2, 3, 0)), [2, 3, 6, 3]);
const cf = L.constraintFromForm({ locked: true, col: "5", row: "3", rot: "", edge: "left", within: "",
  region: "0,0, 9,9", near: "U1", distance: "", span: "", mount: "", note: "" });
assert.deepEqual(cf, { at: [5, 3], rot: 0, edge: "left", within: 1, region: [0, 0, 9, 9], near: "U1", distance: 3 });
assert.deepEqual(L.constraintFromForm({ locked: false, rot: "90", mount: "upright" }), { rot: 90, mount: "upright" });
assert.deepEqual(L.constraintFromForm({ locked: false, rot: "" }), {});
assert.throws(() => L.constraintFromForm({ locked: true, col: "x", row: "1" }), /column/);
assert.throws(() => L.parseRegion("5,5,1,1"), /second corner/);
assert.deepEqual(L.constraintFromForm(L.formFromConstraint(cf)), cf);
assert.match(L.describeConstraint(cf), /^locked at F4 \(5, 3\), 0° · left edge ≤ 1 · in A1–J10 · near U1 ≤ 3$/);
assert.equal(L.describeConstraint({}), "free");
const pin = L.pinFromResult({ edge: "left" }, { x: 1, y: 2, rot: 270, span: 3 },
  { axial: true, span_choices: [4, 3, 1] });
assert.deepEqual(pin, { edge: "left", at: [1, 2], rot: 270, span: 3 });
assert.ok(L.isLocked(pin) && !L.isLocked({ rot: 90 }));
assert.ok(L.sameConstraints({ R1: { rot: 90, at: [1, 2] }, C1: {} }, { R1: { at: [1, 2], rot: 90 } }));
assert.ok(!L.sameConstraints({ R1: { rot: 90 } }, { R1: { rot: 180 } }));
const cnotes = L.resultNotes({ report: { constraints: { items: [{ ref: "J3", kind: "edge", ok: false, detail: "2 hole(s) from the right edge", hard: false }],
  hard_ok: true, summary: "constraints: no hard ones; 0 of 1 soft (edge/region/near) met." } } });
assert.equal(cnotes[0][0], "warn");
assert.match(cnotes[0][1], /Not met: J3 edge/);
assert.equal(L.buildOptions({ seeds: "2", effort: "1", allow_unrouted: true }).allow_unrouted, true);
console.log("logic.js: all assertions passed");
