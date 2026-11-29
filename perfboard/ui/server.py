"""Local web UI: a thin JSON API (/api/...) over workspace.py + jobs.py, and the static page.

stdlib only (http.server). Bound to 127.0.0.1 by default. See docs/ui.md for the API."""
from __future__ import annotations

import json
import re
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .jobs import EXIT_MEANING, JobRunner
from .workspace import (MAX_NETLIST_BYTES, NotFound, UserError, Workspace, claude_status,
                        list_examples, redact)

STATIC = Path(__file__).resolve().parent / "static"
STATIC_FILES = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
                "logic.js": "text/javascript; charset=utf-8", "app.css": "text/css; charset=utf-8",
                "editor.html": "text/html; charset=utf-8", "editor.js": "text/javascript; charset=utf-8",
                "editor-model.js": "text/javascript; charset=utf-8", "editor.css": "text/css; charset=utf-8"}
MAX_BODY = MAX_NETLIST_BYTES + 256 * 1024
# The app page may only load its own files; generated outputs may load nothing at all.
CSP_APP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
           "connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
CSP_OUTPUT = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"


class App:
    def __init__(self, workspace: str | Path, host: str = "127.0.0.1", port: int = 8765):
        self.ws = Workspace(workspace)
        self.jobs = JobRunner(self.ws)
        self.host, self.port = host, port
        # bound to this machine only: also refuse other Host names (DNS rebinding)
        self.loopback = host in ("127.0.0.1", "localhost", "::1")

    def allowed_hosts(self, port: int) -> set[str]:
        names = {"127.0.0.1", "localhost", "[::1]"}
        return {n for h in names for n in (h, f"{h}:{port}")}


def _route(app: App, method: str, parts: list[str], query: dict, body):
    """Returns (status, payload) for /api/<parts...>. payload: dict (JSON) or
    (bytes, content_type, extra headers)."""
    ws, jobs = app.ws, app.jobs
    match (method, parts):
        case ("GET", ["info"]):
            job = jobs.current()
            return 200, {"claude": claude_status(), "examples": list_examples(),
                         "max_netlist_bytes": MAX_NETLIST_BYTES, "workspace": str(ws.root),
                         "running_job": job.to_dict() if job else None,
                         "exit_codes": {str(k): v for k, v in EXIT_MEANING.items()}}
        case ("GET", ["projects"]):
            return 200, {"projects": ws.list()}
        case ("POST", ["projects"]):
            body = body or {}
            if body.get("example"):
                return 201, ws.create_from_example(str(body["example"]))
            return 201, ws.create(str(body.get("filename") or "netlist"), body.get("text"), "upload")
        case ("GET", ["projects", pid]):
            return 200, ws.summary(pid)
        case ("DELETE", ["projects", pid]):
            job = jobs.current()
            if job and job.pid == pid:
                raise UserError("cancel the running layout of this project first")
            ws.delete(pid)
            return 200, {"deleted": pid}
        case ("GET", ["projects", pid, "parts"]):
            return 200, ws.parts(pid)
        case ("PUT", ["projects", pid, "parts"]):
            return 200, ws.save_parts(pid, (body or {}).get("parts"))
        case ("POST", ["projects", pid, "infer"]):
            body = body or {}
            return 200, ws.parts(pid, infer_mode=str(body.get("mode", "auto")),
                                 reinfer=bool(body.get("reinfer", True)))
        case ("DELETE", ["projects", pid, "parts", ref]):
            return 200, ws.reset_part(pid, ref)
        case ("GET", ["projects", pid, "placement"]):
            return 200, ws.placement(pid)
        case ("PUT", ["projects", pid, "constraints"]):
            return 200, ws.save_constraints(pid, (body or {}).get("parts"))
        case ("GET", ["projects", pid, "editor"]):
            return 200, ws.editor(pid)
        case ("PUT", ["projects", pid, "editor", "layout"]):
            return 200, ws.save_editor_layout(pid, (body or {}).get("layout"))
        case ("PUT", ["projects", pid, "options"]):
            return 200, {"options": ws.save_options(pid, body or {})}
        case ("POST", ["projects", pid, "run"]):
            if body:
                ws.save_options(pid, body)
            return 202, jobs.start(pid).to_dict()
        case ("GET", ["projects", pid, "result"]):
            return 200, ws.result(pid, query.get("job"))
        case ("GET", ["projects", pid, "steps", n]) if n.endswith(".svg") and n[:-4].isdigit():
            svg = ws.snapshot(pid, int(n[:-4]), query.get("job"))
            return 200, (svg.encode("utf-8"), "image/svg+xml", {})
        case ("GET", ["projects", pid, "files", name]):
            f, ctype = ws.run_file(pid, name, query.get("job"))
            headers = {"Content-Security-Policy": CSP_OUTPUT}
            if query.get("download"):
                dl = f"{ws.summary(pid)['name']}-{name}"
                headers["Content-Disposition"] = f'attachment; filename="{dl}"'
            return 200, (f.read_bytes(), ctype + ("; charset=utf-8" if ctype.startswith("text") or
                                                   ctype.endswith("json") else ""), headers)
        case ("GET", ["projects", pid, "source", kind]) if kind in ("netlist", "parts", "constraints",
                                                                              "layout"):
            net, parts = ws.paths(pid)
            f = {"netlist": net, "parts": parts, "constraints": ws.constraints_path(pid),
                 "layout": ws.editor_layout_path(pid)}[kind]
            if not f.is_file():
                raise NotFound(f"no {kind} file yet")
            return 200, (f.read_bytes(), "text/plain; charset=utf-8",
                         {"Content-Disposition": f'attachment; filename="{f.name}"'})
        case ("GET", ["jobs", job_id]):
            job = jobs.get(job_id)
            if not job:
                raise NotFound("no such job")
            d = job.to_dict(_int(query.get("since"), 0))
            if job.state != "running":
                d["report"] = ws.report(job.pid, job.id)
            return 200, d
        case ("POST", ["jobs", job_id, "cancel"]):
            job = jobs.cancel(job_id)
            if not job:
                raise NotFound("no such job")
            return 200, job.to_dict()
    raise NotFound("unknown API endpoint")


def _int(v, default):
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return default


class Handler(BaseHTTPRequestHandler):
    server_version = "perfboard-ui"
    app: App  # set on the subclass made by make_server

    def log_message(self, fmt, *args):  # quiet, and never log request bodies
        if getattr(self.server, "verbose", False):
            sys.stderr.write("ui: " + redact(fmt % args) + "\n")

    def _send(self, status: int, payload, extra: dict | None = None):
        if isinstance(payload, tuple):
            data, ctype, headers = payload
        else:
            data, ctype, headers = json.dumps(payload).encode("utf-8"), "application/json", {}
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in {**headers, **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _error(self, status: int, msg: str):
        self._send(status, {"error": redact(msg)})

    def _handle(self, method: str):
        # DNS-rebinding guard: only answer requests addressed to this machine by name/IP
        host = self.headers.get("Host", "")
        if self.app.loopback and host not in self.app.allowed_hosts(self.server.server_address[1]):
            return self._error(421, "unexpected Host header")
        origin = self.headers.get("Origin")
        if origin and method != "GET" and urlsplit(origin).netloc != host:
            return self._error(403, "cross-origin request refused")
        url = urlsplit(self.path)
        path = url.path
        if not path.startswith("/api/"):
            if method not in ("GET", "HEAD"):
                return self._error(405, "method not allowed")
            name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
            name = "editor.html" if name == "editor" else name
            if name not in STATIC_FILES:
                return self._error(404, "not found")
            return self._send(200, ((STATIC / name).read_bytes(), STATIC_FILES[name], {}),
                              {"Content-Security-Policy": CSP_APP})
        body = None
        if method in ("POST", "PUT", "DELETE"):
            # JSON only: a cross-site HTML form can't send this content type without CORS
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._error(415, "send application/json")
            n = _int(self.headers.get("Content-Length"), 0)
            if n > MAX_BODY:
                if n <= 64 * MAX_BODY:  # read it away so the client gets the answer
                    while n > 0:
                        chunk = self.rfile.read(min(n, 1 << 16))
                        if not chunk:
                            break
                        n -= len(chunk)
                self.close_connection = True
                return self._error(413, f"request too large (max {MAX_BODY // 1024} KB)")
            raw = self.rfile.read(n) if n else b""
            try:
                body = json.loads(raw.decode("utf-8")) if raw else None
            except (UnicodeDecodeError, json.JSONDecodeError):
                return self._error(400, "invalid JSON")
        parts = [p for p in path[len("/api/"):].split("/") if p]
        if any(not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", p) or p in (".", "..") for p in parts):
            return self._error(404, "not found")
        query = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            status, payload = _route(self.app, method, parts, query, body)
        except UserError as exc:
            return self._error(400, str(exc))
        except NotFound as exc:
            return self._error(404, str(exc))
        except Exception as exc:  # report, but don't leak a traceback to the page
            sys.stderr.write(f"ui: internal error on {method} {path}: {type(exc).__name__}: "
                             f"{redact(str(exc))}\n")
            return self._error(500, f"internal error ({type(exc).__name__}); see the server log")
        self._send(status, payload)

    def do_GET(self):
        self._handle("GET")

    def do_HEAD(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")


def make_server(workspace, host: str = "127.0.0.1", port: int = 8765, verbose=False):
    app = App(workspace, host, port)
    handler = type("BoundHandler", (Handler,), {"app": app})
    server_cls = ThreadingHTTPServer
    if ":" in host:  # IPv6 address
        import socket
        server_cls = type("V6Server", (ThreadingHTTPServer,), {"address_family": socket.AF_INET6})
    httpd = server_cls((host, port), handler)
    httpd.daemon_threads = True
    httpd.verbose = verbose
    httpd.app = app
    return httpd


def serve(workspace, host: str = "127.0.0.1", port: int = 8765, open_browser=False,
          verbose=False) -> int:
    httpd = make_server(workspace, host, port, verbose)
    real_port = httpd.server_address[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{shown}:{real_port}/"
    print(f"perfboard UI on {url}  (workspace: {httpd.app.ws.root})", flush=True)
    if host not in ("127.0.0.1", "localhost", "::1"):
        print("warning: listening beyond this machine; anyone who can reach this port can use "
              "the UI (there is no login)", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    if open_browser:
        import webbrowser
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping", flush=True)
    finally:
        job = httpd.app.jobs.current()
        if job:
            httpd.app.jobs.cancel(job.id)
        httpd.server_close()
    return 0
