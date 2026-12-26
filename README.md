# Low-power hardware-efficient memory-based DCT processor

[![ci](https://github.com/VKHS/Low-power-hardware-efficient-memory-based-DCT-processor/actions/workflows/ci.yml/badge.svg)](https://github.com/VKHS/Low-power-hardware-efficient-memory-based-DCT-processor/actions/workflows/ci.yml)
[![paper](https://img.shields.io/badge/doi-10.1007%2Fs11554--022--01243--x-blue)](https://doi.org/10.1007/s11554-022-01243-x)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**A discrete cosine transform in hardware with two butterflies, one CORDIC unit and 19 words of memory. One sample enters and one
coefficient leaves in every clock, without a multiplier and without a DSP block.** Synthesizable Verilog for 8 points and for
8 × 8 blocks, with Python, MATLAB, HLS C++ and [ONNX](models/README.md) models that return the same words bit for bit. It follows the processor of
[the paper of the same name](https://doi.org/10.1007/s11554-022-01243-x) by A. Khalili Sadaghiani and B. Forouzandeh
(*Journal of Real-Time Image Processing*, 2022).

![Three blocks of eight pixels in the processor, clock by clock: words go from the memory to the units and back](animations/01_memory.svg)

Three blocks of eight pixels in the processor. The 19 places of the memory stand in a row. In every clock the units read words
from it, compute, and write the results back. A card is one word: its bars show how the eight pixels enter it, its number is its
value. The strips below show what each place has held. They repeat every eight clocks.

**[Read it clock by clock](docs/clock_by_clock.md)**, step through it with your own samples on the [results page](#results-page), or take the
[five films](animations/README.md) as SVG, MP4 and GIF.

[How it works](#how-it-works) · [What it needs](#what-it-needs) · [Quick start](#quick-start) · [On the FPGA](#on-the-fpga) ·
[8 × 8 blocks](#8--8-blocks) · [Accuracy](#accuracy) · [All chapters](docs/README.md) · [Demos](demo/README.md) · [Citation](#citation)

## How it works

The flow graph of an 8-point DCT has 12 butterflies and 5 rotations. One circuit for each of them would stand still most of the
time. Here **three units share the work**, and a small memory keeps the words that wait.

![The flow graph of the DCT: every operation drops onto one of three units and into its clock](animations/02_flow_graph.svg)

1. **Input.** Every even sample waits for one clock. When its odd neighbour arrives, butterfly 0 makes their sum and their difference.
2. **Butterflies.** Two of them do the three stages of additions, for two blocks at a time.
3. **CORDIC unit.** It takes two words as a vector and turns it by π/16, π/8 or 3π/16, with shifts and additions only. The first two
   rotations send their results back to the memory; the last three finish six coefficients.
4. **Output buffer.** It puts the coefficients in order. The first one leaves 16 clocks after the first sample.

The control is a counter from 0 to 7. In any eight clocks the units do each of the 17 operations once, so every place, every
address and every multiplexer depends on this counter alone. [The table of one block](docs/clock_by_clock.md#4-clock-by-clock) has the
value of every word.

## What it needs

| 8-point processor, W = 14 | LUT | FF | DSP | Clock (MHz) | Power (mW) |
|---|---:|---:|---:|---:|---:|
| **this repository**, `ARCH = 1` | **718** | **336** | **0** | **99** | – |
| this repository, `ARCH = 0`: general multi-port memories | 1,557 | 372 | 0 | 76 | – |
| the paper, Table 2 (quoted: Vivado, XC7A25T) | 352 | 440 | 0 | 144 | 91 |
| this repository, `ARCH = 1`, Vivado, XC7A25T | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ |

LUT and FF: Yosys. Clock: nextpnr on an Artix-7 XC7A50T-1, the median of five placements. The paper reports fewer LUTs and a higher
clock for its own RTL, which is not part of this repository. A Vivado run of this RTL fills the red row
([three commands](docs/fpga.md#7-measure-it-with-vivado)).

**The memory has only the wires that the schedule uses.** General memories with several ports connect every unit with every place.
The schedule needs 58 of these 142 connections, and [`rtl/dct8_store.v`](rtl/dct8_store.v) has no others. Together with a folded
rotation unit this takes less than half of the logic, with the same words in the same clocks.

![Connections between the units and the memory, and the look-up tables that they need](figures/connections.svg)

## Quick start

```bash
git clone https://github.com/VKHS/Low-power-hardware-efficient-memory-based-DCT-processor.git dct8
cd dct8
pip install -e "python[test,figures]"

python3 demo/01_one_block.py --samples 10,20,30,40,50,60,70,80    # the memory after every clock, as text
python3 demo/run_all.py                                           # all demos
./scripts/smoke_test.sh quick                                     # one minute: Python, HLS, Verilog, netlist, page
```

```python
from dct8 import Config, dct8_fixed, dct8_approx

cfg = Config(b_in=8, w=14, guard=3, ss=(0, 0, 0), mr_mode="table1")
x = [12, -7, 100, 3, -128, 127, 0, 45]
dct8_fixed(x, cfg)    # [1216, -321, 905, -829, -2304, 1031, 3228, -1737]  -- the words of the RTL
dct8_approx(x, cfg)   # [53.74, -14.19, 40.00, -36.64, -101.82, 45.56, 142.66, -76.77]
                      #  orthonormal DCT:  53.74, -13.82, 39.30, -36.19, -101.82, 46.09, 142.92, -76.74
```

| command | what it does |
|---|---|
| `make python` | models, schedule, trace; generated files, pictures and texts up to date |
| `make rtl` · `make netlist` | all vector sets through the Verilog, and through the netlists that Yosys builds from it |
| `make hls` · `make matlab` | C simulation of the HLS kernels; the MATLAB model in Octave |
| `make experiments` | exhaustive and random tests, synthesis, placement (Verilator, Yosys, nextpnr) |
| `make animations` · `make films` | the animated drawings; MP4 and GIF as well |
| `make figures` · `make report` · `make artifact` | figures, chapters, results page |
| `make models` | [ONNX graphs and an HDF5 file](models/README.md) with the schedule, the memory contents and all vectors |

How to put the processor into your own design: [template and rules](docs/fpga.md#8-use-it-in-your-design).

## On the FPGA

![Three blocks on the placed design: a cell is lit while it holds or computes a bit of a block](animations/04_artix7.svg)

The same three blocks inside an Artix-7, the FPGA family of the paper. A cell is lit while it holds or computes a bit of a block.
With the registers around it the processor takes 312 slices, 8.5 % of an XC7A25T. [The chapter on the FPGA](docs/fpga.md) has the placement,
the longest path and all configurations.

## 8 × 8 blocks

![Three 8 by 8 blocks in the 2-D processor: rows, one memory of 64 words, columns](animations/03_block_8x8.svg)

Two processors and **one** memory of 64 words. A new word always takes the place of the word that is read in the same clock, so the
usual second memory is not needed. The first coefficient leaves after 97 clocks ([details](docs/implementation.md#5-8--8-processor)).

![A photograph goes through the Verilog, pixel by pixel, and comes back from its coefficients](animations/05_photograph.gif)

## Accuracy

PSNR of the 8 × 8 processor against the DCT in double precision, for eight test images and both passes at word length W:

| W | 8 | 10 | 12 | 14 | 16 |
|---|---:|---:|---:|---:|---:|
| micro-rotations of Table 1 (default) | 34.6 dB | 47.3 dB | 59.3 dB | 67.5 dB | 70.1 dB |
| CORDIC-II unit (`MR_MODE = 1`) | 34.7 dB | 47.4 dB | 59.8 dB | 72.2 dB | 83.7 dB |

With 10, 6, 3 or 1 of 64 coefficients kept, the pictures are within 0.002 dB of those of the exact DCT.
[The chapter on accuracy](docs/accuracy.md) also has the curves for one dimension and the comparison with Table 3 of the paper.

![Pictures from 10, 6, 3 and 1 of 64 coefficients](figures/zonal_compression.png)

## Verification

| Test of the Verilog | Size | Errors |
|---|---:|---:|
| both rotation units, every input at W = 8, 10, 12 and 14 | 858,980,352 inputs | 0 |
| random blocks with gaps, pauses and resets, both architectures side by side | 196,860,790 words | 0 |
| nine sets of vectors in simulation, and again on the synthesised netlists | 22,000 words each time | 0 |

Python, Verilog, HLS C++, MATLAB and ONNX return the same words for the [nine sets of vectors](vectors/README.md): extreme values, impulses, image
rows, random data and gaps between blocks, for word lengths from 8 to 16 bits. The test benches also check the latency, the order and
the flags. The netlists run the same vectors, because a circuit can be wrong after synthesis although its simulation was right. CI
runs the vectors and short versions of the large tests on every push.

![The same vectors check all implementations](figures/verification_flow.png)

## Results page

[`artifact/index.html`](artifact/index.html) is one file without network access. Download it and open it in a browser. It has

* **the film of the memory with buttons**: play, step clock by clock, enter your own samples, read all 19 places in every clock;
* **16 claims**, each with its data, the command that reproduces it, and its basis: computed, checked by CI, quoted from the paper,
  measured with open tools, or pending (red);
* **checks that run in your browser** with a second implementation in JavaScript, which shares no code with the Python models.

## Repository layout

```
├── README.md               this page
├── animations/             five films as SVG, MP4 and GIF, with an index
├── docs/                   the chapters, in reading order in docs/README.md
├── figures/                still pictures, with an index
├── demo/                   three demos with checks
├── rtl/                    Verilog-2005: 1-D and 2-D processor
├── sim/                    test benches for Icarus Verilog and Verilator
├── hls/                    Vitis HLS kernels and C test benches
├── matlab/                 bit-exact MATLAB/Octave model
├── python/dct8/            bit-accurate and cycle-accurate models, schedule, trace, generators
├── python/tests/           pytest suite
├── vectors/                golden vectors and the schedule
├── models/                 the processor as ONNX graphs and as an HDF5 file, with an index
├── experiments/            exhaustive and random tests, synthesis, placement, with stored results
├── artifact/               results page with its data, sources and checks
└── scripts/                runners, reports, figures, films, Vivado script
```

What is new: [CHANGELOG.md](CHANGELOG.md).

## Citation

```bibtex
@article{KhaliliSadaghiani2022DCT,
  author  = {Khalili Sadaghiani, AbdolVahab and Forouzandeh, Behjat},
  title   = {Low-power hardware-efficient memory-based {DCT} processor},
  journal = {Journal of Real-Time Image Processing},
  volume  = {19},
  pages   = {1105--1121},
  year    = {2022},
  doi     = {10.1007/s11554-022-01243-x}
}
```

Code and figures: MIT license ([LICENSE](LICENSE)).
