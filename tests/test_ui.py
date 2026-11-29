"""Web UI: the JSON API end to end on a real server (free port), its security checks, the
parts-file round trip with the CLI, and the front end's JS (node, and jsdom when available)."""
import http.client
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest

from perfboard.checker import check
from perfboard.cli import layout_from_dict, main
from perfboard.infer import HeuristicInferrer, resolve_parts
from perfboard.netlist import load_netlist
from perfboard.ui.server import make_server
from perfboard.ui.workspace import safe_name

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    ws = tmp_path_factory.mktemp("ws")
    srv = make_server(ws, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    job = srv.app.jobs.current()
    if job:
        srv.app.jobs.cancel(job.id)
    srv.shutdown()
    srv.server_close()


def call(srv, method, path, body=None, headers=None, raw=None):
    conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=30)
    h = {"Content-Type": "application/json"} if (body is not None or method != "GET") else {}
    h.update(headers or {})
    data = raw if raw is not None else (json.dumps(body if body is not None else {}).encode()
                                        if method != "GET" else None)
    conn.request(method, path, body=data, headers=h)
    r = conn.getresponse()
    payload = r.read()
    conn.close()
    ctype = r.getheader("Content-Type", "")
    return r.status, (json.loads(payload) if ctype.startswith("application/json") else payload), r


def wait_job(srv, job_id, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st, j, _ = call(srv, "GET", f"/api/jobs/{job_id}")
        assert st == 200
        if j["state"] != "running":
            return j
        time.sleep(0.2)
    raise AssertionError("job did not finish")


def new_example(srv, name="led_resistor"):
    st, p, _ = call(srv, "POST", "/api/projects", {"example": name})
    assert st == 201, p
    return p["id"]


QUICK = {"effort": 1, "seeds": 2}


def test_page_and_info(server):
    st, page, r = call(server, "GET", "/")
    assert st == 200 and b'<script type="module" src="app.js">' in page
    assert "script-src 'self'" in r.getheader("Content-Security-Policy")
    for f in ("app.js", "logic.js", "app.css"):
        assert call(server, "GET", "/" + f)[0] == 200
    st, info, _ = call(server, "GET", "/api/info")
    assert st == 200
    assert {e["name"] for e in info["examples"]} >= {"led_resistor", "astable_555", "lm317_psu"}
    assert set(info["claude"]) == {"key_set", "sdk_installed", "usable"}
    assert "3" in info["exit_codes"]


def test_run_example_end_to_end(server):
    pid = new_example(server)
    st, parts, _ = call(server, "GET", f"/api/projects/{pid}/parts")
    assert st == 200 and [p["ref"] for p in parts["parts"]] == ["J1", "R1", "D1"]
    st, job, _ = call(server, "POST", f"/api/projects/{pid}/run", dict(QUICK, title="LED test"))
    assert st == 202 and job["state"] == "running"
    j = wait_job(server, job["id"])
    assert j["state"] == "done" and j["exit_code"] == 0, j
    assert any("OK: physical connectivity" in line for line in j["log"])
    st, res, _ = call(server, "GET", f"/api/projects/{pid}/result")
    assert st == 200
    assert res["title"] == "LED test"
    assert res["check"]["ok"] and res["check_lines"][0].startswith("OK")
    assert res["stats"]["width"] >= 1 and res["report"]["seconds"] > 0 and res["report"]["tried"] > 0
    assert len(res["steps"]) > 3 and res["steps"][0]["title"] == "Prepare the board"
    assert set(res["files"]) >= {"top.svg", "bottom.svg", "index.html", "build_guide.md", "layout.json"}
    # the outputs are the CLI's: layout.json passes the independent checker
    st, layout, _ = call(server, "GET", f"/api/projects/{pid}/files/layout.json")
    net = load_netlist(EXAMPLES / "led_resistor.net")
    assert check(layout_from_dict(layout), net).ok
    st, svg, r = call(server, "GET", f"/api/projects/{pid}/files/top.svg?download=1")
    assert st == 200 and svg.startswith(b"<svg") and "attachment" in r.getheader("Content-Disposition")
    st, html, r = call(server, "GET", f"/api/projects/{pid}/files/index.html")
    assert st == 200 and b"Build guide" in html and r.getheader("Content-Security-Policy").startswith("default-src 'none'")
    st, md, _ = call(server, "GET", f"/api/projects/{pid}/files/build_guide.md")
    assert md.startswith(b"# Build guide: LED test")
    snap = next(s["n"] for s in res["steps"] if s["has_snapshot"])
    st, svg, _ = call(server, "GET", f"/api/projects/{pid}/steps/{snap}.svg")
    assert st == 200 and b"<svg" in svg
    assert call(server, "GET", f"/api/projects/{pid}/steps/1.svg")[0] == 404  # "prepare": no picture


def test_oversize_run_exit_3(server):
    pid = new_example(server)
    st, job, _ = call(server, "POST", f"/api/projects/{pid}/run", dict(QUICK, max_size="3x3"))
    j = wait_job(server, job["id"])
    assert j["state"] == "oversize" and j["exit_code"] == 3
    assert "nothing was written" in j["message"]
    assert j["report"]["fits"] is False and j["report"]["reason"]
    assert j["report"]["max_size"] == [3, 3]
    assert call(server, "GET", f"/api/projects/{pid}/result")[0] == 404  # no layout written
    # allow-oversize writes the best layout and says it does not fit
    st, job, _ = call(server, "POST", f"/api/projects/{pid}/run",
                      dict(QUICK, max_size="3x3", allow_oversize=True))
    j = wait_job(server, job["id"])
    assert j["exit_code"] == 0
    st, res, _ = call(server, "GET", f"/api/projects/{pid}/result")
    assert res["report"]["fits"] is False



def test_placement_tab_endpoints(server, tmp_path):
    pid = new_example(server)
    st, pl, _ = call(server, "GET", f"/api/projects/{pid}/placement")
    assert st == 200 and pl["constraints"] == {} and pl["conflicts"] == [] and pl["result"] is None
    assert pl["file"] is None and pl["board"]["source"].startswith("default")
    r1 = next(p for p in pl["parts"] if p["ref"] == "R1")
    assert len(r1["geom"]) == 4 and r1["axial"] and r1["span_choices"] == [4, 3, 1]
    assert r1["geom"][0]["pads"][0] == ["1", 0, 0] and r1["geom"][1]["pads"][1] == ["2", 0, 4]
    args = server.app.ws.cli_args(pid, Path("/o"), Path("/r.json"))
    assert "--no-constraints" in args
    # malformed entries and unknown parts are refused
    st, err, _ = call(server, "PUT", f"/api/projects/{pid}/constraints", {"parts": {"R1": {"rot": 45}}})
    assert st == 400 and "rot must be" in err["error"]
    st, err, _ = call(server, "PUT", f"/api/projects/{pid}/constraints", {"parts": {"Q9": {"rot": 90}}})
    assert st == 400 and "unknown part" in err["error"]
    # a conflict is saved and reported (so it can be fixed step by step)
    st, pl, _ = call(server, "PUT", f"/api/projects/{pid}/constraints",
                     {"parts": {"R1": {"at": [2, 2]}, "D1": {"at": [3, 2]}}})
    assert st == 200 and any("both pinned and overlap" in c for c in pl["conflicts"])
    st, job, _ = call(server, "POST", f"/api/projects/{pid}/run", QUICK)
    j = wait_job(server, job["id"])
    assert j["state"] == "constraints" and j["exit_code"] == 4, j
    assert j["report"]["constraints"]["errors"] and "can't be met" in j["message"]
    # a valid set: saved in the CLI's format, used by the run, verified in the report
    cons = {"R1": {"at": [3, 1], "rot": 90}, "J1": {"edge": "left", "within": 0}}
    st, pl, _ = call(server, "PUT", f"/api/projects/{pid}/constraints", {"parts": cons})
    assert st == 200 and pl["conflicts"] == [] and pl["file"] == "led_resistor.constraints.json"
    assert pl["constraints"]["R1"] == {"at": [3, 1], "rot": 90}
    net, _ = server.app.ws.paths(pid)
    saved = json.loads(net.with_suffix(".constraints.json").read_text())
    assert saved["parts"]["J1"] == {"edge": "left", "within": 0}
    st, src, _ = call(server, "GET", f"/api/projects/{pid}/source/constraints")
    assert st == 200 and b'"R1"' in src
    st, job, _ = call(server, "POST", f"/api/projects/{pid}/run", QUICK)
    j = wait_job(server, job["id"])
    assert j["state"] == "done", j
    rc = j["report"]["constraints"]
    assert rc["ok"] and rc["hard_ok"] and all(i["ok"] for i in rc["items"])
    st, pl, _ = call(server, "GET", f"/api/projects/{pid}/placement")
    assert pl["result"]["parts"]["R1"]["x"] == 3 and pl["result"]["parts"]["R1"]["rot"] == 90
    assert pl["board"]["source"] == "last result"
    st, res, _ = call(server, "GET", f"/api/projects/{pid}/result")
    assert any(l.startswith("constraints: 2 of 2 hard") for l in res["check_lines"])
    # the CLI uses the same file and agrees
    out = tmp_path / "cli"
    assert main(["layout", str(net), "--seeds", "2", "--effort", "1", "-o", str(out)]) == 0
    assert json.loads((out / "layout.json").read_text())["parts"][1]["x"] == 3
    # clearing everything removes the file
    st, pl, _ = call(server, "PUT", f"/api/projects/{pid}/constraints", {"parts": {}})
    assert st == 200 and pl["file"] is None and not net.with_suffix(".constraints.json").exists()


def test_cancel(server):
    pid = new_example(server, "opamp_preamp")
    st, job, _ = call(server, "POST", f"/api/projects/{pid}/run", {"effort": 4})
    assert st == 202
    st, other, _ = call(server, "POST", f"/api/projects/{pid}/run", {})
    assert st == 400 and "already running" in other["error"]
    time.sleep(1.0)
    st, j, _ = call(server, "POST", f"/api/jobs/{job['id']}/cancel")
    assert st == 200
    j = wait_job(server, job["id"], timeout=20)
    assert j["state"] == "cancelled" and j["elapsed"] < 15
    assert call(server, "GET", f"/api/projects/{pid}/result")[0] == 404


def test_parts_edit_round_trip_with_cli(server, tmp_path):
    pid = new_example(server)
    st, data, _ = call(server, "PUT", f"/api/projects/{pid}/parts",
                       {"parts": [{"ref": "R1", "reach": 2, "span_options": [4, 1],
                                   "pin_map": {"1": "2", "2": "1"}, "confirmed": True}]})
    assert st == 200, data
    r1 = next(p for p in data["parts"] if p["ref"] == "R1")
    assert r1["reach"] == 2 and r1["source"] == "user" and r1["confirmed"]
    # the CLI reads the same file and keeps the edit, also when asked to re-infer
    net, parts = server.app.ws.paths(pid)
    copy = tmp_path / "led.net"
    shutil.copy(net, copy)
    shutil.copy(parts, tmp_path / "led.parts.json")
    assert main(["infer", str(copy), "--inference", "heuristic", "--reinfer"]) == 0
    specs, status = resolve_parts(load_netlist(copy), tmp_path / "led.parts.json", HeuristicInferrer())
    assert specs["R1"].reach == 2 and specs["R1"].span_options == [4, 1]
    assert specs["R1"].pin_map == {"1": "2", "2": "1"} and status["R1"] == "file"
    # a hand edit of the file (CLI workflow) shows up in the UI as a user entry
    d = json.loads(parts.read_text())
    next(p for p in d["parts"] if p["ref"] == "D1")["reach"] = 1
    parts.write_text(json.dumps(d))
    st, data, _ = call(server, "GET", f"/api/projects/{pid}/parts")
    d1 = next(p for p in data["parts"] if p["ref"] == "D1")
    assert d1["reach"] == 1
    st, data, _ = call(server, "POST", f"/api/projects/{pid}/infer", {"mode": "heuristic"})
    d1 = next(p for p in data["parts"] if p["ref"] == "D1")
    assert d1["reach"] == 1 and d1["source"] == "user"
    # the lead span range of a diagonal part (editor): set, kept as floats; [] = default again
    st, data, _ = call(server, "PUT", f"/api/projects/{pid}/parts", {"parts": [{"ref": "R1", "lead_span_mm": [8, 12.5]}]})
    assert st == 200, data
    assert next(p for p in data["parts"] if p["ref"] == "R1")["lead_span_mm"] == [8.0, 12.5]
    st, data, _ = call(server, "PUT", f"/api/projects/{pid}/parts", {"parts": [{"ref": "R1", "lead_span_mm": []}]})
    assert "lead_span_mm" not in next(p for p in data["parts"] if p["ref"] == "R1")
    # reset forgets the entry and infers it again
    st, data, _ = call(server, "DELETE", f"/api/projects/{pid}/parts/D1")
    d1 = next(p for p in data["parts"] if p["ref"] == "D1")
    assert d1["reach"] == 3 and d1["source"] == "heuristic"


@pytest.mark.parametrize("edit, msg", [
    ({"ref": "R1", "pins": 3}, "axial parts have 2 pins"),
    ({"ref": "R1", "reach": -1}, "reach must be >= 0"),
    ({"ref": "R1", "reach": "a lot"}, "reach: invalid value"),
    ({"ref": "R1", "package": "bga"}, "unknown package"),
    ({"ref": "R1", "span_options": [4, 0]}, "span_options"),
    ({"ref": "R1", "lead_span_mm": [12, 8]}, "lead_span_mm"),
    ({"ref": "J1", "lead_span_mm": [5, 8]}, "lead_span_mm"),
    ({"ref": "ZZ9", "reach": 1}, "unknown part"),
])
def test_parts_validation(server, edit, msg):
    pid = new_example(server)
    st, data, _ = call(server, "PUT", f"/api/projects/{pid}/parts", {"parts": [edit]})
    assert st == 400 and msg in data["error"], data


def test_claude_inference_needs_a_key(server, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pid = new_example(server)
    st, data, _ = call(server, "POST", f"/api/projects/{pid}/infer", {"mode": "claude"})
    assert st == 400 and "ANTHROPIC_API_KEY" in data["error"]


@pytest.mark.parametrize("opts, msg", [
    ({"effort": 0}, "effort"), ({"seeds": 1.5}, "seeds"), ({"max_size": "big"}, "maximum size"),
    ({"max_size": "9x8", "max_size_mm": "50x50"}, "not both"), ({"time_limit": -3}, "time limit"),
    ({"rm_rf": True}, "unknown option"), ({"inference": "gpt"}, "inference"),
])
def test_options_validation(server, opts, msg):
    pid = new_example(server)
    st, data, _ = call(server, "PUT", f"/api/projects/{pid}/options", opts)
    assert st == 400 and msg in data["error"], data


def test_options_map_to_cli_args(server):
    pid = new_example(server)
    st, data, _ = call(server, "PUT", f"/api/projects/{pid}/options",
                       {"effort": 2, "seeds": 3, "time_limit": 9, "no_bus": True,
                        "max_size_mm": "50x70", "no_rotate": True, "allow_oversize": True,
                        "title": "-dash title"})
    assert st == 200
    args = server.app.ws.cli_args(pid, Path("/o"), Path("/r.json"))
    for a in ("--no-bus", "--no-rotate", "--allow-oversize", "--title=-dash title"):
        assert a in args
    assert args[args.index("--max-size-mm") + 1] == "50x70"
    assert args[args.index("--effort") + 1] == "2" and args[args.index("--time-limit") + 1] == "9"


def test_upload_is_sanitised(server):
    text = (EXAMPLES / "led_resistor.net").read_text()
    st, p, _ = call(server, "POST", "/api/projects", {"filename": "../../etc/évil name;rm.net", "text": text})
    assert st == 201 and p["name"] == "vil_name_rm"
    d = server.app.ws.root / p["id"]
    assert d.parent == server.app.ws.root and (d / "vil_name_rm.net").read_text() == text
    assert safe_name("") == "netlist" and safe_name("..") == "netlist"
    assert safe_name("C:\\Users\\me\\board.NET") == "board"
    st, e, _ = call(server, "POST", "/api/projects", {"filename": "x.net", "text": "(not a netlist"})
    assert st == 400 and "netlist" in e["error"]
    st, e, _ = call(server, "POST", "/api/projects", {"filename": "x.net", "text": "(export (components))"})
    assert st == 400 and "no components" in e["error"]
    big = "(export " + " " * (2 * 1024 * 1024) + ")"   # over the 2 MB netlist limit
    st, e, _ = call(server, "POST", "/api/projects", {"filename": "big.net", "text": big})
    assert st == 400 and "larger than 2 MB" in e["error"]
    huge = "(export " + " " * (3 * 1024 * 1024) + ")"  # over the request size limit
    st, e, _ = call(server, "POST", "/api/projects", {"filename": "big.net", "text": huge})
    assert st == 413


def test_request_guards(server):
    pid = new_example(server)
    # another site's page (DNS rebinding / CSRF) is refused
    assert call(server, "GET", "/api/info", headers={"Host": "evil.example:80"})[0] == 421
    assert call(server, "POST", f"/api/projects/{pid}/run", {},
                headers={"Origin": "http://evil.example"})[0] == 403
    assert call(server, "POST", "/api/projects", raw=b"example=led_resistor",
                headers={"Content-Type": "application/x-www-form-urlencoded"})[0] == 415
    assert call(server, "POST", "/api/projects", raw=b"{nope")[0] == 400
    # only known files, and nothing outside the workspace
    for path in (f"/api/projects/{pid}/files/project.json", f"/api/projects/{pid}/files/..",
                 "/api/projects/..%2F..%2Fetc/parts", "/api/projects/nope/parts",
                 "/../perfboard/cli.py", "/static/../../cli.py", f"/api/projects/{pid}/source/x"):
        assert call(server, "GET", path)[0] == 404, path
    st, data, _ = call(server, "GET", "/api/nope")
    assert st == 404 and "error" in data


def test_no_secret_in_responses(server, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-SECRET-123456")
    st, raw, _ = call(server, "GET", "/api/info", headers={})
    assert b"SECRET" not in json.dumps(raw).encode()
    assert raw["claude"]["key_set"] is True
    from perfboard.ui.workspace import redact
    assert redact("auth failed for sk-ant-test-SECRET-123456") == "auth failed for [redacted]"


def test_ui_command_binds_localhost(monkeypatch):
    seen = {}
    import perfboard.ui.server as srv_mod
    monkeypatch.setattr(srv_mod, "serve", lambda *a, **k: seen.update(args=a, kw=k) or 0)
    assert main(["ui", "--port", "0", "--workspace", "w"]) == 0
    assert seen["args"] == ("w", "127.0.0.1", 0)


NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_logic_js():
    r = subprocess.run([NODE, str(ROOT / "tests/js/test_logic.mjs")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def _jsdom_path():
    if not NODE:
        return None
    env = os.environ.get("PERFBOARD_JSDOM")  # a node_modules folder holding jsdom
    r = subprocess.run([NODE, "-e", "require.resolve('jsdom')"], capture_output=True,
                       env=dict(os.environ, NODE_PATH=env or ""))
    return (env or "") if r.returncode == 0 else None


@pytest.mark.skipif(_jsdom_path() is None, reason="jsdom not found (set PERFBOARD_JSDOM)")
def test_page_in_jsdom(tmp_path):
    srv = make_server(tmp_path / "ws", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        r = subprocess.run([NODE, str(ROOT / "tests/js/ui_dom_check.mjs"),
                            f"http://127.0.0.1:{srv.server_address[1]}"],
                           capture_output=True, text=True, timeout=300,
                           env=dict(os.environ, NODE_PATH=_jsdom_path()))
        assert r.returncode == 0, r.stdout + r.stderr
    finally:
        job = srv.app.jobs.current()
        if job:
            srv.app.jobs.cancel(job.id)
        srv.shutdown()
        srv.server_close()
