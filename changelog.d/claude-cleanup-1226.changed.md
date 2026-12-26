- PNG pictures (previews, inspection thumbnails) are compressed at zlib level 3, not 6: the same
  pixels, written faster, in files a few percent larger. Their bytes differ from earlier ones.
- A `mask_lineage.jsonl` line without `purpose` (an H&E tissue mask of preprocessing 0.10) is no
  longer read: it is refused by name, with how to rebuild the mask.
