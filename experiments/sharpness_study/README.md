# Sharpness study (December 2026)

Which measure, and which limit, tell a blurred image from a sharp one with few cells or a weak stain. The result is
the card "looks less sharp than the others" of the report page (`report_page_sharpness`). Run it again with
`python experiments/sharpness_study/study.py` (needs `scipy`; under a minute).

## Data

The 12 example images of the package, each cut in 4: 48 pieces of 196 x 196 pixels, 8 per condition and biological
repeat, 3 channels, so 144 pieces x channels. One piece at a time is changed and compared with the other 7. The
changed pieces are made by the script, not recorded by a microscope:

- *blur*: a Gaussian of 0.5, 1, 2, 3 or 6 pixels, then the noise of the camera is added again;
- *signal*: the brightness above the background is multiplied, the noise stays;
- *noise*: 2 or 4 times the noise;
- *cells*: only some of the cells stay; the others are filled with **drawn** background.

The other pieces of the group are ordinary, or all have a weak stain (0.1), a very weak stain (0.03) or 8 times the noise.

## The measure

| One piece is | `laplacian_variance` below 0.5, ordinary group | the same, weak group | `tenengrad` below 0.5, ordinary group | the same, weak group | new, ordinary | new, weak | new, very weak | new, noisy |
|---|---|---|---|---|---|---|---|---|
| unchanged | 9 | 7 | 4 | 12 | 0 | 0 | 0 | 0 |
| blur 0.5 px | 23 | 8 | 5 | 13 | 0 | 0 | 0 | 0 |
| blur 1 px | 118 | 20 | 32 | 24 | 4 | 3 | 3 | 4 |
| blur 2 px | 144 | 37 | 95 | 61 | 69 | 69 | 65 (1) | 68 |
| blur 3 px | 144 | 37 | 123 | 89 | 96 | 96 | 92 (3) | 96 |
| blur 6 px | 144 | 37 | 144 | 134 | 123 (4) | 122 (5) | 111 (18) | 123 (4) |
| signal x0.5 | 47 | 12 | 48 | 84 | 0 | 0 | 1 (6) | 0 |
| signal x0.25 | 102 | 17 | 129 | 121 | 0 | 0 (1) | 0 (71) | 0 |
| signal x0.1 | 131 | 17 | 144 | 127 | 0 | 0 (44) | 1 (93) | 1 (18) |
| signal x2 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| signal x4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| noise x2 | 3 | 0 | 4 | 1 | 0 | 0 | 0 (6) | 0 |
| noise x4 | 0 | 0 | 3 | 0 | 0 | 0 (1) | 1 (70) | 0 |
| 50% of the cells | 2 | 3 | 4 | 26 | 1 | 1 | 1 (2) | 1 |
| 25% of the cells | 4 | 7 | 12 | 52 | 1 | 2 | 3 (6) | 1 (2) |
| 10% of the cells | 11 | 10 | 29 | 69 | 1 | 4 (5) | 2 (25) | 3 (4) |
| 0% of the cells | 32 | 13 | 60 | 82 | 4 (6) | 6 (34) | 8 (59) | 5 (29) |

Pieces x channels named, of 144; in brackets those not compared, as they show almost nothing but noise.

- `laplacian_variance` and `tenengrad` of `image_qc.csv` are not good enough alone. They are divided by the brightness
  of the whole image, so a weaker stain or an empty field lowers them as a blur does. In a group with a weak stain,
  where the noise is most of the fine detail, `laplacian_variance` also misses most blurred images.
- `laplacian_variance / (normalized_variance * (1 - rho_16))` was tried too, at 0.35 (not in the script): it is silent
  on a weak stain in an ordinary group, but in a group with a weak stain it named 94 of 144 good pieces that were 4
  times brighter than the others, and 143 of 144 with a very weak stain.
- The new measure is `(rho_1 - rho_2) / (rho_1 - rho_16)`, from values that `image_qc.csv` already holds: how much the
  brightness changes over 1 to 2 pixels, as a share of the change over 1 to 16. Noise, gain and offset cancel.

## The limit

Pieces named in at least one channel, ordinary group:

| Limit | sharp: unchanged, brighter, dimmer, noisier (384) | sharp: fewer cells (192) | blur 0.5 px (48) | blur 1 px (48) | blur 2 px (48) | blur 3 px (48) | blur 6 px (48) |
|---|---|---|---|---|---|---|---|
| 0.7 | 16 wrongly named | 30 wrongly named | 6 found, 42 missed | 34 found, 14 missed | 47 found, 1 missed | 48 found, 0 missed | 48 found, 0 missed |
| 0.6 | 0 wrongly named | 15 wrongly named | 1 found, 47 missed | 16 found, 32 missed | 45 found, 3 missed | 48 found, 0 missed | 48 found, 0 missed |
| 0.55 | 0 wrongly named | 12 wrongly named | 0 found, 48 missed | 10 found, 38 missed | 42 found, 6 missed | 47 found, 1 missed | 48 found, 0 missed |
| **0.5** | 0 wrongly named | 6 wrongly named | 0 found, 48 missed | 4 found, 44 missed | 41 found, 7 missed | 45 found, 3 missed | 48 found, 0 missed |
| 0.45 | 0 wrongly named | 4 wrongly named | 0 found, 48 missed | 1 found, 47 missed | 34 found, 14 missed | 43 found, 5 missed | 48 found, 0 missed |
| 0.4 | 0 wrongly named | 2 wrongly named | 0 found, 48 missed | 0 found, 48 missed | 26 found, 22 missed | 39 found, 9 missed | 48 found, 0 missed |

**0.5** was chosen: a false alarm is the greater danger. No unchanged, brighter, dimmer or noisier piece is named, and
0.55 finds hardly more at 2 and 3 pixels but names twice as many pieces with few cells.

## What it does not show

- A blur of 1 pixel or less is mostly missed, at every limit without false alarms.
- Nuclei (`DNA`) have little fine detail: with that channel alone, a blur of 2 pixels was never found and one of 3
  pixels in 10 of 48 pieces.
- The pieces come from 12 images of one cell type and one microscope, and the 4 pieces of an image are alike. A real
  image out of focus is not a Gaussian blur. No colour (H&E) image, film or tissue was tried.
