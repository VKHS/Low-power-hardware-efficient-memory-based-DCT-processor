"""An 8 x 8 block on its way: pixels, row processor, 64-word memory, column processor, coefficients.

Three neighbouring blocks of a photograph run through ``dct8.dct2d.DCT2DMachine``.  The memory shows
which block owns which word at every clock: a block is written in the order in which the previous one
is read, so each word takes the place of the word that has just left.
"""
from __future__ import annotations

import math

import numpy as np

from dct8.dct2d import Config2D, DCT2DMachine, dct2d_fixed
from dct8.reference import idct2

from .colors import AMBER, CARD, DOT, EMPTY, FRAME, FRAME_SOFT, FRAME_TEXT, INK, INK2, LINE, PANEL, TEXT, ground, mix
from .motion import Scene, n
from .shelf import MONO, text

W, H = 1400, 742
CELL, MCELL = 33, 37
PX, PY = 44, 176                                         # pixels
MX, MY = 548, 160                                        # memory
CX, CY = 1092, 176                                       # coefficients
ROW, COL = (372, 484), (906, 1018)                       # the two processors, x range
AXIS = MY + 4 * MCELL                                    # height of the data stream
Y0 = 356, 176                                            # first pixel in the photograph: the rim of the saucer
FIRST, TURNED, LATENCY_2D = 16, 80, 97                  # clocks: first word into the memory, first word out of it, first coefficient


def photo() -> np.ndarray:
    """The photograph of the films: a cup of coffee (scikit-image, CC0), in grey."""
    from skimage import data
    g = data.coffee().astype(float) @ (0.299, 0.587, 0.114)
    return np.floor(g + 0.5).astype(int)


def blocks() -> np.ndarray:
    g = photo()
    r, c = Y0
    return np.stack([g[r:r + 8, c + 8 * b:c + 8 * b + 8] for b in range(3)]) - 128


def follow(bl, cfg: Config2D = Config2D()):
    """Events of the memory and the outputs from the cycle-accurate model: (clock, address, block, word)."""
    m = DCT2DMachine(cfg)
    stream = [int(v) for b in bl for v in b.reshape(-1)]
    writes, outs = [], []
    owner = [-1] * 64
    for t in range(len(stream) + LATENCY_2D):
        if m.dout_valid and len(outs) < len(stream):
            k = len(outs)
            outs.append((t, k // 64, k % 64 % 8, k % 64 // 8, m.dout))    # clock, block, u, v, word
        word, valid = m.row.dout, m.row.dout_valid
        if valid or m.tb.started:
            a = m.tb.addr(m.tb.tau, m.tb.frame % 2)
            b = len(writes) // 64 if len(writes) < len(stream) else -1    # zeros push the last block out
            if len(writes) < len(stream) + 64:
                writes.append((t, a, b, word if b >= 0 else 0, owner[a]))
                owner[a] = b
        m.step(int(t < len(stream)), stream[t] if t < len(stream) else 0)
        if writes and writes[-1][0] == t and writes[-1][2] >= 0:
            assert m.tb.mem[writes[-1][1]] == writes[-1][3]
    ref = [dct2d_fixed(b, cfg) for b in bl]
    assert len(outs) == len(stream) and all(ref[b][u][v] == y for _, b, u, v, y in outs)
    assert writes[0][0] == FIRST and writes[64][0] == TURNED and outs[0][0] == LATENCY_2D
    return writes, outs


def shade(v: float, top: float, block: int) -> str:
    """A light tint for zero, the full colour of the block for the largest word (logarithmic)."""
    return mix(FRAME_SOFT[block], FRAME[block], min(1.0, math.log2(1 + abs(v)) / math.log2(1 + top)) ** 1.6)


def scene(slow: float = 1.0, hold: float = 3.0) -> Scene:
    bl = blocks()
    nb = len(bl)
    writes, outs = follow(bl)
    last = outs[-1][0] + 1
    speed = [(22, .16), (76, .085), (102, .16), (164, .08), (10 ** 6, .062)]
    T = [0.5]
    for c in range(last):
        T.append(T[-1] + slow * next(s for k, s in speed if c < k))
    dur = T[last] + hold

    def at(c: float) -> float:
        i = max(0, min(int(math.floor(c)), last - 1))
        return T[i] + (c - i) * (T[i + 1] - T[i]) if c >= 0 else 0.0
    sc = Scene(W, H, dur, "An 8 by 8 block clock by clock",
               "Pixels pass the row processor, wait in a 64-word memory that two blocks share, pass the column processor and leave as coefficients.",
               poster=at(112))
    s = ground(W, H)
    for x, y, c in ((PX, PY, CELL), (MX, MY, MCELL), (CX, CY, CELL)):
        s += f'<rect x="{x - 10}" y="{y - 10}" width="{8 * c + 20}" height="{8 * c + 20}" rx="12" fill="{CARD}" stroke="{LINE}" stroke-width="1.5"/>'
    s += text(PX - 4, PY - 24, "8 × 8 pixels", 19, INK, 650)
    s += text(MX - 4, MY - 24, "One 64-word memory", 19, INK, 650)
    s += text(CX - 4, CY - 24, "64 coefficients", 19, INK, 650)
    for (a, b), what in ((ROW, "rows"), (COL, "columns")):
        s += _chip(a, b, what)
    for a, b in ((PX + 8 * CELL + 12, ROW[0]), (ROW[1], MX - 12), (MX + 8 * MCELL + 12, COL[0]), (COL[1], CX - 12)):
        s += f'<path d="M{a} {AXIS}H{b}" stroke="{LINE}" stroke-width="3"/>'
    sc.static(s)
    # ------------------------------------------------------------ pixels
    for b in range(nb):
        t0, t1 = (0.0 if b == 0 else at(64 * b - .5)), (at(64 * b + 63.5) if b + 1 < nb else dur)
        for i in range(64):
            g = int(bl[b, i // 8, i % 8]) + 128
            x, y = PX + CELL * (i % 8), PY + CELL * (i // 8)
            t = at(64 * b + i)
            sc.actor(f'<rect x="{x + 1}" y="{y + 1}" width="{CELL - 2}" height="{CELL - 2}" rx="4" fill="rgb({g},{g},{g})" stroke="{FRAME[b]}" stroke-width="1.6"/>',
                     life=(t0, t1), opacity=[(t, 1), (t + .25, .16)])
    keys = [(at(k), (PX + CELL * (k % 8), PY + CELL * (k % 64 // 8)), "cut") for k in range(64 * nb)]
    sc.actor(f'<rect width="{CELL}" height="{CELL}" rx="5" fill="none" stroke="{INK}" stroke-width="3"/>', pos=keys, life=(0, at(64 * nb)))
    # ------------------------------------------------------------ memory
    top = max(abs(w[3]) for w in writes)
    cell: dict = {a: [] for a in range(64)}
    for t, a, b, v, _ in writes:
        cell[a].append((at(t + .5), shade(v, top, b) if b >= 0 else EMPTY))
    for a in range(64):
        x, y = MX + MCELL * (a % 8), MY + MCELL * (a // 8)
        sc.actor(f'<rect x="{x + 1.5}" y="{y + 1.5}" width="{MCELL - 3}" height="{MCELL - 3}" rx="5"/>', fill=[(0.0, EMPTY), *cell[a]])
    keys = [(at(t), (MX + MCELL * (a % 8), MY + MCELL * (a // 8)), "cut") for t, a, *_ in writes]
    sc.actor(f'<rect width="{MCELL}" height="{MCELL}" rx="6" fill="none" stroke="{INK}" stroke-width="3.4"/>', pos=keys, life=(at(FIRST), at(FIRST + 64 * nb + 64)))
    order = ("row by row", "column by column")
    for b in range(nb):
        t0, t1 = at(FIRST + 64 * b), at(FIRST + 64 * (b + 1))
        m = MX + 4 * MCELL
        sc.actor(text(m, MY + 8 * MCELL + 38, f"block {b + 1} goes in {order[b % 2]}", 18, FRAME_TEXT[b], 650, "middle"), life=(t0, t1))
        if b:
            sc.actor(text(m, MY + 8 * MCELL + 62, f"while block {b} leaves in the same order", 18, FRAME_TEXT[b - 1], 500, "middle"), life=(t0, t1))
    sc.actor(text(MX + 4 * MCELL, MY + 8 * MCELL + 38, f"block {nb} leaves {order[nb % 2]}", 18, FRAME_TEXT[nb - 1], 650, "middle"), life=(at(FIRST + 64 * nb), dur))
    # ------------------------------------------------------------ coefficients
    topc = max(abs(o[4]) for o in outs)
    for u in range(8):
        for v in range(8):
            steps = [(at(t), shade(y, topc, b)) for t, b, uu, vv, y in outs if (uu, vv) == (u, v)]
            sc.actor(f'<rect x="{CX + CELL * v + 1}" y="{CY + CELL * u + 1}" width="{CELL - 2}" height="{CELL - 2}" rx="4"/>', fill=[(0.0, EMPTY), *steps])
    keys = [(at(t), (CX + CELL * v, CY + CELL * u), "cut") for t, b, u, v, y in outs]
    sc.actor(f'<rect width="{CELL}" height="{CELL}" rx="5" fill="none" stroke="{INK}" stroke-width="3"/>', pos=keys, life=(at(LATENCY_2D), at(last)))
    # ------------------------------------------------------------ streams of words
    for (a, b), first in (((PX + 8 * CELL + 14, ROW[0] - 4), 0), ((ROW[1] + 4, MX - 14), FIRST), ((MX + 8 * MCELL + 14, COL[0] - 4), TURNED), ((COL[1] + 4, CX - 14), LATENCY_2D)):
        for j in range(3):
            keys = []
            for k in range(j, 64 * nb, 3):
                keys += [(at(first + k - .5), (a, AXIS), "cut"), (at(first + k + 2.45), (b, AXIS), "lin")]
            col = [(at(first + 64 * f + j - .5), FRAME[f]) for f in range(nb)]
            sc.actor('<rect x="-6" y="-6" width="12" height="12" rx="3.5"/>', pos=keys, fill=col, life=(keys[0][0], keys[-1][0]))
    for (a, b), first in ((ROW, 0), (COL, TURNED)):            # the processors glow in the colour of the block that enters
        m = (a + b) / 2
        for f in range(nb):
            t0, t1 = at(first + 64 * f), at(first + 64 * f + 64 + (FIRST if f + 1 == nb else 0))
            sc.actor(f'<rect x="{a - 7}" y="{AXIS - 79}" width="{b - a + 14}" height="158" rx="22" fill="none" stroke="{FRAME[f]}" stroke-width="4" stroke-opacity=".75"/>',
                     life=(t0, t1), opacity=[(t0, 0), (t0 + .25, 1)])
    _strip(sc, bl, outs, at, dur)
    _words(sc, at, last, dur, nb)
    return sc


def _chip(a: float, b: float, what: str) -> str:
    """A 1-D processor in small: two butterflies and the CORDIC unit above the shelf of 19 words."""
    m = (a + b) / 2
    s = f'<rect x="{a}" y="{AXIS - 72}" width="{b - a}" height="144" rx="16" fill="{CARD}" stroke="{LINE}" stroke-width="2.2"/>'
    for x in (a + 23, a + 55):
        y = AXIS - 47
        s += (f'<rect x="{n(x - 13)}" y="{y - 11}" width="26" height="22" rx="5" fill="{PANEL}" stroke="{INK2}" stroke-width="1.6"/>'
              f'<path d="M{n(x - 8)} {y - 5}h16M{n(x - 8)} {y + 5}h16M{n(x - 6)} {y - 5}l12 10M{n(x - 6)} {y + 5}l12 -10" stroke="{INK2}" stroke-width="1.5" fill="none"/>')
    x, y = a + 89, AXIS - 47
    s += f'<circle cx="{x}" cy="{y}" r="11.5" fill="{PANEL}" stroke="{AMBER}" stroke-width="1.8"/><path d="M{x} {y}l5.5 -5.5" stroke="{AMBER}" stroke-width="2.4" stroke-linecap="round"/>'
    x = a + 10.5
    for i in range(19):
        x += 1.6 if i in (1, 9, 14) else 0
        s += f'<rect x="{n(x)}" y="{AXIS - 28}" width="3.9" height="9" rx="1" fill="{INK2}"/>'
        x += 4.55
    return s + text(m, AXIS + 10, "8-point DCT", 16.5, INK, 650, "middle") + text(m, AXIS + 33, what, 17, INK2, 500, "middle")


def _strip(sc: Scene, bl, outs, at, dur: float) -> None:
    """The three blocks in the photograph, and the same pixels rebuilt from the words that have left."""
    k, y0 = CELL / 3, PY + 8 * CELL + 58
    draw = lambda px: "".join(f'<path d="M{n(k * j)} {n(k * i)}h{n(k)}v{n(k)}h{n(-k)}z" fill="rgb({g},{g},{g})"/>'     # noqa: E731
                              for i, r in enumerate(px) for j, g in enumerate(r))
    s = text(PX - 4, y0 - 14, "three blocks of a photograph", 17, INK2)
    s += f'<g transform="translate({PX} {n(y0)})" shape-rendering="crispEdges">{draw(np.hstack([b + 128 for b in bl]))}</g>'
    s += text(CX - 4, y0 - 14, "rebuilt from the coefficients", 17, INK2)
    s += f'<rect x="{CX}" y="{n(y0)}" width="{8 * CELL}" height="{n(8 * k)}" fill="{EMPTY}"/>'
    sc.static(s)
    for b in range(len(bl)):
        c = np.zeros((8, 8))
        for _, bb, u, v, y in outs:
            if bb == b:
                c[u, v] = Config2D().to_real(y)
        px = np.clip(np.round(idct2(c) + 128), 0, 255).astype(int)
        t = at(LATENCY_2D + 64 * b + 63)
        sc.actor(f'<g shape-rendering="crispEdges">{draw(px)}</g>', pos=(CX + 8 * k * b, y0), life=(t, dur + 1), opacity=[(t, 0), (t + .5, 1)])
    for x in (PX, CX):
        sc.static("".join(f'<rect x="{n(x + 8 * k * b + 1.5)}" y="{n(y0 + 1.5)}" width="{n(8 * k - 3)}" height="{n(8 * k - 3)}" fill="none" stroke="{FRAME[b]}" stroke-width="3"/>'
                          for b in range(len(bl))))


def _words(sc: Scene, at, last: int, dur: float, nb: int) -> None:
    sc.static(text(40, 50, "An 8 × 8 block, clock by clock", 31, INK, 700))
    cap = [(0, 16, "Pixels enter one per clock, row by row. The first processor transforms the rows."),
           (16, 80, "The words of the rows wait in one memory of 64 words."),
           (80, 97, "The second processor takes columns. Every new word fills the place that has just become free."),
           (97, 141, "97 clocks after the first pixel the first coefficient leaves, then one per clock."),
           (141, 9999, "The order alternates from block to block, so one memory is enough.")]
    for a, b, s in cap:
        t0, t1 = (at(a) if a else 0.0), (at(b) if b < last else dur)
        sc.actor(text(40, 82, s, 20, TEXT), life=(t0, t1), opacity=[(t0, 0 if a else 1), (min(t0 + .3, t1), 1)])
    sc.static(text(1240, 58, "clock", 20, INK2, 500, "end"))
    for t in range(last):
        t0, t1 = (at(t) if t else 0.0), (at(t + 1) if t + 1 < last else dur)
        sc.actor(text(1360, 64, f"{t}", 52, INK, 700, "end", MONO), life=(t0, t1))
    x0, x1, y = 548, 1360, H - 118
    p = (x1 - x0) / last
    s = ""
    rows = (("pixels in", 0, 64), ("in the memory", FIRST, 128), ("coefficients out", LATENCY_2D, 64))
    for i, (name, *_r) in enumerate(rows):
        s += text(x0 - 14, y + 13 + 28 * i, name, 16, INK2, 500, "end") + f'<rect x="{x0}" y="{y + 28 * i}" width="{x1 - x0}" height="16" rx="8" fill="{PANEL}"/>'
    s += "".join(f'<path d="M{n(x0 + p * c)} {y + 80}v{6 if c % 64 else 11}" stroke="{DOT}" stroke-width="1.5"/>' for c in range(0, last + 1, 16))
    sc.static(s)
    for f in range(nb):
        for i, (_, off, span) in enumerate(rows):
            a, z = off + 64 * f, min(off + 64 * f + span, last)
            keys = [(at(a), (.001, 1), "cut")] + [(at(a + (z - a) * q / 8), (q / 8, 1), "lin") for q in range(1, 9)]
            half = i == 1                                  # two blocks share the memory
            sc.actor(f'<rect width="{n(p * (z - a) - 2.5)}" height="{7 if half else 16}" rx="{3.5 if half else 8}" fill="{FRAME[f]}"/>',
                     pos=(x0 + p * a + 1.2, y + 28 * i + (9 * (f % 2) if half else 0)), scale=keys, life=(at(a), dur + 1))
    keys = [(at(0), (x0, y - 8), "cut")] + [(at(c), (x0 + p * c, y - 8), "lin") for c in [*range(2, last, 6), last]]
    sc.actor(f'<path d="M0 0V88" stroke="{INK}" stroke-width="2.4"/><circle r="4.5" fill="{INK}"/>', pos=keys)
