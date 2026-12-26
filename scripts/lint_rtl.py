#!/usr/bin/env python3
"""Verilator lint of the 1-D and 2-D processor over the parameter sets that change the structure.  A warning is an error.

    python3 scripts/lint_rtl.py

Four kinds of warnings are off: files with several small modules, operands that are widened with their sign, control
signals that one of the two architectures does not need, and constants of the schedule that only the test benches read.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFF = [f"-Wno-{k}" for k in ("DECLFILENAME", "WIDTHEXPAND", "UNUSEDSIGNAL", "UNUSEDPARAM")]
SAFE = {"SS1": 1, "SS2": 1, "SS3": 1}
CORE = [{}, {"W": 8, **SAFE}, {"W": 10, **SAFE}, {"W": 16}, {"MR_MODE": 1}, {"W": 12, "G": 2, "SS2": 1, "MR_MODE": 1}]
TWO = [{}, {"MR_MODE": 1}, {"W_ROW": 10, "W_COL": 10, "SS1_ROW": 1, "SS2_ROW": 1, "SS3_ROW": 1}, {"W_ROW": 8, "W_COL": 8, "SS1_ROW": 1, "SS2_ROW": 1, "SS3_ROW": 1}]
TOPS = {"dct8_core": CORE, "dct2d_8x8": TWO}


def main() -> int:
    if shutil.which("verilator") is None:
        print("skipped: Verilator is not installed")
        return 77
    files = [str(p) for p in sorted((ROOT / "rtl").glob("*.v"))]
    bad = n = 0
    for top, sets in TOPS.items():
        for p in sets:
            for arch in (1, 0):
                q = {**p, "ARCH": arch}
                r = subprocess.run(["verilator", "--lint-only", "-Wall", *OFF, f"-I{ROOT / 'rtl'}", "--top-module", top, *(f"-G{k}={v}" for k, v in q.items()), *files],
                                   capture_output=True, text=True)
                n += 1
                if r.returncode or "%Warning" in r.stderr:
                    bad += 1
                    print(f"{top} {q}\n{r.stderr[:2000]}")
    print(f"lint: {n} configurations, {bad} with warnings")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
