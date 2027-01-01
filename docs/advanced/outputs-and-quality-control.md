# Outputs and quality control

After preprocessing you need to know whether the dataset is sound enough for analysis: which
problems stopped the run, which images deserve a second look, and which checks could not be made
with your design. This page explains the output folder, the three kinds of message, the record
of what the run did, and how a later tool takes the folder over. It follows
[Register your dataset](../usage.md#check-that-it-worked), which gives the short version.

## When you need this page

- A run stopped, or a later tool refused the output folder.
- A run finished with intensity warnings or notes, and you want to know what they mean.
- You want to record which images, settings and versions produced a dataset.
- You hand a registered dataset to another tool or another person.

## What you need

An output folder written by `preprocess_dataset` (or `run`, or the notebook), for example
`my_experiment_MorphoBricks_Preprocessing`, and the experiment folder it was made from, unchanged
since the run.

## What changes

Reviewing an output folder does not recompute histograms. Intensity checks can be recalculated
from the stored histogram table. Opening a dataset checks its recorded inputs, and may reread
source file contents for checksum verification.

Changes to recorded images, masks, the description, calibration or preprocessing settings may
require a new preprocessing run. See
[Register your dataset](../usage.md#change-the-settings).

## The output folder

| File | What it holds | Read by later tools |
|---|---|---|
| `plane_histograms.parquet` | One row per image plane, with a histogram of each channel and the plane's labels. Not written when every image is a Z-stack kept as a volume. | Yes ([the histogram table](histogram-table.md)) |
| `run_manifest.json` | What was read and with which settings: images and checksums, axes, image type, pixel sizes, check limits, versions. | Yes |
| `morphobricks.toml` | The published experiment description. | Yes |
| `mask_representation.json`, `mask_relationships.json` | The mask checks, after [mask validation](masks.md). | Yes |
| `experiment_design.csv` | The design derived from the description, for people to read. | No |
| `image_qc.csv` | Image quality measures, one row per plane and channel. Not written when every image is a Z-stack kept as a volume. | No |
| `discovery_report.json`, `.txt` | Every check and message of the last run, also when it stopped. | No |
| `report.html` | The report page: what the run recorded and checked, for people to read in a browser ([below](#the-report-page)). | No |
| `report_findings.json` | Every finding of the report page as data, for later tools: what to solve before conditions are compared, the others, and what was not checked. | Yes |
| `run_execution.json` | How the images were read (images at once, memory cap), and the limits of the report page. | No |
| `folder_order.toml` | The order of your folders, when you stated it. | No: the manifest holds the labels |
| `image_bank.json`, `image_bank/` | Only when you ask for it: the [image bank](#the-image-bank), a copy of your images with their outlines. | Programs that show or read single objects |
| `calibration.csv`, `ignored_masks.toml` | Your calibration statements and skipped mask types, if any. | Through the manifest |

Names such as `01` are text. Excel and a plain `pandas.read_csv` turn them into 1: read these columns
as text, e.g. `dtype={"condition": str, "biological_repeat": str, "technical_repeat": str, "position_id": str}`.

Each file is described in [every output file in detail](#every-output-file-in-detail); the
formats are in the [contract](contract.md).

## The image bank

The image bank is a second copy of your images, with the outlines of the objects, in one place and
one format. Other programs can then show or measure any object without the original files. It is
off unless you ask for it (`image_bank = true`, `--image-bank`, or the box in the notebook). Ask for
it once your masks are registered.

- **What is in it.** Each whole image with its raw pixel values, every channel, slice and time
  point, and its masks: one OME-Zarr image (version 0.5) per image, in the same folders as your
  experiment. Any program that reads OME-Zarr 0.5 opens them. `objects.parquet` says where each
  object is.
- **Space.** About as much as compressed originals. Slides and photographs stored as JPEG grow
  several times, because the copy loses nothing. The run says the size first, and stops before it
  reads anything when the disk has too little room.
- **Your images are only read.** They are never changed or moved.
- **An interrupted run** leaves no `image_bank.json`, so no program takes the bank for a whole one. Run again
  with the same option: the images already copied are kept. This also repairs a bank that lost a file.
- **Large masks of areas** (true or false, without object numbers) are numbered whole. If that needs
  more memory than the memory limit, the outlines of that mask are left out and a warning names it.
  The images and all other masks are there. Raise the memory limit and run again to add it.
- **After a change of images or masks**, run again with the option. Until then the bank is refused.

It needs zarr 3 (`pip install "morphobricks-preprocessing[zarr]"` on Python 3.11 or later). How to read it: [Python](python.md#reading-the-image-bank).

## The report page

Every completed run writes `report.html` in the output folder, whether it was started from the
notebook, Python or the command line. Open it in any web browser; it needs no network and no
other file, so you can send it to a colleague. The mask step writes it again with its results; while it runs, the page is marked as possibly
outdated.

The page asks 18 questions, in the order you would check an experiment: what was imaged, what to look at
first, whether the images were read with the right size, the channels, the Z step and time step, the
repeats and conditions, the light, then problems with individual images (focus, signal cut off, images
unlike the others, images that are there twice, films, Z-stacks), the masks and what they outline, what
was not checked, and the files and settings used. Questions about something your run does not have (films,
Z-stacks, masks, tissue) are left out, and "What was not checked?" says so.

Every section has the same parts: a short answer, at most one figure with its legend, **What to do** when
something was found, **This assumes**, and Details with everything else. Its mark says what was found:

| Mark | Meaning |
|---|---|
| Nothing to check | The check was made on every image and found nothing. It does not say that the data are good. |
| Please check | Something to look at. It is not an error, and nothing was left out or corrected. |
| Partly checked | Nothing found, but some images or some checks could not be made; the section says why. |
| Not checked | The check could not be made, for example with too few images or repeats. |

"What should I look at first?" lists the warnings, the most serious first, and says how many of them can
look like a difference between conditions. The page never says whether conditions can be compared: it
gives the number of biological repeats, and makes no test. When nobody described the repeats, it asks
whether the images come from separate patients, animals or cultures. Notes need nothing for most experiments,
such as a condition that may be the control when none is marked.

Two measures of brightness are used. **Middle brightness** is the median of all pixels of an image,
background included: an image with more cells is brighter even when each cell is stained the same.
**Brightest pixels** is the value that only the brightest 0.2 % of the pixels pass (the 99.8th
percentile).

Read it as a description, not a verdict:

- Each mask is drawn on the channel it follows best, chosen from the pixels: nuclei on the nuclear
  stain, whatever its name. The page says which channel and why. A mask that follows no channel clearly
  is not drawn on a channel that another mask follows, when there is another one.
- **"The outlines of … may not match the image"** means that no channel is clearly brighter or
  dimmer inside the outlines than outside in that image, although one is in most others. This is
  expected where the stain is absent (a negative control, a knock-out); otherwise the mask file may
  belong to another image. The check needs most masks of a kind to be right. Look at it before you measure. It is not a warning of the run: no exit code, table
  or exclusion depends on it. A mask that covers nearly the whole image cannot be judged this way,
  and outlines of another image that match by chance are not found, so look at the pictures too.
- A warning is a reason to look at the images; it is not an error and corrects nothing.
- "Not checked" beside a question means that an empty list says nothing about it:
  the focus and exchanged channels are not checked in Z-stacks kept in 3-D, and brightness, uneven light and one field
  twice only when all images are Z-stacks with the same number of slices.
  For a fluorescent stain, make a maximum projection, run preprocessing on it and read that page first; then go
  through the slices, as a projection can hide a lost one. For transmitted light, uneven light and the focus of
  a slice, a projection says nothing. Each movie is judged as a whole, and over time only its
  brightness is checked: a blurred or shifted time point is not seen. "What was not checked?" repeats
  what was not looked at. Debris, bleed-through, stitching (seams, empty tiles) and blur in only part of an image are never checked.
- "Not described" in place of a repeat means that nobody described one; `single` in the tables is the same.
- For colour images the details of the section on the signal give the level of the empty glass (255 is the highest value): the
  pictures are stretched for display, so glass looks white in them also where it is darker.
- The section on repeats and conditions names the settings (image size, pixel size, Z step, slices, time points) that no
  image of one condition shares with any image of another. Such a difference can look like an
  effect of the condition. Image size, slices and time points are named only when all images of a
  condition (two or more) have the same: slides, cores and crops do not. Its details list these settings and the brightness of each condition.
  It is a description: no limit is set and no test is made.
- A card names each channel whose **background** (darkest pixels) is at least 1.5 times brighter in
  one condition than in another, and brighter in every one of its images. Look up the exposure, the
  lamp or laser power and the gain. If they differ, do not compare brightness between these
  conditions.
- For **films**, a card shows the first, the middle and the last time point of up to 6 films (up to
  12 with more conditions), from as many conditions and repeats as possible, and the brightness at
  every time point; the other films are named. It says how much the brightest pixels change. A slow
  change can be a dye still entering the sample, bleaching or the biology: do not compare brightness
  between time points until you know. Play each film from start to end.
- **A time point darker than the one before and after** has a "Please check" card: its brightest
  pixels are below 85 % (`dark_time_point_limit`) of both neighbours, and the drop is at least 5
  times (`dark_time_point_steps`) the usual step of the film. Every film of 9 time points or more is judged, shown or not. Not found: two dark time points
  in a row, a dark first or last one, blur. In a projection, slices lost at other time points stay hidden:
  go through the original stacks. Films with a dark time point are shown first (up to 12), at that time
  point and the ones beside it. The limits are provisional, and nothing is left out.
- **A film that grows brighter or fades throughout** has a "Please check" card from 2-fold
  (`film_change_fold_limit`), between its
  first and its last three time points, when the brightness goes the same way through the film. The
  images cannot say whether a dye was still entering, the signal bleached or the biology changed.
- **Brightness cut off below the highest value of the files**: a 10-, 12- or 14-bit camera writes at most
  1,023, 4,095 or 16,383 into a 16-bit file. An image whose highest value is exactly one of these, with
  many pixels at it, is a warning of the section on the signal, whose details list the
  highest value of each channel. Images kept as Z-stacks are not looked at. Provisional.
- **Weak signal cut off at 0**: a card names images with 1 % or more of their pixels at exactly 0 and many
  just above it, and asks whether a part is empty, or was masked or stitched. Zeros with almost nothing just above
  them look filled in by a program: the details count them, without a warning. Provisional.
- **An image that is there twice**: the same file, the same pixels in another file (saved again, turned or
  mirrored), or the same field imaged twice. Those in two conditions or repeats come first. Films and
  colour images are only compared as files, Z-stacks as files and by their field. A repetitive staining or pattern (such as micropatterns) can make
  different fields look alike and trigger this flag, or hide a real pair among the false ones: look at the two pictures.
- **Focus**: an image with less than 60 % of the fine detail of the others of its repeat is named; with several
  channels, only when two of them or more are less sharp. A blur of about one pixel, or one that all images
  share, is mostly missed.
- **Images unlike the others**: at least 2 times brighter or dimmer, or outside the usual spread of their repeat
  in three questions or more (brightness, evenness, amount of stain, stain against background, texture). Those that
  stand out in one or two are in the details. Where more than half of the images of a repeat would be named, none
  is: what is usual there is not known, and the details say so.
- A tick names what was checked ("Looked for and not found: a film with a dark time point or a steady change of
  brightness (6 of 6 films)") and what was not. It never says that the images are right.
- **One image that changes its repeat**: when repeats differ less than the limit without an image that another
  check names, the difference is a note with a link to that image, and no warning about the repeat. The run
  still records it.
- **Channels that look exchanged** in half of the wells of a repeat or more: its other wells were probably imaged
  the same way, so they are listed too. Look at them before you correct anything. In fewer wells, the finding is
  about these wells only: a nearly empty well can look like it.
- The time points of one recording belong together: they are neither repeats nor separate images.
- Every fold includes the camera's offset and the background, so the true fold above the background
  is usually larger.
- Images whose names differ only in a time point (`embryo1_t001`, `embryo1_t051`; three or more
  in one folder) are time points of one recording. Those far from the others of their repeat are
  a note, not images that may be faulty: a sample changes with time. The run still records the
  warning for each.
- Images whose names differ only in a slice (`embryo1_z01`, `embryo1_z02`; three or more in one
  folder) are said to look like slices of one Z-stack. Each still counts as an image of its own, here and
  in the later programs: to keep a stack together, save it as one file.
- When the images do not have the same size, one card says whether they show the same area, in
  µm². If they do not, compare numbers and totals per area, not per image. Without the pixel size
  of every image, the card asks for it and speaks of pixels: the area is then not known.
- After the mask step, "Masks" says how many whole outlines (not cut by the image border) the middle
  image of each condition has. If the middle image of the run has 10 or more, a card names the
  images with fewer than 10. Check first whether the segmentation missed cells. If there really are
  few, keep the image: it can be an effect of the condition. Where an image has 10 outlines or more
  but the image border cuts them, the card says that the border is the likely cause. Every outline counts, however small,
  so many specks can hide an image that really has few.
- When an OME-Zarr mask (a label image) has chunks that are not stored, "Masks" names it and how
  many; the run's summary says the same. Writers usually leave out empty regions, and zarr reads
  them as the fill value, in a mask the background. A bad copy loses objects with them. For images
  the same finding is the warning `missing_zarr_chunks`; with pyramid levels, only for chunks the
  next level stores data for (they may be lost). The others are listed in "What was read from the files?".
- For time-lapse images, "What was read from the files?" lists the time between frames of each image, where the
  metadata give it (OME `TimeIncrement`, ImageJ `finterval`, the OME-Zarr scale of t) and, for
  an OME-TIFF with plane times, whether the frames are regular. An image without a recorded
  time is said plainly. Images or conditions whose times differ by more than 1 % are the
  warning `different_frame_intervals`; the run goes on. Some images with a time and some without
  is the warning `missing_frame_interval`. Frames are regular when every step is within 5 % of
  the mean step; a stated step that differs from the mean plane time by more than 1 % is a line.
- For Z-stacks, "What was read from the files?" lists the Z step of each image and where it is from, or says that none
  is recorded. Where an OME-TIFF gives the height of each plane (`PositionZ`), it says whether the
  planes are evenly spaced (every distance within 5 % of the mean) and whether the Z step agrees
  with them. Images or conditions whose Z steps differ by more than 1 % are the warning
  `different_z_steps`; the run goes on.
- "Uneven light and fixed shadows" (and "Light" in `discovery_report.txt`): from 30 images per biological repeat and channel, it
  says whether the same place of every image is darker: a fixed shadow (dirt in the light path)
  or uneven light (corners more than 20 % darker than the centre). It says how strong, in which
  channel, which corners or side are darker, and what to do: clean the light path for a shadow; for dark
  corners, have the alignment and the field stop checked, as cleaning does not cure them. A tilted
  sample, or one with a structure of its own, can look the same. When each repeat is one plate, such a shadow and the repeat cannot be
  told apart. It is an observation: no image is corrected or left out, and the run goes on. With 10 to 29
  images it only looks for strong uneven light (a corner more than 30 % darker than the centre,
  provisional) and says that shadows were not judged. When the corners look over 75 % darker there, it says
  that the light cannot be told from the sample. With fewer than 10 images or colour images it says "not assessed" and why. Pixel values
  are used as stored: a camera offset makes a shadow look weaker and can hide it. After a run that
  read only some of a repeat's images again, use `--mode full` to assess that repeat.
- For the mask of a Z-stack, "Objects" and the first table give the different labels in the whole
  stack. This is the number of objects only if a label keeps its number from slice to slice.
  "Counted once per slice", the relationships and `mask_relationships.json` count an object in
  each plane, then sum: one nucleus spans several planes and counts once in each. The page, the
  notebook and the `masks` command say so beside the number.
- For kept Z-stacks, a card names neighbouring slices with exactly the same pixels (empty slices are not
  counted), and "Masks" says how many objects are on the first or the last slice. From 10 % of a
  condition's objects they have a card: their volumes are too small. That is normal when a part of a
  thicker sample was imaged on purpose.
- **The slices of kept Z-stacks** are compared by their signal: the brightest pixels (99.8th percentile) above the
  middle pixel. A card names slices with less than 40 % (`dark_slice_limit`) of the signal of the same slice at the
  time points before and after (without time: of the slices above and below); Z-stacks whose first or last slice
  has 50 % (`stack_end_limit`) or more of the signal of the brightest slice, so that a part of the sample may lie
  outside; Z-stacks whose signal grows or fades 2-fold (`depth_change_fold_limit`) or more from the first to the
  last slices; and slices with 1 % or more of their pixels at the highest value or cut off at 0. Loss of signal with
  depth is only seen when the sample fills the Z-stack.
- **The sum of the slices**: when all images of a run are kept Z-stacks with the same number of slices, the slices of each (of a film: those of
  its middle time point) are added up while they are read. The light, the brightness of repeats and conditions,
  the images unlike the others and the same field twice are then checked on these sums, with the limits
  for plane images. A sum grows with the number of slices, so Z-stacks of different depth are not compared. The
  focus is not judged: in a sum the slices out of focus hide a blur. The sums are not saved, and there
  is no row for them in the tables.
- **Films that move**: a card names films whose picture lies 8 % (`film_move_limit`) of the side of the image or
  more away from the first time point, for films of single planes and of Z-stacks. A sample that grows, or cells
  that all go one way, look the same as a stage that drifts. Another card names time points with exactly the
  pixels of an earlier one.
- **Order of imaging**: when the files hold the time they were taken, a card names repeats of 40 images or more
  whose brightness changes 1.5-fold (`imaging_order_fold_limit`) or more from the first to the last images. Without
  times, "What was not checked?" says so. A program that saved the files again may have changed the time.
- In a run that keeps Z-stacks, "Z-stacks" lists the size, the planes, the Z step and its source of each,
  and says that every plane was read. Histograms, normalization and quality measures are not
  computed for them, so the other sections say what they leave out. The two pictures of a Z-stack
  (one plane and the maximum projection) are for orientation only. If you delete `report.html`,
  the mask step cannot make them again: run preprocessing again.
- The table "Saturated pixels in every image" ("Which images need a look?") lists shares below the limit of
  the warning too. They are shares of all pixels, the empty background included.
- Channel identity is the consistency of typical brightness patterns, not proof of what was imaged.
- The QC measures, the repeats' pooled intensities and the condition overview describe; nothing
  is tested, ranked or excluded. In the condition overview each biological repeat is one point,
  so a condition with more images does not weigh more.
- Mask validation checks the representation, not segmentation accuracy.
- The previews are selected examples, not representative images.

The page is a snapshot of the run whose manifest SHA-256 it names under "Which files and versions were used?"; it is not part of the
manifest, and later tools never read it. It shows paths relative to their folders, but file and
folder names and the previews can still identify an experiment. When the recorded outputs
cannot be verified, the page says so instead of showing findings.

## Three kinds of message

| Kind | Effect | Where you see it |
|---|---|---|
| Blocking error | The run stops and publishes nothing; earlier results are kept. | `result.issues`, the command's exit status, `discovery_report.txt` |
| Quality warning | The run completes; look at the images it names. | `result.intensity.warnings`, the printed report |
| Check not performed | The run completes; your design did not allow the check. | `result.intensity.notes`, the printed report |

<a id="failures"></a>

### Blocking errors

When a run stops, `discovery_report.txt` says why and what to do. Find common errors,
their fixes and the step to repeat in [Common dataset problems and how to fix them](troubleshooting.md).
An error stops the current publication; earlier published results are kept.
For an interrupted run, use `--remove-stale-lock` only once no run is active.

An interrupted run can resume from eligible intermediate results in the hidden folder
`.staging`, without recomputing unchanged histograms. Source files may still be read for
verification. Published results are replaced together, so a later tool reads one complete set.
Every refusal is in the [user guide, Reference G](user_guide.md#reference-g-every-message-code).

### Quality warnings

The intensity checks compare images, biological repeats and channels with each other. A warning
is a prompt to look at the images, not a verdict: it never changes a histogram, never excludes an
image and never stops a run. Preprocessing records histograms; it does not normalise intensities.

| Code | What it says | What to look at |
|---|---|---|
| `image_intensity_outlier` | An image lies far from the other images of its condition and biological repeat. | Focus, exposure, an empty field or debris. |
| `repeat_intensity_shift` | The brightest biological repeat of a condition is at least `repeat_fold_limit` times the dimmest. It does not say which of the two is unusual. | Staining, acquisition settings, the day's preparation; whether the same repeat differs in every condition. |
| `saturated_image` | More pixels than `saturation_limit` are saturated. | Exposure; saturated intensities cannot be recovered. |
| `saturated_signal` | More than 5 % (`saturated_signal_limit`) of the signal, the pixels above the image's own threshold, are saturated. A stain that covers little of the image can lose its brightest part while `saturated_image` stays silent. | Exposure; do not compare intensities in that image. |
| `tissue_mostly_lost` | A colour image has less than half (`lost_tissue_limit`) the tissue of the other images of its repeat. | Tissue torn off, folded or out of the field. |
| `nearly_all_tissue` | 95 % or more of a colour image is taken as tissue. | Right only without empty glass; else a white border, glare or uneven light counts as tissue. |
| `no_glass_found` | No clear area of empty glass was found in a colour image. | Its palest tissue may be left out as glass. |
| `glass_not_sure` | Much of a colour image is pure white, and a darker, even area was taken as the glass. | If the white is the glass, pale tissue is missing. |
| `no_intensity_spread` | An image has no intensity spread in a channel. | A blank or failed channel. |
| `channel_unlike_others`, `possible_channel_swap`, `ambiguous_channel_swap` | A channel does not look like the same channel elsewhere, or two channels look exchanged. | The channel order of that acquisition and your channel list. |
| `narrow_histogram_range` | A channel's central range (1st to 99.8th percentile) covers fewer bins than `min_central_bins`; only for histograms that are not exact. | The bit depth, the exposure and the `histogram_range` setting. |

For colour images (H&E), `image_intensity_outlier` and `repeat_intensity_shift` compare the stained
pixels, not the bare glass. The rules are in [contract §14.2](contract.md#142-the-part-that-holds-the-signal-signal_checks-version-1).

The limits are [settings](settings.md#intensity-quality-checks) and change only which warnings
are reported:

- `outlier_limit`: how many robust deviations an image may lie from the others.
- `min_images`: the fewest images an image comparison needs; smaller groups are not compared.
- `repeat_fold_limit`: how many times brighter than the dimmest the brightest biological repeat of
  a condition may be. Repeats are compared from 2 on, whatever `min_images` is, on the mean of
  their images' medians and of their 99.8th percentiles. The percentile matters for a stain that
  covers less than half of an image, such as nuclei: its median is background.

From which size the report page names something is set by the
[report page limits](settings.md#report-page-limits), such as `image_fold_limit` (2-fold).

`image_qc.csv` adds per-plane measures (foreground fraction, entropy, focus, neighbour
correlation, unevenness) for review only. A blank value means the measure is not defined for
that plane, never zero; `blank_reasons` says why.

### Checks not performed

Notes ending in `_not_assessable` name checks that could not be made: for example
`repeat_shift_not_assessable` when a condition has only one biological repeat with the
channel, or `image_outlier_not_assessable` when the images compared have no spread at all.
Groups with fewer images than `min_images` are simply not compared, without a note. Notes are not
warnings, and not a sign that all is well: the biological repeat is the unit of replication, and
more images of one repeat do not replace repeats. Compare such repeats by eye. To say that a
difference between conditions is reproducible, acquire at least 3 biological repeats per condition.

## Provenance

`run_manifest.json` is the record of a dataset: which images (with size, modification time and,
unless `verify_content` was turned off, SHA-256), which description, calibration and conversion
record (by checksum), which axes and pixel sizes with their source, which settings, and which
package versions. Keep the output folder with the experiment folder: a later tool refuses a
folder whose recorded inputs changed.

## Handing the dataset to a later tool

Give the output folder, not the experiment folder, to the next tool. It opens the folder with
`RunInputs.open(output_folder)`, which refuses a folder that is incomplete or whose inputs
changed, and reads the histogram table with `read_plane_histograms` from
`morphobricks_normalization` ([the histogram table in a later tool](histogram-table.md)). A
registered dataset can be reused by compatible tools while its recorded inputs remain current.
In restart mode, a rerun reuses eligible histograms; verification may still read source files.

## Quality checks and limitations

- A written output folder shows that the files were read and recorded as described; it does not
  show that the biological repeats are comparable. That remains your scientific judgement,
  informed by the warnings.
- No warning means only that no check found a difference beyond its limits, among the checks
  that could be made.
- Raising a limit hides warnings; it does not make images comparable.

## Every output file in detail

The default output folder is next to the experiment folder:
`/data/exp1` → `/data/exp1_MorphoBricks_Preprocessing`.

- **`plane_histograms.parquet`:** the intensity histograms of every image plane, with its
  experimental labels and channel IDs. The table contains one row per plane and stores each
  channel's histogram as lists of bin indices and counts. Later MorphoBricks tools read this
  file to calculate normalisation parameters without rereading the image pixels. Read it in
  Python with `read_plane_histograms()` (from `morphobricks_normalization`). The format
  (schema version 6) is defined in the [normalization brick's
  contract](https://github.com/CellMigrationLab/morphobricks-normalization/blob/main/docs/advanced/contract.md).
  From v0.10.0, this file replaces `plane_histograms.csv`. To update an older preprocessing
  run, run preprocessing again.
- **`image_qc.csv`:** one row per plane and channel with image QC metrics measured while the
  histograms are computed (no extra read): the share of the plane above its Otsu threshold
  (`foreground_fraction`; `otsu_separation` is about 0.64 for noise and for any dense field
  with one broad histogram peak, so it does not tell an empty field from content), the
  histogram's `entropy`, focus (`normalized_variance`, `tenengrad`, `laplacian_variance`,
  `local_focus_median`; `local_focus_p10` shows how much of the field holds content, not focus),
  the correlation of each pixel with its neighbours 1, 4 and 16 pixels away (structure size;
  `correlation_1` is about 0 for an empty field of camera noise and high when there is
  structure) and how uneven the field is (`tile_mean_cv`). They do not change when all
  intensities are multiplied by a constant (an 8-bit and a 16-bit copy give the same values),
  but a background offset does change the focus and unevenness values, so compare images that
  share their camera settings. They are for review only: nothing is excluded because of them. A
  blank value means the metric is not defined for that plane, never zero; the `blank_reasons`
  column says why for each (for example a plane of one value, or no pixel pair that far apart).
  Planes read in blocks are marked `read_in_blocks`; their values are the whole plane's (the
  same bytes for images of 8 or 16 bits), so the memory limit does not change them; a float
  image's can differ in the last digits. Definitions in [contract.md](contract.md) §19.
- **`experiment_design.csv`:** one row per biological-repeat folder of each condition: its
  repeat group, whether its condition is a control, its image and technical-repeat counts,
  and whether and when the repeat group was confirmed. Derived from the saved description and
  written by every run (and by *Check and save*); a record for people, never read back: later
  bricks take the pairing from the description. Format in [contract.md](contract.md) §12.
- **`run_manifest.json`:** what the run read and with which settings: labels, axis roles,
  the image type (and whether the channels are RGB colour samples), bin count, histogram
  range, memory limit, excluded images, the limits of the intensity checks, the planes with a
  narrow histogram range, package versions, the
  fingerprint of the experiment design (and of `calibration.csv`), and each image's position, size, modification time and pixel sizes with their source. Channel names and significant bits are recorded when the metadata
  provides them, and whether the image's planes were too large to read whole and are read
  in blocks. Format in [contract.md](contract.md) §9.
- **`discovery_report.json`** and **`discovery_report.txt`:** the report of the last run (or
  `check`, or the notebook's **Check folder**), written also when the run stops: its `status` (`stopped` or `written`), the
  SHA-256 of the manifest it describes, the folders, conditions, repeats and positions, the
  channels, each image's axes (and whether they come from the header or your
  confirmation) and pixel sizes with their source (the metadata, `calibration.csv`, or
  pixels as stated; or `uncalibrated`), the stated calibration, the design and image type, the masks,
  every message with its action, and what the run reused, recomputed and replaced, and
  why. It is for you to read; later bricks never use it.
- **`run_execution.json`** (each run that writes results, v0.10.1): how the images were read,
  not part of the results (owner decision 51): the number of images read at once and whether
  it was the default or yours, the memory cap and its source, the memory figure the default cap
  is half of (`available`, `physical` on macOS, or `unknown`), and why the default read one
  image at a time (`serial_reason`: `small_images` when the images are small enough that this is
  faster; for an image over the cap, also the images over it and the largest estimate). It names the SHA-256 of the manifest of its run (`manifest_sha256`); it is never in the manifest, and
  later bricks never read it.
- **`check_headers.json`** (notebook only): the image headers the last **Check folder** read,
  each with the fingerprint it was read at, so that reopening the output folder restores the
  check without reading unchanged images again (Reference D, *Coming back to earlier work*). It is a
  cache: delete it and the next restore reads every header; later bricks never read it.
- **`calibration.csv`** (only when you state pixel sizes): your statements (Reference E, Stating
  pixel sizes). Runs read it and never change it.
- **`ignored_masks.toml`** (only when you skip mask types, v0.10.1): the mask types and
  OME-Zarr label images the runs leave out (`declare-masks --ignore`, Reference E). Runs read it and
  never change it; the manifest records it (`ignored_masks`), and a list changed after a run
  makes that run stale for later bricks until preprocessing runs again.
- **`ome_zarr/`**: written only by v0.3 runs that converted TIFF images to OME-Zarr. That
  option was removed in v0.4.0; such a folder is left as it is, and may be deleted.

- **`mask_representation.json`** (only from the `masks` command or the notebook's **Describe
  the masks**, and only when the output folder holds a published `morphobricks.toml`): which
  mask files the mask step checked against the representation the description declares, each
  with the fingerprint it had when read. A new or changed mask file is `not yet checked` until
  the step reads it again. A file of a `binary` mask must be stored as integers or true/false
  (never floats, even with whole values) and hold, over all its planes together, 0 and at most
  one other positive value; an all-zero file and a file with no 0 at all are accepted. A
  float file, a negative value, or two different positive values (also when each time point
  alone holds one) is reported as `R_MASK_CONTRADICTS_REPRESENTATION` (the command exits 1);
  such a file is not recorded as checked and is left out of `mask_relationships.json`.
  An `instances` or `parent_labels` (grouped labels) file is recorded as checked once the step
  has read it: pixels cannot prove either.

- **`mask_relationships.json`** (only from the `masks` command or the notebook's
  **Describe the masks**): each kind of mask, the
  relationship between every two kinds with its counts, and the hierarchy. The rules and
  thresholds are in [contract.md](contract.md) §15.

When masks are given, `run_manifest.json` also lists every image's masks (`masks`), with
each mask's axes and size (for example `TYX` and 50 x 512 x 512 for a mask per time point).

**Interrupted runs resume.** As soon as an image is read, its rows are kept in the
hidden folder `.staging` in the output folder. If the run is interrupted (a crash, a
stopped kernel, a lost Colab session, a computer switched off), run again with the same
settings: the images already read are not read again, as long as they are unchanged (same
size, time and, for OME-Zarr, the same files; unless the run opted out with
`--no-verify-content`, also the same SHA-256) and the settings that change rows are the same. The report lists them as `resumed`, and lists any rows it did not reuse with the
reason (`staged_discarded`). With Auto, several images are read at once, so an interruption
early in a run may leave fewer images already read to resume than reading one at a time would
(owner decision 35); the results are the same. A `full` run reuses none. After a killed run, remove its lock
first (`--remove-stale-lock`). Once a run has written its results, `.staging` is deleted.

**Results are switched in one step.** The new table, design, manifest and report are first
written into the hidden folder `.publish`; replacing `run_manifest.json` then makes them
the current results in one step, and the other files are moved into place. A run stopped
before that step leaves the earlier results exactly as they were; one stopped after it is
finished by the next run (or `check`, `masks`, `calibrate`). Later bricks always
read one whole set of results, old or new. If a file cannot be moved into place (for
example because another program has the table open on Windows), the run says so: close
that program and run again. If the record in `.publish` (`publication.json`) or
`run_manifest.json` is damaged or changed after the switch, nothing is discarded: the run
stops with `PublicationIncompleteError`, naming the folder, because `.publish` may hold the
only copy of the new results. This needs temporary disk space for the new outputs.

**Images that change during the run.** If an image changes or disappears while the run
checks or reads it (an acquisition or a copy still writing into the experiment), the run
stops with `source_changed_during_run` and publishes nothing. Wait until nothing writes to
the experiment, then run again: the images already read resume. Masks are checked the same
way: a mask that changes while the run checks its header, or at any time before the run
publishes its results (a segmentation still writing it), stops the run with
`mask_changed_during_check` or `mask_changed_during_run`, naming the mask and what changed,
and nothing is published. Unless content verification is turned off (`--no-verify-content`),
the masks' content is compared too.

Every output file gets the permissions a file you save yourself would get (your umask;
usually readable by everyone, writable by you), so colleagues can open the results in a
shared folder. A file that already exists keeps the permissions you gave it. Outputs
written by versions before v0.4.0 are readable by their owner only: make them readable
with `chmod a+r <output folder>/*`, or delete them before running again.

Only one run at a time can use an output folder: a run holds a lock file
(`.morphobricks-preprocessing.lock`) and a second run is refused (`output_locked`). If the
process is forcibly stopped, its lock stays; remove it with `--remove-stale-lock` once you
are sure no run is going on (`check`, `run`, `masks`, `calibrate` and `convert` take it). When the lock was left by a process on
this computer that is no longer running, the message says the lock looks stale; it is still
never removed without your request. `check` holds the lock
while it writes its report, `masks` (and **Describe the masks**) from before the first
mask is read until `mask_relationships.json` is written (a locked folder is refused before
any mask is read), and `calibrate` while it changes its file,
and are refused the same way. A stopped run leaves the last good results in place;
rerunning checks the table against the manifest and rebuilds a mismatched pair.
`mask_relationships.json` is removed by a `full` run and when the masks changed since it
was written; run the `masks` command (or **Describe the masks**) again.

## Complete example

Review a registered dataset: the intensity checks of its table, its provenance, its image quality
measures, and the dataset as a later tool opens it. It starts from the folder written on
[Register your dataset](../usage.md#your-first-analysis).

On the command line there is no command that only reviews an output folder: `run` prints the
intensity checks and writes `discovery_report.txt` (open it in a text editor). Running again
in restart mode can reuse eligible histograms while repeating the checks. Opening the dataset
as a downstream tool does is a Python operation, so this example is given in Python only.

<details>
<summary><strong>Python — Review an output folder</strong></summary>

<!-- example: review-output -->
```python
import csv
from pathlib import Path

import morphobricks_preprocessing as mp
from morphobricks_normalization import read_plane_histograms

out = Path("my_experiment_MorphoBricks_Preprocessing")

# 1. The intensity checks of the written table (the same report as result.intensity).
rows, report = mp.check_table(out / "plane_histograms.parquet")
for issue in report.warnings:  # prompts to look; they never change a result
    print(issue.code, issue.channel, issue.message)
for issue in report.notes:  # checks that could not be made
    print("not assessed:", issue.code, issue.channel)
print(report.conditions_with_few_repeats())  # conditions with one biological repeat

# 2. Provenance: what the run read, with which settings and versions.
manifest = mp.read_manifest(out / "run_manifest.json")
print(manifest.image_type, manifest.intensity_checks, manifest.versions)

# 3. Image quality measures, one row per plane and channel (for review only).
with open(out / "image_qc.csv", newline="", encoding="utf-8") as handle:
    qc = list(csv.DictReader(handle))
print(len(qc), "rows")

# 4. The handoff: open the dataset as every later tool does.
inputs = mp.RunInputs.open(out)
print(inputs.repeat_groups().groups)
histograms = read_plane_histograms(out / "plane_histograms.parquet")
print(len(histograms), "planes")
```

</details>
