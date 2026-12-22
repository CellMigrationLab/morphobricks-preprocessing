- An uncompressed ImageJ or OME-TIFF image stack whose end is missing (an interrupted copy or
  download, a full disk) is now unreadable (`unreadable_tiff`) instead of opening as its first
  plane: when every image was cut, a `YX` mapping accepted them as 2-D images without a warning.
  The header check masks use since #712 now runs in `inspect_tiff` too (#716).
