- `convert --store ome-zarr` copies images of 64-bit integers, which it refused for a limit that only
  OME-TIFF has (#450).
- A preview no longer calls an image flat when its values differ by less than a 32-bit float can hold;
  it shows them with contrast (#427).
- `reconcile`, and the description built from it, accept a condition folder and a repeat or
  technical-repeat folder below it renamed together, in any order of the statements (#403).
- The refusal of a whole-plane tissue mask over the memory limit says that nothing was read or written
  for that image, since masks of earlier images stay (#681).
