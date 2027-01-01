- **The report page checks the slices of kept Z-stacks**: slices that are suddenly dark, a first or last slice that still
  has much signal, signal that grows or fades with depth, and slices with pixels cut off at the highest value or at
  0. A figure shows the signal through the slices, or every slice at every time point.
- **The report page checks how films move**: films whose picture slides away from its first time point, and time
  points that are exact copies of an earlier one, for films of planes and of Z-stacks.
- **Brightness in the order of imaging**: when the files hold the time they were taken, repeats whose brightness
  follows the order are named. The times are in `discovery_report.json` (`acquisition_times`).
- Five limits for these checks, in the settings file, on the command line and in the notebook: `dark_slice_limit`,
  `stack_end_limit`, `depth_change_fold_limit`, `film_move_limit` and `imaging_order_fold_limit`.
- **Z-stacks are checked like plane images where their sum allows it**: in a run of kept Z-stacks only, all with the same number of slices, the light, the
  brightness of repeats and conditions, images unlike the others and the same field imaged twice are checked on the
  sum of the slices. The focus is not: a sum hides a blur. The Z-stacks named are shown beside a typical one, as
  maximum projections.
