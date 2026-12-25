- `report_findings.json`, written with `report.html` by every run and again by the mask step: what the page
  lists under "Before you compare, solve these first", as data (a code, the title, the conditions or the
  whole run, the masks, channels and images, and the SHA-256 of the run's manifest),
  and what the page says was not checked.
  `RunInputs.report_findings()` reads it, and says so when the file is missing or belongs to another run.
  The page itself does not change.
