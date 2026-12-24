- `field_segment.FieldSegmenter` no longer uses recorded Cellpose settings when every mask was
  replaced or changed since they were recorded: it refuses (`masks_not_recorded`) and says what to
  do. Masks of which only some were corrected by hand are used as before.
