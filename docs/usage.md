# Register your dataset

Register your experiment once and reuse the resulting output folder with compatible MorphoBricks tools.

Preprocessing records your experimental design and image metadata, checks your images and computes intensity histograms. Your original images are not modified or normalised.

## Before you start

Follow [Organise your data](organise-your-data.md).

This guide assumes that your images have correct metadata and the same channels in the same order. For other cases, see the [advanced documentation](advanced/README.md).

## Installation

The provided notebook installs the package automatically.

For standalone Python or command-line use, install into a Python 3.11 or newer environment with Git:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

For optional dependencies, including OME-Zarr support, see [Installation in detail](advanced/installation.md).

## Prepare your inputs

Have your experiment folder ready and know:

- **Experimental design:** conditions, biological repeats and pairing.
- **Channels:** what each channel shows, in its stored order.
- **Image metadata:** image type, axes and pixel sizes.
- **Comparability:** whether sample preparation and imaging are sufficiently comparable for your intended analysis.

If your images have missing or incorrect metadata, see [Calibration, axes and conversion](advanced/calibration-and-conversion.md).

## Your first analysis

The registration workflow is the same in the notebook, Python and command line:

1. **Discover:** select your experiment folder.
2. **Describe:** review and confirm the experimental description.
3. **Validate:** check the images against your description.
4. **Preprocess:** compute intensity histograms and run quality checks.

[View the complete workflow diagram](images/workflow.svg).

### Using the notebook

Recommended for your first registration.

Open [MorphoBricks_Preprocessing.ipynb](../notebooks/MorphoBricks_Preprocessing.ipynb) in Google Colab, JupyterLab or LabConstrictor.

Run the installation cell, mount Google Drive if using Colab, and open the interactive app. Follow the seven steps:

**Images → Axes → Channels → Masks → Design → Check and save → Run**

Leave the optional mask step empty if you do not have masks.

For more help, see the [detailed notebook instructions](advanced/user_guide.md#3-notebook-cells-1-to-3-install-drive-open-the-app).

To generate masks, use the [Cellpose notebook](../notebooks/MorphoBricks_Cellpose.ipynb) or the [combined preprocessing and Cellpose notebook](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb).

### Review before you publish

For the Python and CLI examples below, adapt the experiment folder, channel names and order, image type and confirmation date to your data.

Review the proposed identities and description before publishing. Confirm comparability only when scientifically justified (see [Comparability](advanced/describe-your-experiment.md#comparability)).

Run the examples step by step and stop if a step fails.

### Complete registration examples

The examples use an experiment with two conditions, one paired biological repeat and two channels: collagen (`COL`) and fibronectin (`FN`).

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

## Change the settings

Keep the default settings for your first run.

The [Settings](advanced/settings.md) page explains all available settings. The examples below show how to request a full recomputation instead of an incremental rerun.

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

### What is checked?

| Check | What is checked or recorded |
|---|---|
| Dataset organisation | Folder structure, image identities and consistency with your description. |
| Images | Readability, image type and pixel type. |
| Channels and axes | Channel counts, available channel names and dimension roles. |
| Calibration | Available or explicitly confirmed pixel sizes. |
| Intensity | Unusual images, differences between repeats, saturation and possible channel inconsistencies. |
| Masks | Correspondence with images and compatible dimensions. |
| Dataset integrity | Whether the recorded inputs and outputs remain consistent. |

### How to interpret the messages

| Result | What to do |
|---|---|
| Error | Fix the problem before continuing. |
| Warning | Inspect the reported findings. |
| Not assessed | Review why the check could not be performed. |

Review the run report. In Python, also inspect `result.intensity.warnings` and `result.intensity.notes`.

See [Outputs and quality control](advanced/outputs-and-quality-control.md) for the meaning and limitations of each check.

### Your registered dataset

By default, preprocessing creates an output folder next to your experiment folder:

```text
my_experiment_MorphoBricks_Preprocessing/
```

This folder contains your registered dataset, including the experiment description, intensity histograms, manifest and check reports.

If your analysis requires masks, complete the [mask registration and validation workflow](advanced/masks.md).

**Select the registered output folder, not the original image folder, in your next MorphoBricks tool.**

## If something does not work

See [Common dataset problems and how to fix them](advanced/troubleshooting.md).

For special workflows, additional settings and technical details, see the [advanced documentation](advanced/README.md).
