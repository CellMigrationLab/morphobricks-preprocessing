- **The report page compares each mask with its channels once.** The run's page and the mask
  step's page compared the same images. The numbers are now kept with the mask step's records, in
  the hidden folder `.mask_scan`, and used again while the image, its masks and the package
  versions are the same. Only for runs that check file contents (`verify_content`), and only
  where the system tells when a file last changed: not on Windows, nor for OME-Zarr images or
  label images, whose pages are written as before. The pages and every other result file are the
  same, byte for byte.
