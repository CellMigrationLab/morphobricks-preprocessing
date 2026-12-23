- A run, `check` or `masks` removes the hidden temporary file of a report that a killed one left in
  the output folder (`.discovery_report.json.<8 characters>.tmp.json` and the same for its text and
  for `mask_relationships.json`), once it holds the folder's lock (#863).
