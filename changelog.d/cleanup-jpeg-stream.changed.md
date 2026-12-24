- A JPEG strip or tile is checked once decoded (8-bit, no larger than the TIFF header says) instead
  of by reading its markers before. A damaged one is still refused. A file made on purpose to hide
  a larger image in a tile is refused only after that image was decoded, so it can use more memory
  than planned.
