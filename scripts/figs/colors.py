"""Colours of the animations and of the drawings in the same style: a light ground and dark ink.

``python/tests/test_pictures.py`` checks them: text has a contrast of at least 4.5 : 1 on the ground and on cards,
marks at least 3 : 1, and the colours of the blocks and of the parts stay apart for readers who see red and green alike.
"""
from __future__ import annotations

GROUND, EDGE = "#fbfaf7", "#dedad1"                     # ground of a picture and the line around it
PANEL = "#f3f0e9"                                       # area of a unit, a memory, a time line
CARD = "#ffffff"                                        # cards, units and slices
LINE, DOT = "#c4beb1", "#989285"                        # ways of the words, places of the registers
INK, TEXT, INK2 = "#1d1f23", "#3d4148", "#5b5f66"       # headings and numbers, sentences, labels
FRAME = ("#1f6fd6", "#e66b0e", "#08734f")               # the first, second and third frame or block
FRAME_TEXT = ("#175db8", "#b24a05", "#08734f")          # the same in words and numbers
FRAME_SOFT = ("#d5e5fa", "#fcdfc8", "#cbe8dc")          # an adder at work, a small word in the memory
FRAME_PALE = ("#a9caf2", "#f4bd94", "#92c9b3")          # a coefficient that is ready and waits for its clock
EMPTY = "#ebe7de"                                       # a place of the memory that holds no word
AMBER, AMBER_TEXT = "#b86e00", "#8a5200"                # the rotation unit

PART = ("#3f7cf3", "#179696", "#a3214c", "#5b33b0", "#d2640a", "#1d1f23", "#bdb8ac")
#       butterflies  buffers    bank     output     CORDIC     control    test registers

IDLE, AROUND = "#d6d2c8", "#ebe7de"                     # a cell of the FPGA without a frame, a cell of the test registers
SLICE, SLICE_EDGE, FREE_EDGE = "#ffffff", "#c9c4b8", "#ebe7de"      # a used slice, a free one
CLOCK, CLOCK_TEXT = "#b08a3e", "#7c5c14"                # clock row of the FPGA
#: columns of the die by kind: logic, logic and memory, block RAM, DSP, I/O, clock, transceivers, other
KIND = {"L": "#e0dcd2", "M": "#cbc6ba", "B": "#c6b5ee", "D": "#a5d6c4", "I": "#bcc0c8", "K": "#e2cc9b", "H": "#e2cc9b", "G": "#e8c0d2", "P": "#e8c0d2", "C": "#d3d6db"}


def ground(w: float, h: float) -> str:
    """The light card on which a picture stands."""
    return f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="{GROUND}" stroke="{EDGE}" stroke-width="2"/>'


def mix(a: str, b: str, f: float) -> str:
    """Colour between a (f = 0) and b (f = 1)."""
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(p, q))
