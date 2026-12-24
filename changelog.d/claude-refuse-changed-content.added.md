- `RunInputs.refuse_changed_content()`: a program that measures calls it after its last read and
  before it publishes. It compares every image and mask with the run again (size, time and, when the
  run recorded it, content) and refuses with `RUN_FOLDER_STALE`, naming the files, when one changed
  meanwhile.
