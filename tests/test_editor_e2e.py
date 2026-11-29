"""The manual editor in a real browser (Playwright + Chromium), end to end: tests/e2e/editor_e2e.mjs
places parts, makes every kind of connection, gets refusals, undoes/redoes, saves and reloads,
and loads an automatic result. The layout it saved is then checked by the Python checker.

Skipped unless Playwright and its browser are installed (project-local, see docs/editor.md):
set PERFBOARD_PLAYWRIGHT to the folder holding node_modules/playwright (default: tools/playwright),
with its browsers in <that folder>/browsers and, if the system lacks them, the extracted
libraries and fonts in <that folder>/sysroot and fonts.conf (scripts/setup_browser.sh)."""
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from perfboard.checker import check
from perfboard.cli import layout_from_dict
from perfboard.netlist import load_netlist
from perfboard.ui.server import make_server

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
PW = Path(os.environ.get("PERFBOARD_PLAYWRIGHT", ROOT / "tools" / "playwright"))


def browser_env():
    if not NODE or not (PW / "node_modules" / "playwright").is_dir() or not (PW / "browsers").is_dir():
        return None
    env = dict(os.environ, NODE_PATH=str(PW / "node_modules"), PLAYWRIGHT_BROWSERS_PATH=str(PW / "browsers"))
    lib = PW / "sysroot" / "usr" / "lib" / "x86_64-linux-gnu"
    if lib.is_dir():
        env["LD_LIBRARY_PATH"] = f"{lib}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
    if (PW / "fonts.conf").is_file():
        env["FONTCONFIG_FILE"] = str(PW / "fonts.conf")
    return env


ENV = browser_env()
pytestmark = pytest.mark.skipif(ENV is None, reason="Playwright + Chromium not installed (docs/editor.md)")


@pytest.fixture()
def server(tmp_path):
    srv = make_server(tmp_path / "ws", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_editor_end_to_end(server, tmp_path):
    ws = server.app.ws
    pid = ws.create_from_example("led_resistor")["id"]
    auto = ws.create_from_example("astable_555")["id"]
    # an "automatic result" for the second project: the committed example output
    run = ws.new_run_dir(auto, "job1")
    shutil.copy(ROOT / "examples/out/astable_555/layout.json", run / "layout.json")
    ws.finish_run(auto, "job1", "done")
    base = f"http://127.0.0.1:{server.server_address[1]}"
    out = tmp_path / "shots"
    diag = ws.create_from_example("led_resistor")["id"]
    jump = ws.create_from_example("led_resistor")["id"]
    r = subprocess.run([NODE, str(ROOT / "tests/e2e/editor_e2e.mjs"), base, pid, auto, str(out), diag, jump],
                       capture_output=True, text=True, timeout=240, env=ENV)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    assert "all steps passed" in r.stdout
    assert len(list(out.glob("*.png"))) >= 5
    # the layout the editor saved: the planner's format, and the Python checker passes it
    saved = ws.editor_layout_path(pid)
    data = json.loads(saved.read_text())
    lay = layout_from_dict(data)
    res = check(lay, load_netlist(ws.paths(pid)[0]))
    assert res.ok, res.lines()
    kinds = {c["kind"] for c in data["conductors"]}
    assert kinds == {"leg", "bridge", "wire", "jumper"}
    # and the CLI's own check command agrees
    from perfboard.cli import main
    assert main(["check", str(saved), str(ws.paths(pid)[0])]) == 0
    # the diagonal board: R1 between B4 and E7, saved with "to", passes both checks
    saved = ws.editor_layout_path(diag)
    data = json.loads(saved.read_text())
    r1 = next(p for p in data["parts"] if p["ref"] == "R1")
    assert r1["to"] == [4, 6] and r1["pads"] == {"1": "B4", "2": "E7"}
    res = check(layout_from_dict(data), load_netlist(ws.paths(diag)[0]))
    assert res.ok, res.lines()
    assert main(["check", str(saved), str(ws.paths(diag)[0])]) == 0
    # the jumper board: GND closed by a diagonal jumper over R1.2's hole, no warning
    saved = ws.editor_layout_path(jump)
    data = json.loads(saved.read_text())
    assert [c["path"] for c in data["conductors"] if c["kind"] == "jumper"] == [[[4, 3], [6, 5]]]
    res = check(layout_from_dict(data), load_netlist(ws.paths(jump)[0]))
    assert res.ok and not res.warnings, res.lines()
    assert main(["check", str(saved), str(ws.paths(jump)[0])]) == 0
