- The first run after an upgrade keeps the rows of an earlier version when no value changed since:
  preprocessing 0.12.0 and normalization 0.12.1 or later (`versions.ROW_VALUES_SINCE`). Rows of
  older versions are recomputed once, as before (#837).
