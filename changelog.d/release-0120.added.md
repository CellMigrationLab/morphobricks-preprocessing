- **Z-stacks can be kept as 3-D volumes.** `check` and `run` take `--keep-z-stacks` (Python:
  `RunMode(keep_z_stacks=True)`; also in the notebook) for TIFF, OME-TIFF and OME-Zarr. `RunInputs`
  then gives one plane by `z`, the whole volume and 3-D masks. Stacks and plane images can be in one
  run (warning `W_MIXED_PLANES_AND_VOLUMES`). `convert --project` still makes 2-D copies. There is no
  default: without a choice, `check` and `run` stop with `z_stacks_not_chosen` (before:
  `z_stack_not_supported`). No histogram, normalization or quality measure is computed for a volume,
  and a program that analyses only planes refuses the run
  ([Z-stacks: keep them or project them](docs/advanced/calibration-and-conversion.md#z-stacks-keep-them-or-project-them)).
- **New folders in an experiment.** Give the `describe` command that described the experiment again:
  it adds the wells, conditions or days that joined since and keeps every published answer.
  `--planned control/day2/A01` names folders before their images exist.
- **Experimental, for analysis during acquisition:** `workflow.register_field` registers one new
  image of a described experiment, with its masks if you name them (`masks=["Cells"]`), and
  `field_segment.FieldSegmenter` makes its masks with the recorded Cellpose settings.
- **Axis roles by hand in more places.** `check --axes`, `validate_dataset(axes=...)`,
  `describe --axes` and `FastStatements(axes=...)` take the roles as `run --axes` does;
  `convert --mask-axes TYPE=ROLES` states those of masks; `describe` takes `--missing-as-singleton`.
- **Numbered tissue cores (optional).** `convert-mask --to-cores NEW_ID` gives each separate piece of a
  tissue mask of at least 0.05 mm² (`--smallest-core-mm2`) its own number, in a new mask. Check the
  number of cores: large dirt gets a number too. Not tried on a real tissue microarray.
- **The mask step resumes** after an interruption or when masks were added or changed: only the images
  concerned are read again. The counts are kept in the hidden folder `.mask_scan`.
- **A new report page (`report.html`).** It starts with the experiment (images, channels, repeats,
  outlines per image) and what to solve before you compare, draws each mask on the channel it follows
  best, and says what was not checked. New checks: uneven light and fixed shadows, imaging settings
  that differ between conditions, outlines that match no channel, weak signal cut off at 0, the
  highest value of a 10-, 12- or 14-bit camera, the same image under two names, dark time points and
  films that grow or fade, copied slices and objects cut by the first or last slice of a Z-stack, and
  missing controls. Several limits are provisional. It is made faster, and leaves out pictures to
  stay within the 5 MB a notebook shows.
- `report_findings.json` holds the list of what to solve first as data;
  `RunInputs.report_findings()` reads it.
- **The limits of the report page are settings:** from which size an image stands out
  (`--image-fold-limit`, 2-fold by default) and 14 others, on the command line, in a settings file, in
  Python (`report_limits.ReportLimits`) and in the notebook. They change the report and its list,
  never a measured value.
- **New warnings:** `saturated_signal` (more than 5 % of an image channel's signal is at the highest
  value), `tissue_mostly_lost` (an H&E image with less than half the tissue of the others of its
  repeat), `different_z_steps` (Z steps that differ by more than 1 %), and
  `channel_order_differs_from_header` (the image headers name the listed channels in another order).
- **For programs that read a run in Python:**
  - `edge_distances`, `path_lengths` and `project_stack`: distances to the object's edge, shortest
    paths inside objects, and a Z projection for arrays with the arithmetic of `convert --project`;
  - `image_at_fault(error)`: whether an error is the image's fault or the computer's;
  - `process_memory` and `workers_within_memory`: the memory a process may use, containers and
    cluster jobs included, and how many images fit in it at once;
  - `pixel_shapes.pixel_shape` and `fov_calibration`: one rule for square pixels and one reader of
    pixel sizes; `missing_pixel_size_message`;
  - `RunInputs.fit_scaling` takes the scope `plane`, channels that only some images have and a choice
    of groups; `RunInputs.open(..., progress=...)` tells what is being checked;
    `RunInputs.check_consumer_file(package)` checks a run against the program's own declaration;
    `RunInputs.mask_read_memory` gives the memory a mask needs; `WindowMap.cancel()` stops a
    `map_windows`;
  - settings of a program: a setting can be `required` when a list `contains` a value, or
    `must_give`; `format = "parquet"` and `design = "paired"` can be declared as defaults;
    `EntryResult.defaults_text()` lists the defaults a run used; the names a program needs to refuse a
    setting are exported by the package; `entry_identity` is public;
  - `make_clean_run` also writes `binary` and `parent_labels` masks.
