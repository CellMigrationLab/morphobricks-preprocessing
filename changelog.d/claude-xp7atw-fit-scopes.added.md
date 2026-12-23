- `fit_scaling` fits the `plane` scope, channels that only some images have
  (`partial_channels="planes_with_channel"`) and only the `groups` asked for. A caller that has just
  opened the run may leave out hashing its images again (`check_content=False`); by default they are
  hashed, as before (#615).
