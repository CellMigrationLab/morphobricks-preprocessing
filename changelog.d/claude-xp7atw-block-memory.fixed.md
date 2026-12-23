- A run that reads an OME-Zarr plane in blocks smaller than its chunks counts each chunk stored and
  decoded, so it stays within the memory limit (it could pass it by up to 1.22 times). It takes
  fewer chunks at a time, or refuses the plane, only at limits near twice one chunk; there the
  image QC of `float32` images can differ in the last digits (#721).
