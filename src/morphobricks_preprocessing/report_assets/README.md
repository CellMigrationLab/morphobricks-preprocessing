# Assets embedded in the HTML report

- `plotly-cartesian.min.js`: plotly.js 4.1.1, the cartesian partial bundle
  (`plotly.js-cartesian-dist-min` on npm), MIT licence (`PLOTLY_LICENSE`). Copied byte for byte
  from MorphoCoverage `8019a9ca3560b205012bf63bd69a80ba2e32f32d`
  (`src/morphocoverage/workflows/assets/`), SHA-256
  `79542150855a52c567260e3137095dbe2b744e6d702a5cabe67da246942fba7a`.
  `report_page` writes it into every `report.html` once, so the figures work offline; no network
  request is made. `tests/test_report_page_assets.py` checks the SHA-256. To update, update
  MorphoCoverage first and copy its file and licence here with the new commit and SHA-256.
