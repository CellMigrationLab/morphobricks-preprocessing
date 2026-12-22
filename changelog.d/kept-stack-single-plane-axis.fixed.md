- A kept Z-stack with an axis of one plane that has no role (for example `ZYX` beside a one-channel
  `ZCYX`) is read, as a plane image with such an axis already was. The run stopped and said that the
  file may be damaged. A longer axis without a role is still refused, before any read.
- For Z-stacks stored as OME-Zarr, `describe` no longer prints `convert --project` commands, which
  would stop: it says that making 2-D copies needs TIFF images. The notebook says so as soon as
  flat copies are chosen, instead of after the click.
