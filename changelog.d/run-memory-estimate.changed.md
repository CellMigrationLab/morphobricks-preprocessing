- **More large images are read whole.** The memory planned for a run was about four times what an 8- or
  16-bit image uses, and about three times for a 32-bit one. It now follows measurements and stays above
  them: for a 6144 x 6144 16-bit image compressed in one piece, 0.64 GiB planned (before, 1.34) and
  0.36 GiB used. Images refused or read in pieces at the default limit of 1 GiB may now be read whole.
  Histograms do not change. **The last digits of some image quality values** (`image_qc.csv`) can
  change for 32-bit images that were read in pieces (at most 3e-10, relative, on a float image
  measured); 8- and 16-bit images keep every value.
- With automatic workers, more images may be read at once, as each is planned with less memory.
