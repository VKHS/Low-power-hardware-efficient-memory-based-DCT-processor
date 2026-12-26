# Model files

The processor as ONNX graphs and as one HDF5 file, for tools that read neither Python nor Verilog. Both are written by [`scripts/make_models.py`](../scripts/make_models.py) from the models, the schedule and the stored results.

* [ONNX graphs](#onnx-graphs)
* [HDF5 file](#hdf5-file)
* [Make and check them](#make-and-check-them)

## ONNX graphs

A graph is the arithmetic of the processor, operation by operation: 12 butterflies and 5 rotations with all roundings and word lengths. It returns the words of the Verilog, bit for bit. Node names begin with the operation of the flow graph (`S0` … `W3`), as in [the film of the flow graph](../animations/README.md#2-seventeen-operations-on-three-units), so [Netron](https://netron.app) shows the same structure.

| Graph | Processor | Rotations | W | Safe scaling | Nodes | Size |
|---|---|---|---:|---|---:|---:|
| [`dct8_t1_w14`](onnx/dct8_t1_w14.onnx) | 8 points | Table 1 | 14 | 000 | 225 | 13 kB |
| [`dct8_c2_w14`](onnx/dct8_c2_w14.onnx) | 8 points | CORDIC-II | 14 | 000 | 359 | 18 kB |
| [`dct8_t1_w10ss`](onnx/dct8_t1_w10ss.onnx) | 8 points | Table 1 | 10 | 111 | 249 | 14 kB |
| [`dct8_c2_w12ss`](onnx/dct8_c2_w12ss.onnx) | 8 points | CORDIC-II | 12 | 010 | 367 | 19 kB |
| [`dct8_t1_w8ss`](onnx/dct8_t1_w8ss.onnx) | 8 points | Table 1 | 8 | 111 | 241 | 14 kB |
| [`dct2d_t1`](onnx/dct2d_t1.onnx) | 8 × 8 | Table 1 | 14 / 16 | 000 / 111 | 476 | 28 kB |
| [`dct2d_c2`](onnx/dct2d_c2.onnx) | 8 × 8 | CORDIC-II | 14 / 16 | 000 / 111 | 744 | 40 kB |
| [`dct2d_c2_f2`](onnx/dct2d_c2_f2.onnx) | 8 × 8, 2 fraction bits | CORDIC-II | 14 / 16 | 000 / 111 | 744 | 39 kB |
| [`dct2d_t1_w10`](onnx/dct2d_t1_w10.onnx) | 8 × 8 | Table 1 | 10 / 10 | 111 / 111 | 492 | 28 kB |
| [`dct8_reference`](onnx/dct8_reference.onnx) | 8 points, exact DCT in double precision | – | – | – | 1 | 1 kB |
| [`dct2d_reference`](onnx/dct2d_reference.onnx) | 8 × 8, exact DCT in double precision | – | – | – | 2 | 2 kB |

Input `x`: samples as int32, `[blocks, 8]` or `[blocks, 8, 8]`. Output `words`: the words of the processor (int32). Output `dct`: the same in units of the orthonormal DCT (double). The rounding steps are functions of the domain `dct8`: `rnd` half up, `rne` half to even, `rno` von Neumann, `wrap` two's complement; the number is the shift or the width.

```python
import numpy as np, onnxruntime as ort
s = ort.InferenceSession("models/onnx/dct8_t1_w14.onnx")
s.run(["words"], {"x": np.array([[12, -7, 100, 3, -128, 127, 0, 45]], dtype=np.int32)})
# [[1216, -321, 905, -829, -2304, 1031, 3228, -1737]]
```

## HDF5 file

[`memory_based_dct.h5`](memory_based_dct.h5) holds the numbers and tables of the processor in ten groups.

| Group | Content |
|---|---|
| `transform` | rows k, columns n; effective: the linear map that the processor realises, without rounding |
| `flow_graph` | the 17 operations; stage 1 ... 3 of a butterfly, angle k pi/16 of a rotation (0: none) |
| `schedule` | unit and clock of every operation for the block whose first sample arrives in clock 0; the next block follows 8 clocks later |
| `memory` | the 19 places: IB input, BM butterfly buffers, MM memory bank, OB output buffer; occupancy: word in every place for the clocks 0 ... 7 of the steady state, as text separated by commas |
| `film` | the three blocks of animations/01_memory: word and value in every place in every clock (block 0: no word) |
| `rotations` | Table 1: rotation by P = a + jb, then scale-down by four signed powers of two, listed as (shift, sign) |
| `accuracy` | sqnr: 20,000 random blocks, 8 points, best safe scaling for each word length; psnr: eight test images through the 8 x 8 processor, mean, against double precision |
| `fpga` | synthesis and place_route: measured with open tools; paper: quoted from Table 2 of the paper, its own RTL; Vivado results of this RTL: not measured yet |
| `vectors` | x: samples; words: every word of the processor; stim, expect: the streams of the test benches (stim: bit 8 valid, bits 7 ... 0 sample) |
| `onnx` | the graphs of models/onnx, byte for byte |

```python
import h5py
with h5py.File("models/memory_based_dct.h5") as f:
    f["memory/places"].asstr()[()]          # IB[0], BM[0] ... OB[4]
    f["film/value"][12]                    # the 19 words in clock 12 of the film
    f["memory/words/weights"][()]          # how x0 ... x7 enter every word
```

```matlab
h5read('models/memory_based_dct.h5', '/transform/effective_table1')'      % the matrix that the processor realises
h5disp('models/memory_based_dct.h5', '/schedule')
```

<details><summary>All groups and datasets</summary>

```
transform/
    dct                  float64 [8 x 8]
    effective_table1     float64 [8 x 8]
    effective_cordic2x   float64 [8 x 8]
flow_graph/
    operation            text [17]
    unit                 text [17]
    input_1              text [17]
    input_2              text [17]
    output_1             text [17]
    output_2             text [17]
    stage                int64 [17]
    angle_k              int64 [17]
schedule/
    operation            text [17]
    unit                 text [17]
    clock                int64 [17]
    phase                int64 [17]
memory/
    places               text [19]
    occupancy            text [8]
    words/
        name             text [42]
        place            text [42]
        made_by          text [42]
        read_by          text [42]
        first_clock      int64 [42]
        read_in_clock    int64 [42]
        weights          float64 [42 x 8]
film/
    samples              int16 [3 x 8]
    value                int32 [40 x 19]
    block                int8 [40 x 19]
    word                 text [40]
    output               int32 [40]
    output_valid         int8 [40]
rotations/
    table1/
        k                int64 [3]
        target_deg       float64 [3]
        realised_deg     float64 [3]
        angle_error_rad  float64 [3]
        gain             float64 [3]
        a                int64 [3]
        b                int64 [3]
        scale_terms      int64 [3 x 4 x 2]
    cordic2x/
        k                int64 [3]
        target_deg       float64 [3]
        realised_deg     float64 [3]
        angle_error_rad  float64 [3]
        gain             float64 [3]
accuracy/
    sqnr/
        word_length      int64 [18]
        rotations        text [18]
        sqnr_db          float64 [18]
        rms_error        float64 [18]
    psnr/
        word_length      int64 [18]
        rotations        text [18]
        psnr_db          float64 [18]
fpga/
    synthesis/
        design           text [33]
        w                text [33]
        mode             text [33]
        arch             text [33]
        lut              int64 [33]
        ff               int64 [33]
        carry4           int64 [33]
        lut_ram          int64 [33]
        dsp              int64 [33]
    place_route/
        device           text [8]
        design           text [8]
        w                text [8]
        mode             text [8]
        arch             text [8]
        mhz_median       float64 [8]
        mhz_min          float64 [8]
        mhz_max          float64 [8]
        lut_sites        int64 [8]
        ff               int64 [8]
        slices           int64 [8]
    paper/
vectors/
    dct8_t1_w14/
        x                int16 [326 x 8]
        words            int32 [326 x 8]
        stim             int32 [2656]
        expect           int32 [2608]
    dct8_c2_w14/
        x                int16 [326 x 8]
        words            int32 [326 x 8]
        stim             int32 [2656]
        expect           int32 [2608]
    dct8_t1_w10ss/
        x                int16 [326 x 8]
        words            int32 [326 x 8]
        stim             int32 [2656]
        expect           int32 [2608]
    dct8_c2_w12ss/
        x                int16 [326 x 8]
        words            int32 [326 x 8]
        stim             int32 [2656]
        expect           int32 [2608]
    dct8_t1_w8ss/
        x                int16 [326 x 8]
        words            int32 [326 x 8]
        stim             int32 [2656]
        expect           int32 [2608]
    dct2d_t1/
        x                int16 [35 x 8 x 8]
        words            int32 [35 x 8 x 8]
        stim             int32 [2440]
        expect           int32 [2240]
    dct2d_c2/
        x                int16 [35 x 8 x 8]
        words            int32 [35 x 8 x 8]
        stim             int32 [2440]
        expect           int32 [2240]
    dct2d_c2_f2/
        x                int16 [35 x 8 x 8]
        words            int32 [35 x 8 x 8]
        stim             int32 [2440]
        expect           int32 [2240]
    dct2d_t1_w10/
        x                int16 [35 x 8 x 8]
        words            int32 [35 x 8 x 8]
        stim             int32 [2440]
        expect           int32 [2240]
onnx/
    dct8_t1_w14          uint8 [12935]
    dct8_c2_w14          uint8 [18081]
    dct8_t1_w10ss        uint8 [14135]
    dct8_c2_w12ss        uint8 [18635]
    dct8_t1_w8ss         uint8 [13743]
    dct2d_t1             uint8 [27673]
    dct2d_c2             uint8 [39534]
    dct2d_c2_f2          uint8 [38785]
    dct2d_t1_w10         uint8 [27607]
    dct8_reference       uint8 [975]
    dct2d_reference      uint8 [1542]
```

</details>

## Make and check them

```bash
pip install -e "python[test,models]"
make models          # writes the files and this page
make models-check    # builds them again and compares; every vector set through the graphs
```

The check runs the 22,000 words of the [nine sets of vectors](../vectors/README.md) through the graphs, in the evaluator of the `onnx` package and in ONNX Runtime. CI does this on every push.
