- The mask of a Z-stack: the report, the notebook and the `masks` command give the number of
  different labels in the whole stack as "Objects". The number counted once per slice has its own
  column. `mask_relationships.json` is unchanged.
- The report no longer puts files that are not images (a README) before real warnings: they are
  "Know this". A left-out file that looks like an image stays "Please check".
- A mask that is already read in parts and still needs more memory is no longer told to be saved as
  tiled TIFF or OME-Zarr; the message gives the memory it needs as `--memory-limit` takes it (for
  example `22MiB`), and says that more is faster.
- The `masks` command says when the number of labels of a Z-stack is not its number of objects.
- After a run, the notebook points to **Compare groups**, not to a Step 4 that does not exist.
