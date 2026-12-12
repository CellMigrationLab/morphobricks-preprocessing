# Register your dataset

This page takes you from organised image folders to a registered MorphoBricks dataset: one
output folder that records your experimental design, channels, axes, pixel sizes and masks, the
checks made on your images, and an intensity histogram of each channel of every image plane.
Compatible MorphoBricks analysis tools use this folder rather than the raw experiment folder.
You can reuse it while its recorded inputs remain current, without repeating preprocessing for
each downstream analysis. Your original images are never modified.

## Before you start

Organise your images first, as described in [Organise your data](organise-your-data.md): the
folders give every image its condition and repeats.

Choose how you want to work. The three routes share the standard workflow, but differ in the
special cases they support:

| You prefer | Use | What it covers |
|---|---|---|
| Clicking through steps, no code | [The preprocessing notebook](../notebooks/MorphoBricks_Preprocessing.ipynb) in Google Colab, JupyterLab or LabConstrictor | Everything, including editing a published description, explicit pairing and different channel layouts |
| A script you can rerun | Python, as on this page | Everything the notebook records |
| A terminal | The command `morphobricks-preprocessing` | A new experiment with one channel list for every image; no Cellpose |

Nothing is guessed: proposed identities, axes and image types are shown for you to review,
never applied by themselves. Images are not corrected or normalised; later tools normalise from
the recorded histograms. You need Python 3.11 or newer and Git, or Google Colab for the
notebook.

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

Have the answers to these questions ready. Each is a scientific statement that is recorded with
your dataset:

| Information | What you must know | If it is not simple |
|---|---|---|
| Experiment folder | Where the organised images are. | [Organise your data](organise-your-data.md) |
| Conditions and repeats | The actual design: which folders come from matched preparations. | [Explicit identities and pairing](advanced/describe-your-experiment.md#explicit-pairing) |
| Channels | What each channel shows, and its stored order (C0, C1, ...). | [Different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers) |
| Image type | Separate channels (`channels`, such as fluorescence) or colour (`rgb`). | [Supported images](advanced/user_guide.md#reference-c-supported-images) |
| Axes | What each image dimension is: channel, time, depth, Y or X. | [Axis roles](advanced/calibration-and-conversion.md#axis-roles) |
| Calibration | Verified pixel sizes, if the headers lack them or are wrong. | [Stating pixel sizes](advanced/calibration-and-conversion.md#stating-pixel-sizes) |
| Comparability | Whether preparation and acquisition are sufficiently comparable for the intended analysis. | [Comparability](advanced/describe-your-experiment.md#comparability) |
| Masks | Which masks exist, and whether each is binary or instance labels. | [Masks](advanced/masks.md) |

Z-stacks must first be projected to 2-D copies, and images with wrong axis metadata corrected
by writing copies ([calibration, axes and conversion](advanced/calibration-and-conversion.md)).

### Prepare your images with preprocessing

Every MorphoBricks tool that analyses an experiment starts from a registered dataset. If you
came here from another tool:

1. Arrange the images as in [Organise your data](organise-your-data.md).
2. Describe the experiment and run preprocessing, in the notebook or as in
   [Your first analysis](#your-first-analysis).
3. Give the output folder (`my_experiment_MorphoBricks_Preprocessing`) to that tool.

## Your first analysis

![Registration workflow: organise your data, discover the experiment, review and publish your description, validate and plan the run, preprocess, and obtain the registered dataset used by downstream tools; optional branches for Z-stacks or wrong axes, missing pixel sizes and masks](images/workflow.svg)

*Registration in five stages. The orange stage is where you review and confirm the description.
Dashed boxes show optional steps. [Open the figure at full size](images/workflow.svg) if needed.*

| Step | Purpose | Python function |
|---|---|---|
| Discover | Find the folders and propose identities; nothing is written. | `scan_dataset` |
| Describe | Check your statements against every image header; nothing is written. | `describe_dataset` |
| Publish | Record the confirmed description (`morphobricks.toml`). | `register_dataset` |
| Validate | Check folders, headers and masks against the description. | `validate_dataset` |
| Plan | Resolve the run's inputs: axes, image type, exclusions, masks. | `plan_preprocessing` |
| Preprocess | Read one 2-D plane at a time and compute the histograms. | `preprocess_dataset` |
| Open | Open the registered dataset, as every later tool does. | `RunInputs.open` |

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

Publishing records the experimental information that downstream tools rely on. Work through
the example in stages rather than running it blindly:

1. **Discover and review identities.** Check the proposed condition and repeat IDs against your
   actual experiment. Matching repeat names must represent one matched preparation.
2. **Supply your declarations.** Confirm the stored channel order and image type, the reviewed
   IDs (`accept_ids=True` / `--accept-ids`), and comparability (`comparable=True` /
   `--comparable`) only when preparation and imaging are sufficiently comparable for your
   intended analysis. Replace the example paths, channel names and confirmation date.
3. **Review the description.** In Python, `describe_dataset` checks the proposed description
   without writing it. Continue only when `preview.ready` is true; inspect `blockers` and
   `issues` if not, and review non-blocking `warnings` separately. The CLI's first `describe`
   previews the proposed identities; it validates the channel list and image headers when
   you publish, not during that preview.
4. **Publish and run.** After reviewing the declarations, proceed with publication, validation
   and preprocessing. Stop if a step fails.

### Using the notebook

Open [the preprocessing notebook](../notebooks/MorphoBricks_Preprocessing.ipynb) and run its
three cells in order: install, mount Google Drive (Colab only), then open the interactive app.
Follow its seven steps: Images, Axes, Channels, Masks, Design, Check and save, Run.
[Detailed notebook instructions](advanced/user_guide.md#3-notebook-cells-1-to-3-install-drive-open-the-app)
explain each step. For segmentation, use [the Cellpose notebook](../notebooks/MorphoBricks_Cellpose.ipynb)
or [the combined notebook](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb).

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

Axis roles are read from the headers when every image names its axes; otherwise state them
(`axes=mp.AxisMapping("CYX", ("C", "Y", "X"))` in Python, `run --axes CYX` on the command line).

## Change the settings

Settings change how the run is carried out and checked, never your scientific statements. A
settings file has a `[common]` section for preprocessing and a `[cellpose]` section for
segmentation. To use one:

1. Load the defaults, or an existing settings file.
2. Change the settings you need.
3. Save the file.
4. Pass it to the run.

Explicit settings take precedence. An omitted setting inherits a previous value only when
that setting supports inheritance; otherwise the default applies. See the
[settings precedence rules](advanced/settings.md#precedence-partial-and-complete-files).

By default (`restart`), a rerun reuses eligible histograms and computes those for new or
changed images. Changes to histogram settings, axes or verification can require recomputation,
and checksum verification may still reread source files. `full` recomputes every histogram,
as in these examples:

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

Every setting, with its unit, default and effect, is on the [settings page](advanced/settings.md).
Special cases have their own pages:
[different channel layouts](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers),
[explicit axis roles](advanced/calibration-and-conversion.md#named-axis-copies-of-images-that-do-not-name-their-axes),
[calibration corrections](advanced/calibration-and-conversion.md#stating-pixel-sizes),
[external masks](advanced/masks.md#existing-masks),
[Cellpose](advanced/masks.md#cellpose),
[H&E tissue masks](advanced/masks.md#he-tissue-masks),
[Z projections](advanced/calibration-and-conversion.md#projecting-z-stacks) and
[OME-Zarr conversion](advanced/calibration-and-conversion.md#ome-zarr-copies-of-rgb-images).

## Check that it worked

Your dataset is ready when:

- [ ] preprocessing finished successfully and the registered output folder can be opened;
- [ ] you have reviewed the intensity warnings and any checks that could not be performed;
- [ ] if you use masks, the mask validation passed.

In Python these are `result.written` and `result.output_folder`, `result.intensity` (warnings
and checks not made) and, with masks, `workflow.validate_masks(...).ok`; on the command line,
`run` prints the folder and warnings and `masks` validates the masks.
`mp.RunInputs.open(result.output_folder)` opens the dataset as every later tool does: it reads
the recorded files needed for verification, including image contents when content verification
is enabled, but recomputes no histogram.

The output folder holds:

| File | What it means |
|---|---|
| `plane_histograms.parquet` | One row per image plane, with a histogram of each channel: the table later tools read. |
| `morphobricks.toml` | Your published experiment description. |
| `run_manifest.json` | What was read and recorded: images, checksums, axes, pixel sizes, settings. |
| `discovery_report.txt` | The checks of folders and headers, with every warning and what to do. |

Give the output folder, not the experiment folder, to the next tool. Intensity warnings are
prompts to look, never corrections, and a successful run does not prove that your samples are
comparable: that remains your judgement. Every file, warning and failure is explained in
[Outputs and quality control](advanced/outputs-and-quality-control.md).

## If something does not work

Each problem has a stable code, a message and a suggested action. The most common:

| Symptom | Cause | What to do |
|---|---|---|
| The description is not published (`blockers`) | A question is still unanswered. | Answer what each blocker names, then publish again. |
| `A_DESCRIPTION_REQUIRED` | No description has been published. | Publish it (`register_dataset`, `describe --publish` or notebook step 6). |
| `R_FAST_LAYOUT_CONTRADICTION` | Some acquisitions store other channels than your list. | [Describe each acquisition separately](advanced/describe-your-experiment.md#different-channel-layouts-strict-answers). |
| `tiff_outside_leaf`, `folder_too_deep` | The folders do not follow the hierarchy. | Rearrange them ([Organise your data](organise-your-data.md)). |
| `z_stack_not_supported` | An image has several depth slices. | [Project the Z-stacks](advanced/calibration-and-conversion.md#projecting-z-stacks). |
| `axes_*`, or the plan asks for `axes` | The axis roles disagree with the header, or none were given. | State the roles, or [write named-axis copies](advanced/calibration-and-conversion.md#named-axis-copies-of-images-that-do-not-name-their-axes). |
| `output_locked` | Another run is using the output folder, or a run was interrupted. | Wait, or remove the lock of an interrupted run ([failures](advanced/outputs-and-quality-control.md#blocking-errors)). |
| `UnrecordedFilesError` | Images or masks were added after the run. | Register the change and run again. |

Every code is listed in the [user guide, Reference G](advanced/user_guide.md#reference-g-every-message-code),
with the full troubleshooting table in [section 14](advanced/user_guide.md#14-troubleshooting).
The rest of the documentation is listed in the [advanced index](advanced/README.md).

Once the run has succeeded, the output folder opens, you have reviewed warnings and unperformed
checks, and any masks needed for analysis have passed validation,
**your dataset is registered and ready to be used by compatible MorphoBricks analysis tools.**
