# Settings

Settings control how preprocessing runs and how strictly it checks your images; they never
describe your experiment. This page helps you find the setting for what you want to do, then
lists every setting of preprocessing, of Cellpose segmentation and of a running acquisition: what it does, its default and
unit, when to change it, and whether it can change your measurements, only the quality warnings,
or only how the run is carried out. The essential workflow (load, change, save, run) is in
[Register your dataset](../usage.md#change-the-settings).

## What do you want to do?

| Your goal | Settings | Changes measurements? |
|---|---|---|
| Recompute every image | `mode` ([reuse and verification](#reuse-and-verification)) | No |
| Run faster, or use less memory | `workers`, `max_ram`, `memory_limit` ([execution and memory](#execution-and-memory)) | No |
| Change how histograms resolve intensities | `bin_count`, `histogram_range`, `robust_quantiles` ([histogram construction](#histogram-construction)) | Yes |
| Get fewer or more quality warnings | `outlier_limit`, `saturation_limit`, `min_images`, `repeat_fold_limit`, `min_central_bins` ([intensity quality checks](#intensity-quality-checks)) | No |
| Have the report page name more or less | `image_fold_limit` and others ([report page limits](#report-page-limits)) | No |
| Leave out poor images automatically during an acquisition | the `[live]` limits ([limits for a running acquisition](#limits-for-a-running-acquisition-live)) | No |
| Segment cells or nuclei differently | `model`, `diameter`, thresholds ([Cellpose settings](#cellpose-settings-cellpose)) | The masks, not the histograms |

Every setting is declared once, with its default, unit and help, in the package's
[`defaults.toml`](../../src/morphobricks_preprocessing/defaults.toml) (MorphoBricks-Spec
ADR 0011). The notebook's widgets start from these values; the Python functions and the command
line read the same file.

## Settings are not scientific declarations

Four kinds of input shape a registered dataset. Only the last two are settings:

| Kind | Examples | Where it is given | Recorded in |
|---|---|---|---|
| **Scientific declarations** | channel identities and order, image type, condition and repeat IDs, pairing, comparability, mask representations | the experiment description ([describe your experiment](describe-your-experiment.md)) | `morphobricks.toml` |
| **Preprocessing plan inputs** | axis roles, masks folder, exclusions, image type for the run | `plan_preprocessing(...)` or the options of `run` | `run_manifest.json` |
| **Execution settings** | `mode`, `workers`, `memory_limit`, histogram and check settings | the `[common]` section of a settings file | `run_manifest.json`, `run_execution.json` |
| **Segmentation settings** | the Cellpose model, device, diameter, thresholds | the `[cellpose]` section of a settings file | `segmentation_record.json` |

A settings file never states anything about your biology. Your declarations are made once,
reviewed and published; settings may change from run to run.

## Preprocessing settings (`[common]`)

**Affects** says what a change can alter: *measurements* (the values in
`plane_histograms.parquet`), *warnings* (only the intensity quality warnings; no value changes),
*report page* (what `report.html` names), *findings list* (`report_findings.json`, which later
programs repeat), or *execution* (how the run works; the results are the same).

### Reuse and verification

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `mode` | `"restart"` | | `restart` reuses eligible histogram rows and computes new or changed ones. Changes to bins, range, axis roles or `verify_content` can require recomputation. Verification may still read source files. `full` recomputes every histogram. | execution |
| `verify_content` | unset: as the earlier run recorded, `true` without one | | `true` reuses an earlier row only when the image's SHA-256 is the one recorded (this reads each file whole: twice for every image, besides reading the pixels of one the run computes); `false` compares size and modification time only. Keep `true` unless reading every image again is too slow and nothing can change an image without changing its modification time. With `true`, the report page also reuses its comparison of each mask with the image while no file changed; not on Windows or for OME-Zarr, which give no true change time. Some USB, network and FUSE drives give none either, and this cannot be detected: there, do not change images or masks while a run or mask step is working. | execution |

### Execution and memory

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `workers` | `"auto"` | images | Images read at once, each in its own thread. `auto` uses as many as the processors and `max_ram` allow. Without a `max_ram` you give (or `0`), it reads small images one at a time, because several at once are slower: those of fewer than 4 million pixel values (all planes and channels; three channels of 1024 × 1024 are 3.1 million). A whole number of at least 1 fixes it. Lower it on a shared machine. | execution |
| `max_ram` | unset: half the memory available when the run starts | bytes | With `workers = "auto"`, the memory the run may use; `0` means no cap. Unset, the run reads one image at a time when the available memory cannot be read or cannot hold the largest image (`default_cap_read_serially`); a cap you give refuses such an image instead (`image_over_max_ram`). | execution |
| `memory_limit` | `1073741824` (1 GiB) | bytes | The most working memory one plane, so one worker, may use; a larger plane is read in blocks with the same results. Lower it on a machine with little memory. It does not limit the whole process ([below](#what-the-memory-limit-covers)). | execution |

#### What the memory limit covers

`memory_limit` (`--memory-limit`) limits the working memory of one worker: the arrays and records
being computed. With several `workers`, each may use the whole limit: divide the memory you have by
the number of workers, or use `workers = "auto"` with `max_ram`. The mask step and the tissue masks
have a `--memory-limit` of their own, for the masks of one image at a time. Reading a whole mask in
Python (`read_mask`, `read_objects`) is held to a limit only when you give one (`memory_limit=`);
without one, a mask is not refused for its size, except one that keeps its depth slices or time
points together and needs more than 1 GiB to open one plane.

It is not a limit on the memory of the whole process that your system shows. Python
and its libraries need about 300 MiB more, and memory that was freed can stay with the process for a
while: a tissue mask of a whole slide with a limit of 1 GiB used about 1.12 GiB in all. On a machine
or cluster job with a fixed amount of memory, set the limit a few hundred MiB lower than that
amount.

### Histogram construction

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `bin_count` | unset: one bin per value for 8- and 16-bit images, 65,536 for wider integers, 10,000 for floats (or the earlier run's) | bins | Bins per plane, the same for every plane. With the defaults, 8- and 16-bit histograms are exact. Change it only when a later tool needs another resolution; every row is computed again. | measurements |
| `histogram_range` | `"minmax"` | | For planes whose histogram is not exact: `minmax` bins each plane from its minimum to its maximum; `robust` bins between `robust_quantiles` and counts the pixels outside separately. Consider `robust` for floating-point or wide-integer images with rare extreme pixels. | measurements |
| `robust_quantiles` | `[0.01, 99.99]` | % | The low and high quantiles of the robust range, `0 <= low < high <= 100`. The narrow-range check also reports how many pixels lie outside them; its central range is a separate, fixed interval (see `min_central_bins`). | measurements (with `robust`) |

### Intensity quality checks

These change only which images, repeats or channels are reported for you to look at. They
never change a value and never stop a run.

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `min_central_bins` | `100` | bins | The narrow-range check reports a channel whose central range, the fixed 1st to 99.8th percentile interval, covers fewer bins than this. Only histograms that are not exact are checked. | warnings |
| `outlier_limit` | `3.0` | robust deviations | How far an image may lie from the others of its condition and biological repeat before it is reported. Raise it when noisy data give many false warnings. | warnings |
| `saturation_limit` | `0.01` | fraction | The fraction of saturated pixels above which an image is reported (`0.01` is 1 %); at least 0 and below 1. | warnings |
| `min_images` | `5` | images | The fewest images of a condition and biological repeat an image-outlier comparison needs; smaller groups are not compared. It does not apply to the comparison of biological repeats. | warnings |
| `repeat_fold_limit` | `1.5` | ratio | Two biological repeats of a condition are reported (`repeat_intensity_shift`) when the brightest is this many times the dimmest or more, in the mean of their images' medians or 99.8th percentiles; above 1. Compared from 2 repeats on. Raise it when the staining varies more than this from day to day and you know it. | warnings |

### Report page limits

From which size the report page names something. They never change a value, and no image is read
again for them. `saturated_signal_limit` and `lost_tissue_limit` also decide the run's warnings
`saturated_signal` and `tissue_mostly_lost`. The page states the limits its cards use, except `near_zero_limit`.

The run records them in `run_execution.json`, not in `run_manifest.json`: a run with another limit
is the same measurement, and later measurements stay valid. The list of what to solve before
conditions are compared (`report_findings.json`) can change, and later programs repeat it: after you
change a limit, programs that already measured keep their older list until they measure into a new
output folder. A program that uses its finished output again warns when the list has changed since. A page made again (the mask
step) uses the recorded ones. In Python they are `report_limits.ReportLimits`, given as
`RunMode(report_limits=...)`; in the notebook they
are under **Check settings**, **Advanced: limits of the report page**. For example, to have only
images 3-fold or more brighter or dimmer stand out, put `image_fold_limit = 3` under `[common]` in
the settings file, or add `--image-fold-limit 3` to the `run` command.

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `image_fold_limit` | `2.0` | ratio | An image this many times brighter or dimmer than the others of its biological repeat stands out; above 1. Raise it if normal images are named, lower it to see smaller differences. | report page, findings list |
| `saturated_image_fold_limit` | `1.5` | ratio | The same for an image where saturated pixels hide how large the difference is; above 1. If `image_fold_limit` is smaller, that one is used. | report page, findings list |
| `background_fold_limit` | `1.5` | ratio | Conditions are named when the background (the darkest pixels) of one is this many times that of another; above 1. | report page, findings list |
| `outlined_area_fold_limit` | `1.5` | ratio | Cells may have no outline in a condition when its bright area is this many times the outlined area, and this many times what it is in the lowest condition; above 1. | report page, findings list |
| `saturated_signal_limit` | `0.05` | fraction | An image is named when more than this share of its signal (the pixels brighter than its own threshold) is saturated; between 0 and 1 (0.05 is 5 %). | report page, warnings, findings list |
| `lost_tissue_limit` | `0.5` | fraction | A colour (H&E) image has lost most of its tissue when it has less than this share of the tissue of the other images of its repeat; between 0 and 1. | report page, warnings, findings list |
| `dark_time_point_limit` | `0.85` | fraction | A time point is dark when its brightest pixels are below this share of those before and after it; between 0 and 1. Works together with `dark_time_point_steps`: both must hold. | report page, findings list |
| `dark_time_point_steps` | `5.0` | usual changes | A time point is dark only when the drop is also this many times the usual change from one time point to the next in that film; at least 0. Works together with `dark_time_point_limit`. | report page, findings list |
| `film_change_fold_limit` | `2.0` | ratio | A film grows brighter or dimmer when its last time points are this many times brighter or dimmer than its first; above 1. Works together with `film_trend_limit`: both must hold. | report page, findings list |
| `film_trend_limit` | `0.85` | correlation | A film grows brighter or dimmer only when its brightness also follows time this closely (rank correlation: 1 is always in the same direction); between 0 and 1. Works together with `film_change_fold_limit`. | report page, findings list |
| `cut_objects_limit` | `0.1` | fraction | Objects cut by the first or last slice of the Z-stacks are named from this share of a condition's objects; between 0 and 1 (0.1 is 10 %). | report page, findings list |
| `unmatched_outlines_limit` | `0.2` | fraction | Outlines without their partner, such as cells without a nucleus, are named from this share of a condition's outlines; between 0 and 1 (0.2 is 20 %). | report page, findings list |
| `clear_stain_limit` | `0.65` | separation | The check for cells without an outline uses only images whose stain stands out from the background more than this (`otsu_separation` in `image_qc.csv`; noise alone gives 0.64); between 0 and 1. | report page, findings list |
| `near_zero_limit` | `10.0` | grey levels | Two values both below this many grey levels are not compared: 3 against 0.5 is not a 6-fold difference; at least 0. | report page, findings list |
| `image_area_fold_limit` | `1.25` | ratio | The images do not show the same area when the largest area is this many times the smallest; above 1. | report page, findings list |

Not settings: the limits of the light check (uneven light and fixed shadows) and of the check
whether a mask fits its image, because they are used while the images are read, and those of the
channel check, which the run manifest records together.

## Cellpose settings (`[cellpose]`)

These configure the optional Cellpose segmentation
([masks](user_guide.md#making-masks-with-cellpose-optional)); preprocessing itself ignores them.
The masks Cellpose makes define the objects later tools measure, so the model and its
thresholds are scientific choices: review the masks.

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `model` | `"cpsam_v2"` | | The built-in Cellpose 4.2.1.1 model: `cpsam_v2`, `cpsam`, `cpdino` or `cpdino-vitb`. Its weights are downloaded from a pinned revision and checked the first time it is loaded; a model is never substituted. | masks |
| `device` | `"cuda"` | | Where the model runs: `cuda`, `mps` or `cpu`. A GPU that is not available is refused, never replaced by the CPU: choose `cpu` deliberately. | execution |
| `diameter` | unset: the model's native scale | pixels | The typical object diameter, never 0. Increase it if objects are split, decrease it if they are merged. | masks |
| `flow_threshold` | `0.4` | | The flow error threshold, 0 or more: increase to keep more objects, decrease if you get badly shaped ones. | masks |
| `cellprob_threshold` | `0.0` | | The cell probability threshold, usually between -6 and 6: decrease to find more and larger objects, increase to find fewer and smaller. | masks |
| `normalize` | `true` | | Always `true`: Cellpose's own per-image normalisation (each channel to its 1st to 99th percentile). Any other value is refused. | masks |
| `batch_size` | `8` | tiles | Tiles run at once on the device, 1 or more: lower it if the GPU runs out of memory. | execution |

## Limits for a running acquisition (`[live]`)

Experimental. Used only by a session that registers images while they are acquired
([many images one after another](python.md#registering-one-image-while-others-are-still-being-acquired)). All are unset, and
then no image is left out. An image is left out when one channel is beyond one limit; the image
stays where it is, and the value measured is recorded beside your limit. Use the values of images
you find good and poor (`image_qc.csv` of the first run) to choose a limit: they differ between
stains and microscopes. A weak stain or few cells can also cross `min_otsu_separation` and
`min_laplacian_variance`, and that may be your result. For a film, the middle time point counts.
Z-stacks are never left out.

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `channels` | unset: every channel | | The channel IDs the limits are for, such as `["DNA"]`. Use it when one stain is naturally faint. | images left out |
| `max_saturated_fraction` | unset: off | | Leaves out an image with a larger share of saturated pixels, 0 to 1 (`0.01` is 1 %). | images left out |
| `min_otsu_separation` | unset: off | | Leaves out an image whose bright part stands out less from the rest, 0 to 1. Noise alone gives 0.64. | images left out |
| `min_correlation_1` | unset: off | | Leaves out an image whose neighbouring pixels are less alike, -1 to 1: an empty field is near 0. | images left out |
| `min_laplacian_variance` | unset: off | | Leaves out a less sharp image, 0 or more. The value falls when an image is out of focus. | images left out |

## Precedence, partial and complete files

A settings file is TOML (or JSON, by its `.json` suffix): `settings_version = 1`, then a
`[common]` section and a `[cellpose]` section. An unknown section or key, another
`settings_version`, or a value the run or Cellpose would refuse is refused when the settings
are loaded, updated or saved, naming it.

**Precedence.** For each `[common]` key, the run uses, in order:

1. the value the settings name (`preprocess_dataset(plan, settings=...)`, `run --settings FILE`,
   the notebook's **Load settings**); on the command line, an option such as `--workers` wins
   over the file;
2. otherwise the previous run's value, for settings that support inheritance:
   `bin_count` (for the pixel type it was recorded for), `histogram_range`,
   `robust_quantiles`, `min_central_bins`, `outlier_limit`, `saturation_limit`,
   `min_images`, `repeat_fold_limit`, the [report page limits](#report-page-limits) and
   `verify_content`;
3. otherwise the default.

The execution settings `mode`, `workers`, `max_ram` and `memory_limit` do not inherit.
Supply them for each run if you do not want their defaults.

**Partial files** override only the settings they name. Unnamed inheritable settings retain
their applicable recorded values; other unnamed settings use their defaults. For example,
the following file changes the outlier limit while preserving a previously recorded robust
histogram range:

```toml
settings_version = 1

[common]
outlier_limit = 4.0
```

`run --settings FILE` prints the settings that were left at their default. The run's records hold
the values, not whether you wrote them: a short and a complete file with the same values give
identical records.

**Complete files**, written by `save_settings` or the command `settings -o`, name every setting
that has a declared default, so they set those keys to the file's values rather than inheriting
them. Unset `bin_count` and `verify_content` can still inherit; unset `max_ram` uses the
current run's automatic memory cap, not the previous cap. Keep the settings file with the
results, and retain the manifest and execution record to identify the resolved values.
In Python, `load_settings(path)` reads either kind and fills unnamed keys that have declared
defaults. Loading and saving a partial file can therefore turn inherited values into explicit
defaults.

The notebook's **Save settings** writes the values its widgets show; which keys it names is
described in [settings files in detail](#settings-files-in-detail).

## Complete workflow

Write a complete settings file for a shared computer (two images at a time) and a more
tolerant outlier limit, keep it beside your results, and give it to the run. The starting point
is the registered dataset of the first analysis of [Register your dataset](../usage.md#your-first-analysis).

<details>
<summary><strong>Python — Write, edit and use a settings file</strong></summary>

<!-- example: settings-workflow -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing.settings import (
    cellpose_settings,
    load_settings,
    save_settings,
    update_settings,
)

settings = load_settings()  # every setting at its default; or load_settings("lab.toml")
settings = update_settings(settings, {"common": {"workers": 2, "outlier_limit": 4.0}})
save_settings(settings, "lab.toml")  # a complete file, to keep or share

plan = mp.plan_preprocessing("my_experiment")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan, settings="lab.toml")
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(result.intensity)  # the warnings, with outlier_limit = 4.0

print(cellpose_settings(load_settings("lab.toml")))  # the [cellpose] section, for segmentation
```

</details>

<details>
<summary><strong>CLI — Write, edit and use a settings file</strong></summary>

<!-- example: settings-workflow-cli -->
```bash
morphobricks-preprocessing settings -o lab.toml
morphobricks-preprocessing run my_experiment --settings lab.toml
```

The first command writes every setting at its default. Before the second, open `lab.toml` in a
text editor and change `workers = "auto"` to `workers = 2` and `outlier_limit = 3.0` to
`outlier_limit = 4.0`. `settings --from mine.toml -o lab.toml` starts instead from a partial file
merged onto the defaults, and `--section cellpose` writes only `[common]` and `[cellpose]`.

</details>

## Settings files in detail

The run's settings and the Cellpose settings are declared once, with their defaults, units and
help, in the package's `defaults.toml` (MorphoBricks-Spec ADR 0011, the same in every brick).
The notebook's widgets start from these values. `morphobricks_preprocessing.settings` loads,
modifies and saves them with five functions that every brick exposes under the same names:
`load_settings`, `update_settings` and `save_settings` (used in the
[complete workflow](#complete-workflow) above), `run_arguments(settings)`, which gives the
keyword arguments of a run, and `cellpose_settings(settings)`, which gives the `[cellpose]`
section as the settings of a segmentation.

A settings file is TOML (JSON by its `.json` suffix), `settings_version = 1` (the default when left out), then `[common]`
(the run: `mode`, `verify_content`, `workers`, `max_ram`, `memory_limit`, `bin_count`,
`histogram_range`, `robust_quantiles`, `min_central_bins` and the intensity checks'
`outlier_limit`, `saturation_limit`, `min_images`, `repeat_fold_limit`, with the
[report page limits](#report-page-limits)) and `[cellpose]` (`model`, `device`,
`diameter`, `flow_threshold`, `cellprob_threshold`, `normalize`, `batch_size`). It may keep
only what it changes:

```toml
settings_version = 1

[cellpose]
diameter = 30.0
batch_size = 4
```

`verify_content`, `max_ram`, `bin_count` and `diameter` have no default: unset, they keep
their meaning (as the earlier run recorded; half the available memory; the pixel type's bin
count; the model's native scale). An unknown section or key, another `settings_version`,
or a value the run or Cellpose would refuse is refused when the settings are loaded, updated or saved, naming it.
`request_parameters(settings, "cellpose")` gives the flat parameters of one request
(`common` overlaid with the section), as MorphoFeature passes them. The experiment
description (`morphobricks.toml`), the run manifest and the records are not settings.

**One run request on every route.** `preprocess_dataset(plan, settings=...)`, the command
line's `run --settings FILE` and the notebook's **Load settings** read a settings file through
one resolver, `morphobricks_preprocessing.run_request.resolve_run_request(plan, settings)`.
Each `[common]` key is taken from, in order: the file, when it names the key; the value the
earlier run in the output folder recorded (the bins, the histogram range and quantiles,
`min_central_bins`, the intensity checks' limits and `verify_content`); the default. A
partial file therefore changes only what it names (unlike `load_settings`, which fills every
other key with its default):

```toml
settings_version = 1

[common]
outlier_limit = 4.0
```

run on an output folder whose earlier run used a robust histogram range keeps the robust range
and changes only the outlier limit. That is the override form. A file written by `settings -o`
leaves out `bin_count`, `verify_content` and `max_ram`. One written by **Save settings** always
names `verify_content` and `workers` (`"auto"` unless you chose a number: loading `workers =
"auto"` without `max_ram` keeps the default), names `max_ram` only when you changed the workers or
cap and kept **Auto**, and leaves out `bin_count` only when it is the pixel type's default, you did
not choose it, and the earlier run did not record another count for this pixel type. A key left
out keeps the earlier run's value (`max_ram`: the default cap); every other value, the histogram
range included, is the file's, so editing one key of such a file sets the rest to the file's
values, not to the earlier run's. **Save settings** writes the values shown in its widgets as
above (the memory cap only as said). `workers` defaults to `"auto"`
and `max_ram` to half the memory available when the run starts (`0`: no cap), the same on every
route.

From the command line, `settings` writes the effective settings, to start a file to edit, keep
beside the results or share. It reads no experiment and writes nothing else:

```bash
morphobricks-preprocessing settings -o preprocessing.toml
morphobricks-preprocessing settings --from mine.toml --section cellpose -o used.json
morphobricks-preprocessing settings
```

The first writes every setting at its default (load); edit the file (modify); then pass it to
`load_settings("preprocessing.toml")` and `run_arguments` or `cellpose_settings` (run), or give
it to MorphoFeature. `--from FILE` merges a settings file (it may set only what it changes) onto
the defaults, as `load_settings` does. `--section NAME` (repeatable) writes only `common` and
the sections named. `-o FILE` writes TOML, or JSON for a `.json` name; without `-o` the TOML is
printed. An existing file is never replaced unless `--overwrite` is given. An unknown section or
key, a value the run or Cellpose would refuse, or a file that cannot be read is refused, naming
it (`Settings not written: ...`, exit status 1), and nothing is written.
