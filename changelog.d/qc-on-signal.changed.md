- **H&E images are compared on their tissue, not on the bare glass.** For colour images,
  `image_intensity_outlier` and `repeat_intensity_shift` now use the median of the stained pixels.
  Before, they used the median and the 99.8th percentile of all pixels. **Do not compare these
  warnings, or their number, with those of an earlier version.** The histogram table, the image QC
  table and the exit codes are unchanged.
  Tissue is what `he_tissue_v3` calls tissue; each new or changed 8-bit colour image is read once more
  for it.
- **H&E images are no longer named `saturated_image`.** White glass is at the highest value the files
  can hold, and that says nothing about the stains.
