- Three functions that no MorphoBricks program called: `zarr_missing.check_missing_chunks` (use
  `chunk_warnings(image_chunks(...))`, as `check` and `run` do), `description_read.read_structure`
  (use `read_description_bytes`, which runs the same checks and then the others) and a private
  helper of `notebook_plots`. None was in the package's public list, and nothing that a run, the
  command line or the notebook does changes.
