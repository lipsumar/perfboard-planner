"""Maximum board size: a hard limit, either orientation, clear failure."""
from pathlib import Path

import pytest

from perfboard.cli import main, parse_size
from perfboard.infer import HeuristicInferrer, resolve_parts
from perfboard.netlist import load_netlist
from perfboard.placement import oversize
from perfboard.planner import plan

EX = Path(__file__).resolve().parent.parent / "examples"


def _load(name):
    nl = load_netlist(EX / f"{name}.net")
    specs, _ = resolve_parts(nl, EX / f"{name}.parts.json", HeuristicInferrer())
    return nl, specs


def test_parse_size_holes_and_mm():
    assert parse_size("20x30") == (20, 30)
    assert parse_size("50x70", mm=True) == (19, 27)     # 50 / 2.54 = 19.7 -> 19
    assert parse_size("25.4x25.4", mm=True) == (10, 10)
    with pytest.raises(Exception):
        parse_size("20")
    with pytest.raises(Exception):
        parse_size("2.5x3")


def test_oversize_counts_both_orientations():
    assert oversize((12, 9), (10, 13)) == 0
    assert oversize((12, 9), (10, 13), rotate=False) == 2
    assert oversize((12, 9), (11, 8)) == 2


def test_fits_inside_the_limit():
    nl, specs = _load("led_resistor")
    res = plan(nl, specs, seeds=3, steps=12, effort=1, max_size=(5, 8), rotate=False)
    assert res.fits and res.check.ok, res.reason
    assert res.layout.width <= 5 and res.layout.height <= 8 and not res.rotated


def test_rotated_orientation_is_accepted_and_reported():
    nl, specs = _load("led_resistor")
    res = plan(nl, specs, seeds=3, steps=12, effort=1, max_size=(8, 5))
    assert res.fits and res.check.ok, res.reason
    W, H = res.layout.width, res.layout.height
    assert (W <= 8 and H <= 5) or (W <= 5 and H <= 8)
    assert res.rotated == (not (W <= 8 and H <= 5))
    fixed = plan(nl, specs, seeds=3, steps=12, effort=1, max_size=(8, 5), rotate=False)
    if fixed.fits:
        assert fixed.layout.width <= 8 and fixed.layout.height <= 5 and not fixed.rotated


def test_does_not_fit_fails_clearly():
    nl, specs = _load("led_resistor")
    res = plan(nl, specs, seeds=2, steps=6, effort=1, max_size=(2, 2))
    assert not res.fits and res.reason
    assert res.smallest                      # smallest fully routed board seen
    assert res.check.ok                      # best-effort layout is still a legal one


def test_cli_exit_code_and_allow_oversize(tmp_path, capsys):
    out = tmp_path / "o"
    args = ["layout", str(EX / "led_resistor.net"), "--seeds", "2", "--effort", "1", "-o", str(out),
            "--max-size", "2x2"]
    assert main(args) == 3
    assert not (out / "layout.json").exists()
    assert "cannot be laid out within 2x2" in capsys.readouterr().err
    assert main(args + ["--allow-oversize"]) == 0
    assert (out / "layout.json").exists()
    assert main(["layout", str(EX / "led_resistor.net"), "--seeds", "2", "--effort", "1",
                 "-o", str(out), "--max-size-mm", "25x25"]) == 0
    assert "fits the 9x9 limit" in capsys.readouterr().out
