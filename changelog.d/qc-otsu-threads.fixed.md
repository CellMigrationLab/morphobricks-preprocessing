- `otsu_separation` in `image_qc.csv` no longer changes in its last digits with the number of
  processors: a 16-bit, 32-bit or float plane with more than 10,000 occupied histogram bins gave
  slightly different digits on computers, or in jobs, with other numbers of BLAS threads. Planes
  with at most 8,192 occupied bins (every 8-bit plane) keep their exact values; for the others
  the change is in the last digits (#596).
