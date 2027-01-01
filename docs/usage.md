# Register your dataset

Register your experiment once and reuse the resulting output folder with compatible MorphoBricks tools.

Preprocessing records your experimental design and image metadata, checks your images and computes intensity histograms. Your original images are not modified or normalised.

## Before you start

Follow [Organise your data](organise-your-data.md).

This guide assumes that your images have correct metadata and the same channels in the same order. Special cases are covered in the [advanced documentation](advanced/README.md).

## Installation

**Step 1 — Install MorphoBricks Preprocessing.**

The provided notebook installs the package automatically. If you are using the notebook, skip to step 2.

For standalone Python or command-line use, install into a new environment with Python 3.11 to 3.14 and Git:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.13.0a1"
```

For optional dependencies, including OME-Zarr support, see [Installation in detail](advanced/installation.md).

In one environment, install and update all MorphoBricks programs together. On Windows, keep the images and results in a short folder path.

## Prepare your inputs

**Step 2 — Gather the information about your experiment.**

Have your experiment folder ready and know:

| Information | What you need to know |
|---|---|
| Experimental design | Conditions, biological repeats and pairing. |
| Channels | What each channel shows, in its stored order. |
| Image metadata | Image type, axes and pixel sizes. |
| Comparability | Whether sample preparation and imaging are sufficiently comparable for your intended analysis. |

If you register a dataset for someone else, as an assistant or an agent, ask that person for this
information and for the control. File names and the look of the images do not establish it.

If you already have masks, [organise them alongside your images](organise-your-data.md#organise-your-masks).

For missing or incorrect metadata, see [Calibration, axes and conversion](advanced/calibration-and-conversion.md).

### Prepare your images with preprocessing

Continue with [step 3](#your-first-analysis) to create the registered dataset required by compatible MorphoBricks tools.

## Your first analysis

**Step 3 — Register your experiment.**

The workflow is the same whether you use the notebook, Python or the command line.

![Registration workflow: discover your experiment, review and publish its description, validate the inputs, run preprocessing and obtain a registered dataset](images/workflow.svg)

*Registration workflow. Optional steps are shown with dashed boxes.*

### Using the notebook

**Recommended for your first registration.**

Open [MorphoBricks_Preprocessing.ipynb](../notebooks/MorphoBricks_Preprocessing.ipynb) in Google Colab, JupyterLab or LabConstrictor.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

Run the three notebook cells in order:

1. Install the package.
2. Mount Google Drive (Colab only).
3. Open the interactive app.

Follow the instructions in the app:

**Images → Axes → Channels → Masks → Design → Check and save → Run**

Leave the optional mask step empty if you do not have masks. If your images are Z-stacks, the Axes step asks whether to [keep or project them](advanced/calibration-and-conversion.md#z-stacks-keep-them-or-project-them).

What each step records is in [The notebook app](advanced/user_guide.md#2-the-notebook-app).

### Using Python or the command line

**No images yet?** `morphobricks-preprocessing example --output example` writes 12 small public images with cell and nucleus masks: see [Example data](advanced/example-data.md). The images are then in `example/my_experiment` and the masks in `example/my_masks`. To use them with the commands below, first go into the new folder with `cd example`. Then replace `COL,FN` with the channels of the example, `DNA,AGP,Mito`, and add `--type Nuclei=instances` for its second mask type.

The examples below use an experiment with two conditions, one paired biological repeat and two channels: collagen (`COL`) and fibronectin (`FN`).

<details>
<summary>Example input folder</summary>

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

</details>

Before running an example, change the experiment folder, channel names and order, image type and confirmation date to match your data. The same commands work for time-lapses. Z-stacks need one more choice: [keep or project them](advanced/calibration-and-conversion.md#z-stacks-keep-them-or-project-them).

Review the proposed identities and description before publishing. Confirm [comparability](advanced/describe-your-experiment.md#comparability) only when scientifically justified.

Run the examples section by section, reviewing the results before continuing. Stop if a step fails.

<details>
<summary><strong>Python — Complete registration example</strong></summary>

<!-- usage: first-analysis -->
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

<details>
<summary><strong>CLI — Complete registration example</strong></summary>

Review the proposed identities from the first command before publishing your description with the second.

<!-- usage: first-analysis-cli -->
```bash
morphobricks-preprocessing describe my_experiment
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment
morphobricks-preprocessing run my_experiment
```

</details>

### If you have masks

After publishing the description, use these commands in place of the last two: declare each mask type, check and run with the masks folder, then check the masks. `run --masks` refuses a mask type that the description does not declare. In this example `my_masks` holds only `Cells`. When it holds more types, give one `--type` for each, for example `--type Nuclei=instances --type Tissue=binary`, or leave a type out with `--ignore Tissue`.

```bash
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing --masks my_masks --type Cells=instances
morphobricks-preprocessing check my_experiment --masks my_masks
morphobricks-preprocessing run my_experiment --masks my_masks
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

The same steps in Python, and everything else about masks, are in [Masks](advanced/masks.md).

### Mark the control

The command line has no option for this. In the notebook, choose the control under "What is each condition compared against?" (step 1). In Python, give `reference` for each condition, as in [Explicit pairing](advanced/describe-your-experiment.md#explicit-pairing). Nothing in preprocessing depends on it.

If you need to generate masks, use the [Cellpose notebook](../notebooks/MorphoBricks_Cellpose.ipynb) or the [combined preprocessing and Cellpose notebook](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb).

## Change the settings

**Optional — Keep the defaults for your first registration.**

See [Settings](advanced/settings.md) for all available settings.

The examples below show how to request a full recomputation instead of an incremental rerun.

<details>
<summary><strong>Python — Change preprocessing settings</strong></summary>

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
<summary><strong>CLI — Change preprocessing settings</strong></summary>

<!-- usage: settings-cli -->
```bash
morphobricks-preprocessing settings -o run.toml
morphobricks-preprocessing run my_experiment --settings run.toml
```

Between the two commands, open `run.toml` and change `mode = "restart"` to `mode = "full"`.

</details>

## Check that it worked

**Step 4 — Review your results.**

Preprocessing checks and records the following information:

| What is checked | What to look for |
|---|---|
| Dataset organisation | Missing images or inconsistencies with your experimental description. |
| Images | Unreadable files or incompatible image and pixel types. |
| Channels and axes | Inconsistencies in channel counts, names and dimension roles. |
| Calibration | Missing or inconsistent pixel sizes. |
| Intensity | Unusual images, differences between repeats, saturation and possible channel inconsistencies. |
| Masks | Correspondence with images and compatible dimensions. |
| Dataset integrity | Whether the registered dataset remains consistent with its recorded inputs and outputs. |

### How to interpret the messages

| Result | What to do |
|---|---|
| Error | Fix the problem before continuing. |
| Warning | Inspect the reported findings. |
| Not assessed | Review why the check could not be performed. |

Review the run report. In Python, also inspect `result.intensity.warnings` and `result.intensity.notes`.

A successful run does not establish biological comparability, prove channel identity or guarantee segmentation accuracy. Some checks require sufficient images or biological repeats.

See [Outputs and quality control](advanced/outputs-and-quality-control.md) to understand the checks and their limitations.

To review all of this at once, open `report.html` from the output folder in a web browser:
every route writes the same page. [The report page](advanced/outputs-and-quality-control.md#the-report-page)
explains how to read it.

### Your registered dataset

**Step 5 — Start your analysis.**

By default, preprocessing creates an output folder next to your experiment folder:

```text
my_experiment/
my_experiment_MorphoBricks_Preprocessing/
```

The second folder contains your registered dataset: the experiment description, intensity histograms, manifest and check reports.

> [!IMPORTANT]
> Select `my_experiment_MorphoBricks_Preprocessing`, not the original image folder, in your next MorphoBricks tool.

You can reuse this registered dataset for multiple compatible analyses while its recorded inputs remain current.

To compare conditions, first measure your cells with MorphoFeature or another tool of the MorphoBricks
family, then make the statistics report from its output with
[MorphoCoverage](https://github.com/CellMigrationLab/MorphoCoverage/blob/main/docs/usage.md).

## If something does not work

See [Common dataset problems and how to fix them](advanced/troubleshooting.md).

For special workflows, additional settings and technical details, see the [advanced documentation](advanced/README.md).
