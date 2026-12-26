#!/usr/bin/env python3
"""LUTs and flip-flops of the RTL, synthesised with Yosys for the 7-series of the paper's device.

Every design is synthesised out of context and flattened (``synth_xilinx -family xc7``), so the numbers
are cell counts of LUT1-LUT6, FDRE/FDSE, CARRY4 and LUT RAM.  Each netlist that has a vector set is
simulated in Icarus Verilog with the cell models of Yosys and must reproduce every word on the expected
clock.

    python3 experiments/synthesis.py            # -> results/synthesis.json
    python3 experiments/synthesis.py --quick
"""
from __future__ import annotations

import json
import re
import sys

from common import BUILD, ROOT, Rows, args, need, rtl, run, versions, write, yosys_share

MODES = ("table1", "cordic2x")
ARCHS = {1: "compact", 0: "multi-port banks"}
#: (rotation constants, W, safe scaling, guard bits) -> vector set
VECTORS = {(0, 8, (1, 1, 1), 3): "dct8_t1_w8ss", (0, 10, (1, 1, 1), 3): "dct8_t1_w10ss", (0, 14, (0, 0, 0), 3): "dct8_t1_w14",
           (1, 12, (0, 1, 0), 2): "dct8_c2_w12ss", (1, 14, (0, 0, 0), 3): "dct8_c2_w14"}


def synth(top: str, params: dict, extra: str = "") -> tuple[dict, str]:
    """Cell counts and the path of the netlist."""
    need("yosys")
    BUILD.mkdir(parents=True, exist_ok=True)
    tag = "_".join([top] + [f"{k}{v}" for k, v in params.items()])
    stat, net = BUILD / f"{tag}.stat.json", BUILD / f"{tag}.net.v"
    src = " ".join(str(p) for p in rtl())
    setp = " ".join(f"-set {k} {v}" for k, v in params.items())
    run(["yosys", "-q", "-p", f"read_verilog -I{ROOT / 'rtl'} {src}; chparam {setp} {top}; "
         f"synth_xilinx -family xc7 -flatten {extra} -top {top}; tee -q -o {stat} stat -json; write_verilog -noattr {net}"])
    d = json.loads(stat.read_text())["design"]["num_cells_by_type"]
    pick = lambda *pre: sum(v for k, v in d.items() if k.startswith(pre))          # noqa: E731
    return {"lut": pick("LUT"), "ff": pick("FD"), "carry4": d.get("CARRY4", 0), "lut_ram": pick("RAM"), "dsp": pick("DSP"), "muxf": pick("MUXF")}, net


def netlist_passes(net, vectors: str) -> bool:
    """The test bench of the RTL on the netlist, with the 7-series cell models of Yosys."""
    need("iverilog", "vvp")
    e = json.loads((ROOT / "vectors" / "manifest.json").read_text())[vectors]
    top = "dct8_core" if e["kind"] == "dct8" else "dct2d_8x8"
    bench, n = re.subn(r"#\(\.B_IN.*?\)\)\s*dut", "dut", (ROOT / "sim" / f"tb_{top}.v").read_text(), flags=re.S)
    assert n == 1
    tb, exe = BUILD / f"{vectors}_tb.v", BUILD / f"{vectors}_net.vvp"
    tb.write_text(bench)
    cmd = ["iverilog", "-g2012", "-s", f"tb_{top}", "-o", exe]
    for k, v in dict(e["params"], N_STIM=e["n_stim"], N_EXP=e["n_expect"], FIRST_OUT=e["first_out_cycle"]).items():
        cmd += ["-P", f"tb_{top}.{k}={v}"]
    run([*cmd, net, tb, yosys_share() / "xilinx" / "cells_sim.v"])
    v = ROOT / "vectors"
    out = run(["vvp", "-n", exe, f"+stim={v / (vectors + '_stim.hex')}", f"+expect={v / (vectors + '_expect.hex')}"]).stdout
    return "\nPASS" in "\n" + out


def main() -> int:
    a = args(__doc__)
    need("yosys", "iverilog")
    tools = versions("yosys", "iverilog")
    rows, failed = Rows(a, "synthesis", ("design", "w", "ss", "mode", "arch"), tools), 0

    def add(design, top, w, ss, mode, arch, params, vectors=None):
        nonlocal failed
        s = "".join(map(str, ss)) if ss else None
        if rows.known(design, w, s, MODES[mode], ARCHS[arch]):
            failed += rows[-1]["netlist_simulation"] is False
            return
        cells, net = synth(top, params)
        sim = None if vectors is None else netlist_passes(net, vectors)
        failed += sim is False
        rows.append({"design": design, "top": top, "w": w, "ss": s, "mode": MODES[mode], "arch": ARCHS[arch], **cells, "netlist_simulation": sim, "vector_set": vectors})
        print(f"{design:22s} W={w!s:5s} {MODES[mode]:8s} {ARCHS[arch]:16s}: {cells['lut']:5d} LUT {cells['ff']:4d} FF {cells['carry4']:3d} CARRY4"
              + (f" {cells['lut_ram']} LUTRAM" if cells["lut_ram"] else "") + ("" if sim is None else f"   netlist {'passes' if sim else 'FAILS'} {vectors}"), flush=True)

    one, none = (1, 1, 1), (0, 0, 0)
    sets = [(0, 14, none, 3)] if a.quick else [(0, 8, one, 3), (0, 10, one, 3), (0, 12, none, 3), (0, 14, none, 3), (0, 16, none, 3),
                                               (1, 8, one, 3), (1, 10, one, 3), (1, 12, (0, 1, 0), 2), (1, 14, none, 3), (1, 16, none, 3)]
    for mode, w, ss, g in sets:
        for arch in (1, 0):
            add("8-point", "dct8_core", w, ss, mode, arch, {"W": w, "G": g, "SS1": ss[0], "SS2": ss[1], "SS3": ss[2], "MR_MODE": mode, "ARCH": arch}, VECTORS.get((mode, w, ss, g)))
    if not a.quick:
        for mode, name in ((0, "dct2d_t1"), (1, "dct2d_c2")):
            for arch in (1, 0):
                add("8 x 8", "dct2d_8x8", "14/16", None, mode, arch, {"MR_MODE": mode, "ARCH": arch}, name)
        add("8 x 8", "dct2d_8x8", "10/10", None, 0, 1, {"W_ROW": 10, "W_COL": 10, "SS1_ROW": 1, "SS2_ROW": 1, "SS3_ROW": 1}, "dct2d_t1_w10")
        # the parts on their own, W = 14
        add("part: butterfly", "dct8_bf_pe", 14, None, 0, 1, {"W": 14})
        add("part: CORDIC unit", "cordic2_t1", 14, None, 0, 1, {"W": 14})
        add("part: CORDIC unit", "cordic2_mr", 14, None, 0, 0, {"W": 14, "MR_MODE": 0})
        add("part: CORDIC unit", "cordic2_mr", 14, None, 1, 0, {"W": 14, "MR_MODE": 1})
        add("part: 19 words", "dct8_store", 14, None, 0, 1, {"W": 14})
        for name, p in (("butterfly buffers", (8, 4, 4)), ("memory bank", (5, 6, 2)), ("output buffer", (5, 6, 1))):
            add(f"part: {name}", "dct8_mem_bank", 14, None, 0, 0, {"N": p[0], "AW": 3, "W": 14, "NWP": p[1], "NRP": p[2]})
    write(a, "synthesis", {"tools": tools, "flow": "synth_xilinx -family xc7 -flatten, out of context", "rows": rows})
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
