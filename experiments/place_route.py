#!/usr/bin/env python3
"""Clock frequency and area on an Artix-7 after placement and routing with open tools.

    XC7A50T-1 CSG324: Yosys + nextpnr-himbaechel with the timing data of Project X-Ray, the device
    family and speed grade of the paper's XC7A25T-1

Each design sits between registers (experiments/fpga/pnr_top.v) and is placed with five seeds; the table
gives the median, the lowest and the highest clock.  "LUT sites" counts the occupied six-input LUT
positions of the slices, the unit of the "Slice LUTs" line of Vivado; it includes the route-through LUTs
of the carry chains and about five LUTs of the wrapper.

nextpnr-himbaechel is built from source with experiments/fpga/nextpnr_carry_bypass.patch, which lets the
direct operand of a carry chain use the bypass input of the slice, as the device does.  The variable
NEXTPNR_HIMBAECHEL names the executable; without it this experiment is skipped.

    python3 experiments/place_route.py            # -> results/place_route.json
    python3 experiments/place_route.py --quick
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from common import BUILD, ROOT, Rows, args, need, rtl, run, versions, write

FPGA = ROOT / "experiments" / "fpga"
NEXTPNR = os.environ.get("NEXTPNR_HIMBAECHEL", "nextpnr-himbaechel")
MODES = ("table1", "cordic2x")
SEEDS = range(1, 6)


def yosys(tag: str, params: dict, defines=()) -> str:
    out = BUILD / f"{tag}.json"
    src = " ".join(str(p) for p in [*rtl(), FPGA / "pnr_top.v"])
    setp = " ".join(f"-set {k} {v}" for k, v in params.items())
    run(["yosys", "-q", "-p", f"read_verilog {' '.join('-D' + d for d in defines)} -I{ROOT / 'rtl'} {src}; chparam {setp} pnr_top; "
         f"synth_xilinx -family xc7 -flatten -top pnr_top; write_json {out}"])
    return str(out)


def pnr(net: str, tag: str, seed: int, report: bool = False):
    """Places and routes: (MHz, placed netlist, timing report)."""
    placed, rep = BUILD / f"{tag}_s{seed}.placed.json", BUILD / f"{tag}_s{seed}.report.json"
    r = run([NEXTPNR, "--device", "xc7a50tcsg324-1", "-o", f"xdc={FPGA / 'pins.xdc'}", "--json", net, "--router", "router2", "--freq", "330",
             "--seed", seed, "--timing-allow-fail", "--write", placed, *(["--report", rep, "--detailed-timing-report"] if report else [])])
    mhz = float(re.findall(r"Max frequency for clock[^:]*: ([0-9.]+) MHz", r.stderr + r.stdout)[-1])
    return mhz, placed, rep


def count(placed) -> dict:
    cells = next(m for m in json.loads(placed.read_text())["modules"].values() if len(m["cells"]) > 20)["cells"]
    sites, slices, ff = defaultdict(int), set(), 0
    for c in cells.values():
        bel = c["attributes"].get("NEXTPNR_BEL", "")
        if "SLICE" not in bel:
            continue
        s, b = bel.rsplit(".", 1)
        slices.add(s)
        if "LUT" in b:
            sites[s, b[0]] += 1
        ff += "FF" in b
    return {"lut_sites": len(sites), "ff": ff, "slices": len(slices)}


def params(w: int, mode: int, arch: int) -> dict:
    return {"W": w, "SS": int(w < 11), "MR_MODE": mode, "ARCH": arch}


def main() -> int:
    a = args(__doc__)
    need("yosys", NEXTPNR)
    BUILD.mkdir(parents=True, exist_ok=True)
    jobs = [("8-point", w, 0, 1) for w in (8, 10, 12, 14, 16)] + [("8-point", 14, 1, 1), ("8-point", 14, 0, 0), ("8 x 8", 14, 0, 1)]
    if a.quick:
        jobs = jobs[:1]
    tools = versions("yosys", "nextpnr-himbaechel")
    tools["nextpnr-himbaechel"] += " with experiments/fpga/nextpnr_carry_bypass.patch"
    rows = Rows(a, "place_route", ("design", "w", "mode", "arch"), tools)
    for name, w, mode, arch in jobs:
        what = ("multi-port banks", "compact")[arch]
        if rows.known(name, w, MODES[mode], what):
            continue
        tag = re.sub(r"[^a-z0-9]+", "_", f"pnr {name} w{w} m{mode} a{arch}")
        net = yosys(tag, params(w, mode, arch), ["TWOD"] if "x" in name else [])

        def one(seed: int):
            mhz, placed, _ = pnr(net, tag, seed)
            c = count(placed)
            placed.unlink()
            return {"mhz": mhz, **c}
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as ex:
            res = sorted(ex.map(one, (1,) if a.quick else SEEDS), key=lambda r: r["mhz"])
        med = res[len(res) // 2]
        rows.append({"device": "XC7A50T-1", "design": name, "w": w, "mode": MODES[mode], "arch": what, "seeds": len(res),
                     "mhz_median": round(statistics.median(r["mhz"] for r in res), 1), "mhz_min": round(res[0]["mhz"], 1), "mhz_max": round(res[-1]["mhz"], 1),
                     **{k: med[k] for k in ("lut_sites", "ff", "slices")}})
        r = rows[-1]
        print(f"{name:8s} W={w:2d} {MODES[mode]:8s} {what:16s}: {r['mhz_median']:6.1f} MHz ({r['mhz_min']:.1f} ... {r['mhz_max']:.1f}), "
              f"{r['lut_sites']} LUT sites, {r['ff']} FF, {r['slices']} slices", flush=True)
    write(a, "place_route", {"tools": tools, "rows": rows})
    return 0


if __name__ == "__main__":
    sys.exit(main())
