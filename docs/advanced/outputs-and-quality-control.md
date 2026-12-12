# Outputs and quality control

This page explains what a preprocessing run leaves in its output folder, how to read its warnings
and failures, where the run records what it did, and how a later brick takes the folder over. It
follows [Register your dataset](../usage.md#check-that-it-worked), which gives the short version.

## When you need this page

- A run finished with intensity warnings or notes and you want to know what they mean.
- A run stopped, or a later brick refused the output folder.
- You want to record which images, settings and versions produced a dataset.
- You hand a registered dataset to another brick or another person.

## What you need

An output folder written by `preprocess_dataset` (or `run`, or the notebook), for example
`my_experiment_MorphoBricks_Preprocessing`, and the experiment folder it was made from, unchanged
since the run. Nothing on this page reads image pixels again.

## What differs from the standard workflow

Nothing is computed again. Reviewing an output folder only reads the files the run wrote: the
intensity checks are recomputed from the histogram table, and opening the dataset checks that the
experiment and masks are those the run recorded. Changing anything (images, masks, the
description, the calibration, the settings) needs a new run, as described on
[Register your dataset](../usage.md#change-the-settings).

## The output folder

| File | What it holds | Read by later bricks |
|---|---|---|
| `plane_histograms.parquet` | One row per image plane, with one intensity histogram per channel and its experimental labels. | yes ([the histogram table](histogram-table.md)) |
| `run_manifest.json` | What the run read and with which settings: images and fingerprints, axes, image type, pixel sizes and their source, the limits of the intensity checks, package versions. | yes |
| `morphobricks.toml` | The published experiment description. | yes |
| `experiment_design.csv` | The design derived from the description: repeat groups, controls, counts, confirmation. | no (a record for people) |
| `image_qc.csv` | Image quality measures, one row per plane and channel. | no (for review only) |
| `discovery_report.json`, `.txt` | The last run's checks: folders, channels, axes, calibration, every message with its action, and what was reused or recomputed and why. Written also when a run stops. | no |
| `run_execution.json` | How the images were read (images at once, memory cap). Not part of the results. | no |
| `calibration.csv`, `ignored_masks.toml` | Your calibration statements and skipped mask types, when you made them. | through the manifest |
| `mask_representation.json`, `mask_relationships.json` | The mask checks, after the [mask step](masks.md). | yes |

Every file, with its format, is described in the
[user guide, Reference F](user_guide.md#reference-f-output-files) and in the
[contract](contract.md).

## Intensity checks

Every run checks the intensities of the table it wrote. The checks compare images, biological
repeats and channels with each other; they are prompts to look at the images, **not verdicts**:
they never change a histogram, never exclude an image and never stop a run. Preprocessing records
the histograms; it does not apply MorphoBricks intensity normalization.

| Code | What it says | What to look at |
|---|---|---|
| `image_intensity_outlier` | An image lies far from the other images of its condition and repeat. | Focus, exposure, an empty field or debris. |
| `repeat_intensity_shift` | A biological repeat differs from the other repeats of its condition (judged with at least 4 biological repeats). | Staining, acquisition settings, the day's preparation. |
| `saturated_image` | More than the saturation limit of pixels are saturated. | Exposure; saturated intensities cannot be recovered. |
| `no_intensity_spread` | An image has no intensity spread in a channel. | A blank or failed channel. |
| `channel_unlike_others`, `possible_channel_swap`, `ambiguous_channel_swap` | A channel does not look like the same channel elsewhere, or two channels look exchanged. | The channel order of that acquisition and your channel declarations. |
| narrow histogram range (no code; listed in the run report and in `run_manifest.json` as `narrow_histogram_ranges`) | A channel's central range covers fewer histogram bins than `min_central_bins`. | The bit depth, the exposure and the `histogram_range` setting. |

Notes ending in `_not_assessable` are checks that could not be made, for example a repeat shift
with fewer than 4 biological repeats in a condition. They are not warnings: the biological repeat
is the unit of replication, and the images of one repeat do not count as repeats. Compare such
repeats by eye.

The limits (`outlier_limit`, `saturation_limit`, `min_images`, `min_central_bins`) are
[settings](settings.md#intensity-quality-checks); they change which warnings are reported, never
the histograms. Every code, with its message and action, is in the
[user guide, Reference G](user_guide.md#reference-g-every-message-code).

`image_qc.csv` adds per-plane measures (foreground fraction, entropy, focus, neighbour
correlation, unevenness). They are for review only: nothing is excluded because of them, and a
blank value means the measure is not defined for that plane, never zero (`blank_reasons` says
why).

## Failures

A run that stops publishes nothing: the earlier results stay exactly as they were, and
`discovery_report.txt` says why, with the action to take. The common cases:

| Message | What happened | What to do |
|---|---|---|
| `A_DESCRIPTION_REQUIRED` | No published description. | Publish one ([Register your dataset](../usage.md#your-first-analysis)). |
| `source_changed_during_run`, `mask_changed_during_run` | An image or mask changed while the run read it. | Wait until nothing writes to the folders and run again; images already read resume. |
| `output_locked` | Another run holds the output folder, or a killed run left its lock. | Wait, or remove a stale lock with `--remove-stale-lock` once no run is going on. |
| `UnrecordedFilesError` when opening | The experiment or masks hold files the run did not record. | Register the change and run again. |
| `A_MASK_UNCHECKED` in a later brick | A mask file was not checked by the mask step. | Run the [mask step](masks.md) again. |

An interrupted run resumes: images already read are kept in the hidden folder `.staging` and are
not read again if unchanged. Results are switched in one step, so a later brick always reads one
whole set of results. Details are in
[Reference F](user_guide.md#reference-f-output-files); every refusal is in
[Reference G](user_guide.md#reference-g-every-message-code).

## Provenance

`run_manifest.json` is the record of a dataset: which images (with size, modification time and,
unless `verify_content` was turned off, SHA-256), which description, calibration and conversion
record (by fingerprint), which axes and pixel sizes with their source, which settings, and which
package versions. Keep the output folder together with the experiment folder; a later brick
refuses a folder whose recorded inputs changed.

## Handing the dataset to a later brick

Give the **output folder**, not the experiment folder, to the next brick. It opens the folder with
`RunInputs.open(output_folder)`, which refuses a folder that is incomplete or whose inputs changed,
and reads the histogram table with `read_plane_histograms` from `morphobricks_normalization`
([the histogram table in a later brick](histogram-table.md)). A registered dataset can be reused
by every compatible brick; a rerun reads only new or changed images.

## Quality checks and limitations

- A written output folder proves that the files were read and recorded as described; it does not
  prove that the biological repeats are comparable. That remains your scientific judgement, helped
  by the warnings.
- No warning means only that no check found a difference above its limits; with fewer than 4
  biological repeats per condition, repeat shifts cannot be judged at all.
- Raising a limit hides warnings; it does not make images comparable.

## Complete example

Review a registered dataset: the intensity checks of its table, its provenance, its image quality
measures, and the dataset as a later brick opens it. It starts from the folder written on
[Register your dataset](../usage.md#your-first-analysis).

On the command line there is no command that only reviews an output folder: `run` prints the
intensity checks and writes `discovery_report.txt` (open it in a text editor), and running it
again on unchanged images prints them again without reading pixels. Opening the dataset as a later
brick does is a Python operation, so this example is given in Python only.

<details>
<summary><strong>Python</strong></summary>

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

# 4. The handoff: open the dataset as every later brick does.
inputs = mp.RunInputs.open(out)
print(inputs.repeat_groups().groups)
histograms = read_plane_histograms(out / "plane_histograms.parquet")
print(len(histograms), "planes")
```

</details>
