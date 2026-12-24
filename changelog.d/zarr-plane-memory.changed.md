- Reading a large OME-Zarr plane whole takes about the memory of a TIFF: its chunks are read into the result
  a few at a time, not all at once. The programs that read whole planes therefore accept OME-Zarr
  images of about the same size as TIFF images. The values are the same, bit for bit.
