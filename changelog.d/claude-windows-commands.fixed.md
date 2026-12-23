- On Windows, a file is no longer written through a symbolic link whose target does not exist.
  The copy of an unused draft, a segmentation mask, an entry record or a lock file could be
  created at the link's target, outside its folder; the name is now treated as taken, as on
  Linux and macOS.
