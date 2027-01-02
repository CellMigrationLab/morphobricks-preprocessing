- Images unlike the others: one rule for the run, the report page, the notebook and the live
  check. Ten recorded measures of each channel of an image are compared with the other images of its
  condition and biological repeat, and give one value: how many times as far from the others the
  image is as the usual image of the run. An image above 2.5 is named, with its channel
  (`image_unlike_others`). On a public Cell Painting set of 2,016 images it names 120. Groups of at
  least 4 images are compared (before: 5). To get the values, run preprocessing again: no image is
  read again when its files have not changed.
- The report's five sections on single images show the value that decides for every image, as a dot
  plot by condition and biological repeat with the limit as a dashed line, also when nothing is found:
  sharpness, saturated share of the signal and of all pixels, and the distance from the other images.
  The least sharp image of every channel has its own tab. Saturated pixels are blue (before: red). The
  nine measures of image quality are one folded table with a link to `image_qc.csv` (before: one plot
  for each measure and channel).
- Uneven light: `discovery_report.json` holds the picture of every biological repeat and channel (before:
  one channel), and the report shows them side by side on one grey scale, with a map of the darkest
  corners. Groups kept from an earlier run have no new picture: for these, run preprocessing again with
  all images read (a new output folder, or `--mode full`).
- The report: an image that a check names stands in one box with the typical image it is compared
  with, and the pictures of a check are one figure to save (before: one file for each picture). To see
  it, run preprocessing again: no image is read again when its files have not changed.
