- The report lists the Z step of each Z-stack, its source and whether the planes are evenly spaced
  (OME `PositionZ`). Conditions or repeats whose Z steps differ by more than 1 % are named in the
  new warning `different_z_steps`; `different_pixel_sizes` now compares X and Y only (#750).
