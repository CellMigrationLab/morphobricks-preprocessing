- **Reading a TIFF plane in blocks stays within the memory limit (#798).** A read that computes no
  histogram (a reduced preview, the read check of the coming Z-stacks) could peak at up to 2.7
  times its limit: the plan did not count the block held while the next is read, the decoded
  copies of a compressed strip or tile, nor the file's header. All are counted, and a decoded
  piece is let go before the next. The pixels
  of every block are the same; the blocks are smaller. The smallest usable limit is now the true
  one and grows with the strips or tiles (`uint16`, deflate: about 1 MB for tiles of 256 x 256, 3 MB
  for 512 x 512, five times a decoded piece for large ones; about 70 MB for any LZMA file); below it
  the read is refused before any pixel, where it used to go over. A preview whose strips or tiles
  are too large for its 64 MiB budget is read one piece at a time and keeps its size. For display
  only, one with pieces of tens of MB, which was read whole, can now be shown with fewer
  pixels. A run's plans, its blocks and its results are unchanged.
