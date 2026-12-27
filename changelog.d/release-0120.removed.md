- **H&E tissue rules `he_tissue_v1` and `he_tissue_v2`.** Masks made with them by 0.11 are still
  read, but new ones need a new mask ID. Lines of `mask_lineage.jsonl` written by 0.10 are refused,
  with how to make the mask again.
- The notebook pages `channels_step`, `masks_step` and `check_save_step`, which no notebook
  showed; `steps()` shows the seven steps as before.
- Python names: `RunManifest.intensity_defaulted`, `RunManifest.to_dict()` for a run older than
  version 8, `FileEntry.same_source`, `AxisMapping.plane_roles`, `DesignTable.missing_conditions`,
  `MountCheck.on_other_device`, `mask_rules.stale_check_message`,
  `mask_representation.predates_value_rule` and `written_by_older_version`,
  `physical_check.layout_groups` and `LayoutGroup`, `zarr_missing.check_missing_chunks` (use
  `chunk_warnings(image_chunks(...))`), `description_read.read_structure` (use
  `read_description_bytes`), `he_tissue_reuse.same_computation` (use `differences`),
  `run.phases.progress_text` and a few unused constants.
- Internal submodules: `consumer_files`, `consumer_finders`,
  `consumer_inventory`, `intensity_defaults`, `jpeg_stream`, `notebook_channels_rows`,
  `notebook_strict_draft`, `report_view`, `segmentation_cellpose_guard` and `strict_draft`.
- The warning `mounted_folder` for folders that are only read, and the removal of `.morphobricks-conversion.partial`, a work folder
  left by a conversion of an old release.
