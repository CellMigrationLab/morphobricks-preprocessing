- `RunInputs.refuse_changed_content()`, the check at the end of a measurement, accepts a file whose
  time stamp changed (a backup or a sync) when its content is proven to be the one the run recorded.
  A run that recorded no content still refuses it, and so does opening a run.
