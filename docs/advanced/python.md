# Preprocessing from Python

Every step of preparing an experiment can be run from a Python script, a notebook cell or
another package. The commands `describe`, `check`, `run`, `declare-masks`, `masks` and
`tissue-mask` call these functions and print their results. The notebook shares the description
service, the folder check and the run with them. What is not shared, and what the tests compare, is in
[Three ways to run it](user_guide.md#1-three-ways-to-run-it-and-where-they-differ).

Your scientific decisions stay yours. Nothing below confirms a channel, a repeat's
comparability, an ID, an axis role, an image type or a mask representation for you: each is
an argument you give (the H&E rule defaults to `he_tissue_v3`, as on the command line and in
the notebook, and is recorded with each mask). Suggestions (proposed IDs, suggested axes, the suggested image
type) are returned for you to review, never applied by themselves.

| Step | Python | Command line | Reads | Writes |
|---|---|---|---|---|
| 1. Scan | `scan_dataset` | `describe` (preview) | folder names | nothing |
| 2. Describe | `describe_dataset` | `describe` (preview) | image headers | nothing |
| 3. Register | `register_dataset` | `describe --publish` | image headers | `morphobricks.toml`, `experiment_design.csv` |
| 4. Validate | `validate_dataset` | `check` | image headers | `discovery_report.json` (optional) |
| 5. Preprocess | `plan_preprocessing`, `preprocess_dataset` | `run` | source files as required for verification and histogram computation | the run's outputs |
| One new image (experimental) | `workflow.register_field` | none | one image; the experiment's description and run manifest | a small run of its own |
| From a form or a viewer | `prepare_folder` | none | folder names and image headers; then as steps 3 to 5 | nothing (check); then a new run folder |
| | `prepare_open_image` | none | pixels in memory, no file | a run folder of one image |
| Masks | `workflow.register_masks` | `declare-masks` | the description | `morphobricks.toml`, `ignored_masks.toml` |
| | `workflow.validate_masks` | `masks` | mask pixels | `mask_relationships.json` |
| | `workflow.convert_masks` | `convert-mask` | mask pixels | masks, `mask_lineage.jsonl` |
| H&E | `workflow.generate_tissue_masks` | `tissue-mask` | RGB pixels | masks, `mask_lineage.jsonl` |
| Cellpose | `workflow.segment_dataset` | (notebook) | image pixels | masks, `segmentation_record.json` |

The step functions are importable from `morphobricks_preprocessing`; every name of the
workflow (results, answer types, refusals) is in `morphobricks_preprocessing.workflow`.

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
run again: in restart mode, eligible histograms are reused rather than recomputed, except
after an upgrade.

## Validating and preprocessing

### Validating

`validate_dataset(experiment, output_folder=None, *, exclude=None, masks_folder=None,
mask_axes=None, missing_as_singleton=None, keep_z_stacks=None, write_report=True, axes=None)` is the
command `check`. Give `axes` as you will give them to the run, and the images are judged with these
roles. It returns `check.ok`, `check.issues`, `check.suggested_axes` (your `axes`, else a suggestion only),
`check.image_type.suggested` and `check.report`. With `write_report=False` it writes nothing.

### Planning

`plan_preprocessing` takes the same inputs, reads the headers only, and says where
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
(`max_ram = 0`: no cap). Within that default cap, a run whose largest image has fewer than
4 million pixel values (all planes and channels) reads one image at a time, because reading several
small images at once is slower. Give a number of workers
or a `max_ram` to choose yourself. The run also reads one image at a time when that memory cannot be
read or the cap cannot hold the largest image. The reason is in `run_execution.json` and
`result.serial_reason`; a cap that is too small is also the warning `default_cap_read_serially`. A `max_ram` you give refuses such an image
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

### Reading the image bank

A run made with `RunMode(image_bank=True)` also holds its images and outlines in one place
([what it is](outputs-and-quality-control.md#the-image-bank)):

<!-- example: image-bank -->
```python
from pathlib import Path
from morphobricks_preprocessing import ImageBank, RunMode, run_experiment

output = Path("my_experiment_MorphoBricks_Preprocessing")
run_experiment(output_folder=output, mode=RunMode(image_bank=True))
bank = ImageBank.open(output)
first = bank.objects.to_pylist()[0]  # a pyarrow table: where every object is
image, number = first["source_relative_path"], first["label_id"]
view = bank.read(image, object=(first["mask_type"], number), margin=10)
view.pixels  # (channels, height, width): the raw values
view.outlines[first["mask_type"]]  # (height, width): the object numbers, 0 outside
view.bounds  # (y0, y1, x0, x1): where it was cut
view.pixel_size  # (height, width) of a pixel in micrometres, or None
corner = bank.read(image, window=(0, 8, 0, 8))  # any window, every mask
```

Name an image by its path in the experiment (`source_relative_path` in the table of objects).
`view.left_out` names the masks that were too large for the memory limit of the run. A bank that is incomplete, damaged or of an earlier state of the
run is refused (`ImageBankError`). The warnings of the bank are in `result.issues` and on the
command line, not in `report.html`, which is written before the bank.
Keep nothing of your own in the folder `image_bank`: a later run may write its images again.

The table of objects joins with a table of measurements made from the same run: `mask_type` is
their `object_set`, and every other key has the same name in both. If you gave the mask another
name for measuring, the two words differ: keep the rows of that mask in both tables, join without
these two columns, and give `read` the `mask_type`.

<!-- example: image-bank-join -->
```python
from pathlib import Path
import pyarrow.parquet as pq
from morphobricks_preprocessing import ImageBank

bank = ImageBank.open(Path("my_experiment_MorphoBricks_Preprocessing"))
measurements = pq.read_table("my_measurements.parquet")
same = ["condition", "biological_repeat", "technical_repeat", "position_id", "label_id", "t", "z"]
joined = measurements.join(
    bank.objects, [*same, "object_set"], [*same, "mask_type"], join_type="inner"
)
largest = joined.sort_by([("cells__area", "descending")]).to_pylist()[0]
view = bank.read(
    largest["source_relative_path"],
    object=(largest["object_set"], largest["label_id"]),
    t=largest["t"],
    z=largest["z"],
)
```

## Registering one image while others are still being acquired

**Experimental:** this function may change in a later release. Do not base a final analysis on its
runs: once the acquisition has ended, run the whole experiment.

A run is refused as soon as its experiment holds an image it did not record, so a run cannot be
opened between two images of an acquisition. `workflow.register_field` gives **one** new TIFF image
a small run of its own, which later tools open like any other. Describe and preprocess the
experiment first, on the images already there; then, for each new image:

<details>
<summary><strong>Python — Register one new image</strong></summary>

<!-- example: one-field -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

field = wf.register_field(
    "treated/repeat_01/field_03.tif",  # relative to the experiment
    "my_experiment_MorphoBricks_Preprocessing",  # the experiment's run
    "live/field_03",  # a new folder
)
inputs = mp.RunInputs.open(field.output_folder)
print(field.image, inputs.manifest.image_type)
```

</details>

The image takes over your published answers: the identity its folder has in the description, the
channels, the date you confirmed its repeat, the pixel sizes stated for it and the run's settings.
Nothing new is asked or guessed. The run is **provisional**: it carries
the date you gave for the whole repeat, for use during the acquisition only, and its
`registered_field.json` says so. An image whose header does not name its axes needs `axes="CYX"`.
The image is copied; the experiment and its run are not changed. The small run has no report page
(`report.html`): that comes with the run of the whole experiment.

A refusal raises `workflow.FieldRefused` with its `code`, and nothing of the image is kept:

| Code | Meaning |
|---|---|
| `field_still_written` | Its size or modification time changed: try again when it is saved. |
| `field_not_readable` | It is incomplete or damaged. |
| `field_not_described` | Its folder is not in the published description, and not planned: [add it](cli.md#a-well-a-condition-or-a-day-added-later). |
| `plan_not_readable` | The file of planned folders was changed by hand: plan them again. |
| `field_has_empty_planes` | Every pixel of a plane is 0: it may not be saved yet. If zeros are what was measured, say so with `allow_zero_planes=True`. |
| `field_excluded` | You excluded it from the experiment's run. |
| `field_does_not_fit`, `field_not_accepted` | The description, the experiment's own run or the small run would refuse it: read `issues`. |

**With masks.** Add `masks=["Cells"]` to register the image with its masks of these declared types.
Before the acquisition, [declare the masks](masks.md#what-changes) and preprocess with the masks
folder; then save each new mask in that folder, as for the first images. The masks are copied and
validated with the image.

| Code | Meaning |
|---|---|
| `field_mask_missing` | A mask is not in the masks folder yet: try again when it is saved. |
| `field_mask_not_accepted` | The mask is incomplete, has another size than the image, or contradicts what you declared: read `issues`. |
| `masks_folder_not_found`, `mask_not_described` | The experiment was run without a masks folder, or the mask type was not declared. |

A mask in which every pixel is 0 means that the image has no objects.

**Masks made by Cellpose, image by image.** If the images already there were segmented with the
Cellpose notebook or `segment_dataset`, `field_segment.FieldSegmenter` can make the masks of new ones
the same way. It reads the model, channels, settings and device from the record beside the masks
(`segmentation_record.json`) and refuses any difference, a missing GPU included. The model stays
loaded between images:

<details>
<summary><strong>Python — Segment one new image</strong></summary>

<!-- example: one-field-cellpose -->
```python
from morphobricks_preprocessing.field_segment import FieldSegmenter

segmenter = FieldSegmenter("my_experiment_MorphoBricks_Preprocessing", ["Cells"])
segmenter.segment("treated/repeat_01/field_03.tif", "live/segmented_03")  # a new folder
```

</details>

The mask goes to the experiment's masks folder and its record; register the image with
`masks=["Cells"]` afterwards. A mask already there is kept.

| Code | Meaning |
|---|---|
| `masks_not_recorded`, `masks_not_from_cellpose` | How the first masks were made is not recorded, or another program made them: save the new masks yourself. `masks_not_recorded` also means that every mask was replaced or changed since its settings were recorded. Save the masks of new images yourself; or segment the images again with overwrite, which replaces the masks there now, hand corrections included (keep a copy). Correcting some masks by hand is fine. |
| `masks_made_differently` | The masks there were made in more than one way: segment every image again in one. |
| `segmentation_not_available` | Cellpose, its model or the recorded device is not here. |
| `segmentation_differs` | The model file, a version or a setting is not the recorded one. |
| `field_not_segmented` | Cellpose failed on this image; the message says why. Its folder is kept: to try again, give a new one. |
| `field_folder_exists` | The folder given is already there, for example from an attempt that failed: give a new one. |

By default the image must stay unchanged for two seconds (`settle_seconds`). A pause of the
microscope longer than that is not noticed by this check alone, but a file that lacks pixels or
part of its header is refused.

A small run holds one image, so its intensity and balance checks say nothing about the experiment.
Run the whole experiment again when acquisition ends: that run is the one to analyse and keep.

**Many images one after another.** `field_session.FieldSession` registers images as above, with the
same runs and the same refusals, and reads the description and each image once. Say for each mask
where it comes from before you start:

| Source | What happens |
|---|---|
| no mask named | No mask is looked for. |
| `"folder"` | You save the mask of each image in the masks folder. An image without its mask is refused (`field_mask_missing`). |
| `"cellpose"` | Cellpose makes the mask, as those of the first images were made. |

<details>
<summary><strong>Python — Register images one after another</strong></summary>

<!-- example: field-session -->
```python
from morphobricks_preprocessing.field_session import FieldSession

session = FieldSession(
    "my_experiment_MorphoBricks_Preprocessing",
    {"Cells": "cellpose"},  # leave this out when you use no masks
    segmented_folder="live/segmented",
)
field = session.register("treated/repeat_01/field_03.tif", "live/field_03")
```

</details>

If you describe or preprocess the experiment again, the next image follows the new description. With
`"cellpose"`, an image that has a mask Cellpose did not make, or that you corrected, is refused
(`mask_already_there`), and the mask is not changed. To use your own masks, choose `"folder"`.
A field taken again under the same name is refused in the same way when it has a mask of the earlier
image: move that mask away and register the image again, and Cellpose makes a new one.

**Messages while you acquire.** Name a `fields_folder` for the small runs, and the session tells you
at once what is wrong with an image, so that you can correct the microscope. The checks and limits
are those of a normal run. A message never stops or drops an image.

<details>
<summary><strong>Python — Get messages about each image at once</strong></summary>

<!-- example: field-messages -->
```python
from morphobricks_preprocessing.field_session import FieldSession
from morphobricks_preprocessing.settings import live_limits, load_settings

session = FieldSession(
    "my_experiment_MorphoBricks_Preprocessing",
    fields_folder="live/fields",
    leave_out=live_limits(
        load_settings()
    ),  # your limits; none are set here, so nothing is left out
)
for message in session.at_start:
    print(message.code, message.text)
field = session.register("treated/repeat_01/field_03.tif", "live/fields/field_03")
for message in field.messages:
    print(message.code, message.text)
for reason in field.left_out:
    print("left out:", reason.channel, reason.setting, reason.value, reason.limit)
```

</details>

| Code | What it says |
|---|---|
| `saturated_image`, `saturated_signal` | Too many saturated pixels in a channel. |
| `no_intensity_spread`, `channel_without_finite_pixels` | A channel is blank. |
| `image_intensity_outlier` | Far brighter or dimmer than the other images of its condition and repeat. |
| `possible_channel_swap`, `ambiguous_channel_swap` | Channels look like each other's, compared with those images. |
| `few_whole_outlines` | Fewer than 10 whole outlines, where the middle one of those images has 10 or more. |
| `outlines_without_partner` | Many outlines without a partner, such as cells without a nucleus: at least `unmatched_outlines_limit`, and at least `image_fold_limit` times their share in those images. |
| `not_compared_yet` | A note (`warning` is false): too few images of this condition and repeat, as in a new condition. |
| `left_out` | Your own limits leave the image out. |
| `no_limit_set`, `limits_not_for_z_stacks` | Said at the start: your `[live]` settings name channels but set no limit, so nothing is left out; the experiment has Z-stacks, which your limits never leave out. |
| `W_AXIS_UNCALIBRATED`, `first_images_not_compared`, `first_masks_not_counted` | Said at the start: no pixel size in micrometres; the first run was made with another version; the masks of the first images were not counted. |

- An image is compared with the first run and the images registered so far, of the same condition and
  repeat. It can stand out only once others are there: `session.messages()` compares every image
  registered with all there are now.
- After a stop, open the session again with the same `fields_folder`: it reads the small runs there
  and gives the same messages. An image that was changed or removed since is not compared with.
- `live_messages.json` in the folder of each image keeps its messages, and why it was left out.
- To leave out poor images automatically, set limits in the
  [`[live]` section](settings.md#limits-for-a-running-acquisition-live) of your settings file. The
  image stays in the experiment: exclude it yourself from the run of the whole experiment.
- No message names a blurred image, and a blur that hardly changes how bright the image is gives no
  message at all; a sharpness limit of your own, `min_laplacian_variance` in that section, finds it.
- Differences between repeats and conditions, uneven light and the final outliers need every image:
  read them in the report of the whole run.

## Preparing images from a viewer or a short form

Two functions do all the steps above in one call. They are for programs with a small window, such as
a plug-in of an image viewer. Each result is an ordinary run folder, which every later tool opens
with `RunInputs.open`, inside a **new** folder: nothing is ever written over.

### The image that is open

`prepare_open_image` takes pixels, not a file: one 2-D array per channel, and the masks if there are
any. It asks nothing about conditions or repeats, and the folder says that none was stated.

<details>
<summary><strong>Python — Save the open image as a run folder</strong></summary>

<!-- example: open-image -->
```python
import numpy as np
import morphobricks_preprocessing as mp

rng = np.random.default_rng(1)
dna, actin = rng.integers(0, 4000, (2, 128, 128), dtype=np.uint16)
cells = np.zeros((128, 128), dtype=np.int32)  # 0 is background, one number per object
cells[10:40, 10:40], cells[60:90, 50:80] = 1, 2
region = np.zeros((128, 128), dtype=bool)  # true and false: an area in which to measure
region[:, :64] = True

prepared = mp.prepare_open_image(
    {"DNA": dna, "Actin": actin},
    {"Cells": cells, "Region": region},
    0.325,  # the side of a pixel, in micrometres; None if it is not known
    "field 01",
    "results",
)
for issue in prepared.warnings:
    print(issue.message)
inputs = mp.RunInputs.open(prepared.output_folder)
print(prepared.output_folder, inputs.fovs()[0].channel_ids)
```

</details>

| Topic | What happens |
|---|---|
| Masks | Whole numbers are objects (`instances`); true and false is an area (`binary`). |
| Names | A name that files or tables cannot hold is changed, with a warning; `channels` and `masks` of the result give the names used. |
| Result | `results/field 01_open_image/` holds `experiment/` and `masks/` (the files written from the pixels), `preprocessing/` (the run folder) and `open_image.json` (what was stated, and the names as given). A second call makes `field 01_open_image_2`. There is no report page. |
| Condition and repeat | `single`, as for any image that is in no condition folder. |
| Refused | Colour images, films and Z-stacks; channels of different sizes or pixel types; a mask of another size, or one that is not whole numbers or true and false; a pixel size that is not a length. |

One image shows no difference between conditions: that needs a folder of images with biological
repeats.

### A folder of images

`prepare_folder` takes the conditions and repeats from the folder names, as the other routes do. Call
it first with `check=True`: it returns the table to show and writes nothing. When the person says
that the table is right, call it again with `accept_ids=True` and `check=False`.

<details>
<summary><strong>Python — Check a folder, then prepare it</strong></summary>

<!-- example: prepare-folder -->
```python
import dataclasses

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

answers = wf.FolderAnswers(
    channels=["DAPI", "Actin"],  # in the order they are stored
    image_type="channels",  # or "rgb" for colour images
    comparable=True,  # in each repeat, all was prepared and imaged the same way
    confirmed_on="2026-07-01",  # the day this was answered
)
found = mp.prepare_folder("my_experiment", None, answers, "results", True)
for row in found.table:
    print(row.condition, row.repeat, row.images, row.pixel_size)
for issue in (*found.problems, *found.warnings):
    print(issue.message, issue.action)

if found.ready:  # and the person has read the table and says that it is right
    answers = dataclasses.replace(answers, accept_ids=True)
    made = mp.prepare_folder("my_experiment", None, answers, "results", False)
    print(made.output_folder)
```

</details>

The second argument is the masks folder, or None. `masks={"Regions": "binary"}` in the answers says
that a mask type is an area; a type that is not named is taken as objects, with a warning. A folder
whose name cannot be an ID is given one, which the table shows (`condition_id`): `control` becomes
`ctrl`. Other names are given with `ids=`, as in the [quick start](#quick-start). A question the
answers have no place for, such as Z-stacks or different channel layouts, stops the
preparation: use the notebook or the steps above.

Both functions raise `workflow.NotPrepared` when nothing can be prepared, and then keep nothing.
`str(error)` is a sentence to show; `error.code` and `error.issues` are for programs.

## Running again and excluding images

The same rules hold for the notebook, Python (`preprocess_dataset`) and the command line
(`run`).

Run the notebook or `run` again after adding, changing or removing images:

- only new and changed images are read; rows of unchanged images are kept (Z-stacks kept as
  volumes are read again every time);
- rows of deleted or renamed images are removed (a renamed image counts as removed and
  added);
- everything is recomputed when the bin count, the histogram range, the axis roles or the
  pixel type changed,
  when the table was edited by hand or written by an earlier version of the brick, or when
  you ask for it (`--mode full`, `mode="full"`);
- changing only the image type reads nothing again: the histograms are the same for both
  types, and only the manifest records the new type.

**A damaged image never stops a run.** It is left out and named in the messages, on the report page and
in the manifest (`damaged_images`), and `run` ends with exit code 3 (`RunResult.damaged` in Python). The
next run tries it again. It is missing from every result, and is never counted as a field without
objects.

To leave out other images, list them under **Exclude images** (one per
line) or pass `--exclude`. Excluded images are not read, are listed in the messages and the
manifest, and their earlier rows are removed. Remove them from the list to analyse them
again.

A later `run` in the same output folder reuses what the earlier run recorded: the axis roles,
the masks folder, the exclusions, the image type and the settings. An option you give that
differs is used and reported as a change. An interrupted run resumes.

**After upgrading from v0.9 or before.** Its run manifest is not read, so the first run
recomputes every row and reuses no recorded input: give the axis roles, masks and exclusions
again. Later bricks refuse such older runs until they are run again. The run writes
`plane_histograms.parquet` and removes the old `plane_histograms.csv`.

**After any later upgrade** of preprocessing or normalization, the first run in the same output
folder keeps your recorded inputs and reads every image again to recompute its histograms and
image quality values. `plan_preprocessing(...).reread` says so before the run, with the reason and
roughly how long it takes (None: earlier rows can be reused); the command line and the notebook
show the same text. The run report names the versions. The runs after it reuse them.

**A run made by a newer version.** An older preprocessing never runs into an output folder whose
run was made by a newer one: the run, its plan and the mask step stop before anything is read or
written (`RUN_FOLDER_VERSION`), naming both run manifest versions. Update first (install the
current release of the MorphoBricks tool you are using), or choose a new output folder. Newer
means a later run manifest version only. An older run is not read either: say again which axes, exclusions,
masks folder and settings to use, and every image is read again.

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

`wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v3")` writes a binary tissue
region for each 8-bit RGB image of a run (the `he-mask` extra). `he_tissue_v3` (the
default, and the only rule) aims to keep every kind of tissue. It is provisional: inspect the masks, declare them `binary`, run again
and validate, and use them as a region in the next tool, never as cells. The complete example
is on the [masks page](masks.md#he-tissue-masks).

## Cellpose

`wf.segment_dataset(output_folder, wf.SegmentationChoice(...), masks_folder=...)` segments a
registered dataset with Cellpose (installed separately; never on the command line), its channels
chosen by channel ID; the device is never replaced by the CPU. A time-lapse is segmented one
time point at a time into one mask plane per time point (`TYX`; `plane_progress` is told each
time point); an image with more than one Z plane fails. The result's `left_over` lists the hidden
files a killed run left in the type's folder (`stray_backups` and
`segmentation_left_over.stray_temporaries`; reported, never deleted). The complete example is on
the [masks page](masks.md#cellpose), and the settings on the [settings page](settings.md).

## Calibration and conversion

Stated pixel sizes are `wf.calibration_entry(target, axis, size, unit)` statements written with
`wf.update_calibration(output_folder, change)` (read and written under the lock); the next run
records them. Named-axis copies, OME-Zarr copies and Z projections are previewed with
`wf.preview_conversion(experiment, mapping, destination, ...)` and written with
`wf.convert_experiment(...)`, with an explicit `projection=wf.Projection("max")`; describe and
run the copies as their own experiment. Complete tested examples are on the page
[Calibration, axes and conversion](calibration-and-conversion.md#complete-examples).

## Inspection thumbnails for other bricks

Another brick renders the images, masks, regions and class images its run measured with
`morphobricks_preprocessing.inspection_render` (Spec ADR 0015 I1c). Reduce a channel by area
average from an array it holds (`reduce_array`, with `axes="CYX"` or `"YXC"` for a 3-D array)
or window by window from a run's window reader (`read_reduced`, `reduce_windows`; a large plane
is never read whole). Then call `render_channel(reduced, "measured", limits)` or
`render_channel(reduced, "display_only")`, or `render_overlay(reduced, regions, ...)` for
boolean regions on the input. A map that is NaN outside its region (a fibre map) is reduced
with `undefined="nan"`, its empty blocks drawn magenta; a class image is reduced by majority
(`reduce_class_array`, with its declared classes) and drawn by `render_classes`. Each returns a
`Thumbnail` with its PNG bytes and `record()`. The rules and constants are in
[contract §23](contract.md#23-inspection-thumbnails-spec-adr-0015-i1b-i1c).

## Errors

Expected problems are returned, not raised: `ValidationIssue`s in `issues` (stable `code`,
`message`, `paths`, `action`) and plain-language `blockers`. Exceptions mean the request
itself cannot be applied: `DescribeRefused`, `MasksNotRegistered`, `TissueMasksRefused` and
`SegmentationError` carry a `code` or `codes`; publication refusals (`PublicationRefused`,
`DraftExists`, `OutputLockedError`) leave everything as it was. A `ValueError` from a wrong
argument has no code.

## Lower-level functions

The workflow functions above are built on lower-level functions, which the command line and the
notebook also call. A script rarely needs them; they are listed here so that you can find them
in the API. Each one's docstring gives its full signature.

| Function | What it does |
|---|---|
| `preflight(folder, masks_folder=None, mask_axes=None)` | Reads the folders and headers. `suggested_mapping` is the headers' suggestion of axis roles, not your confirmation: edit it with `mapping.with_role(index, role)` after looking at the images. |
| `run_experiment(folder, mapping, ...)` | The run behind `preprocess_dataset`. Without a published description it writes nothing and returns `A_DESCRIPTION_REQUIRED`. |
| `RunMode(workers=..., max_ram=..., lab_links=...)` | How the run reads images, and the lab-tool links (from `read_lab_links("links.json", confirmed=True)`). |
| `RunMode(keep_z_stacks=True)`, `plan_preprocessing(..., keep_z_stacks=True)` | Keep images with several depth slices as volumes; None (the default) takes the earlier run's choice, and without one the run stops with `z_stacks_not_chosen` |
| `calibration_entry`, `write_calibration` | Write stated pixel sizes, as [`calibrate`](cli.md#stating-pixel-sizes-calibrate) does. The next run records them, and `RunInputs.pixel_sizes` gives every image's sizes with their source. |
| `check_table(path, limits)`, `repeat_boxes(report, channel=)` | The intensity checks of any written histogram table, with `IntensityCheckSettings` limits. |
| `review_axes`, `review_image_type` | The suggested image type and whether RGB is possible. The suggestion is never applied for you. |
| `scan_masks(masks, folder, thresholds=)`, `write_mask_report` | Read the masks' pixels and suggest their relationships (`hierarchy`, `hierarchy_cycles`); `DEFAULT_THRESHOLDS` holds the thresholds. |
| `biological_repeats(...)` | The biological-repeat folders as `BiologicalRepeat` objects, technical repeats merged. |
| `open_ngff(path)` | Opens the first image of an OME-Zarr store as an `NgffImage`, without reading its pixels. |
| `read_mask`, `check_labels`, `pair_counts`, `piece_counts` | One mask's pixels and the counts behind the relationship report. A negative label or one above 2,147,483,647 (the int32 limit of every MorphoBricks brick) is refused. |

The details that matter when you use them:

- `run_experiment` writes `experiment_design.csv` from the published description and takes no
  design. Later bricks read the pairing from the description through `RunInputs.fovs()`.
- Lab-tool links are recorded only in the manifest's `lab_links`; `confirmed=True` is your
  confirmation of their repeat codes.
- `preprocess_dataset(plan, consumer="morphoobjects")` (and `register_dataset(...,
  consumer=)` for a fast-mode description) checks the run for the app that will read it, before
  any pixel is read; `consumer_manifests=[("ID", path)]` adds a bundled manifest and
  `no_consumer=True` checks none. Without a consumer nothing is checked: the manifest records
  the available ones (contract §9.6).
- With `RunMode(workers=4)` or `RunMode(workers="auto", max_ram=8 * 2**30)` several images are
  read at once, each in its own thread. The outputs are byte for byte those of `workers=1`.
  `RunMode()` is the default of every route: one image at a time when they are small, else Auto
  under half the memory available when the
  run starts. The choice is recorded in `run_execution.json`, and `result.serial_reason` says
  why the default read one image at a time. `progress` is still called in the calling thread.
- `result.intensity` holds the intensity summaries and findings, each with its channel:
  `.warnings`, and `.notes` for the checks that could not be made.
- `run_experiment(..., image_type="rgb")` records the image type; without it the manifest
  records none.
- OME-Zarr label images are found automatically, except for mask types listed in
  `ignored_masks.toml`. `mask_axes={"Cells": "TYX"}` states the axes of a mask type whose files
  do not name them.
