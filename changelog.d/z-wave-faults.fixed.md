- `describe`, `check`, `run` and the notebook warn when the image headers name the listed channels
  in another order (`channel_order_differs_from_header`), and propose the header's order. Before,
  `--channels ACTIN,DNA` on images that name DNA, ACTIN was published as "agrees with the image
  headers". Other names than the header's stay allowed; the message now says whether the headers
  name the channels at all.
- `convert` keeps the channel name of an image with one channel and no channel axis, in the copy
  and in the record. Running such a conversion again into a folder made by an earlier version stops
  with `copy_differs`: give a new folder.
- `report.html` hides the whole of a private path that contains spaces, not only its first part.
- A link that leads to another file system is reported as a link only, not as a mount point too.
- The commands that `convert` prints are those the run takes for the copies: with
  `--missing-as-singleton` where it is needed, and none when no `--axes` fits. For copies that are
  still Z-stacks it leaves `check` and `run` to `describe`, which prints them with the choice to
  make (#836). `describe` accepts images that name the channel axis beside an axis without a name
  (for example `QCYX`), and prints their roles
  as `--axes=-CYX`, which the command line can read.
- A result folder of a tool that was made with another version of preprocessing is named as such,
  with what to do; the message no longer blames the installation (#841).
- Repeating an identical `describe ... --publish` succeeds and says that nothing changed. It ended
  with exit status 1, saying that the options "would change" the description. A real change is
  still refused.
- `run` says "Review the warnings above" only when it printed a warning.
