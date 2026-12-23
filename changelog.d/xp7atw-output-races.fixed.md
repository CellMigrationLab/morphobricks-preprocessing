- Something that is not a regular file at `run_manifest.json` (a named pipe) is refused with
  `run_manifest_not_a_file` instead of being waited on for ever, and a folder that appears there
  during a run stops the publication with the same refusal, not an `IsADirectoryError` (#674).
- `--log` is opened so that it fails closed: a file or link that appears at its path between the
  check and the opening is refused, never written to (#151).
