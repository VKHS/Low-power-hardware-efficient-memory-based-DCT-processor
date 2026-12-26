"""The folders animations/ and figures/: complete, in order, up to date, and readable for everybody."""
import itertools
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from figs import colors as C  # noqa: E402

DRAWINGS = ["animations/01_memory.svg", "animations/02_flow_graph.svg", "animations/03_block_8x8.svg", "animations/04_artix7.svg",
            "figures/memory_map.svg", "figures/connections.svg", "figures/fpga_floorplan.svg", "figures/fpga_budget.svg"]


# ------------------------------------------------------------------------------------ order
def test_every_animation_has_its_files_and_nothing_else_lies_there():
    import make_animations as m
    want = {"README.md", "films.json"} | {f"{n}.{e}" for n, *_ in m.INDEX for e in ("mp4", "gif")} | {f"{n}.svg" for n, *_ in m.INDEX[:4]}
    assert {p.name for p in (ROOT / "animations").iterdir()} == want
    assert [n[:3] for n, *_ in m.INDEX] == ["01_", "02_", "03_", "04_", "05_"]


def test_every_figure_is_in_the_index():
    import make_figures as m
    listed = [name for _, rows in m.GROUPS for name, *_ in rows]
    assert sorted(listed) == sorted(m.FIGS)
    assert {p.name for p in (ROOT / "figures").iterdir()} == {f for _, rows in m.GROUPS for _, f, *_ in rows} | {"README.md", "social_preview.png"}


def test_indexes_are_up_to_date():
    import make_animations
    import make_figures
    assert (ROOT / "animations" / "README.md").read_text(encoding="utf-8") == make_animations.index(), "run: python3 scripts/make_animations.py"
    assert (ROOT / "figures" / "README.md").read_text(encoding="utf-8") == make_figures.index(), "run: python3 scripts/make_figures.py --index"


@pytest.mark.parametrize("which", ["memory", "graph", "silicon", "block"])
def test_drawings_are_up_to_date_and_the_films_show_them(which):
    import make_animations as m
    if which == "block":
        pytest.importorskip("skimage")
    name, scene = m.SCENES[which]()
    p = ROOT / "animations" / f"{name}.svg"
    same = p.read_text(encoding="utf-8") == scene.animated()              # not in the assert: pytest would compare a megabyte line by line
    assert same, "run: python3 scripts/make_animations.py"
    film = json.loads((ROOT / "animations" / "films.json").read_text())[name]
    assert film == {"seconds": round(scene.dur), "drawing_sha256": m.digest(p)}, "run: python3 scripts/make_animations.py --film"


@pytest.mark.parametrize("name", DRAWINGS)
def test_drawings_are_plain_svg_on_the_light_ground(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    root = ET.fromstring(text)
    assert root.tag.endswith("svg") and root.get("viewBox")
    assert "<script" not in text and "href=" not in text and "@import" not in text            # nothing to load, nothing to run
    assert "data-" not in text                                                               # the hooks of the player stay on the results page
    w, h = map(float, root.get("viewBox").split()[2:])
    big = [r for r in root.iter() if r.tag.endswith("rect") and float(r.get("width", 0)) > .9 * w and float(r.get("height", 0)) > .9 * h]
    assert [r.get("fill") for r in big] == [C.GROUND]


# ------------------------------------------------------------------------------------ colours
def linear(c):
    v = np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def contrast(a, b):
    x, y = sorted((float(linear(c) @ [.2126, .7152, .0722]) for c in (a, b)), reverse=True)
    return (x + .05) / (y + .05)


#: colour vision without red or without green cones (Machado et al. 2009)
SIGHT = {"normal": np.eye(3), "deuteranopia": np.array([[.367322, .860646, -.227968], [.280085, .672501, .047413], [-.011820, .042940, .968881]]),
         "protanopia": np.array([[.152286, 1.052583, -.204868], [.114503, .786281, .099216], [-.003882, -.048116, 1.051998]])}


def oklab(c, sight):
    lms = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]]) @ np.clip(sight @ linear(c), 0, 1)
    return 100 * np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]]) @ np.cbrt(lms)


def test_the_ground_is_light_and_neutral():
    r, g, b = (int(C.GROUND[i:i + 2], 16) for i in (1, 3, 5))
    assert min(r, g, b) > 240 and b <= max(r, g)                                              # near white, not blue


@pytest.mark.parametrize("ground", [C.GROUND, C.CARD, C.PANEL])
def test_text_and_marks_have_enough_contrast(ground):
    assert all(contrast(c, ground) >= 4.5 for c in (C.INK, C.TEXT, C.INK2, C.AMBER_TEXT, C.CLOCK_TEXT, *C.FRAME_TEXT))
    assert all(contrast(c, C.CARD) >= 3 for c in (C.AMBER, *C.FRAME, *C.PART[:6]))


@pytest.mark.parametrize("sight", SIGHT)
def test_frames_and_stages_differ_for_every_kind_of_sight(sight):
    for group, least in ((C.FRAME, 10), (C.PART[:6], 12)):
        d = {(a, b): np.linalg.norm(oklab(a, SIGHT[sight]) - oklab(b, SIGHT[sight])) for a, b in itertools.combinations(group, 2)}
        assert min(d.values()) >= least, min(d, key=d.get)


def test_no_colour_is_written_beside_the_palette():
    """The animated scenes take every colour from figs/colors.py, so one change reaches all of them."""
    for f in ("shelf.py", "folding.py", "block8x8.py", "silicon.py", "memory_map.py", "connections.py", "motion.py"):
        assert not re.search(r"#[0-9a-fA-F]{6}", (ROOT / "scripts" / "figs" / f).read_text(encoding="utf-8")), f
