- Run manifest version 8: with content verification, each mask's content SHA-256 is recorded, so
  `RunInputs.open` says whether a stale mask was only `touched` or has other `content`, as it does
  for images. Runs of versions 7, 6 and 5 stay readable (#609).
  Running again on the folder of an earlier run writes its manifest as version 8, so the manifest's
  SHA-256 changes once even when nothing else did: results tied to the old SHA-256 no longer match it.
  `RunManifest.to_dict()` accepts only version 8; a tool that calls it on a run it opened uses the new
  `RunManifest.recorded_data()` (same data for a version 7 run as before) or `recorded_sha256()`.
