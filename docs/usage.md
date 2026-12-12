# Register your dataset

Registering a dataset prepares your organised images as a reusable, validated MorphoBricks
dataset: an output folder that records what your experiment is (conditions, biological
repeats, channels, axes, pixel sizes, masks), the checks made on it, and one intensity
histogram per channel of every image plane. Every compatible MorphoBricks analysis tool starts
from this folder. Publishing the experiment description with `register_dataset` is one step of
the process, not all of it. Your images are never changed: everything is written to the
separate output folder.

## Before you start

**Organise your images first.** The folders give every image its condition and repeats:
see [Organise your data](organise-your-data.md).

**Choose a route.** Each route registers the same dataset:

- **The notebook** [`MorphoBricks_Preprocessing.ipynb`](../notebooks/MorphoBricks_Preprocessing.ipynb),
  a widget app for Google Colab, JupyterLab and LabConstrictor: you click through seven steps.
  It is the most complete route: it can also edit an existing description, change the pairing
  of repeats and describe acquisitions with different channel layouts.
- **Python**, from a script or a notebook cell: the functions this page shows. Everything the
  notebook records can be stated from Python.
- **The command line** (`morphobricks-preprocessing`): the same steps for a new experiment with
  one channel list shared by every image. Editing a published description, explicit pairing
  and per-acquisition channel layouts need Python or the notebook; Cellpose segmentation is in
  the notebooks and Python only.

Which outputs the tests prove identical between the routes is in the
[user guide](advanced/user_guide.md#1-three-ways-to-run-it-and-where-they-differ).

**What you decide.** Nothing is guessed. Every scientific statement is yours, and the brick
records it: what each channel is and in which order it is stored, which folders are which
condition and biological repeat, whether the biological repeats were prepared and imaged
comparably, the role of each image axis, the pixel sizes the headers do not give, and what
each mask is. Suggestions (proposed IDs, suggested axes, the suggested image type) are shown
for you to review, never applied by themselves.

**What the brick does not do.** It does not correct images (no flat-field, no background
subtraction) and it does not normalise them; later bricks normalise from its histograms.

**What you need.** Python 3.11 or newer, Git and an internet connection (the package is
installed from GitHub, not from a package index); for the notebook, JupyterLab or Google Colab.
Somewhere to write the output, outside the experiment folder: by default a folder next to it,
named `<experiment>_MorphoBricks_Preprocessing`.

## Installation

Install into a new Python virtual environment:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

This installs the release v0.10.1 and its command `morphobricks-preprocessing`. The optional
extras (OME-Zarr input, the H&E tissue mask, the notebook widgets), special environments and
installation problems are on the [advanced installation page](advanced/installation.md). The
notebook installs the release it was made for by itself, in its cell 1.

## Prepare your inputs

Before you start, know the answers to these questions. Each one is a statement you make, and
the brick records it:

| Information | What you must know | When it is not simple |
|---|---|---|
| Experiment folder | Where the organised images are. | [Organise your data](organise-your-data.md) |
| Conditions and repeats | The actual experimental design: which folders are matched preparations. | [Explicit identities and pairing](advanced/describe-your-experiment.md#explicit-pairing) |
| Channel identities | The biological meaning of each channel and the order in which it is stored (C0, C1, ...). | [Different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers) |
| Image type | Separate channels (`channels`, for example fluorescence) or colour images (`rgb`). | [Supported images](advanced/user_guide.md#reference-c-supported-images) |
| Axes | The meaning of each image dimension (channel, time, depth, Y, X). | [Axes](advanced/calibration-and-conversion.md#what-differs-from-the-standard-workflow) |
| Calibration | Verified pixel sizes, when the headers do not give the right ones. | [Stating pixel sizes](advanced/calibration-and-conversion.md#stating-pixel-sizes) |
| Comparability | Whether the samples of each biological repeat were prepared and imaged comparably. | [Comparability](advanced/describe-your-experiment.md#comparability) |
| Masks | Which masks exist, and what each represents (instance labels or binary). | [Masks](advanced/masks.md) |

Z-stacks must be projected to 2-D copies first, and images whose axis metadata are wrong are
corrected by writing copies: see [calibration, axes and conversion](advanced/calibration-and-conversion.md).

### Prepare your images with preprocessing

Every MorphoBricks brick that analyses an experiment starts from a registered dataset. If you
came here from another brick, these are the steps:

1. Arrange the images in condition and biological-repeat folders, as in
   [Organise your data](organise-your-data.md).
2. Describe the experiment and run preprocessing: the notebook's seven steps, or the example in
   [Your first analysis](#your-first-analysis).
3. Give the output folder (`my_experiment_MorphoBricks_Preprocessing`) to the next brick. It
   reads the dataset from there, not from your experiment folder.

## Your first analysis

![The registration workflow: organise, discover and describe, review and publish, validate and plan, preprocess, the registered dataset, then downstream bricks; optional branches for conversion, calibration and masks](images/workflow.svg)

Registration takes seven steps, each a function in Python:

| Step | Purpose | Python function |
|---|---|---|
| Discover | Identify the folders and propose identities for them. | `scan_dataset` |
| Describe | Review your scientific statements against the image headers. | `describe_dataset` |
| Publish | Record the confirmed experiment description. | `register_dataset` |
| Validate | Check the described inputs. | `validate_dataset` |
| Plan | Resolve the run's inputs and what it requires. | `plan_preprocessing` |
| Preprocess | Read the image pixels and compute the histograms. | `preprocess_dataset` |
| Open | Verify and use the registered dataset. | `RunInputs.open` |

- **Discover** reads the folder names only and proposes an ID for each condition, biological
  repeat and technical repeat (`scan.draft`), with the questions you must answer
  (`scan.open_questions`). Nothing is written.
- **Describe** checks your statements (channels, image type, IDs, comparability) against every
  image header and says what is still missing (`blockers`) or wrong (`issues`). Nothing is
  written.
- **Publish** writes the description, `morphobricks.toml`, in the output folder, only when
  nothing is missing. A published description is never overwritten by a new fast description.
- **Validate** checks the folders, the image headers and any masks against the published
  description, and writes a report.
- **Plan** reads the headers and states where each input of the run comes from (the axis roles,
  the image type, exclusions, masks); a plan that is not ready lists its `problems`.
- **Preprocess** reads one 2-D plane at a time and writes `plane_histograms.parquet` and the
  run's records. A rerun reads only new or changed images.
- **Open** is what every later brick does: it refuses a folder whose run was stopped or is not
  current, or an experiment holding images or masks the run did not record.

The example experiment has two conditions and one biological repeat, every image storing
collagen then fibronectin:

```text
my_experiment/
    ctrl/repeat_1/image_01.tif, image_02.tif
    treated/repeat_1/image_01.tif, image_02.tif
```

**Review before you confirm.** In the examples, `accept_ids=True` (`--accept-ids`) accepts the
proposed IDs, and `comparable=True` (`--comparable`) states that the samples of every biological
repeat were prepared and imaged comparably. Give them only after you have reviewed the proposed
IDs and your actual experiment: they are your scientific statements, not settings to get past a
question. Replace the folder, the channel names and the date with your own.

<details>
<summary><strong>Python</strong></summary>

<!-- usage: first-analysis -->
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

</details>

<details>
<summary><strong>Command line (CLI)</strong></summary>

<!-- usage: first-analysis-cli -->
```bash
morphobricks-preprocessing describe my_experiment
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment
morphobricks-preprocessing run my_experiment
```

The first `describe` is a preview: it prints the proposed IDs and the open questions, and
writes nothing. The second publishes the description. `check` validates the described inputs
and writes its report; `run` plans and preprocesses, and prints the output folder. Each command
stops with a non-zero exit status and says what to fix when it cannot go on.

</details>

Axis roles are read from the headers when every image names its axes (`plan.axes_source` is
`"headers"`); otherwise state them: `axes=mp.AxisMapping("CYX", ("C", "Y", "X"))` in Python,
`run --axes CYX` on the command line. When acquisitions store different channels or orders,
answer each acquisition on its own
([different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers)).

**In the notebook.** Open
[the preprocessing notebook](../notebooks/MorphoBricks_Preprocessing.ipynb) and run its three
code cells in order: **1. Install**, **2. Mount Google Drive** (Colab only) and **3. Run
preprocessing**, which opens the app. Its seven steps are the same workflow:

| Notebook step | What you do | Workflow step |
|---|---|---|
| 1. Images | Give the experiment folder; check the folders and image headers. | Discover, later Validate |
| 2. Axes | Confirm what each image dimension is, and the pixel sizes. | the plan's axes; calibration and conversion |
| 3. Channels | Confirm the image type, name each channel in its stored order. | Describe |
| 4. Masks | Say what each mask type is (nothing to do without masks). | Masks (optional) |
| 5. Design | Confirm conditions, biological repeats and their comparability. | Describe |
| 6. Check and save | Review and publish the experiment description. | Describe, Publish |
| 7. Run | Compute the histograms. | Plan, Preprocess |

Masks and Cellpose are optional and come after a first run: declare the masks, run again with
the masks folder, then validate them ([masks](advanced/masks.md)). Cellpose
segmentation is in [`MorphoBricks_Cellpose.ipynb`](../notebooks/MorphoBricks_Cellpose.ipynb),
in the combined notebook
[`MorphoBricks_Preprocessing_Cellpose.ipynb`](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb)
and in Python ([Cellpose](advanced/masks.md#cellpose)).

## Change the settings

Settings change how the run is executed and checked, never your scientific statements. Every
setting, its default, its unit and its help are declared once in the package's
`defaults.toml`. A settings file is TOML with a `[common]` section for the run and a
`[cellpose]` section for segmentation. The essential workflow has four steps:

1. Load the defaults, or an existing settings file.
2. Change the settings you need.
3. Save the settings file.
4. Give it to the run.

The settings you are most likely to change are `mode` (`restart`, the default, reuses the rows
of unchanged images; `full` reads every image again), `workers` (images read at once; `auto` by
default, and the outputs are the same for any number) and `verify_content` (reuse earlier rows
only when the image's SHA-256 is the one recorded).

A key the file names wins; a key it leaves out keeps the value the earlier run recorded, else
the default. A partial file therefore changes only what it names. The examples below, run after
the first analysis, read every image again:

<details>
<summary><strong>Python</strong></summary>

<!-- usage: settings -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing.settings import load_settings, save_settings, update_settings

settings = load_settings()  # the defaults; or load_settings("run.toml")
settings = update_settings(settings, {"common": {"mode": "full"}})
save_settings(settings, "run.toml")

plan = mp.plan_preprocessing("my_experiment")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan, settings="run.toml")
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(result.read)  # every image, read again
```

</details>

<details>
<summary><strong>Command line (CLI)</strong></summary>

<!-- usage: settings-cli -->
```bash
morphobricks-preprocessing settings -o run.toml
morphobricks-preprocessing run my_experiment --settings run.toml
```

The first command writes every setting at its default to `run.toml`. Before the second, open
`run.toml` in a text editor and change the line `mode = "restart"` to `mode = "full"`.

</details>

The run's inputs are not settings but your answers, given to `plan_preprocessing` (or `run`):
`axes`, `masks_folder`, `image_type` and `exclude` (images to leave out, such as a damaged
file). Omitted and explicit inputs differ: `exclude=None` keeps the earlier run's exclusions,
`exclude=()` clears them; `masks_folder=None` keeps the recorded masks folder,
`masks_folder=False` drops it.

Every setting, its unit, its default and what it affects are on the
[settings page](advanced/settings.md). Special circumstances have their own pages:
[different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers),
[explicit axis roles](advanced/calibration-and-conversion.md#named-axis-copies-of-images-that-do-not-name-their-axes),
[calibration corrections](advanced/calibration-and-conversion.md#stating-pixel-sizes),
[external masks](advanced/masks.md#existing-masks),
[Cellpose](advanced/masks.md#cellpose),
[H&E tissue masks](advanced/masks.md#he-tissue-masks),
[Z projections and image conversion](advanced/calibration-and-conversion.md#projecting-z-stacks).

## Check that it worked

After a run, the output folder holds:

| File | What it means |
|---|---|
| `plane_histograms.parquet` | One row per image plane, with one intensity histogram per channel: the table later bricks read. |
| `morphobricks.toml` | Your published experiment description. |
| `experiment_design.csv` | The design derived from the description: repeat groups and their confirmation. |
| `run_manifest.json` | What the run read and recorded: images, fingerprints, axes, pixel sizes, settings. |
| `discovery_report.json`, `.txt` | The checks of the folders and headers, with every warning. |
| `image_qc.csv` | Image quality measures, one row per plane and channel. |
| `run_execution.json` | How the images were read (workers, memory). |

In Python:

- `result.written` is True when the run succeeded and wrote its output, in
  `result.output_folder`; `result.read` lists the images whose pixels were read in this run and
  `result.unchanged` those kept from an earlier run; `result.issues` lists errors and warnings.
- `result.intensity` holds the intensity checks of the written table. Its warnings (outliers,
  saturated pixels, narrow histogram ranges, channels that look alike or swapped, a biological
  repeat that differs from the others such as `repeat_intensity_shift`) are prompts to look,
  not verdicts: they never change a result and never stop a run.
- `mp.RunInputs.open(result.output_folder)` opens the dataset as every later brick does. It
  refuses an experiment holding images or masks the run did not record
  (`UnrecordedFilesError`): run again after adding images or masks.

On the command line, `run` prints the output folder and the warnings; in the notebook, the final
message says the table was written.

**Give the output folder, not the experiment folder, to the next brick.** For example,
`my_experiment_MorphoBricks_Preprocessing`. An existing registered dataset can be reused by every
compatible brick; rerunning reads only new or changed images and reuses every input the
earlier run recorded.

**A successful run does not prove that your samples are comparable.** It checks the files and
records your statements; whether the biological repeats were prepared and imaged comparably
remains your scientific judgement, helped by the intensity warnings.

What each file and warning means, what to do when a run stops, and how a later brick opens the
folder: [Outputs and quality control](advanced/outputs-and-quality-control.md). Every output file
is described in the [user guide, Reference F](advanced/user_guide.md#reference-f-output-files).

## If something does not work

Expected problems are returned, not raised: issues with a stable `code`, a `message`, the
`paths` concerned and an `action`, and plain-language `blockers`. Exceptions mean the request
itself cannot be applied. The most common ones:

| Symptom | Reason | Action |
|---|---|---|
| `A_DESCRIPTION_REQUIRED` | The output folder has no published description (`morphobricks.toml`). | Publish it: `register_dataset`, `describe --publish` or notebook step 6. |
| `registered.published` is False | Some answer is still open (`blockers`). | Give the statement each blocker names, then register again. |
| `R_FAST_LAYOUT_CONTRADICTION` | Some acquisitions have other channels than your list. | Describe each acquisition on its own ([different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers)). |
| `tiff_outside_leaf`, `folder_too_deep` | The folders do not follow the hierarchy. | Rearrange them ([Organise your data](organise-your-data.md)). |
| `z_stack_not_supported` | An image has more than one depth slice. | Make 2-D projections, then describe and run the copies ([projections](advanced/calibration-and-conversion.md#projecting-z-stacks)). |
| `axes_*` errors, or `plan.problems` asks for `axes` | Your roles disagree with the header, or no roles are given or recorded. | Correct the roles, pass `axes=` (`--axes`), or write named-axis copies. |
| `output_locked` | Another run holds the output folder, or a run was stopped. | Wait, or remove the lock of a stopped run when no other session uses the folder. |
| `source_changed_during_run`, `UnrecordedFilesError` | Images or masks changed during the run, or were added after it. | Wait until nothing writes to the folders, register the change and run again ([failures](advanced/outputs-and-quality-control.md#failures)). |
| `earlier_run_changed` | Another run was published in the output folder after you planned. | Plan again. |
| `image_over_max_ram` | With `workers = "auto"` and a `max_ram` you gave, one image needs more memory than the cap leaves. | Raise the cap, lower `memory_limit`, or use 1 worker. |
| `workflow.DraftExists` | The folder holds the notebook's saved answers (`morphobricks.draft.json`). | Finish them in the notebook, or remove that file deliberately. |
| Every row is recomputed | The bins, range, roles or pixel type changed, or the images were read from another place. | Expected. Keep the experiment in one place, and on Colab on Drive. |

Every code is in the [user guide, Reference G](advanced/user_guide.md#reference-g-every-message-code),
and the full troubleshooting table in
[section 14](advanced/user_guide.md#14-troubleshooting). The rest of the documentation is
listed in the [advanced index](advanced/README.md).

**Your dataset is registered and ready to be used by compatible MorphoBricks analysis tools.**
