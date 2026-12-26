# Animations

The processor at work, drawn from the models and the netlist of this repository. All numbers and positions are computed; nothing is drawn by hand.

| | Animation | Length | Files |
|---:|---|---:|---|
| 1 | [The memory and its units, clock by clock](#1-the-memory-and-its-units-clock-by-clock) | 46 s | [SVG](01_memory.svg) (737 kB) · [MP4](01_memory.mp4) (6.3 MB) · [GIF](01_memory.gif) (5.8 MB) |
| 2 | [Seventeen operations on three units](#2-seventeen-operations-on-three-units) | 40 s | [SVG](02_flow_graph.svg) (326 kB) · [MP4](02_flow_graph.mp4) (1.8 MB) · [GIF](02_flow_graph.gif) (1.2 MB) |
| 3 | [An 8 × 8 block, clock by clock](#3-an-8--8-block-clock-by-clock) | 28 s | [SVG](03_block_8x8.svg) (338 kB) · [MP4](03_block_8x8.mp4) (1.2 MB) · [GIF](03_block_8x8.gif) (1.2 MB) |
| 4 | [On the Artix-7, clock by clock](#4-on-the-artix-7-clock-by-clock) | 33 s | [SVG](04_artix7.svg) (1000 kB) · [MP4](04_artix7.mp4) (1.7 MB) · [GIF](04_artix7.gif) (3.8 MB) |
| 5 | [A photograph through the Verilog](#5-a-photograph-through-the-verilog) | 9 s | [MP4](05_photograph.mp4) (366 kB) · [GIF](05_photograph.gif) (558 kB) |

**Which file for what:** SVG for web pages and Markdown (sharp at every size, runs without a script), MP4 for slides and talks, GIF where neither plays. Free to use under the [MIT license](../LICENSE); in a talk or a text please cite [the paper](../README.md#citation).

## 1. The memory and its units, clock by clock

![The memory and its units, clock by clock](01_memory.svg)

Three blocks of eight pixels in the 8-point processor. The 19 places of the memory stand in a row. In every clock the butterflies and the CORDIC unit read words from them, compute, and write the results back. A card is a word: its bars show how the eight pixels enter it, its number is its value. The strips below show what each place has held; they repeat every eight clocks.

* Files: [SVG](01_memory.svg) (737 kB) · [MP4](01_memory.mp4) (6.3 MB) · [GIF](01_memory.gif) (5.8 MB)
* Made by `python3 scripts/make_animations.py memory`, from the trace `dct8.trace`, which is compared with every memory word of the cycle-accurate model at every clock
* Explained in [`docs/clock_by_clock.md`](../docs/clock_by_clock.md)

## 2. Seventeen operations on three units

![Seventeen operations on three units](02_flow_graph.svg)

The flow graph of the 8-point DCT has 12 butterflies and 5 rotations. Each of them drops onto the unit and into the clock in which it is done. A line is lit while its word lies in the memory. In any eight clocks the three units do all 17 operations once.

* Files: [SVG](02_flow_graph.svg) (326 kB) · [MP4](02_flow_graph.mp4) (1.8 MB) · [GIF](02_flow_graph.gif) (1.2 MB)
* Made by `python3 scripts/make_animations.py graph`, from the same trace
* Explained in [`docs/clock_by_clock.md`](../docs/clock_by_clock.md#2-the-schedule)

## 3. An 8 × 8 block, clock by clock

![An 8 × 8 block, clock by clock](03_block_8x8.svg)

Three blocks of a photograph in the 2-D processor: rows, one memory of 64 words, columns. Each new word takes the place of the word that is read in the same clock. On the right the picture is rebuilt from the coefficients.

* Files: [SVG](03_block_8x8.svg) (338 kB) · [MP4](03_block_8x8.mp4) (1.2 MB) · [GIF](03_block_8x8.gif) (1.2 MB)
* Made by `python3 scripts/make_animations.py block`, from the cycle-accurate model `dct8.dct2d.DCT2DMachine`
* Explained in [`docs/clock_by_clock.md`](../docs/clock_by_clock.md#6-an-8--8-block)

## 4. On the Artix-7, clock by clock

![On the Artix-7, clock by clock](04_artix7.svg)

The first three blocks again, on the placed design. A cell is lit while it holds or computes a bit of a block. The words go round between memory and units instead of running from one side to the other.

* Files: [SVG](04_artix7.svg) (1000 kB) · [MP4](04_artix7.mp4) (1.7 MB) · [GIF](04_artix7.gif) (3.8 MB)
* Made by `python3 scripts/make_animations.py silicon`, from the placement and the netlist simulation in `experiments/results/floorplan.json`
* Explained in [`docs/fpga.md`](../docs/fpga.md)

## 5. A photograph through the Verilog

![A photograph through the Verilog](05_photograph.gif)

A photograph of 384 × 288 pixels goes through the Verilog of the 2-D processor, pixel by pixel, and comes back from its coefficients.

* Files: [MP4](05_photograph.mp4) (366 kB) · [GIF](05_photograph.gif) (558 kB)
* Made by `python3 scripts/make_hero.py`, from a simulation of the RTL
* Explained in [`docs/implementation.md`](../docs/implementation.md#5-8--8-processor)

## Make them again

```bash
make animations          # the SVG files and this index
make films               # MP4 and GIF as well
python3 scripts/make_animations.py --check
```

The check compares the SVG files with a fresh drawing and `films.json` with the drawings that the films show; CI runs it. All colours are in [`scripts/figs/colors.py`](../scripts/figs/colors.py).
