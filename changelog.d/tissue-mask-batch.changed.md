- **H&E tissue masks of many images are written faster (#468).** A batch lists the experiment and
  masks folders once, before its first image, instead of again for every image. After the
  last image, it checks once that every mask has its line in `mask_lineage.jsonl`. If two commands
  wrote the same mask ID at once and a line was lost, it fails, names the masks and says what to do.
  Pictures that another `tissue-mask` call adds for the same mask ID are kept. The masks, pictures
  and records are the same.
