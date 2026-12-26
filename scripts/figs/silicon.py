"""Three blocks on the silicon: which cells of the Artix-7 carry which block, clock by clock.

Every cell is drawn where nextpnr placed it (experiments/results/floorplan.json).  A cell lights up in
the colour of a block while its output differs from the idle processor, that is, while it holds or
computes a bit of a word of that block.  Same blocks as in the film of the memory.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

from .colors import (AROUND, CARD, CLOCK, CLOCK_TEXT, DOT, FRAME, FREE_EDGE, GROUND, IDLE, INK, INK2, KIND, LINE, SLICE, SLICE_EDGE, PART, TEXT, ground)
from .motion import Scene, actor, n
from .shelf import MONO, SANS, text

ROOT = Path(__file__).resolve().parents[2]
W, H = 1400, 790


def load() -> dict:
    return json.loads((ROOT / "experiments" / "results" / "floorplan.json").read_text())


def configuration(d: dict, name: str) -> dict:
    return next(c for c in d["configurations"] if c["name"] == name)


class Zoom:
    """The occupied columns of the die side by side; unused block RAM and DSP columns are marks between them."""

    def __init__(self, d: dict, c: dict, x0, y0, w, h, own=lambda q: q[6] < 6, share: int = 4):
        cells = [q for q in c["cells"] if own(q)]
        count = defaultdict(int)
        for q in cells:
            count[q[1]] += 1
        self.cols = [x for x in sorted(count) if count[x] >= share]
        rows = [q[2] for q in cells if q[1] in self.cols]
        self.r0, self.r1 = min(rows), max(rows)
        clk = {y for x, k, a, b in d["die"]["runs"] for y in range(a, b + 1) if k == "H"}
        self.spine = next((y for y in clk if self.r0 < y < self.r1), None)
        hard = {x: k for x, k, *_ in d["die"]["runs"] if k in "BD"}
        self.marks = []
        gap = 15
        pos, x = {}, 0.0
        between = [[(q, hard[q]) for q in sorted(hard) if a < q < b] for a, b in zip(self.cols, self.cols[1:])]
        units = len(self.cols)
        cw = (w - gap * sum(map(len, between)) - 12 * (units - 1)) / units
        for i, col in enumerate(self.cols):
            pos[col] = x0 + x
            x += cw + 12
            if i < len(between):
                for _q, k in between[i]:
                    self.marks.append((x0 + x - 6 + gap / 2, k))
                    x += gap
        self.pos, self.cw, self.sw = pos, cw, (cw - 5) / 2
        self.y0, self.rh = y0, h / (self.r1 - self.r0 + 1)

    def slice(self, x: int, y: int, s: int):
        """Upper left corner, width and height of a slice."""
        return self.pos[x] + s * (self.sw + 5), self.y0 + (y - self.r0) * self.rh, self.sw, self.rh - 4

    def cell(self, q):
        """Rectangle of a LUT (two halves), a carry chain or a flip-flop (two halves), side by side across the slice."""
        k, x, y, s, b, five, _ = q
        px, py, w, h = self.slice(x, y, s)
        u, rh = w - 1.6, (h - 2) / 4
        cy = py + 1 + (3 - b) * rh + .5
        lut, chain, ff = .235 * u, .11 * u, .21 * u
        if k == "L":
            return px + .8 + (lut if not five else 0), cy, lut - .5, rh - 1
        if k in "CM":
            return px + .8 + 2 * lut, py + 1.5, chain - .5, h - 3
        return px + .8 + 2 * lut + chain + (0 if not five else ff), cy, ff - .5, rh - 1


def rect(r, extra="") -> str:
    return f'<rect x="{n(r[0])}" y="{n(r[1])}" width="{n(r[2])}" height="{n(r[3])}"{extra}/>'


def die_map(d: dict, x0, y0, w, h) -> tuple[str, callable]:
    """Columns of the die; returns the drawing and the map from tile to place."""
    die = d["die"]
    fx = lambda x: x0 + (x + .5) / die["columns"] * w                                                          # noqa: E731
    fy = lambda y: y0 + y / die["rows"] * h                                                                     # noqa: E731
    s = f'<rect x="{x0 - 8}" y="{y0 - 8}" width="{w + 16}" height="{h + 16}" rx="10" fill="{CARD}" stroke="{LINE}" stroke-width="2"/>'
    paths = defaultdict(str)
    for x, k, a, b in die["runs"]:
        cw = w / die["columns"] * (.92 if k in "LM" else 1.7)
        paths[k] += f"M{n(fx(x) - cw / 2)} {n(fy(a))}h{n(cw)}V{n(fy(b + 1))}h{n(-cw)}z"
    s += "".join(f'<path d="{p}" fill="{KIND[k]}"/>' for k, p in paths.items())
    return s, lambda x, y: (fx(x), fy(y))


def pace(clocks: int, slow: float = 1.0):
    """Seconds at the start of every clock: slow at first, then faster."""
    t = [2.4]                                             # first the parts, then the clock
    for c in range(clocks):
        t.append(t[-1] + slow * (1.0 if c < 8 else 0.85 if c < 17 else 0.65 if c < 25 else 0.42))
    return t


TURNED = 'transform="matrix(0 1 1 0 0 0)"'               # rows of the die run from left to right
DIE = (50, 142, 372, 190)                               # place of the die: left, top, width, height
ZOOM = (62, 418, 1276, 340)                             # place of the slices
PARTS = {0: "butterflies", 1: "input and butterfly buffers", 2: "CORDIC unit", 3: "memory bank", 4: "output buffer", 5: "control"}
PART_COLOR = dict(zip((0, 1, 3, 4, 2, 5, 6), PART))             # colours of the parts, from the palette of the drawings


def frame(d: dict, c: dict, die=DIE, zoom=ZOOM, box=None) -> tuple[str, Zoom]:
    """The die, the part of it that the design takes, and the empty slices; everything turned by a quarter."""
    dx, dy, dw, dh = die
    s, where = die_map(d, dy, dx, dh, dw)
    z = Zoom(d, c, zoom[1], zoom[0], zoom[3], zoom[2])
    tile = "".join(f"M{n(where(q[1], q[2])[0] - 1.4 + 1.5 * q[3])} {n(where(q[1], q[2])[1])}h1.5v2.1h-1.5z" for q in c["cells"] if q[6] < 6)
    a, b = where(z.cols[0], z.r0), where(z.cols[-1], z.r1 + 1)
    bx = (a[0] - 4, a[1] - 4, b[0] - a[0] + 8, b[1] - a[1] + 8)                        # in the coordinates of the die: x across the columns
    s = f'<g {TURNED}>{s}<path d="{tile}" fill="{INK}"/>' + rect(bx, f' fill="none" stroke="{INK}" stroke-width="1.8" rx="3"') + "</g>"
    zx, zy, zw, zh = box or (zoom[0] - 22, zoom[1] - 20, zoom[2] + 44, zoom[3] + 34)
    p, q, r = bx[1], bx[1] + bx[3], bx[0] + bx[2]                                      # the box on the page: from p to q, lower edge r
    s += (f'<path d="M{n(p)} {n(r)}V{zy - 24}L{zx} {zy}H{zx + zw}L{n(q)} {zy - 24}V{n(r)}z" fill="{INK}" fill-opacity=".05"/>'
          f'<path d="M{n(p)} {n(r)}V{zy - 24}L{zx} {zy}M{n(q)} {n(r)}V{zy - 24}L{zx + zw} {zy}" stroke="{INK}" stroke-opacity=".35" stroke-width="1.3" fill="none"/>')
    s += f'<rect x="{zx}" y="{zy}" width="{zw}" height="{zh}" rx="14" fill="{CARD}" stroke="{LINE}" stroke-width="1.5"/>'
    used = sorted({(q[1], q[2], q[3]) for q in c["cells"] if q[1] in z.pos and z.r0 <= q[2] <= z.r1})
    r3 = ' rx="3"'
    grid = "".join(rect(z.slice(x, y, k), r3) for x in z.cols for y in range(z.r0, z.r1 + 1) if y != z.spine for k in (0, 1))
    g = f'<g fill="{GROUND}" stroke="{FREE_EDGE}" stroke-width="1">{grid}</g>'
    g += f'<g fill="{SLICE}" stroke="{SLICE_EDGE}" stroke-width="1.2">{"".join(rect(z.slice(*u), r3) for u in used)}</g>'
    y0, y1 = z.y0, z.y0 + z.rh * (z.r1 - z.r0 + 1) - 4
    g += "".join(f'<path d="M{n(mx)} {n(y0)}V{n(y1)}" stroke="{KIND[k]}" stroke-width="13"/>' for mx, k in z.marks)
    names = "".join(text(y0 + .17 * (y1 - y0), mx + 4.6, f"{'block RAM' if k == 'B' else 'DSP'} blocks, not used", 12.5, INK, 400, "middle", SANS, ' fill-opacity=".85"') for mx, k in z.marks)
    if z.spine:
        y = z.y0 + (z.spine - z.r0 + .5) * z.rh - 2
        g += f'<path d="M{n(z.pos[z.cols[0]])} {n(y)}H{n(z.pos[z.cols[-1]] + z.cw)}" stroke="{CLOCK}" stroke-width="3"/>'
        names += text(y, zoom[1] - 6, "clock line", 13, CLOCK_TEXT, 400, "middle")
    return s + f"<g {TURNED}>{g}</g>" + names, z


def by_part(c: dict, z: Zoom, around: bool = False) -> str:
    """The cells in the colours of their parts."""
    out = defaultdict(str)
    for q in c["cells"]:
        if q[1] in z.pos and z.r0 <= q[2] <= z.r1 and (around or q[6] < 6):
            out[q[6]] += rect(z.cell(q))
    return f"<g {TURNED}>" + "".join(f'<g fill="{PART_COLOR[g]}">{v}</g>' for g, v in sorted(out.items())) + "</g>"


def legend(x: float, y: float, step: float = 24, size: float = 16.5) -> str:
    return "".join(f'<rect x="{x}" y="{n(y + step * i)}" width="15" height="15" rx="3" fill="{PART_COLOR[g]}"/>' + text(x + 23, y + step * i + 13, t, size, TEXT)
                   for i, (g, t) in enumerate(PARTS.items()))


def scene(slow: float = 1.0, hold: float = 3.0, name: str = "compact, W = 14") -> Scene:
    d = load()
    c = configuration(d, name)
    lat, nf = c["latency"], len(d["blocks"])
    last = lat + 8 * nf
    T = pace(last, slow)
    dur = T[last] + hold

    def at(k: float) -> float:
        i = max(0, min(int(math.floor(k)), last - 1))
        return T[i] + (k - i) * (T[i + 1] - T[i]) if k >= 0 else T[0] + k * (T[1] - T[0])
    sc = Scene(W, H, dur, "Three blocks inside the FPGA, clock by clock",
               "Placed cells of the memory-based processor on an Artix-7. A cell is lit while it holds or computes a bit of a block.", poster=at(16.6))
    for i, col in enumerate(FRAME):
        sc.defs(f'<radialGradient id="h{i}"><stop offset="0" stop-color="{col}" stop-opacity=".42"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
    s, z = frame(d, c)
    dx, dy, dw, dh = DIE
    s = ground(W, H) + s + text(dx - 8, dy - 20, "Artix-7 XC7A50T, whole die", 17, INK2)
    s += text(dx + 232, dy - 20, f"{c['slices']} of 8,150 slices", 17, INK, 600)
    inside = [i for i, q in enumerate(c["cells"]) if q[1] in z.pos and q[6] < 6 and z.r0 <= q[2] <= z.r1]
    around = [q for q in c["cells"] if q[1] in z.pos and q[6] == 6 and z.r0 <= q[2] <= z.r1]
    s += f'<g {TURNED}><g fill="{IDLE}">' + "".join(rect(z.cell(c["cells"][i])) for i in inside) + f'</g><g fill="{AROUND}">' + "".join(rect(z.cell(q)) for q in around) + "</g></g>"
    sc.static(s)
    # ---------------------------------------------------------------- light
    glow: dict = defaultdict(lambda: defaultdict(int))
    on = defaultdict(dict)                                # cell -> clock -> block
    shown = set(inside)
    for f in range(nf):
        for t, lit in enumerate(c["carries"][f]):
            for i in lit:
                if i in shown:
                    on[i][t + 8 * f] = f
                    q = c["cells"][i]
                    glow[q[1], q[2], q[3], f][t + 8 * f] += 1
    light = []
    for (x, y, k, f), per in sorted(glow.items()):
        r = z.slice(x, y, k)
        keys = []
        ts = sorted(per)
        for t in ts:
            v = min(1.0, .25 + per[t] / 9)
            if t - 1 not in per:
                keys.append((at(t), 0, "cut"))
            keys.append((at(t) + .12, v, "lin"))
            if t + 1 not in per:
                keys += [(at(t + 1), v * .8, "lin"), (at(t + 1) + .3, 0, "lin")]
        light.append(actor(f'<ellipse cx="{n(r[0] + r[2] / 2)}" cy="{n(r[1] + r[3] / 2)}" rx="{n(r[2] * .95)}" ry="{n(r[3] * .95)}" fill="url(#h{f})"/>',
                           opacity=keys, life=(at(ts[0]), at(ts[-1] + 1) + .32)))
    for i in inside:
        if not on[i]:
            continue
        keys, prev = [(0.0, IDLE)], None
        for t in range(last + 1):
            v = on[i].get(t)
            if v != prev:
                keys.append((at(t) if t < last else T[last], IDLE if v is None else FRAME[v]))
                prev = v
        light.append(actor(rect(z.cell(c["cells"][i])), fill=keys))
    sc.actor(*light, attr=TURNED)
    sc.actor(by_part(c, z) + legend(x0 := 700, 150, 25) + text(x0, 136, "the parts of the processor", 17, INK, 650), opacity=[(at(.5), 1), (at(1.3), 0)], life=(0, at(1.3)))
    _texts(sc, at, last, dur, c)
    return sc


def _texts(sc: Scene, at, last: int, dur: float, c: dict) -> None:
    lat = c["latency"]
    sc.static(text(40, 50, "Three blocks on the silicon of an FPGA, clock by clock", 31, INK, 700))
    cap = [(None, 0, "Every look-up table, carry chain and flip-flop at its place. First the parts of the processor, then the clock."),
           (0, 8, "A cell lights up while it holds or computes a bit of a block."),
           (8, 16, "The words go round: memory, unit, memory. The second block uses the same cells as the first."),
           (16, lat + 8, "Three blocks share the chip. A place of the memory takes a new word as soon as the old one is read."),
           (lat + 8, 99, "The small design does all the work: the same cells light up again every eight clocks.")]
    for a, b, s in cap:
        t0, t1 = (0.0 if a is None else at(a)), (at(b) if b < last else dur)
        sc.actor(text(40, 82, s, 20, TEXT), life=(t0, t1), opacity=[(t0, 1 if a is None else 0), (min(t0 + .3, t1), 1)])
    sc.static(text(1262, 58, "clock", 20, INK2, 500, "end"))
    for t in range(last):
        t0, t1 = (at(t) if t else 0.0), (at(t + 1) if t + 1 < last else dur)
        sc.actor(text(1360, 64, f"{t}", 52, INK, 700, "end", MONO), life=(t0, t1))
    # cells per block, clock by clock
    x0, x1, y1, h = 640, 1352, DIE[1] + DIE[3], 150
    p = (x1 - x0) / last
    own = {i for i, q in enumerate(c["cells"]) if q[6] < 6}
    num = [[len(own & set(w)) for w in f] for f in c["carries"]]
    top = max(max(f) for f in num)
    s = text(x0 - 16, y1 - 86, "cells that", 16, INK2, 500, "end") + text(x0 - 16, y1 - 66, "carry each block", 16, INK2, 500, "end")
    s += "".join(text(x0 + p * (k + .5), y1 + 22, f"{k}", 14, INK2, 600 if k % 8 == 0 else 400, "middle", MONO) for k in range(0, last, 4)) + text(x0 - 16, y1 + 22, "clock", 14, INK2, 400, "end")
    s += f'<path d="M{x0} {y1}H{x1}" stroke="{DOT}" stroke-width="1.5"/>'
    sc.static(s)
    for f, v in enumerate(num):
        for t, k in enumerate(v):
            if k and t + 8 * f < last:
                b = k / top * h
                w = p / 3 - 1.2
                sc.actor(f'<rect x="{n(x0 + p * (t + 8 * f) + 1.5 + f * (w + 1))}" y="{n(y1 - b)}" width="{n(w)}" height="{n(b)}" rx="1.5" fill="{FRAME[f]}"/>',
                         life=(at(t + 8 * f), dur + 1))
    keys = [(at(0), (x0, y1), "cut")] + [(at(k), (x0 + p * k, y1), "lin") for k in range(1, last + 1)]
    sc.actor(f'<path d="M0 6V{-h - 6}" stroke="{INK}" stroke-width="2.2"/>', pos=keys)
