- **By default, a run reads small images one at a time, and larger ones two at a time** (#613).
  When the largest image to read has fewer than 4 million pixel values (all planes and channels),
  reading several at once was slower, by up to 44 % in our measurements. The default used to read
  as many as the processors allow. The results are the same for any number. To choose yourself,
  give a number (`--workers 4`) or a memory cap (`--max-ram`): these work as before.
