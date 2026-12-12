# How to use MorphoBricks preprocessing

Preprocessing prepares a microscopy experiment for the other MorphoBricks bricks. You tell it
what your folders, channels and masks are; it checks the images against your answers and
computes one intensity histogram per channel of every image plane. This guide follows the
steps of the notebook, in order, and shows the Python call for each. Your images are never
changed: everything is written to a separate output folder.

## Before you start

You can work in two ways, with the same results on the steps the tests compare:

- **The notebook** [`MorphoBricks_Preprocessing.ipynb`](../notebooks/MorphoBricks_Preprocessing.ipynb),
  a widget app for Google Colab, JupyterLab and LabConstrictor. You click through seven steps.
- **Python**, from a script or a notebook cell. This guide shows it beside each step.

A command line exists as well; it is described in the [advanced documentation](advanced/cli.md).

**What you need.**

- Python 3.11 or newer, Git and an internet connection (the package is installed from GitHub,
  not from a package index). For the notebook: JupyterLab or Google Colab.
- One experiment folder of TIFF (`.tif`, `.tiff`) or OME-Zarr images.
- Somewhere to write the output, outside the experiment folder. The default is a folder next to
  it, named `<experiment>_MorphoBricks_Preprocessing`.

**What you decide.** Nothing is guessed. Every scientific statement is yours, and the brick
records it: what each channel is and in which order it is stored, which folders are which
condition and biological repeat, whether the biological repeats were prepared and imaged
comparably, the role of each image axis, the pixel sizes the headers do not give, and what
each mask is. Suggestions (proposed IDs, suggested axes, the suggested image type) are shown
for you to review, never applied by themselves.

**What the brick does not do.** It does not correct images (no flat-field, no background
subtraction) and it does not normalise them; later bricks do that from its histograms.

## Installation

Install into a new Python virtual environment:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

The Python functions this guide uses (`scan_dataset`, `FastStatements`, `register_dataset` and
the others) are new in v0.10.1; the latest tagged release, v0.10.0, does not have them. The
optional extras (OME-Zarr input, the H&E tissue mask, the notebook widgets) and the development
install are on the [advanced installation page](advanced/installation.md). The notebook
installs the release it was made for by itself, in its cell 1.

## Prepare your inputs

How to arrange the folders, with examples for paired, unpaired and technical repeats and for
masks, is on the shared page [Organise your data](organise-your-data.md). The folders under the
experiment folder give every image its labels. There are up to three levels:

```text
my_experiment/
    ctrl/                      condition
        repeat_1/              biological repeat
            run_a/             technical repeat (optional)
                image_01.tif
                image_02.tif
    treated/
        repeat_1/
            image_01.tif       technical repeat: single (no folder)
```

- A folder holds either images or subfolders, never both (`tiff_outside_leaf`).
- A missing level means one member: its label is `single`.
- Folder names are your labels. Two folders with the same name under different conditions are
  the same biological repeat.
- Links are followed only when they stay inside the folder.

**Supported images.** TIFF (including OME-TIFF and ImageJ hyperstacks) and OME-Zarr (NGFF 0.4
and 0.5, `zarr` extra). Integer and floating-point pixel types; one pixel type per experiment.
Only 2D planes are analysed: a Z-stack is refused (`z_stack_not_supported`), so make 2D
projections first (notebook step 2, or `workflow.convert_experiment` with a
`workflow.Projection`). Time-lapses work: each time point is one plane.

**Masks (optional).** If your analysis needs masks, keep them in a masks folder outside the
experiment folder, one subfolder per mask type, each mirroring the experiment's folders.

Every folder and mask rule is in the
[user guide, Reference A](advanced/user_guide.md#reference-a-the-experiment-folder-and-the-masks-folder).

### Prepare your images with preprocessing

Every MorphoBricks brick that analyses an experiment starts from a preprocessing run. If you
came here from another brick, these are the steps:

1. Arrange the images in condition and biological-repeat folders, as above.
2. Describe the experiment and run preprocessing: the notebook's seven steps, or the Python
   example in [Your first analysis](#your-first-analysis).
3. Give the output folder (`my_experiment_MorphoBricks_Preprocessing`) to the next brick. It
   reads the run from there, not from your experiment folder.

## Your first analysis

**In the notebook.** Open
[the preprocessing notebook](../notebooks/MorphoBricks_Preprocessing.ipynb) and run its three
code cells in order: **1. Install**, **2. Mount Google Drive** (Colab only) and **3. Run
preprocessing**, which opens the app. Then go through its seven steps.

**In Python.** The same steps are function calls. Each step of the notebook and its Python
equivalent:

| Notebook step | What you do | Python |
|---|---|---|
| 1. Images | Give the experiment folder; check the folders and image headers. | `scan_dataset`, later `validate_dataset` |
| 2. Axes | Confirm what each image dimension is, and the pixel size. | `plan_preprocessing(axes=...)`, `workflow.update_calibration`, `workflow.convert_experiment` |
| 3. Channels | Confirm the image type, name each channel in its stored order. | `FastStatements(channels=..., image_type=...)`, or `workflow.DraftAnswers` |
| 4. Masks | Say what each mask type is (nothing to do without masks). | `workflow.register_masks`, `workflow.validate_masks` |
| 5. Design | Confirm conditions, biological repeats and their comparability. | `FastStatements(accept_ids=..., comparable=..., confirmed_on=...)` |
| 6. Check and save | Review and publish the experiment description. | `describe_dataset`, then `register_dataset` |
| 7. Run | Compute the histograms. | `plan_preprocessing`, `preprocess_dataset` |

An experiment of two conditions, one biological repeat, every image storing collagen then
fibronectin:

```text
my_experiment/
    ctrl/repeat_1/image_01.tif, image_02.tif
    treated/repeat_1/image_01.tif, image_02.tif
```

Replace the folder, the channel names and the date with your own, and review the proposed IDs
(`scan.draft`) before accepting them:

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
print(result.written, result.output_folder)

inputs = mp.RunInputs.open(result.output_folder)  # what every later brick opens
```

The fast statements above (one channel list for every acquisition) cover most experiments.
When acquisitions store different channels or orders, answer each acquisition with
`workflow.DraftAnswers`, or use the notebook; see
[the Python workflow](advanced/python.md#different-channel-layouts-strict-answers). Axis roles
are read from the headers when every image names its axes (`plan.axes_source` is `"headers"`);
otherwise pass your confirmation, for example `axes=mp.AxisMapping("CYX", ("C", "Y", "X"))`.

Masks and Cellpose are optional and come after the run: declare the masks, run again with the
masks folder, then validate them ([masks from Python](advanced/python.md#masks)). Cellpose
segmentation is in [`MorphoBricks_Cellpose.ipynb`](../notebooks/MorphoBricks_Cellpose.ipynb),
in the combined notebook
[`MorphoBricks_Preprocessing_Cellpose.ipynb`](../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb)
and in Python as `workflow.segment_dataset` ([Cellpose from Python](advanced/python.md#cellpose)).

## Change the settings

The run's settings and the Cellpose settings are declared once, with their defaults, units and
help, in the package's `defaults.toml`. The notebook's widgets start from these values.
`morphobricks_preprocessing.settings` loads, modifies and saves them (`load_settings`,
`update_settings`, `save_settings`); a settings file is TOML with a `[common]` section for the
run and a `[cellpose]` section.

Pass a settings file, or a mapping of the same sections, to the run:
`mp.preprocess_dataset(plan, settings="run.toml")`. A key the file names wins, then the value
the earlier run recorded, then the default; a partial file changes only what it names. In the
notebook, the same file is read by **Load settings** and written by **Save settings** (in the
Run step's settings).

The settings you are most likely to change:

- `mode`: `restart` (the default) reuses the rows of unchanged images; `full` recomputes
  everything.
- `workers`: images read at once, `auto` by default on every route (as many as the processors
  and the memory cap allow, the cap half of the memory available when the run starts). The
  outputs are the same for any number.
- `verify_content`: reuse earlier rows only when the image's SHA-256 is the one recorded.

The run's inputs are arguments of `plan_preprocessing`, and each is your answer: `axes`,
`masks_folder`, `image_type` and `exclude` (images to leave out, for example a damaged file).
Omitted and explicit inputs differ: `exclude=None` keeps the earlier run's exclusions,
`exclude=()` clears them; `masks_folder=None` keeps the recorded masks folder,
`masks_folder=False` drops it. Every key, its unit and its default are in the
[user guide](advanced/user_guide.md#settings-load-modify-save-run).

## Check that it worked

After a run, the output folder holds `plane_histograms.parquet` and `run_manifest.json`, with
`experiment_design.csv`, `image_qc.csv`, the report `discovery_report.json` and `.txt`, and
the execution record `run_execution.json`. In the notebook, the final message says the table
was written. In Python:

- `result.written` is True when the run succeeded and the output was written, in
  `result.output_folder`; `result.read` lists the images whose pixels were read in this run and
  `result.unchanged` those kept from an earlier run; `result.issues` lists the errors that
  stopped a run, and warnings.
- `result.intensity` holds the intensity checks of the written table (`check_table(path)`
  checks any table). Its warnings, such as `repeat_intensity_shift`, are prompts to look, not
  verdicts: they report outliers, saturated pixels, narrow histogram ranges and channels that
  look alike or swapped. They never change a result and never stop a run.
- `check.issues` (from `validate_dataset`) and `plan.problems` list what must be fixed before a
  run, each issue with a stable `code`, a `message` and an `action`.

Every later brick opens the run the same way: `mp.RunInputs.open(result.output_folder)`. It
refuses an experiment holding images or masks the run did not record
(`UnrecordedFilesError`): run again after adding images or masks. Rerunning reads only new or
changed images, and reuses every input the earlier run recorded in the output folder (axis
roles, masks, exclusions, design, image type, settings). Every output file is described in the
[user guide, Reference F](advanced/user_guide.md#reference-f-output-files).

## If something does not work

Expected problems are returned, not raised: `ValidationIssue`s with a stable `code`, `message`,
`paths` and `action`, and plain-language `blockers`. Exceptions mean the request itself cannot
be applied. The most common ones:

| Symptom | Reason | Action |
|---|---|---|
| `A_DESCRIPTION_REQUIRED` | The output folder has no published description (`morphobricks.toml`). | Publish it: notebook step 6, or `register_dataset`. |
| `registered.published` is False | Some answer is still open (`blockers`). | Give the statement each blocker names, then register again. |
| `R_FAST_LAYOUT_CONTRADICTION` | Some acquisitions have other channels than your list. | Tag them on their own (notebook or `workflow.DraftAnswers`). |
| `z_stack_not_supported` | An image has more than one depth slice. | Make 2D projections, then describe and run the copies. |
| `axes_*` errors, or `plan.problems` asks for `axes` | Your roles disagree with the header, or no roles are given or recorded. | Correct the roles, pass `axes=`, or write named-axis copies. |
| `output_locked` | Another run holds the output folder, or a run was stopped. | Wait, or remove the lock of a stopped run when no other session uses the folder. |
| `earlier_run_changed` | Another run was published in the output folder after you planned. | Plan again. |
| `image_over_max_ram` | With `workers = "auto"` and a `max_ram` you gave, one image needs more memory than the cap leaves. | Raise the cap, lower `memory_limit`, or use 1 worker. |
| `workflow.DraftExists` | The folder holds the notebook's saved answers (`morphobricks.draft.json`). | Finish them in the notebook, or remove that file deliberately. |
| Every row is recomputed | The bins, range, roles or pixel type changed, or the images were read from another place. | Expected. Keep the experiment in one place, and on Colab on Drive. |

Every code is in the [user guide, Reference G](advanced/user_guide.md#reference-g-every-message-code),
and the full troubleshooting table in
[section 14](advanced/user_guide.md#14-troubleshooting). The rest of the documentation is
listed in the [advanced index](advanced/README.md).
