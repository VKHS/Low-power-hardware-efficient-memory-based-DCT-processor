"""The numbers that README.md quotes are those of the stored results; every link leads somewhere."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
R = {p.stem: json.loads(p.read_text()) for p in (ROOT / "experiments" / "results").glob("*.json")}
README = (ROOT / "README.md").read_text(encoding="utf-8")
FLAT = " ".join(README.split())


def row(name, **kw):
    return next(r for r in R[name]["rows"] if all(r.get(k) == v for k, v in kw.items()))


def test_table_of_the_fpga():
    import report_fpga as f
    same = f.front_page() == README
    assert same, "run: python3 scripts/report_fpga.py"


def test_results_belong_to_the_present_rtl():
    sys.path.insert(0, str(ROOT / "experiments"))
    import common
    for name in ("synthesis", "place_route", "floorplan", "rtl_exhaustive", "rtl_stress"):
        assert R[name]["rtl_sha256"] == common.rtl_digest(), f"run: python3 experiments/{name}.py"


def test_statements():
    from figs.connections import count
    c = count()
    assert f"The schedule needs {len(c['used_w']) + len(c['used_r'])} of these {len(c['all_w']) + len(c['all_r'])} connections" in FLAT
    a, b = (row("synthesis", design="8-point", w=14, mode="table1", arch=k)["lut"] for k in ("compact", "multi-port banks"))
    assert 2 * a < b and "less than half of the logic" in FLAT
    s = next(q for q in R["floorplan"]["configurations"] if q["name"] == "compact, W = 14")["slices"]
    assert f"the processor takes {s} slices, {100 * s / 3650:.1f} % of an XC7A25T" in FLAT
    n = sum(r["inputs"] for r in R["rtl_exhaustive"]["rows"])
    m = sum(r["words"] for r in R["rtl_stress"]["rows"])
    assert f"| {n:,} inputs | 0 |" in README and f"| {m:,} words | 0 |" in README
    assert not any(r["wrong"] for k in ("rtl_exhaustive", "rtl_stress") for r in R[k]["rows"])
    assert [r["every"] for r in R["rtl_exhaustive"]["rows"]] == [1] * 4 and [r["w"] for r in R["rtl_exhaustive"]["rows"]] == [8, 10, 12, 14]
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    assert f"| {sum(e['n_expect'] for e in man.values()):,} words each time | 0 |" in README
    ev = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text())
    assert f"**{len(ev['claims'])} claims**" in README
    assert all(r["netlist_simulation"] is not False for r in R["synthesis"]["rows"]) and sum(bool(r["netlist_simulation"]) for r in R["synthesis"]["rows"]) >= 10


def test_accuracy_table():
    ev = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text())["accuracy_2d"]["rows"]
    for mode, label in (("table1", "micro-rotations of Table 1 (default)"), ("cordic2x", "CORDIC-II unit (`MR_MODE = 1`)")):
        psnr = [next(r["mean"] for r in ev if r["mode"] == mode and r["w"] == w) for w in (8, 10, 12, 14, 16)]
        assert f"| {label} | " + " | ".join(f"{p:.1f} dB" for p in psnr) + " |" in README


def test_a_vivado_file_turns_the_red_row_into_numbers(tmp_path, monkeypatch):
    """A made-up file in the form of the template reaches its row and nothing else."""
    import report_fpga as f
    red = f.head_table(f.rows("synthesis"), f.rows("place_route"))
    assert red[-1].count("pending") == 5 and not any("pending" in ln for ln in red[:-1])
    made_up = {"device": "XC7A25T", "tool": "Vivado", "config": "test", "wl": 14, "lut": 701, "ff": 337, "dsp": 0, "fmax_mhz": 123.4, "power_mw": 77.0}
    monkeypatch.setattr(f, "measured", lambda: made_up)
    new = f.head_table(f.rows("synthesis"), f.rows("place_route"))
    assert new[:-1] == red[:-1] and new[-1] == "| this repository, `ARCH = 1`, Vivado, XC7A25T | 701 | 337 | 0 | 123 | 77 |"


DOCS = ["README.md", "demo/README.md", "rtl/README.md", "hls/README.md", "matlab/README.md", "vectors/README.md", "artifact/README.md", "experiments/README.md", "models/README.md", "docs/README.md",
        "docs/implementation.md", "docs/accuracy.md", "docs/fpga.md", "docs/clock_by_clock.md", "docs/results.md", "animations/README.md", "figures/README.md"]


@pytest.mark.parametrize("doc", DOCS)
def test_local_links_exist(doc):
    base = (ROOT / doc).parent
    text = (ROOT / doc).read_text(encoding="utf-8")
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text) + re.findall(r'(?:src|href)="([^"#]+)"', text):
        if "://" not in target:
            assert (base / target).exists(), f"{doc}: {target}"


def anchors(path: Path) -> set:
    """The anchors that GitHub gives to the headings of a Markdown file."""
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
    heads = [re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).replace("`", "").replace("*", "") for h in re.findall(r"^#+ (.+)$", text, flags=re.M)]
    return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}


@pytest.mark.parametrize("doc", DOCS)
def test_links_to_headings_exist(doc):
    base = (ROOT / doc).parent
    for target, anchor in re.findall(r"\]\(([^)#\s]*)#([^)]+)\)", (ROOT / doc).read_text(encoding="utf-8")):
        file = ROOT / doc if not target else base / target
        if "://" not in target and file.suffix == ".md":
            assert anchor in anchors(file), f"{doc}: {target}#{anchor}"
