"""The wires between the 19 words of the memory and the units: a general multi-port memory against the schedule."""
from __future__ import annotations

import json
from pathlib import Path

from dct8 import schedule
from dct8.emit import connections
from dct8.trace import CELLS

from .colors import AMBER, CARD, FRAME, FRAME_TEXT, GROUND, INK, INK2, LINE, PANEL, TEXT, ground
from .motion import Scene, n
from .shelf import MONO, text

ROOT = Path(__file__).resolve().parents[2]
W, H = 1400, 1010
Y0, RH, CW = 226, 27, 58
SOURCES = (("x_in", "sample"), ("b0_sum", "a + b"), ("b0_diff", "a − b"), ("b1_sum", "a + b"), ("b1_diff", "a − b"), ("mr_u", "u′"), ("mr_v", "v′"))
PORTS = (("b0_a", "a"), ("b0_b", "b"), ("b1_a", "a"), ("b1_b", "b"), ("mr_a", "u"), ("mr_b", "v"), ("ob_rd", "out"))
#: what the multi-port banks of dct8_mem_bank.v allow: memory -> sources, memory -> ports
ALLOWED_W = {"IB": {"x_in"}, "BM": {"b0_sum", "b0_diff", "b1_sum", "b1_diff"}, "MM": {s for s, _ in SOURCES[1:]}, "OB": {s for s, _ in SOURCES[1:]}}
ALLOWED_R = {"IB": {"b0_a"}, "BM": {"b0_a", "b0_b", "b1_a", "b1_b"}, "MM": {"mr_a", "mr_b"}, "OB": {"ob_rd"}}


def count() -> dict:
    """Connections: allowed by the banks, used by the schedule (the input of butterfly 0 counts as a place)."""
    w, r = connections(schedule.build())
    used_w = {(c, s) for c, l in w.items() for _, s, _ in l}
    used_r = {((b, i) if b != "IN" else ("IN", 0), p) for p, l in r.items() for _, b, i, _ in l}
    all_w = {(c, s) for c in CELLS for s in ALLOWED_W[c[0]]}
    all_r = {(c, p) for c in CELLS for p in ALLOWED_R[c[0]]} | {(("IN", 0), "b0_b")}
    assert used_w <= all_w and used_r <= all_r
    return {"used_w": used_w, "used_r": used_r, "all_w": all_w, "all_r": all_r}


def draw(out) -> None:
    c = count()
    rows, y, last = {}, Y0, None
    for cell in [("IN", 0), *CELLS]:
        y += 12 if last not in (None, cell[0]) else 0
        rows[cell], last = y, cell[0]
        y += RH
    end = y
    s = ground(W, H) + text(34, 50, "Only the wires that the schedule uses", 31, INK, 700)
    s += text(34, 84, "Every dot is a connection between a unit and a place of the memory. Pale: a general multi-port memory has it. Blue: the schedule uses it.", 20, TEXT)
    for x0, title, heads, used, allowed, groups in (
            (120, "Results into the memory", SOURCES, c["used_w"], c["all_w"], ((0, 1, "input"), (1, 3, "butterfly 0"), (3, 5, "butterfly 1"), (5, 7, "CORDIC"))),
            (740, "Operands out of the memory", PORTS, c["used_r"], c["all_r"], ((0, 2, "butterfly 0"), (2, 4, "butterfly 1"), (4, 6, "CORDIC"), (6, 7, "output")))):
        s += text(x0, 134, title, 20, INK, 650) + text(x0 + 7 * CW + 6, 134, f"{len(used)} of {len(allowed)}", 20, FRAME_TEXT[0], 700, "start", MONO)
        for a, b, t in groups:
            s += text(x0 + CW * (a + b) / 2, 172, t, 16, AMBER if t == "CORDIC" else INK, 600, "middle") + f'<path d="M{x0 + CW * a + 6} 180H{x0 + CW * b - 6}" stroke="{LINE}" stroke-width="2"/>'
        for i, (_, t) in enumerate(heads):
            s += text(x0 + CW * (i + .5), 204, t, 15, INK2, 500, "middle")
        for bank in ("IN", "IB", "BM", "MM", "OB"):
            ys = [v for (b, _), v in rows.items() if b == bank]
            if bank == "IN" and heads is SOURCES:
                continue
            s += f'<rect x="{x0 - 4}" y="{n(ys[0] - 2)}" width="{7 * CW + 8}" height="{n(ys[-1] - ys[0] + RH + 2)}" rx="8" fill="{PANEL}"/>'
        for cell, yy in rows.items():
            if cell[0] == "IN" and heads is SOURCES:
                continue
            s += text(x0 - 14, yy + RH / 2 + 5, "sample" if cell[0] == "IN" else f"{cell[0]}[{cell[1]}]", 15, INK2, 500, "end", MONO if cell[0] != "IN" else "Inter,'Segoe UI',Arial,sans-serif")
            for i, (q, _) in enumerate(heads):
                x, cy = x0 + CW * (i + .5), yy + RH / 2
                if (cell, q) in used:
                    s += f'<circle cx="{n(x)}" cy="{n(cy)}" r="9" fill="{FRAME[0]}"/>'
                elif (cell, q) in allowed:
                    s += f'<circle cx="{n(x)}" cy="{n(cy)}" r="8" fill="{GROUND}" stroke="{LINE}" stroke-width="1.6"/>'
    # ------------------------------------------------------------ what it saves
    rs = json.loads((ROOT / "experiments" / "results" / "synthesis.json").read_text())["rows"]
    pick = lambda d, a: next(r["lut"] for r in rs if r["design"] == d and r["w"] == 14 and r["mode"] == "table1" and r["arch"] == a)          # noqa: E731
    banks = sum(pick(f"part: {m}", "multi-port banks") for m in ("butterfly buffers", "memory bank", "output buffer"))
    bars = (("memory", banks, pick("part: 19 words", "compact")), ("CORDIC unit", pick("part: CORDIC unit", "multi-port banks"), pick("part: CORDIC unit", "compact")),
            ("whole processor", pick("8-point", "multi-port banks"), pick("8-point", "compact")))
    y = end + 34
    s += text(34, y + 8, "Look-up tables of the FPGA, W = 14", 20, INK, 650)
    top = max(b for _, b, _ in bars)
    for i, (t, a, b) in enumerate(bars):
        yy = y + 30 + 34 * i
        s += text(210, yy + 19, t, 17, TEXT, 500, "end")
        k = 1000 / top
        s += f'<rect x="224" y="{yy}" width="{n(a * k)}" height="11" rx="4" fill="{CARD}" stroke="{LINE}" stroke-width="1.6"/>' + text(232 + a * k, yy + 11, f"{a:,}", 15.5, INK2, 500, "start", MONO)
        s += f'<rect x="224" y="{yy + 13}" width="{n(b * k)}" height="13" rx="4" fill="{FRAME[0]}"/>' + text(232 + b * k, yy + 26, f"{b:,}", 15.5, FRAME_TEXT[0], 700, "start", MONO)
    sc = Scene(W, H, 1.0, "Connections between memory and units", "Connections of a general multi-port memory and those that the schedule uses, and the look-up tables that both need.")
    sc.static(s)
    Path(out).write_text(sc.still(0), encoding="utf-8")
