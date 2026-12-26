"""The signal-flow graph of the DCT folded onto three units, clock by clock.

Above: the radix-2 graph of the paper with its 12 butterflies and 5 rotations.  A bead is a word; its
line is lit while the word lies in the memory.  Below: the schedule.  Each operation drops onto the
unit and into the clock in which it is done.  Everything follows ``dct8.trace``.
"""
from __future__ import annotations

import math

from dct8 import flowgraph as fg
from dct8.processor import Config
from dct8.trace import LATENCY, P, UNITS, follow

from .colors import AMBER_TEXT, CARD, DOT, FRAME, FRAME_TEXT, GROUND, INK, INK2, LINE, PANEL, TEXT, ground
from .motion import Scene, n
from .shelf import ANGLE, MONO, PHASE, _arc, fmt, text

W, H = 1400, 800
LANE0, LANE = 156, 49
TILE, START, REAR, END = 62, 104, 1118, 1236            # pixels, first wire, begin and end of the rearranging
HALF = 32                                               # half width of a butterfly
AT = {"S0": 160, "S1": 160, "S2": 160, "S3": 160, "T0": 288, "T1": 288, "T2": 378, "T3": 378,
      "U0": 500, "U3": 584, "U1": 668, "U2": 752, "V0": 858, "V1": 922, "W1": 1000, "W2": 1000, "W3": 1064}
GX, GP, GY, GR = 178, 34.6, 620, 47                     # schedule: left edge, width of a clock, first row, pitch of the rows
ROWS = dict(zip(UNITS, range(3)))
NAMES = ("Butterfly 0", "Butterfly 1", "CORDIC unit")
BUSY = ("7 of 8 clocks", "5 of 8 clocks", "5 of 8 clocks")


def lanes() -> dict:
    """Row of every word: the graph is drawn in place, results take the rows of the operands."""
    r = {f"x{i}": i for i in range(8)}
    for op in fg.OPS:
        r[op.outs[0]], r[op.outs[1]] = r[op.ins[0]], r[op.ins[1]]
    return r


ROW = lanes()


def ly(r: float) -> float:
    return LANE0 + LANE * r


def middle(op) -> tuple:
    return AT[op.name], (ly(ROW[op.ins[0]]) + ly(ROW[op.ins[1]])) / 2


def wire(name: str) -> tuple:
    """x where a word starts and where it ends."""
    a = START if name.startswith("x") else AT[fg.PRODUCER[name]] + (HALF if fg.OP_BY_NAME[fg.PRODUCER[name]].unit == "BF" else 0)
    if name.startswith("Y"):
        return a, REAR
    op = fg.OP_BY_NAME[fg.CONSUMER[name]]
    return a, AT[op.name] - (HALF if op.unit == "BF" else 0)


def slot(unit: str, clock: float) -> tuple:
    return GX + GP * (clock + .5), GY + GR * ROWS[unit]


def pace(clocks: int, slow: float = 1.0) -> list[float]:
    t = [1.0]
    for c in range(clocks):
        t.append(t[-1] + slow * (1.35 if c < 8 else 1.15 if c < 17 else .75 if c < 25 else .5))
    return t


def scene(blocks, cfg: Config = Config(), slow: float = 1.0, hold: float = 4.5) -> Scene:
    tr = follow(blocks, cfg)
    last = tr.clocks
    T = pace(last, slow)
    dur = T[last] + hold

    def at(c: float) -> float:
        i = max(0, min(int(math.floor(c)), last - 1))
        return T[i] + (c - i) * (T[i + 1] - T[i]) if c >= 0 else T[0] + c * (T[1] - T[0])
    sc = Scene(W, H, dur, "Seventeen operations on three units",
               "The signal-flow graph of the DCT has 12 butterflies and 5 rotations. Each operation drops onto one of three units and into the clock in which "
               "it is done. Every eight clocks the units have done all 17 operations once.", poster=at(16.2))
    for i, c in enumerate(FRAME):
        sc.defs(f'<radialGradient id="g{i}"><stop offset="0" stop-color="{c}" stop-opacity=".5"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
    sc.static(ground(W, H))
    _graph(sc)
    _schedule(sc, at, last, dur)
    _beads(sc, tr, at)
    _operations(sc, tr, at, dur)
    _ends(sc, tr, blocks, at, dur)
    _header(sc, tr, at, last, dur)
    return sc


def _graph(sc: Scene) -> None:
    s = ""
    for a, b, t in ((122, 198, "stage 1"), (250, 416, "stage 2"), (462, 790, "stage 3"), (828, 1090, "rotations"), (REAR, END, "in order")):
        s += f'<rect x="{a}" y="{LANE0 - 24}" width="{b - a}" height="{7 * LANE + 48}" rx="12" fill="{PANEL}"/>' + text((a + b) / 2, LANE0 - 32, t, 16, INK2, 550, "middle")
    d = "".join(f"M{n(a)} {n(ly(ROW[w]))}H{n(b)}" for w in ROW for a, b in [wire(w)])
    d += "".join(_out(k) for k in range(8))
    for op in fg.OPS:
        d += _shape(op)
    sc.static(s + f'<path d="{d}" stroke="{LINE}" stroke-width="2.2" fill="none"/>')


def _out(k: int) -> str:
    y0, y1, m = ly(ROW[f"Y{k}"]), ly(k), (REAR + END) / 2
    return f"M{REAR} {n(y0)}C{n(m)} {n(y0)} {n(m)} {n(y1)} {END} {n(y1)}"


def _shape(op) -> str:
    x, _ = middle(op)
    a, b = ly(ROW[op.ins[0]]), ly(ROW[op.ins[1]])
    if op.unit != "BF":
        return f"M{x} {n(a)}V{n(b)}"
    return f"M{x - HALF} {n(a)}H{x + HALF}M{x - HALF} {n(b)}H{x + HALF}M{x - HALF} {n(a)}L{x + HALF} {n(b)}M{x - HALF} {n(b)}L{x + HALF} {n(a)}"


def _chip(name: str, fill: str, edge: str, ink: str) -> str:
    """The mark of an operation: round for a butterfly, square for a rotation."""
    r = 16 if name[0] in "STU" else 5
    return (f'<rect x="-16" y="-16" width="32" height="32" rx="{r}" fill="{fill}" stroke="{edge}" stroke-width="2"/>' + text(0, 5, name, 13.5, ink, 700, "middle"))


def _node(op, fill, edge, ink) -> str:
    x, y = middle(op)
    s = f'<g transform="translate({n(x)} {n(y)})">{_chip(op.name, fill, edge, ink)}</g>'
    if op.unit != "BF":
        a, b = ly(ROW[op.ins[0]]), ly(ROW[op.ins[1]])
        s = f'<circle cx="{n(x)}" cy="{n(a)}" r="4.5" fill="{edge}"/><circle cx="{n(x)}" cy="{n(b)}" r="4.5" fill="{edge}"/>' + s
    return s


def _schedule(sc: Scene, at, last: int, dur: float) -> None:
    n_col = last - 7                                      # the last operation of the last block starts in clock 32
    s = f'<rect x="24" y="{GY - 40}" width="{W - 48}" height="{3 * GR + 48}" rx="14" fill="{PANEL}"/>'
    for i, (u, name) in enumerate(zip(UNITS, NAMES)):
        y = GY + GR * i
        s += text(40, y + 6, name, 17, AMBER_TEXT if u == "MR" else INK, 650)
        s += f'<path d="{"".join(f"M{n(GX + GP * (c + .5) - 15)} {n(y - 17)}h30v34h-30z" for c in range(n_col))}" fill="{GROUND}" stroke="{LINE}" stroke-width="1" stroke-opacity=".6"/>'
    for c in range(0, n_col, 4):
        s += text(GX + GP * (c + .5), GY + 3 * GR - 6, f"{c}", 15, INK2, 600 if c % 8 == 0 else 400, "middle", MONO)
    s += text(40, GY + 3 * GR - 6, "clock", 15, INK2)
    sc.static(s)
    keys = [(at(0), (GX + GP * .5, 0), "cut")] + [(at(c), (GX + GP * (c + .5), 0), "o") for c in range(1, n_col)]
    keys = [keys[0]] + [k for c in range(1, n_col) for k in ((at(c - .12), (GX + GP * (c - .5), 0), "lin"), (at(c + .06), (GX + GP * (c + .5), 0), "io"))]
    sc.actor(f'<rect x="-18" y="{GY - 32}" width="36" height="{3 * GR + 34}" rx="8" fill="none" stroke="{INK}" stroke-width="2"/>', pos=keys, life=(0, at(n_col - .1)))
    # one period in the end: all seventeen operations
    for c0, t in ((9, 25), (17, 26.2)):
        a, b = GX + GP * c0 + 1, GX + GP * (c0 + 8) - 1
        y0, y1 = GY - 27, GY + 2 * GR + 25
        sc.actor(f'<rect x="{n(a)}" y="{n(y0)}" width="{n(b - a)}" height="{n(y1 - y0)}" rx="8" fill="none" stroke="{INK}" stroke-width="3"/>'
                 + text((a + b) / 2, GY - 48, "8 clocks, all 17 operations", 17, INK, 650, "middle"), life=(at(t), dur + 1), opacity=[(at(t), 0), (at(t + .8), 1)])
    for i, b in enumerate(BUSY):
        sc.actor(text(40, GY + GR * i + 23, "busy in " + b, 13.5, INK2, 500), life=(at(25), dur + 1), opacity=[(at(25), 0), (at(25.8), 1)])


def _beads(sc: Scene, tr, at) -> None:
    """Every word: it runs along its wire, waits, and runs into the next operation."""
    lit, bead = [], []
    for w in tr.words.values():
        f, y = w.block % 3, ly(ROW[w.name])
        col = FRAME[f]
        a, b = wire(w.name)
        wait = (a + b) / 2
        out = w.reader == "out"
        if w.op:
            op = fg.OP_BY_NAME[w.op]
            cx, cy = middle(op)
            done = w.born - 1
            keys = [(at(done + .52), (cx, cy), "lin"), (at(done + .74), (a, y), "lin"), (at(done + 1.0), (wait, y), "o")]
            t0 = done + .52
        else:
            keys = [(at(w.born + .02), (START, y), "lin")] + ([(at(w.born + .5), (wait, y), "o")] if w.cell else [])
            t0 = w.born + .02
        e = w.used
        if out:
            k = int(w.name[1:])
            m, y1 = (REAR + END) / 2, ly(k)
            keys += [(at(e + .10), (wait, y), "lin"), (at(e + .40), (b, y), "lin")]
            for i in range(1, 7):
                t = i / 6
                q = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3)
                keys.append((at(e + .40 + .58 * t), (q[0] * REAR + (q[1] + q[2]) * m + q[3] * END, (q[0] + q[1]) * y + (q[2] + q[3]) * y1), "lin"))
            t1 = e + 1.0
        else:
            cx, cy = middle(fg.OP_BY_NAME[w.reader])
            keys += ([(at(e + .08), (wait, y), "lin")] if w.cell or w.op else []) + [(at(e + .32), (b, y), "i"), (at(e + .48), (cx, cy), "lin")]
            t1 = e + .48
        path = f"M{n(a)} {n(y)}H{n(b)}" + (_out(int(w.name[1:])) if out else "")
        on = (at(t0 + .1), at(e + .95 if out else e + .42))
        lit.append((path, col, on))
        bead.append((f'<circle r="8" fill="{col}" stroke="{CARD}" stroke-width="2"/>', keys, (at(t0), at(t1))))
    for path, col, on in lit:
        sc.actor(f'<path d="{path}" stroke="{col}" stroke-width="4.5" fill="none" stroke-linecap="round"/>', life=on, opacity=[(on[0], 0), (on[0] + .18, .62), (on[1] - .12, .62), (on[1], 0)])
    sc.static("".join(_node(op, CARD, DOT, INK2) for op in fg.OPS))
    for body, keys, life in bead:
        sc.actor(body, pos=keys, life=life)


def _operations(sc: Scene, tr, at, dur: float) -> None:
    for j in tr.jobs:
        op, t, f = fg.OP_BY_NAME[j.op], j.clock, j.block % 3
        col = FRAME[f]
        x, y = middle(op)
        on = (at(t + .26), at(t + 1.0))
        sc.actor(f'<circle cx="{n(x)}" cy="{n(y)}" r="46" fill="url(#g{f})"/><path d="{_shape(op)}" stroke="{col}" stroke-width="4" fill="none"/>' + _node(op, col, col, CARD),
                 life=on, opacity=[(on[0], 0), (at(t + .40), 1), (at(t + .80), 1), (on[1], 0)])
        if op.unit != "BF":
            sc.actor(text(x + 21, y - 14, ANGLE[j.k], 16, FRAME_TEXT[f], 700), life=(at(t + .3), at(t + 1.3)))
        (sx, sy) = slot(j.unit, t)
        keys = [(at(t + .50), (x, y), "lin")]
        for i in range(1, 8):                             # it falls: first slowly, then faster, and settles
            q = i / 7
            keys.append((at(t + .50 + .44 * q), (x + (sx - x) * q, y + (sy - y) * q ** 1.7), "lin"))
        sc.actor(_chip(j.op, col, CARD, CARD), pos=keys, life=(at(t + .50), dur + 1), scale=[(at(t + .94), 1), (at(t + 1.0), 1.16, "o"), (at(t + 1.18), .94)])


def _ends(sc: Scene, tr, blocks, at, dur: float) -> None:
    """Pixels on the left, coefficients on the right."""
    nb = len(blocks)
    for b, x in enumerate(blocks):
        t0, t1 = (at(P * b - .5) if b else 0.0), (at(P * b + P - .5) if b + 1 < nb else dur + 1)
        for i, v in enumerate(x):
            g = int(v) + 128
            sc.actor(f'<rect x="-17" y="-17" width="34" height="34" rx="7" fill="rgb({g},{g},{g})" stroke="{FRAME[b % 3]}" stroke-width="3"/>', pos=(TILE, ly(i)), life=(t0, t1),
                     opacity=[(at(P * b + i), 1), (at(P * b + i + .5), .3)])
    sc.static("".join(text(TILE + 24, ly(i) - 8, f"x{i}", 14, INK2, 600) for i in range(8)))
    for k in range(8):
        sc.static(f'<circle cx="{END}" cy="{n(ly(k))}" r="5" fill="{DOT}"/>' + text(END + 14, ly(k) + 6, f"Y{k}", 17, INK2, 600))
        for b in range(nb):
            t = LATENCY + P * b + k
            w = tr.word(b, f"Y{k}")
            life = (at(t), at(t + P) if b + 1 < nb else dur + 1)
            sc.actor(f'<circle cx="{END}" cy="{n(ly(k))}" r="6.5" fill="{FRAME[b % 3]}"/>' + text(END + 48, ly(k) + 7, fmt(tr.real(w)), 20, FRAME_TEXT[b % 3], 700, "start", MONO), life=life)


CAPTIONS = [
    (None, "The graph of an 8-point DCT: 12 butterflies and 5 rotations. One circuit for each would be large."),
    (1, "So the operations share three units. Each one drops into its unit and its clock."),
    (4, "A line is lit while its word lies in the memory and waits for the next operation."),
    (8, "The second block enters while the first is still inside. Now the units work for both."),
    (16, "The coefficients come out of the graph in a mixed order. The output buffer sorts them."),
    (25, "In any eight clocks the three units do each of the 17 operations once: the schedule repeats."),
]


def _header(sc: Scene, tr, at, last: int, dur: float) -> None:
    sc.static(text(34, 50, "Seventeen operations on three units", 31, INK, 700))
    for i, (c, s) in enumerate(CAPTIONS):
        t0 = at(c) if c is not None else 0.0
        t1 = at(CAPTIONS[i + 1][0]) if i + 1 < len(CAPTIONS) else dur + 1
        sc.actor(text(34, 84, s, 20, TEXT), life=(t0, t1), opacity=[(t0, 1 if c is None else 0), (t0 + .3, 1)])
    x, y, r = PHASE
    s = f'<circle cx="{x}" cy="{y}" r="{r - 7}" fill="{CARD}"/>' + "".join(_arc(x, y, r, ph * 45 - 86, 37, LINE, 6) for ph in range(P))
    sc.static(s + text(x - r - 14, y + 7, "clock", 19, INK2, 500, "end"))
    sc.static(text(1072, y + 1, "words in the memory", 16, INK2, 500, "end") + text(1072, y + 21, "19 places", 14, INK2, 400, "end"))
    for t in range(last + 1):
        t0, t1 = (at(t) if t else 0.0), (at(t + 1) if t < last else dur + 1)
        live = sum(w is not None for w in tr.cells[t].values())
        sc.actor(_arc(x, y, r, (t % P) * 45 - 86, 37, FRAME[min(t // P, 2)] if t < last else LINE, 8) + text(x, y + 10, f"{t}", 28, INK, 700, "middle", MONO)
                 + text(1086, y + 14, f"{live}", 32, INK, 700, "start", MONO), life=(t0, t1))
