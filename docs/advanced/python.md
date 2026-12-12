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
| 5. Preprocess | `plan_preprocessing`, `preprocess_dataset` | `run` | pixels of new or changed images | the run's outputs |
| Masks | `workflow.register_masks` | `declare-masks` | the description | `morphobricks.toml`, `ignored_masks.toml` |
| | `workflow.validate_masks` | `masks` | mask pixels | `mask_relationships.json` |
| | `workflow.convert_masks` | `convert-mask` | mask pixels | masks, `mask_lineage.jsonl` |
| H&E | `workflow.generate_tissue_masks` | `tissue-mask` | RGB pixels | masks, `mask_lineage.jsonl` |
| Cellpose | `workflow.segment_dataset` | (notebook) | image pixels | masks, `segmentation_record.json` |

The step functions are importable from `morphobricks_preprocessing`; every name of the
workflow (results, answer types, refusals) is in `morphobricks_preprocessing.workflow`.

Where the routes still differ: the notebook's *Check and save* publishes through the same
description service as `register_dataset` (`description_service`: candidate, check, one writer),
but from its saved draft; the command line publishes fast mode only (strict answers are Python
and the notebook); the Cellpose notebooks' segmentation and the combined notebook's mask
registration do not yet call `segment_dataset` and `register_masks`. The run's settings are
resolved by one function on every route (`run_request.resolve_run_request`: Python's
`settings=`, the command line's `run --settings FILE`, the notebook's *Load settings*), and the
number of workers defaults to Auto, capped at half the available memory, on every route.

## Quick start

An experiment of two conditions, one biological repeat, every image storing collagen then
fibronectin:

```text
my_experiment/
    ctrl/repeat_1/image_01.tif, image_02.tif
    treated/repeat_1/image_01.tif, image_02.tif
```

```python
import morphobricks_preprocessing as mp

scan = mp.scan_dataset("my_experiment")  # nothing written
print(scan.draft.conditions)  # the IDs proposed for each folder
print(scan.open_questions)  # what you must answer

statements = mp.FastStatements(
    channels=["COL", "FN"],  # the stored order: C0, C1
    image_type="channels",  # or "rgb" with channels=["R", "G", "B"]
    accept_ids=True,  # after reviewing scan.draft
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",  # the day of these statements
)
preview = mp.describe_dataset(scan, statements)  # every image header checked; nothing written
print(preview.ready, preview.blockers, preview.issues)
if not preview.ready:
    raise SystemExit(f"Not ready: {preview.blockers} {preview.issues}")

registered = mp.register_dataset(scan, statements)  # publishes morphobricks.toml
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
print(registered.path)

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

inputs = mp.RunInputs.open(result.output_folder)  # what every later brick opens
```

The output folder is `my_experiment_MorphoBricks_Preprocessing` beside the experiment unless
you give one (`scan_dataset("my_experiment", "elsewhere")`, and the same `output_folder` to the
other steps). Give it to the next brick, for example
`fiberfeatures.run_folder(result.output_folder, settings="fibres.toml")`.

## Describing the experiment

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
`workflow.DraftAnswers`, the answers the notebook saves. Each `UnitAnswer` lists one
acquisition's channel IDs by C position; each `ChannelAnswer` gives the header names you confirm
for that ID. Strict answers need the axis roles you confirm, since each acquisition's channel
count is read through them:

```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

scan = mp.scan_dataset("layouts")
per_condition = {"ctrl": ("DNA", "ACTIN"), "treated": ("ACTIN", "DNA", "FN")}
answers = wf.DraftAnswers(
    "absent",  # no published description yet
    wf.SPEC_COMMIT,
    conditions={  # treated is compared against ctrl; ctrl against nothing ("")
        "ctrl": wf.ConditionAnswer("ctrl", reference=""),
        "treated": wf.ConditionAnswer("treated", reference="ctrl"),
    },
    technical_repeats={k: s.proposed for k, s in scan.draft.technical_repeats.items()},
    repeats={
        k: wf.RepeatAnswer(r.id.proposed, "2026-12-04") for k, r in scan.draft.repeats.items()
    },
    units={
        (row.condition, row.biological_repeat, row.technical_repeat): wf.UnitAnswer(
            per_condition[row.condition], "channels"
        )
        for row in scan.draft.unit_rows()
    },
    channels={
        "DNA": wf.ChannelAnswer(header_names=("DAPI",)),
        "ACTIN": wf.ChannelAnswer(header_names=("Actin",)),
        "FN": wf.ChannelAnswer(header_names=("FN",)),
    },
)
axes = mp.AxisMapping("CYX", ("C", "Y", "X"))  # your confirmation of the roles
preview = mp.describe_dataset(scan, answers, axes=axes)
print(preview.ready, preview.blockers, [i.code for i in preview.issues])
mp.register_dataset(scan, answers, axes=axes)
result = mp.preprocess_dataset(mp.plan_preprocessing("layouts", axes=axes))
```

A missing channel stays missing: a later brick asking for `FN` is refused for `ctrl`, and one
asking for `DNA` reads C0 in `ctrl` and C1 in `treated`. Without `axes`,
`preview.suggested_axes` shows the roles the headers suggest, for you to review. A folder that
holds the notebook's saved answers (`morphobricks.draft.json`) is refused
(`workflow.DraftExists`): finish them in the notebook, or remove that file deliberately.

### Changing a published description

`scan_dataset` compares a published description with the folders and headers, as the notebook
does on reopening: `scan.changed`, `scan.reconciliation.new`, `scan.removals` (one question per
condition whose folders are gone) and `scan.headers_changed`. Start from the published answers,
answer what changed, and register again:

```python
from dataclasses import replace

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

scan = mp.scan_dataset("my_experiment")  # a new repeat_2 folder was added in each condition
answers = scan.published_answers
answers = replace(
    answers, repeats={**answers.repeats, "repeat_2": wf.RepeatAnswer("repeat_2", "2026-12-05")}
)
done = mp.register_dataset(scan, answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X")))
print(done.published, done.blockers)
```

Removed folders are confirmed with `removals=(wf.Removal(question.units, "2026-12-05"),)` for
each `question` in `scan.removals`; changed image counts need `recorded_on="YYYY-MM-DD"`. Then
run again: unchanged images are not read again.

## Validating and preprocessing

`validate_dataset(experiment, output_folder=None, *, exclude=None, masks_folder=None,
mask_axes=None, missing_as_singleton=None, write_report=True)` is `check`: `check.ok`,
`check.issues`, `check.suggested_axes` (a suggestion), `check.image_type.suggested`,
`check.report`. `write_report=False` writes nothing.

`plan_preprocessing` takes the same inputs plus `axes`, reads the headers only, and says where
each input comes from: `plan.axes_source` is `"given"`, `"recorded"` (the earlier run's) or
`"headers"` (every image names its axes); without any, `plan.problems` asks for `axes`.
`preprocess_dataset(plan, *, settings=None, image_type=None, progress=None, run_options=None)`
(everything after `plan` is keyword-only)
runs it with `run_experiment`. `settings` is a settings file (TOML or JSON, ADR 0011), a
mapping of its sections, or a `run_request.RunRequest`, resolved by
`run_request.resolve_run_request(plan, settings)`: each `[common]` key the settings name wins,
then the value the earlier run recorded (bins, histogram range and quantiles,
`min_central_bins`, intensity limits, `verify_content`), then the default; a partial file
changes only what it names. `workers` defaults to `"auto"` capped at half the memory available
when the run starts (`max_ram = 0`: no cap), and to one image at a time when that memory
cannot be read or the default cap cannot hold the largest image to read (the warning
`default_cap_read_serially`, recorded in `run_execution.json` and `result.serial_reason`); a
`max_ram` you give refuses such an image (`image_over_max_ram`). The request is bound to the
earlier run the plan read: if another run is published in the output folder before this one
takes its lock, the run is refused (`earlier_run_changed`); plan again. The plan states the inputs the run will use, `plan.inputs` (each given,
else the earlier run's: exclusions, masks folder and mask axes, `missing_as_singleton`), and
the image type, `plan.image_type_used` with `plan.image_type_source`: given (`image_type=`),
else the one type the published description declares for every acquisition (`"described"`),
else the earlier run's (`"recorded"`). The headers' suggestion is never applied. The command
line's `run` prints this same plan and runs it, so both always agree.

Omitted and explicit inputs differ: `exclude=None` keeps the earlier run's exclusions,
`exclude=()` clears them; `masks_folder=None` keeps the recorded masks folder,
`masks_folder=False` drops it.

## Masks

Masks take four separate steps: register what each mask type is, run preprocessing again so
the run records them, validate them, then use them.

```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "my_experiment_MorphoBricks_Preprocessing"
wf.register_masks(out, {"cells": "instances"}, masks_folder="my_masks")  # your statement
mp.preprocess_dataset(mp.plan_preprocessing("my_experiment", masks_folder="my_masks"))
checked = wf.validate_masks(output_folder=out)  # reads the masks; mask_relationships.json
print(checked.ok, checked.path, [i.code for i in checked.issues])
```

The representation is `instances`, `binary` or `parent_labels`; it is never inferred from a
file. `register_masks(out, ignore=["Unused"])` lists mask types (or OME-Zarr label images) the
runs skip. A refusal raises `workflow.MasksNotRegistered` (`stage`, `codes`, what was written).

`wf.convert_masks(out, "cells", to_instances="CellObjects")` makes instance labels from a binary
mask, `to_classes="Tissue"` one binary mask per class of a class image (`convert-mask` and the
notebook's conversion card run this same loop). A declared mask with no recorded file is
refused (`MasksNotConverted`, `mask_files_not_recorded`); outputs are never overwritten.

## H&E tissue masks

For a run of 8-bit RGB images (the `he-mask` extra installed):

```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "he_MorphoBricks_Preprocessing"
made = wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")
print(made.complete, made.masks_folder, [r.fractions["kept"] for r in made.written])
wf.register_masks(out, {"HETissue": "binary"}, masks_folder=made.masks_folder)
mp.preprocess_dataset(mp.plan_preprocessing(output_folder=out))
assert wf.validate_masks(output_folder=out).ok
```

The rules `he_tissue_v1` and `he_tissue_v2` (the default) are provisional; inspect the masks. `images=None`
(the default) is every image declared RGB; an empty list is refused, never read as "every
image". A run without a masks folder gets `<experiment>_masks` (or `masks_folder=`), recorded by
running preprocessing again. The masks are tissue regions: use them as `region_mask` in the next brick, never as
cells.

## Cellpose

With Cellpose installed (the notebook's *Install Cellpose*, or Cellpose 4.2.1.1 yourself):

```python
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.segmentation_cellpose import Settings

choice = wf.SegmentationChoice(
    mask_type="Cells",
    channels=["ACTIN", "DNA"],
    model="cpsam",
    device="cuda",  # never replaced by the CPU
    settings=Settings(diameter=30.0),
    output="cells",
    channel_roles=["cell", "nuclear"],
)
done = wf.segment_dataset("layouts_MorphoBricks_Preprocessing", choice, masks_folder="masks")
print(done.counts)
```

Then register `Cells` as `instances`, run preprocessing with the masks folder, and validate.

## Calibration and conversion

Stated pixel sizes are `wf.calibration_entry(target, axis, size, unit)` statements written with
`wf.update_calibration(output_folder, change)` (read and written under the lock); the next run
records them. Named-axis copies, OME-Zarr copies and Z projections are previewed with
`wf.preview_conversion(experiment, mapping, destination, ...)` and written with
`wf.convert_experiment(...)`, with an explicit `projection=wf.Projection("max")`; describe and
run the copies as their own experiment. See the [user guide](user_guide.md#5-step-2-axes-and-pixel-size) for what each
statement and option means.

## Errors

Expected problems are returned, not raised: `ValidationIssue`s in `issues` (stable `code`,
`message`, `paths`, `action`) and plain-language `blockers`. Exceptions mean the request
itself cannot be applied: `DescribeRefused`, `MasksNotRegistered`, `TissueMasksRefused` and
`SegmentationError` carry a `code` or `codes`; publication refusals (`PublicationRefused`,
`DraftExists`, `OutputLockedError`) leave everything as it was. A `ValueError` from a wrong
argument has no code.
