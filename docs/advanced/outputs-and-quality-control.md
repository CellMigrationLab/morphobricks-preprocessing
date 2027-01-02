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
| `folder_order.toml` | In the next release: the order of your folders, when you stated it. | No: the manifest holds the labels |
| `calibration.csv`, `ignored_masks.toml` | Your calibration statements and skipped mask types, if any. | Through the manifest |

The columns of the tables: [Output tables](../output-tables.md). The other files:
[every output file in detail](#every-output-file-in-detail) and the [contract](contract.md).

## The report page

Every completed run writes `report.html` in the output folder, whether it was started from the
notebook, Python or the command line. Open it in any web browser; it needs no network and no
other file, so you can send it to a colleague. The mask step writes it again with its results; while it runs, the page is marked as possibly
outdated.

The page asks 20 questions, in the order you would check an experiment: what was imaged, what to look at
first, whether the images were read with the right size, the channels, the Z step and time step, the
repeats and conditions, the light, then problems with individual images (focus, signal cut off, images
unlike the others, images that are there twice, films, Z-stacks), the masks, their outlines and how
they fit together, what was not checked, and the files and settings used. Questions about something your run does not have (films,
Z-stacks, masks, tissue) are left out, and "What was not checked?" says so.

Every section has the same parts: the answer as a list (its last line says what was not assessed), at most one figure with its legend, **What to do** when
something was found, **This assumes**, and Details with everything else. Its mark says what was found:

| Mark | Meaning |
|---|---|
| Nothing found | The check was made on every image and found nothing. It does not say that the data are good. |
| Please check | Something to look at. It is not an error, and nothing was left out or corrected. |
| Partly checked | Nothing found, but some images or some checks could not be made; the section says why. |
| To know | What the section shows is not judged: a difference between conditions can be your result. |
| Not checked | The check could not be made, for example with too few images or repeats. |

"What should I look at first?" lists the warnings, the most serious first. Each says where it is (conditions,
biological repeats, channels, masks) and in how many of the images, and the list ends with what could not be
assessed, and why. It says how many warnings can look like a difference between conditions. The page never says whether conditions can be compared: it
gives the number of biological repeats, and makes no test. When nobody described the repeats, it asks
whether the images come from separate patients, animals or cultures. Notes need nothing for most experiments,
such as a condition that may be the control when none is marked.

Two measures of intensity are used. **Median intensity** is the median of all pixels of an image,
background included: an image with more cells has a higher one even when each cell is stained the same.
**Brightest pixels** is the value that only the brightest 0.2 % of the pixels pass (the 99.8th
percentile).

The table names what each question checks and what to remember. The [report page
limits](settings.md#report-page-limits) give the sizes from which something is named; "This assumes" on
the page says the rest.

| Question on the page | What is checked, and what to remember |
|---|---|
| Were all my images read, with the right size? | Images that could not be read, pixel sizes, image sizes. Images of different size: compare numbers per area, not per image. Files that differ only in a slice number (`embryo1_z01`, `embryo1_z02`) count as separate images: save a stack as one file. |
| Are the channels tagged correctly? | Channels that look exchanged. This compares the intensity and texture of each channel with the other biological repeats; it does not prove what was stained. |
| Are the Z step and time step the same in all imaging units? | Steps that differ by more than 1 %, or are not recorded. |
| Are the repeats of each condition alike? | Each biological repeat divided by the mean of the other repeats of its condition, in seven measures. A large difference in intensity, or a repeat less sharp than the others, is a warning: look up staining, exposure, lamp or laser power and gain. Details has one plot for each measure, with a point for every image. |
| Do the conditions differ within a repeat? | Each condition divided by the mean of the other conditions of the same biological repeat, or by its control there when one is marked (a condition without one is then named as not compared); of two conditions, the first is divided by the second. These differences are shown, never a warning. What is checked is whether a recorded setting differs between conditions. Conditions that share no repeat are not compared: conditions and repeats cannot then be told apart. |
| Is the light even across the image? | The same place dark in every image: dirt in the light path, or dark corners. Judged from 30 images per repeat and channel; from 10 to 29 only strong uneven light is named. |
| Is every image in focus? | Images with less than 60 % of the fine detail of the others of their repeat; with several channels, only when two or more are less sharp. A blur that all images share is missed. |
| Is the signal too bright or cut off? | Saturated pixels, brightness cut off at a camera limit below the highest value the file can hold, and weak signal cut off at 0. |
| Which images are unlike the others? | One value for each image: how far it is from the others of its repeat, in ten measures together, where 1 is the usual image. Named above 2.5. Some good images are always named, and blur, a small bright speck or a whole condition that is wrong are not seen by it. |
| Is any image there twice? | The same file, the same pixels, or the same field imaged twice. Repetitive patterns can look like a pair: look at both pictures. |
| Are my films good from start to end? | Dark time points, and films that fade, brighten or move. A growing sample looks the same as a drifting stage. Play each film yourself: a blurred time point is not seen. |
| Are my Z-stacks complete? | Dark or identical slices, signal that continues at the first or last slice, and signal that changes with depth. |
| Was the tissue found well? | Colour images only: images with much less tissue than the others of their repeat, and images that are nearly all tissue or show no clear glass. Whether the edge of the tissue is right is not checked. |
| Do the masks belong to these images? | Whether the image is brighter or dimmer inside the outlines (masks). No difference is normal where the stain is absent, such as in a knock-out; otherwise the mask may belong to another image. It does not judge the segmentation. Each mask has a tab with its outlines on one image of each condition (up to 12 conditions). |
| Does every object have an outline? | For each mask, the area of the bright stain divided by the area inside the outlines, as the median of each condition: a condition with a high value, where another has a low one, may have objects without an outline. Also an unusual number of outlines, images with few whole outlines, and objects cut by the border or by the first or last slice. If there really are few cells, keep the image: it can be an effect of the condition. |
| How do the masks fit together? | With two masks or more: which mask lies inside which, objects without a partner (cells without a nucleus), and objects for which no parent could be chosen. It is a suggestion from the overlap of the outlines. |

- A check of single images shows its value for every image, with the limit as a dashed line, also when
  nothing is found.
- Debris, bleed-through, stitching and blur in only part of an image are never checked.
- Every fold includes the camera's offset and the background, so the true fold of the signal is usually
  larger.
- Z-stacks kept in 3-D have no histograms and no focus check. Brightness and light are checked on the
  sum of their slices, only when all images are Z-stacks with the same number of slices. A sum grows with the number of slices.
- A representative image is the one whose quality measures, in all its channels, lie nearest to the median of
  its condition. It is not chosen by eye. The other pictures are selected examples.
- In the mask of a Z-stack, "Counted once per slice" counts one nucleus in every slice it spans.
- After a run that read only some images of a repeat again, use `--mode full` to assess the light.
- If you delete `report.html` of a run with Z-stacks, run preprocessing again: the mask step cannot make
  their pictures.

The page is a snapshot of one run; later tools never read it. It shows paths relative to their folders, but file and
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
| `image_unlike_others` | An image is more than 2.5 times as far from the other images of its condition and biological repeat as the usual image of the run is from its own: brightness, unevenness, amount of stain, contrast and texture together, in the channel named. Compared from 4 images on. | Focus, exposure, an empty field or debris; or the sample itself. |
| `repeat_intensity_shift` | The brightest biological repeat of a condition is at least `repeat_fold_limit` times the dimmest. It does not say which of the two is unusual. | Staining, acquisition settings, the day's preparation; whether the same repeat differs in every condition. |
| `saturated_image` | More pixels than `saturation_limit` are saturated. | Exposure; saturated intensities cannot be recovered. |
| `saturated_signal` | More than 5 % (`saturated_signal_limit`) of the signal, the pixels above the image's own threshold, are saturated. A stain that covers little of the image can lose its brightest part while `saturated_image` stays silent. | Exposure; do not compare intensities in that image. |
| `tissue_mostly_lost` | A colour image has less than half (`lost_tissue_limit`) the tissue of the other images of its repeat. | Tissue torn off, folded or out of the field. |
| `nearly_all_tissue` | 95 % or more of a colour image is taken as tissue. | Right only without empty glass; else a white border, glare or uneven light counts as tissue. |
| `no_glass_found` | No clear area of empty glass was found in a colour image. | Its palest tissue may be left out as glass. |
| `glass_not_sure` | Much of a colour image is pure white, and a darker, even area was taken as the glass. | If the white is the glass, pale tissue is missing. |
| `no_intensity_spread` | An image has no intensity spread in a channel. | A blank or failed channel. |
| `channel_unlike_others`, `possible_channel_swap` | A channel does not look like the same channel elsewhere, or two channels look exchanged. | The channel order of that acquisition and your channel list. |
| `narrow_histogram_range` | A channel's central range (1st to 99.8th percentile) covers fewer bins than `min_central_bins`; only for histograms that are not exact. | The bit depth, the exposure and the `histogram_range` setting. |

For colour images (H&E), `image_unlike_others` and `repeat_intensity_shift` compare the stained
pixels, not the bare glass. The rules are in [contract §14.2](contract.md#142-the-part-that-holds-the-signal-signal_checks-version-1).

The limits are [settings](settings.md#intensity-quality-checks) and change only which warnings
are reported:

- `outlier_limit`: how many robust deviations the number of outlines of an image may lie from the others.
- `min_images`: the fewest images in which the sharpness, outlines and channels of an image are compared.
- `repeat_fold_limit`: how many times brighter than the dimmest the brightest biological repeat of
  a condition may be. Repeats are compared from 2 on, whatever `min_images` is, on the mean of
  their images' medians and of their 99.8th percentiles. The percentile matters for a stain that
  covers less than half of an image, such as nuclei: its median is background.

From which size the report page names something is set by the
[report page limits](settings.md#report-page-limits), such as `background_fold_limit` (1.5-fold).

`image_qc.csv` adds per-plane measures (foreground fraction, entropy, focus, neighbour
correlation, unevenness) for review only, and the median, the 99.8th percentile (brightest
pixels) and the 1st percentile (background) of the intensity. A blank value means the measure is not defined for
that plane, never zero; `blank_reasons` says why.

### Checks not performed

Notes ending in `_not_assessable` name checks that could not be made: for example
`repeat_shift_not_assessable` when a condition has only one biological repeat with the
channel.
In groups with fewer than 4 images no image is compared with the others; the printed summary says how many images.
Notes are not
warnings, and not a sign that all is well: the biological repeat is the unit of replication, and
more images of one repeat do not replace repeats. Compare such repeats by eye. You need
at least 3 biological repeats per condition to compare conditions; having 3 does not by itself show that
a difference is reproducible.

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

- **`plane_histograms.parquet`**, **`image_qc.csv`** and **`experiment_design.csv`**: every column, with
  its unit, is on [Output tables](../output-tables.md).
- **`run_manifest.json`:** what the run read and with which settings: labels, axis roles,
  the image type (and whether the channels are RGB colour samples), bin count, histogram
  range, memory limit, excluded images, the limits of the intensity checks, the planes with a
  narrow histogram range, package versions, the
  fingerprint of the experiment design (and of `calibration.csv`), and each image's position, size, modification time and pixel sizes with their source. Channel names and significant bits are recorded when the metadata
  provides them, and whether the image's planes were too large to read whole and are read
  in blocks. Format in [contract.md](contract.md) §9.
- **`discovery_report.json`** and **`discovery_report.txt`:** the report of the last run (or
  `check`, or the notebook's **Looks right: read all image headers**), written also when the run stops: its `status` (`stopped` or `written`), the
  SHA-256 of the manifest it describes, the folders, conditions, repeats and positions, the
  channels, each image's axes (and whether they come from the header or your
  confirmation) and pixel sizes with their source (the metadata, `calibration.csv`, or
  pixels as stated; or `uncalibrated`), the stated calibration, the design and image type, the masks,
  every message with its action, and what the run reused, recomputed and replaced, and
  why. It is for you to read; later bricks never use it.
- **`run_execution.json`** (each run that writes results, v0.10.1): how the images were read,
  not part of the results: the number of images read at once and whether
  it was the default or yours, the memory cap and its source, the memory figure the default cap
  is half of (`available`, `physical` on macOS, or `unknown`), and why the default read one
  image at a time (`serial_reason`: `small_images` when the images are small enough that this is
  faster; for an image over the cap, also the images over it and the largest estimate). It names the SHA-256 of the manifest of its run (`manifest_sha256`); it is never in the manifest, and
  later bricks never read it.
- **`check_headers.json`** (notebook only): the image headers the last **Looks right: read all image headers** read,
  each with the fingerprint it was read at, so that reopening the output folder restores the
  check without reading unchanged images again. It is a
  cache: delete it and the next restore reads every header; later bricks never read it.
- **`calibration.csv`** (only when you state pixel sizes): your
  [pixel size statements](calibration-and-conversion.md). Runs read it and never change it.
- **`ignored_masks.toml`** (only when you skip mask types, v0.10.1): the mask types and
  OME-Zarr label images the runs leave out (`declare-masks --ignore`). Runs read it and
  never change it; the manifest records it (`ignored_masks`), and a list changed after a run
  makes that run stale for later bricks until preprocessing runs again.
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
early in a run may leave fewer images already read to resume than reading one at a time would;
the results are the same. A `full` run reuses none. After a killed run, remove its lock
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
shared folder. A file that already exists keeps the permissions you gave it.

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
