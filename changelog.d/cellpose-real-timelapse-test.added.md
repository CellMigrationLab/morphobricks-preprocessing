- Tests: an opt-in real-Cellpose test of a time-lapse (`tests/test_segmentation_cellpose_real.py`,
  set `MORPHOBRICKS_REAL_CELLPOSE=1`; skipped without Cellpose 4.2.1.1 and the `cpsam_v2` weights
  on disk, nothing is downloaded): `segment_dataset` gives one int32 `TYX` plane per time point,
  each equal to the same frame segmented alone, and a second run skips.
