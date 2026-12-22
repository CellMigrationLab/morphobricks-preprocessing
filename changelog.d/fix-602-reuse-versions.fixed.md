- The first run after an upgrade recomputes the histograms and image quality values of every
  image, and says why. Before, it kept the values computed by the earlier version and recorded
  them as the new version's. Later runs reuse them as before; the earlier results stay in place
  until the new ones are complete (#602).
- Notebook, *What will happen*: after an upgrade it says that every image will be read again, and
  which version computed the earlier results. When a package was upgraded while the notebook was
  running, it says to restart the kernel; until then the run records the version it really used.
