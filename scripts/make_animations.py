#!/usr/bin/env python3
"""The moving pictures of the repository, drawn from the cycle-accurate models -> animations/

    python3 scripts/make_animations.py              # the drawings: animated SVG, and the index animations/README.md
    python3 scripts/make_animations.py memory       # one of them: memory, graph, block, silicon
    python3 scripts/make_animations.py --film       # also MP4 and GIF of each (rsvg-convert, ffmpeg; about fifteen minutes)
    python3 scripts/make_animations.py --check      # the committed files equal a fresh drawing, and the films show it

memory   01_memory      three 8-point blocks: every word in the 19 places and on the units (dct8.trace)
graph    02_flow_graph  the flow graph of the DCT folded onto the three units (dct8.trace)
block    03_block_8x8   an 8 x 8 block: rows, 64-word memory, columns (dct8.dct2d.DCT2DMachine)
silicon  04_artix7      three blocks inside the Artix-7 (experiments/results/floorplan.json)

The SVG files run in every browser, also as <img> of a README, and need no script.  A film is made by
stepping the clock of the same scene.  ``films.json`` notes the drawing that each film shows.
05_photograph comes from scripts/make_hero.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts")]
OUT = ROOT / "animations"

#: 24 pixels of a row through the spoon beside the cup (scikit-image, "coffee", CC0), minus 128
BLOCKS = [[-91, 46, 58, 41, -3, -36, -68, -77], [-77, -82, -21, 55, -38, -84, -87, -74], [-40, 34, 80, 17, 16, -45, -82, -100]]


def memory():
    from figs import shelf
    return "01_memory", shelf.scene(BLOCKS)


def graph():
    from figs import folding
    return "02_flow_graph", folding.scene(BLOCKS)


def block():
    from figs import block8x8
    return "03_block_8x8", block8x8.scene()


def silicon():
    from figs import silicon as s
    return "04_artix7", s.scene()


SCENES = {"memory": memory, "graph": graph, "block": block, "silicon": silicon}

#: the index: file, title, what it shows, where it comes from, chapter that explains it
INDEX = [
    ("01_memory", "The memory and its units, clock by clock",
     "Three blocks of eight pixels in the 8-point processor. The 19 places of the memory stand in a row. In every clock the butterflies and the CORDIC unit read words from them, "
     "compute, and write the results back. A card is a word: its bars show how the eight pixels enter it, its number is its value. The strips below show what each place has held; "
     "they repeat every eight clocks.",
     "`python3 scripts/make_animations.py memory`, from the trace `dct8.trace`, which is compared with every memory word of the cycle-accurate model at every clock",
     "[`docs/clock_by_clock.md`](../docs/clock_by_clock.md)"),
    ("02_flow_graph", "Seventeen operations on three units",
     "The flow graph of the 8-point DCT has 12 butterflies and 5 rotations. Each of them drops onto the unit and into the clock in which it is done. A line is lit while its word "
     "lies in the memory. In any eight clocks the three units do all 17 operations once.",
     "`python3 scripts/make_animations.py graph`, from the same trace",
     "[`docs/clock_by_clock.md`](../docs/clock_by_clock.md#2-the-schedule)"),
    ("03_block_8x8", "An 8 × 8 block, clock by clock",
     "Three blocks of a photograph in the 2-D processor: rows, one memory of 64 words, columns. Each new word takes the place of the word that is read in the same clock. "
     "On the right the picture is rebuilt from the coefficients.",
     "`python3 scripts/make_animations.py block`, from the cycle-accurate model `dct8.dct2d.DCT2DMachine`",
     "[`docs/clock_by_clock.md`](../docs/clock_by_clock.md#6-an-8--8-block)"),
    ("04_artix7", "On the Artix-7, clock by clock",
     "The first three blocks again, on the placed design. A cell is lit while it holds or computes a bit of a block. The words go round between memory and units instead of "
     "running from one side to the other.",
     "`python3 scripts/make_animations.py silicon`, from the placement and the netlist simulation in `experiments/results/floorplan.json`",
     "[`docs/fpga.md`](../docs/fpga.md)"),
    ("05_photograph", "A photograph through the Verilog",
     "A photograph of 384 × 288 pixels goes through the Verilog of the 2-D processor, pixel by pixel, and comes back from its coefficients.",
     "`python3 scripts/make_hero.py`, from a simulation of the RTL",
     "[`docs/implementation.md`](../docs/implementation.md#5-8--8-processor)"),
]
KINDS = (("svg", "SVG"), ("mp4", "MP4"), ("gif", "GIF"))


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def size(p: Path) -> str:
    b = p.stat().st_size
    return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:.0f} kB"


def index() -> str:
    """animations/README.md: what each animation shows, its files and where it comes from."""
    films = json.loads((OUT / "films.json").read_text(encoding="utf-8")) if (OUT / "films.json").exists() else {}
    here = [e for e in INDEX if (OUT / f"{e[0]}.svg").exists() or (OUT / f"{e[0]}.gif").exists()]
    files = lambda n: " · ".join(f"[{name}]({n}.{e}) ({size(OUT / f'{n}.{e}')})" for e, name in KINDS if (OUT / f"{n}.{e}").exists())         # noqa: E731
    s = ["# Animations", "",
         "The processor at work, drawn from the models and the netlist of this repository. All numbers and positions are computed; nothing is drawn by hand.", "",
         "| | Animation | Length | Files |", "|---:|---|---:|---|"]
    slug = lambda t: "".join(c for c in t.lower() if c.isalnum() or c in " -_").replace(" ", "-")                                            # noqa: E731
    for i, (n, title, *_) in enumerate(here, 1):
        s.append(f"| {i} | [{title}](#{slug(f'{i}. {title}')}) | {films.get(n, {}).get('seconds', '–')} s | {files(n)} |")
    s += ["", "**Which file for what:** SVG for web pages and Markdown (sharp at every size, runs without a script), MP4 for slides and talks, GIF where neither plays. "
          "Free to use under the [MIT license](../LICENSE); in a talk or a text please cite [the paper](../README.md#citation).", ""]
    for i, (n, title, what, source, chapter) in enumerate(here, 1):
        s += [f"## {i}. {title}", "", f"![{title}]({n}.{'svg' if (OUT / f'{n}.svg').exists() else 'gif'})", "", what, "", f"* Files: {files(n)}", f"* Made by {source}", f"* Explained in {chapter}", ""]
    s += ["## Make them again", "", "```bash", "make animations          # the SVG files and this index", "make films               # MP4 and GIF as well",
          "python3 scripts/make_animations.py --check", "```", "",
          "The check compares the SVG files with a fresh drawing and `films.json` with the drawings that the films show; CI runs it. All colours are in "
          "[`scripts/figs/colors.py`](../scripts/figs/colors.py)."]
    return "\n".join(s) + "\n"


def note_film(name: str, seconds: float, source: Path | None = None) -> None:
    """Writes the length of a film and the drawing it shows to films.json."""
    p = OUT / "films.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    d[name] = {"seconds": round(seconds)} | ({"drawing_sha256": digest(source)} if source else {})
    p.write_text(json.dumps(dict(sorted(d.items())), indent=1) + "\n", encoding="utf-8")


def film(name: str, sc, fps: int = 30, width: int = 1920) -> None:
    """Steps the clock of a scene and encodes the pictures."""
    from figs.film import encode, palette
    height = round(width * sc.h / sc.w / 2) * 2
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)

        def one(i: int) -> None:
            svg = t / f"{i:05d}.svg"
            svg.write_text(sc.still(i / fps), encoding="utf-8")
            subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-b", "white", str(svg), "-o", str(svg.with_suffix(".png"))], check=True)
            svg.unlink()
        with ThreadPoolExecutor(os.cpu_count() or 1) as ex:
            list(ex.map(one, range(int(sc.dur * fps))))
        encode(t / "%05d.png", str(fps), OUT / name, palette())
    note_film(name, sc.dur, OUT / f"{name}.svg")


def check(which) -> int:
    films = json.loads((OUT / "films.json").read_text(encoding="utf-8"))
    bad = 0
    for w in which:
        name, sc = SCENES[w]()
        p = OUT / f"{name}.svg"
        same = p.exists() and p.read_text(encoding="utf-8") == sc.animated()
        shown = same and films.get(name, {}).get("drawing_sha256") == digest(p)
        print(f"animations/{name}.svg: {'up to date' if same else 'differs; run: python3 scripts/make_animations.py'}"
              + ("" if not same else ", the films show it" if shown else "; the films show another drawing; run: python3 scripts/make_animations.py --film"))
        bad += not shown
    same = (OUT / "README.md").read_text(encoding="utf-8") == index()
    print(f"animations/README.md: {'up to date' if same else 'differs; run: python3 scripts/make_animations.py'}")
    return 1 if bad or not same else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", nargs="*", choices=[*SCENES, []], help="memory, graph, block, silicon (all when left out)")
    ap.add_argument("--film", action="store_true", help="also the MP4 and GIF files")
    ap.add_argument("--check", action="store_true", help="compare with the committed files, write nothing")
    a = ap.parse_args()
    if a.check:
        return check(a.which or SCENES)
    OUT.mkdir(exist_ok=True)
    for w in a.which or SCENES:
        name, sc = SCENES[w]()
        (OUT / f"{name}.svg").write_text(sc.animated(), encoding="utf-8")
        if a.film:
            film(name, sc)
        print("animations/" + ", ".join(f"{name}.{e} ({size(OUT / f'{name}.{e}')})" for e, _ in KINDS if (OUT / f"{name}.{e}").exists()))
    (OUT / "README.md").write_text(index(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
