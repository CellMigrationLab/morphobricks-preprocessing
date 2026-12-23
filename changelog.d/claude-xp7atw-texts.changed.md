- `RUN_FOLDER_STALE` first says to find out why the file changed, since preprocessing again accepts
  it as it is now and replaces the run; the code, paths and reasons are the same (#843).
- `ENTRY_SETTING_MISSING` says "setting(s) you must choose" instead of "that have no default", and
  `EntryError.fix` states that `message` already holds it, so a command prints it once (#626).
- `segmentation_record.json` records the masks' `purpose` (`cells` or `nuclei`, the output chosen
  for Cellpose; null when it was not stated). It is version 2; version 1 is still read, and an
  earlier release refuses version 2 (#666).
- The settings page says that `memory_limit` limits the working memory of one worker, not the
  whole process, and what to set with several workers (#678).
