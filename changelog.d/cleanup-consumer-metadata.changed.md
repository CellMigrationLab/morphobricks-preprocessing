- Finding the installed next program uses Python's own `importlib.metadata`. Manifests are still
  read as data, never by importing the program; conflicts, invalid files and stale snapshots are
  still refused. Discovery no longer examines other import finders, zip archives or `*.egg` folders
  of `sys.path`, or files reached under another name through a link.
