- **A stack that lost its last planes is refused.** A TIFF cut off between two planes could open as a
  complete, shorter stack and be measured. Every incomplete TIFF is now named as damaged, with the
  advice to copy it again; before, some ended in a Python error. Check results made from interrupted
  copies.
- **`check` and `run` give the same answer** in more cases: images whose dimensions are arranged
  differently, axes without a role, masks with another number of time points or slices than their
  image, and images too large for the memory limit. `check` passed them and `run` refused.
- **The commands printed by `describe`, `check` and `convert` work when pasted:** they carry the
  axis roles you named, values that start with a dash, and quotes on Windows.
- `describe --publish`: repeating the same command succeeds; `--exclude IMAGE` publishes when the
  folder holds other images; a path that ends in `/` is accepted.
- A large image refused for its memory now comes with the `convert --store ome-zarr` command that
  helps. `convert` needs less memory, copies 64-bit integers, and keeps the name of an image's single
  channel. A folder of copies made before 0.12.0 is accepted when only that name differs and no
  image was added.
- `masks` after editing masks without running preprocessing again stops and gives the commands to
  run; before, it said that the masks could be used.
- `A_MASK_UNCHECKED` also says what to do when the masks folder was moved without the experiment.
- OME-Zarr masks placed in the masks folder are named as not read there, with what to do.
- An image saved again while the run writes its report is refused (`source_changed_during_run`).
- Regular frame times are no longer called uneven because of rounding, at exactly 1 %.
- Notebook: a folder changed from colour to separate channels must have its channels confirmed; a
  folder whose image type differs from the channel list stops the save instead of being dropped;
  **Yes, remove** answers only the question it was shown; a restart is no longer asked for when only
  the spelling of a version differs.
- Python: `publish_draft` refuses a draft with a folder whose channels nobody confirmed; a condition
  and its repeats can be renamed together.
- `run` says how many images were not compared with others, and why, instead of "no intensity
  warnings".
- Reading an image in blocks stays within the memory limit, also for compressed TIFF and OME-Zarr.
- In a container or cluster job, the disk cache no longer counts as used memory.
- A result file open in another program, a path too long for Windows, and Ctrl+C give one message, not
  a traceback.
- Files are never written through a symbolic link whose target does not exist.
- Cellpose: a finished time-lapse mask waits for another writer instead of being thrown away, and
  unfinished masks left by a killed run are listed.
- `report.html` hides the whole of a private path that contains spaces.
- Consumer discovery: old metadata of the same name can no longer hide the installed package.
