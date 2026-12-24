- A large image refused by `run`, or warned about by `check`, for its memory
  (`plane_over_memory_limit`, `compression_not_bounded`) now has a way out that works: the message
  says in plain words what is wrong and gives the exact `convert --store ome-zarr` command (in the
  notebook, the button). It says so when this computer has too little free memory. `convert`
  itself no longer advises converting. Preprocessing reads the copy in pieces; a later program that
  needs a whole image at once still needs the memory for it.
- `convert` plans named-axis and OME-Zarr copies with the memory that reading a plane needs, without
  the histogram and image QC a run adds: a 6144 x 6144 16-bit TIFF compressed in one strip
  converts at the default limit (288 MiB planned, 187 MiB measured; before, 1.3 GiB planned and
  refused). Projections and runs are planned as before.
- After `convert`, the next commands for Z-stacks include the `run --keep-z-stacks` that keeps them.
