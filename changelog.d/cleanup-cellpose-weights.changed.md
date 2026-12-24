- Cellpose loads the checked weights file itself: the private copy made at each load (up to 1.2 GB
  read and written again) and the replacement of Cellpose's own download functions are gone. The
  weights must still have their pinned SHA-256, and a load is still refused when the file changed
  meanwhile or Cellpose loaded another one.
