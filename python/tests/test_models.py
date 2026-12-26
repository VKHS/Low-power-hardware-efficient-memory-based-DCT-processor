"""The files in models/: equal to a rebuild, the words of the processor, and the memory contents of the trace."""
import csv
import sys
from pathlib import Path

import numpy as np
import pytest

onnx = pytest.importorskip("onnx")
h5py = pytest.importorskip("h5py")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import make_models as M  # noqa: E402

from dct8.dct2d import dct2d_fixed_batch  # noqa: E402
from dct8.processor import dct8_fixed_batch  # noqa: E402


@pytest.fixture(scope="module")
def models():
    return M.graphs()


def words(model, x):
    from onnx.reference import ReferenceEvaluator
    return ReferenceEvaluator(model).run(["words"], {"x": x.astype(np.int32)})[0]


def test_files_equal_a_rebuild(models):
    assert {p.stem for p in (M.OUT / "onnx").iterdir()} == set(models) == {*M.manifest(), "dct8_reference", "dct2d_reference"}
    for n, m in models.items():
        same = M.same_graph(onnx.load(M.OUT / "onnx" / f"{n}.onnx"), m)
        assert same, f"{n}: run python3 scripts/make_models.py"
    tree = M.content(models)
    assert M.differences(M.read_h5(M.OUT / M.H5), tree) == []
    same = (M.OUT / "README.md").read_text(encoding="utf-8") == M.index(models, tree)
    assert same, "run: python3 scripts/make_models.py"


def test_every_vector_set_runs_through_its_graph(models):
    assert M.replay(models) == []


@pytest.mark.parametrize("name", list(M.manifest()))
def test_random_blocks_give_the_words_of_the_model(name, models):
    e = M.manifest()[name]
    cfg, two = M.configuration(e), e["kind"] == "dct2d"
    x = np.random.default_rng(7).integers(-128, 128, (200, 8, 8) if two else (400, 8))
    assert np.array_equal(words(models[name], x), (dct2d_fixed_batch if two else dct8_fixed_batch)(x, cfg))


@pytest.mark.parametrize("function,wrong", [("rno1", "r"), ("rnd8", "half"), ("rne3", "bit")])
def test_a_wrong_rounding_function_is_noticed(models, function, wrong):
    """Control: one changed constant or operand in one rounding function changes words of the vector set."""
    m = onnx.ModelProto()
    m.CopyFrom(models["dct8_t1_w10ss"])
    f = next(f for f in m.functions if f.name == function)
    if wrong == "r":                                         # floor instead of von Neumann rounding
        f.node[-1].input[1] = "q"
    else:
        node = next(n for n in f.node if n.output[0] == wrong)
        node.attribute[0].t.CopyFrom(onnx.numpy_helper.from_array(np.array(0, dtype=np.int64)))
    x, want = M.vector_set("dct8_t1_w10ss", M.manifest()["dct8_t1_w10ss"])
    assert not np.array_equal(words(m, x), want)


def test_nodes_carry_the_names_of_the_flow_graph(models):
    from dct8 import flowgraph as fg
    places = [n.name.split("/") for n in models["dct8_t1_w14"].graph.node]
    assert {p[0] for p in places} == {"input", "output"} | {o.name for o in fg.OPS}
    places = [n.name.split("/") for n in models["dct2d_t1"].graph.node]
    assert {p[1] for p in places if p[0] == "rows"} == {p[1] for p in places if p[0] == "columns"} == {"input", "output"} | {o.name for o in fg.OPS}


def test_the_film_in_the_hdf5_file_is_the_table_of_the_chapter():
    """Word, block and value of all 19 places in every clock, against docs/clock_by_clock.csv."""
    with h5py.File(M.OUT / M.H5) as f:
        places, names = f["memory/places"].asstr()[()], [r.split(",") for r in f["film/word"].asstr()[()]]
        block, value, unit = f["film/block"][()], f["film/value"][()], 2.0 ** f["film"].attrs["fraction_bits"]
        assert f["fpga/paper"].attrs["status"].startswith("quoted")
    with (ROOT / "docs" / "clock_by_clock.csv").open(encoding="utf-8") as c:
        rows = list(csv.DictReader(c))
    assert len(rows) >= len(names) == 40 and len(places) == 19
    for t, want in enumerate(names):
        for i, q in enumerate(places):
            assert rows[t][f"{q} word"] == want[i] and rows[t][f"{q} block"] == (str(block[t, i]) if want[i] else "")
            assert not want[i] or abs(float(rows[t][f"{q} value"]) - value[t, i] / unit) < 1e-9
