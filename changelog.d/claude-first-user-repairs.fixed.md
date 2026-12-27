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
