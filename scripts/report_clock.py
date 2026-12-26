#!/usr/bin/env python3
"""docs/clock_by_clock.md and docs/clock_by_clock.csv, written from the trace of the processor (dct8.trace).

    python3 scripts/report_clock.py            # writes both files
    python3 scripts/report_clock.py --check    # compares them with a fresh run
"""
from __future__ import annotations

import csv
import io
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts")]

from dct8 import cordic2, schedule  # noqa: E402
from dct8.processor import Config  # noqa: E402
from dct8.trace import CELLS, LATENCY, P, follow  # noqa: E402
from make_animations import BLOCKS  # noqa: E402

ANGLE = {1: "π/16", 2: "π/8", 3: "3π/16"}


def num(v: float, d: int = 3) -> str:
    s = f"{abs(v):.{d}f}".rstrip("0").rstrip(".") if d else f"{abs(v):.0f}"
    return ("−" if v < 0 and float(s) else "") + (s or "0")


def place(c) -> str:
    return f"{c[0]}[{c[1]}]" if c else "input"


def chapter() -> str:
    cfg = Config()
    tr = follow(BLOCKS, cfg)
    sch = schedule.build()
    live = [sum(w is not None for w in h.values()) for h in tr.cells]
    one = follow([BLOCKS[0]], cfg)
    by = {(j.clock, j.unit): j for j in one.jobs}
    word = lambda n: one.word(0, n)                                                              # noqa: E731
    out = ["# One block, clock by clock", "",
           "How the memory-based processor turns eight samples into eight coefficients with two butterflies, one CORDIC unit and 19 words of memory. "
           "Every table and picture of this chapter is written by a script from the cycle-accurate model; the values are those of the registers.", "",
           "1. [The memory and its units](#1-the-memory-and-its-units)", "2. [The schedule](#2-the-schedule)", "3. [All words of one block](#3-all-words-of-one-block)",
           "4. [Clock by clock](#4-clock-by-clock)", "5. [The way of one coefficient](#5-the-way-of-one-coefficient)", "6. [An 8 × 8 block](#6-an-8--8-block)",
           "7. [Try it yourself](#7-try-it-yourself)", "",
           "## 1. The memory and its units", "",
           "![Three blocks in the memory of the processor, clock by clock](../animations/01_memory.svg)", "",
           "The 19 places of the memory stand in a row. Above them are the units, below them the history of every place.", "",
           "* **In every clock** a unit reads its operands from the row, computes, and writes the results back at the end of the clock. The CORDIC unit takes two clocks: it turns the pair "
           "of words in the first and restores its length in the second. It can start a new pair in every clock.",
           "* **A card** is one word. The bars show with which weights the eight samples enter it, upwards for plus and downwards for minus. A sample has one bar; the bars of a coefficient are a cosine.",
           "* **A place** is free for the next word as soon as its word is read. A new word can be written at the end of the same clock.",
           f"* **The four memories** are divided by their reader: the input buffer and the butterfly buffers serve the butterflies, the memory bank serves the CORDIC unit, the output buffer serves the output. "
           f"With three blocks on their way, at most {max(live)} of the 19 places hold a word in the same clock.", "",
           "## 2. The schedule", "",
           "![The flow graph of the DCT folded onto three units](../animations/02_flow_graph.svg)", "",
           "The flow graph of an 8-point DCT has 12 butterflies and 5 rotations. A block enters every eight clocks, so three units are enough: they offer 24 places for operations in eight clocks, and 17 are used.", "",
           "| unit | operations of one block, with their clock | busy |", "|---|---|---:|"]
    for u, name in (("BF0", "Butterfly 0"), ("BF1", "Butterfly 1"), ("MR", "CORDIC unit")):
        js = [j for j in one.jobs if j.unit == u]
        out.append(f"| {name} | {', '.join(f'{j.op} at {j.clock}' for j in js)} | {len(js)} of 8 clocks |")
    out += ["", "S, T and U are the butterflies of stages 1, 2 and 3; V and W are the rotations. The scheduler (`dct8.schedule`) searches all orders: first for the shortest latency, then for the fewest words of memory, "
            "then for the shortest time in the memory.", "",
            "## 3. All words of one block", "",
            "![All words of one block, their places and their clocks](../figures/memory_map.svg)", "",
            f"This is the same block as in the film, alone and on paper: {len([w for w in one.words.values() if w.cell])} words in 19 places. "
            "The second block has the same picture eight clocks later. No strip is longer than eight clocks, so a word never meets the same word of the next block, and the address of every access depends only on the step (clock mod 8).", "",
            "## 4. Clock by clock", "",
            f"The block is `{', '.join(str(v) for v in BLOCKS[0])}` (eight pixels minus 128), W = {cfg.w}. Values are in units of one grey level. The names are those of the "
            "[flow graph](../figures/radix2_flowgraph.png).", "",
            "| clock | step | input | butterflies | CORDIC unit | output |", "|---:|---:|---|---|---|---|"]
    for t in range(LATENCY + P):
        x = ""
        if t < 8:
            w = word(f"x{t}")
            x = f"x{t} = {num(one.real(w))} " + ("→ IB[0]" if w.cell else "→ butterfly 0")
        fly = []
        for u in ("BF0", "BF1"):
            j = by.get((t, u))
            if j:
                a, b = (word(q) for q in j.ins)
                fly.append(f"**{j.op}** {a.name} ± {b.name} (from {place(a.cell)}, {place(b.cell)}): " + ", ".join(f"{q} = {num(one.real(word(q)))} → {place(word(q).cell)}" for q in j.outs))
        rot = []
        j = by.get((t, "MR"))
        if j:
            rot.append(f"**{j.op}** turns {j.ins[0]}, {j.ins[1]} (from {place(word(j.ins[0]).cell)}, {place(word(j.ins[1]).cell)}) by {ANGLE[j.k]}")
        j = by.get((t - 1, "MR"))
        if j:
            rot.append(f"**{j.op}** scales: " + ", ".join(f"{q} = {num(one.real(word(q)))} → {place(word(q).cell)}" for q in j.outs))
        o = f"Y{t - LATENCY} = {num(one.real(word(f'Y{t - LATENCY}')))}" if t >= LATENCY else ""
        out.append(f"| {t} | {t % 8} | {x} | {'<br>'.join(fly)} | {'<br>'.join(rot)} | {o} |")
    out += ["", "[`clock_by_clock.csv`](clock_by_clock.csv) lists the content of all 19 places in every clock for the three blocks of the film.", "",
            "**The eight steps.** After the first block has filled the memory, every step does the same work again, for up to three blocks. This table is the whole control program of the processor; "
            "[`rtl/dct8_ctrl.v`](../rtl/dct8_ctrl.v) and [`rtl/dct8_store.v`](../rtl/dct8_store.v) are generated from it.", "",
            "| step | butterfly 0 | butterfly 1 | CORDIC unit | output reads |", "|---:|---|---|---|---|"]
    for r in sch.table:
        c = []
        for op in r["bf"]:
            c.append("–" if op is None else f"{op['op']}: {', '.join('input' if b == 'IN' else f'{b}[{i}]' for b, i in op['src'])} → {', '.join(f'{b}[{i}]' for b, i in op['dst'])}")
        m = []
        if r["mr_issue"]:
            i = r["mr_issue"]
            m.append(f"{i['op']}: {', '.join(f'{b}[{q}]' for b, q in i['src'])} by {ANGLE[i['k']]}")
        if r["mr_done"]:
            i = r["mr_done"]
            m.append(f"{i['op']} → {', '.join(f'{b}[{q}]' for b, q in i['dst'])}")
        out.append(f"| {r['phase']} | {c[0]} | {c[1]} | {'<br>'.join(m) or '–'} | OB[{r['ob_r']}] (Y{r['out_k']}) |")
    # ------------------------------------------------------------ the way of Y1
    c = lambda n: num(one.real(word(n)))                                                         # noqa: E731
    p1, p2 = cordic2.T1_P[1], cordic2.T1_P[2]
    out += ["", "## 5. The way of one coefficient", "",
            "Y1 passes every part of the processor. Its cosine is not computed anywhere: it grows out of sums, differences and two rotations.", "",
            "| clock | operation | result | what the word contains |", "|---:|---|---|---|",
            f"| 1 to 7 | S0 … S3 add neighbours | L0 = {c('L0')}, L1 = {c('L1')}, L2 = {c('L2')}, L3 = {c('L3')} | pairs of samples |",
            f"| 1 to 7 | S0 … S3 subtract neighbours | H0 = {c('H0')}, H1 = {c('H1')}, H2 = {c('H2')}, H3 = {c('H3')} | differences of neighbours |",
            f"| 4, 8 | T0, T1 | LH0 = L0 − L1 = {c('LH0')}, LL0 = L0 + L1 = {c('LL0')}, LL1 = L2 + L3 = {c('LL1')}, LH1 = L2 − L3 = {c('LH1')} | halves of the block |",
            f"| 9, 10 | U1, U0 | Sp = LH0 + LH1 = {c('Sp')}, D = LL0 − LL1 = {c('D')} | sums and differences over the whole block |",
            f"| 11, 12 | V0 turns (Sp, D) by π/8 with {p2[0]} + {p2[1]}j, then ÷ {math.hypot(*p2):.2f} | A1 = {c('A1')} | already close to a cosine, in steps of two samples |",
            f"| 12, 13 | V1 does the same with (SBp, DB) | B3 = {c('B3')} | the same for the differences of neighbours |",
            f"| 14, 15 | W1 turns (B3, A1) by π/16 with {p1[0]} + {p1[1]}j, then ÷ {math.hypot(*p1):.2f} | Y1 = {c('Y1')} | the cosine with half a period over the block |",
            "| 17 | output | Y1 leaves one clock after Y0 | |", "",
            f"The exact value is 2√2 · X1 = {num(2 * math.sqrt(2) * sum(v * .5 * math.cos((2 * i + 1) * math.pi / 16) for i, v in enumerate(BLOCKS[0])))}. The difference comes from the short constants of Table 1: "
            "the angles are met within 0.33 degrees.", "",
            "## 6. An 8 × 8 block", "",
            "![Three 8 by 8 blocks of a photograph in the 2-D processor](../animations/03_block_8x8.svg)", "",
            "Two processors and one memory of 64 words make the 2-D transform. The first processor transforms the rows. Its results are written into the memory in the order in which the second processor "
            "reads the previous block, so a new word always takes the place of the word that is read in the same clock. After each block the order changes between row by row and column by column. "
            "The usual solution needs two memories of 64 words, one to fill and one to read.", "",
            "| clock | what happens |", "|---:|---|", "| 0 | the first pixel enters |", "| 16 | the first word of the first row is written into the memory |",
            "| 80 | the memory is full; the second processor starts with the first column, and the next block starts to fill the places |",
            "| 97 | the first coefficient leaves; from now on one coefficient per clock |", "",
            "## 7. Try it yourself", "",
            "* **In the browser:** download [`artifact/index.html`](../artifact/index.html) and open it. The section \"Clock by clock\" has the film of section 1 with buttons to play and to step, sliders for your own samples, "
            "and the content of all 19 places in every clock.",
            "* **In the terminal:** `python3 demo/01_one_block.py --samples 10,20,30,40,50,60,70,80` prints the memory of the processor after every clock.",
            "* **In Python:**", "",
            "```python", "from dct8.trace import follow", "", f"tr = follow([{BLOCKS[0]}])", "tr.cells[12]                    # place -> word in clock 12",
            "tr.word(0, \"A1\").recipe         # weights of x0 ... x7 in the word A1", "tr.real(tr.word(0, \"Y1\"))      # " + num(one.real(word("Y1"))).replace("−", "-"), "```", "",
            "`follow` compares every word with the cycle-accurate model in every clock and stops at the first difference.", "",
            "---", "", "Written by `python3 scripts/report_clock.py`. " + f"First coefficient after {LATENCY} clocks, one block every {P}."]
    return "\n".join(out) + "\n"


def table() -> str:
    """All places in all clocks: name, block and value in units of the samples."""
    tr = follow(BLOCKS)
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["clock", "step", *(f"{b}[{i}] {k}" for b, i in CELLS for k in ("word", "block", "value")), "output", "output block", "output value"])
    for t in range(tr.clocks):
        row = [t, t % P]
        for c in CELLS:
            q = tr.cells[t][c]
            row += ["", "", ""] if q is None else [q.name, q.block + 1, f"{tr.real(q):g}"]
        q = tr.outputs[t]
        w.writerow(row + (["", "", ""] if q is None else [q.name, q.block + 1, f"{tr.real(q):g}"]))
    return f.getvalue()


def main() -> int:
    files = {ROOT / "docs" / "clock_by_clock.md": chapter(), ROOT / "docs" / "clock_by_clock.csv": table()}
    if "--check" in sys.argv:
        bad = [p for p, s in files.items() if not p.exists() or p.read_text(encoding="utf-8") != s]
        for p in files:
            print(f"{p.relative_to(ROOT)}: {'differs; run: python3 scripts/report_clock.py' if p in bad else 'up to date'}")
        return 1 if bad else 0
    for p, s in files.items():
        p.write_text(s, encoding="utf-8")
        print(f"wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
