- **Consumer discovery: same-name metadata that declares nothing can no longer hide which
  distribution Python treats as installed (ChatGPT ji B2).** Python's global `entry_points()`
  keeps only the first distribution of each name on `sys.path`. A same-name `*.egg-info`
  (folder or file), zip entry, linked `*.dist-info` (malformed too) or `EGG-INFO` under an
  `.egg` path now makes a consumer or snapshot member of that name an ambiguous distribution, in
  either root order. The name is the one Python uses: the folder name, or the `Name` field for
  a zip folder, an `EGG-INFO`, or a suffix not exactly `.dist-info` or `.egg-info`. When that
  `Name` cannot be read, the search is incomplete. An `EGG-INFO` declaring a consumer is named
  by its `.egg`, not as `egg-info`. Unrelated legacy metadata still does not matter.
