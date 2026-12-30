# The H&E tissue mask rule

An opt-in helper writes a region mask of the tissue on a colour (RGB) H&E image: `tissue-mask`,
`workflow.generate_tissue_masks` and the notebook card. This page says **why the rule is as it is** and
**what is still to be checked**. The exact rule, the file, its lineage line and the refusals are in
[contract §15.3](../../advanced/contract.md#153-derived-region-masks-the-he-tissue-mask-spec-adr-0005-bm15);
how to use it is in [Masks](../../advanced/masks.md#he-tissue-masks).

The only rule is `he_tissue_v3` (v0.12.0), and it is **provisional**. The earlier rules `he_tissue_v1`
and `he_tissue_v2`, which also left out nuclei and red blood cells, were removed in v0.12.0 (owner, 24
December 2026); masks made with them are still read. Their design, their thresholds and the
evaluation on four images are in Git: `git show v0.12.0:docs/developer/design/he-tissue-mask.md` and
`he-tissue-mask-eval-pi.md` beside it.

## Sections that code and tests cite

| Cited as | Where it is now |
|---|---|
| design §1, the rule and its record | Below, and contract §15.3 |
| design §2 and §3: inputs, refusals, the file, the lineage line, the code identity, the retry | contract §15.3 |
| design §5, the notebook card | [Masks](../../advanced/masks.md#he-tissue-masks) |
| design §7, the tests | `tests/test_he_tissue_*.py`, `tests/he_tissue_tree.py` |
| design §9 P3, what a consumer must do | An all-zero region gives `empty_region`, never 0; a region is never taken as cells when no objects mask is given (`tests/test_he_tissue_consumer_gate.py`) |

## 1. The rule: `he_tissue_v3`

**Why (owner, 22 December 2026).** Two independent readers of the v0.12.0 reports found that the
mask called "tissue" leaves out the nuclei. Measured again on the seven Zenodo cores: v2 keeps 0.2
to 9.4 % of the dark pixels (red under 80 of 255), which are nuclei. Two causes:

1. **By design.** v1 and v2 answer the owner's request of 16 November 2026: a
   region for fibre measurements, which excludes nuclei and red blood cells. The component `nuclei`
   (`H >= 0.05`, dilated) holds nearly every dark pixel. The name, the documentation's "tissue
   region" and the kept share invite another use: the tissue area.
2. **A fault.** The background limit, `max(OD) < 0.08`, is above the density of pale stroma
   so v2 also calls stroma empty: 66 % of core 2B_G3 is background under v2, 29 % under v3.

**What established tools do** (read on 22 December 2026). All look for "darker or more coloured than
glass", smooth, and drop small pieces; none leaves out nuclei:

| Tool | Measure and threshold | Clean-up |
| --- | --- | --- |
| TIAToolbox `OtsuTissueMasker`, `MorphologicalMasker` | grey level, Otsu | small pieces removed, dilation |
| HistomicsTK `get_tissue_mask` | grey level (or hematoxylin), Gaussian, Otsu, repeatable | pieces under 500 px removed |
| CLAM `segmentTissue` | HSV saturation, 7 px median, fixed threshold 20 (or Otsu) | closing, small pieces and holes by area |
| HistoQC `LightDarkModule` | grey level on a thumbnail, configured limits, or Otsu | other modules |
| QuPath thresholder | a channel, Gaussian and threshold chosen by the user | small objects and holes |

**The rule (owner, 22 December 2026: "Yes, use 3.5 %", after seeing the pictures of the nine
images).** The bare glass is the largest narrow peak of brightness in the plane; a pixel is tissue when its
grey (`R + G + B`) is more than 3.5 % darker. Clean-up: the glass is opened by a disk of radius 2,
glass pieces under 800 px are given to the tissue, tissue pieces under 200 px to the glass. The exact
definition is contract §15.3. Differences from v2:

- no `nuclei` and no `red_cells` component;
- **one grey limit instead of an optical density per channel.** The grey of three channels is less
  noisy than its worst channel, so the limit can be nearer the glass without keeping glass;
- **another white.** v2's is the colour of the brightest 0.1 % of the pixels. On Hamamatsu-2 those
  are pink glare in the tissue, (238, 219, 230), while the glass is (221, 225, 219). v3 looks for a
  narrow peak in the histogram instead. The limits of "narrow" were chosen on 512 px crops of 1B_F3,
  2B_A6, 2B_G3 and CMU-1: glass varied by 0.4 to 4.8 %, the most uniform tissue by 4.6 %.
  A level under 30 % of the brightest is never the glass, so a black fill is not taken for it (it
  changed nothing in the nine images). Exact black, (0, 0, 0), is empty space: the filling of a
  stitched canvas. None of the nine images holds one such pixel. The step needs no look at the
  image border, so it stays exact on tiles; pieces under 800 px stay tissue;
- **pure white and a nearly white glass.** Pure white replaces a found peak only from 98 % of white
  (95 % at first: white filling then made the rule keep all of a glass of grey level 243 to 249,
  review of PR #865). No mask of the nine images or of their crops changed.

**What was tried and not taken.** An earlier form of v3 (never released) called a pixel glass when
its density was under 0.04 in every channel, against the median of the pixels at 95 % of the
brightest level or more: it lost more pale stroma, and a white border made it keep the glass. A
limit chosen per image by the triangle method, also with white added round the image, gave nearly the
same masks as the fixed 3.5 %, with more glass kept (0.56 and 1.03 % for the plain triangle) and
more to explain. The fixed limit is the same for every image, so masks compare.

It is one threshold per pixel after a colour found per image, so it uses the existing functions (the
joint histogram, the clean-up, both routes). Two steps are new:
`absorb_islands_smaller_than_px`, the existing piece removal on the complement, and
`fill_gaps_smaller_than_px`, the existing piece removal except on a mask that is glass everywhere
(without it a blank image under 800 px, such as 20 x 20, came out as all tissue). Both reach as far
as the piece removal. The all-glass case is exact on tiles: a context window under 800 px is the
whole plane, as the halo is 1002 px. The glass limit is 800 px, not v2's 1000, so that the steps
together reach no further than v2's clean-up (1002 px, against 1003) and need no more memory.

**Memory on whole slides (December 2026).** The two public slides did not fit the default budget of
1 GiB by tiles, even with one worker and under v2: the plan was 16 and 19 MiB over it, because the
inspection pictures and a read cache of 128 MiB came on top of the worker's 670 MiB. The plan now
shrinks the cache first, then takes fewer workers (contract §15.3); it never raises the budget.

**The two warnings.** `he_tissue_glass` looks for bare glass in the joint histogram: a narrow peak
whose colour hardly varies. On 512 x 512 crops of the seven cores and two slides, compared with
the whole image's mask, it found no glass in 60 of the 62 crops with at most 1 % glass, and
warned of 12 of the 410 with more than 30 %. Of the 27 crops where v3 loses more than 5 points of
tissue it warned in 25; the two missed are tissue from edge to edge in Hamamatsu-2. All nine whole images show glass. The share kept is warned of from
95 %: no crop with more than 10 % glass reached it.

**Measured** on the seven cores (2048 x 2048). "Dark" is red under 80. "Tissue" and "glass" are a
reference **drawn by hand by the author of the rule** (Claude) as polygons on eight 512 x 512 crops,
where the answer is plain to the eye. The limits were chosen while looking at some of these images
and 3.5 % after seeing all nine, so it is a check, not an independent validation. "SHG" is the share of the pixels with second-harmonic
signal (collagen, a separate image of the same core) that the mask keeps.

| Rule | Kept, by core (1B_D9, 1B_F3, 2B_A6, 2B_E9, 2B_G3, 2B_G5, 2B_H2) | Dark pixels kept | Tissue kept | Glass kept | SHG kept | Pieces, 7 cores |
| --- | --- | --- | --- | --- | --- | --- |
| `he_tissue_v2` | 47, 53, 44, 7, 30, 41, 38 % | 0.2-9.4 % | 56.0 % | 0.24 % | 72 % | 8212 |
| `he_tissue_v3` | 60, 73, 69, 16, 71, 62, 68 % | 100.0 % | 98.7 % | 0.50 % | 98 % | 99 |
| Otsu, grey level | 47, 67, 33, 11, 18, 24, 39 % | 100 % | 70.7 % | 0.12 % | 59 % | 12827 |
| Otsu, saturation | 23, 35, 12, 9, 12, 21, 34 % | 99.6-100 % | 53.2 % | 0.06 % | 36 % | 24887 |
| Otsu, mean OD | 11, 20, 12, 8, 5, 15, 30 % | 99.9-100 % | 36.1 % | 0.01 % | 19 % | 17440 |

Otsu's threshold separates the two largest groups of values, and in these cores those are dark and
pale tissue, not tissue and glass: it loses the stroma. That is why a plain standard method was not
taken. CLAM's fixed saturation threshold (after the white correction) kept 88.8 % of the tissue.

With the two slides (reduced copies; kept share 20 % of CMU-1 and 25 % of Hamamatsu-2), the drawn
tissue kept and glass kept were 98.9 and 0.41 % on the four images used to choose the glass finder,
98.5 and 0.62 % on the five others. **The second pair is only a partial check on held-out images**: the
finder was fixed before they were used, but the 3.5 % was chosen after all nine had been seen.

**Known faults.** In a plane without bare glass the palest tissue is taken as glass: the worst such
crop (2B_G3) loses 38 points. Glass more than 3.5 % darker than the glass found is kept: a stitched
tile about 4 % darker is kept whole, with no warning (a second narrow peak can also be tissue, so
it is no sure sign). Uneven light keeps glass: a linear fall of 8 % across the image added 8 to 24
points to the kept share of four of the nine images (2B_A6, 2B_G3, CMU-1, 2B_E9) and little to the
others; 15 % fails on most. **The uterine
lumen of Hamamatsu-2 is kept whole**: it is empty, but 4.5 % darker (median) and pinker than the
outside glass, and holds 0.32 % of the image (about 1.3 % of the kept area). A limit of 5 % would
leave out 61 % of it and one of 7 % 86 %, but at 7 % core 2B_G3 falls from 71 to 56 % kept and the drawn
tissue from 98.7 to 96.1 %. Under uneven light v3 is worse than the density limit it replaces (up to 3 points at
8 %), the price of a limit nearer the glass. Gaps and lumens under 800 px count as tissue, and more
narrow gaps are lost than before (one crop of 2B_H2 is kept to 99 %). Very pale stroma still has
small holes. Hairs, dust over 200 px and cover-slip dirt are kept (CMU-1), and so would be **pen
marks**: no test image has any, so no pen rule was written. A white border or fill is harmless with
clear glass; without it the white is taken as the glass. Sizes are pixels, so the clean-up is finer
on a slide at 0.25 um a pixel than at 0.5.

Tests: `tests/test_he_tissue_v3.py`.

## Decisions that hold

- **One fixed rule, no options per call** (owner, 16 November 2026). Another number is another rule ID.
  Nothing is tuned per image. The complete rule and its SHA-256 are in every lineage line.
- **Sizes are in pixels.** No pixel size is read or used.
- **Freezing makes a new mask, never a relabelled one.** `status` is in the hashed rule record: the
  frozen rule is another record and needs a new mask ID. A provisional mask stays as it is.
- **The result is a region, never cells.** It is declared `binary`. In memory nothing marks it as a
  region: a caller who passes the array as labels gets one object.
- **It never runs by default**, changes no image and no normalization value, and needs the optional
  `he-mask` extra. Colour maths is normalization's, never copied.
- **Pictures of the four private test images are not kept in this repository** (owner, 17 November 2026).

## Before the rule is frozen

The owner's acceptance criteria of 16 November 2026 were written for `he_tissue_v1`, against a
proof-of-concept rule that also leaves out nuclei. They do not fit `he_tissue_v3` as they stand, and no
independent validation of v3 has been made. What holds: the criteria are written before the
evaluation, at least two scanner vendors are used, and tiles are drawn at random with a recorded seed.
Public slides chosen for it:

| Set | Vendor, model | Stain | Source | Licence |
| --- | --- | --- | --- | --- |
| A. `CMU-1.svs` | Aperio (model not stated by the source) | not stated in OpenSlide's index | OpenSlide test data, `https://openslide.cs.cmu.edu/download/openslide-testdata/Aperio/CMU-1.svs`, SHA-256 `00a3d54482cd707abf254fe69dccc8d06b8ff757a1663f1290c23418c480eb30` | CC0-1.0 (OpenSlide `index.json`) |
| B. Zenodo 4550300 bright-field TMA cores | Aperio CS2 Digital Pathology Scanner (Leica Biosystems), 40x, per the source paper (Keikhosravi et al. 2020, *Commun. Biol.* 3:414, doi 10.1038/s42003-020-01151-5, "Imaging systems"); not in the record's metadata | H&E (source paper) | `https://zenodo.org/records/4550300` | CC-BY-4.0 (Zenodo record) |
| C. `Hamamatsu-2.ndpi` | Hamamatsu NanoZoomer S20MD (file header `Product=C16300-21MDEU`), 2026 | H&E (OpenSlide `index.json`) | OpenSlide test data, `https://openslide.cs.cmu.edu/download/openslide-testdata/Hamamatsu/Hamamatsu-2.ndpi`, SHA-256 `76ae0bc685c177bf008ad9d8a5aa7af85df4f257bb328c654825b5d9a7868396`, credit Hamamatsu | CC0-1.0 (OpenSlide `index.json`) |
