- A Z-stack whose pictures were left out because they did not fit the memory limit gets them when an
  interrupted run is started again with a higher limit. The staged check was kept without them. Only
  those Z-stacks are read again; one that has its pictures is still resumed at any limit.
- `check` compares a mask with its image also when you leave an axis of a single plane without a role
  (`--axes=-ZYX`), as `run` does. It passed a mask with too few planes, which `run` then refused.
- `check` warns of images that `run` refuses at its default memory limit of 1 GiB, such as a very
  large plane compressed in one piece, before it prints the `run` command. Only
  the headers of images of more than 16 MiB unpacked are read once more for this.
- The commands that `check`, `describe` and `convert` print keep a value that starts with a dash with
  its option (`--exclude=-dox/r1/a.tif`, for a condition folder named `-dox`). Pasted as printed
  before, the command was refused.
