- **A run of Z-stacks only can be opened (#801).** Such a run writes no
  histogram table, and `RunInputs.open` took that for a stale run (`RUN_FOLDER_STALE`). It now
  opens without one; asking for its histograms, image QC or normalization is
  `VOLUME_STATISTICS_NOT_COMPUTED`. A table a run recorded and that is gone is still stale.
- **An interrupted publication never removes a table its manifest records (#793 review).** A
  publication record edited to remove a table of the very results it publishes is refused.
