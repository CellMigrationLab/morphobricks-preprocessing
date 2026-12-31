- `prepare_open_image(planes, masks, pixel_size, name, output)` saves the image open in a viewer, with
  its masks, as a run folder of one image that states no condition or repeat, and
  `prepare_folder(images, masks, answers, output, check)` checks a folder of images without writing
  anything, then makes its run folder. Both are for programs with a small window; what cannot be
  used is refused with a sentence to show (`workflow.NotPrepared`), and nothing is written over.
