- Light check: a repeat with 10 to 29 images is now judged for uneven light, when a corner is more than
  30 % darker than the centre (provisional). Before, it was "not assessed" under 30 images. Fixed shadows still need
  30 images, and from 30 images nothing changes. In `discovery_report.json`, `illumination.version` is 2,
  and `shadow`, `shadow_area` and `shadow_depth` are null in an assessed entry of 10 to 29 images. An
  older report still opens. After an update, run with `--mode full` to have such a repeat judged.
