- An OME-Zarr plane stored in many small chunks is planned at about the memory it uses (a 4096 x 4096
  16-bit plane in 256-pixel chunks: 52 MB instead of 169 MB). Planes that fit are therefore shown and
  read whole where they were shown reduced or refused. The values are the same (#693).
- Reading a sharded OME-Zarr stack plane by plane (`iter_planes`, `iter_xyc_planes`) fetches only the
  chunks it decodes. With a recent zarr it also fetched those between them, up to 2.3 times the plan.
