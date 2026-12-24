- An OME-Zarr plane stored in many small chunks is planned at about the memory it uses (a 4096 x 4096
  16-bit plane in 256-pixel chunks: 52 MB instead of 169 MB). Planes that fit are therefore shown and
  read whole where they were shown reduced or refused. The values are the same (#693).
