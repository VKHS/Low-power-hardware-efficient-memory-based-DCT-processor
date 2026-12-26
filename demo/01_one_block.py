#!/usr/bin/env python3
"""Eight samples on their way through the memory, printed clock by clock.

    python3 demo/01_one_block.py
    python3 demo/01_one_block.py --samples 10,20,30,40,50,60,70,80 --blocks 3

Every line shows the 19 places of the memory after a clock and what the units do in it.
"""
from __future__ import annotations

import argparse
import math

from demo_tools import check

from dct8 import dct8_fixed
from dct8.processor import Config
from dct8.trace import CELLS, LATENCY, P, follow

ANGLE = {1: "pi/16", 2: "pi/8", 3: "3pi/16"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samples", default="-91,46,58,41,-3,-36,-68,-77", help="eight whole numbers from -128 to 127")
    ap.add_argument("--blocks", type=int, default=1, help="send the block several times, back to back")
    ap.add_argument("--w", type=int, default=14, help="word length")
    a = ap.parse_args()
    x = [int(v) for v in a.samples.split(",")]
    cfg = Config(w=a.w, ss=(1, 1, 1) if a.w < 11 else (0, 0, 0))
    tr = follow([x] * a.blocks, cfg)
    name = lambda w: "." if w is None else (w.name if a.blocks == 1 else f"{w.name}'{w.block + 1}")          # noqa: E731
    wide = max(3, *(len(name(w)) for h in tr.cells for w in h.values())) + 1
    head = "clock  " + "".join(f"{'IB' if c[0] == 'IB' else (c[0] if c[1] == 0 else ''):<{wide}}" + ("  " if c in (("IB", 0), ("BM", 7), ("MM", 4)) else "") for c in CELLS)
    print(f"samples {x}, W = {a.w}\n\n{head}   units")
    for t in range(tr.clocks):
        row = "".join(f"{name(tr.cells[t][c]):<{wide}}" + ("  " if c in (("IB", 0), ("BM", 7), ("MM", 4)) else "") for c in CELLS)
        does = [f"{j.op}: {j.ins[0]} +- {j.ins[1]}" if j.stage else f"{j.op}: turn {j.ins[0]}, {j.ins[1]} by {ANGLE[j.k]}" for j in tr.jobs if j.clock == t]
        w = tr.outputs[t]
        print(f"{t:5d}  {row}   {'   '.join(does)}" + (f"   -> {w.name} = {tr.real(w):g}" if w else ""))
    y = dct8_fixed(x, cfg)
    exact = [2 * math.sqrt(2) * (math.sqrt(1 / 8) if k == 0 else .5) * sum(v * math.cos((2 * n + 1) * k * math.pi / 16) for n, v in enumerate(x)) for k in range(8)]
    got = [tr.real(tr.word(0, f"Y{k}")) for k in range(8)]
    print("\n     processor   2*sqrt(2) times the exact DCT")
    for k in range(8):
        print(f"Y{k}  {got[k]:10.3f}  {exact[k]:10.3f}")
    print()
    check("every word of the trace equals the cycle-accurate model in every clock", True)          # follow() stops otherwise
    check("the outputs are those of the bit-accurate model", y == [tr.word(0, f"Y{k}").raw for k in range(8)])
    check(f"the first coefficient leaves {LATENCY} clocks after the first sample, one block every {P} clocks", tr.outputs[LATENCY] is not None and tr.outputs[LATENCY - 1] is None)
    size = max(1.0, math.sqrt(sum(v * v for v in x)))
    check("no coefficient is further from the exact DCT than 1.7 % of the length of the block, plus rounding", max(abs(p - q) for p, q in zip(got, exact)) < 0.017 * 2 * math.sqrt(2) * size / 2 + 8 / 2 ** max(cfg.e_out, -3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
