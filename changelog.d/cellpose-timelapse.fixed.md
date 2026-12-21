- Cellpose time-lapses: a finished time-lapse mask now waits up to 120 s (`STAGED_LOCK_WAIT`) for
  another writer of the same mask type to release the write lock instead of being thrown away at
  once; the refusal after the wait is unchanged and 2-D masks still never wait (#759).
- Cellpose: unfinished hidden masks left by a killed run (`.<name>.tif.<random>.tmp`) are listed
  by the new `segmentation_left_over.stray_temporaries`, shown with their size after a notebook
  batch and returned in `segment_dataset`'s new `left_over` (with the `.previous.` copies); never
  deleted (#760).
