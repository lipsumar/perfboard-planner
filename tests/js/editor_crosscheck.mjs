// Reads cases (JSON) on stdin and prints what the editor's JS model says about them, for
// tests/test_editor.py to compare with the Python implementation.
//   {"kind": "check", "netlist": {...}, "layout": {...}}  -> verdict of check()
//   {"kind": "geom", "spec": {...}, "rot": r}              -> pads, shape, body cells
import { readFileSync } from "node:fs";
import * as M from "../../perfboard/ui/static/editor-model.js";

const cases = JSON.parse(readFileSync(0, "utf8"));
const out = cases.map((c) => {
  if (c.kind === "geom") {
    const g = M.geom({ ref: c.spec.ref, spec: c.spec, x: 0, y: 0, rot: c.rot });
    return { pads: g.pads, shape: g.shape, cells: g.cells.map(M.key).sort() };
  }
  const st = M.fromLayoutJSON(c.layout, c.netlist);
  const r = M.check(st, c.netlist);
  return {
    ok: r.ok, missing: r.missing.map((m) => m.net).sort(),
    shorts: r.shorts.map((s) => s.nets.join("+")).sort(),
    rule_errors: r.rule_errors.map((e) => e.text).sort(), warnings: r.warnings.length,
    unplaced: r.unplaced, json: c.roundtrip ? M.toLayoutJSON(st, c.netlist) : undefined,
  };
});
process.stdout.write(JSON.stringify(out));
