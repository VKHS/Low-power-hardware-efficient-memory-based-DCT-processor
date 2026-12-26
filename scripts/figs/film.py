"""An MP4 and a GIF from a row of numbered pictures (ffmpeg; gifsicle, if installed, makes the GIF smaller)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

#: colours of an MP4 as every player expects them for this size (ITU-R BT.709)
COLOUR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def palette() -> list[str]:
    """At most 256 colours for a GIF of the animations: the plain ones exactly, and the steps between them for smooth edges and glows."""
    from . import colors as C
    plain = [C.GROUND, C.CARD, C.PANEL, C.mix(C.GROUND, C.PANEL, .5), C.EDGE, C.LINE, C.DOT, C.EMPTY, C.IDLE, C.AROUND, C.SLICE_EDGE, C.INK, C.TEXT, C.INK2, C.AMBER, C.AMBER_TEXT,
             C.CLOCK, C.CLOCK_TEXT, *C.FRAME, *C.FRAME_TEXT, *C.FRAME_SOFT, *C.FRAME_PALE, *C.PART, *C.KIND.values()]
    ramp = lambda a, b, n: [C.mix(a, b, i / n) for i in range(1, n)]                                                               # noqa: E731
    steps = [c for f in C.FRAME for c in ramp(C.CARD, f, 16) + ramp(C.GROUND, f, 8) + ramp(f, C.INK, 5)]
    steps += ramp(C.GROUND, C.INK, 14) + ramp(C.CARD, C.INK, 10) + ramp(C.GROUND, C.INK2, 6) + ramp(C.GROUND, C.AMBER, 7) + ramp(C.GROUND, C.LINE, 4) + ramp(C.PANEL, C.LINE, 3)
    steps += [f"#{g:02x}{g:02x}{g:02x}" for g in range(16, 256, 8)] + ramp(C.FRAME_SOFT[1], C.FRAME[2], 6) + ramp(C.FRAME_SOFT[0], C.FRAME[1], 6)
    out = list(dict.fromkeys(plain + steps))
    assert len(out) <= 256, len(out)
    return out


def encode(pictures: Path, rate: str, out: Path, colours: list[str] | None = None, gif_width: int = 960, gif_rate: str = "10") -> None:
    """``pictures`` is a pattern such as dir/%05d.png, ``out`` the name without its ending.  With ``colours`` also a GIF in these colours."""
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", rate, "-i", str(pictures), *map(str, a)], check=True)          # noqa: E731
    part = out.with_name(out.name + ".part.mp4")                         # renamed when complete, so a stopped run leaves no short film
    run("-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int+full_chroma_inp,format=yuv420p", "-r", "30", "-c:v", "libx264", "-preset", "slow", "-crf", "24", *COLOUR, "-movflags", "+faststart", part)
    part.rename(out.with_suffix(".mp4"))
    if colours:
        from PIL import Image
        pal, gif = pictures.with_name("palette.png"), out.with_suffix(".gif")
        im = Image.new("RGB", (16, 16), colours[0])
        im.putdata([tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in colours + [colours[0]] * (256 - len(colours))])
        im.save(pal)
        run("-i", pal, "-lavfi", f"fps={gif_rate},scale={gif_width}:-1:flags=lanczos[v];[v][1:v]paletteuse=dither=none:diff_mode=rectangle", gif)
        if shutil.which("gifsicle"):
            subprocess.run(["gifsicle", "-b", "-O3", "--no-warnings", str(gif)], check=True)
