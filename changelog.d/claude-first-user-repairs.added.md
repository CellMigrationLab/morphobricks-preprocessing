- `declare-masks --change-type` (`change_type=True` in Python) corrects a mask type that was declared
  with the wrong representation, for example `binary` for masks with one number per object. Without
  it such a declaration is still refused, and the refusal prints the command. The earlier run and
  mask check are not used until `run` and `masks` ran again.
