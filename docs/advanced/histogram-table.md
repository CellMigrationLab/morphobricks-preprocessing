# The histogram table in a later tool

Preprocessing records an intensity histogram of each channel of every image plane in
`plane_histograms.parquet`. Later tools use it to choose and compute an intensity normalisation
for any group (an image, a biological repeat, a condition) without recomputing the histograms.
Opening a registered dataset can still read source files for content verification; applying
normalisation parameters to an image requires its pixel values.
This page explains how the histograms are built and shows how a later tool reads them. It
follows [Register your dataset](../usage.md#check-that-it-worked).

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

## Where the functions come from

The histograms, the table format (`plane_histograms.parquet`, schema version 6, with channels
identified by their canonical IDs so that acquisitions may hold different channels), pooled
group statistics and normalisation methods belong to the
[normalization package](https://github.com/CellMigrationLab/morphobricks-normalization)
(`morphobricks_normalization`). It is installed with preprocessing, pinned to the full commit of
its v0.11.0 release candidate, `81f6b6c`, until the tag v0.11.0 exists. Import these functions
from `morphobricks_normalization`; the older paths through `morphobricks_preprocessing` were
removed in v0.4.0. Since v0.10.0 the table replaces `plane_histograms.csv`: run preprocessing
again to update an older output folder.

## Complete example

Write a table for one plane, then read it as a later tool does, pool one channel of each
condition and derive normalisation parameters. There is no command-line equivalent: this is
what a later tool does in Python.

<details>
<summary><strong>Python — Read and pool the histogram table</strong></summary>

<!-- example: histogram-table -->
```python
import numpy as np
from morphobricks_normalization import (
    PlaneRecord,
    PooledHistogram,
    compute_plane_histogram,
    group_records,
    percentile_range,
    read_plane_histograms,
    write_plane_histograms,
)

plane = np.random.default_rng(0).integers(100, 4000, (512, 512), dtype=np.uint16)
record = PlaneRecord(
    source_relative_path="ctrl/repeat_01/field_01.tif",
    condition="ctrl",
    biological_repeat="repeat_01",
    technical_repeat="single",
    histograms=[compute_plane_histogram(plane)],  # one per channel
    position_id="field_01",  # required: the XY position within its technical repeat
    channels=("DNA",),  # the channel ID of each histogram, in order
)
write_plane_histograms([record], "plane_histograms.parquet", channel_ids=["DNA"])

# In a later tool: pool one channel of any group and derive normalization parameters
records = read_plane_histograms("plane_histograms.parquet")
for key, members in group_records(records, "condition").items():
    pooled = PooledHistogram(members, channel="DNA")
    params = percentile_range(pooled, low=1, high=99.8)
    normalized = params.apply(plane, clip=(0, 1))
```

</details>
