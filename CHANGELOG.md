# Changes

## 2.0.0 (2026-12-26)

**The processor at work, clock by clock**

* `animations/`: every word of three blocks in the 19 places of the memory and on the units, the flow graph folded onto the three units, an
  8 × 8 block between rows and columns, the same blocks on the silicon of an Artix-7, and a photograph through the Verilog. Drawn from the
  models and the netlist, on a light ground, as SVG, MP4 and GIF, with an index.
* `docs/clock_by_clock.md`: one block through the memory, with a table of every clock, a map of all its words, and the reasons for 19 words
  and 16 clocks. All places as CSV.
* `python/dct8/trace.py`: name, value, weights, parents, place and clocks of every word of your own samples, compared with the cycle-accurate
  model at every clock.
* The results page has the animation as an instrument: play, single steps, your own samples, four word lengths, the content of all 19 places.

**Smaller and faster RTL**

* Compact architecture (`ARCH = 1`, now the default): 718 LUTs instead of 1,557 at W = 14, the same words in the same clocks. The memory
  `rtl/dct8_store.v` has only the connections that the schedule uses, and `rtl/cordic2_t1.v` computes Table 1 with sixteen carry chains
  instead of 28. The general multi-port memories stay available as `ARCH = 0`.
* Fixed: output shift of `dct2d_8x8` with short words (`W_COL < 11 + OUT_FRAC`) in synthesis tools that treat an overridden parameter as
  unsigned. Simulation was right; Yosys built a circuit that returned zeros. `scripts/run_netlist.py` now runs every vector set through the
  synthesised netlist, also in CI.

**Evaluation**

* `experiments/`: both rotation units for every input at W = 8 to 14, random blocks with gaps, pauses and resets, synthesis, placement and
  floorplan on the Artix-7. `docs/fpga.md` has the results.
* `demo/`: three self-checking demos. Smoke test with a quick mode; strict lint of 20 configurations.

**Model files**

* `models/`: the nine configurations as bit-accurate ONNX graphs whose nodes have the names of the flow graph, and an HDF5 file with the schedule,
  the memory contents of the film, transform matrices, results and vectors.

**Order**

* `docs/`, `animations/`, `figures/`, `demo/` and `experiments/` have index pages. The details of the old front page are now in
  `docs/implementation.md`.
* The repository has the name of the paper. Links with the old name still work.

## 1.0.0 (2026-11-27)

* Bit-accurate and cycle-accurate Python models, Verilog, Vitis HLS C++, MATLAB, golden vectors, results page.
