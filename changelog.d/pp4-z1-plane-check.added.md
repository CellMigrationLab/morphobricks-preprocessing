- Z-stacks, step Z1 (behind the closed gate; no change in what a run does yet): the plane read
  check of a volume (`volume_check.check_volume`: every `(t, z, c)` read once and ticked off by its
  coordinates, a damaged plane named by file, `t`, `z` and channel, OME-Zarr chunks counted as
  expected, present and absent, one memory plan for the check and its pictures) and its orientation
  pictures from the same pass (`volume_pictures`: the middle plane, or the plane nearest the middle
  with a labelled pixel in any registered mask, and the exact maximum over Z, rendered through
  `inspection_render`). `plane_layout` and `iter_planes` take `measure=False` for planes only read.
- The volume check's maximum over Z is taken by `projection.PlaneAccumulator` (new `add_block`
  and `end_slice`, the same bytes as whole slices), not a second implementation. Its memory plan
  counts rendering from measured bytes per thumbnail pixel (`RENDER_BYTES`, `OVERLAY_BYTES`,
  `REGION_BYTES`), checked against `tracemalloc` at a limit just above the plan. More masks than
  outline colours: the label says the outlines were left out.
