#!/usr/bin/env python3
"""Your own samples through the Verilog, simulated with Icarus, beside the bit-accurate model.

    python3 demo/03_verilog.py
    python3 demo/03_verilog.py --samples 10,20,30,40,50,60,70,80 --w 10
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from demo_tools import ROOT, check, skip

from dct8 import dct8_fixed
from dct8.processor import Config


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samples", default="-91,46,58,41,-3,-36,-68,-77", help="eight whole numbers from -128 to 127")
    ap.add_argument("--w", type=int, default=14, help="word length, 8 to 16")
    a = ap.parse_args()
    if not (shutil.which("iverilog") and shutil.which("vvp")):
        skip("Icarus Verilog is not installed")
    x, ss = [int(v) for v in a.samples.split(",")], int(a.w < 11)
    tb = f"""module tb;
  reg clk = 0, rst = 1; reg signed [7:0] d = 0; reg v = 0; wire ov, ol; wire [2:0] ok; wire signed [{a.w - 1}:0] y; integer i;
  reg signed [7:0] x [0:7];
  dct8_core #(.W({a.w}), .SS1({ss}), .SS2({ss}), .SS3({ss})) dut (.clk(clk), .rst(rst), .ce(1'b1), .in_valid(v), .in_data(d), .out_valid(ov), .out_index(ok), .out_last(ol), .out_data(y));
  always #5 clk = ~clk;
  initial begin
    {' '.join(f'x[{i}] = {v};' for i, v in enumerate(x))}
    repeat (3) @(negedge clk); rst = 0;
    for (i = 0; i < 40; i = i + 1) begin
      if (ov) $display("%0d %0d %0d", i, ok, y);
      v = i < 8; d = i < 8 ? x[i] : 0; @(negedge clk);
    end
    $finish;
  end
endmodule
"""
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "tb.v").write_text(tb)
        subprocess.run(["iverilog", "-g2005", "-I", str(ROOT / "rtl"), "-s", "tb", "-o", str(t / "sim"), str(t / "tb.v"), *map(str, sorted((ROOT / "rtl").glob("*.v")))], check=True)
        out = subprocess.run(["vvp", "-n", str(t / "sim")], capture_output=True, text=True, check=True).stdout
    rows = [tuple(map(int, ln.split())) for ln in out.splitlines() if len(ln.split()) == 3]
    model = dct8_fixed(x, Config(w=a.w, ss=(ss,) * 3))
    print(f"samples {x}, W = {a.w}\n\nclock   word   Verilog     model")
    for (clk, k, y), m in zip(rows, model):
        print(f"{clk:5d}     Y{k}  {y:8d}  {m:8d}")
    print()
    check("the Verilog returns the words of the model", [y for *_, y in rows] == model)
    check("in natural order, from clock 16 to clock 23", [(c, k) for c, k, _ in rows] == [(16 + k, k) for k in range(8)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
