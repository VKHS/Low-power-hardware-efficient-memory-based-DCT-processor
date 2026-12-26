# Figures

The still pictures of this repository, by subject. The moving ones are in [`animations/`](../animations/README.md).

[Architecture](#architecture) · [On the FPGA](#on-the-fpga) · [Results](#results)

## Architecture

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="memory_map.svg"><img src="memory_map.svg" width="260" alt="One block in the memory: all its words, their places and their clocks"></a> | **memory_map.svg**<br>One block in the memory: all its words, their places and their clocks | [Clock by clock, section 3](../docs/clock_by_clock.md#3-all-words-of-one-block) | `memory_map` |
| <a href="radix2_flowgraph.png"><img src="radix2_flowgraph.png" width="260" alt="The radix-2 flow graph with 12 butterflies and 5 rotations"></a> | **radix2_flowgraph.png**<br>The radix-2 flow graph with 12 butterflies and 5 rotations | [Implementation, section 1](../docs/implementation.md#1-algorithm) | `flowgraph` |
| <a href="processor_architecture.png"><img src="processor_architecture.png" width="260" alt="Block diagram of the processor"></a> | **processor_architecture.png**<br>Block diagram of the processor | [Implementation, section 2](../docs/implementation.md#2-architecture) | `architecture` |
| <a href="schedule.png"><img src="schedule.png" width="260" alt="The schedule of the units and the use of every memory word"></a> | **schedule.png**<br>The schedule of the units and the use of every memory word | [Implementation](../docs/implementation.md#schedule-and-memory) | `schedule` |
| <a href="io_timing.png"><img src="io_timing.png" width="260" alt="Timing of input and output"></a> | **io_timing.png**<br>Timing of input and output | [Implementation](../docs/implementation.md#schedule-and-memory) | `timing` |
| <a href="cordic_unit.png"><img src="cordic_unit.png" width="260" alt="The CORDIC unit in both modes"></a> | **cordic_unit.png**<br>The CORDIC unit in both modes | [Implementation, section 4](../docs/implementation.md#4-central-cordic-unit) | `cordic` |
| <a href="dynamic_range.png"><img src="dynamic_range.png" width="260" alt="Range of every word, and the check for overflow"></a> | **dynamic_range.png**<br>Range of every word, and the check for overflow | [Implementation, section 3](../docs/implementation.md#3-fixed-point-design) | `dynamic_range` |
| <a href="dct2d_processor.png"><img src="dct2d_processor.png" width="260" alt="The 8 × 8 processor with its memory of 64 words"></a> | **dct2d_processor.png**<br>The 8 × 8 processor with its memory of 64 words | [Implementation, section 5](../docs/implementation.md#5-8--8-processor) | `dct2d` |
| <a href="dct16_extension.png"><img src="dct16_extension.png" width="260" alt="The 16-point processor"></a> | **dct16_extension.png**<br>The 16-point processor | [Implementation, section 6](../docs/implementation.md#6-16-point-extension) | `dct16` |

## On the FPGA

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="connections.svg"><img src="connections.svg" width="260" alt="The connections of a general memory and those that the schedule uses"></a> | **connections.svg**<br>The connections of a general memory and those that the schedule uses | [FPGA, section 3](../docs/fpga.md#3-a-memory-with-the-wires-of-the-schedule) | `connections` |
| <a href="fpga_floorplan.svg"><img src="fpga_floorplan.svg" width="260" alt="Every cell at its place on the Artix-7, with the longest path"></a> | **fpga_floorplan.svg**<br>Every cell at its place on the Artix-7, with the longest path | [FPGA, section 5](../docs/fpga.md#5-placement-and-the-longest-path) | `fpga_floorplan` |
| <a href="fpga_budget.svg"><img src="fpga_budget.svg" width="260" alt="Parts of the longest path, and look-up tables by part"></a> | **fpga_budget.svg**<br>Parts of the longest path, and look-up tables by part | [FPGA, section 5](../docs/fpga.md#5-placement-and-the-longest-path) | `fpga_budget` |

## Results

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="accuracy_wordlength.png"><img src="accuracy_wordlength.png" width="260" alt="Accuracy against word length"></a> | **accuracy_wordlength.png**<br>Accuracy against word length | [Accuracy, section 1](../docs/accuracy.md#1-accuracy-against-word-length) | `accuracy` |
| <a href="cordic_design_space.png"><img src="cordic_design_space.png" width="260" alt="Rotation units by adders and error"></a> | **cordic_design_space.png**<br>Rotation units by adders and error | [Implementation, section 4](../docs/implementation.md#4-central-cordic-unit) | `design_space` |
| <a href="zonal_compression.png"><img src="zonal_compression.png" width="260" alt="Pictures from 10, 6, 3 and 1 of 64 coefficients"></a> | **zonal_compression.png**<br>Pictures from 10, 6, 3 and 1 of 64 coefficients | [Accuracy, section 2](../docs/accuracy.md#2-few-coefficients) | `images` |
| <a href="verification_flow.png"><img src="verification_flow.png" width="260" alt="How all implementations are checked against the same vectors"></a> | **verification_flow.png**<br>How all implementations are checked against the same vectors | [README](../README.md#verification) | `flow` |

`social_preview.png` is a card for links to this repository; `scripts/make_hero.py` draws it. All figures again: `make figures`.
