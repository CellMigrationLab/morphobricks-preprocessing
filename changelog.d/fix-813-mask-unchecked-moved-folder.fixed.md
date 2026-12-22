- `A_MASK_UNCHECKED` now also says what to do when the masks folder was moved without the
  experiment: run preprocessing again with `--masks` naming the new folder, then the masks step.
  The message is built once (`mask_rules.unchecked_message`) for the resolver and for a single
  mask read, so MorphoObjects, MorphoRelate and MorphoEmbed show it too (#813).
