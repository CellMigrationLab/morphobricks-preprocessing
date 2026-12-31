# Uneven light and fixed shadows: the light check

> **Current status (December 2026).** Implemented: `illumination.py` (the measure),
> `illumination_text.py` (the sentences), `run/light_step.py` (its place in a run) and
> `report_page_illumination.py` (the card of the report page). Definition version 2: since 24 December 2026 groups of 10 to 29
> images are judged for uneven light (section 4); from 30 images its values are those of version 1.

Asked by the owner on 22 December 2026, after a microscopist's audit of the reports: in two of
the three plates of the public JUMP set a fixed dark area lies at the same place in every image,
and the report said nothing. The check tells the user. It corrects nothing, excludes nothing,
gives no warning code and changes no exit code, table or manifest.

## 1. The measure

Dirt in the light path darkens the same place of every image; cells lie elsewhere in each. So
the usual (median) brightness at each place, over many images, shows the light and not the cells.
This is the idea of CellProfiler's illumination function over all images and of BaSiC
([Peng et al. 2017](https://doi.org/10.1038/ncomms14836)). The check keeps the idea and leaves
out the correction image.

1. Each channel plane is reduced to 64 x 64 tile means and divided by its median tile.
2. The pattern is the median over the images of a group, tile by tile.
3. A smooth surface is fitted to its logarithm (a polynomial of degree 4, without the tiles far
   from it). Its darkest corner over its centre is `darkest_corner`; under 0.80 is **uneven**.
4. What is left is local. One connected area over at least 0.5 % of the image and at least 10 %
   darker than the smooth surface is a **shadow**.
5. A finding must be there in all the images and in both halves of them (every second image).
   The halves also tell how much is chance: the 10 % rises to three times their disagreement
   when that is more (`shadow_limit`).

| Question | Choice | Why |
| --- | --- | --- |
| What is a group? | Biological repeat (as the description declares it), channel and image size | The run knows no plate or date of its own. When the repeat is the plate, the report says that shadow and repeat cannot be told apart. |
| Median or low percentile? | Median | It needs fewer images and is steadier; a low percentile mostly shows the camera's background where cells are sparse. |
| How few images? | 30; for uneven light alone 10, with a stricter limit | See the false alarms below, and section 4. |
| Time-lapse | One image: the median of its frames | The same cells at the same place in every frame are not a shadow. |
| One position saved as many images | Not assessed when bright fixed structure covers over 2 % of the image | The light cannot be told from the sample. |
| Colour images, kept Z-stacks, images under 128 pixels | Not assessed, with the reason | A brightfield image is bright where empty; a kept Z-stack has no histogram pass; the tiles get too small. |
| Tiles of one large image, tissue | Like any image, one image each | A tissue that always lies in the middle looks like uneven light; the text says so. |
| Masks | Not used | Not every run has them, and they are read in a later step. |

## 2. In a run

The tile means are summed from the blocks the histogram reads, so no pixel is read twice, and are
the same for any block size and number of workers. Each reduced channel is 8 KB and is held until
the run publishes: about 0.4 GB for 10,000 images of five channels, which `--max-ram` does not
count. Staged rows
(`.staging`) hold them too, so an interrupted run gives the values of an uninterrupted one.

A restart does not read unchanged images. A group in which nothing was read again and nothing
was added keeps the values of the earlier run's report. A group in which only some images were
read is **not assessed**, and the text says to run with `--mode full`. The same is said after
a stopped run or `check` has replaced the earlier report. To avoid this, the reduced images would
have to be a published file, which would change the contract of the run folder.

The values are the optional key `illumination` of `discovery_report.json`
([contract §9.2](../../advanced/contract.md)): one entry per group, and per repeat with a
finding one picture of 64 x 64 pixels (its most strongly marked channel). With nothing found, there is
one picture: that of the repeat and channel with the darkest corner.

## 3. What was measured (22 December 2026)

**JUMP Target2, three plates, 72 images each.** The two plates with a shadow are found, the third
is not.

| Plate | Shadow | Darkest corner over centre |
| --- | --- | --- |
| 2021_04_26 | none | 0.44 to 0.53 |
| 2021_06_07 | RNA 24 %, AGP 26 %, Mito 35 % darker | 0.42 to 0.53 |
| 2021_07_26 | DNA 29 %, ER 29 %, RNA 37 %, AGP 48 %, Mito 61 % darker | 0.42 to 0.52 |

In 2021_06_07 the shadow is also in ER, 17 % darker, but there it stays below the limit that the
disagreement of the halves sets (11.5 %, over too small an area), and in DNA it is too weak.

**False alarms.** Images without a shadow, 20 draws per channel: the clean plate with every
image shifted by a random amount (nothing can then be at a fixed place).

| Images | Fixed limit of 10 % | With the limit from the halves |
| --- | --- | --- |
| 30 | 0 to 30 % of the draws, by channel | 0 % |
| 45 | 0 to 10 % | 0 % |
| 72 | 0 % | 0 % |

**Cell density.** Drawn cells over an even light, and with a shadow of 30 % over 2.4 % of the
image; 16 draws. "Large" cells are about 14 % of the image side wide, "small" ones 7 %.

| Cells per image | Images | False alarms | Shadow found |
| --- | --- | --- | --- |
| 5 large, 20 small (sparse) | 30 | 0 % | 100 % |
| 20 large | 30 | 0 % | 94 % |
| 60 large (confluent, overlapping) | 30 | 6 % | 81 % |
| 60 large | 60 | 0 % | 100 % |
| 60 large | 150 | 6 % (1 of 16) | 100 % |
| 80 small | 30 and more | 0 % | 100 % |
| 300 small (confluent) | 30 | 0 % | 81 % |
| 300 small | 60 and more | 0 % | 100 % |

**How sure these rates are.** They are counts in few draws, not proven rates. With independent draws,
the upper 95 % limit (one-sided, exact binomial) is 17 % for 0 of 16 false alarms, 14 % for 0 of 20,
26 % for 1 of 16 and 22 % for 1 of 20. The draws use the same few images again, so the limits can be
wider still. The check finds what lies at the same place in the images; it cannot tell the light from
a sample that does.

**Limits of the check.** Pixel values are used as stored, and the report says so. An offset weakens
a shadow: one of 40 % on a signal of about 200 is reported as 41 % without an offset, 31 % with 100,
16 % with 500 and not at all with 1000 (independent review of #875). A shadow in 20 of 60 images is
not found, and one in 30 of 60 is reported as 15 % instead of 40 %. With 30 to 40 images and large
cells, a shadow of 25 % is often missed. A bright spot over 2 % of the image makes a group "not
assessed", and a border added to the images is reported as a shadow. Where
cells are few on an even background and the light is even, the pattern holds nothing: "not
assessed", not "nothing found". The 0.80 for uneven light is a convention; the limits rest on one
real set with shadows.

## 4. Uneven light with 10 to 29 images (24 December 2026)

Many experiments have fewer than 30 images per repeat. Corners are a large part of the image, so
uneven light shows with fewer images than a shadow does. Owner decision of 24 December 2026; the
limits are provisional and stand in `image_check_limits.py`.

- **Uneven** when the darkest corner is under 0.70 of the centre, in all the images and in both halves.
- **Shadows are not judged**: `shadow`, `shadow_area` and `shadow_depth` are null, and every text says so.
- **Under 0.25** the group is not assessed (`same_scene`): a sample that always lies in the middle, such
  as a round tissue core, looks like that. From 30 images this rule does not hold, as before.
- An earlier run's values are taken over from a version 1 report only for groups of 30 images or
  more. A smaller group says "not read again", with `--mode full` as the way to have it judged.

Measured on public images, with random draws of 10, 15, 20 and 29 images:

| Images | Named uneven |
| --- | --- |
| JUMP Target2, three plates, five channels (corners really 0.42 to 0.53) | all 3,600 draws |
| ECM experiment, all 17 images | named (0.59); there is no blank image to tell whether it is the light or the sample |
| The same set made even | 4 of 3,600 draws (3 of the 900 with 10 images); a limit of 0.80 named 3 % with 10 |
| Tissue fields of the whole slides CMU-1 and Hamamatsu-2, each colour as a channel | none of 720 draws |
| BBBC050 embryos, 11 time points saved as images | none: three of 14 embryos are large enough, all "cannot tell" |

The whole slides and the embryos were not used to choose the limits. No other set of fluorescence
images with several channels was at hand, so the limit rests on one set with really dark corners.
