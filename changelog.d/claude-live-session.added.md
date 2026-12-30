- `field_session.FieldSession` (experimental) registers the images of an experiment one after another
  while they are acquired. The runs and refusals are those of `register_field`; the description and
  each image are read once, so it is faster. The source of each mask is said at the start: your
  masks folder, or Cellpose. A field taken again under the same name is refused while the mask that
  Cellpose made of the earlier image is there (`mask_already_there`).
