// Reads cases (JSON) on stdin and prints what the editor's JS model says about them, for
// tests/test_editor.py to compare with the Python implementation.
//   {"kind": "check", "netlist": {...}, "layout": {...}}  -> verdict of check()
//   {"kind": "geom", "spec": {...}, "rot": r, "to"?: [x, y]} -> pads, shape, body cells, lead, span range
import { readFileSync } from "node:fs";
import * as M from "../../perfboard/ui/static/editor-model.js";

const cases = JSON.parse(readFileSync(0, "utf8"));
const out = cases.map((c) => {
  if (c.kind === "geom") {
    const g = M.geom({ ref: c.spec.ref, spec: c.spec, x: c.x || 0, y: c.y || 0, rot: c.rot, ...(c.to ? { to: c.to } : {}) });
    return { pads: g.pads, shape: g.shape, cells: g.cells.map(M.key).sort(), lead: g.lead,
      range: M.canAngle(c.spec) ? M.leadSpanRange(c.spec) : null };
  }
  if (c.kind === "build") {
    // what the editor does on each click: check the rule, then apply. Returns each refusal.
    const st = { width: c.width, height: c.height, parts: {}, conductors: [] };
    const refusals = c.ops.map((op) => {
      if (op.op === "place") {
        const pp = { ref: op.ref, spec: { ...c.specs[op.ref], ...(op.span ? { span: op.span } : {}) }, x: op.x, y: op.y, rot: op.rot || 0,
          ...(op.to ? { to: op.to } : {}) };
        const why = M.placementProblem(st, pp);
        if (!why) st.parts[op.ref] = pp;
        return why;
      }
      const cond = { kind: op.op, path: op.path, pin: op.pin || null, net: "" };
      const why = M.conductorProblem(st, c.netlist, cond);
      if (!why) st.conductors.push(cond);
      return why;
    });
    const r = M.check(st, c.netlist);
    return { refusals, ok: r.ok, complete: r.complete, json: M.toLayoutJSON(st, c.netlist), rats: M.ratsnest(st, c.netlist) };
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
