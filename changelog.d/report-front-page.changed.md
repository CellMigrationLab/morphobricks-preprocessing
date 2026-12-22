- The report says "Image quality not checked" at the top when a run holds Z-stacks or movies, so an
  empty list is not read as "the images are good".
- The report's first card gives the time points and slices, the outlines cut by the image border,
  the images or time points without any outline, and cells without a nucleus.
- The report names imaging settings that differ between the conditions (image size, pixel size,
  Z step, slices, time points). "Conditions" lists them with the brightness of each condition.
- Time points saved as separate files (`embryo1_t001`) are no longer listed as images that may be
  faulty; they have a note of their own. The run's warnings and exit codes do not change.
- The report and the notebook list images that are at least 1.5-fold brighter or dimmer than the
  others of their repeat, and only count the smaller differences. `discovery_report.txt` has all of
  them as before; warnings and exit codes do not change.
- Biological repeats that are each in one condition only are no longer called incomplete.
- Plainer words in the report: slices and time points are counted from 1, conditions have their
  names beside the folder names.
