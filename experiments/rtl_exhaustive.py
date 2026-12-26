#!/usr/bin/env python3
"""Every angle and every pair of operands through both Table 1 rotation units (Verilator).

The folded unit (cordic2_t1, ARCH = 1), the direct unit (cordic2_mr, ARCH = 0) and the arithmetic of the
paper's Table 1, written down once more in C++ (sim/verilator/rotation.cpp), must agree on all 3 * 2^(2W)
inputs.  With this, the two units are equal for these word lengths; no input is left out.

    python3 experiments/rtl_exhaustive.py            # W = 8, 10, 12, 14 -> results/rtl_exhaustive.json (some minutes)
    python3 experiments/rtl_exhaustive.py --quick    # W = 8, and every 97th pair for W = 14
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor

from common import ROOT, args, need, run, verilate, versions, write


def main() -> int:
    a = args(__doc__)
    need("verilator")
    src = [ROOT / "rtl" / f for f in ("cordic2_t1.v", "cordic2_mr.v", "dct8_adders.v", "dct8_round.v")] + [ROOT / "sim" / "verilator" / "rotation_pair.v"]
    jobs = [(8, 1), (14, 97)] if a.quick else [(8, 1), (10, 1), (12, 1), (14, 1)]
    exes = [verilate("rotation_pair", src, "rotation.cpp", {"W": w}, [f"W={w}"]) for w, _ in jobs]
    with ThreadPoolExecutor(2) as ex:
        outs = list(ex.map(lambda j: run([j[0], j[1][1]], check=False).stdout, zip(exes, jobs)))
    rows, bad = [], 0
    for (w, step), out in zip(jobs, outs):
        n, wrong = map(int, re.search(r"pairs (\d+) wrong (\d+)", out).groups())
        rows.append({"w": w, "every": step, "inputs": n, "wrong": wrong})
        bad += wrong
        print(f"W = {w:2d}: {n:>13,} inputs{'' if step == 1 else f' (every {step}th)'}, {wrong} wrong", flush=True)
    print(f"total: {sum(r['inputs'] for r in rows):,} inputs, {bad} wrong")
    write(a, "rtl_exhaustive", {"tools": versions("verilator"), "rows": rows})
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
