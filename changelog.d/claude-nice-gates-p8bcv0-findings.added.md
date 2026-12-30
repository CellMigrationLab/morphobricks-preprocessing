- `pass_findings_on(inputs, folder, brick)` writes the list of problems to solve first (`report_findings.json`) of an
  opened run into a program's own output folder, for the programs that read this output. A run without a readable
  list gives one warning and no file.
