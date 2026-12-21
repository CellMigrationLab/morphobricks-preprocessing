- Z-stacks, step Z1 (behind the closed gate; no change in what a run does yet): the plane read
  check of a volume (`volume_check.check_volume`: every `(t, z, c)` read once and ticked off by its
  coordinates, a damaged plane named by file, `t`, `z` and channel, OME-Zarr chunks counted as
  expected, present and absent, one memory plan for the check and its pictures) and its orientation
  pictures from the same pass (`volume_pictures`: the middle plane, or the plane nearest the middle
  with a labelled pixel in any registered mask, and the exact maximum over Z, rendered through
  `inspection_render`). `plane_layout` and `iter_planes` take `measure=False` for planes only read.
