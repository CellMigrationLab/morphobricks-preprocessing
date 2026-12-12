# Preprocessing from Python

Every step of preparing an experiment can be run from a Python script, a notebook cell or
another package. The commands `describe`, `check`, `run`, `declare-masks`, `masks` and
`tissue-mask` call these functions and print their results. The notebook shares the description
service, the folder check and the run with them, but not everything: the paragraph *Where the
routes still differ* below lists what is not shared, and the
[user guide](user_guide.md#1-three-ways-to-run-it-and-where-they-differ) says what the tests
compare.

Your scientific decisions stay yours. Nothing below confirms a channel, a repeat's
comparability, an ID, an axis role, an image type or a mask representation for you: each is
an argument you give (the H&E rule defaults to `he_tissue_v2`, as on the command line and in
the notebook, and is recorded with each mask). Suggestions (proposed IDs, suggested axes, the suggested image
type) are returned for you to review, never applied by themselves.

| Step | Python | Command line | Reads | Writes |
|---|---|---|---|---|
| 1. Scan | `scan_dataset` | `describe` (preview) | folder names | nothing |
| 2. Describe | `describe_dataset` | `describe` (preview) | image headers | nothing |
| 3. Register | `register_dataset` | `describe --publish` | image headers | `morphobricks.toml`, `experiment_design.csv` |
| 4. Validate | `validate_dataset` | `check` | image headers | `discovery_report.json` (optional) |
| 5. Preprocess | `plan_preprocessing`, `preprocess_dataset` | `run` | source files as required for verification and histogram computation | the run's outputs |
| Masks | `workflow.register_masks` | `declare-masks` | the description | `morphobricks.toml`, `ignored_masks.toml` |
| | `workflow.validate_masks` | `masks` | mask pixels | `mask_relationships.json` |
| | `workflow.convert_masks` | `convert-mask` | mask pixels | masks, `mask_lineage.jsonl` |
| H&E | `workflow.generate_tissue_masks` | `tissue-mask` | RGB pixels | masks, `mask_lineage.jsonl` |
| Cellpose | `workflow.segment_dataset` | (notebook) | image pixels | masks, `segmentation_record.json` |

The step functions are importable from `morphobricks_preprocessing`; every name of the
workflow (results, answer types, refusals) is in `morphobricks_preprocessing.workflow`.

Where the routes still differ:

- The notebook's *Check and save* publishes through the same description service as
  `register_dataset`, but from its saved draft.
- The command line publishes fast-mode descriptions only; strict answers need Python or the
  notebook.
- The Cellpose notebooks' segmentation and the combined notebook's mask registration do not yet
  call `segment_dataset` and `register_masks`.

The run's settings are resolved by one function on every route
(`run_request.resolve_run_request`), and `workers` defaults to `"auto"` everywhere.

## Quick start

An experiment of two conditions, one biological repeat, every image storing collagen then
fibronectin. Follow the [review-before-publication instructions](../usage.md#using-python-or-the-command-line)
before running the publishing stage:

```text
my_experiment/
    ctrl/
        repeat_01/
            field_01.tif
            field_02.tif
    treated/
        repeat_01/
            field_01.tif
            field_02.tif
```

<details>
<summary><strong>Python — Register a standard experiment</strong></summary>

<!-- example: quick-start -->
```python
import morphobricks_preprocessing as mp

# 1. Discover: inspect the proposed IDs and questions before continuing.
scan = mp.scan_dataset("my_experiment")  # nothing written
if not scan.ok:
    raise SystemExit(f"Scan failed: {scan.issues}")
print(scan.draft.conditions)
print(scan.open_questions)

# 2. Supply your reviewed experimental declarations.
statements = mp.FastStatements(
    channels=["COL", "FN"],  # the stored order: C0, C1
    image_type="channels",  # or "rgb" with channels=["R", "G", "B"]
    accept_ids=True,  # after reviewing scan.draft
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",  # the day of these statements
)
# 3. Preview: inspect the candidate and any warnings before publishing.
preview = mp.describe_dataset(scan, statements)  # nothing written
print(preview.ready, preview.blockers, preview.issues)
if not preview.ready:
    raise SystemExit(f"Not ready: {preview.blockers} {preview.issues}")
print(preview.description)
print(preview.warnings)

# 4. Publish only after reviewing the description above.
registered = mp.register_dataset(scan, statements)  # publishes morphobricks.toml
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
print(registered.path)

# 5. Validate, plan and preprocess.
check = mp.validate_dataset("my_experiment")  # as `check`; writes its report
for issue in check.issues:
    print(issue.code, issue.message, issue.action)
if not check.ok:
    raise SystemExit("Fix the errors above, then check again.")

plan = mp.plan_preprocessing("my_experiment")  # where each input comes from
print(plan.axes, plan.axes_source, plan.problems)
if not plan.ready:  # preprocess_dataset refuses a plan that is not ready
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(result.output_folder)

# 6. Open the registered dataset for downstream analysis.
inputs = mp.RunInputs.open(result.output_folder)
```

</details>

The output folder is `my_experiment_MorphoBricks_Preprocessing` beside the experiment unless
you give one (`scan_dataset("my_experiment", "elsewhere")`, and the same `output_folder` to the
other steps). Give it to the next tool, for example
`fiberfeatures.run_folder(result.output_folder, settings="fibres.toml")`.

## Describing the experiment

This section summarises the Python calls. What each declaration means, and complete examples
of explicit IDs, pairing and different channel layouts, are on the page
[Describe your experiment](describe-your-experiment.md).

`scan_dataset` reads the folder names only (and the image headers when a description is
already published). A folder name that is not Unicode NFC, or any other folder error, stops it:
`scan.ok` is False and `scan.issues` say what to rename. Nothing is renamed or normalised.

**Fast mode** (`FastStatements`) is for a new description with one channel list for every
acquisition. Each field is your statement:

- `channels`: the canonical IDs of the first acquisition in folder order, in stored order. Its
  header names, when the header has them, are recorded as the channels' confirmed names, and
  every other image's header is checked against the list: a contradiction lists every image
  (`R_FAST_LAYOUT_CONTRADICTION`) and nothing is published.
- `image_type`, `comparable`, `confirmed_on`: never inferred, never read from the clock.
- `accept_ids` accepts the proposed IDs; `ids={"control": "ctrl"}` names the ID of a folder that
  has none (`control` and `files` are reserved) or replaces a proposal. A label used at two
  levels takes `condition:`, `repeat:` or `technical:`.
- `rgb_header_override=True` (or a list of acquisition folders) states that colour scanner TIFFs
  whose header does not say colour store R, G and B as three interleaved samples.

`describe_dataset` returns what would be published and everything that stops it:
`blockers` (answers missing, in words; they name the command-line options, whose Python
keywords are the same names with underscores) and `issues` (`ValidationIssue`s with `code`,
`message`, `paths`, `action`). `register_dataset` does the same and publishes only when nothing
is missing, through the one writer (under the output folder's lock, the bytes read back, the
records appended, `experiment_design.csv` derived). It raises `workflow.DescribeRefused` for a
scan with errors, and for fast-mode statements on a dataset whose description is already
published: a published description is never overwritten.

### Different channel layouts (strict answers)

When acquisitions differ (another order, an extra channel), answer each acquisition with
`workflow.DraftAnswers`, the answers the notebook saves: a `UnitAnswer` per acquisition lists
its channel IDs by C position, and a `ChannelAnswer` per channel ID the header names you
confirm. Explicit IDs, explicit pairing, per-repeat comparability and strict answers, with
complete tested examples, are on the page
[Describe your experiment](describe-your-experiment.md#different-channel-layouts-strict-answers).
A folder that holds the notebook's saved answers (`morphobricks.draft.json`) is refused
(`workflow.DraftExists`): finish them in the notebook, or remove that file deliberately.

### Changing a published description

`scan_dataset` compares a published description with the folders and headers, as the notebook
does on reopening: `scan.changed`, `scan.reconciliation.new`, `scan.removals` (one question per
condition whose folders are gone) and `scan.headers_changed`. Start from the published answers,
answer what changed, and register again:

<details>
<summary><strong>Python — Update a published description</strong></summary>

<!-- example: changing-description -->
```python
from dataclasses import replace

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

scan = mp.scan_dataset("my_experiment")  # a new repeat_02 folder was added in each condition
answers = scan.published_answers
answers = replace(
    answers, repeats={**answers.repeats, "repeat_02": wf.RepeatAnswer("repeat_02", "2026-12-05")}
)
done = mp.register_dataset(scan, answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X")))
print(done.published, done.blockers)
```

</details>

Removed folders are confirmed with `removals=(wf.Removal(question.units, "2026-12-05"),)` for
each `question` in `scan.removals`; changed image counts need `recorded_on="YYYY-MM-DD"`. Then
run again: in restart mode, eligible histograms are reused rather than recomputed.

## Validating and preprocessing

### Validating

`validate_dataset(experiment, output_folder=None, *, exclude=None, masks_folder=None,
mask_axes=None, missing_as_singleton=None, write_report=True)` is the command `check`. It returns
`check.ok`, `check.issues`, `check.suggested_axes` (a suggestion only),
`check.image_type.suggested` and `check.report`. With `write_report=False` it writes nothing.

### Planning

`plan_preprocessing` takes the same inputs plus `axes`, reads the headers only, and says where
each input comes from:

- `plan.axes_source` is `"given"`, `"recorded"` (from the previous run) or `"headers"` (every
  image names its axes). Without any of these, `plan.problems` asks for `axes`.
- `plan.inputs` lists the inputs the run will use, each given or else recorded by the previous
  run: exclusions, masks folder and mask axes, `missing_as_singleton`.
- `plan.image_type_used` and `plan.image_type_source`: the type you gave (`image_type=`), else
  the one type the published description declares for every acquisition (`"described"`), else
  the previous run's (`"recorded"`). The headers' suggestion is never applied.

The command `run` prints this same plan and runs it, so both always agree. Omitted and explicit
inputs differ: `exclude=None` keeps the previous exclusions and `exclude=()` clears them;
`masks_folder=None` keeps the recorded masks folder and `masks_folder=False` drops it.

The plan is bound to the previous run it read. If another run is published in the output folder
before this one starts, the run is refused (`earlier_run_changed`): plan again.

### Running and settings

`preprocess_dataset(plan, *, settings=None, image_type=None, progress=None, run_options=None)`
runs the plan; every argument after `plan` is keyword-only. `settings` is a settings file (TOML
or JSON), a mapping of its sections, or a `run_request.RunRequest`. For each `[common]` key, the
explicit value is used first; then the previous run's value, only for settings that support
inheritance (applicable bins, histogram range and quantiles, `min_central_bins`, intensity
limits, `verify_content`); otherwise the default. Mode, workers and memory limits are resolved
for each run independently. Details are on the
[settings page](settings.md#precedence-partial-and-complete-files).

### Memory and workers

`workers` defaults to `"auto"`, capped at half the memory available when the run starts
(`max_ram = 0`: no cap). The run reads one image at a time instead when that memory cannot be
read or the cap cannot hold the largest image; it warns `default_cap_read_serially`, recorded in
`run_execution.json` and `result.serial_reason`. A `max_ram` you give refuses such an image
instead (`image_over_max_ram`). Planes larger than `memory_limit` are read in blocks, with the
same results.

## Reusing a registered dataset

A registered dataset is reused, not rebuilt. Every later tool opens the output folder with
`RunInputs.open`. It refuses a run that was stopped or is not current, and an experiment holding
images or masks the run did not record or exclude (`UnrecordedFilesError`). Opening checks
recorded inputs and may read source file contents for verification; it does not recompute
histograms.

Planning again reuses eligible recorded inputs (axis roles, masks folder, exclusions, image
type) unless explicitly changed. Settings follow the precedence rules above. In the default
`restart` mode, preprocessing reuses eligible histograms rather than recomputing them:

<details>
<summary><strong>Python — Open and reuse a registered dataset</strong></summary>

<!-- example: reusing -->
```python
import morphobricks_preprocessing as mp

out = "my_experiment_MorphoBricks_Preprocessing"
inputs = mp.RunInputs.open(out)  # what every later tool opens
print(inputs.experiment_root, inputs.manifest.image_type)

plan = mp.plan_preprocessing("my_experiment")  # the recorded inputs, nothing restated
print(plan.axes_source, plan.inputs)
again = mp.preprocess_dataset(plan)
print(again.read, again.unchanged)  # no histogram recomputed for the unchanged images
```

</details>

After images or masks are added, register the change (a new folder needs a new description,
as above) and run again before a later tool opens the folder. Run settings for a rerun are on
the [settings page](settings.md).

## Running again and excluding images

The same rules hold for the notebook, Python (`preprocess_dataset`) and the command line
(`run`).

Run the notebook or `run` again after adding, changing or removing images:

- only new and changed images are read; rows of unchanged images are kept;
- rows of deleted or renamed images are removed (a renamed image counts as removed and
  added);
- everything is recomputed when the bin count, the histogram range, the axis roles or the
  pixel type changed,
  when the table was edited by hand or written by an earlier version of the brick, or when
  you ask for it (`--mode full`, `mode="full"`);
- changing only the image type reads nothing again: the histograms are the same for both
  types, and only the manifest records the new type.

To leave out images, for example a damaged file, list them under **Exclude images** (one per
line) or pass `--exclude`. Excluded images are not read, are listed in the messages and the
manifest, and their earlier rows are removed. Remove them from the list to analyse them
again.

A later `run` in the same output folder reuses what the earlier run recorded: the axis roles,
the masks folder, the exclusions, the image type and the settings. An option you give that
differs is used and reported as a change. An interrupted run resumes.

**After upgrading from an earlier version.** v0.5.1 or before: its run manifest is not read, so
the first run recomputes every row and reuses no recorded input: give the axis roles, masks and
exclusions again. Later bricks refuse such older runs until they are run again. v0.5.2 to
v0.9.x wrote `plane_histograms.csv`. From v0.10.0, `plane_histograms.parquet` replaces it, and
later tools refuse the old table: run preprocessing again; every row is recomputed and the CSV
file is removed.

## Masks

Masks take three steps after a first run: declare what each mask type is
(`wf.register_masks(out, {"Cells": "instances"}, masks_folder="my_masks")`, your statement;
the representation is `instances`, `binary` or `parent_labels`, never inferred from a file),
run preprocessing again with the masks folder so the run records them, then validate them
(`wf.validate_masks(output_folder=out)`, which writes `mask_relationships.json`).
`wf.convert_masks` writes instance labels from a binary mask, or one binary mask per class of a
class image. A refusal raises `workflow.MasksNotRegistered` or `MasksNotConverted` with its
codes. Complete tested examples, in Python and on the command line, are on the
[masks page](masks.md#complete-examples).

## H&E tissue masks

`wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")` writes a binary tissue
region for each 8-bit RGB image of a run (the `he-mask` extra). The rules `he_tissue_v1` and
`he_tissue_v2` (the default) are provisional: inspect the masks, declare them `binary`, run again
and validate, and use them as a region in the next tool, never as cells. The complete example
is on the [masks page](masks.md#he-tissue-masks).

## Cellpose

`wf.segment_dataset(output_folder, wf.SegmentationChoice(...), masks_folder=...)` segments a
registered dataset with Cellpose (installed separately; never on the command line), its channels
chosen by channel ID; the device is never replaced by the CPU. The complete example is on the
[masks page](masks.md#cellpose), and the settings on the [settings page](settings.md).

## Calibration and conversion

Stated pixel sizes are `wf.calibration_entry(target, axis, size, unit)` statements written with
`wf.update_calibration(output_folder, change)` (read and written under the lock); the next run
records them. Named-axis copies, OME-Zarr copies and Z projections are previewed with
`wf.preview_conversion(experiment, mapping, destination, ...)` and written with
`wf.convert_experiment(...)`, with an explicit `projection=wf.Projection("max")`; describe and
run the copies as their own experiment. Complete tested examples are on the page
[Calibration, axes and conversion](calibration-and-conversion.md#complete-examples).

## Errors

Expected problems are returned, not raised: `ValidationIssue`s in `issues` (stable `code`,
`message`, `paths`, `action`) and plain-language `blockers`. Exceptions mean the request
itself cannot be applied: `DescribeRefused`, `MasksNotRegistered`, `TissueMasksRefused` and
`SegmentationError` carry a `code` or `codes`; publication refusals (`PublicationRefused`,
`DraftExists`, `OutputLockedError`) leave everything as it was. A `ValueError` from a wrong
argument has no code.

## Lower-level functions

The workflow functions above are built on these; the command line and the notebook call the
same code.

The lower-level functions below are available to a script:

```python
from morphobricks_normalization import read_plane_histograms
from morphobricks_preprocessing import preflight, run_experiment

check = preflight("/data/exp1")  # pass 1: folders and headers
print(check.issues)
mapping = check.suggested_mapping  # the headers' SUGGESTION, not your confirmation yet:
# look at the example images, edit it with mapping.with_role(index, role), and only then use it
result = run_experiment("/data/exp1", mapping)
records = read_plane_histograms(result.csv_path)  # the path of plane_histograms.parquet
```

The output folder must hold the published experiment description (`morphobricks.toml`,
written by the notebook's *Check and save*); without it `run_experiment` returns
`written=False` with the one error `A_DESCRIPTION_REQUIRED` and writes nothing. The run writes
the `experiment_design.csv` derived from the description; `run_experiment` takes no design
(v0.5.1). Later bricks read the pairing from the description (`RunInputs.fovs()`:
`repeat_group`, `condition_id`, `technical_repeat_id`).

Lab-tool links (v0.5.1) are given as `run_experiment(..., mode=RunMode(lab_links=links))`, with
`links = read_lab_links("links.json", confirmed=True)` (or `LabLinks(...)`); `confirmed=True`
is your confirmation of its repeat codes. They are recorded in the manifest's `lab_links` only.

Several images can be read at once, each in its own thread (issue #107):
`run_experiment(..., mode=RunMode(workers=4))`, or `RunMode(workers="auto", max_ram=8 * 2**30)`
for at most the CPUs and what the largest image's estimated working memory allows in 8 GiB. The
outputs are byte for byte those of `workers=1`; `result.workers` says how many threads read.
`RunMode()` (workers None) is the default of every route: Auto under half the memory available
when the run starts (`RunMode(workers="auto")` alone is Auto without a cap; a settings file's
`workers = "auto"` without `max_ram` is the default cap). The run records its choice in
`run_execution.json` and `result.serial_reason` says why the default read one image at a time. With more than one worker, `progress` is still called in the calling thread, as
each image is done.

Stated pixel sizes ([command-line reference](cli.md#stating-pixel-sizes-calibrate)) are built with `calibration_entry` and written with
`write_calibration`; the next run records them, and later bricks read every image's sizes
with their source through `RunInputs.pixel_sizes`:

```python
from morphobricks_preprocessing import Calibration, calibration_entry, write_calibration

calibration = Calibration(tuple(calibration_entry(".", axis, 0.65, "um") for axis in ("X", "Y")))
write_calibration(calibration, result.output_folder)
result = run_experiment(output_folder=result.output_folder)  # no row is recomputed
```

The intensity checks of a written table are in `result.intensity` (summaries and the
normalization brick's findings, each with its channel: `.warnings`, and `.notes` for the checks
that could not be made); `check_table(path)` checks any table:

```python
from morphobricks_normalization import IntensityCheckSettings
from morphobricks_preprocessing import check_table, repeat_boxes

limits = IntensityCheckSettings(outlier_limit=4)
result = run_experiment("/data/exp1", mapping, intensity_settings=limits)
for issue in result.intensity.warnings:
    print(issue.code, issue.channel, issue.items, issue.message)
records, report = check_table(result.csv_path, limits)
boxes = repeat_boxes(report, channel=0)  # what the notebook's box plots show
```

The image type is optional too: `run_experiment(..., image_type="rgb")` records it in the
manifest, and without it the manifest records none. `review_image_type` gives the
suggestion and whether RGB is possible, from the headers and the axis roles:

```python
from morphobricks_preprocessing import review_axes, review_image_type

suggestion = review_image_type(check.metadata, review_axes(check.metadata, mapping))
print(suggestion.suggested, suggestion.reason, suggestion.rgb_problem)
# The suggestion is never applied for you. Pass the type you have confirmed
# (the published description records it):
result = run_experiment("/data/exp1", mapping, image_type="fluorescence")  # or "rgb"
```

Masks are found from their headers by `preflight` and read by `scan_masks`:

```python
from morphobricks_preprocessing import preflight, scan_masks, write_mask_report

check = preflight("/data/exp1", masks_folder="/data/exp1_masks")
masks = check.masks  # MaskInventory: types, files, issues
cells = masks.for_image("control/bio_rep1/tech_rep1/img_01.tif")["Cells"]  # MaskFile
report = scan_masks(masks, "/data/exp1")  # reads the pixels, one image at a time
report.hierarchy  # {"Nuclei": ("Cells",), "Cells": (), ...}: direct parents
report.hierarchy_cycles  # (): types whose direct parents form a cycle, if any
write_mask_report(report, "/data/exp1_MorphoBricks_Preprocessing/mask_relationships.json")
```

`scan_masks(..., thresholds={"inside_object_share": 0.8})` changes a threshold (the others
keep their defaults, `DEFAULT_THRESHOLDS`). OME-Zarr label images are discovered
automatically, except for mask types explicitly listed in `ignored_masks.toml`; `preflight(..., mask_axes={"Cells": "TYX"})` states
the axes of a mask type whose files do not name them; `read_mask` reads one mask's pixels
(a `ValueError` for a negative label or a label above 2,147,483,647, the int32 limit of
every MorphoBricks brick, as in `piece_counts`, `pair_counts` and `scan_masks`; `check_labels`
is that check alone);
`pair_counts` and `piece_counts` give the counts behind the report for one pair of masks or
one mask.
