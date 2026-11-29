"""Write the SVG images used by the README's worked example into docs/img/.

Uses the committed example output (examples/out/<name>/layout.json), so it is
deterministic. PNG versions are made outside the project (see README)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from perfboard.cli import layout_from_dict  # noqa: E402
from perfboard.guide import build_steps  # noqa: E402
from perfboard.netlist import load_netlist  # noqa: E402
from perfboard.render import render_svg  # noqa: E402

NAME = "astable_555"
STEP_PREFIXES = ["Mount U1", "Bend legs of R1", "Bare wire – net GND"]
EXTRA = ["opamp_preamp", "lm317_psu"]   # bottom views shown in the results section
# the same boards laid out with placement constraints (examples/constraints/): out dir -> netlist
CONSTRAINED = {"opamp_preamp_pinned": "opamp_preamp", "lm317_psu_edges": "lm317_psu"}


def main() -> None:
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    netlist = load_netlist(ROOT / "examples" / f"{NAME}.net")
    layout = layout_from_dict(json.loads((ROOT / "examples" / "out" / NAME / "layout.json").read_text()))
    (out / f"{NAME}_top.svg").write_text(render_svg(layout, netlist, "top"))
    (out / f"{NAME}_bottom.svg").write_text(render_svg(layout, netlist, "bottom"))
    visible: set = set()
    for n, st in enumerate(build_steps(layout, netlist), start=1):
        visible |= st.show
        for k, prefix in enumerate(STEP_PREFIXES, start=1):
            if st.title.startswith(prefix):
                svg = render_svg(layout, netlist, st.side, visible=set(visible), highlight=st.show,
                                 title=f"Step {n}: {st.title}")
                (out / f"{NAME}_step{k}.svg").write_text(svg)
                print(f"step {n}: {st.title}")
                for line in st.lines:
                    print("   -", line)
    for name in EXTRA:
        nl = load_netlist(ROOT / "examples" / f"{name}.net")
        lay = layout_from_dict(json.loads((ROOT / "examples" / "out" / name / "layout.json").read_text()))
        (out / f"{name}_bottom.svg").write_text(render_svg(lay, nl, "bottom"))
        (out / f"{name}_top.svg").write_text(render_svg(lay, nl, "top"))
    for name, net in CONSTRAINED.items():
        nl = load_netlist(ROOT / "examples" / f"{net}.net")
        lay = layout_from_dict(json.loads((ROOT / "examples" / "out" / name / "layout.json").read_text()))
        (out / f"{name}_top.svg").write_text(render_svg(lay, nl, "top"))


if __name__ == "__main__":
    main()
