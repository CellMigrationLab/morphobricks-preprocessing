- `describe` and `check` offer the roles of an axis nobody named also when it has one plane and
  another image is what the run refuses, instead of printing an `--axes` value that the run
  refuses (#860).
- `masks` says that preprocessing must be run with the masks first when no complete run used the
  declared masks, names the folder it searched when that folder holds none, and no longer ends with "Relationships saved to None" when the masks are not the
  ones the run recorded (#863).
- `declare-masks --masks FOLDER` warns when the first TIFF mask of a type is not stored as whole
  numbers, which `run` refuses (#863).
