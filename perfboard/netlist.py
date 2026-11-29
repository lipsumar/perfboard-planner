"""KiCad netlist (.net, S-expression "export" format) parsing."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------- S-expressions

class SexprError(ValueError):
    pass


def parse_sexpr(text: str):
    """Parse an S-expression into nested Python lists of strings.

    Handles quoted strings with backslash escapes and bare atoms (older KiCad
    versions don't quote values)."""
    tokens = _tokenize(text)
    pos = 0

    def parse():
        nonlocal pos
        if pos >= len(tokens):
            raise SexprError("unexpected end of input")
        tok = tokens[pos]
        pos += 1
        if tok == "(":
            out = []
            while True:
                if pos >= len(tokens):
                    raise SexprError("missing ')'")
                if tokens[pos] == ")":
                    pos += 1
                    return out
                out.append(parse())
        if tok == ")":
            raise SexprError("unexpected ')'")
        return tok[1] if isinstance(tok, tuple) else tok

    result = parse()
    if pos != len(tokens):
        raise SexprError("trailing data after top-level expression")
    return result


def _tokenize(text: str):
    tokens = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c in "()":
            tokens.append(c)
            i += 1
        elif c == '"':
            i += 1
            buf = []
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n:
                    i += 1
                buf.append(text[i])
                i += 1
            if i >= n:
                raise SexprError("unterminated string")
            i += 1
            tokens.append(("str", "".join(buf)))  # quoted: keep as atom even if "(" inside
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            tokens.append(text[i:j])
            i = j
    return tokens


def _children(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def _child(node, name):
    found = _children(node, name)
    return found[0] if found else None


def _value(node, name, default=""):
    c = _child(node, name)
    if c is None or len(c) < 2:
        return default
    return c[1] if isinstance(c[1], str) else default


# ---------------------------------------------------------------- data model

@dataclass
class Component:
    ref: str
    value: str = ""
    lib: str = ""
    part: str = ""
    description: str = ""
    footprint: str = ""          # optional hint only; may be empty
    pins: list[str] = field(default_factory=list)  # pin numbers used/known


@dataclass
class Net:
    name: str
    nodes: list[tuple[str, str]]  # (ref, pin)


@dataclass
class Netlist:
    components: dict[str, Component]
    nets: list[Net]

    def pin_net(self) -> dict[tuple[str, str], str]:
        out = {}
        for net in self.nets:
            for node in net.nodes:
                out[node] = net.name
        return out

    def restricted(self, refs) -> "Netlist":
        """The netlist seen by a partly built board: only the components in `refs`, and each
        net with only their pins (used to check a manual layout before every part is placed)."""
        refs = set(refs)
        return Netlist({r: c for r, c in self.components.items() if r in refs},
                       [Net(n.name, [nd for nd in n.nodes if nd[0] in refs]) for n in self.nets])

    def to_dict(self) -> dict:
        """JSON form for the web editor."""
        return {"components": {r: {"value": c.value, "pins": c.pins, "symbol":
                                   f"{c.lib}:{c.part}".strip(":"), "description": c.description}
                               for r, c in self.components.items()},
                "nets": [{"name": n.name, "nodes": [list(nd) for nd in n.nodes]} for n in self.nets]}

    def routable_nets(self) -> list[Net]:
        """Nets with at least two pins (single-pin nets need no wiring)."""
        return [n for n in self.nets if len(n.nodes) >= 2]


def parse_kicad_netlist(text: str) -> Netlist:
    root = parse_sexpr(text)
    if not isinstance(root, list) or not root or root[0] != "export":
        raise SexprError("not a KiCad netlist: top-level (export ...) expected")

    libpart_pins: dict[tuple[str, str], list[str]] = {}
    libparts = _child(root, "libparts")
    if libparts:
        for lp in _children(libparts, "libpart"):
            pins_node = _child(lp, "pins")
            pins = [_value(p, "num") for p in _children(pins_node, "pin")] if pins_node else []
            libpart_pins[(_value(lp, "lib"), _value(lp, "part"))] = pins

    components: dict[str, Component] = {}
    comps = _child(root, "components")
    for c in _children(comps, "comp") if comps else []:
        ls = _child(c, "libsource")
        lib = _value(ls, "lib") if ls else ""
        part = _value(ls, "part") if ls else ""
        desc = (_value(ls, "description") if ls else "") or _value(c, "description")
        ref = _value(c, "ref")
        if not ref:
            raise SexprError("component without ref")
        components[ref] = Component(
            ref=ref, value=_value(c, "value"), lib=lib, part=part,
            description=desc, footprint=_value(c, "footprint"),
            pins=list(libpart_pins.get((lib, part), [])),
        )

    nets: list[Net] = []
    nets_node = _child(root, "nets")
    for n in _children(nets_node, "net") if nets_node else []:
        nodes = []
        for node in _children(n, "node"):
            ref, pin = _value(node, "ref"), _value(node, "pin")
            if ref not in components:
                raise SexprError(f"net {_value(n, 'name')!r} references unknown component {ref!r}")
            nodes.append((ref, pin))
            if pin not in components[ref].pins:
                components[ref].pins.append(pin)
        nets.append(Net(name=_value(n, "name") or f"N{_value(n, 'code')}", nodes=nodes))

    for comp in components.values():
        comp.pins.sort(key=_pin_sort_key)
    return Netlist(components=components, nets=nets)


def _pin_sort_key(p: str):
    return (0, int(p), "") if p.isdigit() else (1, 0, p)


def load_netlist(path: str | Path) -> Netlist:
    return parse_kicad_netlist(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- writer (for examples/tests)

def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_kicad_netlist(components: list[dict], nets: dict[str, list[tuple[str, str]]],
                        source: str = "hand-written") -> str:
    """Emit a KiCad 'E'-version netlist. components: dicts with ref, value, lib,
    part, description, (footprint). nets: name -> [(ref, pin), ...]."""
    lines = ["(export (version \"E\")",
             f"  (design (source {_q(source)}) (tool \"perfboard-planner example generator\"))",
             "  (components"]
    for c in components:
        fp = f" (footprint {_q(c['footprint'])})" if c.get("footprint") else ""
        lines.append(
            f"    (comp (ref {_q(c['ref'])}) (value {_q(c['value'])}){fp}\n"
            f"      (libsource (lib {_q(c.get('lib', 'Device'))}) (part {_q(c['part'])})"
            f" (description {_q(c.get('description', ''))})))")
    lines.append("  )")
    lines.append("  (nets")
    for code, (name, nodes) in enumerate(nets.items(), start=1):
        lines.append(f"    (net (code {_q(str(code))}) (name {_q(name)})")
        for ref, pin in nodes:
            lines.append(f"      (node (ref {_q(ref)}) (pin {_q(pin)}))")
        lines.append("    )")
    lines.append("  )")
    lines.append(")")
    return "\n".join(lines) + "\n"
