- **The report page has a section on Z-stacks (Z-stack plan, step Z4).**
  - *What it shows.* For each Z-stack kept in the run: its planes, the Z step and where it is from,
    the planes read, the stored parts of an OME-Zarr image, and one plane and the maximum
    projection of each channel, for orientation only. It says that histograms, normalization and
    quality measures are not computed for Z-stacks, and whether the next tool was checked.
  - *What changes.* The sections on intensity and quality no longer say "No warnings" for Z-stacks:
    nothing was computed for them. A missing Z step and a run with both Z-stacks and plane images
    each have a card in plain words. The mask step keeps the pictures.
  - Reports of runs without Z-stacks are unchanged.
