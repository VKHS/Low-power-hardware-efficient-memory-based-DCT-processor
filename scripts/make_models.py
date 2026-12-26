#!/usr/bin/env python3
"""Model files of the processor: ONNX graphs and one HDF5 file -> models/

    python3 scripts/make_models.py            # writes models/onnx/*.onnx, models/memory_based_dct.h5 and models/README.md
    python3 scripts/make_models.py --check    # builds them again and compares; runs every vector set through the graphs

ONNX    One graph for each of the nine configurations with a set of vectors, under the same name.  The functions
        of python/dct8 run on symbolic words, and every operation adds its node, so a graph is the arithmetic of
        the model step by step.  Node names begin with the operation of the flow graph (S0 ... W3), as in the films.
HDF5    Flow graph, schedule, places and weights of all words, the content of the memory in every clock of the
        film, rotation constants, transform matrices, accuracy, FPGA results, vectors, and the ONNX graphs.

Needs the packages onnx and h5py; the vectors also run through ONNX Runtime where it is installed.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts")]

import onnx  # noqa: E402
from onnx import TensorProto as T, helper as h, numpy_helper  # noqa: E402

from dct8 import cordic2, evidence, fixedpoint, flowgraph as fg, processor, schedule  # noqa: E402
from dct8.processor import SQRT8, Config  # noqa: E402
from dct8.trace import CELLS, LATENCY, P, follow, recipes  # noqa: E402

OUT = ROOT / "models"
H5 = "memory_based_dct.h5"
DOMAIN, OPSET, IR = "dct8", 18, 8
REPO = "https://github.com/VKHS/Low-power-hardware-efficient-memory-based-DCT-processor"
MODE = {"table1": "micro-rotations of Table 1", "cordic2x": "CORDIC-II unit"}


# ============================================================================ ONNX: symbolic words
class Word:
    """One word of the flow graph for all blocks at once.  Arithmetic adds nodes to the graph instead of computing."""
    __slots__ = ("g", "name")

    def __init__(self, g: "Graph", name: str):
        self.g, self.name = g, name

    def __add__(self, o):
        return self if not isinstance(o, Word) and o == 0 else self.g.node("Add", self, o)
    __radd__ = __add__

    def __sub__(self, o):
        return self.g.node("Sub", self, o)

    def __rsub__(self, o):
        return self.g.node("Sub", o, self)

    def __mul__(self, c):
        return self if c == 1 else self.g.node("Neg", self) if c == -1 else self.g.node("Mul", self, c, label=f"times{c}")
    __rmul__ = __mul__

    def __lshift__(self, s):
        return self if s == 0 else self.g.node("Mul", self, 1 << s, label=f"shl{s}")


#: the rounding functions of dct8.fixedpoint as ONNX functions: (word z, shift or width s) -> list of nodes that end in y
def _body(kind: str, s: int):
    c = lambda name, v: h.make_node("Constant", [], [name], value=numpy_helper.from_array(np.array(v, dtype=np.int64)))         # noqa: E731
    n = h.make_node
    floor = lambda z: [c("mask", (1 << s) - 1), c("size", 1 << s), n("BitwiseAnd", [z, "mask"], ["r"]), n("Sub", [z, "r"], ["m"]), n("Div", ["m", "size"], ["y"])]      # noqa: E731
    if kind == "rnd":                                       # floor((z + 2^(s-1)) / 2^s)
        return [c("half", 1 << (s - 1)), n("Add", ["z", "half"], ["a"]), *floor("a")]
    if kind == "rne":                                       # floor((z + 2^(s-1) - 1 + bit s of z) / 2^s)
        return [c("below", (1 << (s - 1)) - 1), c("bit", 1 << s), c("zero", 0), c("one", 1), n("BitwiseAnd", ["z", "bit"], ["b"]), n("Equal", ["b", "zero"], ["even"]),
                n("Where", ["even", "zero", "one"], ["odd"]), n("Add", ["z", "below"], ["a0"]), n("Add", ["a0", "odd"], ["a"]), *floor("a")]
    if kind == "rno" and s == 1:                            # (z >> 1) | z[0]
        return [c("one", 1), c("two", 2), n("BitwiseAnd", ["z", "one"], ["r"]), n("Sub", ["z", "r"], ["m"]), n("Div", ["m", "two"], ["q"]), n("BitwiseOr", ["q", "r"], ["y"])]
    if kind == "wrap":                                      # two's complement of s bits
        return [c("half", 1 << (s - 1)), c("mask", (1 << s) - 1), n("Add", ["z", "half"], ["a"]), n("BitwiseAnd", ["a", "mask"], ["b"]), n("Sub", ["b", "half"], ["y"])]
    raise ValueError(kind)


DOC = {"rnd": "round half up, shift right by {s}: floor((z + 2^{s1}) / 2^{s})", "rne": "round half to even, shift right by {s}",
       "rno": "von Neumann rounding, shift right by {s}: (z >> 1) | z[0]", "wrap": "two's complement wrap to {s} bits, a register of the processor"}


class Graph:
    def __init__(self):
        self.nodes, self.inits, self.functions, self.where, self.k = [], {}, {}, [], 0

    def const(self, v) -> str:
        name = f"c{'m' if v < 0 else ''}{abs(int(v))}"
        self.inits.setdefault(name, numpy_helper.from_array(np.array(v, dtype=np.int64), name))
        return name

    def shape(self, *v) -> str:
        name = "shape_" + "_".join(str(x).replace("-", "m") for x in v)
        self.inits.setdefault(name, numpy_helper.from_array(np.array(v, dtype=np.int64), name))
        return name

    @contextlib.contextmanager
    def at(self, *place):
        self.where += place
        try:
            yield
        finally:
            del self.where[len(self.where) - len(place):]

    def raw(self, op: str, inputs, label: str = "", domain: str = "", **attrs) -> str:
        self.k += 1
        out = f"v{self.k}"
        self.nodes.append(h.make_node(op, list(inputs), [out], name="/".join([*self.where, f"{label or op.lower()}_{self.k}"]), domain=domain or None, **attrs))
        return out

    def node(self, op: str, *args, label: str = "") -> Word:
        return Word(self, self.raw(op, [a.name if isinstance(a, Word) else self.const(a) for a in args], label))

    def call(self, kind: str, s: int, z: Word) -> Word:
        f = f"{kind}{s}"
        if f not in self.functions:
            self.functions[f] = h.make_function(DOMAIN, f, ["z"], ["y"], _body(kind, s), [h.make_opsetid("", OPSET)], doc_string=DOC[kind].format(s=s, s1=s - 1))
        return Word(self, self.raw(f, [z.name], f, DOMAIN))


@contextlib.contextmanager
def symbolic():
    """The rounding functions that python/dct8 uses accept symbolic words."""
    def lift(kind):
        f = getattr(fixedpoint, kind)
        return lambda z, s: f(z, s) if not isinstance(z, Word) else z if s == 0 else z.g.call(kind, s, z)
    places = [(cordic2, "rnd"), (cordic2, "rne"), (processor, "rno"), (processor, "wrap")]
    kept = [getattr(m, k) for m, k in places]
    for m, k in places:
        setattr(m, k, lift(k))
    try:
        yield lift
    finally:
        for (m, k), f in zip(places, kept):
            setattr(m, k, f)


def one_pass(g: Graph, rows: str, cfg: Config) -> str:
    """The flow graph of the processor on a tensor [n, 8]; returns the tensor of the words Y0 ... Y7."""
    with g.at("input"):
        x = [Word(g, g.raw("Gather", [rows, g.const(n)], f"x{n}", axis=1)) << cfg.f_in for n in range(8)]
    ops = iter(fg.OPS)

    def unit(f, *a):
        with g.at(next(ops).name):
            return f(*a)
    y = fg.evaluate(x, bf=lambda p, q, st: unit(processor.bf, p, q, cfg.scale(st), cfg.w), mr=lambda p, q, k: unit(processor.mr, p, q, k, cfg))
    with g.at("output"):
        return g.raw("Concat", [g.raw("Unsqueeze", [w.name, g.shape(1)], f"Y{k}") for k, w in enumerate(y)], "words", axis=1)


def finish(g: Graph, words: str, scale: float, name: str, dims, doc: str, props: dict, x_doc: str, w_doc: str) -> onnx.ModelProto:
    with g.at("output"):
        real = g.raw("Mul", [g.raw("Cast", [words], "real", to=T.DOUBLE), "scale"], "scale")
        small = g.raw("Cast", [words], "int32", to=T.INT32)
    g.nodes += [h.make_node("Identity", [small], ["words"], name="output/words"), h.make_node("Identity", [real], ["dct"], name="output/dct")]
    g.inits["scale"] = numpy_helper.from_array(np.array(scale), "scale")
    shape = ["blocks", *dims]
    graph = h.make_graph(g.nodes, name, [h.make_tensor_value_info("x", T.INT32, shape, x_doc)],
                         [h.make_tensor_value_info("words", T.INT32, shape, w_doc), h.make_tensor_value_info("dct", T.DOUBLE, shape, "the same in units of the orthonormal DCT-II")],
                         initializer=[g.inits[k] for k in sorted(g.inits)], doc_string=doc)
    return assemble(graph, list(g.functions[k] for k in sorted(g.functions)), props)


def assemble(graph, functions, props: dict) -> onnx.ModelProto:
    m = h.make_model(graph, functions=functions, opset_imports=[h.make_opsetid("", OPSET), *([h.make_opsetid(DOMAIN, 1)] if functions else [])], ir_version=IR,
                     producer_name="dct8", producer_version="2.0.0", doc_string=graph.doc_string)
    h.set_model_props(m, {"repository": REPO, "doi": evidence.PAPER["doi"], "license": "MIT", **{k: str(v) for k, v in props.items()}})
    return m


def configuration(e: dict):
    """The Config or Config2D of an entry of vectors/manifest.json."""
    from dct8.dct2d import Config2D
    p, mode = e["params"], e["mr_mode"]
    if e["kind"] == "dct8":
        return Config(p["B_IN"], p["W"], p["G"], (p["SS1"], p["SS2"], p["SS3"]), mode)
    one = lambda s, b: Config(b, p[f"W_{s}"], p[f"G_{s}"], tuple(p[f"SS{i}_{s}"] for i in (1, 2, 3)), mode)                      # noqa: E731
    return Config2D(one("ROW", p["B_IN"]), one("COL", p["W_ROW"]), p["OUT_W"], p["OUT_FRAC"])


def processor_graph(name: str, e: dict) -> onnx.ModelProto:
    cfg, g = configuration(e), Graph()
    props = {"vector_set": name, "rotations": MODE[e["mr_mode"]], "latency_clocks": e["first_out_cycle"], **e["params"]}
    what = f"Bit-accurate {'8 x 8' if e['kind'] == 'dct2d' else '8-point'} memory-based DCT processor, {MODE[e['mr_mode']]}. Every word equals that of the Verilog. "
    with symbolic() as lift:
        g.nodes.append(h.make_node("Cast", ["x"], ["x64"], name="input/int64", to=T.INT64))
        if e["kind"] == "dct8":
            words = one_pass(g, "x64", cfg)
            return finish(g, words, 1 / (SQRT8 * 2.0 ** cfg.e_out), name, [8], what + cfg.describe(), props, "samples x0 ... x7 of a block, signed 8 bits",
                          f"Y0 ... Y7, {cfg.w}-bit words of the output, 2 sqrt(2) 2^{cfg.e_out} times the DCT")
        swap = lambda v, label: g.raw("Transpose", [v], label, perm=[0, 2, 1])                                                  # noqa: E731
        rows = g.raw("Reshape", ["x64", g.shape(-1, 8)], "rows")
        with g.at("rows"):
            y = one_pass(g, rows, cfg.row)
        with g.at("memory"):                                 # the 64 words between the two passes
            y = g.raw("Reshape", [swap(g.raw("Reshape", [y, g.shape(-1, 8, 8)], "blocks"), "columns"), g.shape(-1, 8)], "columns")
        with g.at("columns"):
            y = one_pass(g, y, cfg.col)
        with g.at("output"):
            z = Word(g, swap(g.raw("Reshape", [y, g.shape(-1, 8, 8)], "blocks"), "transpose"))
            z = lift("rne")(z, cfg.out_shift) if cfg.out_shift >= 1 else z << -cfg.out_shift
            z = g.call("wrap", cfg.out_w, z)
        return finish(g, z.name, 2.0 ** -cfg.out_frac, name, [8, 8], what + cfg.describe(), props, "blocks of 8 x 8 signed 8-bit samples, row by row",
                      f"X[u][v], u vertical and v horizontal frequency, {cfg.out_w}-bit words with {cfg.out_frac} fraction bits")


def dct_matrix() -> np.ndarray:
    n = np.arange(8)
    c = np.array([[math.cos((2 * i + 1) * k * math.pi / 16) for i in n] for k in n]) / 2
    c[0] = math.sqrt(1 / 8)
    return c


def reference_graph(two_d: bool) -> onnx.ModelProto:
    c, dims = dct_matrix(), [8, 8] if two_d else [8]
    nodes = [h.make_node("MatMul", ["x", "Ct"], ["rows" if two_d else "dct"], name="rows" if two_d else "dct")]
    if two_d:
        nodes.append(h.make_node("MatMul", ["C", "rows"], ["dct"], name="columns"))
    name = "dct2d_reference" if two_d else "dct8_reference"
    g = h.make_graph(nodes, name, [h.make_tensor_value_info("x", T.DOUBLE, ["blocks", *dims])], [h.make_tensor_value_info("dct", T.DOUBLE, ["blocks", *dims])],
                     initializer=[numpy_helper.from_array(c.T.copy(), "Ct")] + ([numpy_helper.from_array(c, "C")] if two_d else []),
                     doc_string=f"Orthonormal {'8 x 8' if two_d else '8-point'} DCT-II in double precision, the reference of every accuracy figure.")
    return assemble(g, [], {})


def manifest() -> dict:
    return json.loads((ROOT / "vectors" / "manifest.json").read_text(encoding="utf-8"))


def graphs() -> dict:
    return {**{n: processor_graph(n, e) for n, e in manifest().items()}, "dct8_reference": reference_graph(False), "dct2d_reference": reference_graph(True)}


def same_graph(a: onnx.ModelProto, b: onnx.ModelProto) -> bool:
    """Equal in every node and name; constants in double precision may differ in the last bits (another math library)."""
    x, y = ({t.name: numpy_helper.to_array(t) for t in m.graph.initializer} for m in (a, b))
    a2, b2 = onnx.ModelProto(), onnx.ModelProto()
    a2.CopyFrom(a), b2.CopyFrom(b)
    for m in (a2, b2):
        del m.graph.initializer[:]
    return a2 == b2 and x.keys() == y.keys() and all(x[k].dtype == y[k].dtype and np.allclose(x[k], y[k], rtol=1e-14, atol=1e-15) for k in x)


def vector_set(name: str, e: dict) -> tuple[np.ndarray, np.ndarray]:
    dims = (8,) if e["kind"] == "dct8" else (8, 8)
    return tuple(np.loadtxt(ROOT / "vectors" / f"{name}_{k}.txt", dtype=np.int32).reshape(-1, *dims) for k in ("in", "out"))


def runners() -> dict:
    """name -> f(model, x): words.  The evaluator of the onnx package, and ONNX Runtime where it is installed."""
    from onnx.reference import ReferenceEvaluator
    out = {f"onnx {onnx.__version__}": lambda m, x: ReferenceEvaluator(m).run(None, {"x": x})}
    try:
        import onnxruntime as ort
        ort.set_default_logger_severity(3)
        out[f"ONNX Runtime {ort.__version__}"] = lambda m, x: ort.InferenceSession(m.SerializeToString(), providers=["CPUExecutionProvider"]).run(None, {"x": x})
    except ImportError:
        pass
    return out


def replay(models: dict) -> list[str]:
    """Every vector set through its graph; returns the failures."""
    bad = []
    for tool, run in runners().items():
        total = 0
        for name, e in manifest().items():
            x, want = vector_set(name, e)
            words, real = run(models[name], x)
            cfg = configuration(e)
            scale = 1 / (SQRT8 * 2.0 ** cfg.e_out) if e["kind"] == "dct8" else 2.0 ** -cfg.out_frac
            total += words.size
            if not (np.array_equal(words, want) and np.allclose(real, want * scale, rtol=1e-12)):
                bad.append(f"{tool}: {name}")
        print(f"{tool}: {total:,} words of {len(manifest())} vector sets, {'all equal' if not bad else 'FAILED ' + ', '.join(bad)}")
    return bad


# ============================================================================ HDF5
def table(rows: list[dict], keys=None) -> dict:
    """One dataset for each column."""
    keys = keys or list(rows[0])
    return {k: np.array([r[k] for r in rows]) if not isinstance(rows[0][k], str) else [r[k] for r in rows] for k in keys}


def content(models: dict) -> dict:
    """The tree of the HDF5 file: groups are dicts, "@" holds the attributes, leaves are arrays or lists of texts."""
    from make_animations import BLOCKS
    ev = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text(encoding="utf-8"))
    res = lambda n: json.loads((ROOT / "experiments" / "results" / f"{n}.json").read_text(encoding="utf-8"))                   # noqa: E731
    sch, cfg = schedule.build(), Config()
    tr = follow(BLOCKS, cfg)
    c = dct_matrix()
    cells = [f"{b}[{i}]" for b, i in CELLS]
    first = [w for w in tr.words.values() if w.block == 0]
    tree = {"@": {"title": "Low-power hardware-efficient memory-based DCT processor: model file", "paper": evidence.PAPER["citation"], "doi": evidence.PAPER["doi"], "repository": REPO,
                  "license": "MIT", "written_by": "scripts/make_models.py", "contents": "models/README.md explains every group"}}
    tree["transform"] = {"@": {"text": "rows k, columns n; effective: the linear map that the processor realises, without rounding"}, "dct": c}
    for mode in cordic2.MODES:
        r = recipes(Config(mr_mode=mode))
        eff = np.array([r[f"Y{k}"] for k in range(8)]) / SQRT8
        tree["transform"][f"effective_{mode}"] = eff
        tree["transform"]["@"][f"largest_difference_{mode}"] = float(np.abs(eff - c).max())
    tree["flow_graph"] = {"@": {"text": "the 17 operations; stage 1 ... 3 of a butterfly, angle k pi/16 of a rotation (0: none)"},
                          **table([{"operation": o.name, "unit": "butterfly" if o.unit == "BF" else "CORDIC", "input_1": o.ins[0], "input_2": o.ins[1], "output_1": o.outs[0],
                                    "output_2": o.outs[1], "stage": o.param if o.unit == "BF" else 0, "angle_k": o.param if o.unit == "MR" else 0} for o in fg.OPS])}
    jobs = [j for j in tr.jobs if j.block == 0]
    tree["schedule"] = {"@": {"text": "unit and clock of every operation for the block whose first sample arrives in clock 0; the next block follows 8 clocks later", "period": P, "latency": LATENCY},
                        **table([{"operation": j.op, "unit": j.unit, "clock": j.clock, "phase": j.clock % P} for j in jobs])}
    steady = np.full((P, len(CELLS)), "", dtype=object)
    for t in range(2 * P, 3 * P):
        for i, cell in enumerate(CELLS):
            w = tr.cells[t][cell]
            steady[t % P, i] = w.name if w else ""
    tree["memory"] = {"@": {"text": "the 19 places: IB input, BM butterfly buffers, MM memory bank, OB output buffer; occupancy: word in every place for the clocks 0 ... 7 of the "
                                    "steady state, as text separated by commas"},
                      "places": cells, "occupancy": [",".join(row) for row in steady],
                      "words": {"@": {"text": "every word of one block: its place, first clock in it, clock in which it is read, and the weights with which x0 ... x7 enter it"},
                                **table([{"name": w.name, "place": f"{w.cell[0]}[{w.cell[1]}]" if w.cell else "none, goes straight to BF0", "made_by": w.op or "input", "read_by": w.reader,
                                          "first_clock": w.born + (w.op == ""), "read_in_clock": w.used} for w in first]),
                                "weights": np.array([w.recipe for w in first])}}
    raw = np.array([[tr.cells[t][q].raw if tr.cells[t][q] else 0 for q in CELLS] for t in range(tr.clocks)], dtype=np.int32)
    tree["film"] = {"@": {"text": "the three blocks of animations/01_memory: word and value in every place in every clock (block 0: no word)", "word_length": cfg.w, "fraction_bits": cfg.f_in},
                    "samples": np.array(BLOCKS, dtype=np.int16), "value": raw,
                    "block": np.array([[tr.cells[t][q].block + 1 if tr.cells[t][q] else 0 for q in CELLS] for t in range(tr.clocks)], dtype=np.int8),
                    "word": [",".join(tr.cells[t][q].name if tr.cells[t][q] else "" for q in CELLS) for t in range(tr.clocks)],
                    "output": np.array([w.raw if w else 0 for w in tr.outputs[:tr.clocks]], dtype=np.int32), "output_valid": np.array([w is not None for w in tr.outputs[:tr.clocks]], dtype=np.int8)}
    tree["rotations"] = {"@": {"text": "Table 1: rotation by P = a + jb, then scale-down by four signed powers of two, listed as (shift, sign)"}}
    for mode in cordic2.MODES:
        rep = [{"k": r.k, "target_deg": r.target_deg, "realised_deg": r.realised_deg, "angle_error_rad": r.angle_err_rad, "gain": r.gain} for r in cordic2.analyze(mode)]
        tree["rotations"][mode] = table(rep)
    tree["rotations"]["table1"].update(a=np.array([cordic2.T1_P[k][0] for k in (1, 2, 3)]), b=np.array([cordic2.T1_P[k][1] for k in (1, 2, 3)]), scale_terms=np.array([cordic2.T1_K[k] for k in (1, 2, 3)]))
    acc = {"@": {"text": "sqnr: 20,000 random blocks, 8 points, best safe scaling for each word length; psnr: eight test images through the 8 x 8 processor, mean, against double precision"}}
    acc["sqnr"] = table([{"word_length": r["w"], "rotations": r["mode"], "sqnr_db": r["sqnr"], "rms_error": r["rms"]} for r in ev["accuracy_1d"]["rows"] if r["best"]])
    acc["psnr"] = table([{"word_length": r["w"], "rotations": r["mode"], "psnr_db": r["mean"]} for r in ev["accuracy_2d"]["rows"]])
    tree["accuracy"] = acc
    syn, pnr, hw = res("synthesis"), res("place_route"), evidence.PAPER["hardware"]
    pick = lambda r: {**r, "w": str(r["w"])}                                                                                   # noqa: E731
    tree["fpga"] = {"@": {"text": "synthesis and place_route: measured with open tools; paper: quoted from Table 2 of the paper, its own RTL; Vivado results of this RTL: not measured yet"},
                    "synthesis": {"@": {"tool": syn["tools"]["yosys"], "flow": syn["flow"]}, **table([pick(r) for r in syn["rows"]], ["design", "w", "mode", "arch", "lut", "ff", "carry4", "lut_ram", "dsp"])},
                    "place_route": {"@": {"tool": pnr["tools"]["nextpnr-himbaechel"]}, **table([pick(r) for r in pnr["rows"]], ["device", "design", "w", "mode", "arch", "mhz_median", "mhz_min", "mhz_max", "lut_sites", "ff", "slices"])},
                    "paper": {"@": {"status": "quoted, not measured here", "device": hw["device"], "tool": hw["tool"], "word_length": hw["wl"], **hw["table2"]}}}
    tree["vectors"] = {"@": {"text": "x: samples; words: every word of the processor; stim, expect: the streams of the test benches (stim: bit 8 valid, bits 7 ... 0 sample)"}}
    for name, e in manifest().items():
        x, y = vector_set(name, e)
        stream = lambda k: np.array([int(v, 16) for v in (ROOT / "vectors" / f"{name}_{k}.hex").read_text().split()], dtype=np.int32)      # noqa: E731,B023
        tree["vectors"][name] = {"@": {"rotations": e["mr_mode"], "latency": e["first_out_cycle"], **e["params"]}, "x": x.astype(np.int16), "words": y, "stim": stream("stim"), "expect": stream("expect")}
    tree["onnx"] = {"@": {"text": "the graphs of models/onnx, byte for byte"}, **{n: np.frombuffer(m.SerializeToString(deterministic=True), dtype=np.uint8) for n, m in models.items()}}
    return tree


def write_h5(path: Path, tree: dict) -> None:
    import h5py

    def put(g, d):
        for k, v in d.get("@", {}).items():
            g.attrs[k] = v
        for k, v in d.items():
            if k == "@":
                continue
            if isinstance(v, dict):
                put(g.create_group(k), v)
            elif isinstance(v, list):
                g.create_dataset(k, data=v, dtype=h5py.string_dtype())
            else:
                g.create_dataset(k, data=v, **({"compression": "gzip", "shuffle": True} if v.nbytes > 1024 else {}))
    with h5py.File(path, "w", track_order=True) as f:
        put(f, tree)


def read_h5(path: Path) -> dict:
    import h5py

    def get(g):
        d = {"@": {k: v for k, v in g.attrs.items()}} if len(g.attrs) else {}
        for k, v in g.items():
            d[k] = get(v) if isinstance(v, h5py.Group) else list(v.asstr()[()]) if h5py.check_string_dtype(v.dtype) else v[()]
        return d
    with h5py.File(path, "r") as f:
        return get(f)


def differences(a, b, path: str = "") -> list[str]:
    """Paths at which two trees differ; numbers in double precision may differ in the last bits."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [f"{path}/{k}" for k in a.keys() ^ b.keys()] + [p for k in a.keys() & b.keys() for p in differences(a[k], b[k], f"{path}/{k}")]
    if isinstance(a, (str, list)) or isinstance(b, (str, list)):
        return [] if a == b else [path]
    if path.startswith("/onnx/") and path.endswith("_reference") or path.startswith("/onnx/") and a.shape == b.shape:
        return [] if same_graph(onnx.load_from_string(a.tobytes()), onnx.load_from_string(b.tobytes())) else [path]
    a, b = np.asarray(a), np.asarray(b)
    same = a.shape == b.shape and a.dtype.kind == b.dtype.kind and (np.allclose(a, b, rtol=1e-12, atol=1e-13) if a.dtype.kind == "f" else np.array_equal(a, b))
    return [] if same else [path]


# ============================================================================ index
def layout(tree: dict, depth: int = 0) -> list[str]:
    out = []
    for k, v in tree.items():
        if k == "@":
            continue
        pad = "    " * depth
        if isinstance(v, dict):
            out += [f"{pad}{k}/", *layout(v, depth + 1)]
        else:
            kind = f"text [{len(v)}]" if isinstance(v, list) else f"{v.dtype} [{' x '.join(map(str, v.shape))}]"
            out.append(f"{pad}{k:<{max(24 - 4 * depth, 12)}s} {kind}")
    return out


def index(models: dict, tree: dict) -> str:
    man = manifest()
    s = ["# Model files", "", "The processor as ONNX graphs and as one HDF5 file, for tools that read neither Python nor Verilog. Both are written by "
         "[`scripts/make_models.py`](../scripts/make_models.py) from the models, the schedule and the stored results.", "",
         "* [ONNX graphs](#onnx-graphs)", f"* [HDF5 file](#hdf5-file)", "* [Make and check them](#make-and-check-them)", "",
         "## ONNX graphs", "",
         "A graph is the arithmetic of the processor, operation by operation: 12 butterflies and 5 rotations with all roundings and word lengths. It returns the words of the Verilog, bit for bit. "
         "Node names begin with the operation of the flow graph (`S0` … `W3`), as in [the film of the flow graph](../animations/README.md#2-seventeen-operations-on-three-units), so "
         "[Netron](https://netron.app) shows the same structure.", "",
         "| Graph | Processor | Rotations | W | Safe scaling | Nodes | Size |", "|---|---|---|---:|---|---:|---:|"]
    for n, m in models.items():
        size = f"{m.ByteSize() / 1000:.0f} kB"
        if n in man:
            e = man[n]
            p, two = e["params"], e["kind"] == "dct2d"
            w = f"{p['W_ROW']} / {p['W_COL']}" if two else str(p["W"])
            ss = " / ".join("".join(str(p[f"SS{i}{x}"]) for i in (1, 2, 3)) for x in (("_ROW", "_COL") if two else ("",)))
            what = "8 × 8" + (f", {p['OUT_FRAC']} fraction bits" if two and p["OUT_FRAC"] else "") if two else "8 points"
            s.append(f"| [`{n}`](onnx/{n}.onnx) | {what} | {'Table 1' if e['mr_mode'] == 'table1' else 'CORDIC-II'} | {w} | {ss} | {len(m.graph.node)} | {size} |")
        else:
            s.append(f"| [`{n}`](onnx/{n}.onnx) | {'8 × 8' if '2d' in n else '8 points'}, exact DCT in double precision | – | – | – | {len(m.graph.node)} | {size} |")
    s += ["", "Input `x`: samples as int32, `[blocks, 8]` or `[blocks, 8, 8]`. Output `words`: the words of the processor (int32). Output `dct`: the same in units of the orthonormal DCT (double). "
          f"The rounding steps are functions of the domain `{DOMAIN}`: `rnd` half up, `rne` half to even, `rno` von Neumann, `wrap` two's complement; the number is the shift or the width.", "",
          "```python", "import numpy as np, onnxruntime as ort", 's = ort.InferenceSession("models/onnx/dct8_t1_w14.onnx")',
          's.run(["words"], {"x": np.array([[12, -7, 100, 3, -128, 127, 0, 45]], dtype=np.int32)})', "# [[1216, -321, 905, -829, -2304, 1031, 3228, -1737]]", "```", "",
          "## HDF5 file", "", f"[`{H5}`]({H5}) holds the numbers and tables of the processor in ten groups.", "", "| Group | Content |", "|---|---|"]
    s += [f"| `{k}` | {v['@']['text']} |" for k, v in tree.items() if k != "@"]
    s += ["", "```python", "import h5py", f'with h5py.File("models/{H5}") as f:', '    f["memory/places"].asstr()[()]          # IB[0], BM[0] ... OB[4]',
          '    f["film/value"][12]                    # the 19 words in clock 12 of the film', '    f["memory/words/weights"][()]          # how x0 ... x7 enter every word', "```", "",
          "```matlab", f"h5read('models/{H5}', '/transform/effective_table1')'      % the matrix that the processor realises", f"h5disp('models/{H5}', '/schedule')", "```", "",
          "<details><summary>All groups and datasets</summary>", "", "```", *layout(tree), "```", "", "</details>", "",
          "## Make and check them", "", "```bash", 'pip install -e "python[test,models]"', "make models          # writes the files and this page",
          "make models-check    # builds them again and compares; every vector set through the graphs", "```", "",
          f"The check runs the {sum(e['n_expect'] for e in man.values()):,} words of the [nine sets of vectors](../vectors/README.md) through the graphs, in the evaluator of the `onnx` package and in ONNX Runtime. CI does this on every push."]
    return "\n".join(s) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare with the committed files, write nothing")
    a = ap.parse_args()
    models = graphs()
    for m in models.values():
        onnx.checker.check_model(m, full_check=True)
    if replay(models):
        return 1
    tree = content(models)
    page = index(models, tree)
    if a.check:
        bad = [f"onnx/{n}.onnx" for n, m in models.items() if not (OUT / "onnx" / f"{n}.onnx").exists() or not same_graph(onnx.load(OUT / "onnx" / f"{n}.onnx"), m)]
        bad += [f"{H5}: {p}" for p in differences(read_h5(OUT / H5), tree)]
        bad += [] if (OUT / "README.md").read_text(encoding="utf-8") == page else ["README.md"]
        bad += [f"unknown file {p.name}" for p in (OUT / "onnx").iterdir() if p.stem not in models]
        print("models/: up to date" if not bad else "models/ differs, run python3 scripts/make_models.py: " + ", ".join(bad[:12]))
        return 1 if bad else 0
    (OUT / "onnx").mkdir(parents=True, exist_ok=True)
    for n, m in models.items():
        (OUT / "onnx" / f"{n}.onnx").write_bytes(m.SerializeToString(deterministic=True))
    write_h5(OUT / H5, tree)
    (OUT / "README.md").write_text(page, encoding="utf-8")
    print(f"models/: {len(models)} graphs, {H5} ({(OUT / H5).stat().st_size / 1e3:.0f} kB), README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
