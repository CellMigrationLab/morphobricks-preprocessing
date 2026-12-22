- The first run after an upgrade recomputes the histograms and image quality values of every
  image, and says why. Before, it kept the values computed by the earlier version and recorded
  them as the new version's. Later runs reuse them as before; the earlier results stay in place
  until the new ones are complete (#602).
- Before the run, the notebook (*What will happen*), `run` on the command line and
  `PreprocessingPlan.reread` say that every image will be read again, why, and roughly how long it
  takes. A version that is unknown (a copy that is not installed) is said in words. When a package was upgraded while the notebook was
  running, it says to restart the kernel; until then the run records the version it really used.
