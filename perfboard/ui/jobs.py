"""Background layout jobs: `python -m perfboard layout ...` in a subprocess.

Running the real CLI keeps one code path (same options, same exit codes, same outputs) and makes
cancelling trivial and safe (terminate the process). One job runs at a time."""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

from .workspace import UserError, Workspace, redact

EXIT_MEANING = {
    0: "done: the layout passed the connectivity check",
    1: "the layout was written but FAILED the connectivity check (see the check report)",
    2: "the layout command rejected the options",
    3: "no layout fits the maximum board size: nothing was written (allow oversize to write "
       "the best layout found anyway, or give a larger size)",
    4: "the placement constraints can't be met (they conflict, or the pinned parts leave "
       "connections unrouted): nothing was written",
}
MAX_LOG_LINES = 5000


class Job:
    def __init__(self, pid: str, job_id: str, run_dir: Path, argv: list[str]):
        self.pid, self.id, self.run_dir, self.argv = pid, job_id, run_dir, argv
        self.state = "running"      # running | done | failed | oversize | constraints | cancelled | error
        self.exit_code: int | None = None
        self.message = ""
        self.log: list[str] = []
        self.started = time.time()
        self.finished: float | None = None
        self.proc: subprocess.Popen | None = None
        self.cancel_requested = False
        self.lock = threading.Lock()

    def to_dict(self, since: int = 0) -> dict:
        with self.lock:
            end = self.finished or time.time()
            return {"id": self.id, "project": self.pid, "state": self.state,
                    "exit_code": self.exit_code, "message": self.message,
                    "elapsed": round(end - self.started, 1), "log_total": len(self.log),
                    "log": self.log[since:], "since": since}


class JobRunner:
    def __init__(self, ws: Workspace, python: str | None = None):
        self.ws = ws
        self.python = python or sys.executable
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()

    def current(self) -> Job | None:
        with self.lock:
            for j in self.jobs.values():
                if j.state == "running":
                    return j
        return None

    def start(self, pid: str) -> Job:
        with self.lock:
            if any(j.state == "running" for j in self.jobs.values()):
                raise UserError("a layout is already running; wait for it or cancel it")
            self.ws.parts(pid)  # the parts file must be complete before the run
            job_id = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
            run_dir = self.ws.new_run_dir(pid, job_id)
            argv = self.ws.cli_args(pid, run_dir, run_dir / "report.json")
            job = Job(pid, job_id, run_dir, argv)
            self.jobs[job_id] = job
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def cancel(self, job_id: str) -> Job | None:
        job = self.jobs.get(job_id)
        if job and job.state == "running":
            job.cancel_requested = True
            if job.proc and job.proc.poll() is None:
                job.proc.terminate()
        return job

    def _append(self, job: Job, line: str) -> None:
        with job.lock:
            if len(job.log) < MAX_LOG_LINES:
                job.log.append(redact(line.rstrip("\n")))

    def _run(self, job: Job) -> None:
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        pkg_root = str(Path(__file__).resolve().parent.parent.parent)
        env["PYTHONPATH"] = pkg_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        self._append(job, "$ perfboard " + " ".join(_short(a, job.run_dir) for a in job.argv))
        try:
            job.proc = subprocess.Popen([self.python, "-m", "perfboard", *job.argv],
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                                        errors="replace", env=env, cwd=str(job.run_dir))
            if job.cancel_requested:
                job.proc.terminate()
            for line in job.proc.stdout:
                self._append(job, line)
            code = job.proc.wait()
        except Exception as exc:  # pragma: no cover - e.g. the interpreter vanished
            code = None
            self._append(job, f"error: could not run the layout ({type(exc).__name__}: {exc})")
        with job.lock:
            job.exit_code = code
            job.finished = time.time()
            if job.cancel_requested:
                job.state, job.message = "cancelled", "cancelled: nothing was kept from this run"
            elif code == 0:
                job.state = "done"
            elif code == 3:
                job.state = "oversize"
            elif code == 4:
                job.state = "constraints"
            elif code == 1:
                job.state = "failed"
            else:
                job.state = "error"
            if not job.message:
                job.message = EXIT_MEANING.get(code, f"the layout stopped with exit code {code}")
        if job.cancel_requested:
            for f in job.run_dir.glob("*"):
                f.unlink(missing_ok=True)
        (job.run_dir / "log.txt").write_text("\n".join(job.log) + "\n", encoding="utf-8")
        self.ws.finish_run(job.pid, job.id, job.state)


def _short(arg: str, run_dir: Path) -> str:
    """Show paths relative to the project folder in the log."""
    proj = run_dir.parent.parent
    for base, prefix in ((run_dir, "runs/" + run_dir.name), (proj, ".")):
        if arg.startswith(str(base)):
            return prefix + arg[len(str(base)):]
    return arg
