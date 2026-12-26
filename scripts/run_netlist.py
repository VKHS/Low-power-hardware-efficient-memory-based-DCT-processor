#!/usr/bin/env python3
"""Synthesis check: every configuration is built with Yosys and its netlist runs the vectors.

    python3 scripts/run_netlist.py                  # all vector sets
    python3 scripts/run_netlist.py --only dct2d_t1_w10

The parameters are set from outside the code (``hierarchy -chparam``), as synthesis scripts do.  Some
tools then treat them as unsigned, so a word length that is right in RTL simulation can still give a
wrong circuit.  The test benches of sim/ compare every output word of the netlist bit for bit.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def netlist(top: str, params: dict, out: Path) -> str:
    """Gate-level Verilog of ``top`` with these parameters; the module keeps its name."""
    rtl = " ".join(sorted(glob.glob(str(ROOT / "rtl" / "*.v"))))
    ch = " ".join(f"-chparam {k} {v}" for k, v in params.items())
    script = (f"read_verilog -I {ROOT / 'rtl'} {rtl}; hierarchy -top {top} {ch}; synth -flatten; opt_clean -purge; "
              f"rename -top {top}; write_verilog -noattr {out}")
    r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True)
    return "" if r.returncode == 0 else (r.stderr or r.stdout)[-1500:]


def check(name: str, e: dict, build: Path, arch: int = 1) -> str:
    """PASS or FAIL line of the test bench on the netlist of one vector set."""
    top = "dct8_core" if e["kind"] == "dct8" else "dct2d_8x8"
    params, net, exe = dict(e["params"], STYLE=0, ARCH=arch), build / f"{name}_{arch}.v", build / f"{name}_{arch}.vvp"
    err = netlist(top, params, net)
    if err:
        return "FAIL: synthesis\n" + err
    # a netlist has no parameters: the bench keeps its own and names the module without them
    bench, n = re.subn(r"#\(\.B_IN.*?\)\)\s*dut", "dut", (ROOT / "sim" / f"tb_{top}.v").read_text(), flags=re.S)
    assert n == 1, "the test bench has changed"
    tb = build / f"{name}_{arch}_tb.v"
    tb.write_text(bench)
    cmd = ["iverilog", "-g2005", "-s", f"tb_{top}", "-o", str(exe)]
    for k, v in dict(params, N_STIM=e["n_stim"], N_EXP=e["n_expect"], FIRST_OUT=e["first_out_cycle"]).items():
        cmd += ["-P", f"tb_{top}.{k}={v}"]
    r = subprocess.run([*cmd, str(net), str(tb)], capture_output=True, text=True)
    if r.returncode:
        return "FAIL: compile\n" + r.stderr[-1500:]
    v = ROOT / "vectors"
    r = subprocess.run(["vvp", "-n", str(exe), f"+stim={v / (name + '_stim.hex')}", f"+expect={v / (name + '_expect.hex')}"],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL"))]
    return lines[-1] if lines else "FAIL: no result\n" + r.stdout[-500:]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated names of vector sets")
    ap.add_argument("--arch", type=int, default=1, help="1: compact (default), 0: multi-port banks")
    ap.add_argument("--build", default=str(ROOT / "build" / "netlist"))
    a = ap.parse_args()
    for tool in ("yosys", "iverilog", "vvp"):
        if shutil.which(tool) is None:
            print(f"{tool} not found")
            return 2
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    names = a.only.split(",") if a.only else list(man)
    build = Path(a.build)
    build.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(os.cpu_count() or 1) as ex:
        res = list(ex.map(lambda n: check(n, man[n], build, a.arch), names))
    for n, r in zip(names, res):
        print(f"{n:14s} netlist: {r}")
    bad = [n for n, r in zip(names, res) if not r.startswith("PASS")]
    print("ALL PASS" if not bad else f"FAILED: {', '.join(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
