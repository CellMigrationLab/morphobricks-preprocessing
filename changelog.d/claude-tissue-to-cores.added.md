- **Numbered tissue cores (optional).** `convert-mask --to-cores NEW_ID`
  (`workflow.convert_masks(to_cores=...)`, `RunInputs.tissue_to_cores`) gives each separate piece of
  a tissue mask of at least 0.05 mm² (`--smallest-core-mm2`, `smallest_core_mm2=`) its own number, in a new mask. The tissue mask does not change.
  The report shows the numbers on the slide. Please check the number of cores: large dirt gets a
  number too, and it was not tried on a real tissue microarray.
