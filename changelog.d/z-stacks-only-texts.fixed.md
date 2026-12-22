- A run whose images are all Z-stacks says what it did in words that are true:
  - running it again no longer says that the histogram table "was changed or replaced": such a run
    never had one, and its Z-stacks are read again in every run;
  - the command line and the notebook say that intensity is not checked for Z-stacks, instead of
    "0 images checked: no intensity warnings";
  - after `describe --publish`, the printed `check` and `run` commands hold `--keep-z-stacks`, and a
    line says how to make 2-D copies instead. Without the choice they stopped;
  - the notebook's run button says **Read the images** instead of **Compute histograms**.
  Runs with plane images only keep every text and every output.
