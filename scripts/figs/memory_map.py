"""One block of eight samples in the memory: every word in its place, from the clock in which it can be read to its last."""
from __future__ import annotations

from pathlib import Path

from dct8.processor import Config
from dct8.trace import CELLS, LATENCY, follow

from .colors import AMBER_TEXT, CARD, FRAME, FRAME_SOFT, FRAME_TEXT, GROUND, INK, INK2, LINE, PANEL, TEXT, ground
from .motion import Scene, n
from .shelf import ANGLE, MONO, bars, fmt, text

W, H = 1400, 1092
X0, CW = 200, 48.6                                      # first clock, width of a clock
Y0, RH = 148, 34                                        # first place, height of a row
UNITS_Y = 878
LAST = LATENCY + 8
GROUPS = {"IB": "input", "BM": "butterfly buffers", "MM": "memory bank", "OB": "output buffer"}


def rows() -> dict:
    y, out, last = Y0, {}, "IB"
    for c in CELLS:
        y += 14 if c[0] != last else 0
        out[c], last = y, c[0]
        y += RH
    return out


def draw(block, out, cfg: Config = Config()) -> None:
    tr = follow([block], cfg)
    ry = rows()
    cx = lambda c: X0 + CW * c                                                                          # noqa: E731
    end = ry[CELLS[-1]] + RH
    s = ground(W, H) + text(34, 50, "One block in the memory, all its words", 31, INK, 700)
    s += text(34, 84, "A strip is one word in its place, from the clock in which it is written there to the clock in which it is read.", 20, TEXT)
    for c in range(LAST):                                 # clocks
        if c % 2 == 0:
            s += f'<rect x="{n(cx(c))}" y="{Y0 - 8}" width="{CW}" height="{end - Y0 + 12}" fill="{PANEL}" fill-opacity=".75"/>'
            s += f'<rect x="{n(cx(c))}" y="{UNITS_Y - 8}" width="{CW}" height="{4 * RH + 14}" fill="{PANEL}" fill-opacity=".75"/>'
        s += text(cx(c + .5), Y0 - 18, f"{c}", 16, INK if c % 8 == 0 else INK2, 700 if c % 8 == 0 else 400, "middle", MONO)
    s += text(X0 - 14, Y0 - 18, "clock", 16, INK2, 500, "end")
    for (bank, i), y in ry.items():
        s += f'<path d="M{X0} {n(y + RH / 2)}H{n(cx(LAST))}" stroke="{LINE}" stroke-width="1"/>'
        s += text(X0 - 14, y + RH / 2 + 5.5, f"{bank}[{i}]", 16, INK2, 500, "end", MONO)
    for bank, name in GROUPS.items():
        ys = [y for (b, _), y in ry.items() if b == bank]
        s += text(34, ys[0] + RH / 2 + 5, name.split()[0], 16.5, INK, 650) + (text(34, ys[0] + RH / 2 + 26, name.split()[1], 16.5, INK, 650) if " " in name else "")
        s += f'<path d="M24 {n(ys[0] + 1)}V{n(ys[-1] + RH - 1)}" stroke="{FRAME[0]}" stroke-width="4" stroke-linecap="round"/>'
    for w in tr.words.values():
        if w.cell is None:
            continue
        a, b = w.born + (1 if w.op == "" else 0), w.used + 1
        x, y, wd = cx(a) + 2, ry[w.cell] + 3, CW * (b - a) - 4
        last = w.reader == "out"
        s += f'<rect x="{n(x)}" y="{n(y)}" width="{n(wd)}" height="{RH - 6}" rx="6" fill="{FRAME_SOFT[0] if last else CARD}" stroke="{FRAME[0]}" stroke-width="1.8"/>'
        s += text(x + 7, y + 19.5, w.name, 15, FRAME_TEXT[0], 700)
        if b - a >= 2:
            s += f'<g transform="translate({n(x + 69)} {n(y + (RH - 6) / 2)})">{bars(w.recipe, 42, RH - 12, FRAME[0])}</g>'
        if b - a >= 3:
            s += text(x + wd - 8, y + 19.5, fmt(tr.real(w)), 15, INK, 600, "end", MONO)
    # ------------------------------------------------------------ the units below, on the same clocks
    lines = ("Butterfly 0", "Butterfly 1", "CORDIC, turn", "CORDIC, scale")
    for i, t in enumerate(lines):
        y = UNITS_Y + RH * i
        s += text(34, y + RH / 2 + 5, t, 16.5, AMBER_TEXT if i > 1 else INK, 650) + f'<path d="M{X0} {n(y + RH / 2)}H{n(cx(LAST))}" stroke="{LINE}" stroke-width="1"/>'
    for j in tr.jobs:
        for i in ((2, 3) if j.unit == "MR" else (int(j.unit[2]),)):
            c = j.clock + (i == 3)
            x, y = cx(c) + 3, UNITS_Y + RH * i + 3
            s += f'<rect x="{n(x)}" y="{y}" width="{n(CW - 6)}" height="{RH - 6}" rx="{14 if i < 2 else 5}" fill="{FRAME[0]}"/>' + text(x + CW / 2 - 3, y + 19.5, j.op, 15, CARD, 700, "middle")
    y = UNITS_Y + 4 * RH + 28
    s += text(34, y, "The samples of this block: " + ", ".join(fmt(v) for v in block) + ".", 16.5, TEXT)
    s += text(760, y, "Bars: how the eight samples enter the word. Filled strips: coefficients.", 16.5, TEXT)
    y += 24
    turns = ", ".join(f"{j.op} by {ANGLE[j.k]}" for j in tr.jobs if j.unit == "MR")
    s += text(34, y, f"S, T, U: butterflies of stages 1, 2, 3. V, W: rotations ({turns}).", 16.5, TEXT)
    sc = Scene(W, H, 1.0, "One block in the memory of the processor", "All words of one 8-point block, their places and their clocks, and the operations of the units.")
    sc.static(s)
    Path(out).write_text(sc.still(0), encoding="utf-8")
