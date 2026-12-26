#!/usr/bin/env python3
"""A photograph through the 8 x 8 processor, kept with 10, 6, 3 and 1 of 64 coefficients as in the paper.

    python3 demo/02_photograph.py                       # a cup of coffee (scikit-image, CC0)
    python3 demo/02_photograph.py --image my_photo.png
"""
from __future__ import annotations

import argparse

import numpy as np
from demo_tools import check, save, skip


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", help="any picture that Pillow can read")
    a = ap.parse_args()
    try:
        from PIL import Image
        from skimage import data
    except ImportError:
        skip('needs Pillow and scikit-image: pip install -e "python[test]"')
    from dct8 import Config2D, dct2d_image
    from dct8.dct2d import from_blocks, to_blocks
    from dct8.reference import dct_matrix
    rgb = np.asarray(Image.open(a.image).convert("RGB")) if a.image else data.coffee()
    g = np.floor(rgb.astype(float) @ (0.299, 0.587, 0.114) + 0.5).astype(int)
    g = g[: g.shape[0] // 8 * 8, : g.shape[1] // 8 * 8]
    c = dct_matrix(8)
    fixed = Config2D().to_real(dct2d_image(g))                              # the words of the processor
    exact = from_blocks(c @ to_blocks(g - 128.0) @ c.T, g.shape)              # double precision
    order = sorted(((u, v) for u in range(8) for v in range(8)), key=lambda p: (p[0] + p[1], p[1] if (p[0] + p[1]) % 2 == 0 else p[0]))
    back = lambda x: np.clip(np.round(from_blocks(c.T @ x @ c, g.shape) + 128), 0, 255)          # noqa: E731
    psnr = lambda p: float("inf") if (p == g).all() else 10 * np.log10(255 ** 2 / np.mean((p - g) ** 2.0))          # noqa: E731
    print(f"{g.shape[1]} x {g.shape[0]} pixels, W = 14 for the rows and 16 for the columns\n\nkept of 64   processor   exact DCT")
    tiles, worst = [g], 0.0
    for keep in (64, 10, 6, 3, 1):
        mask = np.zeros((8, 8))
        for u, v in order[:keep]:
            mask[u, v] = 1
        p, q = (back(to_blocks(x) * mask) for x in (fixed, exact))
        print(f"{keep:10d}   {psnr(p):6.2f} dB   {psnr(q):6.2f} dB")
        if keep < 64:
            tiles.append(p)
            worst = max(worst, abs(psnr(p) - psnr(q)))
    print()
    save("02_photograph.png", Image.fromarray(np.hstack(tiles).astype(np.uint8)))
    check("with 10, 6, 3 and 1 coefficients the processor is within 0.01 dB of the exact DCT", worst < 0.01)
    check("with all coefficients the picture comes back with more than 50 dB", psnr(back(to_blocks(fixed))) > 50)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
