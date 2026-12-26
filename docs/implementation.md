# Implementation details

Number formats, flow graph, architecture and files of the processor. The film and the tables of [clock by clock](clock_by_clock.md) show the same architecture at work.

1. [Algorithm](#1-algorithm)
2. [Architecture](#2-architecture)
3. [Fixed-point design](#3-fixed-point-design)
4. [Central CORDIC unit](#4-central-cordic-unit)
5. [8 × 8 processor](#5-8--8-processor)
6. [16-point extension](#6-16-point-extension)
7. [Files of the implementations](#7-files-of-the-implementations)

## 1. Algorithm

The N-point DCT-II splits into two N/2-point DCTs and N/2 − 1 plane rotations
(paper, Eqs. 4–13). With *M* = *N*/2:

```
x_L[m] = x[2m] + x[2m+1]          x_H[m] = x[2m] - x[2m+1]          m = 0 .. M-1
A = DCT_M( x_L )                  B = DCT_M( (-1)^m x_H )
Z[0] = A[0]                       Z[M] = B[0]
( Z[k], Z[N-k] ) = Rot(-k·π/(2N)) · ( A[k], B[M-k] )                 k = 1 .. M-1
```

The adjacent-pair butterflies need no reordering of the input, and with unscaled
butterflies every output carries the same factor √N (`Z = √N · X`, orthonormal
*X*), so a single post-scaling constant remains. Applied recursively for
8 → 4 → 2 this gives **three butterfly stages and two rotation stages**:
12 butterflies and 5 rotations that use only three angles, π/16, π/8 and 3π/16.
For N = 8 the outputs are `Y_k = 2√2 · X_k`, the paper's post-scaling factor 1/(2√2).

![Radix-2 signal-flow graph](../figures/radix2_flowgraph.png)

The graph is drawn in place: every operation writes its results onto the rows of
its operands, and a final rearrangement restores natural order — which is exactly
the job of the output buffer. Every intermediate value has one consumer, which is
why a small memory suffices. The graph shows all three butterfly levels; the compact
drawing in Fig. 2(c) of the paper omits the third (2-point) level, without which
`C(0)` would equal `x0 + x1 + x2 + x3`. A rotation by −θ is obtained from the
counter-clockwise rotator by swapping both operands and results, i.e. by addressing:
`Rot(−θ)(u, v) = swap(Rot(θ)(v, u))`. The flow graph equals `2√2 · C8` to 10⁻¹³
(`python/tests/test_flowgraph.py`), and the recursion is checked for N = 2 … 64.

## 2. Architecture

![Processor architecture](../figures/processor_architecture.png)

Two processing elements share one partitioned memory:

* **Butterfly unit** — two butterfly datapaths BF0 and BF1, each `a ± b` on
  W + 1 bits followed by a **safe-scaling (SS) unit** that halves the result when
  the stage is configured to (SS1, SS2, SS3). BF0 receives the incoming sample
  directly: `x[2n]` waits one clock in the input buffer and the stage-1 butterfly
  fires in the clock in which `x[2n+1]` arrives (the one-delay feedback of the
  paper's first stage). 12 butterflies in 16 slots: 75 % busy.
* **Central CORDIC unit** — one rotation unit executes all five rotations; its
  stages are shared by the three angles and only the stage options change with the
  angle code *k*. Two pipeline stages. 5 rotations in 8 slots: 62.5 % busy.
* **Memory, partitioned by reader** — butterfly buffers M_B (8 words, read by
  the butterfly unit), the memory bank (5 words, the operands of the CORDIC unit,
  written by the butterfly unit and by the CORDIC unit itself) and the output
  buffer (5 words, the rearrange unit that turns out-of-order results into in-order
  coefficients). Register files with read-before-write semantics.
* **Distributed controller** — a 3-bit phase counter and four decoders (BF0, BF1,
  CORDIC, I/O). Each value lives at most 8 clocks, so every address is a function
  of the phase only; the decoders and the multiplexers of the memory are emitted from the schedule into
  [`rtl/dct8_ctrl.v`](../rtl/dct8_ctrl.v), [`rtl/dct8_store.v`](../rtl/dct8_store.v) and [`hls/src/dct8_sched.h`](../hls/src/dct8_sched.h).

### Schedule and memory

An exact branch-and-bound modulo scheduler (`python/dct8/schedule.py`) places the
17 operations for a new block every 8 clocks, minimising the output latency, then
the number of memory words, then the total storage time; the registers of each bank
are allocated by an exact circular-arc colouring.

![Modulo schedule and register occupancy](../figures/schedule.png)

The resulting microcode (bank[register]; `x[n]` is the input bypass):

| phase | BF0 | BF1 | CORDIC issue | CORDIC write-back | output |
|---|---|---|---|---|---|
| 0 | T1: BM[5], BM[7] → BM[7], BM[1] | T3: BM[1], BM[6] → BM[5], BM[6] | W3 (3π/16): MM[0], MM[2] | – | Y1 ← OB[0] |
| 1 | S0: IB, x[n] → BM[1], BM[0] | U1: BM[0], BM[1] → MM[1], MM[0] | – | W3 → OB[2], OB[0] | Y2 ← OB[2] |
| 2 | U0: BM[4], BM[7] → OB[0], MM[2] | U3: BM[2], BM[5] → MM[4], MM[3] | – | – | Y3 ← OB[0] |
| 3 | S1: IB, x[n] → BM[3], BM[2] | U2: BM[3], BM[6] → OB[1], MM[1] | V0 (π/8): MM[1], MM[2] | – | Y4 ← OB[1] |
| 4 | T0: BM[1], BM[3] → BM[4], BM[0] | T2: BM[0], BM[2] → BM[2], BM[3] | V1 (π/8): MM[4], MM[1] | V0 → MM[2], MM[1] | Y5 ← OB[2] |
| 5 | S2: IB, x[n] → BM[5], BM[1] | – | W2 (π/8): MM[3], MM[0] | V1 → MM[3], MM[0] | Y6 ← OB[3] |
| 6 | – | – | W1 (π/16): MM[3], MM[1] | W2 → OB[3], OB[2] | Y7 ← OB[4] |
| 7 | S3: IB, x[n] → BM[7], BM[6] | – | – | W1 → OB[4], OB[0] | Y0 ← OB[0] |

The input buffer is written in the even phases. Peak port use: M_B 4 read / 4 write,
memory bank 2 read / 3 write, output buffer 1 read / 2 write.

![I/O timing](../figures/io_timing.png)

`in_valid` is sampled with `x0` and travels with its block, so invalid blocks may be
inserted anywhere; `ce` stalls the whole processor.

**Two forms of the RTL.** `ARCH = 1`, the default, builds the memory with exactly the connections that the schedule uses ([`rtl/dct8_store.v`](../rtl/dct8_store.v)) and a folded rotation unit for Table 1 ([`rtl/cordic2_t1.v`](../rtl/cordic2_t1.v)). `ARCH = 0` builds general multi-port memories with addresses and the direct rotation unit. Both hold the same words in the same registers on the same clocks. [The chapter on the FPGA](fpga.md#3-a-memory-with-the-wires-of-the-schedule) compares them.

### Operators

Counted from the RTL structure of the direct form (`ARCH = 0`), not from synthesis; [the chapter on the FPGA](fpga.md) has the synthesis results:

| configuration | adders (two-input) | rounding increments | register bits | memory words | multipliers |
|---|---|---|---|---|---|
| W = 14, G = 3, Table 1 | 22 (4 butterfly + 18 CORDIC) | 10 | 343 | 19 | 0 |
| W = 14, G = 3, CORDIC-II | 28 (4 butterfly + 24 CORDIC) | 24 | 329 | 19 | 0 |

The paper counts 25 additions, 1 CORDIC unit, 6 M_B, 29 shifts and 22 multiplexers (Table 4). The compact form (`ARCH = 1`) computes the rotations of
Table 1 with 16 carry chains, in which the rounding increments enter as carry inputs.

## 3. Fixed-point design

| parameter | meaning |
|---|---|
| `B_IN` | input word length (signed) |
| `W` | internal word length (WL) of memory, butterflies and CORDIC ports |
| `G` | guard bits of the CORDIC unit (radius scale-up) |
| `SS1, SS2, SS3` | safe scaling ×½ after butterfly stage 1, 2, 3 |
| `MR_MODE` | 0: Table 1 micro-rotations, 1: CORDIC-II extension |

The input is aligned as `x · 2^F` with `F = W − B_IN − H` fractional bits and
`H = 3 − SS1 − SS2 − SS3` headroom bits; every output word is
`Y_k = 2√2 · X_k · 2^E` with `E = F − ΣSS`. Three headroom bits are exactly what the
flow graph needs: the largest node is the DC sum (8 · max|x|), every rotation node
stays below 7.39 · max|x| (panel a). The DC of a full-scale negative input lands
exactly on −2^(W−1).

![Dynamic range and overflow check](../figures/dynamic_range.png)

The SS units use **von Neumann rounding** (round half to odd): `(z >>> 1) | z[0]`, the
discarded bit OR-ed into the LSB. It costs no adder, is unbiased, and can never round
`2^(W−1) − ½` up to `2^(W−1)`. With round-half-to-even, four configurations with no
fractional input bit (F = 0) exceed the range by one LSB at extreme inputs and wrap
around (panel b). With the
von Neumann SS units, none of the 120 configurations — W = 8 … 16, every valid safe-scaling
choice, both CORDIC modes — overflows in any flow-graph node or CORDIC register on
the 2^8 corner inputs, the 4^8 near-corner inputs {−128, −127, 126, 127}^8 or 4,000
random inputs (`python/tests/test_processor.py::test_no_overflow_anywhere`,
`python/tests/test_evidence.py::test_overflow_scan_is_clean`). This is a test, not a
formal proof. The word lengths are tight: in every configuration the tightest node
reaches its limit exactly, and aligning the input one bit higher makes 18 of the 42
nodes leave their range (`test_overflow_scan_can_fail`). The CORDIC unit rounds half
to even.

## 4. Central CORDIC unit

![Central CORDIC unit, both modes](../figures/cordic_unit.png)

**Table 1 mode (the paper).** Each angle is a Gaussian integer `P_k = a_k + j b_k`:
radius scale-up by G guard bits, an exact shift-add rotation by `P_k` built from shared
partial products (2x, 8x, 48x, 21x, 33x), and a radius scale-down `K_k ≈ 1/|P_k|` of four
signed powers of two whose shifts are selected by *k* before rounding.

**CORDIC-II mode (extension).** Friend angle (7+j)/8 or (5+5j)/8, uniformly-scaled
redundant stages 2⁻³ and 2⁻⁵, a nano-rotation (2⁻⁷, 2⁻⁹) and one radius scaling
`K = 1 + 2⁻³ − 2⁻⁶ + 2⁻⁸ − 2⁻¹¹` common to all angles.

| mode | k | target | realised | angle error (rad) | gain |
|---|---|---|---|---|---|
| Table 1 | 1 | 11.2500° | 11.3099° (10+j2) | +1.05·10⁻³ | 1.000882 |
| Table 1 | 2 | 22.5000° | 22.7824° (50+j21) | +4.93·10⁻³ | 0.999619 |
| Table 1 | 3 | 33.7500° | 33.4248° (50+j33) | −5.68·10⁻³ | 1.000056 |
| CORDIC-II | 1 | 11.2500° | 11.2623° | +2.15·10⁻⁴ | 0.999954 |
| CORDIC-II | 2 | 22.5000° | 22.4920° | −1.39·10⁻⁴ | 0.999925 |
| CORDIC-II | 3 | 33.7500° | 33.7703° | +3.54·10⁻⁴ | 0.999971 |

![Design space of the rotation unit](../figures/cordic_design_space.png)

Panel (a) places both units in the design space of conventional, USR and CORDIC-II
rotators for {π/16, π/8, 3π/16} (`cordic2.explore()`). The Table 1 rotator reaches
a 5.7·10⁻³ worst-case error with 18 adders, about half the error of the best
CORDIC-family rotator with the same adder count; the CORDIC-II configuration lowers the
worst-case error 13× (the angle error 16×) with 24 adders.

## 5. 8 × 8 processor

![2-D processor](../figures/dct2d_processor.png)

Row processor → transpose buffer → column processor → final scaling. The transpose
buffer is a **single 64-word memory**: in every clock one word is read (previous block,
transposed order) and re-written (current block), and the address order alternates
between row-major and column-major from block to block, so no ping-pong buffer is
needed. The two post-scaling factors combine to (2√2)² = 8, so the column output is
`2^(E_row + E_col + 3) · X` and the last stage only shifts — rounding half to even, or an
exact left shift at very short word lengths. Coefficients leave column by column
(`out_u = u`, `out_v = v`).

## 6. 16-point extension

![16-point processor](../figures/dct16_extension.png)

One more radix-2 step: 8 stage-1 butterflies, the two 8-point processors (one for
`x_L`, one for `(−1)^m x_H`, the sign being free through the operand order) and a
CORDIC array of seven rotators with the Gaussian integers of the paper's Table 5
(10+j, 10+j2, 10+j3, 50+j21, 50+j27, 50+j33, 50+j41; k = 2, 4, 6 are the Table 1
entries). Laid out in place, the array delivers the 16 outputs in natural order with
the uniform scale `Z = 4 · X`. Bit-accurate model: `dct8.scalable.dct16_fixed`
(Python) and `dct16_fixed.m` (MATLAB); rms error 0.25 with W = 15 CORDIC-II engines.

## 7. Files of the implementations

### Python — `python/dct8`

| module | content |
|---|---|
| `fixedpoint` | `rnd` (half up), `rne` (half even), `rno` (half odd), `wrap`; work on ints and NumPy arrays |
| `flowgraph` | the 17 operations of the radix-2 flow graph |
| `cordic2` | both micro-rotation modes, stage by stage; design-space exploration |
| `processor` | `Config`, `dct8_fixed`, `dct8_fixed_batch`, `dct8_approx` |
| `schedule`, `machine`, `emit` | modulo schedule and register allocation; cycle-accurate model; RTL/HLS generators |
| `dct2d`, `scalable` | 2-D processor (functional + cycle-accurate); N-point recursion and the 16-point processor |
| `trace` | every word with its place, its clocks and its weights, checked against `machine` |
| `analysis`, `cost`, `vectors` | overflow checks, word-length and image experiments; cost; golden vectors |
| `evidence` | the numbers, second-route cross-checks and negative controls behind the results page |

`python -m dct8 info | emit | vectors | schedule` prints the CORDIC tables, the schedule
and the cost, or regenerates the generated files.

### Verilog RTL — `rtl/`

| file | module(s) |
|---|---|
| `dct8_core.v` | the 1-D processor |
| `cordic2_mr.v` | central CORDIC unit, both modes (`MR_MODE`), direct form |
| `dct8_bf_pe.v` | butterfly datapath with its SS unit |
| `dct8_store.v` | the 19 memory words with the connections of the schedule, generated (`ARCH = 1`) |
| `cordic2_t1.v` | folded rotation unit for Table 1 (`ARCH = 1`) |
| `dct8_mem_bank.v` | multi-port register-file bank (M_B, memory bank, output buffer; `ARCH = 0`) |
| `dct8_ctrl.v`, `dct8_sched_params.vh` | generated decoders and schedule constants |
| `dct8_adders.v`, `dct8_round.v` | 3:2 / 4:2 compressors, Kogge-Stone adder, multi-operand adders; rounding shifts |
| `dct2d_8x8.v`, `dct8_transpose.v` | 2-D processor and its single-buffer transpose memory |

`dct8_core` parameters: `B_IN, W, G, SS1, SS2, SS3, MR_MODE, STYLE, ARCH`; ports `clk, rst, ce,
in_valid, in_data[B_IN] → out_valid, out_index[3], out_last, out_data[W]`. Plain
Verilog-2005, synchronous active-high reset, no vendor primitives.

### Vitis HLS — `hls/`

`hls/src/dct8_hls.h` provides three kernels with one arithmetic core (`dct8_arith.h`):
`dct8_block_top` (the flow graph with `ALLOCATION` of two butterfly datapaths and one
CORDIC unit, `II = 8`), `dct8_cycle_top` (the RTL micro-architecture driven by the
generated microcode, `II = 1`, cycle-exact with the RTL) and `dct2d_top` (row pass,
single-buffer transpose and column pass as a `DATAFLOW` region). The configuration is
set by macros (`DCT_W`, `DCT_MR_MODE`, …). `scripts/run_hls_csim.py` compiles the C
simulation for every vector set with g++; `hls/csim_compat/` holds minimal `ap_int.h` /
`hls_stream.h` stand-ins for that purpose (Vitis HLS uses its own headers).
`vitis_hls -f hls/run_hls.tcl [-tclargs <top> <part> <period>]` runs C simulation,
synthesis and IP export.

### MATLAB / Octave — `matlab/`

`dct8_cfg`, `dct8_fixed` (vectorised over rows), `dct8_cordic`, `dct2d_fixed`,
`dct16_fixed` and the rounding primitives, bit-exact with the other implementations;
`run_tests` checks them against `vectors/`, `demo_dct8` prints the micro-rotation and
word-length tables and shows zonal compression of an image.
