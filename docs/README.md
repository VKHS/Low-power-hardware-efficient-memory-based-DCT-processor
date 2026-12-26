# Documentation

In this order the chapters lead from the idea to the numbers.

| | Chapter | What it answers |
|---:|---|---|
| 1 | [One block, clock by clock](clock_by_clock.md) | Where is every word in every clock, which unit makes it, and why are 19 words of memory enough? All places as a file: [`clock_by_clock.csv`](clock_by_clock.csv) |
| 2 | [Implementation details](implementation.md) | Flow graph, architecture, number formats, CORDIC unit, 8 × 8 and 16 points, files |
| 3 | [The processor on the FPGA](fpga.md) | How much of the Artix-7 does it take, where does every cell sit, what limits the clock, how do I use it in my design? |
| 4 | [Accuracy](accuracy.md) | How close is it to the exact DCT, for which word length, and how does that compare with the paper? |
| 5 | [All result tables](results.md) | Rotations, accuracy, images and compression for every configuration |

Pictures: [animations](../animations/README.md) and [figures](../figures/README.md). Guides: [demos](../demo/README.md), [RTL](../rtl/README.md),
[HLS](../hls/README.md), [MATLAB](../matlab/README.md), [vectors](../vectors/README.md), [experiments](../experiments/README.md), [model files](../models/README.md), [results page](../artifact/README.md).

Chapters 1, 3 and 5 are written by scripts from the models and the stored results: `make report`.
