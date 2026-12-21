- **Z-stacks can be kept as 3-D volumes, by an explicit choice (Z-stack plan, step Z3; Spec
  ADR 0010 VZ32).**
  - *What you can now do.* Describe, calibrate, check and run Z-stacks (TIFF, OME-TIFF, OME-Zarr)
    with `--keep-z-stacks` on `check` and `run`, or `RunMode(keep_z_stacks=True)` in Python. The
    choice is recorded (`z_handling` `"kept"`) and a later run takes it over. Every plane is read
    once to check it. `RunInputs.open` serves the run: one plane by `z`, the whole volume, 3-D
    masks. Stacks and plane images can be in one run, also in one acquisition folder (Z is no
    longer compared within a unit, Spec ADR 0010 VC11); `check`, the run and its manifest give the
    warning `W_MIXED_PLANES_AND_VOLUMES`. `convert` without `--project` keeps the slices.
  - *What still stops.* Without a choice, `check` and `run` stop with `z_stacks_not_chosen`, which
    replaces `z_stack_not_supported`; there is no default, and `convert --project` still makes 2-D
    copies. The notebook offers only the projection. No histogram, normalization or QC metric is
    computed for a volume, and asking for one is refused (`VOLUME_STATISTICS_NOT_COMPUTED`). The
    report page has no section for volumes yet. A tool that analyses only planes refuses the run;
    today fiberfeatures declares that it takes volumes. A 2-D mask is not shared by the slices of
    a volume.
