- An image refused because one plane does not fit the memory limit (`plane_over_memory_limit`) now
  gets a way out that works: the message gives the exact `convert --store ome-zarr` command with a
  sufficient `--memory-limit` (in the notebook, the setting and the button), and says so when this
  computer has too little free memory. `convert` no longer advises converting; it names the limit
  it needs. No limit, estimate or refusal changed.
