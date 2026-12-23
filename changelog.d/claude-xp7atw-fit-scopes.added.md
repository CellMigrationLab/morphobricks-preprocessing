- `fit_scaling` fits the `plane` scope, channels that only some images have
  (`partial_channels="planes_with_channel"`) and only the `groups` asked for, and does not hash again
  images that `RunInputs.open` just checked (#615).
