- **Z-stacks on every route (real-volume rehearsal of step Z3).**
  - A folder made with `convert --project` that still holds a Z-stack (one excluded from the
    projection) is refused by `check` and `run` with a way out (`projected_copies_with_stacks`): a
    run records one treatment of depth. `check` passed and `run` stopped with a Python error.
  - `describe --publish` publishes a description of Z-stacks; it asked for a choice that only
    `check` and `run` take.
  - A lone file of a linked OME-TIFF set is refused as such, from its header
    (`linked_files_missing`), and no longer as a damaged file.
  - `check` compares each mask's time points and depth slices with its image, by the roles the
    headers suggest, and exits with 1 when they differ (`mask_planes_mismatch`). It passed such
    masks before, also for time-lapses, and `run` refused them. The advice names the axes the
    image needs (`TYX`, `ZYX` or `TZYX`). Masks of an image with unnamed axes are left to `run`.
  - `describe` takes `--missing-as-singleton`, so a folder of Z-stacks and plane images can be
    published from the command line; `describe_dataset` and `register_dataset` now use
    `missing_as_singleton` for fast-mode statements too.
  - `check` exits with 1 when a window or depth check finds an error, as `run` does.
- **More folders are accepted.** Z and T are left out when the images of one acquisition folder are
  compared, so these are no longer `R_UNIT_NOT_HOMOGENEOUS`: a stack next to a plane image, and an
  image with unnamed axes confirmed as time next to a single-plane image.
