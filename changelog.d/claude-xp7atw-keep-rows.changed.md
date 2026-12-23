- The first run after an upgrade keeps the rows of an earlier version when no value changed since:
  preprocessing 0.12.0 and normalization 0.12.1 or later (`versions.ROW_VALUES_SINCE`). Rows of
  older versions are recomputed once, as before. The manifest's `versions` and the text report name
  the oldest version that computed any kept row, which later runs compare with the limit (#837).
