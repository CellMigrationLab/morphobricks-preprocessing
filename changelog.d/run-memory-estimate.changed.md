- **More large images are read whole.** The memory a run plans for an image was about 2 to 4 times what
  it uses: it counted 32 bytes per pixel for the histogram of 8- and 16-bit images, which takes about 8
  (32-bit images: 73 to 84 counted, 28 to 33 used). A 6144 x 6144 16-bit image is now planned at
  MEASURED_NEW (before, MEASURED_OLD; measured, MEASURED_PEAK), so images refused or read in pieces at the default limit
  of 1 GiB may now be read whole, which is faster. Histograms do not change. For 32-bit integer
  and float images that were read in pieces, the last digits of some image quality values
  (`image_qc.csv`) change; 8- and 16-bit images keep every value.
- With automatic workers, more images may be read at once, as each is planned with less memory.
