- Run manifest version 8: with content verification, each mask's content SHA-256 is recorded, so
  `RunInputs.open` says whether a stale mask was only `touched` or has other `content`, as it does
  for images. Runs of versions 7, 6 and 5 stay readable (#609).
