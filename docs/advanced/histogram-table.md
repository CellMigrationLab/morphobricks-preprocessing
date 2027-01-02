# The histogram table in a later tool

Preprocessing records an intensity histogram of each channel of every image plane in
`plane_histograms.parquet`. Later tools use it to choose and compute an intensity normalisation
for any group (an image, a biological repeat, a condition) without recomputing the histograms.
Opening a registered dataset can still read source files for content verification; applying
normalisation parameters to an image requires its pixel values.
This page explains how the histograms are built and read. It follows [Register your dataset](../usage.md#check-that-it-worked).

## How the histograms are built

| Images | Bins (`bin_count` unset) | Range |
|---|---|---|
| 8-bit and 16-bit integers | One bin per value | Exact: every value has its own bin |
| Wider integers | 65,536 | `histogram_range`: each plane's minimum to maximum (`minmax`, the default) or between `robust_quantiles` (`robust`) |
| Floating point | 10,000 | As for wider integers |

- Every plane of a run has the same number of bins. A `bin_count` you set, or the one an earlier
  run recorded, replaces the default.
- Integer bins have whole-number limits, so an integer histogram whose values fit in the bins is
  exact.
- With the robust range, pixels outside the robust quantiles are kept as separate underflow and
  overflow counts, never dropped.
- Each plane is binned on its own, so adding images does not change eligible existing
  histograms when the applicable binning settings remain the same.
- Groups are combined by pooling pixel counts, never by averaging per-image statistics. Exact
  minima and maxima come from the stored extrema, and no percentile of a pooled histogram is off
  by more than half the widest bin in the group.

The settings are described on the [settings page](settings.md#histogram-construction), and the
full rules in the [contract](contract.md). The simulation study behind these choices is in
[experiments/binning_study](../../experiments/binning_study).

## Read the table

The functions come from the [normalization
library](https://github.com/CellMigrationLab/morphobricks-normalization)
(`morphobricks_normalization`), which is installed with preprocessing. Use `read_plane_histograms`
instead of reading the file yourself: some numbers are stored as text, and the bins are stored as
positions, not as intensities ([every column](../output-tables.md)).

One table row per image, with its median, low and high percentile and share of saturated pixels in
each channel ([meaning and unit](../output-tables.md#one-row-per-image)):

<details>
<summary><strong>Python — One row of intensities per image</strong></summary>

<!-- example: histogram-table -->
```python
import pandas as pd
from morphobricks_normalization import image_summaries, read_plane_histograms

records = read_plane_histograms(
    "my_experiment_MorphoBricks_Preprocessing/plane_histograms.parquet"
)
table = pd.DataFrame([summary.to_row() for summary in image_summaries(records)])
table.to_csv("image_intensities.csv", index=False)  # outside the output folder
```

</details>

To rescale images, follow the [normalization
guide](https://github.com/CellMigrationLab/morphobricks-normalization/blob/main/docs/usage.md#your-first-analysis):
it uses one scaling per biological repeat, shared by its conditions. Never rescale each condition on
its own if you will compare intensities between conditions: this removes the difference.
