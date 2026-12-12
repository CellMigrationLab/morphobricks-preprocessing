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
| `plane_histograms.parquet` | One row per image plane, with a histogram of each channel and the plane's labels. | Yes ([the histogram table](histogram-table.md)) |
| `run_manifest.json` | What was read and with which settings: images and checksums, axes, image type, pixel sizes, check limits, versions. | Yes |
| `morphobricks.toml` | The published experiment description. | Yes |
| `mask_representation.json`, `mask_relationships.json` | The mask checks, after [mask validation](masks.md). | Yes |
| `experiment_design.csv` | The design derived from the description, for people to read. | No |
| `image_qc.csv` | Image quality measures, one row per plane and channel. | No |
| `discovery_report.json`, `.txt` | Every check and message of the last run, also when it stopped. | No |
| `report.html` | The report page: what the run recorded and checked, for people to read in a browser ([below](#the-report-page)). | No |
| `run_execution.json` | How the images were read (images at once, memory cap). | No |
| `calibration.csv`, `ignored_masks.toml` | Your calibration statements and skipped mask types, if any. | Through the manifest |

Every file and its format is described in the
[user guide, Reference F](user_guide.md#reference-f-output-files) and in the
[contract](contract.md).

## The report page

Every completed run writes `report.html` in the output folder, whether it was started from the
notebook, Python or the command line. Open it in any web browser; it needs no network and no
other file, so you can send it to a colleague. The mask step writes it again with its results; while it runs, the page is marked as possibly
outdated.

It shows, in this order: a summary, the recorded data, channel identity, the biological
repeats, images to check with a few small previews, the image QC measures, the masks, the
conditions, what the page cannot tell, and the provenance. Each section carries two kinds of
label: what was found (no warnings, please check, problem) and how much could be checked
(partly checked, not assessed). A green label means every applicable check was made and found
nothing; with too few images or repeats, the section says the check was not made.

Read it as a description, not a verdict:

- A warning is a reason to look at the images; it is not an error and corrects nothing.
- Channel identity is the consistency of intensity signatures, not proof of what was imaged.
- The QC measures, the repeats' pooled intensities and the condition overview describe; nothing
  is tested, ranked or excluded. In the condition overview each biological repeat is one point,
  so a condition with more images does not weigh more.
- Mask validation checks the representation, not segmentation accuracy.
- The previews are selected examples, not representative images.

The page is a snapshot of the run whose manifest SHA-256 it names; it is not part of the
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
| `repeat_intensity_shift` | A biological repeat differs from the other repeats of its condition. | Staining, acquisition settings, the day's preparation. |
| `saturated_image` | More pixels than `saturation_limit` are saturated. | Exposure; saturated intensities cannot be recovered. |
| `no_intensity_spread` | An image has no intensity spread in a channel. | A blank or failed channel. |
| `channel_unlike_others`, `possible_channel_swap`, `ambiguous_channel_swap` | A channel does not look like the same channel elsewhere, or two channels look exchanged. | The channel order of that acquisition and your channel list. |
| `narrow_histogram_range` | A channel's central range (1st to 99.8th percentile) covers fewer bins than `min_central_bins`; only for histograms that are not exact. | The bit depth, the exposure and the `histogram_range` setting. |

The limits are [settings](settings.md#intensity-quality-checks) and change only which warnings
are reported:

- `outlier_limit`: how many robust deviations an image or a repeat may lie from the others.
- `min_images`: the fewest images an image comparison needs; smaller groups are not compared.
- The repeat comparison has its own fixed minimum: it needs at least 4 biological repeats with
  the channel in a condition, whatever `min_images` is.

`image_qc.csv` adds per-plane measures (foreground fraction, entropy, focus, neighbour
correlation, unevenness) for review only. A blank value means the measure is not defined for
that plane, never zero; `blank_reasons` says why.

### Checks not performed

Notes ending in `_not_assessable` name checks that could not be made: for example
`repeat_shift_not_assessable` when a condition has fewer than 4 biological repeats with the
channel, or `image_outlier_not_assessable` when the images compared have no spread at all.
Groups with fewer images than `min_images` are simply not compared, without a note. Notes are not
warnings, and not a sign that all is well: the biological repeat is the unit of replication, and
more images of one repeat do not replace repeats. Compare such repeats by eye, and acquire more
biological repeats if the comparison matters.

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
print(report.conditions_with_few_repeats())  # conditions with fewer than 4 biological repeats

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
