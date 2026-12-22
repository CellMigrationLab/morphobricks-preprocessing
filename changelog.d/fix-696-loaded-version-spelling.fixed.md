- Notebooks, cell 1: a loaded package whose `__version__` is the installed version spelled
  differently (`2.1.0-dev1` for `2.1.0.dev1`, or `2.1.1` for a cluster's `2.1.1+computecanada`)
  no longer asks for a restart that never helps; versions are compared as versions, and a local
  label the module does not state is ignored (#696).
