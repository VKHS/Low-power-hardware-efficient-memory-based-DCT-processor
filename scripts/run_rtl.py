#!/usr/bin/env python3
"""RTL simulation with Icarus Verilog against every vector set in vectors/manifest.json.

    python3 scripts/run_rtl.py                             # every vector set, all variants
    python3 scripts/run_rtl.py --variant compact --only dct8_t1_w14,dct2d_t1

variant     ARCH  STYLE
compact       1     0     memory with the wires of the schedule, folded Table 1 unit (default of the RTL)
banks         0     0     multi-port memory banks with addresses, behavioural adders
banks-csa     0     1     the same with carry-save compression and a Kogge-Stone adder

Each configuration is compiled with the matching -P parameters.  The self-checking test benches in
sim/ compare every output word bit for bit, and the script exits non-zero if any run does not print PASS.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = {"compact": {"ARCH": 1, "STYLE": 0}, "banks": {"ARCH": 0, "STYLE": 0}, "banks-csa": {"ARCH": 0, "STYLE": 1}}


def simulate(name: str, e: dict, variant: str, build: Path) -> str:
    """PASS or FAIL line of the test bench for one vector set."""
    top = "tb_dct8_core" if e["kind"] == "dct8" else "tb_dct2d_8x8"
    params = dict(e["params"], **VARIANTS[variant], N_STIM=e["n_stim"], N_EXP=e["n_expect"], FIRST_OUT=e["first_out_cycle"])
    exe = build / f"{name}_{variant}.vvp"
    cmd = ["iverilog", "-g2005", "-I", str(ROOT / "rtl"), "-s", top, "-o", str(exe)]
    for k, v in params.items():
        cmd += ["-P", f"{top}.{k}={v}"]
    cmd += sorted(glob.glob(str(ROOT / "rtl" / "*.v"))) + [str(ROOT / "sim" / f"{top}.v")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        return "FAIL: compile\n" + r.stderr[-3000:]
    v = ROOT / "vectors"
    r = subprocess.run(["vvp", "-n", str(exe), f"+stim={v / (name + '_stim.hex')}", f"+expect={v / (name + '_expect.hex')}"],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL"))]
    return lines[-1] if lines else "FAIL: no result\n" + r.stdout[-500:]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", default=",".join(VARIANTS), help="comma-separated: compact, banks, banks-csa")
    ap.add_argument("--only", default=None, help="comma-separated vector names")
    ap.add_argument("--build", default=str(ROOT / "build" / "rtl"))
    a = ap.parse_args()
    for tool in ("iverilog", "vvp"):
        if shutil.which(tool) is None:
            print(f"{tool} not found (install Icarus Verilog)")
            return 2
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    build = Path(a.build)
    build.mkdir(parents=True, exist_ok=True)
    jobs = [(n, v) for n in (a.only.split(",") if a.only else man) for v in a.variant.split(",")]
    with ThreadPoolExecutor(os.cpu_count() or 1) as ex:
        res = list(ex.map(lambda j: simulate(j[0], man[j[0]], j[1], build), jobs))
    for (n, v), r in zip(jobs, res):
        print(f"{n:14s} {v:9s}: {r}")
    bad = [f"{n}/{v}" for (n, v), r in zip(jobs, res) if not r.startswith("PASS")]
    print("ALL PASS" if not bad else f"FAILED: {', '.join(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
