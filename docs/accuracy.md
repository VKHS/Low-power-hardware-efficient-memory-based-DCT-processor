# Accuracy

How close the coefficients come to the exact DCT, for one block of eight samples, for photographs, and with only a few coefficients kept.

1. [Accuracy against word length](#1-accuracy-against-word-length)
2. [Few coefficients](#2-few-coefficients)

## 1. Accuracy against word length

All numbers below are measured on the bit-accurate model, which the RTL, HLS and
MATLAB implementations reproduce bit for bit. Full tables: [`results.md`](results.md).

![Accuracy versus word length](../figures/accuracy_wordlength.png)

* **(a) 1-D, random 8-bit inputs.** With Table 1 micro-rotations the SQNR levels off at
  45.72 dB (45.33 dB at W = 11, 45.72 dB from W = 14 on): the same flow graph evaluated
  in floating point with the realised rotation coefficients gives 45.72 dB, so the plateau
  is the angle and gain error of the three Gaussian integers (panel c: rotated outputs
  only). The CORDIC-II unit stays within 1.1 dB of the exact-rotation datapath up to
  W = 12 and reaches 71.68 dB at W = 16 (floating-point limit of its rotation set:
  71.86 dB).
* **(b) 2-D, eight test images.** PSNR of the processor's 2-D DCT against the
  IEEE-754 double-precision DCT (peak 255), both passes at word length W:

  | W | 8 | 10 | 12 | 14 | 16 |
  |---|---|---|---|---|---|
  | Table 1 micro-rotations | 34.6 dB | 47.3 dB | 59.3 dB | 67.5 dB | 70.1 dB |
  | CORDIC-II extension | 34.7 dB | 47.4 dB | 59.8 dB | 72.2 dB | 83.7 dB |
  | paper, Table 3 (BSD-100 images, as reported) | 6.02 dB | 17.01 dB | 32.60 dB | 43.24 dB | 56.51 dB |

  The test images differ (scikit-image samples here, BSD-100 in the paper), and Table 3
  does not state how its word length WL is split into integer and fraction bits. At
  each WL the ten rows of Table 3 lie within 1.08 dB of each other, so in that table the
  PSNR follows the word length (6.3 dB per bit for the proposed method); here it rises by
  6.2 dB (Table 1) and 6.3 dB (CORDIC-II) per bit between W = 8 and 12. Interpolated on
  the curves above, the PSNR of Table 3 at WL 16 and 14 is reached 4.5 to 4.7 bits
  earlier here; the paper's values at WL 12, 10 and 8 are below the W = 8 point.
  [`artifact/index.html`](../artifact/index.html) draws both on one scale.

## 2. Few coefficients

![Zonal compression](../figures/zonal_compression.png)

Zonal compression as in the paper (keep the first 10, 6, 3 or 1 zig-zag coefficients of
every 8×8 block) through the bit-accurate 2-D processor (W 14/16, Table 1): for all
eight test images and all four ratios the PSNR is within 0.002 dB of the
double-precision DCT.
