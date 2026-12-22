- A recorded mask check no longer counts for masks moved or copied alone when a link to them was
  put where the run recorded its masks folder: they read `not yet checked` (review jn B1). An
  experiment moved together with its masks still keeps its checks.
- Consumer discovery: a package whose `Name` or `Version` is continued by a line of white space is
  refused as malformed, as every other folded name or version is (review jn B2).
- Frame times of an OME-TIFF: `TheC`, `TheZ` and `TheT` written as `00` or `+0` are read as 0
  (review jn S1).
