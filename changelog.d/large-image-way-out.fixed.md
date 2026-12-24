- A large image whose planes a run refuses for their memory (`plane_over_memory_limit`,
  `compression_not_bounded`) now has a way out that works: the message gives the exact
  `convert --store ome-zarr` command (in the notebook, the button), and says so when this computer
  has too little free memory. `convert` itself no longer advises converting.
- `convert` plans named-axis and OME-Zarr copies with the memory that reading a plane needs, without
  the histogram and image QC a run adds: a 6144 x 6144 16-bit TIFF compressed in one strip
  converts at the default limit (288 MiB planned, 187 MiB measured; before, 1.3 GiB planned and
  refused). Projections and runs are planned as before.
