"""SVG (top view + mirrored bottom view) and a single self-contained HTML page."""
from __future__ import annotations

import html
import math
import json

from .checker import CheckResult
from .guide import Step, build_steps
from .layout import Layout
from .netlist import Netlist
from .parts import hole_name

P = 26          # px per grid step
M = 34          # margin for row/column labels

COL = {
    "hole": "#cfc8b8", "pad": "#c8893d", "pad_edge": "#8a5a22", "lead": "#3a3a3a",
    "leg": "#ef7d1a", "bridge": "#8d99a6", "wire": "#2f6fd6", "jumper": "#d63b3b",
    "body": "#f4efe4", "body_edge": "#5b5346", "board": "#e9dfc6", "hl": "#ff2bd6",
}


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


class _View:
    def __init__(self, layout: Layout, side: str):
        self.l = layout
        self.side = side

    def px(self, x, y):
        if self.side == "bottom":
            x = self.l.width - 1 - x
        return M + x * P, M + y * P

    @property
    def size(self):
        return 2 * M + (self.l.width - 1) * P, 2 * M + (self.l.height - 1) * P


def _part_body(pp, view: _View, faint=False, highlight=False) -> str:
    """Body drawn in footprint coordinates inside a transformed group."""
    fp = pp.fp
    ox, oy = view.px(pp.x, pp.y)
    mirror = " scale(-1,1)" if view.side == "bottom" else ""
    b = fp.body
    pads = list(fp.pads.values())
    angle = pp.rot * 90
    if pp.free:   # drawn like a straight part of length n, then turned to its angle
        dx, dy = pads[1]
        n = math.sqrt(dx * dx + dy * dy)
        angle = round(math.degrees(math.atan2(dy, dx)), 3)
        pads = [(0, 0), (n, 0)]
        if b[0] == "orect":
            b = ("rect", n / 2 - b[5], -b[6], n / 2 + b[5], b[6])
        else:
            b = ("circle", n / 2, 0.0, b[3])
    tr = f"translate({ox},{oy}){mirror} rotate({angle})"
    stroke = COL["hl"] if highlight else COL["body_edge"]
    sw = 2.5 if highlight else 1.2
    op = ' opacity="0.28"' if faint else ""
    out = [f'<g transform="{tr}"{op}>']
    # leads (top side), from pads to body
    if pp.spec.package == "axial":
        out.append(f'<line x1="0" y1="0" x2="{pads[1][0] * P}" y2="0" stroke="#888" stroke-width="2"/>')
    if b[0] == "rect":
        x0, y0, x1, y1 = (v * P for v in b[1:])
        rx = 7 if pp.spec.package == "axial" else 2
        fill = "#d9c7a5" if pp.spec.kind == "resistor" else "#2b2b2b" if pp.spec.package in ("dip", "to220") else COL["body"]
        if pp.spec.kind == "diode":
            fill = "#333"
        out.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="{rx}" '
                   f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        if pp.spec.package == "dip":
            cx = (x0 + x1) / 2
            out.append(f'<path d="M {cx - 5} {y0} A 5 5 0 0 0 {cx + 5} {y0}" fill="#777"/>')
        if pp.spec.kind == "diode":  # cathode band near pad 1
            out.append(f'<rect x="{x0 + 3}" y="{y0}" width="4" height="{y1 - y0}" fill="#ddd"/>')
        if pp.spec.package == "to220":
            out.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="5" fill="#aaa"/>')
    elif b[0] == "circle":
        cx, cy, r = b[1] * P, b[2] * P, b[3] * P
        fill = {"led": "#ffb3b3", "electrolytic": "#3d5a80", "capacitor": "#e8b04a",
                "resistor": "#d9c7a5", "diode": "#333"}.get(pp.spec.kind, COL["body"])
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" fill-opacity="0.85" '
                   f'stroke="{stroke}" stroke-width="{sw}"/>')
        if pp.spec.kind == "electrolytic":  # minus stripe on the pad-2 side
            out.append(f'<path d="M {cx + r * 0.55} {cy - r * 0.83} A {r} {r} 0 0 1 {cx + r * 0.55} {cy + r * 0.83}" '
                       f'fill="none" stroke="#ddd" stroke-width="4"/>')
        if pp.spec.kind == "led":  # flat side at the cathode (pad 1)
            out.append(f'<line x1="{cx - r * 0.85}" y1="{cy - r * 0.5}" x2="{cx - r * 0.85}" y2="{cy + r * 0.5}" '
                       f'stroke="{stroke}" stroke-width="2"/>')
    elif b[0] == "to92":
        cx, r = b[1] * P, b[3] * P
        # same extent as the collision rect: flat face at +0.35, back at -0.75
        out.append(f'<path d="M {cx - r} {0.35 * P} L {cx + r} {0.35 * P} '
                   f'A {r} {1.1 * P} 0 0 0 {cx - r} {0.35 * P} Z" fill="#2b2b2b" '
                   f'fill-opacity="0.85" stroke="{stroke}" stroke-width="{sw}"/>')
    out.append("</g>")
    return "".join(out)


def _part_labels(pp, view: _View, netlist: Netlist) -> str:
    pads = pp.pads()
    xs = [view.px(*h)[0] for h in pads.values()]
    ys = [view.px(*h)[1] for h in pads.values()]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    val = netlist.components[pp.ref].value
    if view.side == "top":
        out = [f'<text x="{cx}" y="{cy - 1}" class="ref">{_esc(pp.ref)}</text>',
               f'<text x="{cx}" y="{cy + 9.5}" class="val">{_esc(val)}</text>']
    else:
        out = [f'<text x="{cx}" y="{cy + 4}" class="ref">{_esc(pp.ref)}</text>']
        for pad, h in pads.items():
            lab = pp.spec.pin_labels.get(pad)
            if lab or (pad == "1" and len(pads) >= 3):
                x, y = view.px(*h)
                txt = lab or "1"
                out.append(f'<text x="{x + 7}" y="{y - 6}" class="pin">{_esc(txt)}</text>')
    return "".join(out)


def _cond_svg(c, view: _View, highlight=False, faint=False) -> str:
    pts = [view.px(*h) for h in c.path]
    d = " ".join(f"{'M' if i == 0 else 'L'} {x} {y}" for i, (x, y) in enumerate(pts))
    title = f"<title>{_esc(c.kind)} · net {_esc(c.net)} · {_esc(c.describe())}</title>"
    hl = ""
    if highlight:
        hl = (f'<path d="{d}" fill="none" stroke="{COL["hl"]}" stroke-width="16" stroke-opacity="0.35" '
              f'stroke-linecap="round" stroke-linejoin="round"/>')
    op = ' opacity="0.2"' if faint else ""
    if c.kind == "leg":
        body = (f'<path d="{d}" fill="none" stroke="#7a3d00" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<path d="{d}" fill="none" stroke="{COL["leg"]}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>')
    elif c.kind == "bridge":
        body = (f'<path d="{d}" fill="none" stroke="{COL["bridge"]}" stroke-width="11" stroke-linecap="round"/>'
                f'<path d="{d}" fill="none" stroke="#c9d1d9" stroke-width="3" stroke-linecap="round"/>')
    elif c.kind == "wire":
        body = (f'<path d="{d}" fill="none" stroke="{COL["wire"]}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>')
    else:  # jumper
        (x0, y0), (x1, y1) = pts
        on_top = view.side == "top"
        dash = "" if on_top else ' stroke-dasharray="6 4"'
        o = 1.0 if on_top else 0.55
        body = (f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{COL["jumper"]}" stroke-width="{5 if on_top else 3}" '
                f'stroke-linecap="round" stroke-opacity="{o}"{dash}/>'
                f'<circle cx="{x0}" cy="{y0}" r="3" fill="{COL["jumper"]}"/><circle cx="{x1}" cy="{y1}" r="3" fill="{COL["jumper"]}"/>')
    return f"<g{op}>{title}{hl}{body}</g>"


def render_svg(layout: Layout, netlist: Netlist, side: str = "top", visible=None,
               highlight=frozenset(), scale: float = 1.0, title: str | None = None) -> str:
    """visible: set of element keys ("part", ref) / ("cond", i) to draw (None = all)."""
    v = _View(layout, side)
    w, h = v.size
    show = (lambda k: True) if visible is None else (lambda k: k in visible)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w * scale:.0f}" '
         f'height="{h * scale:.0f}" font-family="DejaVu Sans, Helvetica, Arial, sans-serif">',
         "<style>.ref{font-size:11px;font-weight:700;text-anchor:middle;fill:#1d1d1d;paint-order:stroke;"
         "stroke:#fff;stroke-width:3px}.val{font-size:8.5px;text-anchor:middle;fill:#333;paint-order:stroke;"
         "stroke:#fff;stroke-width:3px}.pin{font-size:9px;font-weight:700;fill:#b00020;paint-order:stroke;"
         "stroke:#fff;stroke-width:2.5px}.lbl{font-size:10px;fill:#6b6252;text-anchor:middle}</style>"]
    if title:
        o.append(f"<title>{_esc(title)}</title>")
    o.append(f'<rect x="{M - P * 0.6}" y="{M - P * 0.6}" width="{(layout.width - 1 + 1.2) * P}" '
             f'height="{(layout.height - 1 + 1.2) * P}" rx="6" fill="{COL["board"]}" stroke="#b7a983"/>')
    for x in range(layout.width):
        px, _ = v.px(x, 0)
        o.append(f'<text x="{px}" y="{M - P * 0.75}" class="lbl">{hole_name(x, 0)[:-1]}</text>')
    for y in range(layout.height):
        _, py = v.px(0, y)
        lx = M - P * 0.95 if side == "top" else M - P * 0.95
        o.append(f'<text x="{lx}" y="{py + 3.5}" class="lbl">{y + 1}</text>')

    lead_holes = layout.lead_holes()
    part_visible = {ref: show(("part", ref)) for ref in layout.parts}
    hl_parts = {k[1] for k in highlight if k[0] == "part"}
    # holes / pads
    for x in range(layout.width):
        for y in range(layout.height):
            px, py = v.px(x, y)
            if side == "bottom":
                o.append(f'<circle cx="{px}" cy="{py}" r="6.2" fill="{COL["pad"]}" stroke="{COL["pad_edge"]}" stroke-width="0.8"/>')
            o.append(f'<circle cx="{px}" cy="{py}" r="2.6" fill="{COL["hole"] if side == "top" else "#fff8e8"}"/>')

    jumper_keys = [("cond", i) for i, c in enumerate(layout.conductors) if c.kind == "jumper"]
    if side == "top":
        for i, c in enumerate(layout.conductors):
            if c.kind == "jumper" and show(("cond", i)):
                o.append(_cond_svg(c, v, highlight=("cond", i) in highlight))
        for ref, pp in layout.parts.items():
            if part_visible[ref]:
                o.append(_part_body(pp, v, highlight=ref in hl_parts))
        for hole, (ref, pad) in lead_holes.items():
            if part_visible[ref]:
                px, py = v.px(*hole)
                o.append(f'<circle cx="{px}" cy="{py}" r="3.6" fill="{COL["lead"]}"/>')
        for ref, pp in layout.parts.items():
            if part_visible[ref]:
                o.append(_part_labels(pp, v, netlist))
    else:
        for ref, pp in layout.parts.items():
            if part_visible[ref]:
                o.append(_part_body(pp, v, faint=True, highlight=ref in hl_parts))
        for k in jumper_keys:
            if show(k):
                o.append(_cond_svg(layout.conductors[k[1]], v, highlight=k in highlight))
        order = {"wire": 0, "bridge": 1, "leg": 2}
        idx = [i for i, c in enumerate(layout.conductors) if c.kind != "jumper"]
        for i in sorted(idx, key=lambda i: order[layout.conductors[i].kind]):
            if show(("cond", i)):
                o.append(_cond_svg(layout.conductors[i], v, highlight=("cond", i) in highlight))
        for hole, (ref, pad) in lead_holes.items():
            if part_visible[ref]:
                px, py = v.px(*hole)
                o.append(f'<circle cx="{px}" cy="{py}" r="3.2" fill="{COL["lead"]}"/>')
        for ref, pp in layout.parts.items():
            if part_visible[ref]:
                o.append(_part_labels(pp, v, netlist))
    o.append("</svg>")
    return "\n".join(o)


LEGEND = (
    f'<span class="sw" style="background:{COL["leg"]}"></span>bent component leg '
    f'<span class="sw" style="background:{COL["bridge"]};height:9px"></span>solder bridge (adjacent pads) '
    f'<span class="sw" style="background:{COL["wire"]}"></span>bare wire (back) '
    f'<span class="sw" style="background:{COL["jumper"]}"></span>insulated jumper (top side) '
    f'<span class="dot"></span>lead hole'
)


def step_snapshot(layout: Layout, netlist: Netlist, steps, index: int, scale: float = 0.62) -> str:
    """SVG snapshot for steps[index]: everything built so far, this step highlighted
    ("" for the steps without a picture: preparing the board and the final tests)."""
    st = steps[index]
    if st.phase in ("prepare", "test"):
        return ""
    visible: set = set()
    for prev in steps[:index + 1]:
        visible |= prev.show
    return render_svg(layout, netlist, st.side, visible=visible, highlight=st.show, scale=scale)


def render_html(layout: Layout, netlist: Netlist, check: CheckResult, title: str,
                parts_status: dict[str, str] | None = None) -> str:
    stats = layout.stats()
    steps = build_steps(layout, netlist)
    top = render_svg(layout, netlist, "top")
    bottom = render_svg(layout, netlist, "bottom")

    step_html = []
    for n, st in enumerate(steps, start=1):
        snap = step_snapshot(layout, netlist, steps, n - 1)
        lines = "".join(f"<li>{_esc(t)}</li>" for t in st.lines)
        side = "top view" if st.side == "top" else "bottom view (mirrored)"
        step_html.append(
            f'<section class="step"><div class="stxt"><h3><span class="n">{n}</span>{_esc(st.title)}</h3>'
            f'<div class="side">{side}</div><ul>{lines}</ul></div><div class="snap">{snap}</div></section>')

    rows = []
    for ref, pp in layout.parts.items():
        s = pp.spec
        comp = netlist.components[ref]
        reach = s.reach if not s.reach_per_pin else f"{s.reach} ({s.reach_per_pin})"
        src = s.source + (" (confirmed)" if s.confirmed else "")
        rows.append(f"<tr><td>{_esc(ref)}</td><td>{_esc(comp.value)}</td><td>{_esc(s.kind)}</td>"
                    f"<td>{_esc(s.package)}</td><td>{s.pins}</td><td>{s.span if s.package != 'dip' else s.row_spacing}</td>"
                    f"<td>{_esc(reach)}</td><td>{_esc(src)}</td><td>{_esc(s.confidence)}</td>"
                    f"<td>{_esc(s.notes)}</td></tr>")

    chk_cls = "ok" if check.ok else "bad"
    chk_lines = "".join(f"<li>{_esc(t)}</li>" for t in check.lines()[1:])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)} – perfboard layout</title>
<style>
:root{{--ink:#1f1d1a;--muted:#6b6252;--line:#e3dccb;--bg:#fbf9f4}}
body{{margin:0;font:15px/1.5 ui-sans-serif,system-ui,sans-serif;color:var(--ink);background:var(--bg)}}
main{{max-width:1200px;margin:0 auto;padding:28px 24px 80px}}
h1{{font-size:26px;margin:0 0 4px}} h2{{font-size:19px;margin:36px 0 12px;border-bottom:1px solid var(--line);padding-bottom:6px}}
.sub{{color:var(--muted)}}
.stats{{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}}
.stat{{background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 14px}}
.stat b{{display:block;font-size:20px}} .stat span{{color:var(--muted);font-size:12.5px}}
.check{{border-radius:8px;padding:10px 14px;margin:12px 0;border:1px solid}}
.check.ok{{background:#eef8ef;border-color:#9fd3a6}} .check.bad{{background:#fdeeee;border-color:#e3a0a0}}
.views{{display:flex;flex-wrap:wrap;gap:24px;align-items:flex-start}}
.views figure{{margin:0;background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px}}
figcaption{{font-weight:600;margin-bottom:6px}} figcaption small{{font-weight:400;color:var(--muted)}}
.legend{{color:var(--muted);font-size:13.5px;margin:10px 0}}
.sw{{display:inline-block;width:22px;height:5px;border-radius:3px;margin:0 6px 2px 14px;vertical-align:middle}}
.dot{{display:inline-block;width:8px;height:8px;border-radius:50%;background:#3a3a3a;margin:0 6px 0 14px}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:13.5px}}
td,th{{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}} th{{background:#f3eee2}}
.step{{display:flex;gap:20px;border:1px solid var(--line);background:#fff;border-radius:10px;padding:14px 16px;margin:12px 0;flex-wrap:wrap}}
.stxt{{flex:1 1 380px;min-width:300px}} .snap{{flex:0 0 auto}}
.step h3{{margin:0 0 2px;font-size:16px}} .step ul{{margin:8px 0 0;padding-left:20px}}
.n{{display:inline-block;min-width:26px;height:26px;line-height:26px;text-align:center;border-radius:13px;background:#1f1d1a;color:#fff;font-size:13px;margin-right:10px}}
.side{{color:var(--muted);font-size:12.5px;margin-left:36px}}
</style></head><body><main>
<h1>{_esc(title)}</h1>
<div class="sub">Perfboard layout · 2.54 mm grid · isolated pads · generated by perfboard-planner</div>
<div class="stats">
<div class="stat"><b>{layout.width} × {layout.height}</b><span>holes ({layout.width * 2.54:.1f} × {layout.height * 2.54:.1f} mm)</span></div>
<div class="stat"><b>{len(layout.parts)}</b><span>parts</span></div>
<div class="stat"><b>{stats['leg_bends']}</b><span>leg bends</span></div>
<div class="stat"><b>{stats['solder_bridges']}</b><span>solder bridges</span></div>
<div class="stat"><b>{stats['bare_wires']}</b><span>bare wires ({stats['bare_wire_length']} holes total)</span></div>
<div class="stat"><b>{stats['jumpers']}</b><span>insulated jumpers</span></div>
</div>
<div class="check {chk_cls}"><b>Connectivity check:</b> {_esc(check.summary())}<ul>{chk_lines}</ul></div>
<h2>Layout</h2>
<div class="legend">{LEGEND}</div>
<div class="views">
<figure><figcaption>Top view <small>component side</small></figcaption>{top}</figure>
<figure><figcaption>Bottom view <small>copper side, mirrored left/right</small></figcaption>{bottom}</figure>
</div>
<h2>Parts</h2>
<table><tr><th>Ref</th><th>Value</th><th>Kind</th><th>Package</th><th>Pins</th><th>Spacing</th><th>Leg reach</th><th>Source</th><th>Confidence</th><th>Notes</th></tr>
{''.join(rows)}</table>
<p class="sub">Edit <code>parts.json</code> to correct any part (package, spacing, reach…), then run the layout again: entries in the file always win.</p>
<h2>Build guide</h2>
{''.join(step_html)}
</main></body></html>
"""


def write_outputs(outdir, layout: Layout, netlist: Netlist, check: CheckResult, title: str):
    from pathlib import Path
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "top.svg").write_text(render_svg(layout, netlist, "top", title=f"{title} – top"), encoding="utf-8")
    (out / "bottom.svg").write_text(render_svg(layout, netlist, "bottom", title=f"{title} – bottom (mirrored)"), encoding="utf-8")
    (out / "index.html").write_text(render_html(layout, netlist, check, title), encoding="utf-8")
    data = layout.to_dict()
    data["check"] = {"ok": check.ok, "missing": check.missing, "shorts": check.shorts,
                     "rule_errors": check.rule_errors, "warnings": check.warnings}
    (out / "layout.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    steps = build_steps(layout, netlist)
    lines = [f"# Build guide: {title}", ""]
    for n, st in enumerate(steps, 1):
        lines.append(f"## {n}. {st.title}")
        lines += [f"- {t}" for t in st.lines]
        lines.append("")
    (out / "build_guide.md").write_text("\n".join(lines), encoding="utf-8")
    return out
