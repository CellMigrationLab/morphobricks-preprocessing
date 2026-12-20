- **The notebook never raises when the output folder changes over an out-of-range check limit
  (ChatGPT jh-B1, jk-S1).** The saved limits are shown through `IntensityPanel.use_given`, as the
  settings-file load path does since #771: an out-of-range limit stays shown with its error card.
- **OME frame times: `SizeT` sizes nothing, and a plane without `TheC`, `TheZ` or `TheT` is not
  timed (ChatGPT jj-B1, jj-B2).** A file's `SizeT` of 10^9 no longer builds a billion-item list;
  a missing index (all three are required by the OME schema) is no longer read as 0, which could
  complete a series from malformed metadata and give a wrong frame interval.
- **The conversion helpers' check of an output type's folder refuses links (ChatGPT jf-B2),**
  as the two other listings of `unrecorded.py` do: a link added since the run opened could lead
  conversion out of the masks folder. A link loop in the masks folder now stops a tissue-mask
  step that reuses a mask too.
- **A recorded mask check counts only when its folder, the run's recorded masks folder and the
  folder the masks are read from agree (ChatGPT jf-B1; owner: strict relocation trust).** At the
  four consumer gates (`mask_check_status`, `require_checked`, `resolve_request`, the conversion
  helpers), a masks folder given as `masks_root=` elsewhere leaves its masks `not yet checked`
  (`A_MASK_UNCHECKED`), even for a same-bytes copy: a run whose masks folder moved is opened
  with `masks_root=`, but its masks are read only after preprocessing is run again.
- **Consumer discovery: a malformed `METADATA` header line is "malformed distribution metadata"
  (ChatGPT ji-B3).** A field name that Python's email parser does not read as one (`Bad Key:`,
  non-ASCII, control characters) ends Python's headers, so no `Name` or `Version` after it is
  taken as an identity; a `Name` or `Version` ending in white space (which Python keeps) is
  refused too. Folded identity headers and lines that are not `Key: value` are now this same
  refusal rather than an unknown source.
- **Consumer discovery imports nothing while it reads a ZIP root (ChatGPT ji-B1).** The CP437
  codec, which `zipfile` looks up for member names, is looked up when `consumer_metadata` is
  imported, so a first lookup during a scan no longer calls `sys.meta_path` finders.
- **No user file named `.inspection.json.*.tmp` is deleted (ChatGPT io IO2).** The inspection
  folder's pending-image clean-up removed every file of that name; `write_text_atomic` already
  removes the temporary file it makes, and other such files are kept and ignored as dot-files.
