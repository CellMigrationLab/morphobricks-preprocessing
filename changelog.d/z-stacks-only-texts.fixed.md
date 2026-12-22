- A run whose images are all Z-stacks says what it did in words that are true:
  - running it again no longer says that the histogram table "was changed or replaced": such a run
    never had one, and its Z-stacks are read again in every run;
  - the command line and the notebook say that intensity is not checked for Z-stacks, instead of
    "0 images checked: no intensity warnings";
  - after `describe --publish`, both answers for Z-stacks are printed as complete commands, neither
    chosen: `check` and `run` that keep the 3-D stacks, or `convert --project` with max, mean or
    sum for 2-D copies. The commands printed before had no answer, so they stopped;
  - when the images' dimensions are arranged differently, so that no `--axes` fits them all,
    `describe` prints no command: it names the arrangements and what to do. `check` and `run` with
    `--keep-z-stacks` no longer say there that the choice for Z-stacks "has not been chosen";
  - the channel identity line no longer points to a list that is not printed, and the notebook says
    that no channel could be checked, instead of "0 findings";
  - the notebook's Z-stack card says that few MorphoBricks tools take Z-stacks, and that the others
    refuse a run that holds them;
  - the notebook's run button says **Read the images** instead of **Compute histograms**.
  Runs with plane images only keep every text and every output.
