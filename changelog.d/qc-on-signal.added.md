- **A warning for a saturated stain, not only for a saturated image.** `saturated_signal` names an
  image channel with more than 5 % of its signal at the highest value the files can hold. The signal
  is the pixels above the image's own threshold, which image QC already measured.
  `saturated_image`, a share of all pixels, keeps its meaning and its limit.
- **A warning for an H&E image that lost most of its tissue** (`tissue_mostly_lost`): less than half
  the tissue of the other images of its repeat. It needs no mask.
- `discovery_report.json` records the values of both under `signal_checks` (version 1).
