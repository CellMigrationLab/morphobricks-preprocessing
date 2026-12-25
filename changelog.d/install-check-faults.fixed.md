- The command line prints one message, not a traceback, when a result file is open in another
  program (for example Excel), when a path is too long for Windows, and on Ctrl+C.
- In a container or cluster job, the disk cache no longer counts as used memory, so a run does
  not fall back to reading one image at a time.
