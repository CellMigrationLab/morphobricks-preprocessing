- Tests: one small experiment as TIFF, as its `convert --store ome-zarr` copy and as OME-NGFF
  0.5 images with their label images inside gives the same image quality table, plane
  histograms, design table and mask counts, to the last digit
  (`tests/test_tiff_and_ome_zarr_same_run.py`: several channels, planes read in blocks, 32-bit
  float, RGB, a time series and a kept Z-stack, whose design table and mask counts are
  compared).
