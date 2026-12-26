# The processor on the FPGA

The paper implements the processor on an Artix-7 XC7A25T. This chapter shows the RTL of this repository on the same device family: what it needs, where every cell sits, and what limits the clock.

1. [In short](#1-in-short)
2. [Three blocks inside the chip](#2-three-blocks-inside-the-chip)
3. [A memory with the wires of the schedule](#3-a-memory-with-the-wires-of-the-schedule)
4. [The CORDIC unit](#4-the-cordic-unit)
5. [Placement and the longest path](#5-placement-and-the-longest-path)
6. [All configurations](#6-all-configurations)
7. [Measure it with Vivado](#7-measure-it-with-vivado)
8. [Use it in your design](#8-use-it-in-your-design)

## 1. In short

| 8-point processor, W = 14 | LUT | FF | DSP | Clock (MHz) | Power (mW) |
|---|---:|---:|---:|---:|---:|
| **this repository**, `ARCH = 1` | **718** | **336** | **0** | **99** | – |
| this repository, `ARCH = 0`: general multi-port memories | 1,557 | 372 | 0 | 76 | – |
| the paper, Table 2 (quoted: Vivado, XC7A25T) | 352 | 440 | 0 | 144 | 91 |
| this repository, `ARCH = 1`, Vivado, XC7A25T | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ |

LUT and FF: Yosys, out of context. Clock: nextpnr on an XC7A50T-1, the median of five placements, with registers around the design. The numbers of the paper come from Vivado and from the RTL of the paper, which is not part of this repository. The red row is for a Vivado run of this RTL ([section 7](#7-measure-it-with-vivado)).

* One sample enters and one coefficient leaves in every clock: 99 million samples per second at W = 14.
* The processor with the registers around it takes 312 slices. That is 8.5 % of the 3,650 slices of an XC7A25T. It needs no DSP block and no block RAM.

## 2. Three blocks inside the chip

![Three blocks on the placed design, clock by clock](../animations/04_artix7.svg)

Every rectangle is a look-up table, a carry chain or a flip-flop at the place where nextpnr put it. A cell is lit while its output differs from the idle processor in the same step, so it holds or computes a bit of that block. The netlist itself is simulated for this, not the RTL.

At most 334 of the 1,375 cells carry the same block at the same time. In a pipeline, light moves from one end to the other. Here it goes round, because the words return to the memory after every operation.

## 3. A memory with the wires of the schedule

![Connections between units and memory, and the look-up tables that they need](../figures/connections.svg)

The 19 words can be written as general memories with several ports. Then every write port reaches every word, and every read port sees every word: 142 connections, each as wide as a word. The schedule is fixed, so it uses the same 58 of them in every block. [`rtl/dct8_store.v`](../rtl/dct8_store.v) has exactly these connections. It is generated from the schedule (`python -m dct8 emit`), and it needs 367 instead of 1,000 LUTs at W = 14.

Both forms hold the same words in the same registers in every clock. `ARCH = 0` keeps the general memories of [`rtl/dct8_mem_bank.v`](../rtl/dct8_mem_bank.v), which are closer to the block diagram of the paper.

## 4. The CORDIC unit

[`rtl/cordic2_t1.v`](../rtl/cordic2_t1.v) computes the micro-rotations of Table 1 of the paper with sixteen carry chains instead of 28, in 310 instead of 803 LUTs. Two sums serve all three angles:

```
p = 2u − v        q = u + 2v

angle    constant   first coordinate from (p, u), second from (q, v)
π/16     10 + 2j     p +   p +  8u −  2u  =  2p +  6u
π/8      50 + 21j    p +  4p +  8u + 16p  = 21p +  8u
3π/16    50 + 33j    p + 32p − 16u         = 33p − 16u
```

In this form one operand of every adder comes straight from the adder before it. The other operand, its shift and its sign fit into the same look-up table, so an adder with its multiplexer costs one LUT per bit. The scale-down works in the same way. The rounding bits of its terms enter through the carry inputs.

The results are equal bit for bit to those of the direct unit, for every pair of operands at W = 8, 10, 12 and 14 ([`experiments/rtl_exhaustive.py`](../experiments/rtl_exhaustive.py)).

## 5. Placement and the longest path

![Every cell of the processor at its place, for both forms of the memory](../figures/fpga_floorplan.svg)

The compact form takes 312 slices, the form with general memories 487. The longest path of the compact form lies in the CORDIC unit: it starts at the step counter, passes the multiplexer in front of the unit and four carry chains, and ends in the register between the two clocks of the rotation.

![Parts of the longest path, and look-up tables by part](../figures/fpga_budget.svg)

Wires take 6.2 of the 10.1 ns. The design has 22 control sets, because every place of the memory has its own write enable.

## 6. All configurations

**Synthesis** (Yosys, out of context). Every netlist marked with a set of vectors was simulated and returned all words.

| design | W | rotations | memory | LUT | FF | CARRY4 | netlist checked with |
|---|---:|---|---|---:|---:|---:|---|
| 8-point | 8 | Table 1 | compact | 467 | 210 | 69 | `dct8_t1_w8ss` |
| 8-point | 8 | Table 1 | multi-port banks | 983 | 246 | 91 | `dct8_t1_w8ss` |
| 8-point | 10 | Table 1 | compact | 551 | 252 | 81 | `dct8_t1_w10ss` |
| 8-point | 10 | Table 1 | multi-port banks | 1,171 | 288 | 107 | `dct8_t1_w10ss` |
| 8-point | 12 | Table 1 | compact | 634 | 294 | 85 | – |
| 8-point | 12 | Table 1 | multi-port banks | 1,369 | 330 | 115 | – |
| 8-point | 14 | Table 1 | compact | 718 | 336 | 101 | `dct8_t1_w14` |
| 8-point | 14 | Table 1 | multi-port banks | 1,557 | 372 | 135 | `dct8_t1_w14` |
| 8-point | 16 | Table 1 | compact | 802 | 378 | 105 | – |
| 8-point | 16 | Table 1 | multi-port banks | 1,745 | 414 | 143 | – |
| 8-point | 8 | CORDIC-II | compact | 741 | 202 | 114 | – |
| 8-point | 8 | CORDIC-II | multi-port banks | 929 | 236 | 114 | – |
| 8-point | 10 | CORDIC-II | compact | 791 | 244 | 144 | – |
| 8-point | 10 | CORDIC-II | multi-port banks | 1,116 | 278 | 144 | – |
| 8-point | 12 | CORDIC-II | compact | 959 | 287 | 158 | `dct8_c2_w12ss` |
| 8-point | 12 | CORDIC-II | multi-port banks | 1,302 | 319 | 158 | `dct8_c2_w12ss` |
| 8-point | 14 | CORDIC-II | compact | 1,105 | 328 | 186 | `dct8_c2_w14` |
| 8-point | 14 | CORDIC-II | multi-port banks | 1,528 | 362 | 186 | `dct8_c2_w14` |
| 8-point | 16 | CORDIC-II | compact | 1,185 | 370 | 194 | – |
| 8-point | 16 | CORDIC-II | multi-port banks | 1,720 | 404 | 194 | – |
| 8 × 8 | 14/16 | Table 1 | compact | 1,560 | 748 | 216 | `dct2d_t1` |
| 8 × 8 | 14/16 | Table 1 | multi-port banks | 3,427 | 823 | 288 | `dct2d_t1` |
| 8 × 8 | 14/16 | CORDIC-II | compact | 2,297 | 732 | 390 | `dct2d_c2` |
| 8 × 8 | 14/16 | CORDIC-II | multi-port banks | 3,332 | 803 | 390 | `dct2d_c2` |
| 8 × 8 | 10/10 | Table 1 | compact | 1,134 | 532 | 165 | `dct2d_t1_w10` |

**Placement and routing** (nextpnr, Artix-7 XC7A50T-1, five placements). LUT sites are occupied positions, as in the line "Slice LUTs" of Vivado.

| design | W | rotations | memory | clock (MHz), median | lowest … highest | LUT sites | FF | slices |
|---|---:|---|---|---:|---:|---:|---:|---:|
| 8-point | 8 | Table 1 | compact | 103.2 | 97.9 … 109.1 | 544 | 239 | 204 |
| 8-point | 10 | Table 1 | compact | 103.8 | 100.1 … 106.7 | 644 | 283 | 235 |
| 8-point | 12 | Table 1 | compact | 106.9 | 102.1 … 109.3 | 703 | 327 | 266 |
| 8-point | 14 | Table 1 | compact | 98.8 | 93.6 … 106.1 | 815 | 371 | 312 |
| 8-point | 16 | Table 1 | compact | 101.8 | 98.9 … 109.8 | 880 | 415 | 327 |
| 8-point | 14 | CORDIC-II | compact | 48.9 | 47.8 … 49.5 | 1,496 | 363 | 426 |
| 8-point | 14 | Table 1 | multi-port banks | 75.5 | 66.8 … 77.1 | 1,814 | 407 | 487 |
| 8 × 8 | 14/16 | Table 1 | compact | 100.5 | 92.9 … 104.8 | 1,757 | 783 | 565 |

With 8-bit samples, W = 8 and 10 use safe scaling after every butterfly stage. The CORDIC-II unit is the more accurate extension of this repository; its folded form does not exist yet, so only its memory is compact.

Run them again:

```bash
python3 experiments/synthesis.py          # Yosys, Icarus Verilog
NEXTPNR_HIMBAECHEL=/path/to/nextpnr-himbaechel python3 experiments/place_route.py
NEXTPNR_HIMBAECHEL=/path/to/nextpnr-himbaechel python3 experiments/floorplan.py
```

## 7. Measure it with Vivado

Three commands give the numbers of this RTL on the device of the paper:

```bash
vivado -mode batch -source scripts/vivado_synth.tcl      # dct8_core, W = 14, XC7A25T, 6.9 ns
cp artifact/data/fpga_measured.template.json artifact/data/fpga_measured.json     # fill in the values, the file says where they stand
make report artifact                                     # the red cells here and on the results page are replaced
```

The reports are in `build/vivado_dct8_core_w14_m0/`. Power needs the activity of real data; without a simulation file Vivado assumes a default activity.

## 8. Use it in your design

```verilog
dct8_core #(
    .B_IN(8),            // signed samples
    .W(14)               // word length; W < 11 needs .SS1(1), .SS2(1), .SS3(1)
) u_dct (
    .clk(clk), .rst(rst),        // synchronous reset
    .ce(ce),                     // 0 stops the processor
    .in_valid(in_valid),         // sampled with x0, holds for the block
    .in_data(sample),            // x0 ... x7 without a gap
    .out_valid(out_valid), .out_index(k), .out_last(last), .out_data(y)
);
```

* Add all files of [`rtl/`](../rtl) to the project; the folder is also an include directory (`dct8_sched_params.vh`).
* After reset the first sample of a block is expected in the first clock, and then every eight clocks. A block without data has `in_valid = 0` at its first sample.
* The output is `Y(k) = 2√2 · X(k) · 2^E` with `E = W − 11` for 8-bit samples; [implementation details](implementation.md#3-fixed-point-design) has the other cases.
* One constraint is enough: `create_clock -period 10.0 [get_ports clk]`.
* `dct2d_8x8` takes 8 × 8 blocks, row by row, and returns the coefficients column by column after 97 clocks.

---

Written by `python3 scripts/report_fpga.py`.
