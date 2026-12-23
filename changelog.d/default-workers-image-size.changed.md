- **By default, a run reads small images one at a time** (#613), because reading several at once was
  slower, by up to 44 % in our measurements. An image is small when it has fewer than 4 million
  pixel values (all planes and channels), and one larger image is enough to read several at once as
  before. The results are the same for any number. To choose yourself, give a number (`--workers 4`)
  or a memory cap (`--max-ram`): these work as before.
