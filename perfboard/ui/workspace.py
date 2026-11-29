"""Projects on disk for the web UI: one folder per loaded netlist.

This module is the UI's service layer. It only calls the existing pipeline (netlist parser,
inference / parts-file merge, layout loader, build guide, renderer); the layout itself is run
by the CLI in a subprocess (see jobs.py), so the CLI and the UI behave the same way.

    <workspace>/<project id>/
        project.json            name, source, saved options
        <name>.net              the netlist (copied or uploaded; never executed)
        <name>.parts.json       the editable parts file, same format as the CLI's
        <name>.constraints.json placement constraints (Placement tab), same format as the CLI's
        runs/<job id>/          CLI outputs + report.json + log.txt of one layout run
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import secrets
import shutil
import time
from dataclasses import fields
from pathlib import Path

from ..cli import PITCH_MM, layout_from_dict, parse_size
from ..constraints import (HELP as CONSTRAINTS_HELP, ConstraintError, Constraints, apply_to_specs,
                           load_constraints, parse_constraints, save_constraints, validate)
from ..layout import PlacedPart
from ..guide import build_steps
from ..infer import HELP, make_inferrer, resolve_parts
from ..infer.claude import ClaudeInferrer
from ..netlist import load_netlist, parse_kicad_netlist
from ..parts import KINDS, PACKAGES, PartSpec
from ..render import step_snapshot

MAX_NETLIST_BYTES = 2 * 1024 * 1024
EXAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "examples"
PROJECT_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
OUTPUT_FILES = {  # file name -> content type; the only run files served
    "top.svg": "image/svg+xml", "bottom.svg": "image/svg+xml", "index.html": "text/html",
    "build_guide.md": "text/markdown", "layout.json": "application/json",
    "report.json": "application/json", "log.txt": "text/plain",
}

# Parts-file fields the UI may change (everything else is kept from the file).
EDITABLE = ("kind", "package", "pins", "span", "span_options", "lead_span_mm", "row_spacing", "body_mm", "reach",
            "reach_per_pin", "height", "polarized", "pin_labels", "pin_map", "custom_pins",
            "notes", "confirmed", "confidence")

DEFAULT_OPTIONS = {"seeds": 8, "effort": 4, "time_limit": None, "no_bus": False,
                   "max_size": "", "max_size_mm": "", "no_rotate": False,
                   "allow_oversize": False, "allow_unrouted": False, "title": "",
                   "inference": "auto"}


class UserError(ValueError):
    """A problem with what the user sent (shown as is, HTTP 400)."""


class NotFound(LookupError):
    pass


def safe_name(filename: str) -> str:
    """A file stem made only of [A-Za-z0-9_-], at most 40 characters."""
    stem = Path(str(filename).replace("\\", "/")).name
    stem = re.sub(r"\.(net|txt)$", "", stem, flags=re.I)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_-")[:40]
    return stem or "netlist"


def redact(text: str) -> str:
    """Never let the API key reach a response or a log, whatever an error message says."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    return text.replace(key, "[redacted]") if key and len(key) >= 8 else text


def claude_status() -> dict:
    key = ClaudeInferrer.available()
    sdk = importlib.util.find_spec("anthropic") is not None
    return {"key_set": key, "sdk_installed": sdk, "usable": key and sdk}


def list_examples() -> list[dict]:
    if not EXAMPLES_DIR.is_dir():
        return []
    out = []
    for net in sorted(EXAMPLES_DIR.glob("*.net")):
        try:
            nl = load_netlist(net)
        except Exception:  # a broken example is skipped, not fatal
            continue
        out.append({"name": net.stem, "parts": len(nl.components), "nets": len(nl.nets),
                    "has_parts_file": net.with_suffix(".parts.json").exists()})
    return out


def _coerce(name: str, value, ftype: str):
    """Type-check one editable field coming from JSON."""
    try:
        if value is None:
            raise TypeError
        if ftype == "int":
            if isinstance(value, bool) or (isinstance(value, float) and value != int(value)):
                raise TypeError
            return int(value)
        if ftype == "float":
            if isinstance(value, bool):
                raise TypeError
            return float(value)
        if ftype == "bool":
            if not isinstance(value, bool):
                raise TypeError
            return value
        if ftype == "str":
            return str(value)[:500]
        if ftype.startswith("list"):
            if not isinstance(value, list):
                raise TypeError
            return [_coerce(name, v, "float" if name == "lead_span_mm" else "int") for v in value]
        if ftype.startswith("dict"):
            if not isinstance(value, dict):
                raise TypeError
            if name == "custom_pins":
                return {str(k): [_coerce(name, c, "int") for c in v][:2] for k, v in value.items()}
            if name == "reach_per_pin":
                return {str(k): _coerce(name, v, "int") for k, v in value.items()}
            return {str(k): str(v)[:40] for k, v in value.items()}
    except (TypeError, ValueError):
        pass
    raise UserError(f"{name}: invalid value {value!r}")


_FIELD_TYPES = {f.name: str(f.type) for f in fields(PartSpec)}


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ projects
    def _dir(self, pid: str) -> Path:
        if not isinstance(pid, str) or not PROJECT_ID.match(pid):
            raise NotFound("no such project")
        d = self.root / pid
        if not (d / "project.json").is_file():
            raise NotFound("no such project")
        return d

    def _meta(self, pid: str) -> dict:
        return json.loads((self._dir(pid) / "project.json").read_text(encoding="utf-8"))

    def _save_meta(self, pid: str, meta: dict) -> None:
        (self._dir(pid) / "project.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

    def paths(self, pid: str) -> tuple[Path, Path]:
        d, name = self._dir(pid), self._meta(pid)["name"]
        return d / f"{name}.net", d / f"{name}.parts.json"

    def constraints_path(self, pid: str) -> Path:
        net, _ = self.paths(pid)
        return net.with_suffix(".constraints.json")

    def create(self, name: str, text: str, source: str, parts_text: str | None = None) -> dict:
        if not isinstance(text, str) or not text.strip():
            raise UserError("the netlist is empty")
        if len(text.encode("utf-8")) > MAX_NETLIST_BYTES:
            raise UserError(f"the netlist is larger than {MAX_NETLIST_BYTES // 1024 // 1024} MB")
        try:
            nl = parse_kicad_netlist(text)
        except Exception as exc:
            raise UserError(f"not a KiCad S-expression netlist: {exc}") from None
        if not nl.components:
            raise UserError("the netlist has no components")
        name = safe_name(name)
        pid = f"{name[:30]}-{secrets.token_hex(3)}"
        d = self.root / pid
        d.mkdir()
        (d / f"{name}.net").write_text(text, encoding="utf-8")
        if parts_text is not None:
            (d / f"{name}.parts.json").write_text(parts_text, encoding="utf-8")
        meta = {"id": pid, "name": name, "source": source, "created": time.time(),
                "options": dict(DEFAULT_OPTIONS, title=name), "last_run": None}
        (d / "project.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return self.summary(pid)

    def create_from_example(self, example: str) -> dict:
        ex = {e["name"] for e in list_examples()}
        if example not in ex:
            raise UserError(f"unknown example {example!r}")
        net = EXAMPLES_DIR / f"{example}.net"
        parts = net.with_suffix(".parts.json")
        return self.create(example, net.read_text(encoding="utf-8"), f"example:{example}",
                           parts.read_text(encoding="utf-8") if parts.exists() else None)

    def list(self) -> list[dict]:
        out = []
        for d in sorted(self.root.iterdir()):
            if (d / "project.json").is_file() and PROJECT_ID.match(d.name):
                try:
                    out.append(self.summary(d.name))
                except Exception:
                    continue
        return sorted(out, key=lambda p: -p["created"])

    def summary(self, pid: str) -> dict:
        meta = self._meta(pid)
        net, parts = self.paths(pid)
        nl = load_netlist(net)
        return {"id": pid, "name": meta["name"], "source": meta["source"],
                "created": meta["created"], "parts": len(nl.components),
                "nets": len(nl.nets), "has_parts_file": parts.exists(),
                "options": meta["options"], "last_run": meta.get("last_run")}

    def delete(self, pid: str) -> None:
        shutil.rmtree(self._dir(pid))

    # ------------------------------------------------------------ parts
    def parts(self, pid: str, infer_mode: str | None = None, reinfer: bool = False) -> dict:
        """The parts table. Missing entries are inferred first (like `perfboard infer`);
        with infer_mode given, inference runs again (reinfer: untouched entries only)."""
        net, path = self.paths(pid)
        nl = load_netlist(net)
        messages: list[str] = []
        status: dict[str, str] = {}
        if infer_mode or not path.exists() or self._missing_refs(nl, path):
            mode = infer_mode or "heuristic"
            if mode not in ("auto", "heuristic", "claude"):
                raise UserError(f"unknown inference mode {mode!r}")
            if mode == "claude" and not claude_status()["usable"]:
                raise UserError("Claude inference needs ANTHROPIC_API_KEY in the server's "
                                "environment and the anthropic package installed")
            _, status = resolve_parts(nl, path, make_inferrer(mode, log=messages.append),
                                      reinfer=reinfer)
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = []
        for d in data.get("parts", []):
            comp = nl.components.get(d["ref"])
            if comp is None:
                continue
            row = {k: v for k, v in d.items() if not k.startswith("_")}
            row["netlist"] = {"value": comp.value, "symbol": f"{comp.lib}:{comp.part}".strip(":"),
                              "description": comp.description, "footprint": comp.footprint,
                              "pins": comp.pins}
            row["status"] = status.get(d["ref"], "file")
            rows.append(row)
        return {"parts": rows, "messages": [redact(m) for m in messages],
                "kinds": list(KINDS), "packages": list(PACKAGES), "help": HELP}

    @staticmethod
    def _missing_refs(nl, path: Path) -> bool:
        try:
            refs = {d["ref"] for d in json.loads(path.read_text(encoding="utf-8"))["parts"]}
        except Exception:
            return True
        return bool(set(nl.components) - refs)

    def save_parts(self, pid: str, edits: list[dict]) -> dict:
        """Apply the user's edits to the parts file. Same format as the CLI's, and the same
        rule: a changed entry is detected (source becomes "user") and always wins."""
        if not isinstance(edits, list):
            raise UserError("expected a list of parts")
        net, path = self.paths(pid)
        nl = load_netlist(net)
        self.parts(pid)  # make sure every component has an entry
        data = json.loads(path.read_text(encoding="utf-8"))
        by_ref = {d["ref"]: d for d in data["parts"]}
        errors = []
        for e in edits:
            if not isinstance(e, dict) or e.get("ref") not in by_ref:
                errors.append(f"unknown part {e.get('ref') if isinstance(e, dict) else e!r}")
                continue
            ref = e["ref"]
            merged = dict(by_ref[ref])
            try:
                for k in EDITABLE:
                    if k in e:
                        merged[k] = _coerce(k, e[k], _FIELD_TYPES[k])
                if merged.get("package") not in ("axial",):
                    merged["span_options"] = []
                if not merged.get("lead_span_mm"):
                    merged.pop("lead_span_mm", None)   # [] = the default range
                PartSpec.from_dict(merged)  # validates
            except (UserError, ValueError, TypeError) as exc:
                errors.append(f"{ref}: {exc}" if not str(exc).startswith(ref) else str(exc))
                continue
            by_ref[ref] = merged
        if errors:
            raise UserError("; ".join(errors))
        data["parts"] = [by_ref[d["ref"]] for d in data["parts"]]
        data.setdefault("_help", HELP)
        path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        resolve_parts(nl, path, make_inferrer("heuristic"))  # normalise: marks edits as "user"
        return self.parts(pid)

    def reset_part(self, pid: str, ref: str) -> dict:
        """Forget an entry (and any edits to it): it is inferred again by the heuristic."""
        _, path = self.paths(pid)
        data = json.loads(path.read_text(encoding="utf-8"))
        if ref not in {d["ref"] for d in data["parts"]}:
            raise NotFound(f"no part {ref!r}")
        data["parts"] = [d for d in data["parts"] if d["ref"] != ref]
        path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        return self.parts(pid)

    # ------------------------------------------------------------ options
    def save_options(self, pid: str, opts: dict) -> dict:
        meta = self._meta(pid)
        meta["options"] = validate_options(opts)
        self._save_meta(pid, meta)
        return meta["options"]

    def cli_args(self, pid: str, outdir: Path, report: Path) -> list[str]:
        """`perfboard layout` arguments for the project's saved options."""
        o = self._meta(pid)["options"]
        net, parts = self.paths(pid)
        args = ["layout", str(net), "--parts", str(parts), "-o", str(outdir),
                "--report", str(report), "-v", "--seeds", str(o["seeds"]),
                "--effort", str(o["effort"]), "--inference", o["inference"]]
        if o["time_limit"]:
            args += ["--time-limit", str(o["time_limit"])]
        for flag in ("no_bus", "no_rotate", "allow_oversize", "allow_unrouted"):
            if o.get(flag):
                args.append("--" + flag.replace("_", "-"))
        if o["max_size"]:
            args += ["--max-size", o["max_size"]]
        elif o["max_size_mm"]:
            args += ["--max-size-mm", o["max_size_mm"]]
        if o["title"]:
            args.append("--title=" + o["title"])  # "=" form: a title may start with "-"
        cons = self.constraints_path(pid)
        args += ["--constraints", str(cons)] if cons.is_file() else ["--no-constraints"]
        return args

    # ------------------------------------------------------------ placement constraints
    def _constraints(self, pid: str) -> Constraints:
        try:
            return load_constraints(self.constraints_path(pid)) \
                if self.constraints_path(pid).is_file() else Constraints()
        except ConstraintError as exc:   # a hand-broken file: show it, start from nothing
            c = Constraints()
            c.source = "error: " + "; ".join(exc.messages)
            return c

    def max_size(self, pid: str) -> tuple[int, int] | None:
        o = self._meta(pid)["options"]
        if o.get("max_size"):
            return parse_size(o["max_size"])
        if o.get("max_size_mm"):
            return parse_size(o["max_size_mm"], mm=True)
        return None

    def placement(self, pid: str) -> dict:
        """Everything the Placement tab draws: each part's footprint in the 4 rotations
        (pads relative to pad 1, body shape), the saved constraints, conflicts found by the
        same check as the CLI's, the board size to show, and where the last run put parts."""
        net, _ = self.paths(pid)
        nl = load_netlist(net)
        self.parts(pid)   # every component has a parts-file entry
        _, parts_path = self.paths(pid)
        specs, _ = resolve_parts(nl, parts_path, make_inferrer("heuristic"))
        cons = self._constraints(pid)
        file_error = cons.source[7:] if cons.source.startswith("error: ") else ""
        try:
            shown = apply_to_specs(specs, cons)
        except ConstraintError:
            shown = specs
        rows = []
        for ref, comp in nl.components.items():
            spec = shown[ref]
            geom = []
            for rot in range(4):
                pp = PlacedPart(ref, spec, 0, 0, rot)
                geom.append({"pads": [[k, x, y] for k, (x, y) in pp.pads().items()],
                             "body": list(pp.shape())})
            rows.append({"ref": ref, "value": comp.value, "kind": spec.kind,
                         "package": spec.package, "span": spec.span,
                         "span_choices": specs[ref].span_choices(),
                         "axial": spec.package == "axial", "geom": geom})
        max_size = self.max_size(pid)
        conflicts = [file_error] if file_error else validate(cons, nl, specs, max_size)
        result = None
        try:
            _, _, data, layout = self._loaded(pid, None)
            result = {"job": self._meta(pid).get("last_result"), "width": layout.width,
                      "height": layout.height,
                      "parts": {r: {"x": pp.x, "y": pp.y, "rot": pp.rot * 90, "span": pp.spec.span,
                                    "pads": [[k, x, y] for k, (x, y) in pp.pads().items()],
                                    "body": list(pp.shape())} for r, pp in layout.parts.items()}}
        except (NotFound, OSError, ValueError, KeyError):
            result = None
        if max_size:
            board = {"width": max_size[0], "height": max_size[1], "source": "maximum size option"}
        elif result:
            board = {"width": result["width"], "height": result["height"], "source": "last result"}
        else:
            board = {"width": 16, "height": 12, "source": "default (no result yet)"}
        return {"constraints": {r: c.to_dict() for r, c in cons.parts.items() if not c.is_empty()},
                "parts": rows, "conflicts": conflicts, "board": board, "max_size": max_size,
                "result": result, "help": CONSTRAINTS_HELP,
                "file": self.constraints_path(pid).name if self.constraints_path(pid).is_file() else None}

    def save_constraints(self, pid: str, parts: dict) -> dict:
        """Write the constraints file (the CLI's format). Malformed entries and unknown parts
        are refused; conflicts (overlaps, out of bounds...) are saved and reported, so they
        can be fixed one at a time."""
        if not isinstance(parts, dict):
            raise UserError('expected {"parts": {"REF": {...}}}')
        net, _ = self.paths(pid)
        nl = load_netlist(net)
        unknown = sorted(set(parts) - set(nl.components))
        if unknown:
            raise UserError(f"unknown part(s): {', '.join(unknown)}")
        try:
            cons = parse_constraints({"parts": parts})
        except ConstraintError as exc:
            raise UserError("; ".join(exc.messages)) from None
        path = self.constraints_path(pid)
        if cons:
            save_constraints(cons, path)
        elif path.is_file():
            path.unlink()   # nothing constrained: no file, exactly like a fresh project
        return self.placement(pid)

    # ------------------------------------------------------------ manual editor
    def editor_layout_path(self, pid: str) -> Path:
        net, _ = self.paths(pid)
        return net.with_suffix(".layout.json")

    def editor(self, pid: str) -> dict:
        """What the manual editor needs: the netlist, each part's physical data (the parts
        file, inferred first if needed), the layout saved by the editor if any, and whether an
        automatic result exists (the page can load it to continue by hand)."""
        net, parts_path = self.paths(pid)
        nl = load_netlist(net)
        self.parts(pid)
        specs, _ = resolve_parts(nl, parts_path, make_inferrer("heuristic"))
        saved = None
        f = self.editor_layout_path(pid)
        if f.is_file():
            try:
                saved = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                saved = None
        try:
            self._run_dir(pid)
            has_result = (self._run_dir(pid) / "layout.json").is_file()
        except NotFound:
            has_result = False
        ms = self.max_size(pid)
        return {"name": self._meta(pid)["name"], "netlist": nl.to_dict(),
                "specs": {r: s.to_dict() for r, s in specs.items()}, "layout": saved,
                "file": f.name, "has_result": has_result,
                "board": {"width": ms[0], "height": ms[1]} if ms else {"width": 20, "height": 14}}

    def save_editor_layout(self, pid: str, layout: dict) -> dict:
        """Save the editor's layout (the planner's layout.json format) next to the netlist and
        check it with the Python checker, against the netlist reduced to the placed parts."""
        from ..checker import check
        if not isinstance(layout, dict):
            raise UserError('expected {"layout": {...}}')
        net, _ = self.paths(pid)
        nl = load_netlist(net)
        try:
            lay = layout_from_dict(layout)
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise UserError(f"not a valid layout: {type(exc).__name__}: {exc}") from None
        if not (1 <= lay.width <= 200 and 1 <= lay.height <= 200):
            raise UserError("board size must be between 1 and 200 holes")
        unknown = sorted(set(lay.parts) - set(nl.components))
        if unknown:
            raise UserError(f"part(s) not in the netlist: {', '.join(unknown)}")
        res = check(lay, nl.restricted(lay.parts))
        unplaced = sorted(set(nl.components) - set(lay.parts))
        data = dict(layout, check={"ok": res.ok, "lines": res.lines()})
        self.editor_layout_path(pid).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        return {"saved": self.editor_layout_path(pid).name, "ok": res.ok,
                "complete": res.ok and not unplaced, "unplaced": unplaced, "lines": res.lines()}

    # ------------------------------------------------------------ runs
    def new_run_dir(self, pid: str, job_id: str) -> Path:
        d = self._dir(pid) / "runs" / job_id
        d.mkdir(parents=True)
        return d

    def finish_run(self, pid: str, job_id: str, state: str) -> None:
        """Remember the run; keep the outputs of only the newest run that wrote any."""
        meta = self._meta(pid)
        runs = self._dir(pid) / "runs"
        rdir = runs / job_id
        wrote = (rdir / "layout.json").is_file()
        meta["last_run"] = {"job": job_id, "state": state, "has_result": wrote,
                            "finished": time.time()}
        if wrote:
            meta["last_result"] = job_id
        keep = {job_id, meta.get("last_result")}
        for d in runs.iterdir():
            if d.name not in keep:
                shutil.rmtree(d, ignore_errors=True)
        self._save_meta(pid, meta)

    def _run_dir(self, pid: str, job_id: str | None = None) -> Path:
        meta = self._meta(pid)
        job_id = job_id or meta.get("last_result")
        if not job_id or not PROJECT_ID.match(job_id):
            raise NotFound("no layout yet: run one first")
        d = self._dir(pid) / "runs" / job_id
        if not d.is_dir():
            raise NotFound("no such run")
        return d

    def run_file(self, pid: str, name: str, job_id: str | None = None) -> tuple[Path, str]:
        if name not in OUTPUT_FILES:
            raise NotFound("no such file")
        f = self._run_dir(pid, job_id) / name
        if not f.is_file():
            raise NotFound("no such file")
        return f, OUTPUT_FILES[name]

    def report(self, pid: str, job_id: str) -> dict | None:
        f = self._dir(pid) / "runs" / job_id / "report.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None

    def _loaded(self, pid: str, job_id: str | None):
        d = self._run_dir(pid, job_id)
        net, _ = self.paths(pid)
        nl = load_netlist(net)
        data = json.loads((d / "layout.json").read_text(encoding="utf-8"))
        return d, nl, data, layout_from_dict(data)

    def result(self, pid: str, job_id: str | None = None) -> dict:
        d, nl, data, layout = self._loaded(pid, job_id)
        report = json.loads((d / "report.json").read_text(encoding="utf-8")) \
            if (d / "report.json").is_file() else {}
        steps = build_steps(layout, nl)
        return {
            "job": d.name, "title": report.get("title", self._meta(pid)["name"]),
            "stats": data["stats"], "check": data["check"],
            "check_lines": report.get("check", {}).get("lines", []),
            "report": report,
            "board_mm": [round(layout.width * PITCH_MM, 1), round(layout.height * PITCH_MM, 1)],
            "parts": [{"ref": p["ref"], "x": p["x"], "y": p["y"], "rot": p["rot"],
                       "value": nl.components[p["ref"]].value if p["ref"] in nl.components else "",
                       "package": p["spec"]["package"], "span": p["spec"]["span"]}
                      for p in data["parts"]],
            "steps": [{"n": i + 1, "title": s.title, "lines": s.lines, "side": s.side,
                       "phase": s.phase, "has_snapshot": s.phase not in ("prepare", "test")}
                      for i, s in enumerate(steps)],
            "files": [n for n in OUTPUT_FILES if (d / n).is_file()],
        }

    def snapshot(self, pid: str, n: int, job_id: str | None = None) -> str:
        _, nl, _, layout = self._loaded(pid, job_id)
        steps = build_steps(layout, nl)
        if not 1 <= n <= len(steps):
            raise NotFound("no such step")
        svg = step_snapshot(layout, nl, steps, n - 1, scale=1.0)
        if not svg:
            raise NotFound("this step has no snapshot")
        return svg


def validate_options(opts: dict) -> dict:
    """Layout options from the form, checked the way the CLI would."""
    if not isinstance(opts, dict):
        raise UserError("expected an object of options")
    o = dict(DEFAULT_OPTIONS)
    unknown = set(opts) - set(o)
    if unknown:
        raise UserError(f"unknown option(s): {', '.join(sorted(unknown))}")
    o.update(opts)

    def whole(name, lo, hi):
        v = o[name]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or not lo <= v <= hi:
            raise UserError(f"{name.replace('_', ' ')} must be a whole number from {lo} to {hi}")
        o[name] = int(v)

    whole("seeds", 1, 64)
    whole("effort", 1, 20)
    if o["time_limit"] in ("", 0):
        o["time_limit"] = None
    if o["time_limit"] is not None:
        v = o["time_limit"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 3600:
            raise UserError("time limit must be between 1 and 3600 seconds (or empty)")
    for b in ("no_bus", "no_rotate", "allow_oversize", "allow_unrouted"):
        if not isinstance(o[b], bool):
            raise UserError(f"{b} must be true or false")
    for k in ("max_size", "max_size_mm", "title"):
        if not isinstance(o[k], str):
            raise UserError(f"{k} must be text")
        o[k] = o[k].strip()
    if o["max_size"] and o["max_size_mm"]:
        raise UserError("give the maximum size either in holes or in millimetres, not both")
    for k, mm in (("max_size", False), ("max_size_mm", True)):
        if o[k]:
            try:
                parse_size(o[k], mm=mm)
            except Exception as exc:
                raise UserError(f"maximum size: {exc}") from None
    o["title"] = re.sub(r"[\x00-\x1f]", " ", o["title"])[:80]
    if o["inference"] not in ("auto", "heuristic", "claude"):
        raise UserError("inference must be auto, heuristic or claude")
    return o
