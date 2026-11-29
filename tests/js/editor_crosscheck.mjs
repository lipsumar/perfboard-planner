// Reads cases (JSON) on stdin and prints what the editor's JS model says about them, for
// tests/test_editor.py to compare with the Python implementation.
//   {"kind": "check", "netlist": {...}, "layout": {...}}  -> verdict of check()
//   {"kind": "geom", "spec": {...}, "rot": r, "to"?: [x, y]} -> pads, shape, body cells, lead, span range
//   {"kind": "jtargets", "netlist", "layout", "starts": [[x, y]]} -> jumperTargets vs conductorProblem
//   {"kind": "build", "netlist", "specs", "width", "height", "ops"} -> refusals, verdict, layout JSON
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
    return { refusals, ok: r.ok, complete: r.complete, json: M.toLayoutJSON(st, c.netlist), rats: M.ratsnest(st, c.netlist),
      warnings: r.warnings.map((w) => w.text) };
  }
  if (c.kind === "jtargets") {
    // jumperTargets (one connectivity pass) must give exactly the holes conductorProblem allows
    const st = M.fromLayoutJSON(c.layout, c.netlist);
    let checked = 0, found = 0;
    const bad = [];
    for (const a of c.starts) {
      const t = M.jumperTargets(st, c.netlist, a);
      for (let y = 0; y < st.height; y++)
        for (let x = 0; x < st.width; x++) {
          const ok = !M.conductorProblem(st, c.netlist, { kind: "jumper", path: [a, [x, y]] });
          checked++;
          found += ok;
          if (ok !== t.has(M.key([x, y]))) bad.push([a, [x, y]]);
        }
    }
    return { checked, found, bad };
  }
  const st = M.fromLayoutJSON(c.layout, c.netlist);
  const r = M.check(st, c.netlist);
  return {
    ok: r.ok, missing: r.missing.map((m) => m.net).sort(),
    shorts: r.shorts.map((s) => s.nets.join("+")).sort(),
    rule_errors: r.rule_errors.map((e) => e.text).sort(), warnings: r.warnings.map((w) => w.text).sort(),
    unplaced: r.unplaced, json: c.roundtrip ? M.toLayoutJSON(st, c.netlist) : undefined,
  };
});
process.stdout.write(JSON.stringify(out));
