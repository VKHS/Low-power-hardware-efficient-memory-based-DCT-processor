"""The trace behind the films: every word at its place, with its clocks, its weights and its value."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from dct8 import flowgraph as fg, schedule
from dct8.emit import connections
from dct8.processor import Config, dct8_fixed
from dct8.trace import CELLS, LATENCY, P, follow, recipes

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
CONFIGS = [Config(), Config(w=8, ss=(1, 1, 1)), Config(w=10, ss=(1, 1, 1)), Config(w=12, guard=2, ss=(0, 1, 0), mr_mode="cordic2x"), Config(w=16, mr_mode="cordic2x")]


@pytest.mark.parametrize("cfg", CONFIGS, ids=lambda c: f"w{c.w}{c.mr_mode}")
def test_every_word_equals_the_cycle_accurate_model_in_every_clock(cfg):
    x = np.random.default_rng(cfg.w).integers(-128, 128, (5, 8)).tolist() + [[-128] * 8, [127, -128] * 4]
    tr = follow(x, cfg)                                     # raises at the first difference
    for b, v in enumerate(x):
        assert [tr.word(b, f"Y{k}").raw for k in range(8)] == dct8_fixed(v, cfg)
    assert [w.name for w in tr.outputs[LATENCY:-1]] == [f"Y{k}" for _ in x for k in range(8)]
    assert tr.outputs[LATENCY - 1] is None


def test_the_trace_notices_a_wrong_word():
    from dct8 import machine
    good = machine.bf
    try:
        machine.bf = lambda a, b, s, w: (good(a, b, s, w)[0] + 1, good(a, b, s, w)[1])
        with pytest.raises(AssertionError, match="holds"):
            follow([[1, 2, 3, 4, 5, 6, 7, 8]])
    finally:
        machine.bf = good


def test_recipes_become_the_cosines():
    n = np.arange(8)
    for mode, most in (("table1", 0.013), ("cordic2x", 0.0008)):
        r = recipes(Config(mr_mode=mode))
        for k in range(8):
            exact = (1 if k == 0 else np.sqrt(2)) * np.cos((2 * n + 1) * k * np.pi / 16)
            assert np.abs(r[f"Y{k}"] - exact).max() < most
        assert all(np.count_nonzero(r[f"x{i}"]) == 1 for i in range(8))


def test_a_word_is_read_once_and_leaves_its_place_in_time():
    tr = follow([[3, 1, 4, 1, 5, 9, 2, 6]] * 4)
    jobs = {(j.block, j.op): j for j in tr.jobs}
    for w in tr.words.values():
        if w.op:
            assert w.name in jobs[w.block, w.op].outs and w.born == jobs[w.block, w.op].clock + (1 if fg.OP_BY_NAME[w.op].unit == "BF" else 2)
        assert w.reader == "out" or w.used == jobs[w.block, w.reader].clock
        assert w.used - w.born < P + 1
    for t in range(LATENCY, tr.clocks - P):                 # the steady state repeats every eight clocks, one block later
        if t + P < 4 * P:
            a, b = tr.cells[t], tr.cells[t + P]
            assert {c: w and w.name for c, w in a.items()} == {c: w and w.name for c, w in b.items()}


def test_the_connections_are_those_of_the_trace():
    tr = follow([[1] * 8])
    writes, reads = connections(schedule.build())
    assert {(c, v) for c, l in writes.items() for *_, v in l} == {(w.cell, w.name) for w in tr.words.values() if w.cell}
    assert sorted(v for l in reads.values() for *_, v in l) == sorted(w.name for w in tr.words.values() if w.op or w.name[0] == "x")
    assert set(writes) == set(CELLS)


@pytest.mark.parametrize("script", ["report_clock.py", "report_fpga.py"])
def test_chapters_are_up_to_date(script):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr[-800:]
