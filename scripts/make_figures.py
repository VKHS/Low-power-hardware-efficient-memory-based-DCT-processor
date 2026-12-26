#!/usr/bin/env python3
"""Generate every figure in figures/ from the models in python/dct8 and the stored results.

    python3 scripts/make_figures.py            # all figures and the index figures/README.md
    python3 scripts/make_figures.py flowgraph  # selected figures
    python3 scripts/make_figures.py --index    # the index alone
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

from figs import style  # noqa: E402

FIGS = {}

#: the index by subject: name, file, what it shows, section that explains it
GROUPS = [
    ("Architecture", [
        ("memory_map", "memory_map.svg", "One block in the memory: all its words, their places and their clocks", "clock_by_clock.md#3-all-words-of-one-block"),
        ("flowgraph", "radix2_flowgraph.png", "The radix-2 flow graph with 12 butterflies and 5 rotations", "implementation.md#1-algorithm"),
        ("architecture", "processor_architecture.png", "Block diagram of the processor", "implementation.md#2-architecture"),
        ("schedule", "schedule.png", "The schedule of the units and the use of every memory word", "implementation.md#schedule-and-memory"),
        ("timing", "io_timing.png", "Timing of input and output", "implementation.md#schedule-and-memory"),
        ("cordic", "cordic_unit.png", "The CORDIC unit in both modes", "implementation.md#4-central-cordic-unit"),
        ("dynamic_range", "dynamic_range.png", "Range of every word, and the check for overflow", "implementation.md#3-fixed-point-design"),
        ("dct2d", "dct2d_processor.png", "The 8 × 8 processor with its memory of 64 words", "implementation.md#5-8--8-processor"),
        ("dct16", "dct16_extension.png", "The 16-point processor", "implementation.md#6-16-point-extension")]),
    ("On the FPGA", [
        ("connections", "connections.svg", "The connections of a general memory and those that the schedule uses", "fpga.md#3-a-memory-with-the-wires-of-the-schedule"),
        ("fpga_floorplan", "fpga_floorplan.svg", "Every cell at its place on the Artix-7, with the longest path", "fpga.md#5-placement-and-the-longest-path"),
        ("fpga_budget", "fpga_budget.svg", "Parts of the longest path, and look-up tables by part", "fpga.md#5-placement-and-the-longest-path")]),
    ("Results", [
        ("accuracy", "accuracy_wordlength.png", "Accuracy against word length", "accuracy.md#1-accuracy-against-word-length"),
        ("design_space", "cordic_design_space.png", "Rotation units by adders and error", "implementation.md#4-central-cordic-unit"),
        ("images", "zonal_compression.png", "Pictures from 10, 6, 3 and 1 of 64 coefficients", "accuracy.md#2-few-coefficients"),
        ("flow", "verification_flow.png", "How all implementations are checked against the same vectors", "../README.md#verification")]),
]
CHAPTER = {"implementation": "Implementation", "accuracy": "Accuracy", "clock_by_clock": "Clock by clock", "fpga": "FPGA", "../README": "README"}


def index() -> str:
    """figures/README.md: every figure with what it shows, the section that explains it and the command that draws it."""
    def place(ref: str) -> str:
        doc, _, sec = ref.partition(".md#")
        k = sec.split("-")[0]
        return f"[{CHAPTER[doc]}{f', section {k}' if k.isdigit() else ''}]({'../docs/' + ref if not doc.startswith('..') else ref})"
    s = ["# Figures", "", "The still pictures of this repository, by subject. The moving ones are in [`animations/`](../animations/README.md).", "",
         " · ".join(f"[{g}](#{g.lower().replace(' ', '-')})" for g, _ in GROUPS), ""]
    for group, rows in GROUPS:
        s += [f"## {group}", "", "| | Shows | Explained in | Command: `make_figures.py …` |", "|---|---|---|---|"]
        for name, f, what, ref in rows:
            s.append(f'| <a href="{f}"><img src="{f}" width="260" alt="{what}"></a> | **{f}**<br>{what} | {place(ref)} | `{name}` |')
        s.append("")
    s.append("`social_preview.png` is a card for links to this repository; `scripts/make_hero.py` draws it. All figures again: `make figures`.")
    return "\n".join(s) + "\n"


def register(name):
    def deco(fn):
        FIGS[name] = fn
        return fn
    return deco


@register("flowgraph")
def _flowgraph(out):
    from figs import flowgraph_fig
    flowgraph_fig.draw(out / "radix2_flowgraph.png")


@register("architecture")
def _architecture(out):
    from figs import architecture_fig
    architecture_fig.draw(out / "processor_architecture.png")


@register("cordic")
def _cordic(out):
    from figs import cordic_fig
    cordic_fig.draw(out / "cordic_unit.png")


@register("schedule")
def _schedule(out):
    from figs import schedule_fig
    schedule_fig.draw(out / "schedule.png")


_IMAGES = {}


def _images():
    if not _IMAGES:
        from dct8 import analysis
        _IMAGES.update(analysis.test_images())
    return _IMAGES


@register("memory_map")
def _memory_map(out):
    from figs import memory_map
    from make_animations import BLOCKS
    memory_map.draw(BLOCKS[0], out / "memory_map.svg")


@register("connections")
def _connections(out):
    from figs import connections
    connections.draw(out / "connections.svg")


@register("fpga_floorplan")
def _floorplan(out):
    from figs import fpga
    fpga.floorplan(out / "fpga_floorplan.svg")


@register("fpga_budget")
def _budget(out):
    from figs import fpga
    fpga.budget(out / "fpga_budget.svg")


@register("accuracy")
def _accuracy(out):
    from figs import charts
    charts.accuracy(out / "accuracy_wordlength.png", _images())


@register("design_space")
def _design_space(out):
    from figs import charts
    charts.design_space(out / "cordic_design_space.png")


@register("images")
def _images_fig(out):
    from figs import charts
    for row in charts.images_fig(out / "zonal_compression.png", _images()):
        print("   %-8s 64:%-2d  processor %.2f dB   double %.2f dB" % row)


@register("dynamic_range")
def _dynamic_range(out):
    from figs import charts
    charts.dynamic_range(out / "dynamic_range.png")


@register("dct2d")
def _dct2d(out):
    from figs import diagrams2
    diagrams2.dct2d(out / "dct2d_processor.png")


@register("dct16")
def _dct16(out):
    from figs import diagrams2
    diagrams2.dct16(out / "dct16_extension.png")


@register("flow")
def _flow(out):
    from figs import diagrams2
    diagrams2.flow(out / "verification_flow.png")


@register("timing")
def _timing(out):
    from figs import diagrams2
    diagrams2.timing(out / "io_timing.png")


def main(argv) -> int:
    style.setup()
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    names = [a for a in argv if a != "--index"]
    for n in names or ([] if argv else list(FIGS)):
        FIGS[n](out)
        print("figure:", n)
    (out / "README.md").write_text(index(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
