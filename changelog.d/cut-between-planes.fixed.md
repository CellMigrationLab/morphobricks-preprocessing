- **A stack that lost its last planes is refused.** An OME-TIFF, or a TIFF without metadata, cut off
  exactly between two planes opened as a complete, shorter stack, and `run` measured it. `check` and
  `run` now stop with `unreadable_tiff`, name the file and say to copy it again. Stacks cut inside a
  page's header are refused there too, before any pixel is read, instead of when the lost page is
  read; a cut ImageJ stack could give wrong pixels for one plane. Complete files open as before;
  the check takes about 2 microseconds per plane.
