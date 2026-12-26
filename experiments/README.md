# Experiments

Each script writes one file in [`results/`](results), with the versions of the tools and the digest of the RTL that it measured. The figures and
[`docs/fpga.md`](../docs/fpga.md) read these files, so they need no tools. With `--quick` a script makes a short run and writes nothing.

| Script | What it does | Tools | Time |
|---|---|---|---|
| [`rtl_exhaustive.py`](rtl_exhaustive.py) | every pair of operands and every angle through both rotation units, against the arithmetic of Table 1 | Verilator | 3 min |
| [`rtl_stress.py`](rtl_stress.py) | random blocks with gaps, pauses and resets through both architectures, against a C++ model | Verilator | 3 min |
| [`synthesis.py`](synthesis.py) | look-up tables and flip-flops of all configurations; the netlists run the vectors | Yosys, Icarus Verilog | 25 min |
| [`place_route.py`](place_route.py) | clock and area on an Artix-7, five placements each | Yosys, nextpnr | 25 min |
| [`floorplan.py`](floorplan.py) | place and part of every cell, the longest path, the cells that carry each block | Yosys, nextpnr, Icarus Verilog | 12 min |

```bash
make experiments-quick     # short runs of the RTL tests and of the synthesis
make experiments           # everything; scripts without their tools are skipped
```

nextpnr for the Artix-7 is built from [its repository](https://github.com/YosysHQ/nextpnr) with `-DARCH=himbaechel -DHIMBAECHEL_UARCH=xilinx` and the patch
[`fpga/nextpnr_carry_bypass.patch`](fpga/nextpnr_carry_bypass.patch); the variable `NEXTPNR_HIMBAECHEL` names the executable.
