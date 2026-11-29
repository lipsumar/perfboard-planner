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
  no_rotate: false, allow_oversize: false, title: "t", inference: "auto", max_size: "", max_size_mm: "" });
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
console.log("logic.js: all assertions passed");
