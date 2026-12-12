# Register your dataset

Registering a dataset turns your organised images into a reusable, validated MorphoBricks
dataset: an output folder that records what your experiment is (conditions, biological repeats,
channels, axes, pixel sizes, masks), the checks made on it, and one intensity histogram per
channel of every image plane. Every compatible MorphoBricks analysis tool starts from this
folder. Publishing the experiment description with `register_dataset` is one step of the
process, not all of it. Your images are never changed: everything is written to the separate
output folder.

## Before you start

**Organise your images first**, as described in [Organise your data](organise-your-data.md).
The folders give every image its condition and repeats.

**Choose a route.** Each route registers the same dataset:

- **The notebook** [`MorphoBricks_Preprocessing.ipynb`](../notebooks/MorphoBricks_Preprocessing.ipynb),
  a widget app for Google Colab, JupyterLab and LabConstrictor. It is the most complete route:
  it can also edit a published description, change the pairing of repeats and describe
  acquisitions with different channel layouts.
- **Python**: the functions this page shows. Everything the notebook records can be stated
  from Python.
- **The command line** (`morphobricks-preprocessing`): the same steps for a new experiment with
  one channel list shared by every image. Editing a published description, explicit pairing,
  per-acquisition channel layouts and Cellpose need Python or the notebook.

**Nothing is guessed.** Every scientific statement is yours: what each channel is and its
stored order, which folders are which condition and biological repeat, whether the repeats were
prepared and imaged comparably, the role of each image axis, missing pixel sizes and what each
mask is. Proposed IDs, suggested axes and the suggested image type are shown for you to review,
never applied by themselves. The brick does not correct or normalise images; later bricks
normalise from its histograms.

**What you need.** Python 3.11 or newer, Git and an internet connection; for the notebook,
JupyterLab or Google Colab. The output is written next to the experiment folder, as
`<experiment>_MorphoBricks_Preprocessing`.

## Installation

Install into a new Python virtual environment:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

This installs the release v0.10.1 and its command `morphobricks-preprocessing`. Optional extras
(OME-Zarr input, the H&E tissue mask, the notebook widgets), special environments and
installation problems are on the [installation page](advanced/installation.md). The notebook
installs its release by itself, in its cell 1.

## Prepare your inputs

Know the answers to these questions before you start. Each one is a statement you make, and the
brick records it:

| Information | What you must know | When it is not simple |
|---|---|---|
| Experiment folder | Where the organised images are. | [Organise your data](organise-your-data.md) |
| Conditions and repeats | The actual experimental design: which folders are matched preparations. | [Explicit identities and pairing](advanced/describe-your-experiment.md#explicit-pairing) |
| Channel identities | The biological meaning of each channel and its stored order (C0, C1, ...). | [Different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers) |
| Image type | Separate channels (`channels`, for example fluorescence) or colour images (`rgb`). | [Supported images](advanced/user_guide.md#reference-c-supported-images) |
| Axes | The meaning of each image dimension (channel, time, depth, Y, X). | [Axes](advanced/calibration-and-conversion.md#what-differs-from-the-standard-workflow) |
| Calibration | Verified pixel sizes, when the headers do not give the right ones. | [Stating pixel sizes](advanced/calibration-and-conversion.md#stating-pixel-sizes) |
| Comparability | Whether the samples of each biological repeat were prepared and imaged comparably. | [Comparability](advanced/describe-your-experiment.md#comparability) |
| Masks | Which masks exist, and what each represents (instance labels or binary). | [Masks](advanced/masks.md) |

Z-stacks must be projected to 2-D copies first, and images with wrong axis metadata are
corrected by writing copies ([calibration, axes and conversion](advanced/calibration-and-conversion.md)).

### Prepare your images with preprocessing

Every MorphoBricks brick that analyses an experiment starts from a registered dataset. If you
came here from another brick:

1. Arrange the images as in [Organise your data](organise-your-data.md).
2. Describe the experiment and run preprocessing: the notebook, or
   [Your first analysis](#your-first-analysis) below.
3. Give the output folder (`my_experiment_MorphoBricks_Preprocessing`) to the next brick.

## Your first analysis

![The registration workflow: organise, discover and describe, review and publish, validate and plan, preprocess, the registered dataset, then downstream bricks; optional branches for conversion, calibration and masks](images/workflow.svg)

| Step | Purpose | Python function |
|---|---|---|
| Discover | Identify the folders and propose identities for them; nothing is written. | `scan_dataset` |
| Describe | Check your scientific statements against every image header; nothing is written. | `describe_dataset` |
| Publish | Record the confirmed experiment description (`morphobricks.toml`). | `register_dataset` |
| Validate | Check the folders, headers and masks against the description. | `validate_dataset` |
| Plan | Resolve the run's inputs (axes, image type, exclusions, masks). | `plan_preprocessing` |
| Preprocess | Read one 2-D plane at a time and compute the histograms. | `preprocess_dataset` |
| Open | Verify and use the registered dataset, as every later brick does. | `RunInputs.open` |

The example experiment has two conditions and one biological repeat, every image storing
collagen (C0) then fibronectin (C1):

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

**Review before you publish.** Publishing records your statements as the description every
later tool relies on. Before it:

1. Read the proposed identities: in Python `scan.draft.conditions` and `scan.open_questions`; on
   the command line the output of the first `describe`, which only previews. Each condition,
   biological repeat and technical repeat must match your actual experiment.
2. Check your declarations against the preview: the channel list and its order, the image type,
   and any `blockers` or `issues` the preview reports.
3. Only then give `accept_ids=True` (`--accept-ids`), which accepts the reviewed IDs, and
   `comparable=True` (`--comparable`), which states that every biological repeat was prepared
   and imaged comparably. They are scientific statements, not settings to get past a question.

Replace the folder, the channel names and the date with your own.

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

Run the commands one at a time, in this order, and **stop at the first one that does not
succeed**: it exits with a non-zero status and says what to fix. The first `describe` is the
preview to review; the second publishes. `check` validates the described inputs; `run` plans,
preprocesses and prints the output folder.

</details>

Axis roles are read from the headers when every image names its axes; otherwise state them
(`axes=mp.AxisMapping("CYX", ("C", "Y", "X"))` in Python, `run --axes CYX` on the command line).

**In the notebook**, open
[the preprocessing notebook](../notebooks/MorphoBricks_Preprocessing.ipynb)
(`MorphoBricks_Preprocessing.ipynb`) and run its code cells in order. Its seven steps (Images,
Axes, Channels, Masks, Design, Check and save, Run) are this workflow: step 6 is the review and
publication, step 7 the plan and preprocessing. The notebook step by step is in the
[user guide, from cell 1](advanced/user_guide.md#3-notebook-cells-1-to-3-install-drive-open-the-app).
Cellpose segmentation is in [the Cellpose notebook](../notebooks/MorphoBricks_Cellpose.ipynb)
and [the combined notebook](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb).

## Change the settings

Settings change how the run is executed and checked, never your scientific statements. A
settings file is TOML with a `[common]` section for the run and a `[cellpose]` section for
segmentation. The workflow:

1. Load the defaults, or an existing settings file.
2. Change the settings you need.
3. Save the settings file.
4. Give it to the run.

A key the file names wins; a key it leaves out keeps the value the earlier run recorded, else
the default. The examples below, run after the first analysis, read every image again
(`mode = "full"`; the default `restart` reuses the rows of unchanged images):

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

Every setting, its unit, its default and what it affects are on the
[settings page](advanced/settings.md). Special cases have their own pages:
[different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers),
[explicit axis roles](advanced/calibration-and-conversion.md#named-axis-copies-of-images-that-do-not-name-their-axes),
[calibration corrections](advanced/calibration-and-conversion.md#stating-pixel-sizes),
[external masks](advanced/masks.md#existing-masks),
[Cellpose](advanced/masks.md#cellpose),
[H&E tissue masks](advanced/masks.md#he-tissue-masks),
[Z projections](advanced/calibration-and-conversion.md#projecting-z-stacks) and
[OME-Zarr conversion](advanced/calibration-and-conversion.md#ome-zarr-copies-of-rgb-images).

## Check that it worked

The output folder holds:

| File | What it means |
|---|---|
| `plane_histograms.parquet` | One row per image plane, one intensity histogram per channel: the table later bricks read. |
| `morphobricks.toml` | Your published experiment description. |
| `run_manifest.json` | What the run read and recorded: images, fingerprints, axes, pixel sizes, settings. |
| `discovery_report.txt` | The checks of the folders and headers, with every warning and its action. |

In Python, `result.written` is True when the run wrote its output, in `result.output_folder`;
`result.intensity` holds the intensity warnings, and
`mp.RunInputs.open(result.output_folder)` opens the dataset as every later brick does. On the
command line, `run` prints the output folder and the warnings.

**Give the output folder, not the experiment folder, to the next brick.** A registered dataset
can be reused by every compatible brick; a rerun reads only new or changed images.

**Intensity warnings are prompts to look, not verdicts**: they never change a result and never
stop a run. **A successful run does not prove that your samples are comparable**: whether the
biological repeats were prepared and imaged comparably remains your scientific judgement.

Every output file, warning and failure, and how a later brick opens the folder:
[Outputs and quality control](advanced/outputs-and-quality-control.md).

## If something does not work

Each problem has a stable `code`, a message and an `action`. The most common:

| Symptom | Reason | Action |
|---|---|---|
| The description is not published (`blockers`) | Some answer is still open. | Give the statement each blocker names, then publish again. |
| `A_DESCRIPTION_REQUIRED` | No published description. | Publish it (`register_dataset`, `describe --publish` or notebook step 6). |
| `R_FAST_LAYOUT_CONTRADICTION` | Some acquisitions store other channels than your list. | [Describe each acquisition on its own](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers). |
| `tiff_outside_leaf`, `folder_too_deep` | The folders do not follow the hierarchy. | Rearrange them ([Organise your data](organise-your-data.md)). |
| `z_stack_not_supported` | An image has several depth slices. | [Project the Z-stacks](advanced/calibration-and-conversion.md#projecting-z-stacks). |
| `axes_*`, or the plan asks for `axes` | The roles disagree with the header, or none are given. | State the roles, or [write named-axis copies](advanced/calibration-and-conversion.md#named-axis-copies-of-images-that-do-not-name-their-axes). |
| `output_locked` | Another run holds the output folder, or a run was killed. | Wait, or remove the lock of a stopped run ([failures](advanced/outputs-and-quality-control.md#failures)). |
| `UnrecordedFilesError` | Images or masks were added after the run. | Register the change and run again. |

Every code is in the [user guide, Reference G](advanced/user_guide.md#reference-g-every-message-code),
and the full troubleshooting table in [section 14](advanced/user_guide.md#14-troubleshooting).
The rest of the documentation is listed in the [advanced index](advanced/README.md).

**Your dataset is registered and ready to be used by compatible MorphoBricks analysis tools.**
