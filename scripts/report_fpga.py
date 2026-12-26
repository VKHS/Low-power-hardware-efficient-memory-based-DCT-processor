#!/usr/bin/env python3
"""docs/fpga.md and the table of README.md, written from experiments/results and artifact/data.

    python3 scripts/report_fpga.py            # writes both
    python3 scripts/report_fpga.py --check    # compares them with a fresh run
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts")]

from dct8 import evidence  # noqa: E402
from figs.connections import count  # noqa: E402

PENDING = r"${\color{red}\textsf{pending}}$"
MODE = {"table1": "Table 1", "cordic2x": "CORDIC-II"}


def rows(name: str) -> list[dict]:
    return json.loads((ROOT / "experiments" / "results" / f"{name}.json").read_text(encoding="utf-8"))["rows"]


def pick(rs: list[dict], **k) -> dict:
    return next(r for r in rs if all(r[a] == b for a, b in k.items()))


def paper_row() -> dict:
    return evidence.PAPER["hardware"]["table2"]


def measured() -> dict | None:
    p = ROOT / "artifact" / "data" / "fpga_measured.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def head_table(syn, pnr) -> list[str]:
    """This repository, the paper (quoted) and the Vivado row."""
    q, m = paper_row(), measured()
    out = ["| 8-point processor, W = 14 | LUT | FF | DSP | Clock (MHz) | Power (mW) |", "|---|---:|---:|---:|---:|---:|"]
    for arch, name in (("compact", "**this repository**, `ARCH = 1`"), ("multi-port banks", "this repository, `ARCH = 0`: general multi-port memories")):
        s, p = pick(syn, design="8-point", w=14, mode="table1", arch=arch), pick(pnr, design="8-point", w=14, mode="table1", arch=arch)
        b = "**" if arch == "compact" else ""
        out.append(f"| {name} | {b}{s['lut']:,}{b} | {b}{s['ff']}{b} | {b}{s['dsp']}{b} | {b}{p['mhz_median']:.0f}{b} | – |")
    out.append(f"| the paper, Table 2 (quoted: Vivado, XC7A25T) | {q['lut']} | {q['ff']} | {q['dsp']} | {q['msps']} | {q['power_mw']} |")
    if m:
        out.append(f"| this repository, `ARCH = 1`, {m['tool']}, {m['device']} | {m['lut']} | {m['ff']} | {m['dsp']} | {m['fmax_mhz']:.0f} | {m['power_mw']:.0f} |")
    else:
        out.append(f"| this repository, `ARCH = 1`, Vivado, XC7A25T | {PENDING} | {PENDING} | {PENDING} | {PENDING} | {PENDING} |")
    return out


def chapter() -> str:
    syn, pnr = rows("synthesis"), rows("place_route")
    fp = json.loads((ROOT / "experiments" / "results" / "floorplan.json").read_text(encoding="utf-8"))
    com, ban = (next(c for c in fp["configurations"] if c["name"] == k) for k in ("compact, W = 14", "multi-port banks, W = 14"))
    c = count()
    S = lambda **k: pick(syn, **k)                                                              # noqa: E731
    st = S(design="part: 19 words", w=14, arch="compact")["lut"]
    mb = sum(S(design=f"part: {m}", w=14)["lut"] for m in ("butterfly buffers", "memory bank", "output buffer"))
    cf, cd = (S(design="part: CORDIC unit", w=14, mode="table1", arch=k)["lut"] for k in ("compact", "multi-port banks"))
    ns = {k: v for k, v in com["limits"][2]["ns"].items()}
    tot = sum(ns.values())
    slices = com["slices"]
    out = ["# The processor on the FPGA", "",
           "The paper implements the processor on an Artix-7 XC7A25T. This chapter shows the RTL of this repository on the same device family: what it needs, where every cell sits, and what limits the clock.", "",
           "1. [In short](#1-in-short)", "2. [Three blocks inside the chip](#2-three-blocks-inside-the-chip)", "3. [A memory with the wires of the schedule](#3-a-memory-with-the-wires-of-the-schedule)",
           "4. [The CORDIC unit](#4-the-cordic-unit)", "5. [Placement and the longest path](#5-placement-and-the-longest-path)", "6. [All configurations](#6-all-configurations)",
           "7. [Measure it with Vivado](#7-measure-it-with-vivado)", "8. [Use it in your design](#8-use-it-in-your-design)", "",
           "## 1. In short", "", *head_table(syn, pnr), "",
           "LUT and FF: Yosys, out of context. Clock: nextpnr on an XC7A50T-1, the median of five placements, with registers around the design. The numbers of the paper come from Vivado and from the RTL of the paper, "
           "which is not part of this repository. The red row is for a Vivado run of this RTL ([section 7](#7-measure-it-with-vivado)).", "",
           f"* One sample enters and one coefficient leaves in every clock: {pick(pnr, design='8-point', w=14, mode='table1', arch='compact')['mhz_median']:.0f} million samples per second at W = 14.",
           f"* The processor with the registers around it takes {slices} slices. That is {100 * slices / 3650:.1f} % of the 3,650 slices of an XC7A25T. It needs no DSP block and no block RAM.", "",
           "## 2. Three blocks inside the chip", "",
           "![Three blocks on the placed design, clock by clock](../animations/04_artix7.svg)", "",
           "Every rectangle is a look-up table, a carry chain or a flip-flop at the place where nextpnr put it. A cell is lit while its output differs from the idle processor in the same step, "
           "so it holds or computes a bit of that block. The netlist itself is simulated for this, not the RTL.", "",
           f"At most {max(len(t) for f in com['carries'] for t in f)} of the {len([1 for q in com['cells'] if q[6] < 6]):,} cells carry the same block at the same time. In a pipeline, light moves from one end to the other. "
           "Here it goes round, because the words return to the memory after every operation.", "",
           "## 3. A memory with the wires of the schedule", "",
           "![Connections between units and memory, and the look-up tables that they need](../figures/connections.svg)", "",
           f"The 19 words can be written as general memories with several ports. Then every write port reaches every word, and every read port sees every word: {len(c['all_w']) + len(c['all_r'])} connections, each as wide as a word. "
           f"The schedule is fixed, so it uses the same {len(c['used_w']) + len(c['used_r'])} of them in every block. [`rtl/dct8_store.v`](../rtl/dct8_store.v) has exactly these connections. "
           f"It is generated from the schedule (`python -m dct8 emit`), and it needs {st} instead of {mb:,} LUTs at W = 14.", "",
           "Both forms hold the same words in the same registers in every clock. `ARCH = 0` keeps the general memories of [`rtl/dct8_mem_bank.v`](../rtl/dct8_mem_bank.v), which are closer to the block diagram of the paper.", "",
           "## 4. The CORDIC unit", "",
           f"[`rtl/cordic2_t1.v`](../rtl/cordic2_t1.v) computes the micro-rotations of Table 1 of the paper with sixteen carry chains instead of 28, in {cf} instead of {cd} LUTs. Two sums serve all three angles:", "",
           "```", "p = 2u − v        q = u + 2v", "", "angle    constant   first coordinate from (p, u), second from (q, v)", "π/16     10 + 2j     p +   p +  8u −  2u  =  2p +  6u", "π/8      50 + 21j    p +  4p +  8u + 16p  = 21p +  8u", "3π/16    50 + 33j    p + 32p − 16u         = 33p − 16u", "```", "",
           "In this form one operand of every adder comes straight from the adder before it. The other operand, its shift and its sign fit into the same look-up table, so an adder with its multiplexer costs one LUT per bit. "
           "The scale-down works in the same way. The rounding bits of its terms enter through the carry inputs.", "",
           "The results are equal bit for bit to those of the direct unit, for every pair of operands at W = 8, 10, 12 and 14 ([`experiments/rtl_exhaustive.py`](../experiments/rtl_exhaustive.py)).", "",
           "## 5. Placement and the longest path", "",
           "![Every cell of the processor at its place, for both forms of the memory](../figures/fpga_floorplan.svg)", "",
           f"The compact form takes {com['slices']} slices, the form with general memories {ban['slices']}. The longest path of the compact form lies in the {com['limits'][2]['part']}: "
           f"it starts at the step counter, passes the multiplexer in front of the unit and four carry chains, and ends in the register between the two clocks of the rotation.", "",
           "![Parts of the longest path, and look-up tables by part](../figures/fpga_budget.svg)", "",
           f"Wires take {ns['routing']:.1f} of the {tot:.1f} ns. The design has {len(com['control_sets'])} control sets, because every place of the memory has its own write enable.", "",
           "## 6. All configurations", "", "**Synthesis** (Yosys, out of context). Every netlist marked with a set of vectors was simulated and returned all words.", "",
           "| design | W | rotations | memory | LUT | FF | CARRY4 | netlist checked with |", "|---|---:|---|---|---:|---:|---:|---|"]
    for r in syn:
        if r["design"].startswith("part"):
            continue
        out.append(f"| {r['design'].replace('8 x 8', '8 × 8')} | {r['w']} | {MODE[r['mode']]} | {r['arch']} | {r['lut'] + r['lut_ram']:,} | {r['ff']} | {r['carry4']} | {'`' + r['vector_set'] + '`' if r['netlist_simulation'] else '–'} |")
    out += ["", "**Placement and routing** (nextpnr, Artix-7 XC7A50T-1, five placements). LUT sites are occupied positions, as in the line \"Slice LUTs\" of Vivado.", "",
            "| design | W | rotations | memory | clock (MHz), median | lowest … highest | LUT sites | FF | slices |", "|---|---:|---|---|---:|---:|---:|---:|---:|"]
    for r in pnr:
        out.append(f"| {r['design'].replace('8 x 8', '8 × 8')} | {r['w'] if '8 x' not in r['design'] else '14/16'} | {MODE[r['mode']]} | {r['arch']} | {r['mhz_median']:.1f} | {r['mhz_min']:.1f} … {r['mhz_max']:.1f} | {r['lut_sites']:,} | {r['ff']} | {r['slices']} |")
    out += ["", "With 8-bit samples, W = 8 and 10 use safe scaling after every butterfly stage. The CORDIC-II unit is the more accurate extension of this repository; its folded form does not exist yet, so only its memory is compact.", "",
            "Run them again:", "", "```bash", "python3 experiments/synthesis.py          # Yosys, Icarus Verilog",
            "NEXTPNR_HIMBAECHEL=/path/to/nextpnr-himbaechel python3 experiments/place_route.py", "NEXTPNR_HIMBAECHEL=/path/to/nextpnr-himbaechel python3 experiments/floorplan.py", "```", "",
            "## 7. Measure it with Vivado", "",
            "Three commands give the numbers of this RTL on the device of the paper:", "", "```bash", "vivado -mode batch -source scripts/vivado_synth.tcl      # dct8_core, W = 14, XC7A25T, 6.9 ns",
            "cp artifact/data/fpga_measured.template.json artifact/data/fpga_measured.json     # fill in the values, the file says where they stand",
            "make report artifact                                     # the red cells here and on the results page are replaced", "```", "",
            "The reports are in `build/vivado_dct8_core_w14_m0/`. Power needs the activity of real data; without a simulation file Vivado assumes a default activity.", "",
            "## 8. Use it in your design", "", "```verilog", "dct8_core #(", "    .B_IN(8),            // signed samples", "    .W(14)               // word length; W < 11 needs .SS1(1), .SS2(1), .SS3(1)", ") u_dct (",
            "    .clk(clk), .rst(rst),        // synchronous reset", "    .ce(ce),                     // 0 stops the processor", "    .in_valid(in_valid),         // sampled with x0, holds for the block",
            "    .in_data(sample),            // x0 ... x7 without a gap", "    .out_valid(out_valid), .out_index(k), .out_last(last), .out_data(y)", ");", "```", "",
            "* Add all files of [`rtl/`](../rtl) to the project; the folder is also an include directory (`dct8_sched_params.vh`).",
            "* After reset the first sample of a block is expected in the first clock, and then every eight clocks. A block without data has `in_valid = 0` at its first sample.",
            "* The output is `Y(k) = 2√2 · X(k) · 2^E` with `E = W − 11` for 8-bit samples; [implementation details](implementation.md#3-fixed-point-design) has the other cases.",
            "* One constraint is enough: `create_clock -period 10.0 [get_ports clk]`.",
            "* `dct2d_8x8` takes 8 × 8 blocks, row by row, and returns the coefficients column by column after 97 clocks.", "",
            "---", "", "Written by `python3 scripts/report_fpga.py`."]
    return "\n".join(out) + "\n"


def front_page() -> str:
    """README.md with the present table of section 1."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    new, n = re.subn(r"(?m)^\| 8-point processor, W = 14 \|.*\n(?:\|.*\n)+", lambda _: "\n".join(head_table(rows("synthesis"), rows("place_route"))) + "\n", text)
    assert n == 1, "README.md has no table that starts with '8-point processor, W = 14'"
    return new


def main() -> int:
    bad = 0
    for name, s in (("docs/fpga.md", chapter()), ("README.md", front_page())):
        p = ROOT / name
        same = p.exists() and p.read_text(encoding="utf-8") == s
        if "--check" in sys.argv:
            print(f"{name}: {'up to date' if same else 'differs; run: python3 scripts/report_fpga.py'}")
            bad += not same
        elif not same:
            p.write_text(s, encoding="utf-8")
            print(f"wrote {name}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
