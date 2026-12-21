- A whole experiment moved or copied together with its masks folder (to another disk, to
  Colab) keeps its mask checks again: a recorded check counts when the masks folder sits,
  relative to the experiment folder read now, where the recorded one sat relative to the
  recorded experiment, and the files' fingerprints match the recorded ones (owner, 21 December
  2026). v0.11.2's strict relocation trust (jf-B1) had left such masks `not yet checked`, so
  CellPatcher refused them with `A_MASK_UNCHECKED`. A masks folder given anywhere else still
  stays `not yet checked`, and changed files and links leading outside the folder are still
  refused (`mask_representation.trusted_folder`).
