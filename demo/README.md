# Demos

Each demo runs on its own, prints what it does and ends with checks. Pictures go to `demo/out/`.

```bash
pip install -e "python[test,figures]"
python3 demo/run_all.py
```

| | Demo | What you see |
|---:|---|---|
| 1 | [`01_one_block.py`](01_one_block.py) | eight samples in the 19 places of the memory, clock by clock, as text; `--samples` takes your own, `--blocks 3` sends them back to back |
| 2 | [`02_photograph.py`](02_photograph.py) | a photograph through the 8 × 8 processor, kept with 10, 6, 3 and 1 of 64 coefficients; `--image` takes your own |
| 3 | [`03_verilog.py`](03_verilog.py) | your samples through the Verilog in Icarus, beside the model |

The same as a film with buttons and sliders is in the section "Clock by clock" of [`artifact/index.html`](../artifact/index.html).
