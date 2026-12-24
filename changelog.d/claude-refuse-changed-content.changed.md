- **Newly refused: a run whose masks were rewritten after it.** `RunInputs.open` now also compares
  the content of every mask with the run, as it does for images. Until now a mask rewritten with the
  same size and modification time went unnoticed. It is refused with `RUN_FOLDER_STALE`, naming the
  mask. If the change was intended, run preprocessing again, then the masks step. Runs made with
  content verification off, and runs made before v0.12.0 (manifest version 7 or older), open as before.
