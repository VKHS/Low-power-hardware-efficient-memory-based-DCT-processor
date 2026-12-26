#!/usr/bin/env python3
"""Random blocks, gaps, pauses and resets through both architectures of the RTL (Verilator).

ARCH = 1 and ARCH = 0 run side by side.  All outputs must be equal in every clock, and with the
micro-rotations of Table 1 every coefficient must equal the transform written down once more in C++
(sim/verilator/stress.cpp).  One block in eight is a gap, ce stops the processor in one clock of sixteen,
one block in eight has only the values -128 and 127, and now and then a reset interrupts everything.

    python3 experiments/rtl_stress.py            # -> results/rtl_stress.json
    python3 experiments/rtl_stress.py --quick
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor

from common import ROOT, args, need, rtl, run, verilate, versions, write


def main() -> int:
    a = args(__doc__)
    need("verilator")
    clocks = 1_000_000 if a.quick else 40_000_000
    jobs = [(8, 1, 0), (10, 1, 0), (12, 0, 0), (14, 0, 0), (16, 0, 0), (14, 0, 1)]
    if a.quick:
        jobs = [(10, 1, 0), (14, 0, 0)]
    src = [*rtl(), ROOT / "sim" / "verilator" / "core_pair.v"]
    exes = [verilate("core_pair", src, "stress.cpp", {"W": w, "SS": s, "MR_MODE": m}, [f"W={w}", f"SS={s}", f"MR_MODE={m}"]) for w, s, m in jobs]
    with ThreadPoolExecutor(2) as ex:
        outs = list(ex.map(lambda j: run([j[1], clocks, j[0] + 1], check=False).stdout, enumerate(exes)))
    rows, bad = [], 0
    for (w, s, m), out in zip(jobs, outs):
        words, blocks, pauses, resets, wrong = map(int, re.search(r"words (\d+) blocks (\d+) pauses (\d+) resets (\d+) wrong (\d+)", out).groups())
        rows.append({"w": w, "safe_scaling": s, "mode": ("table1", "cordic2x")[m], "clocks": clocks, "words": words, "blocks": blocks, "pauses": pauses, "resets": resets, "wrong": wrong})
        bad += wrong
        print(f"W = {w:2d} {('Table 1', 'CORDIC-II')[m]:9s}: {words:>11,} words, {pauses:,} pauses, {resets} resets, {wrong} wrong", flush=True)
    print(f"total: {sum(r['words'] for r in rows):,} words, {bad} wrong")
    write(a, "rtl_stress", {"tools": versions("verilator"), "rows": rows})
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
