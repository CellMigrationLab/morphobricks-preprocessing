- `declare-masks --masks` warns at once when a mask type is declared `binary` but its first mask holds
  several values, with the command that corrects it. `masks` still checks every mask.
- A misspelt mask type is said to be one: `declare-masks --masks` names the folders the masks folder holds.
  The example ID in the refusal is made from the type's own name, never the ID of another mask type.
- After `declare-masks`, the next commands name the images folder also before the first run, when the output
  folder is the default one beside it. Otherwise a line says that `EXPERIMENT` must be replaced first.
- `check`, `run` and `masks` (and their Python functions) say first that the experiment folder does not exist,
  instead of only that it has no description.
- Masks inside the images folder are answered with "move them out and give them with `--masks`", not with
  "move the images up". The folders are recognised by their names, or because they repeat the images' folders.
- An image with another number of channels than described is answered with what to do on the command line:
  export it again, or leave it out with the `--exclude` option, which is printed.
- `check` reports what the headers already show and `run` would stop on: an image with another number of
  channels, and an acquisition whose images are all damaged or excluded. It says that damaged pixels are only
  found when `run` reads them. The refusal of such an acquisition names its images and the way out.
- When the first image is damaged before `describe`, only that image is named. The channel names are then taken
  from the first image that can be read, so the good images are no longer said to contradict the list.
- `describe` warns when a name given with `--channels` is not among the channel names in the image headers, for
  example a typing error. Headers without names, or with numbers only, give no warning.
- `describe` lists its open questions under the command-line options that answer them; the notebook comes second.
- The guide says into which folder to go after `example --output example`, and what to change for that data. The
  guide and the report page say that the control is marked in the notebook or Python, not on the command line.
