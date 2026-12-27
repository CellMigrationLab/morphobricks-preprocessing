- **Run folders of 0.11 and earlier are refused: run preprocessing again** (the run manifest is now
  version 8). `morphobricks.toml` is kept. State the axes, masks, excluded images and changed settings
  again: they are not taken from the old run, and every image is computed again.
- **One damaged image no longer stops a run.** `check` and `run` leave it out and name it
  (`damaged_images_left_out`); the report, the manifest (`damaged_images`) and `RunResult.damaged`
  list it, and `run` ends with exit code 3. It is missing from the results, never counted as an image
  without objects, and tried again in the next run. An error of the computer, an image that changed
  during the run, and an experiment without one readable image still stop. `convert` still refuses a
  damaged image.
- **A new rule for H&E tissue masks, `he_tissue_v3`.** It finds the bare glass of each image and
  keeps everything darker, nuclei, red blood cells and pale stroma included, which the earlier rules
  left out in part. Do not compare tissue areas between the rules: make the masks of a study again,
  under a new mask ID. If you measure fibres between the nuclei, give your own region mask. The
  masks are written faster, and ordinary whole slides fit the default memory limit. What the rule
  cannot do, such as images without bare glass, is in [Masks](docs/advanced/masks.md).
- **H&E images are compared on their tissue, not on the bare glass** (`image_intensity_outlier`,
  `repeat_intensity_shift`), and are no longer named `saturated_image`. Do not compare these warnings
  with those of an earlier version.
- **Masks are checked by content.** A mask rewritten after the run, also with the same size and time,
  is refused with `RUN_FOLDER_STALE`, which first says to find out why the file changed. If the change
  was intended, run preprocessing again, then the masks step. Runs made with content verification off
  are not compared this way.
- **Links and mounted disks are followed.** A link that leads out of the experiment or masks folder
  is now a warning (`link_outside_folder`), and a mounted disk inside it is read like any other
  folder. Both are still refused where masks are written.
- **Settings files may leave out every setting that has a default**, in every program that reads its
  settings through this package. The default is used and recorded as such. A setting without a default
  and a `"<CHOOSE: ...>"` left in the file are still refused, and an unknown name too: the message
  lists the known names.
- By default, small images (fewer than 4 million values) are read one at a time, which was faster.
  Choose with `--workers` or `--max-ram`. The results are the same.
- **Less memory:** 1,000 three-channel 16-bit images took 0.9 GB instead of 6.8 GB; large TIFF and
  OME-Zarr planes are planned near what they use, so more are read whole. In `image_qc.csv` the last
  digits of some 32-bit images can change for that reason, and `otsu_separation` no longer depends on
  the number of processors (last digits, planes with more than 8,192 occupied bins).
- **Faster:** the channel check of plates, opening the run of a large experiment, the mask step with
  several mask types, and repeated work in the notebook. A run hashes each new image once less; an
  image that changes during the run is still refused before anything is published.
- `RunInputs.read_mask`, `read_objects`, `binary_to_instances`, `classes_to_binary` and
  `convert-mask` refuse, before reading, a mask that needs more memory than the limit you give.
  Without a limit nothing changes.
- A projection of images that have 3-D masks is no longer refused: the images are projected, and
  `projection_masks_3d` says that the masks were not.
- X and Y pixel sizes count as square when they differ by at most 0.1 % of the larger one (before: of
  their mean).
- `FolderRename` of a repeat names its condition by the old folder, also when the condition is renamed
  in the same call.
- Cellpose records (`segmentation_record.json`) are version 2 and name the masks' `purpose`. Records of
  0.11 are refused: existing masks can be used, but add new ones under a new mask type.
- PNG previews have the same pixels in other bytes.
- A package file edited by hand after installation is no longer noticed; editable installs and
  packages replaced while Python runs still are.
- Consumer discovery uses Python's own `importlib.metadata`; it no longer looks into zip archives or
  `*.egg` folders.
- Requires morphobricks-normalization 0.13. Python 3.11 to 3.14 is supported.
