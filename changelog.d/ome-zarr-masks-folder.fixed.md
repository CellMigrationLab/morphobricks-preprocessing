- OME-Zarr masks in the masks folder: `check` and `run` now say that they are not read from there and
  to save them as TIFF files or as label images inside the OME-Zarr images. Until now each chunk was
  counted as a file that matches no image ("120 files ... match no image").
