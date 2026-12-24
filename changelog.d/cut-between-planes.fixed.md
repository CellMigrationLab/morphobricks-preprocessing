- **A stack that lost its last planes is refused.** An OME-TIFF, or a TIFF without metadata, cut off
  exactly between two planes opened as a complete, shorter stack, and `run` measured it. `check` and
  `run` now stop with `unreadable_tiff`, name the file and say to copy it again. Images cut inside a
  page's header or inside the pixels of the last page, single planes included, are refused there
  too, all at once and before any pixel is read; a cut ImageJ stack could give wrong pixels for one
  plane. Complete files open as before.
