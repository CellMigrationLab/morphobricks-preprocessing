- When a program uses a finished output again and the list of what to solve first
  (`report_findings.json`) in the run folder has changed since, one warning says so: "The list of
  problems to solve first has changed since this output was measured; MorphoCoverage will show the
  older list. Measure into a new folder to pass the new one on." The output and its record stay as
  they are. The comparison is part of `reuse_or_refuse`; there is no new public name.
