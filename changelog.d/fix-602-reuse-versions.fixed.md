- The first run after an upgrade recomputes the histograms and image quality values of every
  image, and says why. Before, it kept the values computed by the earlier version and recorded
  them as the new version's. Later runs reuse them as before; the earlier results stay in place
  until the new ones are complete (#602).
