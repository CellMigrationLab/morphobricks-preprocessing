- Z-stacks, step Z2 (behind the closed gate; no run reaches a volume until Z3): a run reads every
  plane of every volume once (`volume_check.check_volume`, never kept from an earlier run) instead
  of computing rows for it, and stages the check and its pictures in `.staging/volumes/`, bound to
  the image's fingerprint, the check's version and the fingerprints of the masks the plane choice
  read (registered depth masks at t = 0); an interrupted run resumes a staged volume only while
  all of these are unchanged and every picture has its recorded SHA-256. A run of volumes only
  writes no histogram or image QC table and removes an earlier run's (ADR 0010 VC1, P99); a mixed
  run writes rows for its plane images only. Failures are `unreadable_planes` with the codes
  `volume_plane_unreadable`, `volume_planes_incomplete` and `volume_check_memory`.
- Golden fixtures freeze the version 7 `checks` algorithm (`tests/data/checks_v7_golden.json`).
- A publication record may not remove a file it publishes itself (#398 guard, Z2 review): both
  when it is written and when a committed publication is finished.
