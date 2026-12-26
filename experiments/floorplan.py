#!/usr/bin/env python3
"""Inside the Artix-7: where every cell of the processor sits, what limits the clock, what switches.

Places and routes the rows of place_route.py again (same netlist, same seeds; the seed with the median
clock is kept, so the numbers are those of docs/fpga.md) and reads from the result

    * the position of every LUT, flip-flop and carry chain, and the part of the processor it belongs to: a
      flip-flop by the name of its register, a LUT or carry chain by the registers in front of it and behind it;
    * the critical path, step by step, and for every seed the part in which it ends;
    * the control sets (clock, enable, reset);
    * the cells that carry a block: three blocks pass one after the other through a simulation of the same
      netlist (Icarus Verilog), and a cell belongs to a block in a clock when its output differs from
      the idle processor in the same phase;  the mean activity of every cell for the pixels of a photograph.

    NEXTPNR_HIMBAECHEL=... python3 experiments/floorplan.py      # -> results/floorplan.json
    python3 experiments/floorplan.py --quick                     # one configuration, nothing written

The tile map of the die comes from the database that nextpnr was built with (PRJXRAY_DB, default
../prjxray-db beside the nextpnr build; CC0).  It is stored with the result, so the figures need no tool.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import place_route as pr
from common import BUILD, RESULTS, ROOT, args, need, run, versions, write

from dct8.processor import Config, dct8_fixed
from dct8.trace import LATENCY

BLOCKS = [[-91, 46, 58, 41, -3, -36, -68, -77], [-77, -82, -21, 55, -38, -84, -87, -74], [-40, 34, 80, 17, 16, -45, -82, -100]]     # pixels of the spoon in the photograph, minus 128
CONFIGS = {"compact, W = 14": (14, 0, 1), "multi-port banks, W = 14": (14, 0, 0), "compact, W = 8": (8, 0, 1)}          # name: (W, rotation constants, ARCH)
PARTS = ["butterfly unit", "butterfly buffers", "CORDIC unit", "memory bank", "output buffer", "control", "wrapper"]
#: register name (without the index of the bit) -> part
RULES = [
    (r"^(\$iopadmap.*|o1|o2|sh|vi|ce|q|rs|rst)$", 6), (r"^xi$", 6),
    (r"^dut\.(g_store\.u_store|g_banks)\.(ib|ib0|bm\d|u_bm\..*)$", 1), (r"^dut\.(g_store\.u_store|g_banks)\.(mm\d|u_mm\..*)$", 3),
    (r"^dut\.(g_store\.u_store|g_banks)\.(ob\d|u_ob\..*)$", 4), (r"^(dut\.out_data|yo)$", 4), (r"^dut\.g_mr\d\.u_mr\.", 2), (r"^(dut\.|io$|vo$)", 5),
]
OUTPUTS = {"SLICE_LUTX": ("O5", "O6"), "CARRY4": ("O0", "O1", "O2", "O3", "CO0", "CO1", "CO2", "CO3"), "SELMUX2_1": ("OUT",), "SLICE_FFX": ("Q",)}


def top(design: dict) -> dict:
    return max(design["modules"].values(), key=lambda m: len(m["cells"]))


def bit_names(m: dict) -> dict:
    """Net bit -> readable name, the names of the source first."""
    out: dict = {}
    for k, v in m["netnames"].items():
        for i, b in enumerate(v["bits"]):
            if b not in out or out[b].startswith("$"):
                out[b] = k if len(v["bits"]) == 1 else f"{k}[{i}]"
    return out


def part_of(name: str) -> int:
    base = re.sub(r"\[\d+\]", "", name)
    for rule, s in RULES:
        if re.search(rule, base):
            return s
    raise SystemExit(f"no part for register {name}")


def place(w: int, mode: int, arch: int):
    """Netlist and the placements of the five seeds, sorted by clock: (MHz, seed, placement, report)."""
    tag = f"floor_w{w}_m{mode}_a{arch}"
    net = pr.yosys(tag, pr.params(w, mode, arch))
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as ex:
        res = sorted((mhz, seed, placed, rep) for seed, (mhz, placed, rep) in zip(pr.SEEDS, ex.map(lambda q: pr.pnr(net, tag, q, report=True), pr.SEEDS)))
    return Path(net), [(mhz, seed, json.loads(placed.read_text()), json.loads(rep.read_text())) for mhz, seed, placed, rep in res]


def limit(mhz: float, seed: int, placed: dict, report: dict) -> dict:
    """Where the critical path of one placement starts and ends."""
    m = top(placed)
    names = bit_names(m)
    path = report["critical_paths"][0]["path"]
    reg = lambda e: names[m["cells"][e["cell"]]["connections"]["Q"][0]]                              # noqa: E731
    a, b = reg(path[0]["from"]), reg(path[-1]["to"])
    kinds = Counter()
    for p in path:
        kinds[kind_of(p)] += p["delay"]
    return {"seed": seed, "mhz": round(mhz, 1), "from": a, "to": b, "part": PARTS[part_of(b)], "ns": {k: round(v, 2) for k, v in kinds.items()}}


def kind_of(p: dict) -> str:
    """Segment of a path: clock to output, LUT, carry chain, wire, set-up."""
    if p["type"] != "logic":
        return {"clk-to-q": "clock to output", "routing": "routing", "setup": "set-up"}[p["type"]]
    return "carry chain" if "PACKED_CARRY4" in p["from"]["cell"] or "carry4" in p["from"]["cell"] and p["from"]["port"][0] in "SCD" else "LUT"


def assign(m: dict, names: dict) -> dict:
    """Cell name -> part.  Logic in front of the pipeline register of the CORDIC unit, and carry chains behind it,
    belong to the CORDIC unit; the other carry chains are the butterflies.  A LUT that feeds a chain belongs to it,
    any other LUT is the multiplexer or the control of the registers behind it."""
    driver, sinks = {}, defaultdict(list)
    for name, c in m["cells"].items():
        outs = OUTPUTS.get(c["type"], ())
        for port, bits in c["connections"].items():
            for b in bits:
                if port in outs:
                    driver[b] = name
                elif c["type"] in OUTPUTS and port not in ("CK", "CE", "SR"):
                    sinks[b].append(name)
    regs = {n: part_of(names[c["connections"]["Q"][0]]) for n, c in m["cells"].items() if c["type"] == "SLICE_FFX"}

    def cone(back: bool):
        memo: dict = {}

        def walk(name: str) -> frozenset:
            if name in regs:
                return frozenset([regs[name]])
            if name in memo:
                return memo[name]
            memo[name] = frozenset()
            c, found = m["cells"][name], set()
            outs = OUTPUTS[c["type"]]
            for port, bits in c["connections"].items():
                for b in bits:
                    if back and port not in outs and b in driver:
                        found |= walk(driver[b])
                    if not back and port in outs:
                        for q in sinks[b]:
                            found |= walk(q)
            memo[name] = frozenset(found)
            return memo[name]
        return walk
    before, after = cone(True), cone(False)
    out = dict(regs)
    chains = [n for n, c in m["cells"].items() if c["type"] == "CARRY4"]
    for n in chains:
        out[n] = 2 if 2 in after(n) or 2 in before(n) else (0 if after(n) & {1, 3, 4} else 5)
    fan = Counter()
    for n, c in m["cells"].items():
        if n in out or c["type"] not in OUTPUTS:
            continue
        near = Counter(out[q] for port in OUTPUTS[c["type"]] for b in c["connections"].get(port, ()) for q in sinks[b] if m["cells"][q]["type"] == "CARRY4")
        behind = after(n)
        if near:
            out[n] = near.most_common(1)[0][0]
        elif behind == {2}:
            out[n] = 2
        else:
            direct = Counter(regs[q] for port in OUTPUTS[c["type"]] for b in c["connections"].get(port, ()) for q in sinks[b] if q in regs)
            out[n] = direct.most_common(1)[0][0] if direct else (5 if before(n) <= {5, 6} else min(behind - {6}, default=6))
        fan[out[n]] += 1
    return out


def analyse(name: str, photo) -> dict:
    w, mode, arch = CONFIGS[name]
    lat = LATENCY
    net, runs = place(w, mode, arch)
    mhz, seed, placed, report = runs[2]
    m = top(placed)
    names = bit_names(m)
    stage = assign(m, names)
    cells, index = [], {}
    sets = Counter()
    for n, c in m["cells"].items():
        if c["type"] not in OUTPUTS:
            continue
        x, y, site, bel = re.match(r"X(\d+)Y(\d+)/SLICE_X(\d)Y0\.(\w+)", c["attributes"]["NEXTPNR_BEL"]).groups()
        kind = {"SLICE_FFX": "F", "SLICE_LUTX": "L", "CARRY4": "C", "SELMUX2_1": "M"}[c["type"]]
        index[n] = len(cells)
        cells.append([kind, int(x), int(y), int(site), "ABCD".find(bel[0]) if kind in "FL" else 0, int(bel[1] == "5") if kind in "FL" else 0, stage[n]])
        if kind == "F" and stage[n] != 6:
            con = c["connections"]
            sets[tuple(con[p][0] if con.get(p) else None for p in ("CK", "CE", "SR"))] += 1
    # ------------------------------------------------------------ timing
    path = []
    for s in report["critical_paths"][0]["path"]:
        loc = lambda e: e["loc"]                                                                       # noqa: E731
        path.append({"kind": kind_of(s), "ns": round(s["delay"], 3), "from": loc(s["from"]), "to": loc(s["to"]),
                     "port": s["to"]["port"], "net": names.get(s.get("net"), s.get("net", "")).replace(f"{ROOT}/", "")})
    # ------------------------------------------------------------ totals
    tot = {s: {"lut_sites": 0, "ff": 0, "carry4": 0} for s in PARTS}
    sites = defaultdict(Counter)
    slices = defaultdict(set)
    for k, x, y, s, b, _, g in cells:
        if k == "L":
            sites[x, y, s, b][g] += 1
        elif k == "F":
            tot[PARTS[g]]["ff"] += 1
        elif k == "C":
            tot[PARTS[g]]["carry4"] += 1
        slices[x, y, s].add(g)
    for c in sites.values():
        tot[PARTS[c.most_common(1)[0][0]]]["lut_sites"] += 1
    for g, s in enumerate(PARTS):
        tot[s]["slices_touched"] = sum(g in v for v in slices.values())
    regs = Counter(re.sub(r"\[\d+\]", "", names[c["connections"]["Q"][0]]) for n, c in m["cells"].items() if c["type"] == "SLICE_FFX" and stage[n] != 6)
    act = activity(net, m, names, index, cells, w, lat, photo)
    print(f"{name}: {mhz:.1f} MHz (seed {seed}), {len(slices)} slices, {len(sets)} control sets; critical path {sum(p['ns'] for p in path):.2f} ns "
          f"in {PARTS[stage[report['critical_paths'][0]['path'][-1]['to']['cell']]]}; at most {max(map(len, act['carries'][0]))} cells carry one block", flush=True)
    return {"name": name, "w": w, "mode": pr.MODES[mode], "arch": ("multi-port banks", "compact")[arch], "latency": lat, "seed": seed, "mhz": round(mhz, 1),
            "slices": len(slices), "control_sets": sorted(sets.values(), reverse=True), "parts": tot, "registers": dict(sorted(regs.items())),
            "critical_path": path, "limits": [limit(*r) for r in runs],
            "cells": cells, **act}


def activity(net: Path, m: dict, names: dict, index: dict, cells: list, w: int, lat: int, photo) -> dict:
    """Simulate the netlist: the cells that carry each block, clock by clock; mean activity for a photograph."""
    src = top(json.loads(net.read_text()))
    v = BUILD / f"{net.stem}.v"
    run(["yosys", "-q", "-p", f"read_json {net}; write_verilog -noattr -norename {v}"])
    # cells are followed by their output nets; a net of the netlist keeps one of its names after packing
    byname = {(k if len(nn["bits"]) == 1 else f"{k}[{i}]"): (k, None if len(nn["bits"]) == 1 else i)
              for k, nn in src["netnames"].items() for i, b in enumerate(nn["bits"]) if isinstance(b, int)}
    alias = defaultdict(list)
    for k, nn in m["netnames"].items():
        for i, b in enumerate(nn["bits"]):
            alias[b].append(k if len(nn["bits"]) == 1 else f"{k}[{i}]")
    probes, where, lost = [], [], Counter()
    for n, c in m["cells"].items():
        if n not in index or cells[index[n]][0] not in "FL":
            continue
        for port in OUTPUTS[c["type"]]:
            for b in c["connections"].get(port, ()):
                nm = next((a for a in alias[b] if a in byname), None)
                if nm is None:                                # a net that packing added: route-through of a carry chain
                    lost[cells[index[n]][0]] += 1
                    continue
                k, i = byname[nm]
                probes.append(f"dut.\\{k} " + ("" if i is None else f"[{i}]"))
                where.append(index[n])
    assert not lost["F"], f"{lost['F']} flip-flops without a net"
    # the wrapper's shift register is the input word of the processor: the test bench takes over its flip-flops
    q_of = {c["connections"]["Q"][0]: n for n, c in m["cells"].items() if c["type"] == "SLICE_FFX"}
    ff = {(k if len(nn["bits"]) == 1 else f"{k}[{i}]"): q_of[b] for k, nn in m["netnames"].items() for i, b in enumerate(nn["bits"]) if b in q_of}
    ff.setdefault("vi", ff.get("sh[9]"))                        # the same register: both take sh[8]
    span = 8 * ((lat + 8) // 8 + 2)                                # room for one block alone, a multiple of the period
    stim, starts = [0] * 48, []
    for f in BLOCKS:
        starts.append(len(stim))
        stim += f + [0] * (span - 8)
    n0 = len(stim)
    stim += [int(p) for p in photo]
    (BUILD / "floor_stim.hex").write_text("\n".join(f"{p & 255:02x}" for p in stim) + "\n")
    tb = BUILD / f"{net.stem}_tb.v"
    sh = "".join(f"force dut.\\{ff[f'sh[{i + 1}]']} .Q = s[{i}]; " for i in range(8))
    probe = ", ".join(reversed(probes))
    tb.write_text(f"""`timescale 1ns/1ps
module tb;
  reg clk = 0, rst = 1; reg [7:0] mem [0:{len(stim) - 1}]; reg [7:0] s = 0; integer i; wire q;
  pnr_top dut (.clk(clk), .rst_in(rst), .d(1'b0), .q(q));
  wire [{len(probes) - 1}:0] p = {{{probe}}};
  always #5 clk = ~clk;
  initial begin
    $readmemh("{BUILD / 'floor_stim.hex'}", mem);
    force dut.\\{ff['vi']} .Q = 1'b1; force dut.\\{ff['ce']} .Q = 1'b1; force dut.rst = 1'b1; {sh}
    repeat (4) @(negedge clk);
    force dut.rst = 1'b0;
    for (i = 0; i < {len(stim)}; i = i + 1) begin s = mem[i]; {sh}#2; $display("%b %0d", p, $signed(dut.yo)); @(negedge clk); end
    $finish;
  end
endmodule
""")
    exe = BUILD / f"{net.stem}_sim"
    share = Path(shutil.which("yosys")).resolve().parents[1] / "share" / "yosys" / "xilinx" / "cells_sim.v"
    run(["iverilog", "-g2012", "-o", exe, "-s", "tb", tb, v, share])
    lines = [r.split() for r in run(["vvp", exe]).stdout.splitlines() if re.match("[01xz]+ (-?[0-9]|x)", r)]      # the output is unknown until the memory is filled
    rows = [r[0][::-1] for r in lines]
    assert len(rows) == len(stim) and not re.search("[xz]", "".join(rows[40:])), "netlist simulation"
    waves = []
    for f, t0 in zip(BLOCKS, starts):
        words = [int(r[1]) for r in lines[t0 + lat:t0 + lat + 8]]
        assert words == [int(y) for y in dct8_fixed(f, Config(w=w, ss=(int(w < 11),) * 3))], f"the netlist returns {words}"
        waves.append([sorted({c for c, p, q in zip(where, rows[t0 + t], rows[40 + t % 8]) if p != q and cells[c][6] < 6}) for t in range(lat + 9)])
    count = Counter()
    for a, b in zip(rows[n0 + 40:], rows[n0 + 41:]):
        for c in {c for c, p, q in zip(where, a, b) if p != q}:
            count[c] += 1
    n = len(rows) - n0 - 41
    return {"carries": waves, "activity": [round(count.get(i, 0) / n, 3) for i in range(len(cells))]}


def die() -> dict:
    """Columns of the XC7A50T as runs (kind, first row, last row)."""
    db = Path(os.environ.get("PRJXRAY_DB", Path(pr.NEXTPNR).resolve().parents[2] / "prjxray-db"))
    grid = json.loads((db / "artix7" / "xc7a50t" / "tilegrid.json").read_text())
    kinds = [("CLBLM", "M"), ("CLBLL", "L"), ("BRAM_L", "B"), ("BRAM_R", "B"), ("DSP", "D"), ("LIOB", "I"), ("RIOB", "I"), ("CMT_TOP", "K"), ("GTP_CHANNEL", "G"),
             ("GTP_COMMON", "G"), ("PCIE_BOT", "P"), ("PCIE_TOP", "P"), ("CFG_CENTER", "C"), ("CLK_HROW", "H"), ("MONITOR", "C")]
    cols = defaultdict(dict)
    for t in grid.values():
        for prefix, k in kinds:
            if t["type"].startswith(prefix):
                cols[t["grid_x"]][t["grid_y"]] = k
                break
    runs = []
    for x, col in sorted(cols.items()):
        ys = sorted(col)
        start = prev = ys[0]
        for y in ys[1:] + [None]:
            if y is None or y - prev > (2 if col[prev] in "LM" else 12) or col[y] != col[prev]:
                runs.append([x, col[prev], start, prev])
                start = y
            prev = y
    return {"device": "XC7A50T", "columns": 1 + max(t["grid_x"] for t in grid.values()), "rows": 1 + max(t["grid_y"] for t in grid.values()), "runs": runs}


def main() -> int:
    a = args(__doc__)
    need("yosys", "iverilog", pr.NEXTPNR)
    BUILD.mkdir(parents=True, exist_ok=True)
    from figs.block8x8 import photo as coffee
    g = coffee()[96:160, 200:584] - 128                                          # 64 rows across the cup
    photo = g.reshape(8, 8, -1, 8).transpose(0, 2, 1, 3).reshape(-1)[: 512 if a.quick else 4096]
    tools = versions("yosys", "iverilog", "nextpnr-himbaechel")
    tools["nextpnr-himbaechel"] += " with experiments/fpga/nextpnr_carry_bypass.patch"
    names = list(CONFIGS)[:1] if a.quick else list(CONFIGS)
    res = [analyse(n, photo) for n in names]
    if not a.quick:
        stored = {(r["w"], r["mode"], r["arch"]): r for r in json.loads((RESULTS / "place_route.json").read_text())["rows"] if r["design"] == "8-point"}
        for r in res:
            same = stored[r["w"], r["mode"], r["arch"]]["mhz_median"]
            if abs(r["mhz"] - same) > 0.05:
                print(f"note: {r['name']}: {r['mhz']} MHz here, {same} MHz in place_route.json (another build of the tools)")
        for c in res[1:]:                                   # the film shows the first configuration
            del c["carries"], c["activity"]
        write(a, "floorplan", {"tools": tools, "blocks": BLOCKS, "parts": PARTS, "die": die(), "configurations": res})
        p = RESULTS / "floorplan.json"                      # innermost lists on one line: the file stays readable and small
        p.write_text(re.sub(r"\[\n\s+([^\[\]{}]*?)\n\s*\]", lambda k: "[" + re.sub(r",\s+", ", ", k.group(1)) + "]", p.read_text()))
        print(f"{p.stat().st_size / 1e3:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
