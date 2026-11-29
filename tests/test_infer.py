import json
from types import SimpleNamespace

import pytest

from perfboard.infer import ClaudeInferrer, HeuristicInferrer, make_inferrer, resolve_parts
from perfboard.infer.heuristic import infer_heuristic, parse_capacitance
from perfboard.netlist import Component, Netlist, Net


def comp(ref, value, part="", pins=("1", "2"), desc="", fp=""):
    return Component(ref=ref, value=value, part=part, description=desc, footprint=fp, pins=list(pins))


@pytest.mark.parametrize("value,expected", [("10uF", 1e-5), ("100n", 1e-7), ("4u7", 4.7e-6),
                                            ("0.1uF", 1e-7), ("22pF", 2.2e-11), ("330nF", 3.3e-7)])
def test_parse_capacitance(value, expected):
    assert parse_capacitance(value) == pytest.approx(expected)


def test_heuristic_common_parts():
    r = infer_heuristic(comp("R1", "10k", "R"))
    assert (r.package, r.span, r.reach) == ("axial", 4, 4)
    led = infer_heuristic(comp("D2", "LED red", "LED"))
    assert led.kind == "led" and led.package == "radial" and led.polarized
    d = infer_heuristic(comp("D1", "1N4148", "D"))
    assert d.kind == "diode" and d.package == "axial" and d.pin_labels["1"] == "K"
    ce = infer_heuristic(comp("C1", "100uF", "C_Polarized"))
    assert ce.kind == "electrolytic" and ce.polarized
    cc = infer_heuristic(comp("C2", "100nF", "C"))
    assert cc.kind == "capacitor" and not cc.polarized
    q = infer_heuristic(comp("Q1", "BC547", "BC547", pins=("1", "2", "3")))
    assert q.package == "to92" and q.pin_labels == {"1": "C", "2": "B", "3": "E"}
    u = infer_heuristic(comp("U1", "NE555P", "NE555P", pins=[str(i) for i in range(1, 9)]))
    assert (u.package, u.pins, u.reach) == ("dip", 8, 0)
    u2 = infer_heuristic(comp("U2", "LM358", "LM358", pins=["1", "2", "3", "4", "8"]))
    assert u2.package == "dip" and u2.pins == 8   # unused pins: rounded up to DIP-8
    reg = infer_heuristic(comp("U3", "L7805", "L7805", pins=("1", "2", "3")))
    assert reg.package == "to220"
    j = infer_heuristic(comp("J1", "PWR", "Conn_01x02"))
    assert j.package == "sip" and j.reach == 0


def test_footprint_hint_overrides():
    r = infer_heuristic(comp("R1", "1k", "R", fp="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"))
    assert r.span == 3
    u = infer_heuristic(comp("U1", "X", "X", pins=[str(i) for i in range(1, 15)],
                             fp="Package_DIP:DIP-14_W7.62mm"))
    assert u.package == "dip" and u.pins == 14


def test_non_numeric_pins_are_mapped():
    led = infer_heuristic(comp("D1", "LED", "LED", pins=("A", "K")))
    assert sorted(led.pin_map.values()) == ["1", "2"]


def _netlist():
    comps = {"R1": comp("R1", "1k", "R"), "D1": comp("D1", "LED", "LED")}
    return Netlist(comps, [Net("A", [("R1", "2"), ("D1", "2")])])


def test_parts_file_user_edits_win(tmp_path):
    path = tmp_path / "parts.json"
    nl = _netlist()
    specs, status = resolve_parts(nl, path, HeuristicInferrer())
    assert status == {"R1": "inferred", "D1": "inferred"}
    data = json.loads(path.read_text())
    for d in data["parts"]:
        if d["ref"] == "R1":
            d["span"] = 2       # the user stands the resistor up
            d["reach"] = 1
    path.write_text(json.dumps(data))
    # Even with --reinfer and a changed value, the user's edit is kept.
    nl.components["R1"].value = "2k2"
    specs, status = resolve_parts(nl, path, HeuristicInferrer(), reinfer=True)
    assert specs["R1"].span == 2 and specs["R1"].reach == 1
    assert specs["R1"].source == "user"
    assert status["R1"] == "file"


def test_parts_file_stale_entry_is_reinferred(tmp_path):
    path = tmp_path / "parts.json"
    nl = _netlist()
    resolve_parts(nl, path, HeuristicInferrer())
    nl.components["D1"].value = "1N4148"
    nl.components["D1"].part = "D"
    specs, status = resolve_parts(nl, path, HeuristicInferrer())
    assert status["D1"] == "re-inferred" and specs["D1"].kind == "diode"
    assert status["R1"] == "file"


# ---------------------------------------------------------------- Claude (mocked)

class FakeClient:
    """Mimics anthropic.Anthropic().beta.messages.create."""

    def __init__(self, payload=None, exc=None, stop_reason="end_turn"):
        self.calls = []
        self.payload, self.exc, self.stop_reason = payload, exc, stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return SimpleNamespace(stop_reason=self.stop_reason,
                               content=[SimpleNamespace(type="text", text=json.dumps(self.payload))])


def _answer(ref, **over):
    d = {"ref": ref, "kind": "resistor", "package": "axial", "pins": 2, "span": 3, "row_spacing": 3,
         "body_mm": 6.3, "reach": 5, "height": 1, "polarized": False, "pin_labels": [],
         "confidence": "high", "notes": "1/4 W"}
    d.update(over)
    return d


def test_claude_inferrer_uses_answers_and_structured_output():
    client = FakeClient({"parts": [_answer("R1"),
                                   _answer("D1", kind="led", package="radial", span=1, reach=3,
                                           polarized=True, pin_labels=[{"pin": "1", "label": "K"}])]})
    inf = ClaudeInferrer(client=client, log=lambda m: None)
    out = inf.infer(list(_netlist().components.values()))
    assert out["R1"].source == "claude" and out["R1"].span == 3 and out["R1"].reach == 5
    assert out["D1"].pin_labels == {"1": "K"}
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert "R1" in call["messages"][0]["content"]


def test_claude_inferrer_invalid_entry_falls_back_per_component():
    client = FakeClient({"parts": [_answer("R1", package="dip", pins=3)]})  # odd DIP: invalid
    logs = []
    out = ClaudeInferrer(client=client, log=logs.append).infer(list(_netlist().components.values()))
    assert out["R1"].source == "heuristic" and out["D1"].source == "heuristic"
    assert any("R1" in m for m in logs)


@pytest.mark.parametrize("client", [FakeClient(exc=RuntimeError("no network")),
                                    FakeClient({"parts": []}, stop_reason="refusal")])
def test_claude_inferrer_api_failure_falls_back(client):
    out = ClaudeInferrer(client=client, log=lambda m: None).infer(list(_netlist().components.values()))
    assert {s.source for s in out.values()} == {"heuristic"}


def test_make_inferrer_without_key_is_offline(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert isinstance(make_inferrer("auto"), HeuristicInferrer)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert isinstance(make_inferrer("auto"), ClaudeInferrer)
    assert isinstance(make_inferrer("heuristic"), HeuristicInferrer)


def test_unpolarized_capacitor_is_not_electrolytic():
    c = infer_heuristic(comp("C3", "100nF", "C", desc="Unpolarized capacitor"))
    assert c.kind == "capacitor" and not c.polarized
    c = infer_heuristic(comp("C4", "10uF", "C", desc="Polarized capacitor"))
    assert c.kind == "electrolytic"
