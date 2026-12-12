# Settings

Settings control how preprocessing runs and how strictly it checks your images; they never
describe your experiment. This page helps you find the setting for what you want to do, then
lists every setting of preprocessing and of Cellpose segmentation: what it does, its default and
unit, when to change it, and whether it can change your measurements, only the quality warnings,
or only how the run is carried out. The essential workflow (load, change, save, run) is in
[Register your dataset](../usage.md#change-the-settings).

## What do you want to do?

| Your goal | Settings | Changes measurements? |
|---|---|---|
| Recompute every image | `mode` ([reuse and verification](#reuse-and-verification)) | No |
| Run faster, or use less memory | `workers`, `max_ram`, `memory_limit` ([execution and memory](#execution-and-memory)) | No |
| Change how histograms resolve intensities | `bin_count`, `histogram_range`, `robust_quantiles` ([histogram construction](#histogram-construction)) | Yes |
| Get fewer or more quality warnings | `outlier_limit`, `saturation_limit`, `min_images`, `min_central_bins` ([intensity quality checks](#intensity-quality-checks)) | No |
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
or *execution* (how the run works; the results are the same).

### Reuse and verification

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `mode` | `"restart"` | | `restart` reuses eligible histogram rows and computes new or changed ones. Changes to bins, range, axis roles or `verify_content` can require recomputation. Verification may still read source files. `full` recomputes every histogram. | execution |
| `verify_content` | unset: as the earlier run recorded, `true` without one | | `true` reuses an earlier row only when the image's SHA-256 is the one recorded (every image is read once more to check it); `false` compares size and modification time only. Keep `true` unless reading every image again is too slow and nothing can change an image without changing its modification time. | execution |

### Execution and memory

| Setting | Default | Unit | What it does, and when to change it | Affects |
|---|---|---|---|---|
| `workers` | `"auto"` | images | Images read at once, each in its own thread. `auto` uses as many as the processors and `max_ram` allow; a whole number of at least 1 fixes it. Lower it on a shared machine. | execution |
| `max_ram` | unset: half the memory available when the run starts | bytes | With `workers = "auto"`, the memory the run may use; `0` means no cap. Unset, the run reads one image at a time when the available memory cannot be read or cannot hold the largest image (`default_cap_read_serially`); a cap you give refuses such an image instead (`image_over_max_ram`). | execution |
| `memory_limit` | `1073741824` (1 GiB) | bytes | The most working memory one plane may use; a larger plane is read in blocks with the same results. Lower it on a machine with little memory. | execution |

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
| `outlier_limit` | `3.0` | robust deviations | How far an image or a biological repeat may lie from the others before it is reported. Raise it when noisy data give many false warnings. | warnings |
| `saturation_limit` | `0.01` | fraction | The fraction of saturated pixels above which an image is reported (`0.01` is 1 %); at least 0 and below 1. | warnings |
| `min_images` | `5` | images | The fewest images of a condition and biological repeat an image-outlier comparison needs; smaller groups are not compared. It does not apply to the repeat comparison (`repeat_intensity_shift`), which always needs at least 4 biological repeats with the channel in a condition. | warnings |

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
   `min_images` and `verify_content`;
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

**Complete files**, written by `save_settings` or the command `settings -o`, name every setting
that has a declared default, so they set those keys to the file's values rather than inheriting
them. Unset `bin_count` and `verify_content` can still inherit; unset `max_ram` uses the
current run's automatic memory cap, not the previous cap. Keep the settings file with the
results, and retain the manifest and execution record to identify the resolved values.
In Python, `load_settings(path)` reads either kind and fills unnamed keys that have declared
defaults. Loading and saving a partial file can therefore turn inherited values into explicit
defaults.

The notebook's **Save settings** writes the values its widgets show; which keys it names is
described in the [user guide](user_guide.md#settings-load-modify-save-run).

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
