- `report.html` hides only the path in a message. The text after a path, up to the last slash of the
  message, could disappear with it, for example the names of the images that differ. A path with
  spaces is still hidden whole; without quotes it ends at a file extension, at the punctuation
  after it or at a word that messages put after a path, such as "is" or "after".
- `copy_differs` also names an earlier version of preprocessing as a cause: it did not keep the
  name of a single channel. Existing runs and their results are not affected; only a new conversion
  into such a folder stops. Convert into a new folder, then describe and run the new copies.
- An axis that the image headers do not name and that has several planes (`QCYX`) needs a role:
  `describe` and `check` say so and print one `run` command for each role that fits. Before, they
  suggested `--axes=-CYX`, which `run` refuses. For such an axis with one plane, `describe` prints
  `run` with `--axes`, and accepts an image without a channel axis (`QYX`) as one channel.
- The warning on the channel order no longer proposes the order of a header that repeats a name,
  and `CD4` is no longer said to agree with `CD4-` in the header. On Windows, a printed channel list
  is in quotes, so that PowerShell keeps it whole.
- The notebook's time estimate for kept Z-stacks follows the content check box and the memory limit
  at once.
