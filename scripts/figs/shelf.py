"""The memory-based processor at work: 19 words of memory as one shelf, the two units above it.

In every clock the units read words from the shelf, compute, and write the results back.  Below each
place of the shelf a strip shows which block it has held in the last clocks.  Everything follows
``dct8.trace``, so a card lies at clock t where the cycle-accurate model holds its word; the bars of a
card are the weights with which the eight samples enter the word, the number is its value.
"""
from __future__ import annotations

import math

import numpy as np

from dct8 import cordic2
from dct8.processor import Config
from dct8.trace import CELLS, LATENCY, P, Trace, follow

from .colors import AMBER, AMBER_TEXT, CARD, DOT, FRAME, FRAME_SOFT, FRAME_TEXT, GROUND, INK, INK2, LINE, PANEL, TEXT, ground
from .motion import Scene, actor, n

SANS = "Inter,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','SF Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

W, H = 1400, 800
CARD_W, CARD_H = 58, 50
# ------------------------------------------------------------------ places
PITCH, GAP, SHELF_Y = 67, 20, 428
UNIT_Y0, UNIT_Y1 = 112, 324                             # top and bottom of the unit boxes
PORT_Y = 288
BOX = {"BF0": (122, 372), "BF1": (384, 634), "MR": (664, 1018)}
MID = {u: (a + b) / 2 for u, (a, b) in BOX.items()}
PORTS = {u: tuple(MID[u] + d for d in (-91.5, -30.5, 30.5, 91.5)) for u in ("BF0", "BF1")} | {"MR": (697, 759, 868, 930)}
DIAL = {"A": (728, 192), "B": (899, 192)}
DIAL_R = 48
QUEUE_X, QUEUE_Y = 66.5, 296
DOCK_X, DOCK_Y, DOCK_P = (1084, 1247), 168, 44
ROLL_Y0, ROLL_Y1, ROW = 462, 702, 12.0                  # history of the shelf: 12 units per clock
PHASE = (1322, 56, 37)
ANGLE = {1: "π/16", 2: "π/8", 3: "3π/16"}
GROUPS = (("IB", "input"), ("BM", "butterfly buffers, 8 words"), ("MM", "memory bank, 5 words"), ("OB", "output buffer, 5 words"))
#: parts of a clock: read, compute, write
LIFT, ARRIVE, MEET, READY, DROP, LAND = .05, .37, .43, .66, .70, .98


def _cells() -> dict:
    x, out, last = 33 + PITCH / 2, {}, "IB"
    for c in CELLS:
        x += GAP if c[0] != last else 0
        out[c], last = x, c[0]
        x += PITCH
    return out


CELL_X = _cells()


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;")


def text(x, y, s, size, fill=INK, weight=400, anchor="start", font=SANS, extra="") -> str:
    return (f'<text x="{n(x)}" y="{n(y)}" font-family="{font}" font-size="{n(size)}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{extra}>{esc(s)}</text>')


def fmt(v: float) -> str:
    return f"{int(np.floor(abs(v) + 0.5)) * (1 if v >= 0 else -1)}".replace("-", "−")


def bars(recipe, w: float, h: float, color: str, y0: float = 0.0, gap: float = 0.24) -> str:
    """Eight bars around a zero line: the weights of x0 ... x7, scaled to the largest."""
    m, p, up, down = np.abs(recipe).max(), w / 8, "", ""
    for i, v in enumerate(recipe):
        b = abs(v) / m * h / 2
        if b < 0.04 * h:
            continue
        d = f"M{n(-w / 2 + p * (i + gap / 2))} {n(y0)}h{n(p * (1 - gap))}v{n(-b if v > 0 else b)}h{n(-p * (1 - gap))}z"
        up, down = (up + d, down) if v > 0 else (up, down + d)
    s = f'<path d="M{n(-w / 2)} {n(y0)}h{n(w)}" stroke="{color}" stroke-opacity=".45" stroke-width="1"/>'
    return s + (f'<path d="{up}" fill="{color}"/>' if up else "") + (f'<path d="{down}" fill="{color}" fill-opacity=".62"/>' if down else "")


def card(recipe, value, color: str, w=CARD_W, h=CARD_H) -> str:
    """A word: its bars, and its value below them (none when ``value`` is None)."""
    s = f'<rect x="{n(-w / 2)}" y="{n(-h / 2)}" width="{w}" height="{h}" rx="9" fill="{CARD}" stroke="{color}" stroke-width="1.8"/>'
    if value is None:
        return s + bars(recipe, w - 12, h - 10, color)
    return s + bars(recipe, w - 12, h - 23, color, -8) + text(0, h / 2 - 5.5, fmt(value), 14, INK, 600, "middle", MONO)


def pace(clocks: int, slow: float = 1.0) -> list[float]:
    """Seconds at the start of every clock: slow at first, then faster."""
    t = [0.8]
    for c in range(clocks):
        t.append(t[-1] + slow * (2.1 if c < 2 else 1.7 if c < 8 else 1.35 if c < 16 else 0.9 if c < 24 else 0.55))
    return t


def curve(a, b, k: int = 7) -> list:
    """Way between two places, up or down at both ends: points for t = 1/k ... 1."""
    (x0, y0), (x1, y1) = a, b
    lo = max(min(y0, y1) + 62, (y0 + y1) / 2)           # both ends leave towards the space between units and shelf
    c1, c2 = (x0, lo if y0 < y1 else y0 - (y0 - lo)), (x1, lo)
    out = []
    for i in range(1, k + 1):
        t = i / k
        w = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3)
        out.append((t, tuple(w[0] * p + w[1] * q + w[2] * r + w[3] * s for p, q, r, s in zip(a, c1, c2, b))))
    return out


def curve_path(a, b) -> str:
    (x0, y0), (x1, y1) = a, b
    lo = max(min(y0, y1) + 62, (y0 + y1) / 2)
    return f"M{n(x0)} {n(y0)}C{n(x0)} {n(lo)} {n(x1)} {n(lo)} {n(x1)} {n(y1)}"


def fly(a, b, t0: float, t1: float) -> list:
    """Key frames of a flight: slow start, slow end."""
    ease = lambda u: u * u * (3 - 2 * u)                                                # noqa: E731
    inv = lambda v: next(u / 60 for u in range(61) if ease(u / 60) >= v - 1e-9)         # noqa: E731
    return [(t0, a, "lin")] + [(t0 + (t1 - t0) * inv(s), p, "lin") for s, p in curve(a, b)]


def cell_at(c) -> tuple:
    return CELL_X[c], SHELF_Y


def dock_at(k: int) -> tuple:
    return DOCK_X[k % 2], DOCK_Y + DOCK_P * (k // 2)


# ------------------------------------------------------------------------------------------------ scene
def scene(blocks, cfg: Config = Config(), slow: float = 1.0, hold: float = 3.6, hooks: bool = False) -> Scene:
    """The film.  With ``hooks`` the parts that depend on the samples carry data attributes, for the player of the results page."""
    tr = follow(blocks, cfg)
    last = tr.clocks
    T = pace(last, slow)
    dur = T[last] + hold

    def at(c: float) -> float:
        """Clock (with fraction) -> seconds."""
        i = max(0, min(int(math.floor(c)), last - 1))
        return T[i] + (c - i) * (T[i + 1] - T[i]) if c >= 0 else T[0] + c * (T[1] - T[0])
    sc = Scene(W, H, dur, "A memory-based DCT processor, clock by clock",
               "Samples enter one per clock. In every clock two butterflies and one CORDIC unit read words from 19 memory places, compute, and write "
               "the results back. After 16 clocks the coefficients leave in order. Strips below the places show which block each place has held.", poster=at(12.52))
    for i, c in enumerate(FRAME):
        sc.defs(f'<radialGradient id="sh-g{i}"><stop offset="0" stop-color="{c}" stop-opacity=".5"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
    sc.defs(f'<clipPath id="sh-roll"><rect x="20" y="{ROLL_Y0}" width="{W - 26}" height="{ROLL_Y1 - ROLL_Y0}"/></clipPath>'
            f'<linearGradient id="sh-fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GROUND}" stop-opacity="0"/><stop offset="1" stop-color="{GROUND}"/></linearGradient>')
    sc.static(ground(W, H))
    _roll(sc, tr, at, dur)
    _plan(sc, tr)
    tag = (lambda kind, *v: f'data-{kind}="{" ".join(map(str, v))}"') if hooks else (lambda *_: "")
    _units(sc, tr, at, tag)
    _words(sc, tr, at, dur, tag)
    _queue(sc, tr, blocks, at, tag)
    _header(sc, at, last, dur)
    sc.static(_legend())
    return sc


def _plan(sc: Scene, tr: Trace) -> None:
    """Everything that stands still: units, ports, shelf, docks and the ways between them."""
    ways = dict.fromkeys(way for w in tr.words.values() if w.block == 0 for way in _ways(w) if way)
    s = f'<path d="{"".join(curve_path(a, b) for a, b in ways)}" stroke="{LINE}" stroke-width="1.3" stroke-opacity=".5" fill="none"/>'
    for u, name in (("BF0", "Butterfly 0"), ("BF1", "Butterfly 1"), ("MR", "CORDIC unit")):
        a, b = BOX[u]
        s += (f'<rect x="{a}" y="{UNIT_Y0}" width="{b - a}" height="{UNIT_Y1 - UNIT_Y0}" rx="16" fill="{PANEL}" stroke="{AMBER if u == "MR" else LINE}" '
              f'stroke-width="{2 if u == "MR" else 1.6}"/>')
        s += text(a + 14, UNIT_Y0 + 23, name, 16.5, AMBER_TEXT if u == "MR" else INK, 650)
        s += "".join(_port(x) for x in PORTS[u])
        labels = ("a", "b", "a + b", "a − b") if u != "MR" else ("u", "v", "u′", "v′")
        s += "".join(text(x, PORT_Y - CARD_H / 2 - 7, t, 14, INK2, 500, "middle") for x, t in zip(PORTS[u], labels))
        if u != "MR":
            s += f'<path d="{_cross(MID[u])}" stroke="{DOT}" stroke-width="2.2" fill="none" stroke-linecap="round"/>' + _signs(MID[u])
    for k, t in (("A", "1. turn"), ("B", "2. scale")):
        s += _dial(*DIAL[k])
        s += text(DIAL[k][0] + DIAL_R + 7, DIAL[k][1] - 30, t, 14.5, INK2, 550)
    for (bank, i), x in CELL_X.items():
        s += (f'<rect x="{n(x - 31.5)}" y="{n(SHELF_Y - 28)}" width="63" height="56" rx="11" fill="{CARD}" stroke="{LINE}" stroke-width="1.6"/>'
              + text(x, SHELF_Y + 6, f"{i}", 17, LINE, 500, "middle", MONO))
    for bank, name in GROUPS:
        xs = [x for (b, _), x in CELL_X.items() if b == bank]
        s += text(xs[0] - 30, SHELF_Y - 37, name, 16, TEXT, 600)
    s += text(1050, UNIT_Y0 + 23, "Coefficients, in order", 16.5, INK, 650)
    for k in range(8):
        x, y = dock_at(k)
        s += (f'<rect x="{n(x - 29)}" y="{n(y - 19)}" width="58" height="38" rx="8" fill="{GROUND}" stroke="{LINE}" stroke-width="1.5" stroke-dasharray="4 4"/>'
              + text(x + 37, y - 4, f"Y{k}", 14.5, INK2, 600))
    s += text(34, UNIT_Y0 + 23, "Pixels", 16.5, INK, 650)
    sc.static(s)


def _port(x: float) -> str:
    return f'<rect x="{n(x - 29)}" y="{n(PORT_Y - 25)}" width="58" height="50" rx="9" fill="{GROUND}" stroke="{LINE}" stroke-width="1.4" stroke-dasharray="3 4"/>'


def _cross(x: float) -> str:
    """The butterfly: a and b on the left, sum and difference on the right."""
    y0, y1 = 162, 226
    return f"M{n(x - 78)} {y0}H{n(x + 78)}M{n(x - 78)} {y1}H{n(x + 78)}M{n(x - 40)} {y0}L{n(x + 40)} {y1}M{n(x - 40)} {y1}L{n(x + 40)} {y0}"


def _signs(x: float) -> str:
    s = "".join(f'<circle cx="{n(x + d)}" cy="{y}" r="4" fill="{DOT}"/>' for d in (-78, 78) for y in (162, 226))
    return s + text(x + 56, 155, "+", 19, INK, 700, "middle") + text(x + 56, 219, "−", 19, INK, 700, "middle")


def _dial(x: float, y: float) -> str:
    r = DIAL_R
    s = f'<circle cx="{n(x)}" cy="{n(y)}" r="{r}" fill="{CARD}" stroke="{AMBER}" stroke-width="1.8"/>'
    s += f'<path d="M{n(x - r + 5)} {n(y)}H{n(x + r - 5)}M{n(x)} {n(y - r + 5)}V{n(y + r - 5)}" stroke="{LINE}" stroke-width="1.2"/>'
    for a in range(0, 360, 45):
        c, q = math.cos(math.radians(a)), math.sin(math.radians(a))
        s += f'<path d="M{n(x + (r - 1) * c)} {n(y + (r - 1) * q)}L{n(x + (r - 7) * c)} {n(y + (r - 7) * q)}" stroke="{AMBER}" stroke-width="1.4"/>'
    return s


def _ways(w) -> tuple:
    """The two flights of a word: (from its maker to its cell, from its cell to its reader), as pairs of places."""
    made, read = None, None
    here = cell_at(w.cell) if w.cell else (QUEUE_X, QUEUE_Y)
    if w.op:
        u, j = _unit_of(w.op), _outs(w.op).index(w.name)
        made = ((PORTS[u][2 + j], PORT_Y), here)
    elif w.cell:
        made = ((QUEUE_X, QUEUE_Y), here)
    if w.reader == "out":
        read = (here, dock_at(int(w.name[1:])))
    else:
        u, j = _unit_of(w.reader), _ins(w.reader).index(w.name)
        read = (here, (PORTS[u][j], PORT_Y))
    return made, read


_SCH = None


def _sch():
    global _SCH
    if _SCH is None:
        from dct8 import schedule
        _SCH = schedule.build()
    return _SCH


def _op(name: str):
    from dct8 import flowgraph as fg
    return fg.OP_BY_NAME[name]


def _ins(op: str) -> tuple:
    return _op(op).ins


def _outs(op: str) -> tuple:
    return _op(op).outs


def _unit_of(op: str) -> str:
    return f"BF{_sch().units[op]}" if _op(op).unit == "BF" else "MR"


def _units(sc: Scene, tr: Trace, at, tag) -> None:
    """Glow, crossing words and turning vectors while a unit works."""
    names = {1: "stage 1", 2: "stage 2", 3: "stage 3"}
    for j in tr.jobs:
        t, f = j.clock, j.block % 3
        col = FRAME[f]
        if j.unit != "MR":
            x, (a, b) = MID[j.unit], BOX[j.unit]
            on = (at(t + .30), at(t + .92))
            sc.actor(f'<rect x="{a}" y="{UNIT_Y0}" width="{b - a}" height="{UNIT_Y1 - UNIT_Y0}" rx="16" fill="{FRAME_SOFT[f]}" fill-opacity=".55" stroke="{col}" stroke-width="2.4"/>'
                     + "".join(_port(q) for q in PORTS[j.unit])
                     + "".join(text(q, PORT_Y - CARD_H / 2 - 7, s, 14, TEXT, 600, "middle") for q, s in zip(PORTS[j.unit], ("a", "b", "a + b", "a − b")))
                     + text(a + 14, UNIT_Y0 + 23, f"Butterfly {j.unit[2]}", 16.5, INK, 650)
                     + text(b - 14, UNIT_Y0 + 23, names[j.stage], 16, FRAME_TEXT[f], 650, "end")
                     + f'<path d="{_cross(x)}" stroke="{col}" stroke-width="3" fill="none" stroke-linecap="round"/>' + _signs(x),
                     life=on, opacity=[(on[0], 0), (at(t + .40), 1), (at(t + .78), 1), (on[1], 0)])
            for (y0, y1) in ((162, 162), (162, 226), (226, 162), (226, 226)):
                keys = [(at(t + MEET), (x - 78, y0), "lin"), (at(t + MEET + .06), (x - 40, y0), "lin"), (at(t + MEET + .17), (x + 40, y1), "lin"), (at(t + MEET + .23), (x + 78, y1), "lin")]
                sc.actor(f'<circle r="6.5" fill="{col}" stroke="{CARD}" stroke-width="1.6"/>', pos=keys, life=(at(t + MEET), at(t + MEET + .25)))
            continue
        _turn(sc, tr, j, at, tag)


def _turn(sc: Scene, tr: Trace, j, at, tag) -> None:
    """A pair of words as a vector: it turns in the first clock and gets its length back in the second."""
    t, f = j.clock, j.block % 3
    col = FRAME[f]
    u, v = (tr.real(tr.word(j.block, q)) for q in j.ins)
    most = max(math.hypot(*(tr.real(tr.word(j.block, q)) for q in i.ins)) for i in tr.jobs if i.block == j.block and i.unit == "MR")
    c = cordic2.stage_coefs(j.k, tr.cfg.mr_mode)
    turn = -math.degrees(math.atan2(c[0].imag, c[0].real)) if tr.cfg.mr_mode == "table1" else -math.degrees(j.k * math.pi / 16)
    long = (DIAL_R - 9) * (0.42 + 0.58 * math.hypot(u, v) / most)
    short = long / 1.35
    a0 = -math.degrees(math.atan2(v, u))                    # the drawing has y downwards
    arrow = f'<path d="M0 0H{n(long - 6)}" stroke="{col}" stroke-width="4" stroke-linecap="round"/><path d="M{n(long)} 0l-13 -6.5v13z" fill="{col}"/>'
    (xa, ya), (xb, yb) = DIAL["A"], DIAL["B"]
    k = short / long
    r = DIAL_R - 7
    p0, p1 = ((r * math.cos(math.radians(q)), r * math.sin(math.radians(q))) for q in (a0, a0 + turn))
    wedge = f'<path d="M0 0L{n(p0[0])} {n(p0[1])}A{r} {r} 0 0 0 {n(p1[0])} {n(p1[1])}Z" fill="{col}" fill-opacity=".2"/>'
    glow = f'<circle r="{DIAL_R}" fill="{FRAME_SOFT[f]}" fill-opacity=".55" stroke="{col}" stroke-width="3"/>'
    for name, q0, q1 in (("A", t + .34, t + 1.0), ("B", t + 1.0, t + 1.62)):
        sc.actor(glow, pos=DIAL[name], life=(at(q0), at(q1 + .1)), opacity=[(at(q0), 0), (at(q0 + .08), 1), (at(q1), 1), (at(q1 + .1), 0)])
    sc.actor(wedge, pos=DIAL["A"], attr=tag("q", j.block, j.op), life=(at(t + .5), at(t + 1.02)), opacity=[(at(t + .55), 0), (at(t + .85), 1), (at(t + .95), 1), (at(t + 1.02), 0)])
    sc.actor(arrow, attr=tag("r", j.block, j.op), pos=[(at(t + .94), (xa, ya)), (at(t + 1.10), (xb, yb))], rotate=[(at(t + .50), a0), (at(t + .90), a0 + turn)],
             scale=[(at(t + .40), .1), (at(t + .50), k, "o"), (at(t + .90), 1), (at(t + 1.16), 1), (at(t + 1.45), k), (at(t + 1.62), k), (at(t + 1.70), .1)],
             life=(at(t + .40), at(t + 1.70)))
    p = c[0]
    turn_by = f"{p.real:.0f} + {p.imag:.0f}j" if tr.cfg.mr_mode == "table1" else ""
    sc.actor(text(0, 0, ANGLE[j.k], 19, FRAME_TEXT[f], 700) + text(-1, 19, turn_by, 12.5, TEXT, 500, "start", MONO), pos=(xa + DIAL_R + 7, ya + 2), life=(at(t + .40), at(t + 1.0)))
    sc.actor(text(0, 0, f"÷ {abs(p):.1f}", 16, FRAME_TEXT[f], 700), pos=(xb + DIAL_R + 7, yb + 2), life=(at(t + 1.0), at(t + 1.7)))


def _words(sc: Scene, tr: Trace, at, dur: float, tag) -> None:
    lines, cards, docks = [], [], []
    n_blocks = 1 + max(b for b, _ in tr.words)
    for w in tr.words.values():
        f = w.block % 3
        col = FRAME[f]
        made, read = _ways(w)
        b, e = w.born, w.used
        keys, s0 = [], 0.0
        if w.op == "" and w.cell is None:                    # an odd sample goes straight to the butterfly
            s0 = at(b + LIFT)
            keys += fly(*read, s0, at(b + ARRIVE))
            lines.append((read, b + LIFT, b + ARRIVE, col))
        else:
            if w.op == "":                                   # an even sample waits in the input buffer
                s0, t0, t1 = at(b + .30), b + .34, b + LAND
                b += 1
            else:
                s0, t0, t1 = at(b - 1 + READY - .08), b - 1 + DROP, b - 1 + LAND
            keys += fly(*made, at(t0), at(t1))
            lines.append((made, t0, t1, col))
        out = w.reader == "out"
        if w.cell is not None:
            stop = e + (LAND if out else ARRIVE)
            keys += fly(*read, at(e + LIFT), at(stop))
            lines.append((read, e + LIFT, stop, col))
        gone = at(e + 1) if out else at(e + MEET + .10)
        size = [(s0, .3 if w.op else .45), (s0 + .12 * (at(w.born + 1) - at(w.born)), 1, "o")]
        opac = [(s0, 0), (s0 + .06 * (at(w.born + 1) - at(w.born)), 1)]
        if not out:
            size += [(at(e + MEET), 1), (gone, .55, "i")]
            opac += [(at(e + MEET), 1), (gone, 0)]
        else:
            size += [(at(e + .45), 1), (at(e + LAND), .8)]
        cards.append(actor(card(w.recipe, tr.real(w), col), attr=tag("w", w.block, w.name), pos=keys, life=(s0, gone), scale=size, opacity=opac))
        if out:
            k, t = int(w.name[1:]), w.used + 1
            x, y = dock_at(k)
            end = at(t + P) if w.block + 1 < n_blocks else dur + 1
            docks.append(actor(f'<circle r="52" fill="url(#sh-g{f})"/>', pos=(x, y), life=(at(t), at(t + .9)), opacity=[(at(t), .95), (at(t + .9), 0, "i")]))
            docks.append(actor(card(w.recipe, None, col, 58, 38), pos=(x, y), life=(at(t), end)))
            docks.append(actor(text(0, 0, fmt(tr.real(w)), 18, FRAME_TEXT[f], 700, "start", MONO), attr=tag("y", w.block, w.name), pos=(x + 37, y + 15), life=(at(t), end)))
    for (a, b), t0, t1, col in lines:
        sc.actor(f'<path d="{curve_path(a, b)}" stroke="{col}" stroke-width="3" fill="none" stroke-linecap="round"/>', life=(at(t0), at(t1 + .14)),
                 opacity=[(at(t0), 0), (at(t0 + .08), .55), (at(t1 - .04), .55), (at(t1 + .14), 0)])
    # the shelf stands in front of the ways; a place that is read stays reserved until the clock ends
    sc.static("".join(f'<rect x="{n(x - 31.5)}" y="{n(SHELF_Y - 28)}" width="63" height="56" rx="11" fill="{CARD}" stroke="{LINE}" stroke-width="1.6"/>'
                      + text(x, SHELF_Y + 6, f"{i}", 17, LINE, 500, "middle", MONO) for (_, i), x in CELL_X.items()))
    for w in tr.words.values():
        if w.cell is not None:
            sc.actor(f'<rect x="-29" y="-25" width="58" height="50" rx="9" fill="{FRAME_SOFT[w.block % 3]}"/>', pos=cell_at(w.cell), life=(at(w.used + LIFT), at(w.used + LAND)))
    sc.items += docks + cards


def _queue(sc: Scene, tr: Trace, blocks, at, tag) -> None:
    """The pixels that wait for their clock, the next one at the bottom."""
    seq = [(b, i, int(v)) for b, x in enumerate(blocks) for i, v in enumerate(x)]
    y = lambda q: QUEUE_Y - (0 if q <= 0 else 29 + 19 * (q - 1))                          # noqa: E731
    for t, (b, i, v) in enumerate(seq):
        g, col = v + 128, FRAME[b % 3]
        first = max(t - 7, 0)                                 # clock in which it comes into sight
        t0 = 0.0 if t <= 7 else at(first - .45)
        keys = [(at(first), (QUEUE_X, y(t - first)), "lin")]
        for c in range(first + 1, t + 1):
            keys += [(at(c - .45), (QUEUE_X, y(t - c + 1)), "lin"), (at(c - .05), (QUEUE_X, y(t - c)), "io")]
        gone = at(t + (.44 if t % 2 == 0 else LIFT + .06))
        big = [(at(t - .45), .56), (at(t - .05), 1)] if t else [(0, 1)]
        opac = [(t0, 0 if t > 7 else 1), (t0 + .25, 1)]
        sc.actor(f'<rect x="-15" y="-15" width="30" height="30" rx="6" fill="rgb({g},{g},{g})" stroke="{col}" stroke-width="3"/>', attr=tag("x", b, i), pos=keys, scale=big, life=(t0, gone), opacity=opac)


def _roll(sc: Scene, tr: Trace, at, dur: float) -> None:
    """History of the shelf: a strip for every word, one row per clock, the present at the top."""
    s = f'<rect x="24" y="{ROLL_Y0 - 6}" width="{W - 48}" height="{ROLL_Y1 - ROLL_Y0 + 6}" rx="12" fill="{PANEL}" fill-opacity=".6"/>'
    sc.static(s)
    body = ""
    for x in CELL_X.values():
        body += f'<path d="M{n(x)} {n(-tr.clocks * ROW)}V{n(30 * ROW)}" stroke="{LINE}" stroke-width="1" stroke-opacity=".45"/>'
    for c in range(0, tr.clocks + 1, P):
        body += (f'<path d="M34 {n(-c * ROW)}H1366" stroke="{DOT}" stroke-width="1.4" stroke-dasharray="2 5"/>'
                 + text(1390, -c * ROW + 5, f"{c}", 14, INK2, 600, "end", MONO))
    for w in tr.words.values():
        if w.cell is None:
            continue
        b = w.born + (1 if w.op == "" else 0)
        x = CELL_X[w.cell]
        body += (f'<rect x="{n(x - 23)}" y="{n(-(w.used + 1) * ROW + 1.2)}" width="46" height="{n((w.used + 1 - b) * ROW - 2.4)}" rx="4" fill="{FRAME[w.block % 3]}"/>')
    keys = [(0, (0, ROLL_Y0), "lin")] + [(at(c), (0, ROLL_Y0 + c * ROW), "lin") for c in range(tr.clocks + 1)]
    sc.actor(actor(body, pos=keys), attr='clip-path="url(#sh-roll)"')
    sc.static(f'<rect x="24" y="{ROLL_Y1 - 46}" width="{W - 48}" height="48" fill="url(#sh-fade)"/>')


CAPTIONS = [
    (0, "The first pixel waits one clock in the input buffer."),
    (1, "The second pixel arrives. A butterfly makes the sum and the difference of the two."),
    (2, "Both results go to the shelf and wait there for their partners."),
    (4, "The same two butterflies serve all three stages. In every clock they read, compute and write back."),
    (8, "The next block comes in without a pause. It takes the places that the first one leaves."),
    (11, "The CORDIC unit takes two words as a vector. It turns the vector, then restores its length."),
    (13, "Some words turn twice. Look at their bars: they become the cosines of the DCT."),
    (16, "16 clocks after the first pixel the first coefficient leaves, then one per clock, in order."),
    (24, "The strips repeat every eight clocks: the same steps, the same 19 places, the next block."),
]


def _header(sc: Scene, at, last: int, dur: float) -> None:
    sc.static(text(34, 50, "A memory-based DCT processor, clock by clock", 31, INK, 700))
    for i, (c, s) in enumerate(CAPTIONS):
        t0 = at(c) if c else 0.0
        t1 = at(CAPTIONS[i + 1][0]) if i + 1 < len(CAPTIONS) else dur + 1
        sc.actor(text(34, 84, s, 20, TEXT), life=(t0, t1), opacity=[(t0, 1 if not c else 0), (t0 + .3, 1)])
    x, y, r = PHASE
    s = f'<circle cx="{x}" cy="{y}" r="{r - 7}" fill="{CARD}"/>'
    for ph in range(P):
        s += _arc(x, y, r, ph * 45 - 90 + 4, 37, LINE, 6)
    sc.static(s + text(x - r - 16, y + 1, "clock", 19, INK2, 500, "end") + text(x - r - 16, y + 21, "ring: its 8 steps", 14, INK2, 400, "end"))
    for t in range(last + 1):
        t0, t1 = (at(t) if t else 0.0), (at(t + 1) if t < last else dur + 1)
        f = min(t // P, 2)
        sc.actor(_arc(x, y, r, (t % P) * 45 - 90 + 4, 37, FRAME[f] if t < last else LINE, 8) + text(x, y + 10, f"{t}", 28, INK, 700, "middle", MONO), life=(t0, t1))


def _arc(cx, cy, r, a0, sweep, color, width) -> str:
    p = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in (a0, a0 + sweep)]
    return (f'<path d="M{n(p[0][0])} {n(p[0][1])}A{r} {r} 0 0 1 {n(p[1][0])} {n(p[1][1])}" stroke="{color}" stroke-width="{width}" '
            f'fill="none" stroke-linecap="round"/>')


def _legend() -> str:
    y = 750
    s = f'<g transform="translate(64 {y})">{card(np.array([0, 1, -1, 0, 0, 1, -1, 0.0]), 14, INK2)}</g>'
    s += text(104, y - 9, "A card is one word. Bars: the pixels in it, added (up)", 16, TEXT) + text(104, y + 12, "or subtracted (down). Number: its value now.", 16, TEXT)
    x = 560
    for i in range(3):
        s += f'<rect x="{x + 17 * i}" y="{y - 22 + 7 * i}" width="13" height="{36 - 8 * i}" rx="3.5" fill="{FRAME[i]}"/>'
    s += text(x + 64, y - 9, "A strip shows how long a word stays in the place above it.", 16, TEXT) + text(x + 64, y + 12, "The newest clock is at the top; dashed lines every 8 clocks.", 16, TEXT)
    x = 1130
    for i, t in enumerate(("first block", "second block", "third block")):
        s += f'<circle cx="{x}" cy="{y - 24 + 23 * i}" r="6.5" fill="{FRAME[i]}"/>' + text(x + 14, y - 18.5 + 23 * i, t, 16, FRAME_TEXT[i], 600)
    return s


def page_data(blocks, cfg: Config = Config()) -> tuple[str, dict]:
    """(the film as SVG with hooks, schedule and places of the words of one block) for the player on the results page.

    The page computes the values itself (artifact/src/model.js); ``golden`` holds what the Python trace says for the
    blocks of the film, so that artifact/tests/selfcheck.js can compare the two."""
    sc = scene(blocks, cfg, hooks=True)
    tr = follow(blocks, cfg)
    words = [{"name": w.name, "cell": list(w.cell) if w.cell else None, "born": w.born, "used": w.used, "op": w.op, "reader": w.reader,
              "from": list(w.parents), "recipe": [round(float(v), 4) for v in w.recipe]} for w in tr.words.values() if w.block == 0]
    jobs = [{"op": j.op, "unit": j.unit, "clock": j.clock, "ins": list(j.ins), "outs": list(j.outs), "stage": j.stage, "k": j.k} for j in tr.jobs if j.block == 0]
    return sc.animated(), {"seconds": [round(t, 4) for t in pace(tr.clocks)], "duration": round(sc.dur, 4), "clocks": tr.clocks, "latency": LATENCY, "color": FRAME, "angle": ANGLE,
                           "length": {k: f"÷ {abs(cordic2.stage_coefs(k, cfg.mr_mode)[0]):.1f}" for k in ANGLE},
                           "dial": DIAL_R, "words": words, "jobs": jobs, "cells": [list(c) for c in CELLS],
                           "golden": {"w": cfg.w, "blocks": [list(map(int, x)) for x in blocks],
                                      "raw": [[tr.word(b, w["name"]).raw for w in words] for b in range(len(blocks))]}}
