# The histogram table in a later brick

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
    source_relative_path="control/bio_rep1/tech_rep1/img_01.tif",
    condition="control",
    biological_repeat="bio_rep1",
    technical_repeat="tech_rep1",
    histograms=[compute_plane_histogram(plane)],  # one per channel
    position_id="img_01",  # required: the XY position within its technical repeat
    channels=("DNA",),  # the channel ID of each histogram, in order
)
write_plane_histograms([record], "plane_histograms.parquet", channel_ids=["DNA"])

# In a later brick: pool one channel of any group and derive normalization parameters
records = read_plane_histograms("plane_histograms.parquet")
for key, members in group_records(records, "condition").items():
    pooled = PooledHistogram(members, channel="DNA")
    params = percentile_range(pooled, low=1, high=99.8)
    normalized = params.apply(plane, clip=(0, 1))
```
