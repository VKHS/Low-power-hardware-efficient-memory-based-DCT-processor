# One block, clock by clock

How the memory-based processor turns eight samples into eight coefficients with two butterflies, one CORDIC unit and 19 words of memory. Every table and picture of this chapter is written by a script from the cycle-accurate model; the values are those of the registers.

1. [The memory and its units](#1-the-memory-and-its-units)
2. [The schedule](#2-the-schedule)
3. [All words of one block](#3-all-words-of-one-block)
4. [Clock by clock](#4-clock-by-clock)
5. [The way of one coefficient](#5-the-way-of-one-coefficient)
6. [An 8 × 8 block](#6-an-8--8-block)
7. [Try it yourself](#7-try-it-yourself)

## 1. The memory and its units

![Three blocks in the memory of the processor, clock by clock](../animations/01_memory.svg)

The 19 places of the memory stand in a row. Above them are the units, below them the history of every place.

* **In every clock** a unit reads its operands from the row, computes, and writes the results back at the end of the clock. The CORDIC unit takes two clocks: it turns the pair of words in the first and restores its length in the second. It can start a new pair in every clock.
* **A card** is one word. The bars show with which weights the eight samples enter it, upwards for plus and downwards for minus. A sample has one bar; the bars of a coefficient are a cosine.
* **A place** is free for the next word as soon as its word is read. A new word can be written at the end of the same clock.
* **The four memories** are divided by their reader: the input buffer and the butterfly buffers serve the butterflies, the memory bank serves the CORDIC unit, the output buffer serves the output. With three blocks on their way, at most 15 of the 19 places hold a word in the same clock.

## 2. The schedule

![The flow graph of the DCT folded onto three units](../animations/02_flow_graph.svg)

The flow graph of an 8-point DCT has 12 butterflies and 5 rotations. A block enters every eight clocks, so three units are enough: they offer 24 places for operations in eight clocks, and 17 are used.

| unit | operations of one block, with their clock | busy |
|---|---|---:|
| Butterfly 0 | S0 at 1, S1 at 3, T0 at 4, S2 at 5, S3 at 7, T1 at 8, U0 at 10 | 7 of 8 clocks |
| Butterfly 1 | T2 at 4, T3 at 8, U1 at 9, U3 at 10, U2 at 11 | 5 of 8 clocks |
| CORDIC unit | V0 at 11, V1 at 12, W2 at 13, W1 at 14, W3 at 16 | 5 of 8 clocks |

S, T and U are the butterflies of stages 1, 2 and 3; V and W are the rotations. The scheduler (`dct8.schedule`) searches all orders: first for the shortest latency, then for the fewest words of memory, then for the shortest time in the memory.

## 3. All words of one block

![All words of one block, their places and their clocks](../figures/memory_map.svg)

This is the same block as in the film, alone and on paper: 38 words in 19 places. The second block has the same picture eight clocks later. No strip is longer than eight clocks, so a word never meets the same word of the next block, and the address of every access depends only on the step (clock mod 8).

## 4. Clock by clock

The block is `-91, 46, 58, 41, -3, -36, -68, -77` (eight pixels minus 128), W = 14. Values are in units of one grey level. The names are those of the [flow graph](../figures/radix2_flowgraph.png).

| clock | step | input | butterflies | CORDIC unit | output |
|---:|---:|---|---|---|---|
| 0 | 0 | x0 = −91 → IB[0] |  |  |  |
| 1 | 1 | x1 = 46 → butterfly 0 | **S0** x0 ± x1 (from IB[0], input): L0 = −45 → BM[1], H0 = −137 → BM[0] |  |  |
| 2 | 2 | x2 = 58 → IB[0] |  |  |  |
| 3 | 3 | x3 = 41 → butterfly 0 | **S1** x2 ± x3 (from IB[0], input): L1 = 99 → BM[3], H1 = 17 → BM[2] |  |  |
| 4 | 4 | x4 = −3 → IB[0] | **T0** L0 ± L1 (from BM[1], BM[3]): LL0 = 54 → BM[4], LH0 = −144 → BM[0]<br>**T2** H0 ± H1 (from BM[0], BM[2]): HH0 = −120 → BM[2], HL0 = −154 → BM[3] |  |  |
| 5 | 5 | x5 = −36 → butterfly 0 | **S2** x4 ± x5 (from IB[0], input): L2 = −39 → BM[5], H2 = 33 → BM[1] |  |  |
| 6 | 6 | x6 = −68 → IB[0] |  |  |  |
| 7 | 7 | x7 = −77 → butterfly 0 | **S3** x6 ± x7 (from IB[0], input): L3 = −145 → BM[7], H3 = 9 → BM[6] |  |  |
| 8 | 0 |  | **T1** L2 ± L3 (from BM[5], BM[7]): LL1 = −184 → BM[7], LH1 = 106 → BM[1]<br>**T3** H2 ± H3 (from BM[1], BM[6]): HH1 = 42 → BM[5], HL1 = 24 → BM[6] |  |  |
| 9 | 1 |  | **U1** LH0 ± LH1 (from BM[0], BM[1]): Sp = −38 → MM[1], Dp = −250 → MM[0] |  |  |
| 10 | 2 |  | **U0** LL0 ± LL1 (from BM[4], BM[7]): Y0 = −130 → OB[0], D = 238 → MM[2]<br>**U3** HH0 ± HH1 (from BM[2], BM[5]): SBp = −78 → MM[4], DBp = −162 → MM[3] |  |  |
| 11 | 3 |  | **U2** HL0 ± HL1 (from BM[3], BM[6]): Y4 = −130 → OB[1], DB = −178 → MM[1] | **V0** turns Sp, D (from MM[1], MM[2]) by π/8 |  |
| 12 | 4 |  |  | **V1** turns SBp, DB (from MM[4], MM[1]) by π/8<br>**V0** scales: A3 = −127.125 → MM[2], A1 = 204.625 → MM[1] |  |
| 13 | 5 |  |  | **W2** turns DBp, Dp (from MM[3], MM[0]) by π/8<br>**V1** scales: B3 = −3 → MM[3], B1 = −194.25 → MM[0] |  |
| 14 | 6 |  |  | **W1** turns B3, A1 (from MM[3], MM[1]) by π/16<br>**W2** scales: Y6 = −52.5 → OB[3], Y2 = −293.125 → OB[2] |  |
| 15 | 7 |  |  | **W1** scales: Y7 = −43.125 → OB[4], Y1 = 200.25 → OB[0] |  |
| 16 | 0 |  |  | **W3** turns B1, A3 (from MM[0], MM[2]) by 3π/16 | Y0 = −130 |
| 17 | 1 |  |  | **W3** scales: Y5 = −92.125 → OB[2], Y3 = −213.125 → OB[0] | Y1 = 200.25 |
| 18 | 2 |  |  |  | Y2 = −293.125 |
| 19 | 3 |  |  |  | Y3 = −213.125 |
| 20 | 4 |  |  |  | Y4 = −130 |
| 21 | 5 |  |  |  | Y5 = −92.125 |
| 22 | 6 |  |  |  | Y6 = −52.5 |
| 23 | 7 |  |  |  | Y7 = −43.125 |

[`clock_by_clock.csv`](clock_by_clock.csv) lists the content of all 19 places in every clock for the three blocks of the film.

**The eight steps.** After the first block has filled the memory, every step does the same work again, for up to three blocks. This table is the whole control program of the processor; [`rtl/dct8_ctrl.v`](../rtl/dct8_ctrl.v) and [`rtl/dct8_store.v`](../rtl/dct8_store.v) are generated from it.

| step | butterfly 0 | butterfly 1 | CORDIC unit | output reads |
|---:|---|---|---|---|
| 0 | T1: BM[5], BM[7] → BM[7], BM[1] | T3: BM[1], BM[6] → BM[5], BM[6] | W3: MM[0], MM[2] by 3π/16 | OB[0] (Y1) |
| 1 | S0: IB[0], input → BM[1], BM[0] | U1: BM[0], BM[1] → MM[1], MM[0] | W3 → OB[2], OB[0] | OB[2] (Y2) |
| 2 | U0: BM[4], BM[7] → OB[0], MM[2] | U3: BM[2], BM[5] → MM[4], MM[3] | – | OB[0] (Y3) |
| 3 | S1: IB[0], input → BM[3], BM[2] | U2: BM[3], BM[6] → OB[1], MM[1] | V0: MM[1], MM[2] by π/8 | OB[1] (Y4) |
| 4 | T0: BM[1], BM[3] → BM[4], BM[0] | T2: BM[0], BM[2] → BM[2], BM[3] | V1: MM[4], MM[1] by π/8<br>V0 → MM[2], MM[1] | OB[2] (Y5) |
| 5 | S2: IB[0], input → BM[5], BM[1] | – | W2: MM[3], MM[0] by π/8<br>V1 → MM[3], MM[0] | OB[3] (Y6) |
| 6 | – | – | W1: MM[3], MM[1] by π/16<br>W2 → OB[3], OB[2] | OB[4] (Y7) |
| 7 | S3: IB[0], input → BM[7], BM[6] | – | W1 → OB[4], OB[0] | OB[0] (Y0) |

## 5. The way of one coefficient

Y1 passes every part of the processor. Its cosine is not computed anywhere: it grows out of sums, differences and two rotations.

| clock | operation | result | what the word contains |
|---:|---|---|---|
| 1 to 7 | S0 … S3 add neighbours | L0 = −45, L1 = 99, L2 = −39, L3 = −145 | pairs of samples |
| 1 to 7 | S0 … S3 subtract neighbours | H0 = −137, H1 = 17, H2 = 33, H3 = 9 | differences of neighbours |
| 4, 8 | T0, T1 | LH0 = L0 − L1 = −144, LL0 = L0 + L1 = 54, LL1 = L2 + L3 = −184, LH1 = L2 − L3 = 106 | halves of the block |
| 9, 10 | U1, U0 | Sp = LH0 + LH1 = −38, D = LL0 − LL1 = 238 | sums and differences over the whole block |
| 11, 12 | V0 turns (Sp, D) by π/8 with 50 + 21j, then ÷ 54.23 | A1 = 204.625 | already close to a cosine, in steps of two samples |
| 12, 13 | V1 does the same with (SBp, DB) | B3 = −3 | the same for the differences of neighbours |
| 14, 15 | W1 turns (B3, A1) by π/16 with 10 + 2j, then ÷ 10.20 | Y1 = 200.25 | the cosine with half a period over the block |
| 17 | output | Y1 leaves one clock after Y0 | |

The exact value is 2√2 · X1 = 200.626. The difference comes from the short constants of Table 1: the angles are met within 0.33 degrees.

## 6. An 8 × 8 block

![Three 8 by 8 blocks of a photograph in the 2-D processor](../animations/03_block_8x8.svg)

Two processors and one memory of 64 words make the 2-D transform. The first processor transforms the rows. Its results are written into the memory in the order in which the second processor reads the previous block, so a new word always takes the place of the word that is read in the same clock. After each block the order changes between row by row and column by column. The usual solution needs two memories of 64 words, one to fill and one to read.

| clock | what happens |
|---:|---|
| 0 | the first pixel enters |
| 16 | the first word of the first row is written into the memory |
| 80 | the memory is full; the second processor starts with the first column, and the next block starts to fill the places |
| 97 | the first coefficient leaves; from now on one coefficient per clock |

## 7. Try it yourself

* **In the browser:** download [`artifact/index.html`](../artifact/index.html) and open it. The section "Clock by clock" has the film of section 1 with buttons to play and to step, sliders for your own samples, and the content of all 19 places in every clock.
* **In the terminal:** `python3 demo/01_one_block.py --samples 10,20,30,40,50,60,70,80` prints the memory of the processor after every clock.
* **In Python:**

```python
from dct8.trace import follow

tr = follow([[-91, 46, 58, 41, -3, -36, -68, -77]])
tr.cells[12]                    # place -> word in clock 12
tr.word(0, "A1").recipe         # weights of x0 ... x7 in the word A1
tr.real(tr.word(0, "Y1"))      # 200.25
```

`follow` compares every word with the cycle-accurate model in every clock and stops at the first difference.

---

Written by `python3 scripts/report_clock.py`. First coefficient after 16 clocks, one block every 8.
