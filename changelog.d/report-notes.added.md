- Report page: a "Please check" card names a time point of a film whose brightest pixels are below 85 %
  of both neighbours, when the drop is at least 5 times the usual step of the film. Every film of 9
  time points or more is judged, also those not shown. Two dark time points in a row, the first and
  the last one, and blur are not found. Provisional limits; no table, JSON field, warning code or exit
  code changes, and no image is left out.
- Report page: a "Please check" card names the films whose brightest pixels grow or fade steadily, 2-fold
  or more from the first three to the last three time points. It says that this can be a dye still
  entering, bleaching or the biology, and that the images cannot tell. Provisional limits.
- Report page: a "Please check" card names images cut off at the highest value of a 10-, 12- or 14-bit
  camera (1,023, 4,095 or 16,383) stored in 16-bit files, also when the values were multiplied to fill 16
  bits. Images kept as Z-stacks are not looked at.
  Provisional limits.
- Report page: an image or slide scan in a format that is not read, such as `.ndpi`, is named as missing
  from the run, with how to convert it, instead of "No action needed if these are not images".
- Report page: when no condition is marked as the one others are compared with and one is named like a
  control (DMSO, control, ctrl, vehicle, untreated, mock, WT and the like, as a whole word), a card asks
  whether it is the control.
