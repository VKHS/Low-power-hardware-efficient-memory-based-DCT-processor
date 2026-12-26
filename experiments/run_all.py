#!/usr/bin/env python3
"""Runs the experiments one after the other and prints which passed.

    python3 experiments/run_all.py                       # all; rewrites results/*.json (about an hour on two cores)
    python3 experiments/run_all.py --quick               # short versions, writes nothing (about two minutes)
    python3 experiments/run_all.py rtl_stress synthesis  # some of them
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALL = ("rtl_exhaustive", "rtl_stress", "synthesis", "place_route", "floorplan")

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("names", nargs="*", choices=[*ALL, []], default=[])
ap.add_argument("--quick", action="store_true")
ap.add_argument("-v", action="store_true", help="show the output of every experiment")
a = ap.parse_args()
bad = 0
for name in a.names or ALL:
    t = time.time()
    r = subprocess.run([sys.executable, str(HERE / f"{name}.py")] + (["--quick"] if a.quick else []), capture_output=True, text=True)
    state = {0: "PASS", 77: "SKIP"}.get(r.returncode, "FAIL")
    note = r.stdout.strip().splitlines()[-1] if state == "SKIP" and r.stdout.strip() else ""
    print(f"{state}  {name:16s} {time.time() - t:7.1f} s  {note}", flush=True)
    if state == "FAIL" or a.v:
        print("\n".join("      " + ln for ln in (r.stdout[-4000:] + r.stderr[-3000:]).splitlines()), flush=True)
    bad += state == "FAIL"
sys.exit(1 if bad else 0)
