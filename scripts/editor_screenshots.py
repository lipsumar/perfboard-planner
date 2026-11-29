"""Regenerate the editor screenshots in docs/img/ with the real browser (needs
scripts/setup_browser.sh first). Runs the end-to-end scenario and the extra scenes, then copies
the chosen images."""
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_editor_e2e import ENV, NODE  # noqa: E402
from perfboard.ui.server import make_server  # noqa: E402

KEEP = {"03-short-refused.png": "editor_short_refused.png",
        "04-complete-bottom.png": "editor_complete_bottom.png",
        "06-auto-result-bottom.png": "editor_auto_result.png",
        "07-diagonal-ghost.png": "editor_diagonal_ghost.png",
        "08-diagonal-complete-top.png": "editor_diagonal_top.png",
        "09-diagonal-complete-bottom.png": "editor_diagonal_bottom.png",
        "10-jumper-over-occupied-hole.png": "editor_jumper_any_angle.png"}


def main():
    if ENV is None:
        sys.exit("Playwright is not installed: run scripts/setup_browser.sh")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        srv = make_server(tmp / "ws", port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ws = srv.app.ws
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        led = ws.create_from_example("led_resistor")["id"]
        diag = ws.create_from_example("led_resistor")["id"]
        jump = ws.create_from_example("led_resistor")["id"]
        auto = ws.create_from_example("astable_555")["id"]
        run = ws.new_run_dir(auto, "job1")
        shutil.copy(ROOT / "examples/out/astable_555/layout.json", run / "layout.json")
        ws.finish_run(auto, "job1", "done")
        out = tmp / "shots"
        subprocess.run([NODE, str(ROOT / "tests/e2e/editor_e2e.mjs"), base, led, auto, str(out), diag, jump],
                       check=True, env=ENV)
        ce = ws.create_from_example("ce_amplifier")["id"]
        lay = json.loads((ROOT / "examples/out/ce_amplifier/layout.json").read_text())
        lay["conductors"] = []
        (tmp / "ce_parts_only.json").write_text(json.dumps(lay))
        subprocess.run([NODE, str(ROOT / "tests/e2e/editor_shots.mjs"), base, ce,
                        str(tmp / "ce_parts_only.json"), str(out)], check=True, env=ENV)
        srv.shutdown()
        dest = ROOT / "docs/img"
        for src, name in KEEP.items():
            shutil.copy(out / src, dest / name)
        for name in ("editor_ratsnest_top.png", "editor_leg_targets.png"):
            shutil.copy(out / name, dest / name)
        print("wrote", ", ".join(sorted(set(KEEP.values()) | {"editor_ratsnest_top.png", "editor_leg_targets.png"})))


if __name__ == "__main__":
    main()
