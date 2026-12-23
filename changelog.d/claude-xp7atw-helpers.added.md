- **For the other bricks:** `RunInputs.open(..., progress=...)` tells what an open is checking
  (#583); an entry setting can be `required` when a list setting `contains` a value (#616);
  `entry_setting_missing(..., writes=...)` names the brick's own command that writes a settings
  file (#636); `make_clean_run(mask_types={type: representation})` also writes `binary` and
  `parent_labels` masks (#601); and `missing_pixel_size_message(inputs, brick)` gives the one
  warning about images without a pixel size, with the commands that state it for these images
  only (#815). Nothing existing changes.
