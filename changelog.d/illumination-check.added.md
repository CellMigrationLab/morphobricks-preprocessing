- Light check: the run now says when the images of one biological repeat are darker at the same
  place in every image, per channel: a fixed shadow (dirt in the light path) or uneven light
  (corners more than 20 % darker than the centre). It needs 30 images per repeat and channel;
  otherwise it says "not assessed" and why. It is an observation in `report.html` (with a
  picture of the light), in `discovery_report.txt` and under the new optional key `illumination` of `discovery_report.json`: no image is corrected or
  excluded, and exit codes, tables and the manifest stay as they were.
