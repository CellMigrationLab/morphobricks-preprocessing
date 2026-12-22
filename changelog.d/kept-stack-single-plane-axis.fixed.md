- A kept Z-stack with an axis of one plane that has no role (for example `ZYX` beside a one-channel
  `ZCYX`) is read, as a plane image with such an axis already was. The run stopped and said that the
  file may be damaged. A longer axis without a role is still refused, before any read.
