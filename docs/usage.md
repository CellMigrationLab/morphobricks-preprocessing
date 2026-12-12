# Register your dataset

Register your experiment once, then reuse the resulting output folder with compatible
MorphoBricks analysis tools. Registration records your experimental design and image metadata,
checks the images and computes intensity histograms. Your original images are not modified,
corrected or normalised.

## Before you start

Follow [Organise your data](organise-your-data.md) first. This guide assumes a new experiment
with supported images, correct axis metadata and the same channels in the same order in every
image. For other cases, use [Common dataset problems and how to fix them](advanced/troubleshooting.md)
or the [advanced documentation](advanced/README.md).

Choose the route that suits you:

| Route | Use it if you want to |
|---|---|
| Notebook (recommended for a first registration) | Review your images and answer questions interactively, without writing code. |
| Python | Register a dataset in a script you can reproduce. |
| Command line (CLI) | Register a standard dataset from a terminal. |

All three routes follow the same standard workflow. See
[where the routes differ](advanced/user_guide.md#1-three-ways-to-run-it-and-where-they-differ)
for special cases. Use Google Colab for the notebook, or Python 3.11 or newer and Git
for a local installation. Scientific declarations always require your confirmation.

## Installation

If you are using the provided notebook, run its installation cell; you do not need to run the
command below separately. For standalone Python or command-line use, install into a new Python
virtual environment:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

This installs the release v0.10.1 and its command `morphobricks-preprocessing`. Optional extras
(OME-Zarr input, the H&E tissue mask, the notebook widgets), special environments and
installation problems are covered in [installation in detail](advanced/installation.md). The
notebook installs its release itself, in its first cell.

## Prepare your inputs

Have your experiment folder and the following information ready:

| Information | What to confirm |
|---|---|
| Conditions and repeats | The folder labels match your experimental design and biological pairing. |
| Channels | What each stored channel shows, in its actual order (C0, C1, ...). |
| Image type and axes | Fluorescence or other separate channels, or RGB colour; which dimensions represent channels, time and space. |
| Pixel size | The image metadata are correct, or you know the verified calibration if needed. |
| Comparability | Whether sample preparation and imaging are sufficiently comparable for the intended quantitative analysis. |

If you have masks, first organise them as described in
[Organise your data](organise-your-data.md#organise-your-masks), then follow the
[mask registration workflow](advanced/masks.md) after the first image run.
If the standard assumptions do not hold, find the appropriate special case in
[Common dataset problems and how to fix them](advanced/troubleshooting.md).

### Prepare your images with preprocessing

If you came here from a MorphoBricks tool that accepts a registered dataset:

1. Arrange the images as in [Organise your data](organise-your-data.md).
2. Describe the experiment and run preprocessing, in the notebook or as in
   [Your first analysis](#your-first-analysis).
3. Give the output folder (`my_experiment_MorphoBricks_Preprocessing`) to that tool.

## Your first analysis

The standard registration workflow is the same in the notebook, Python and CLI:

1. **Discover your experiment.** Select the image folder and review the proposed identities.
2. **Describe and confirm.** Confirm the conditions, repeats, channels, image type and
   comparability. Publish the reviewed description.
3. **Validate and plan.** Check that the folders and image headers agree with your description,
   and confirm the axis roles for the run. The notebook asks for the axes in its own step;
   in Python and on the command line they are read from the headers or given when planning
   the run (`plan_preprocessing(axes=...)`, `run --axes`).
4. **Preprocess.** Read the image planes, compute channel histograms and run quality checks.
5. **Use your registered dataset.** Review the results and give the output folder to the
   next compatible tool.

![Registration workflow: organise your data, discover the experiment, review and publish your description, validate and plan the run, preprocess, and obtain the registered dataset used by downstream tools; optional branches for Z-stacks or wrong axes, missing pixel sizes and masks](images/workflow.svg)

*The standard registration workflow. The orange stage is where you review and confirm the
description. Dashed boxes show optional steps and where they rejoin the workflow.
[Open the figure at full size](images/workflow.svg) if needed.*

The example experiment has two conditions and one biological repeat; every image stores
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

### Review before you publish

For the example below, change the experiment folder, channel names and order, image type,
and confirmation date to match your own data. Confirm the proposed folder identities
(`accept_ids=True` / `--accept-ids`) only after checking them. Confirm comparability
(`comparable=True` / `--comparable`) only if it is justified by your experiment.
If it is not, see [Comparability](advanced/describe-your-experiment.md#comparability).

Run the Python example section by section: review the discovered identities before supplying
your declarations, then inspect the preview, including its warnings, before publishing.
Do not run the entire example blindly. In Python, the preview must be ready before you
continue. The CLI previews proposed identities first and checks the channel declarations
against image headers at publication. Stop at a failed step, fix the problem, and repeat it.

### Using the notebook

Open [the preprocessing notebook](../notebooks/MorphoBricks_Preprocessing.ipynb) and run its
three cells in order: install, mount Google Drive (Colab only), then open the interactive app.
Follow its seven steps: Images, Axes, Channels, Masks, Design, Check and save, Run.
The app guides you through the confirmations; leave the optional mask step empty for an
image-only registration. [Detailed notebook instructions](advanced/user_guide.md#3-notebook-cells-1-to-3-install-drive-open-the-app)
explain each step. If you need segmentation, use [the Cellpose notebook](../notebooks/MorphoBricks_Cellpose.ipynb)
or [the combined notebook](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb) with the
[advanced mask instructions](advanced/masks.md).

### Complete registration examples

The Python and CLI examples below use the same organised experiment.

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

<!-- usage: first-analysis-cli -->
```bash
morphobricks-preprocessing describe my_experiment
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment
morphobricks-preprocessing run my_experiment
```

Run the commands one at a time, in this order, and stop at the first one that does not succeed:
it ends with a non-zero exit status and says what to fix. Review the proposed IDs from the
first `describe` before supplying the confirmed declarations in the second. Publication checks
the channel list against the image headers before writing the description. `check` validates
the described inputs; `run` plans, preprocesses and prints the output folder.

</details>

The example assumes correctly named axes. If that is not your situation, follow
[Calibration, axes and conversion](advanced/calibration-and-conversion.md#axis-roles)
before publishing your description.

## Change the settings

For a first registration, keep the default settings. Settings change how preprocessing runs
and checks images, not the experimental description.

To change a setting, load or create a settings file, edit the desired value, save it and pass
it to the run. The examples below request a full recomputation instead of the default
incremental rerun. See [Settings](advanced/settings.md) for all settings, defaults and precedence.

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

The first command writes every setting at its default to `run.toml`. Before the second, open
`run.toml` in a text editor and change the line `mode = "restart"` to `mode = "full"`.

</details>

For other workflows and special cases, see the [advanced documentation](advanced/README.md).

## Check that it worked

### What is checked?

| Check | What preprocessing checks or records |
|---|---|
| Folder organisation | Supported hierarchy, valid names, unique image positions and correspondence with the confirmed description. You confirm what the groups and repeats mean biologically. |
| Image files | Readable supported headers, compatible image layouts and pixel types; image planes must also be readable during preprocessing. |
| Channels and axes | Channel counts, declared image type, available channel names and axis metadata are checked against your confirmed description. Missing metadata do not establish channel identity. |
| Pixel calibration | Physical sizes from metadata or your verified statements are recorded; missing, invalid or differing calibration is reported where applicable. No size is guessed. |
| Masks (if used) | Image correspondence, dimensions and plane count; separate [mask validation](advanced/masks.md) reads labels, checks the declared representation where verifiable and records relationships. |
| Intensity quality | Potential outliers, differences between repeats, saturation and possible channel inconsistencies are flagged where the data allow assessment. |
| Dataset integrity | Recorded inputs and run files can be verified when the output folder is opened by a compatible tool. |

### How to interpret the messages

| Message | What to do |
|---|---|
| Error | Fix the reported problem before continuing. |
| Warning | Review the named images or experimental declarations. A warning does not by itself change or exclude an image. |
| Check not performed | A quality comparison may not be assessable, for example when there are too few biological repeats. Review the notes and limitations; do not treat a skipped check as a pass. |

The repeat-intensity comparison requires at least four biological repeats with the channel
in a condition. Other comparisons have their own requirements; groups with too few images
may not be compared even without a note. [Outputs and quality control](advanced/outputs-and-quality-control.md)
explains the checks, thresholds and messages. **A successful run does not establish biological
comparability, correct channel identity in the absence of evidence, or segmentation accuracy.**
These remain your scientific responsibility.

To review all of this at once, open `report.html` from the output folder in a web browser:
every route writes the same page. [The report page](advanced/outputs-and-quality-control.md#the-report-page)
explains how to read it.

### Your registered dataset

Your dataset is ready when:

- [ ] preprocessing finished successfully and the output folder opens;
- [ ] you have reviewed the warnings and the limitations of checks that could not be made;
- [ ] if the analysis needs masks, those masks have been declared, recorded and validated.

In the notebook, review the run report. In Python, check `result.written`,
`result.intensity.warnings` and `result.intensity.notes`; the final
`mp.RunInputs.open(result.output_folder)` verifies the handoff. On the CLI, review the
`check` and `run` messages and the reports in the output folder. For mask validation,
follow the [masks page](advanced/masks.md).

By default, the output folder is next to your experiment folder, for example
`my_experiment_MorphoBricks_Preprocessing`. It contains your confirmed description,
intensity histograms, run manifest and check reports. See
[the output files](advanced/outputs-and-quality-control.md#the-output-folder) for details.

**Give the output folder, not the original experiment folder, to the next MorphoBricks tool.**
You can reuse it while its recorded inputs remain current and the tool supports your dataset.

## If something does not work

Start with [Common dataset problems and how to fix them](advanced/troubleshooting.md).
Find your symptom or error code, follow the suggested fix and repeat the indicated step.
For all message codes, see the [technical reference](advanced/user_guide.md#reference-g-every-message-code).
For further settings or special workflows, see the [advanced documentation](advanced/README.md).
