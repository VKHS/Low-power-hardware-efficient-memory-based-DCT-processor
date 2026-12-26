"""Figures of docs/fpga.md: both memories on the Artix-7, and where the time of a clock goes.

All numbers come from experiments/results/floorplan.json and synthesis.json.
"""
from __future__ import annotations

from pathlib import Path

from .colors import CARD, FRAME, FRAME_PALE, INK, INK2, LINE, PANEL, TEXT, ground, mix
from .motion import Scene, n
from .shelf import MONO, text
from .silicon import PART_COLOR, PARTS, TURNED, Zoom, by_part, configuration, frame, load

W = 1400


def longest(c: dict, z: Zoom) -> str:
    """The longest path from slice to slice, from the ring to the square."""
    pts, prev = [], None
    for p in c["critical_path"]:
        for loc in (p["from"], p["to"]):
            loc = tuple(loc)
            if loc != prev and loc[0] in z.pos and z.r0 <= loc[1] <= z.r1:
                side = next((q[3] for q in c["cells"] if tuple(q[1:3]) == loc and q[6] < 6 and q[0] in "CLF"), 0)
                pts.append(z.slice(loc[0], loc[1], side))
                prev = loc
    ctr = [(r[0] + r[2] / 2, r[1] + r[3] / 2) for r in pts]
    d = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in ctr)
    s = f'<path d="{d}" fill="none" stroke="{CARD}" stroke-opacity=".92" stroke-width="8" stroke-linejoin="round"/><path d="{d}" fill="none" stroke="{INK}" stroke-width="2.8" stroke-linejoin="round"/>'
    s += "".join(f'<circle cx="{n(x)}" cy="{n(y)}" r="4" fill="{INK}" stroke="{CARD}" stroke-width="1.5"/>' for x, y in ctr[1:-1])
    s += f'<circle cx="{n(ctr[0][0])}" cy="{n(ctr[0][1])}" r="7" fill="{CARD}" stroke="{INK}" stroke-width="3"/>'
    x, y = ctr[-1]
    return f"<g {TURNED}>{s}" + f'<rect x="{n(x - 7)}" y="{n(y - 7)}" width="14" height="14" fill="{INK}" stroke="{CARD}" stroke-width="1.5"/></g>'


def floorplan(out) -> None:
    """The processor with the memory of the schedule, and with general multi-port memories."""
    d = load()
    H = 1236
    s = ground(W, H) + text(34, 50, "The processor on an Artix-7, W = 14", 31, INK, 700)
    s += text(34, 84, "Every look-up table, carry chain and flip-flop at its place. Black line: the longest path, from the ring to the square.", 20, TEXT)
    x = 40
    for g, t in PARTS.items():
        s += f'<rect x="{x}" y="106" width="15" height="15" rx="3" fill="{PART_COLOR[g]}"/>' + text(x + 22, 119, t, 16.5, INK2)
        x += 22 + 8.7 * len(t) + 26
    for i, (name, title, note) in enumerate((("compact, W = 14", "Memory with the wires of the schedule", "ARCH = 1"), ("multi-port banks, W = 14", "General multi-port memories", "ARCH = 0"))):
        c = configuration(d, name)
        y = 150 + 544 * i
        f, z = frame(d, c, (50, y + 8, 290, 148), (62, y + 206, 1276, 300), (40, y + 186, 1320, 330))
        s += f + by_part(c, z, True) + longest(c, z)
        lut = sum(p["lut_sites"] for k, p in c["parts"].items() if k != "wrapper")
        ff = sum(p["ff"] for k, p in c["parts"].items() if k != "wrapper")
        s += text(400, y + 34, title, 24, INK, 700) + text(400, y + 60, note, 17, INK2, 500, "start", MONO)
        ns = sum(p["ns"] for p in c["critical_path"])
        for k, (a, b) in enumerate(((f"{c['slices']}", "slices"), (f"{lut:,}", "LUT sites"), (f"{ff}", "flip-flops"), (f"{c['mhz']:.0f} MHz", f"longest path {ns:.1f} ns"))):
            s += text(400 + 215 * k, y + 116, a, 34, INK, 700) + text(400 + 215 * k, y + 142, b, 17, INK2)
    sc = Scene(W, H, 1.0, "Placement of the processor on an Artix-7", "Cells of the processor by part, with the longest path, for both forms of the memory.")
    sc.static(s)
    Path(out).write_text(sc.still(0), encoding="utf-8")


KINDS = (("clock to output", "clock to output"), ("LUT", "LUT"), ("carry chain", "carry chain"), ("routing", "wires"), ("set-up", "set-up"))


def budget(out) -> None:
    """What the longest path is made of, and the look-up tables by part."""
    d = load()
    H = 640
    col = {"clock to output": "#8d8a84", "LUT": FRAME[0], "carry chain": FRAME[2], "routing": FRAME[1], "set-up": "#c9c4b8"}
    s = ground(W, H) + text(34, 50, "Where the time and the area go", 31, INK, 700)
    s += text(34, 96, "Longest path, nanoseconds", 20, INK, 650)
    x = 420
    for k, t in KINDS:
        s += f'<rect x="{x}" y="82" width="15" height="15" rx="3" fill="{col[k]}"/>' + text(x + 22, 95, t, 16.5, INK2)
        x += 22 + 8.7 * len(t) + 28
    rows = [("compact, W = 8", "compact, W = 8"), ("compact, W = 14", "compact, W = 14"), ("multi-port banks, W = 14", "multi-port memories, W = 14")]
    top = max(sum(configuration(d, a)["limits"][2]["ns"].values()) for a, _ in rows)
    k = 640 / top
    for i, (name, t) in enumerate(rows):
        lim = configuration(d, name)["limits"][2]
        y, x = 122 + 44 * i, 300.0
        s += text(284, y + 21, t, 17, TEXT, 500, "end")
        for kind, _ in KINDS:
            v = lim["ns"].get(kind, 0)
            if v:
                s += f'<rect x="{n(x)}" y="{y}" width="{n(v * k - 1.5)}" height="30" rx="4" fill="{col[kind]}"/>'
                if v * k > 44:
                    s += text(x + v * k / 2, y + 20.5, f"{v:.2f}", 15, CARD, 600, "middle", MONO)
                x += v * k
        s += text(x + 12, y + 21, f"{sum(lim['ns'].values()):.1f} ns, {lim['mhz']:.0f} MHz, ends in the {lim['part']}", 16.5, INK, 600)
    s += text(34, 312, "Look-up tables by part, W = 14 (occupied sites after placement)", 20, INK, 650)
    a, b = configuration(d, "compact, W = 14")["parts"], configuration(d, "multi-port banks, W = 14")["parts"]
    s += f'<rect x="900" y="298" width="15" height="15" rx="3" fill="{FRAME[0]}"/>' + text(922, 311, "compact", 16.5, INK2) + f'<rect x="1020" y="298" width="15" height="15" rx="3" fill="{mix(FRAME_PALE[0], PANEL, .3)}" stroke="{LINE}"/>' + text(1042, 311, "multi-port memories", 16.5, INK2)
    names = {"butterfly unit": "butterflies", "butterfly buffers": "input and butterfly buffers", "CORDIC unit": "CORDIC unit", "memory bank": "memory bank", "output buffer": "output buffer", "control": "control"}
    top = max(v["lut_sites"] for q, v in b.items())
    k = 900 / top
    for i, (q, t) in enumerate(names.items()):
        y = 336 + 46 * i
        s += text(284, y + 22, t, 17, TEXT, 500, "end")
        s += f'<rect x="300" y="{y}" width="{n(a[q]["lut_sites"] * k)}" height="15" rx="4" fill="{FRAME[0]}"/>' + text(308 + a[q]["lut_sites"] * k, y + 13.5, f"{a[q]['lut_sites']}", 15.5, INK, 700, "start", MONO)
        s += f'<rect x="300" y="{y + 18}" width="{n(b[q]["lut_sites"] * k)}" height="13" rx="4" fill="{mix(FRAME_PALE[0], PANEL, .3)}" stroke="{LINE}"/>' + text(308 + b[q]["lut_sites"] * k, y + 30, f"{b[q]['lut_sites']}", 15.5, INK2, 500, "start", MONO)
    sc = Scene(W, H, 1.0, "Longest path and look-up tables", "Parts of the longest path in nanoseconds and look-up tables by part of the processor.")
    sc.static(s)
    Path(out).write_text(sc.still(0), encoding="utf-8")
