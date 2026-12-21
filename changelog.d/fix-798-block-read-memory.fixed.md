- **Reading a plane in blocks stays within the memory limit (#798).** A read that computes no
  histogram (a reduced preview, the read check of the coming Z-stacks) could peak at up to 2.7
  times its limit: the plan did not count the block held while the next is read, the decoded
  copies of a compressed strip or tile, nor the file's header. All are counted, and a decoded
  piece is let go before the next. The pixels are the same; the blocks are smaller. The smallest
  usable limit is now the true one (about 1 MB for `uint16` tiles of 256 x 256); below it the read
  is refused before any pixel, where it used to go over. A run's plans, its blocks and its
  results are unchanged.
