- **H&E tissue masks of many images are written faster (#468).** A batch lists the experiment and
  masks folders once, before its first image, instead of again for every image. A file another
  program adds to these folders while the batch runs is noticed by the next call; the pictures that
  another `tissue-mask` call adds for the same mask ID are kept. The masks, pictures and records are
  the same.
