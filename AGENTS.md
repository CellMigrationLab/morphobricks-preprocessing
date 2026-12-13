# AGENTS.md — MorphoBricks preprocessing brick

Guidance for AI coding agents (and humans) working on
[CellMigrationLab/morphobricks-preprocessing](https://github.com/CellMigrationLab/morphobricks-preprocessing).
It summarises the agreed plan, the decisions taken so far, the programming style, and what
was learned while building the notebooks. Read it before changing anything.

The authoritative documents are in `docs/`. This file points to them and adds what they
do not say: how we work, why things are the way they are, and the traps we already hit.

| File | What it fixes |
|---|---|
| `docs/usage.md` | The entry guide (ADR 0016 D2): install, prepare, the first analysis (a tested block), settings, checks, troubleshooting |
| `docs/advanced/README.md` | Index of the advanced and developer pages |
| `docs/developer/plan.md` | Goals, processing passes, milestones, open questions and their decisions (§12) |
| `docs/advanced/contract.md` | Rules other bricks rely on: folders, axes, dtypes, binning, CSV schema, statistics, normalization, validation severities, manifest format. Changing it may need a new `schema_version` |
| `docs/developer/development.md` | Coding conventions |
| `docs/advanced/user_guide.md` | Biologist-facing guide: notebook, CLI, outputs, every message code |
| [morphobricks-normalization](https://github.com/CellMigrationLab/morphobricks-normalization) `docs/contract.md` | Pixel types, binning, group statistics and normalization parameters (§1.2) and the `plane_histograms.parquet` table (§6.2, schema version 6); this repo's contract §3–§7 only point there |

---

## 1. What the brick does

MorphoBricks is a modular microscopy pipeline. This repository is its **preprocessing
brick**.

- **Input:** one experiment folder of TIFF images and/or OME-Zarr images (OME-NGFF 0.4/0.5,
  `zarr` extra).
- **Output:** `plane_histograms.parquet` (schema version 6, Spec ADR 0008; written and read by
  the normalization brick): one row per XYC plane (an image at one Z and T), with one exact
  intensity histogram per channel (its non-zero bins and their counts in two list columns)
  named by canonical channel ID (an absent channel is null, never zero), plus
  `experiment_design.csv` (repeat groups, confirmation, controls) and `run_manifest.json`,
  all in an output folder outside the experiment.
- **Statistics code (from the normalization brick):** the per-plane histogram, the CSV
  reader and writer, pooling (`PooledHistogram`) and normalization parameters (`min_max`,
  `percentile_range`, `z_score`, `robust_z_score`) live in the required dependency
  `morphobricks_normalization` (pinned to its v0.11.0 release candidate, commit `81f6b6c`, until
  the tag v0.11.0 replaces it; before that v0.10.0; first pinned at v0.2.0, plan
  §12 questions 27 and 28). This brick runs them over
  the experiment. Later bricks such as patch extraction use them to normalise any group of
  planes without rereading pixels. Import them from `morphobricks_normalization`; the
  deprecated paths through this package were removed in v0.4.0.
- **Never:** modifies source images, writes inside the experiment folder, or applies a
  normalization itself.
- **Optional (`zarr` extra, plan §12 question 12):** OME-Zarr input. (Converting TIFF images
  to OME-Zarr in the output folder, `convert_tiffs`, was removed in v0.4.0.)
- **Large planes (plan §12 question 15):** planes over the memory limit are read in blocks,
  automatically and announced, with identical rows.
- **Out of scope:** spatial corrections (flat-field, BaSiC, CLAHE).

Pipeline:

1. **Pass 1 (preflight):** folder discovery, then TIFF header inspection without reading
   pixels, then a suggested axis mapping.
2. **The user confirms** the labels, the experiment design (repeat groups comparable) and
   the axis roles.
3. **Pass 2:** read one 2D plane at a time (in blocks when it is over the memory limit),
   compute exact extrema and the histogram, write the CSV and the manifest. Reruns only
   read new or changed files.

---

## 2. Repository map (one module per job)

```
src/morphobricks_preprocessing/
  discovery.py      folder walk, leaf folders, labels (condition / biological_repeat / technical_repeat),
                    position_id per image and the duplicate check; FOV_KEY, check_identity_text,
                    check_plane_index, check_identity_case (the shared identity rules, contract §16)
  links.py          LinkGuard: links followed only inside the folder walked (experiment, OME-Zarr
                    stores, masks folder); link_outside_folder, link_loop, linked_twice (#81);
                    mounted_folder (error), hard_linked_file (warning)
  mounts.py         MountCheck: mount points below a folder (/proc/self/mountinfo, st_dev)
  folder_rules.py   which of the experiment, masks, copies and output folders may hold which:
                    experiment_inside_masks, copies_inside_masks, masks_inside_experiment,
                    output_inside_masks (audit B1/I1, plan §12 question 70)
  check_record.py   check_headers.json: the headers a notebook check read, each with its
                    fingerprint, for a restore (read_check_record, write_check_record)
  earlier_work.py   an output folder's earlier work (earlier_work) and whether its run is
                    finished and current (run_mismatch); reads only
  metadata.py       TIFF header inspection (tifffile, no pixel reads), dtype/dimension/series checks,
                    OME channel names + significant bits, physical sizes (TiffMetadata.physical_sizes);
                    header consistency warnings (width/height, plane counts, pixel sizes);
                    header_axes and named_axes (the axes the metadata names, contract §16)
  tiff_axes.py      series_axes_from_metadata (re-exported by metadata): whether a TIFF series' axes come from its metadata
  tiff_colour.py    colour_header: a TIFF series' rgb_samples, photometric interpretation and
                    interleaved samples per pixel (the RGB header override, Spec RH1)
  rgb_override.py   the RGB header override declared and effective (pure): declares_override,
                    lifted/effectively_rgb (the effective type homogeneity compares),
                    override_uses (used / unused per image), header_overridden
  physical_sizes.py PhysicalSizes (pixel sizes, z-step, time step, a unit per axis, micrometers()
                    for comparing), re-exports length_units' space_unit/to_micrometers,
                    read_physical_sizes (OME / ImageJ TIFF metadata; also importable
                    ) and ngff_physical_sizes (OME-NGFF scale and axis units)
  tiff_size_values.py one size or unit as metadata write it; TIFF_OPEN_ERRORS and
                    METADATA_READ_ERRORS, the read failures that are an invalid calibration (A-m6)
  length_units.py   space_unit/to_micrometers, SPACE_UNITS (the shared unit rule, contract
                    §16): a conversion is always a positive finite length, else ValueError (#93)
  ngff_scale.py     read_scale: an OME-NGFF coordinateTransformations scale, checked; what
                    is wrong with a malformed one (PhysicalSizes.invalid, issue #94)
  dataset.py        dataset consistency from the folders: biological repeats per condition, balance
                    table, unbalanced_images, repeat_missing_conditions, CONSISTENCY_CODES (P2)
  type_names.py     type_name(value): a type's name in a message, short for a builtin, qualified
                    otherwise (numpy.bool); the one helper of the writers' type refusals (#470)
  design.py         the rows of experiment_design.csv (an output only since v0.5.1): DesignTable/
                    DesignRow (read-only), the run's reconcile_design and design_issues against
                    the folders, write_experiment_design (experiment_design_text: the checked
                    text, nothing written), parse_design_bytes (the strict parser
                    of a written file; nothing reads the file to prefill a draft); no reader for other bricks (SWEEP-PP)
  design_derive.py  derive_design/write_derived_design: experiment_design.csv from a published
                    description (Spec experiment-v1 11), written by design.write_experiment_design;
                    derived_design_bytes (checked, nothing written: publication, #400)
  design_values.py  the design file's header check (no column twice or unnamed, #83), booleans,
                    counts, dates and DesignFormatError (pure; re-exported by design.py)
  description_rules.py  the one table of the experiment-description rules (Stage 1, Spec
                    experiment-v1): codes, field tables, forbidden names, enumerations; compared
                    with the vendored text by tests/test_spec_rules_table.py
  description_report.py DescriptionIssue (code, table path, value), DescriptionReport
  description_read.py   the reference reader's bytes -> phases: decode (1), header (2), the
                    driver (read_structure: phases 1-3)
  description_structure.py phase 3: closed fields, forbidden names, exact types, ranges, enums
  description_identity.py phase 4: Label (check_identity_text), Token, reserved, NFC, single,
                    case-collision scopes; description_semantics.py phase 5: references,
                    RGB rules, display names, used_ids, one folder one ID, reference graph;
                    description_warnings.py the three warnings; description_walk.py members/units
                    (read_description_bytes in description_read.py runs phases 1-5 and warnings)
  description.py        the model (Description, Condition, Channel, Repeat, Member, Unit, Mask)
                    built from a reader-accepted document; description_from_bytes -> DescriptionError
                    (immutable all the way down: read-only tables, tuples; pickles via dicts, #489)
  description_write.py  the canonical writer (Spec experiment-v1 9.1) and section digests (9.3)
  channel_plan.py   Stage 3 (S3.3): each image's canonical channel IDs from its unit's confirmed
                    list (file_channel_ids), the declared IDs (the table header), the per-repeat
                    channel coverage full/partial/unavailable (channel_coverage, in the manifest)
  physical_check.py the physical R_* checks of a description against the folder and image headers
                    (units found/declared, homogeneity, header evidence, image type, mask types
                    declared); layout_groups (header-named layouts are batch-confirmable, Q3)
  description_reconcile.py reconcile(published, observed): units unchanged/new/removed by exact folder
                    labels, N35 reopening (confirmed_on kept), stated renames (FolderRename),
                    confirm_repeat; description_removal.py candidate (the draft), removal_questions
                    (one grouped question per condition) and reconfirmations; reconcile_observe.py
                    observe_folders (image counts of a folder walk)
  description_transition.py the R_* comparison of a candidate with the published file (4.4a, 4.6, 4.9),
                    Reconfirmation (the user's recorded acceptance of a changed ID)
  description_file.py   read_description(path): symlink refusal (R_FILE_SYMLINK), bytes -> Description
  run/description_file.py publish_description: lock, base SHA-256, strict re-read, transitions,
                    atomic write, append-only morphobricks.records.jsonl (Spec experiment-v1 4.6, 10);
                    refuses while morphobricks.draft.json exists (R_DRAFT_EXISTS, DraftExists, ay):
                    only run/draft_file.py publish_draft publishes a saved draft (publish_locked)
  records_file.py   pure checker of morphobricks.records.jsonl (Spec experiment-v1 4.6): check_records
                    (bytes -> records + E_RECORDS_* issues), encode_record, RECORD_KEYS; read_records
                    in run/description_file.py refuses with R_RECORDS_FILE_INVALID
  draft_ids.py         proposed IDs: the folder label or raw header name only when the reader would
                    accept it as written, else none (never repaired); draft.py the draft
                    (IdSlot proposed/confirmed, open questions, unit_rows with condition_id,
                    repeat_group, technical_repeat_id)
  image_type.py     image type (P4): FLUORESCENCE/RGB, review_image_type (suggestion from
                    TiffMetadata.rgb_samples and the confirmed roles, whether RGB is possible via the
                    brick's check_rgb), image_type_issues (rgb_not_possible)
  image_qc.py       per-plane image QC metrics (contract §19), measured from the histogram pass's
                    blocks (run/rows.py _measure taps the first pass, no extra read): PlaneQc,
                    ImageQc (with the reason each blank metric is blank), qc_memory (the QC term of
                    the memory estimate), histogram_metrics (Otsu, separation, entropy); image_qc_sums.py
                    (BlockSums: one cache-blocked sweep of shifted dot products), image_qc_moments.py
                    (Moments/CoMoments, combined across blocks), image_qc_table.py (image_qc.csv,
                    strict reader: refuses inconsistent status/metric/reason combinations),
                    image_qc_record.py (the manifest's image_qc entry)
  intensity.py      intensity checks (P5): check_intensities/check_table (the brick's image_summaries
                    and intensity_checks, IntensityReport), repeat_boxes and repeat_distributions for
                    the notebook's plots, intensity_text for the CLI
  channel_identity.py channel-identity check (contract §14.1): per unit and channel a
                    scale-free log signature from the same summaries, within-condition robust
                    reference, channel_unlike_others / possible_channel_swap /
                    ambiguous_channel_swap (warnings, never blocking; mutual pairs chosen by
                    strength, never by name, #395); channel_identity_model.py ChannelIdentitySettings (manifest key
                    channel_identity) and the results; channel_identity_text.py their words;
                    notebook_channel_identity.py its notebook view and plot
  validation.py     ValidationIssue (severity, code, message, paths, action), error()/warning() builders
  axes.py           AxisMapping (role per dimension), prefill, check_mapping, review_axes (one mapping
                    applied to every file, missing axes as singletons only when confirmed)
  axis_review.py    review_axes and check_mapping (moved from axes.py in PP-4)
  inventory.py      source_signature: a file's size and mtime, an OME-Zarr
                    folder's total size, newest mtime and inventory digest (issue #86; PP-12);
                    store_files (the files an OME-Zarr fingerprint covers)
  source_content.py verify_content: a source's content SHA-256 (TIFF bytes; OME-Zarr per-file
                    SHA-256s), with_content, content_changed (RunInputs of a strict run)
  content_memo.py   ContentMemo: one notebook press's content SHA-256s, reused only while the
                    file's identity (dev, inode, size, mtime_ns, ctime_ns) is unchanged (v0.9.1)
  manifest_versions.py manifest versions 1/2/3: a strict run writes 3, which rc4 refuses
  lab_links.py      LabLinks: the lab-tool links (Spec experiment-v1 9.3, PP-2), the fixed keys,
                    repeat_code_issues (confirmed, every described repeat once), the manifest's
                    lab_links entry; provenance only, in no digest or key; lab_links_file.py reads
                    the --lab-links file (read_lab_links)
  versions.py       package_versions (moved from manifest.py, which re-exports it)
  fingerprint.py    Fingerprint (size, mtime, inventory) and RowKey: when a file's rows are reused (D5);
                    confirm_axes/unchanged_confirmation (a confirmation of the files as they are)
  recorded_sizes.py RecordedSize: pixel sizes by role with unit and source (manifest v2):
                    header, stated or pixels (no value)
  calibration.py    stated calibration (PP-8, contract §9.3): CalibrationEntry/Calibration
                    (target `.`, folder or image; most specific applies), resolve_sizes,
                    review_calibration (calibration_target_not_found,
                    calibration_differs_from_header); calibration_io.py reads/writes
                    calibration.csv strictly; run/calibrate.py write_calibration (locked)
  pixel_size_checks.py the §11 pixel-size checks on resolved sizes (moved from metadata.py)
  image_consistency.py dtype_issues (mixed_dtypes) and arrangement_issues (missing_axes,
                    inconsistent_dimensions), moved from metadata.py; unit_consistency.py the same
                    checks per unit of a described run (#239): unit_checked (notebook folder
                    check, inside each unit) and declared_type_issues (the run, per image_type)
  narrow_ranges.py  NarrowRange (moved from manifest.py)
  sources.py        check_sources (moved from manifest.py in PP-4)
  manifest_fields.py a file entry's position_id (required in v2, the name's: A-m5) and roles,
                    checked as written and as read (pure)
  unrecorded.py     unrecorded_files: images and masks the run neither recorded nor excluded, by
                    preprocessing's discovery and pairing; RunInputs.open raises
                    UnrecordedFilesError for them (PP-8b, contract §9.1)
  run_inputs_text.py the texts RunInputs refuses a run with (moved from run_inputs.py in PP-12)
  open_checks.py    OPEN_PHASES, counted: the phases of opening a run told to a progress callback
                    (run_inputs.open_checked: RunInputs.open with checking=; #574) (pure)
  run_folder_errors.py the RUN_FOLDER_* family of Spec ADR 0007: one constructor per code
                    (run_folder_not_a_run, _version, _stale, _moved, _unrecorded, _busy, _layout,
                    _content_not_recorded: ahead of the ADR, owner 1 Dec 2026),
                    each a RunFolderError (a RunInputsError with code, paths, reason, reasons:
                    a stale image only touched is "touched", owner 1 Dec 2026) raised by
                    RunInputs.open; run_inputs_checks.py open's file checks (stale, moved,
                    conversion record version, the table: read_records; open's
                    verify_content: verifying); a run report of another version is
                    RUN_FOLDER_VERSION (ADR 0007 Q8)
  entry_errors.py   the ENTRY_* constructors of Spec ADR 0007 (Q11: here): EntryError (code,
                    message, fix, subjects; as_json), ENTRY_SETTING_MISSING/INVALID (Q13),
                    ENTRY_OUTPUT_PLACE/EXISTS/INCOMPLETE, ENTRY_IDENTITY_UNCERTAIN
  entry_declaration.py a brick's entry declaration (defaults.toml + entry_settings.json) and
                    SPEC_DEFAULTS, the Spec's closed list (keep_border_objects = false, Q12);
                    entry_settings.py resolve_settings (values and their sources from one ADR
                    0011 settings file, Q10), folder_values (no pixel), settings_template
  entry_record.py   morphobricks_entry.json: build_record, write_entry_record, check_entry_record,
                    EntryResult, reuse_or_refuse (RE10); entry_identity.py brick_identity (every
                    file of the brick hashed against RECORD, libraries by RECORD digest;
                    pip, setuptools and wheel left out: INSTALL_TOOLS, v0.10.1);
                    entry_publish.py default_output, check_output_place, staging_folder, publish
                    (renameat2 RENAME_NOREPLACE, or an exclusive mkdir)
  notebook_entry_card.py the card "Run on a validated folder" of every brick (ADR 0007 Q6)
  run_inputs_groups.py RunInputs.repeat_groups -> RepeatGroups (Spec ADR 0012 FP1): the one source
                    of a run's repeat groups (missing_repeat_group, repeat_group_conflict)
  scaling_fit.py    fit_scaling -> ScalingFit (ADR 0012 FP2): normalization's scope_groups and fit
                    per group, from the plane histograms or the images; by_repeat_name, by_fov,
                    record; bit-identical to MorphoFeature 863f62e (tests/test_scaling_fit.py)
  border_rule.py    border_labels and checked_labels (ADR 0012 FP9, moved from CellPatcher)
  fit_errors.py     FitError and the FIT_* constructors (ADR 0012 FP7)
  testing_spy.py    decoder_spy: every pixel-decoding route counted (ADR 0007 "0 reads");
                    testing_folder_states.py the folder states of row E2
  run_inputs_stopped.py stopped_run_refusal: the one reader of discovery_report.json for the
                    bricks; RunInputs.open raises RunStoppedError (RUN_FOLDER_STOPPED, the
                    stopped run's error issues as the report records them) or
                    RunReportUnreadableError (RUN_FOLDER_REPORT_UNREADABLE) for a folder
                    without a manifest (issue #322, contract §9.1)
  required_description.py every run needs a published morphobricks.toml (v0.5.1, ADR 0002
                    AR10): is_published, the A_DESCRIPTION_REQUIRED issue and its fix, shared by
                    the run, the mask step, the CLI and RunInputs
  mask_record.py    the manifest's masks entry with fingerprints and roles (manifest v2); the
                    fingerprint is the one bound to the mask's header (issue #160)
  mask_binding.py   masks bound to their fingerprints (issues #160, #165): changed_masks,
                    mask_contents/content_changed_masks (verify_content),
                    mask_changed_issue (mask_changed_during_run, mask_changed_during_scan),
                    scan_fingerprints/check_scanned and MaskChangedError (scan_masks);
                    refuse_unbound and MaskUnboundError (mask_header_unbound, issue #480)
  axis_check.py     the axis check (contract §2): header_axis_issue, axis_disagreements,
                    likely_axis_cause, check_header_axes, ConfirmedAxes (a confirmation covers
                    only its files as fingerprinted, plain_stack_not_confirmed); AXIS_ERROR_CODES, AXIS_CHECK_CODES
  preview.py        safe display (Stage 1, PR 13): read_plane(max_side) (reduced, read in blocks under a
                    64 MiB budget, 256 px thumbnail / 1024 px detail), channel_strip (only through
                    the confirmed AxisReview; no channel axis guessed), mask_thumbnail, PreviewCache;
                    preview_render.py display_panel (float32 after the reduction, percentile contrast
                    of the finite values; flat / no-finite / non-finite shown as such), stdlib PNG,
                    strip_png, mask_overlay_png (declared representation only),
                    colour_composite (an RGB image as one colour picture, display only)
  inspection_render.py the shared inspection thumbnails (Spec ADR 0015 I1c, contract §23):
                    "measured" / "display_only" 8-bit colour, undefined blocks magenta, boolean-region
                    overlays and class images in fixed palettes and order, preview_render.png_bytes,
                    Thumbnail.record(); inspection_reduce.py (re-exported there) the geometry (one
                    whole factor to at most 1024 px), area average (undefined="nan" opt-in) and class
                    majority, window by window (read_reduced, reduce_windows; never a whole plane)
                    or from an array (reduce_array, axes declared for 3-D)
  planes.py         plane-by-plane reader (iter_planes, read_plane, read_sample_plane), table rows as
                    XYC planes whose channels are read one at a time (iter_xyc_planes, XycPlane),
                    memory estimate (plane_binning.py Binning: the histogram and image QC terms),
                    check_planes (preflight memory / layout errors); planes over the limit read in
                    blocks of TIFF strips/tiles or zarr chunks (Plane.blocks, BlockReader), reduced
                    previews; plane_errors.py PlaneReadError, PlaneMemoryError
  tiff_pieces.py    the TIFF block reader: a rectangle of one plane from the strips/tiles it
                    intersects, each read once for all the contiguous samples asked; how a
                    series' pages are stored (_Blocking, _tiff_blocking), the pieces a box
                    intersects (_box_pieces, shared by a read and its plan, #356)
  jpeg_piece.py     decode_jpeg_piece: one JPEG strip or tile by imagecodecs' compiled libjpeg
                    decoder alone (jpeg_decode from imagecodecs 2026.11, jpeg8_decode before),
                    tifffile's arguments and reshape, never tifffile's decoder or an LJPEG
                    fallback (#356, F1); libjpeg_decoder (the gate's check)
  codec_bounds.py   TIFF_BOUNDED: the (compression, predictor) pairs whose read memory is measured,
                    the only ones the bounded readers decode (#356; LZW and JPEG in the measured
                    form, jpeg_unmeasured); ZARR_MEASURED (record only); check_tiff_codec refuses
                    others before any pixel (CompressionNotBoundedError)
  windows.py        read_window (issue #179): an exact window (y0, y1, x0, x1) of one plane, channels
                    chosen before decoding, only the TIFF strips/tiles or zarr chunks it touches
                    (tiff_pieces.py), each decoded once for the channels that share it (#294),
                    level 0 only; window_plan (memory estimate, pieces, reads; sized from the
                    pages and pieces the read decodes, #356); window_tiff.py the TIFF source of
                    a window read; window_source.py Bounds, _Source, WindowError,
                    WindowLayoutError (shared by both);
                    window_reader.py WindowReader (#304): many windows of one image through a
                    bounded, thread-safe block_cache.BlockCache of decoded pieces (opt-in),
                    RunInputs.window_reader -> RunWindowReader by channel IDs; it refuses at
                    open an OME-Zarr whose chunks leave no window within the limit (v0.10.1);
                    window_chunks.py check_window_chunks: check/run warn about such stores
                    (chunks_too_large_for_windows, e.g. one chunk per plane);
                    window_map.py map_plan / map_windows / iter_windows: a function over
                    windows in a bounded thread pool, results in window order, memory
                    planned and checked against a budget before any read (lazy-windows §5);
                    WindowBoundsError, WindowLevelError, WindowChannelError, WindowLayoutError,
                    WindowMemoryError; run_inputs_window.py RunInputs.read_window by channel IDs
                    and RunInputs.plane_shape (header only), and the z/t checks shared with
                    read_plane and read_mask; run_inputs_mask.py RunInputs.mask_types, read_mask,
                    read_mask_window, mask_window_plan (one recorded-mask check for all) and
                    read_objects (a resolved objects use, its recorded conversion applied by
                    masks.binary.label_binary; Spec ADR 0005) and objects_read_plan (its
                    peak memory from the header: stored plane, int32 result and
                    labelling_bytes; #316)
  segmentation_handoff.py images_to_segment (the run's own mask pairing), segmentation_input and
                    resolve_segmentation/SegmentationPlan (channels by canonical ID through
                    resolve_request), mask_path and write_mask (a checked, compressed int32 YX TIFF,
                    atomic, claimed exclusively, never over an existing mask unless asked) for a segmentation
                    notebook; numpy and tifffile only (contract §15.5); segmentation_record.py
                    SegmentationRecord/SegmentationBatch and the append-only history file
                    <masks>/<type>/segmentation_record.json (mask type checked like a discovered one)
  segmentation_cellpose.py the Cellpose glue (step 2; cellpose, torch and dinov3 imported only inside
                    functions, Cellpose 4.2.1.1 pinned, not a dependency): Settings, diameter_from_text,
                    eval_arguments (channel_axis=0), segment_image, run_batch (every image written, skipped
                    or failed in a SegmentationBatch, with each channel's role, cell or nuclear:
                    channel_roles_entry), Settings refuses normalize off (always Cellpose's own);
                    segmentation_cellpose_run.py open_run, channel_coverage, next_step_line (the
                    preview reuses preview_render's display_panel and outline), channel_layouts and
                    channel_by_number (a channel number only when every image has the same channel
                    IDs at the same C positions, translated once to the ID; #440);
                    segmentation_cellpose_model.py choose_model (a built-in name or an existing file,
                    before loading), load_model (the weights file and device verified after loading,
                    SHA-256 recorded, DINOv3 installed at a pinned commit on a cpdino model's first
                    load: ensure_dinov3); segmentation_cellpose_weights.py fetch_weights: the chosen
                    built-in model's file only, from a pinned Hugging Face revision, checked against
                    its pinned SHA-256 (a cached copy too), a failed download a refusal (owner,
                    #574: choosing the model and loading it is the consent; no tick);
                    segmentation_cellpose_eval.py eval_arguments, inference_parameters (what
                    model.eval is given and what the batch records);
                    notebook_cellpose.py CellposeWorkflow, ChannelPicker, CellStop: the widgets behind
                    notebooks/MorphoBricks_Cellpose.ipynb
                    notebook_stop.py CellStop (one line, no traceback), defined once: cells 2-8
                    import it; only cell 1 (the install) keeps its own copy
                    notebook_cellpose_form.py CellposeNotebook, StepForm: one form of widgets per
                    step (no Colab `# @param` fields: the same in Colab, JupyterLab and
                    LabConstrictor), built from notebook_style's helpers; its button calls the
                    CellposeWorkflow method a cell called, a refusal shown verbatim in a red card
                    notebook_cellpose_guard.py check_folders (cell 3's folders must be those
                    opened: RUN_CHANGED), take_over/retire (a new workflow disables the old
                    one's forms: REPLACED)
                    notebook_cellpose_app.py segmentation_app(run_folder, masks_folder, app=,
                    on_masks_written=): every step as one widget for any cell (the combined
                    notebook, #441), the same CellposeNotebook forms the Cellpose cells mount
                    notebook_preprocessing_cellpose.py segmentation_step(app): cell 4 of
                    notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb (#441), segmentation_app
                    on the Preprocessing app's finished run, displayed by itself (in a kernel) before the run
                    is opened once; cellpose_install.py installs Cellpose 4.2.1.1 only on the
                    user's tick (restart when numpy/opencv changed), pip's lines streamed;
                    notebook_cellpose_install.py what pip does now, then what it installed;
                    notebook_open_progress.py opening: the wait of opening a run (#574);
                    notebook_mask_register.py register_step(app, segmentation): cell 5, a
                    question per mask type (objects or binary, none chosen; objects registered),
                    then the app's own check, Masks answer, save, run and Describe the masks,
                    each step shown by notebook_register_progress.py RegisterWait (#574); shown
                    first (notebook_shown_first.py ShownFirst, shared with cell 4); one press when
                    nothing changed since cell 3's check (register_checks.py changes_since_check,
                    and the refusal helpers, v0.9.1)
                    notebook_cellpose_preview.py MaskResult, preview_figures: the example result as
                    ZeroCostDL4Mic draws it (cellpose.plot.show_segmentation), one result per mask
                    notebook_cellpose_channels.py ChannelPicker, MaskTarget: the output's masks (Both:
                    cells and nuclei, each its own batch and record, never paired; #440) and their
                    channels by ID; notebook_cellpose_fields.py the forms' fields (paths, model,
                    settings, the nuclei's own model and settings under Advanced)
  mask_conversion.py RunInputs.binary_to_instances / classes_to_binary (Spec ADR 0005 BM12, step
                    2b): new mask files from a checked mask, refused before any read or write
                    (check_class_image, collisions, idempotent retry); mask_lineage.py their
                    mask_lineage.jsonl lines, content_sha256 and the reader-consistent
                    publication with rollback (not atomic: a pending line is ignored);
                    cli_convert_mask.py the command convert-mask
  he_tissue_mask.py the opt-in H&E tissue mask (Spec ADR 0005 BM15; RunInputs.he_tissue_mask and
                    preview_he_tissue_mask through run_inputs_tissue.py's lazy mixin, the he-mask
                    extra): the FOV resolved from the run, every refusal before any read, BM15's
                    lineage line and own retry comparator; he_tissue_rule.py the fixed rules
                    he_tissue_v1 and he_tissue_v2 (the default: v1 on the plane rescaled to its
                    white, estimate_white; both provisional) as canonical records, computed from
                    their record; he_tissue_run_facts.py the run facts of its lineage line
                    (the RGB header override item, the recorded pixel size)
                    (SciPy clean-up, 8-connected, disks clipped by the border); code_identity.py
                    the verified code identity (RECORD digest, PEP 610); lineage_schema.py the
                    reader's dispatch by operation and the duplicate-key refusal;
                    cli_tissue_mask.py the command tissue-mask
  ignored_masks.py  ignored_masks.toml (v0.10.1, owner 4 Dec 2026): the mask types and OME-Zarr label
                    images the runs skip; strict reader (read_ignored, parse_ignored), canonical text,
                    the manifest's optional ignored_masks entry (recorded_ignored); written by
                    mask_declare.ignore_masks (declare-masks --ignore, under the lock); preflight
                    passes the list to find_masks(ignore=); unrecorded.py leaves them out
  mask_declare.py   declare_masks/with_declared_masks: declare mask types added after preprocessing in
                    the published description (#587), the representation stated (no default) and the
                    ID the folder name or given; published by publish_description (lock, base
                    SHA-256); a same retry is a no-op, a mask declared otherwise is refused;
                    cli_declare_masks.py the command declare-masks
  he_tissue_array.py he_tissue_mask_array: the same rule on a uint8 (Y, X, 3) array with no
                    run (K3; input refused before any computation, no lineage written; the
                    record carries the rule, its SHA-256 and the code identities); light,
                    the helper module imported only past the input checks
  mask_rules.py     Spec ADR 0005's one constructor per shared refusal: refuse_not_instances
                    (A_MASK_NOT_INSTANCES), refuse_binary_values (R_MASK_CONTRADICTS_REPRESENTATION)
                    called only by check_binary_values (binary = int/bool, {0, v}); pure.
                    mask_requests.py the resolver's mask uses (contract v3): MaskConversion,
                    mask_uses, objects_conflict (re-exported by run_inputs_request)
  _io.py            write_text_atomic (every file the brick writes) and free_space
  settings.py       the brick's settings (Spec ADR 0011, plan §12 question 89): default_settings,
                    load_settings, update_settings, save_settings, request_parameters (the five
                    names every brick shares), run_arguments (run_experiment's keyword arguments)
                    and cellpose_settings (the Cellpose Settings); every value checked by those
                    classes. defaults.toml (package data) is the one source of the defaults,
                    sections common (the run) and cellpose; tests/test_settings.py holds the
                    classes, the CLI defaults and the notebook widgets equal to it;
                    limit_sections, settings_text and write_settings (exactly the sections
                    held, an existing file refused unless overwrite) behind cli_settings.py,
                    the command settings (-o FILE, --from FILE, --section NAME, --overwrite)
  _brick_settings.py the Spec's settings module, vendored byte for byte (never edit: re-vendor with
                    the Spec's tools/vendor_settings.py); _brick_settings.PIN its commit and blob
                    (tests/test_brick_settings_pin.py)
  manifest.py       RunManifest / RunSettings, JSON read/write, SHA-256 of the CSV (FileEntry and its
                    manifest data moved to manifest_files.py, re-exported here),
                    check_sources (images against a run, for other bricks, contract §16)
  run/              the run (a package since PP-3; `morphobricks_preprocessing.run` re-exports
                    its public names): preflight.py (Preflight, preflight, sample_planes),
                    pipeline.py (run_experiment, incremental), state.py (RunOptions, RunState),
                    outputs.py (write_generation: the tables and the manifest; replaced_files), steps.py (header checks,
                    rows, outcome), modes.py (restart/full, RunMode with verify_content), recorded.py (inputs reused from
                    the earlier run, InputChange), lock.py (the output folder's O_EXCL lock,
                    remove_stale_lock), output_guard.py (the output folder against the
                    masks folder, given or recorded, before anything is written; for
                    calibrate also against the experiment, output_inside_experiment, #486),
                    check_step.py (write_check_report), mask_step.py
                    (the masks step shared by CLI `masks` and the notebook: prepare_mask_step,
                    describe_masks, recorded_masks; PP-10d), result.py (RunResult),
                    entries.py (manifest entries, new/changed/unchanged by RowKey),
                    reuse.py (which earlier rows are reused), rows.py (a file's rows and their
                    pixel checks), publish.py (write_report), generation.py (the outputs
                    as one generation: .publish, the manifest's replacement as the commit,
                    finish_publication, published_path/read_stable for readers; PP-12),
                    staging.py (each file's rows staged in .staging), resume.py (resume or
                    read each file between fingerprints, source_changed_during_run; files read
                    in worker threads, one per worker, the calling thread staging), workers.py
                    (RunMode(workers=, max_ram=): plan_workers, image_memory, image_over_max_ram;
                    #107; the default and its serial reason, default_cap_read_serially,
                    decision 36), execution.py (run_execution.json, the non-scientific execution
                    record beside the manifest, decision 51), arguments.py (run_experiment's
                    argument checks)
  report.py         plain-language summaries shared by CLI and notebook, group statistics tables
  mask_text.py      the masks' texts (mask_summary, mask_report_summary) and the notebook's
                    tables of the mask step (mask_type_rows, mask_relationship_rows,
                    mask_hierarchy_lines, with the mask_hierarchy_cycle warning, #105);
                    moved from report.py in PP-10d
  discovery_report.py the run report (discovery_report.json and .txt, design v0.4 §4): status,
                    manifest SHA-256, what was found, reused, recomputed and replaced
  describe_ids.py   describe --id FOLDER=ID (v0.10.1): apply_ids through Draft.confirm_id (the
                    notebook's rules), refusals naming the option; describe_questions.py the
                    draft's open questions and which options answer them (moved from cli_describe)
  workflow.py       the dataset workflow from Python (plan §12 Q96; docs/advanced/python.md): every public name
                    of it; the step functions are also exported from the package root. The
                    modules behind it are shared with the CLI, never a second implementation:
                    dataset_scan.py scan_dataset (draft, or the published file reconciled);
                    dataset_describe.py describe_dataset/register_dataset, FastStatements,
                    describe_fast (also CLI describe); dataset_strict.py the strict answers
                    through the notebook's folder check and check_candidate, published by
                    publish_description in one hold of the lock (no draft file);
                    dataset_check.py validate_dataset (CLI check; described_preflight);
                    dataset_run.py resolve_axes (also CLI run), plan_preprocessing,
                    preprocess_dataset (run_experiment); run_request.py
                    resolve_run_request (the run's settings on every route: given, else
                    recorded, else default; workers Auto); dataset_masks.py register_masks (CLI
                    declare-masks), validate_masks/check_mask_step (CLI masks, notebook mask
                    step); dataset_mask_convert.py convert_masks (CLI convert-mask, notebook
                    card); dataset_tissue.py generate_tissue_masks (CLI tissue-mask, notebook
                    H&E card); dataset_segment.py segment_dataset (the Cellpose notebook's
                    batch). One core, thin interfaces: CLI `run` prints plan_preprocessing and
                    runs preprocess_dataset; the rules live in the core (image_type.
                    run_image_type, dataset_check.taken_over on run.recorded.resolve_inputs,
                    run.recorded.settings_over_recorded, published_answers.reopen and
                    stale_confirmations, description_candidate save gates); never re-implement
                    one in a cli_* or notebook_* module
  tissue_masks_folder.py create_masks_folder: tissue-mask on a run without a masks folder creates
                    <experiment>_masks (or --masks) and records it by running preprocessing again
  cli.py, __main__  `morphobricks-preprocessing check|run|masks|calibrate|describe|convert|settings` (also `python -m morphobricks_preprocessing`);
                    cli_run.py holds `run`'s options and output; cli_calibrate.py `calibrate`;
                    cli_convert.py `convert`; log_target.py where `--log` may write (#99),
                    by write_target.py's write_target_refusal (the shared rule other bricks
                    call for files their users name; contract §8)
  masks/           masks (Q32; a package since PP-5: model, files, header, layout, read,
                    checks, labels, window): find_masks pairs every image with its masks (masks folder with one
                    folder per type mirroring the experiment, or <image>_<type>.tif in the
                    experiment's folders, mixed; OME-Zarr label images), header-only
                    checks (2D, image YX, integer/bool), MaskInventory (to_manifest), read_mask,
                    read_mask_file (a mask by its path), check_labels (int32 labels, contract §16),
                    window.py read_mask_window/mask_window_plan (an exact window of one mask
                    plane in its stored integer type, through windows.py's block reading);
                    binary.py label_binary (the one labeller: 8-connected, CONNECTIVITY,
                    STRUCTURE) and labelling_bytes (its working-memory bound), objects.py
                    check_object_set (in-memory object sets) and ObjectsReadPlan
  mask_checks.py    mask checks with the confirmed roles: mask_size_issues (Y/X by role),
                    mask_issues (a run's mask issues; images with axis errors skipped)
  mask_review.py    what the notebook shows about the masks: mask_type_rows, and
                    mask_axes_questions (the types whose axes must be stated, with the
                    statements mask_roles accepts)
  mask_scan.py      the optional mask step (Q32): piece_counts (from mask_pieces), pair_counts,
                    scan_masks -> MaskReport (kinds, relations, direct-parent hierarchy, evidence;
                    each image's masks fingerprinted before and after they are read, #165),
                    write_mask_report (mask_relationships.json); DEFAULT_THRESHOLDS,
                    mask_thresholds (checked changes)
  mask_pairs.py     pair_counts' pure helpers: best_parents (a tie between parents gives no
                    parent, ambiguous_parent; Q74), one_to_one_matches, match_counts and
                    PIECE_STRUCTURE (masks.binary.STRUCTURE, 8-connected, imported)
  mask_pieces.py    piece_counts (#69): each row cut into runs of one label, runs of one
                    label in neighbouring rows joined (scipy.sparse.csgraph); above
                    RUNS_PER_PIXEL_LIMIT (0.25, pixel-scale masks) the former route (sort,
                    then ndimage.label per label in its box). Same counts either way
  copy_axes.py      convert (PP-11, contract §17): the axes, shape, pixel sizes (by role; a
                    relabelled axis gets an unknown scale; equal X and Y kept through a Y/X
                    swap, question 59) and OME metadata of a named-axis copy
  projection.py     Z projections (issue #176), pure: Projection (max/mean/sum, optional slice range),
                    projection_dtype (output type and exactness bound from input type, method and
                    slice count; refused rather than wrapped), PlaneAccumulator (running plane,
                    z ascending)
  projection_layout.py projected_layout: a converted copy's layout without Z, the dropped Z size
  projection_plan.py plan_projection: every refusal before a write, PlannedCopy per image;
                    projection_issues.py its messages; projection_masks.py the 3-D mask scan
  planned_copy.py   PlannedCopy (moved from conversion_plan.py)
  projection_record.py ProjectionEntry: a projected copy's provenance in the conversion record
                    (version 4), read strictly against the dtype table (pure)
  ome_tiff_copy.py  write_projected_copy (a Z projection, page by page); write_named_copy: one image as uncompressed OME-TIFF, planes from iter_planes
                    under the confirmed roles, blocks written in place (BigTIFF when large)
  conversion_record.py the copy tree's .morphobricks-conversion.json (version 4 only: fingerprints,
                    copy SHA-256, roles, sizes, channel names, bits), review_conversion (the
                    run's conversion_source_changed warning and copy_changed_after_conversion
                    error, PP-12), changed_copies
  content_hash.py   content_sha256: a copy's SHA-256 (file, or OME-Zarr folder without labels)
  conversion_check.py conversion_problem: RunInputs.open's check of a copy tree (record SHA-256,
                    version, each recorded copy's SHA-256, read once at open)
  conversion.py     convert_experiment: the copy tree under its lock, record last;
                    conversion_issues.py its messages (pure)
  conversion_plan.py plan_conversion: headers checked with the confirmed roles, each bound to
                    its image's fingerprint (source_changed_during_check), planes checked
                    against the memory limit first, PlannedCopy per image;
                    copy_folder_issues (the folder rule) and preview_conversion (the plan,
                    with the conversion's store and projection, #488; space needed and
                    free, for the notebook card; writes nothing, PP-11b)
  conversion_reuse.py compare: unchanged copies reused, anything else there refused; links_below:
                    links and mount points in the copy tree (is_link, MountCheck), refused (#447);
                    a folder it cannot read is refused too (copy_folder_unreadable, #467)
  conversion_write.py write_all: copies written in the conversion's own work folder
                    (.mbconv, short for Windows paths; a leftover under its name before
                    #482, .morphobricks-conversion.partial, is recovered the same way;
                    owner file first; a killed one's is
                    removed only with a well-formed owner file, nothing else but files/, and
                    a holder not known to run (run.lock.holder_running: POSIX, this
                    computer only; the lock is the real guard); its own only
                    while the owner file holds its token; an empty one, or one holding only
                    an empty or cut-short owner file, is removed by rmdir; both before the
                    space check, remove_leftover, #448, #482; a removal refused is
                    conversion_work_folder_not_removed, #488),
                    moved into place
                    together (any failure removes what it wrote); nothing else is removed;
                    each write and move checks its way again for links (_Route, #467)
  zarr_input.py     OME-Zarr input: open_ngff (OME-NGFF 0.4/0.5 metadata -> level-0 array, axis
                    letters and physical sizes from the scale and axis units),
                    ngff_label_names/open_ngff_labels (label images, for later bricks),
                    zarr 2/3 helpers, canonical_dtype; needs the `zarr` extra
  notebook_style.py notebook look and feel: cards, status cards, tiles, tables, ConfirmToggle, Browse dialogs
  notebook_restore.py the restore of an output folder's earlier work when it is set (owner,
                    25 November 2026): the recorded check, the answers, a finished run; the
                    message and Start fresh
  notebook_axes.py  the notebook's axis-check card and the marks under the role dropdowns
  notebook_masks.py step 1's masks folder, Masks card and mask-axis statements (PP-10c)
  notebook_mask_conversion.py the optional Convert a mask card under Describe the masks (Spec
                    ADR 0005 BM12: the conversion helpers, one click per mask)
  notebook_tissue_mask.py the optional Make an H&E tissue mask card beside it (Spec ADR 0005
                    BM15: choose, preview in memory, write on the click)
  notebook_mask_step.py step 3's Describe the masks card: the masks step after a run that
                    recorded masks (PP-10d); it names the masks by their IDs from Your masks
  notebook_masks_screen.py the Your masks screen (MasksCard, self-contained) and
                    notebook_mask_question.py one mask type's question (objects or regions, no
                    default; mask ID = folder name when valid; optional made-from channels);
                    mask_answers.py (pure) the mask answers of the draft; mask_evidence.py the
                    evidence beside the question (images with the mask, dtype, values in one
                    image, the mask on that image)
  notebook_described.py the described run (every PreprocessingNotebook; there is no
                    undescribed notebook since v0.5.1): the overrides that retire the labels toggle, the design card's
                    comparable questions and CSV writes, the IDs toggle and the Image type card,
                    and reopen from the published file
  notebook_check_save.py the Check and save screen (sentences, one "same way?" per replicate,
                    Yes, remove, the save click, the folded reopen); notebook_replicates.py its
                    replicate boxes (rebuilt only when what they show changed);
                    notebook_check_view.py its HTML; description_review.py (pure) the
                    sentences and the CSV row diff;
                    description_candidate.py the checks on the exact bytes; description_reopen.py
                    the published file against the folders; published_answers.py (pure) the
                    published file as draft answers, retired IDs, reopened replicates
  notebook_convert.py step 2's Make named-axis copies card under the axis check (PP-11b):
                    preview_conversion, then convert_experiment under the copy folder's lock,
                    then Check the copies in step 1 (same output folder)
  notebook_ui.py    PreprocessingNotebook: the four notebook steps (needs the `notebook` extra);
                    folder_step/axis_step take title, purpose, intro and show_next (and
                    show_output and show_design for step 1) so other bricks can embed them
                    (plan §12 Q26, Q31). Since PP-9 it holds the page methods, __init__ and
                    the shared helpers; the step methods live on mixin classes in the modules
                    below, and it re-exports every public name it had (`__all__`)
  notebook_steps.py         steps(): the shipped notebook's 12 steps, one at a time (PR 17a; pure
                            composition of the cards below); notebook_stepper.py the strip, Back/Next,
                            the overview, the compact page (one screen per step: the cards scroll in
                            their own box) and about()/field_rows(); notebook_step_states.py each
                            step's done/one-line state
  notebook_compact.py       the Images and Run steps arranged for one screen: one Folders card, the
                            collapsed panels, and Compare groups (the former statistics page) in the
                            run step (redesign of 10 November 2026)
  notebook_progress.py      Wait: one line per wait (done of total, item, elapsed, time left once
                            measurable); progress_html, time_left (pure parts)
  notebook_viewer.py        ImageViewer: the one image viewer of the shipped notebook (narrowing
                            dropdowns from image_tree.py, t and z sliders, every channel of one
                            plane, at most 6); image_view.py read_view, the one reader behind it;
                            notebook_viewers.py which roles each step reads an image with
  notebook_scan_axes.py     the quick scan's "Axes of this image": roles proposed from the header,
                            changed right there, the proposal the Axes step starts from
  notebook_zarr_copy.py     the first screen's "Also save a copy as OME-Zarr" and the Axes step's
                            card that writes it once the roles are confirmed; ome_zarr_copy.py
                            the writers (OME-NGFF 0.4, written directly, chunks of at most
                            1 x 1024 x 1024 since v0.10.1) and the copy's name
  notebook_projection.py    the Axes step's card for Z-stacks: choose the projection, write the
                            projected copies into the output folder (convert_experiment), open
                            them as the experiment; the greyed 3-D option
  report_view.py            report_html: the check's or run's report as headings and tables (pure)
  notebook_quick_scan.py    the first step's quick scan: the folder walk only, one random image for
                            looking only, then the explicit click that reads every header
  axis_example.py           which planes the axes step's example shows (pure): one tile per channel,
                            a few time points or slices; notebook_plots.example_png draws them
  pixel_size_summary.py     the pixel size in one line, which images differ and where (pure)
  notebook_names.py         the names card's rows (conditions on step 4, replicates on step 5)
  notebook_axes_quick.py    the stepper's one-click Confirm these axes (Q3, PR 17b)
  notebook_row_fold.py      reopen: unchanged, answered rows fold; new or changed rows orange
  notebook_channels_rows.py the tag grid's folder rows: pictures (colour for RGB), Enlarge
  notebook_channels_matrix.py fast mode of Tag channels (default on, owner 16 Nov 2026): "Every
                            imaging unit has the same channels in the same order"; headers naming
                            every channel trusted, one row of tags fills the other units, cells
                            tuned per unit (edited), contradictions refused and tagged on their
                            own; channel_matrix.py (pure) its rules (trusted, layout_groups,
                            matrix_rows, set_template, fill)
  notebook_channels_override.py the per-unit override of a unit the repeat rows list: an editor
                            that starts from the row's tags, shows each header name and
                            highlights the C indices where it disagrees; nothing is saved or
                            counted until Confirm (repeat_tags.Override, override_holds: the
                            confirmation holds while the unit's tags and own header names are
                            unchanged; one-click Confirm the same tags / Confirm all N like it for
                            listed units with a confirmed unit's headers; a refusal keeps the
                            aliases of its time)
  notebook_channels_memory.py the rows' memory of the draft's tag review (ReviewMemory: restore,
                            adopt, persist; Refusal); memory remembers the review it last took or
                            wrote (seen) and takes the draft's again when it holds another (sync,
                            review as), so stale memory never writes over a saved refusal
  repeat_review.py          the refusals and confirmations kept in the draft file (pure: Override,
                            RefusedUnit, TagReview; draft_format's optional tag_review, restored
                            on opening by RepeatRows.restore before headers are trusted)
  strict_draft.py           fast mode unticked (pure): StrictShadow, the strict page's draft kept
                            beside the draft; every user save applies the same change to both
                            (channel_answers.tagged, patched), no-click tags the draft only;
                            notebook_strict_draft.py routes every save of the notebook through it
  notebook_rgb_override.py  the Image type card's RGB header override offer (Spec RH1): shown
                            only for three interleaved samples under a header not saying colour,
                            never pre-ticked; channel_answers.with_override records it
  notebook_channel_moves.py the Channels step's questions about saved channels at new positions
                            (#258) and saved header names lost (#281); channel_moves.py (pure)
                            lists them (channel_moves, name_changes) and turns the user's click
                            into the 4.6 re-confirmations (move_confirmations)
  notebook_folder_previews.py Images found: a header picture per folder (header_preview.py,
                            display only, Y/X named, capped reads); notebook_thumb_tile.py the
                            shared thumbnail with its 1:1 crop (preview_crop.py, pure) and Enlarge
  notebook_folder.py        step 1: folder, check, issues, labels (_FolderStep)
  notebook_design.py        step 1: the experiment design card (_DesignCard)
  notebook_axis_step.py     step 2: role dropdowns, axis check, missing-axes card (_AxisStep)
  notebook_axis_preview.py  step 2: preview, confirmation, image type (_AxisPreview)
  notebook_run.py           step 3: settings (with the workers, RunMode: Auto under half the
                            available memory, run.workers.available_memory; 1 with a note while
                            untouched when that cap cannot hold the largest image, D4b), what
                            will happen, the run (_RunStep)
  notebook_run_settings.py  step 3: Load / Save settings (one settings file, the shared run
                            request resolver, run_request.py) (_RunSettingsFile)
  notebook_results.py       step 4: pooled statistics per group and channel (_ResultsStep)
  notebook_plots.py         the PNG plots and IntensityPanel (the intensity checks card)
  notebook_intensity_findings.py  HTML of the intensity card: issue tables, what to do, the plain Notes
                            (normalization's info notes; fewer than 4 biological repeats)
  run_labels.py             RunLabels: channel and replicate IDs of a described run's plots, from the
                    published description when it is the file the manifest recorded (else C<n>, folder labels)
  notebook_render.py        HTML helpers: issues, balance, labels, role effect, captions, tiles
  notebook_options.py       the steps' choices and fixed settings (ROLE_OPTIONS, ...); the widgets'
                            starting values read from defaults.toml (RUN_DEFAULTS, CELLPOSE_DEFAULTS)
  notebook_values.py        display_range (pure: no widgets, no files)
notebooks/MorphoBricks_Preprocessing.ipynb   thin notebook: every code cell calls notebook_ui only
notebooks/notebook_latest_versions.yaml      the notebook's latest version, for LabConstrictor's version check
tests/              pytest with simulated TIFFs (tests/tiff_tree.py, tests/simulation.py); the
                    histogram science goldens (tests/histogram_goldens.py, tests/data);
                    described test runs of a tree (tests/described_tree.py)
experiments/binning_study/      the study behind the binning decisions (not part of the package)
```

Moved to [morphobricks-normalization](https://github.com/CellMigrationLab/morphobricks-normalization) (P1), imported from
`morphobricks_normalization.<module>` by the code here:

```
  dtypes.py         supported dtypes, default and allowed bin counts
  histogram.py      per-plane histogram (PlaneHistogram, compute_plane_histogram, and
                    compute_block_histogram: two passes over blocks, identical result), memory estimate
  records.py        PlaneRecord (one CSV row: an XYC plane, one histogram per channel),
                    make_plane_id, group_records
  parquet_io.py     write/read plane_histograms.parquet (atomic write, content digest)
  pooling.py        PooledHistogram: pooled counts, never mean-of-means
  normalization.py  NormalizationParameters (offset, scale) and the four methods
```

Their tests (`test_histogram.py`, `test_csv_io.py`, `test_pooling.py`,
`test_normalization.py`) moved with them. The deprecated names here were removed in v0.4.0.

The notebook and the CLI contain **no processing logic**. They call the same public
functions the tests use.

---

## 3. How we work

1. **Read first.** Before coding a milestone, read `docs/developer/plan.md`, `docs/advanced/contract.md`,
   `docs/developer/development.md` and the modules you will touch.
2. **Ask before deciding.** Open questions in plan §12, and any choice that is genuinely
   the user's (product behaviour, UX, file formats), are asked *before* coding. Offer 2–4
   options with a recommended one first and explain the trade-off in one line each.
3. **Record every decision in the docs** using the established pattern in plan §12:
   `*Decided (October 2026): ...*`. Also update the affected rules in `contract.md`
   (tables in §1, §2, §8, §9) and the milestone status in plan §10.
4. **Local review first (user request, October 2026).** Keep new changes local for the
   user to review. Do not commit, push or open a PR until the user requests it. Once
   requested, use **one milestone or feedback round per branch and PR**, against `main`.
   PR description:
   *Summary* (by module), *Decisions*, *Notes for review* (limitations, what was not
   verified), *Tests* (exact counts, e.g. "455 passed, 2 skipped").
5. **Done means:** `python tools/check.py` passes (`ruff check .`, `ruff format --check .`,
   `pytest` and the code rules of `docs/developer/development.md` against their baseline), docs
   updated, and local changes ready for review. Open a PR only when the user requests it.
   **CI (owner, 24 November 2026): minimal gates, the full CI only at release.** A pull
   request and a push to `main` run `lint`, `wheel-identity` (under a minute) and one test
   job (Ubuntu, Python 3.13). A release run runs the full matrix (Ubuntu, Windows and macOS
   with Python 3.11 and 3.13) with `MORPHOBRICKS_RELEASE_RUN=1`: a manual run of the CI
   workflow (*Run workflow*), a push of a `v*` tag, or a pull request labelled `release`
   (`.github/workflows/ci.yml`). `python tools/check.py` matches the pull request gate;
   `python tools/check.py --release` is a release run. A new push to a pull request or a
   branch cancels the older run of the same ref; a release run is never cancelled (its own
   concurrency group).
6. **Notebook pins move only in the release PR (owner, 24 November 2026).** A pull request
   never re-pins `RELEASE_REF` in `notebooks/MorphoBricks_Cellpose.ipynb` or
   `notebooks/MorphoBricks_Preprocessing.ipynb`, even when it changes code a notebook runs.
   The freshness test (`test_notebook_cellpose.py::
   test_release_only_the_preprocessing_pin_is_a_commit_with_this_code`: the pinned commit
   holds the code the notebook runs) skips outside a release run, with the reason
   "release-only: the notebooks are pinned in the release PR" (`tests/release_run.py`). In a
   release run it runs, and a missing Git history fails it (`history_missing`). The
   structural pin tests (one 40-hex commit, the pin-scope refusals of an unpinned install,
   the cells' identity, `RELEASE_CALLS`) run in every run. The release PR moves the pins
   with two commits: commit A is the release preparation (the code); commit B only points
   both notebooks' `RELEASE_REF` at A (and records A's call in `RELEASE_CALLS`), so the
   notebook-run code at `HEAD` is A's. The release PR carries the `release` label, so its
   CI is a release run.
7. **Be honest in reports.** Say what was verified and what was not (for example: "widgets
   tested headless; not looked at in a real JupyterLab").
8. **Scope discipline.** Do the task asked; list unrelated problems as follow-ups instead
   of fixing them silently.
9. **Keep generated or local files out of commits.** That includes test images, outputs
   (`*_MorphoBricks_Preprocessing/`), editor/agent config and launch files.

---

## 4. Rules of the brick (summary of the contract)

### Folders and labels (contract §1)

- **Images:** TIFF files and OME-Zarr folders (name ends in `.zarr`). A store is one image,
  never a folder level, and discovery never enters it.
- **Hierarchy:** `<experiment>/<condition>/<biological repeat>/<technical repeat>/<image>.tif`.
- **Leaf folders:** a leaf folder has images and no subfolders. Only TIFFs directly in
  leaf folders are analysed.
- **Missing levels:** a branch may stop early; missing labels are the value `single`. A
  folder *named* `single` (lower case) that is the only folder in its place is that level's
  value `single` (a level with one member, plan §12 question 23); spelled in another case,
  or beside other folders, it is the error `reserved_folder_name`.
- **Uniqueness:** labels are unique only among siblings, compared case-insensitively.
  Names of one level differing only in case are an error anywhere in the experiment
  (`case_conflict`, decision D-e; siblings only before D86). Groups are identified by the
  full label path.
- **Names (D-e):** labels and `position_id` pass `discovery.check_identity_text`: no
  leading/trailing whitespace, not `""`/`NA`/`nan`/`none`/`null`/`n/a`/`<NA>` in any case
  (`invalid_name`). Bricks that read identities from tables apply the case rule with
  `discovery.check_identity_case` (labels run-wide per level, `position_id` per technical repeat).
- **Depth:** a folder below the technical-repeat level is an **error** (so a layer of images
  is never dropped silently).
- **Positions (cross-brick decision D02):** one image is one position. Its `position_id`
  (`discovery.position_id`) is the name without `.tif`/`.tiff`/`.zarr` and a preceding
  `.ome`. The position key is `condition` + `biological_repeat` + `technical_repeat` +
  `position_id`. Two images in one leaf folder with the same identifier, ignoring case,
  are the error `duplicate_position_id`: never guess.
- **System files:** dot-files and dot-folders, `Thumbs.db`, `desktop.ini` and `__MACOSX` are
  ignored **without** a warning.
- **Mixed folders:** images in a folder that also holds subfolders are the error
  `tiff_outside_leaf` (owner decision, October 2026; every brick refuses such a folder).
- **Warnings:** non-TIFF files, empty folders; images named as masks of other images and
  masks-like folders holding them (`image_named_as_mask`, `mask_folder_in_experiment`,
  decision D-i).
- **Paths:** paths in outputs are relative to the experiment root, with `/`.

### Axes (contract §2)

- **Roles:** X, Y, Z, C, T. Exactly one X and one Y; each role at most once; every axis
  longer than 1 needs a role. One confirmed mapping per experiment.
- **2-D planes only (owner, 5 November 2026; plan §12 question 76):** an image with more
  than one depth slice is the error `z_stack_not_supported` (`size_checks.z_stack_issues`),
  from the header's named Z in `check_metadata` and again under the confirmed roles in
  `review_axes` (superseding it); Z = 1 is accepted as it is, nothing is projected or
  squeezed. A mask of a time-lapse has the image's T; the stated shared 2-D mask
  (`--mask-axes TYPE=YX`, `MaskFile.shared`) is removed (`shared_mask_not_supported`).
- **Prefill from tifffile axis labels:**
  - X/Y/Z/C/T keep their role;
  - `S` (RGB samples) becomes C when there is no other C;
  - everything else (`I`, `Q`, …) is left unassigned: **never guess** depth vs time.
- **Axis check (v0.4.0, plan §12 question 45):** every TIFF's confirmed roles must agree
  with the axes its header names (`axes.header_axis_issue`, position by position, on
  `metadata.named_axes`). Otherwise one of three errors naming the files with their header
  and confirmed axes: the errors `axes_yx_swapped` and `axes_contradict_header` (with the
  likely cause; such an image is **never read**, not transposed, not under a contradicted
  declaration; fix: correct the axes, or named-axis copies) and the warning
  `axes_not_named` (a plain stack, read with the confirmed roles, `axes_from:
  "confirmed"`).
  `AxisReview.axis_error_files` lists them; mask sizes and planes are checked by the
  confirmed roles and skip those images (`run.mask_issues`). OME-Zarr images never have
  these errors: their roles are always those their OME-NGFF axes declare (next bullets).
- **Position-like axes** (`R` tile, `M` mosaic, `J` column, `K` row) cannot get a role. If
  they hold more than one plane: `unsupported_axis` error.
- **Missing axes:** a file lacking some of the mapping's axes (e.g. `ZYX` next to `ZCYX`) is
  read with them as length 1 **only** if the user confirmed it (`missing_as_singleton`) and
  exactly one arrangement fits. The coordinate is then 0, not blank.
- **Series and pyramids:** only the first image series, at full-resolution level 0. A file
  with more than one series is an error (`multiple_series`). OME pyramids are one series;
  non-OME SubIFD pyramids appear as two series in tifffile and are therefore blocked.
- **Coordinates:** a row is an XYC plane; its coordinates `z, t` are zero-based and always
  written: 0 when the image has no such axis (question 17). Channels are columns,
  numbered from 0 (question 27). `PlaneRecord` stores None as 0; `Plane` (2D, with
  `z, c, t`) and `XycPlane` coordinates stay None for axes the file lacks.
- **Channel counts (Stage 3 S3.3, owner decision of 11 November 2026; N43 replaced):**
  imaging units may have different channels: each unit lists its own by canonical ID in the
  description, the same ID is the same stain, and the table names channels by ID
  (`channel_plan.file_channel_ids`). Inside one unit (a leaf folder) every image has the same
  number of channels (the C axis, 1 without one), else the error `different_channel_counts`
  naming the folder: from the headers in `metadata.check_metadata` (C, or S without C) and
  from the confirmed roles in `review_axes`, which supersedes it; the run names it
  `R_UNIT_NOT_HOMOGENEOUS` and checks each image's count against its unit
  (`R_CHANNEL_COUNT_MISMATCH`). Shared builder `size_checks.channel_count_issues`. Units of
  different image types (RGB beside channel units) stay refused
  (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`).
- **OME-Zarr axes:** translated from OME-NGFF metadata (`zarr_input.ngff_axes`: time -> T,
  channel -> C, space z/y/x -> Z/Y/X, anything else -> Q). The experiment mapping is
  defined on the TIFF arrangement if there are TIFFs; every OME-Zarr image, also one with
  the mapping's letters, is matched by role (`axes.ome_zarr_mapping`, `declared_mapping`,
  `file_mapping_for`; issue #72): a misfit, or confirmed roles that contradict the declared
  axes (`ZYX` confirmed `TYX`), is `ome_zarr_axes_mismatch`. Use `file_mapping_for`, never
  `mapping.for_axes`, to get an image's mapping. Missing axes are never guessed (issue
  #73): the version is read first, and OME-NGFF 0.1/0.2 stores are refused whatever they
  contain (re-save as 0.4 or later; owner, 2 November 2026); any other store without axes
  is `unreadable_ome_zarr` too, with no confirmation path.
- **OME-Zarr calibration (issue #94):** a malformed `coordinateTransformations`
  (`ngff_scale.read_scale`) gives unknown sizes with the reason in
  `PhysicalSizes.invalid`, named by the warning `invalid_physical_calibration`; never a
  silent fallback, never a substituted size.

### Pixel types and binning (normalization contract §1.2.1–§1.2.2)

- **Supported dtypes:** int8/16/32/64, uint8/16/32/64, float32, float64. Everything else
  (bool, complex, float16, …) is rejected. One dtype per experiment (`mixed_dtypes` error).
  Source values are never converted.
- **Every plane is binned over its own min–max range**, with the same bin count for all
  planes of an experiment. The binning study showed per-plane ranges cut percentile errors
  5–30× compared with binning over the whole dtype range, and adding images never changes
  existing rows. Optionally (follow-up P6, question 34) histograms that are not exact use
  the brick's robust range instead: bins between the plane's 0.01 % and 99.99 % quantiles,
  the pixels outside counted as underflow and overflow. Every plane is binned with the
  brick's `histogram_with_range_check`; channels whose central range (1st to 99.8th
  percentile) covers fewer than 100 bins give the warning `narrow_histogram_range`.
- **Integer planes:** whole-number bin limits whose widths differ by at most one value.
  Exact when the range fits the bin count.
  - Default bins: 256 for 8-bit and 65,536 for 16-bit (one per value, so exact), 65,536 for
    wider types.
  - Allowed: 1 to min(65,536, 2^bits).
- **Float planes:** equal-width bins over the finite range. NaN and ±inf are ignored and
  counted.
  - Default 10,000 bins, allowed 2 to 65,536.
- **Special planes:**
  - A constant plane puts every pixel in bin 0.
  - A plane with no finite pixels has blank extrema and zero counts; it is a warning
    unless no plane is usable (error).
- **Representative value** of a bin is its midpoint; no pixel is further than half a bin
  from it.

### Statistics and normalization (normalization contract §1.2.3–§1.2.4)

- **Groups pool their planes' (representative, count) pairs. Never average per-plane
  statistics.** In the study, mean-of-means underestimated std by up to 22% and p99.9 by up
  to 36%.
- **Accuracy:** min and max are exact from stored extrema. Percentiles use numpy
  `inverted_cdf` on pooled counts.
- **Normalization:** each method is an offset and a scale: `(pixels − offset) / scale`.
  Percentile range defaults to 1–99.8. Robust z-score uses MAD × 1.4826. A zero or
  non-finite scale is an error.

### CSV (normalization contract §6.2, schema version 5 since S3.3; 4 below is history)

- **Schema version 5 (ADR 0003 HV1-HV4, normalization v0.5.0):** written with
  `write_plane_histograms(records, path, channel_ids=<every declared channel ID>)` from
  `PlaneRecord(..., channels=<the unit's confirmed list>)`; the presence column `channels`
  after the plane columns, per-channel columns `<Category>_<Feature>_<ID>` for every
  declared ID, sorted; an absent channel blank; a version 4 table refused (recomputed by the
  next run, `RunInputs` refuses it). The manifest (version 5) records each file's
  `channel_ids` (part of the row key) and the per-repeat `channel_coverage`.
- **Rows:** one per XYC plane (image, Z, T), written with the brick's writer from
  `PlaneRecord(path, *labels, histograms=…, z=, t=, position_id=, channels=)`.
- **Columns:**
  `position_id, image_file, z, t, condition, biological_repeat, technical_repeat,
  source_relative_path, plane_id, dtype, bit_depth, channel_count, total_pixel_count,
  bin_count, schema_version`, then per channel `i`: `Intensity_MinIntensity_C<i>`,
  `Intensity_MaxIntensity_C<i>`, `Histogram_ValidPixelCount_C<i>`,
  `Histogram_BinningMin_C<i>`, `Histogram_BinningMax_C<i>`, `Histogram_Count_C<i>_00000…`.
- **`plane_id`** = relative path plus `::z=…,t=…`, always both (`img.tif::z=0,t=0` for a
  2D image). It is the row key.
- **Rows** are sorted by path, then z, t.
- **Earlier versions:** the reader refuses schema 1 and 2 (`CsvFormatError`); a run
  recomputes them completely (manifest `schema_version` differs). Each channel's
  histogram equals the reference row's, whole and in blocks (science goldens:
  `tests/test_histogram_goldens.py` with the committed reference in `tests/data`, written by
  `tests/data/make_histogram_goldens.py` with an earlier, independent implementation).
- **Step 4** summarises each channel of a group on its own (issue #104): one
  `GroupSummary` per group and channel (`channel`, `xyc_plane_count`,
  `channel_histogram_count`), a `channel` column in the table and one plot panel per
  channel. Pooling every channel together (as with version 2) only with
  `group_summaries(..., pool_channels=True)`, labelled `all channels (pooled)`. (The
  deprecated alias `GroupSummary.plane_count` was removed in v0.5.1, SWEEP-PP.)
- **`position_id`** is filled in every row (D02, plan §12 question 20). Earlier tables with
  it blank are filled on the next run without reading pixels.
- **Reading:** labels are always read back as text (`NA`, `001`, `TRUE` stay as typed).
  Floats are written with `repr`.

### Run manifest and reruns (contract §9, plan §7)

- **Manifest contents:**
  - settings, the confirmed labels per leaf, and the axis mapping;
  - per-file size, `mtime_ns`, axes, `singleton_roles`, plane count, `position_id` and
    `roles` (the file's own axis roles; optional keys, null when absent; manifest version
    stays 1); flags are JSON booleans only and the versions are strings (`"1"`, `"4"`);
  - channel names and significant bits (OME only, information only);
  - the CSV's SHA-256 and package versions (including `morphobricks-normalization`).
- **A file is unchanged** when its size, mtime (an OME-Zarr image: also its inventory digest,
  `inventory_sha256`, issue #86), labels and axis layout match and the table
  still holds all its rows. Unchanged rows are reused; new and changed files are read;
  deleted, renamed or excluded files lose their rows. The fingerprint is metadata: a
  same-size rewrite with its mtime set back is not seen (the stated blind spot). The opt-in
  `RunMode(verify_content=True)` / `--verify-content` adds each source's content SHA-256 to
  the entry and the row key (`source_content`); a recorded input, and changing it rebuilds.
- **Full rebuild** happens in `mode="full"` (PP-7; `force_rebuild` was removed), when there
  is no readable manifest, when
  the dtype, bin count, histogram settings (`RunSettings.histogram`), `verify_content` or
  axis mapping changed, or when the table's file SHA-256 (`histogram_table_sha256`) no longer
  matches. The manifest (version 6) also records the table's content digest
  (`histogram_table_content_sha256`, its identity, Spec ADR 0008 PQ6); version 5 manifests are
  read, their table refused.
  Changing only the memory limit or the exclusions recomputes nothing.
- **Writes (PP-12, contract §9.4):** each image's rows are staged in `.staging` as soon
  as it is read (one small `<id>.parquet` per image, with normalization's writer and reader;
  staging version 3) (an interrupted run resumes from the staged rows whose key still matches;
  anything else is discarded and reported). The outputs are one generation, written into
  `.publish` and committed by the manifest's `os.replace` (the one atomic step), then moved
  into place (the output folder is fsynced right after the commit); the next holder of the
  lock finishes or discards an interrupted publication.
  Every image is fingerprinted when its header is read, before and after its pixels are
  read, and before the commit (`source_changed_during_run`, issue #90). Every mask's header
  is read between two fingerprints (`mask_changed_during_check`), that fingerprint is the one
  recorded, and the mask must still have it before the commit (with `verify_content` also its
  content SHA-256; `mask_changed_during_run`, issue #160). Nothing is
  published if any error is found.
- **Exclusions:** the user may exclude images explicitly (`exclude=[...]`, e.g. damaged
  files). Excluded images are not read, are reported (`excluded_images` warning), are
  recorded in the manifest, and lose their rows.

### Memory (plan §5)

- **Unit of reading:** read one TIFF page at a time and yield the planes inside it. Never
  load a full Z/C/T volume unless the file stores it as a single page.
- **Channels of a row (question 27, the owner's choice):** `iter_xyc_planes` reads and bins
  them one at a time (`XycPlane.histograms`), keeping only the finished histograms; the
  last decoded page is kept, so a page holding several channels (RGB) is decoded once.
  When C is a page axis and pages hold several Z/T planes (volumetric), pages are decoded
  again per XYC plane: time, never memory.
- **Estimate per plane, from the header:** decoded page + encoded bytes + plane copy +
  histogram temporaries (`histogram.estimate_histogram_memory`) + the finished bin counts
  of every channel of the XYC plane (`8 × bins × channel_count`). It is deliberately an
  upper estimate, and one whole/blocks decision covers every channel.
- **Limit:** default 1 GiB. A plane over the limit is read in blocks (question 15):
  - Blocks are whole TIFF strips or tiles, or OME-Zarr chunks, in full-width bands first,
    as many as fit the limit (`planes._choose_block`, estimate `planes._block_memory`).
    Uncompressed TIFF pieces (read straight from the file) and zarr chunks may also be read
    a few rows at a time. No block setting: the limit decides.
  - Announced, never silent: warning `planes_read_in_blocks` in `check_planes`, and
    `read_in_blocks` per file in the manifest (information only, not part of
    `same_source`).
  - Histograms: `compute_block_histogram` reads the blocks twice (extrema, then counts);
    8- and 16-bit integers once (a count per possible value). Identical to the whole plane,
    and `compute_plane_histogram` uses the same code with one block.
  - A plane read in blocks is a `Plane` with `pixels=None`; `Plane.blocks()` reads from
    the open file, so use it before asking `iter_planes` for the next plane.
  - Previews (`read_plane(preview=True)`, `read_sample_plane`) are reduced to every n-th
    pixel (`Plane.step`, at most 4,096 px per side).
  - A compressed TIFF storing a plane in one strip/tile cannot be split: still the
    `plane_over_memory_limit` error, like a plane whose smallest block is over the limit.
    The readers raise `PlaneMemoryError` before reading.
  - Wide integers (32/64-bit) reserve up to 512 MiB for the per-value count table in
    `estimate_histogram_memory`, so they need a limit above about 520 MiB even in blocks.

### Dataset consistency (contract §11, follow-up P2)

- **Warnings only**, from folder names and headers; never block.
- **Balance:** images per condition (columns) and biological repeat (rows, matched by
  folder name), technical repeats added up; below half or above twice the median of the
  non-empty cells is `unbalanced_images`. Excluded images are not counted.
- **`repeat_missing_conditions`:** a biological repeat not in every condition (only with
  more than one condition).
- **Pixel sizes:** `different_pixel_sizes` (X by Y; z-step only for images with Z > 1;
  micrometres, the shared 0.1 % rule `same_pixel_size` with single-linkage
  `pixel_size_groups`, D-a), `missing_pixel_size` (known for some only) and
  `unsupported_pixel_size_unit` (a size in a unit outside D-a2: not converted, the image
  uncalibrated on that axis, the image, axis and unit named). Since PP-8 they run on the
  resolved sizes (header or `calibration.csv`, contract §9.3); `preflight` replaces the
  header-based ones in `metadata.issues`.
  OME-Zarr sizes come from the level-0 scale with axis units; no unit means unknown.
- **`different_plane_counts`:** Z, T or any other dimension except X, Y, C and S;
  channels are the error `different_channel_counts` (question 27), also in this panel;
  `different_sizes` is width/height only, so no dimension is reported twice.
- **Notebook:** the consistency codes (`dataset.CONSISTENCY_CODES`) appear only in step 1's
  "Dataset consistency" panel with the balance table; the Messages card keeps the rest.
  The CLI `check` prints the balance table; `run` reports the same warnings.

### Experiment design (contract §12, follow-up P3)

- **Repeat group** = one biological repeat across conditions; same folder name pairs by
  default; one folder per condition per group (`repeat_group_conflict` otherwise).
- **Confirmation** per group (`design_not_confirmed` until then); all-`single` experiments
  get one whole-experiment question. Controls are recorded only.
- **`experiment_design.csv`** (schema 1): one row per condition x biological-repeat folder,
  sorted; counts at confirmation; `confirmed_on` ISO date. Written by the run only. No brick
  reads it back (v0.5.1, SWEEP-PP; Spec ADR 0002 AR11 (3)): the lenient reader,
  `load_design`, the strict `read_confirmed_design`/`ConfirmedDesign`/`DesignCheckError` and
  `RunInputs.design()` are removed; bricks take `repeat_group` from the description
  (`Fov.repeat_group`). `parse_design_bytes` (strict, `DesignFormatError` naming line and
  column, also for a header naming a column twice or not at all, #83) remains to check a
  written file; the draft's legacy migration was removed (Spec ADR 0002 AR10 (9)), and no code
  path reads an `experiment_design.csv` to propose or prefill a draft.
- **The run's check:** `reconcile_design` keeps the derived rows of known folders, reopens only
  groups that gain a folder (`design_not_confirmed`), drops removed folders.
- **v0.5.1: an output only.** Every run is described (`A_DESCRIPTION_REQUIRED` without a
  published `morphobricks.toml`, contract §0); the run derives `experiment_design.csv` from the
  description and writes it with the table (`experiment_design_sha256` in the manifest). The
  notebook keeps the pairing in the draft; there is no `design=`, `--design`, `design`
  command or `check` template any more.

### Image type (contract §13, follow-up P4)

- **Types:** `fluorescence` and `rgb`; RGB needs three channels of an integer type
  (the normalization brick's `check_rgb`), else `rgb_not_possible` in a run.
- **Suggestion:** `rgb` only when every analysed image is a TIFF stored as RGB colour
  (`TiffMetadata.rgb_samples`: photometric RGB, three samples per pixel, axis `S`), the
  confirmed C role is on `S`, and RGB is possible; in `check` and `run` also when the
  published description declares every acquisition `rgb` (`declared_image_type`, v0.10.1:
  OME-Zarr states no colour). Never applied without confirmation.
- **Notebook:** step 2's "Image type" card appears once the axis roles are confirmed
  (also when embedded); radio buttons with the suggestion preselected, disabled at
  fluorescence when RGB is impossible; `ConfirmToggle` **Yes, this is the right image
  type**; changing roles or folder resets it; step 3 gated on `confirmed_image_type`.
- **CLI:** `--image-type`, else the suggestion, printed with its reason.
- **Manifest:** optional top-level `image_type` (null without one) and
  `channels_from_rgb_samples`; changing the type recomputes nothing.

### Intensity checks (contract §14, follow-up P5)

- **From the table only:** `run_experiment` checks its rows in memory (`RunResult.intensity`,
  apart from `RunResult.issues`, never blocking); `check_table` reads any table. The four
  codes are the normalization brick's; comparisons stay within a condition.
- **Limits:** `IntensityCheckSettings` (3.0, 0.01, 5), recorded in the manifest
  (`intensity_checks`, optional); changing them recomputes nothing.
- **Notebook:** `IntensityPanel` in step 3 (after a successful run, `run_checks`) and step 4
  (`table_checks`): status, tiles, warnings table with actions, collapsed **Check
  settings**, channel buttons, box plots (`Issue.channel` marks images) and cumulative
  distributions per biological repeat. Nothing written. CLI prints them, no plots.

### Validation messages (contract §8)

Every expected problem is a `ValidationIssue` with:

- a stable snake_case `code` (e.g. `missing_axes`, `unreadable_tiff`), listed in the user guide, Reference G;
- a severity: errors block processing, warnings do not;
- a plain-language `message` saying what happened (no jargon, no stack traces);
- `paths`: sorted relative paths of the affected files;
- an `action`: what the user can do.

Technical details go to `logging` (shown in the notebook's "Technical details" panel, or
`--log FILE` in the CLI). Custom exceptions are only for genuine failures.

---

## 5. Decisions log

| Topic | Decision |
|---|---|
| Binning | Per-plane min–max, same bin count per experiment, pooled counts for groups (binning study) |
| Core dependencies | `numpy` (2.0 or later: the image QC sums use `numpy.vecdot`), `tifffile`, `scipy` (the mask step's piece counts, Q32) and `morphobricks-normalization` (git dependency pinned to its v0.11.0 release candidate, commit `81f6b6c`, until the tag v0.11.0 replaces it; before that the tag v0.10.0: `plane_histograms.parquet` schema version 6, the content digest, `pyarrow>=18`, Spec ADR 0008; before that v0.9.0 (the ADR 0011 settings and the shared scope words `biological_repeat | fov | plane | patch`, default `biological_repeat`, `image` read as `fov`: breaking for a caller relying on the default scope, none here; v0.9.0; adds the `time_series` module, contract §3.7, and an equalisation underflow fix, additive; v0.8.0; signed zero written as 0.0, NumPy per-bin work; v0.7.1), whose `regions` and `contracts` (Spec ADR 0005; v0.7.0) are not used here but pinned so that every consumer resolves one normalization, whose `stain` module (v0.6.0; `check_options` since v0.6.1), optical-density helpers and optional `histology` extra are used only by the opt-in H&E tissue mask helper (`he-mask` extra), whose reader takes the schema version 5 table (channels by canonical ID, ADR 0003; since v0.5.0), and whose CSV reader checks each row's stored `plane_id`, `image_file` and `bit_depth` (since v0.3.2), refuses a blank `position_id` and tables of schema versions 1 to 3 (v0.4.0), and whose `PlaneRecord` requires a keyword-only `position_id` and which refuses corrupt or ambiguous statistics and parameters (v0.3.3); `[tool.hatch.metadata] allow-direct-references`). `pyarrow>=18` (the table's Parquet, ADR 0008 PQ8). `ipywidgets` and `matplotlib` in the `notebook` extra; `zarr` in the `zarr` extra; `pytest` and `ruff` in `dev` |
| OME-Zarr (Q12) | Input may be TIFF and/or OME-Zarr (folders ending in `.zarr`), mixed. OME-Zarr axes come from their metadata and are matched by role; level 0 of a single image only, several images per store is `multiple_series`. *Removed in v0.4.0 (plan Q46): TIFF images are always read directly; the following describes v0.3.* TIFF choice once per experiment (`convert_tiffs`): read directly (default) or convert to `<output>/ome_zarr` (OME-NGFF 0.4) and compute rows from the copies; switching recomputes TIFF rows and removes unused copies. Reads OME-NGFF 0.4 and 0.5 (0.5 needs zarr 3). In the notebook: its own step-3 card "(Optional) Image conversion" after Settings (Q13): radio buttons (read directly = recommended), a disk-space warning (amber, red when the estimate exceeds free space, never blocking), and conversion settings (chunk size, compression + level, pyramid levels) shown only when converting. CLI `--convert-tiff` with `--chunk-size`, `--compression`, `--compression-level`, `--pyramid-levels`. No overlap setting: chunks never overlap |
| System files (Q5) | Ignored silently; `single` check and sibling uniqueness are case-insensitive |
| Too-deep folders (Q7) | Error |
| Folders named `single` (Q23) | Accepted as the level's value `single` when lower case and the only folder in its place (MorphoBricks one-member level, MorphoRelate M3); another case or other folders beside it stay `reserved_folder_name` |
| Channel names (Q1) | Manifest only (from OME); `channel_names_differ` was a warning, an error since issue #37 (channels are matched by number, no override); names trimmed of leading/trailing whitespace at read time for every image (manifest `channel_names_trimmed`), inner whitespace compared exactly; copies leave unnamed channels unlabelled; CSV stays at schema 1 |
| Plane coordinates (Q17) | `z`, `c`, `t` always written (0 for absent axes), `plane_id` always `::z=…,c=…,t=…`; CSV schema 2, version-1 tables recomputed on the next run. Superseded for the CSV by Q27: rows have `z`, `t` and channels in columns |
| Channels across columns (Q27, P3b) | CSV schema 3 with the brick's writer: one row per XYC plane, per-channel CellProfiler-style columns, `plane_id` `::z=…,t=…`. Channels read one at a time (owner's choice); memory estimate adds the plane's finished bin counts. `different_channel_counts` error before any read (headers in step 1, confirmed roles in step 2); `different_plane_counts` without channels. Schema 1/2 tables recomputed; manifest version 1 records schema 3; step 4 output unchanged. Brick first pinned by commit `0e53e67`, now by its tag v0.2.0 (Q28) |
| OME-NGFF labels (Q18) | Read-only helpers `ngff_label_names`/`open_ngff_labels` for later bricks (CellPatcher masks); label images are never analysed and the outputs do not change |
| Multi-series / pyramids (Q2) | Level 0 only; more than one series is an error |
| RGB `S` axis (Q3) | Prefilled as C, confirmed like any role |
| Significant bits (Q4) | Manifest only, information only; `bit_depth` and binning unchanged |
| Corrupt files (Q6) | Explicit exclusion list, recorded in manifest, rows removed |
| Notebook target | Google Colab and JupyterLab/LabConstrictor from one file, following LabConstrictor's notebook portability guide: three `# @title` code cells in order (1. Install, 2. Mount Google Drive, 3. Run preprocessing; owner, 10 November 2026), explicit `display()` of the existing notebook pages, Colab-only Drive mount inside `if "google.colab" in sys.modules:`, no magics, core ipywidgets 7.7/8 compatibility, no forced widget restart/custom manager, remote install pinned to immutable `RELEASE_REF` |
| CLI | `check <folder>` (summary, label tree, issues, suggested `--axes`) and `run <folder> --axes ROLES` with `--output`, `--exclude`, `--bins`, `--histogram-range`, `--robust-quantiles`, `--memory-limit 2GiB`, `--missing-as-singleton` (also on `check`, F10), `--mode restart|full`, `--no-masks`, `--no-exclude`, `--remove-stale-lock` and `--log`; also `masks`, `calibrate`, `design` and `convert` (the TIFF conversion options of v0.3, `--convert-tiff` and `--chunk-size`, were removed in v0.4.0). Axis roles are always stated explicitly, never taken silently from metadata (amended 3 November 2026, plan §12 question 73: when every image names all its axes, `run` uses those roles without `--axes` and prints them as the images name them; plain stacks still need `--axes`). Exit 1 on errors |
| Large planes (Q15) | Planes over the memory limit are read in blocks automatically, announced by the warning `planes_read_in_blocks` and `read_in_blocks` in the manifest. Block size derived from the limit (whole strips/tiles/chunks, uncompressed pieces and chunks also by rows). Compressed single-strip/tile planes keep the `plane_over_memory_limit` error. Two-pass histograms identical to whole planes. (Up to v0.3, OME-Zarr copies were written block by block; conversion was removed in v0.4.0.) Axis preview reduced (every n-th pixel) with a caption saying so |
| Normalization brick (P1) | The modules `dtypes`, `histogram`, `records`, `csv_io`, `pooling` and `normalization` moved unchanged to `morphobricks_normalization` (normalization plan N1, N2, N6) and are imported from there. Up to v0.3 their public names stayed importable from `morphobricks_preprocessing` and the old submodules, with a `DeprecationWarning`; those stand-ins (`_moved.py`) were removed in v0.4.0 (plan Q46). The package's own code never uses the old paths. Outputs unchanged (CSV schema 2); the manifest's `versions` adds `morphobricks-normalization`; Step 0 checks for it; contract §3–§7 text moved to the normalization contract (§1.2, now §6.2 for the CSV) |
| Dataset consistency (Q21, P2) | Step 1 "Dataset consistency" panel: balance table (images and technical-repeat folders per condition x biological repeat), `unbalanced_images` (< 0.5 or > 2 x median), `repeat_missing_conditions`, `different_pixel_sizes`, `missing_pixel_size` (OME-Zarr scale included), `different_plane_counts`; `different_sizes` narrowed to width/height; consistency issues shown only in that panel, not in Messages. Warnings only; outputs unchanged |
| Experiment design (Q22, P3) | Step 1 after the labels: pairing dropdowns, one yellow "Yes, they are comparable" question per repeat group (single whole-experiment question without biological-repeat folders), control checkboxes; `experiment_design.csv` written after every answer; reruns load it and fold the questions behind a Change button; step 3 gated. CLI `run` reads it or `--design`, else writes a template and exits 1. `run_experiment(design=...)` optional; manifest `experiment_design_sha256` (optional key, version 1). Two folders of one condition in a group block that group |
| Image type (Q29, P4) | Step 2 card after the axis roles: Fluorescence or RGB, suggestion preselected, confirmed with **Yes, this is the right image type**; RGB suggested for TIFF photometric RGB with three samples on the C axis; RGB needs three integer channels (`check_rgb`), else disabled with the reason and `rgb_not_possible` in a run. Manifest keys `image_type`, `channels_from_rgb_samples` (optional, version 1); type changes recompute nothing. CLI `--image-type`, default the printed suggestion |
| Intensity checks (Q30, P5) | Warnings from the table alone with the brick's `image_summaries`/`intensity_checks`, shown automatically after step 3 and in step 4 for any table; limits under a collapsed **Check settings** panel, recorded in the manifest (`intensity_checks`); per-channel box plots with flagged images and cumulative distributions per biological repeat, notebook only; the CLI prints the warnings (`--outlier-limit`, `--saturation-limit`, `--min-images`) |
| Histogram range (Q34, P6) | Step 3 **Settings**: the brick's `HistogramSettings` (`minmax` default, or `robust` with adjustable quantiles); recorded in the manifest's `settings.histogram`, any change recomputes every row. Every plane binned with `histogram_with_range_check` (memory estimate with `range_check=True`, through `planes._Binning`); `narrow_histogram_range` warnings from `range_check_issues`, one per channel, with the narrow planes recorded in the manifest's `narrow_histogram_ranges` so kept rows still report them. CSV schema 4 (underflow and overflow columns, zero with `minmax`); schema 3 tables recomputed. CLI `--histogram-range`, `--robust-quantiles`. Normalization brick pinned to v0.3.1 |
| Position identity (Q20, D02) | `position_id` = image name without extension, in every CSV row and manifest file entry; FOV key = labels + `position_id`; duplicates in one leaf folder are the error `duplicate_position_id`. CSV columns and schema 2 unchanged; manifest version 1 with an optional key |
| Masks (Q32) | Optional masks folder outside the experiment, one subfolder per mask type mirroring the experiment's folders, or the experiment's folders with `<image>_<type>.tif` (both may be mixed; `ambiguous_mask` when a name could fit two images or both layouts), paired by leaf folder + `position_id`; OME-Zarr label images are masks too. Header-only errors (`masks_folder_not_found`, `masks_inside_experiment`, `mask_names_differ_in_case`, `duplicate_mask`, `ambiguous_mask`, `unreadable_mask`, `mask_not_2d`, `mask_size_mismatch`, `mask_pixel_type`) and warnings (`mask_missing`, `mask_without_image`, `mask_outside_type_folder`) in `check`/`run`; manifest key `masks` (optional, version 1). Optional mask step (`masks` command, `scan_masks`): kinds, relations with evidence, direct-parent hierarchy, `mask_relationships.json` (report version 1); default thresholds the user may change (`thresholds=` keyword, one CLI option each, checked by `mask_thresholds`, written in the report); suggestions only, the user names and confirms. SciPy core dependency. Confirmed by the owner: 2D masks at the image's YX, integer/bool pixels, masks folder outside the experiment. Next: notebook step and a file of the user's answers; tag v0.2.0 proposed after merge. Plane identity (issue #36): masks may have Z and/or T named in their own metadata (never guessed: unnamed axes are `mask_not_2d`); the masks of an image share their planes (`mask_planes_differ`) and `run` checks them against the image's confirmed roles (`mask_planes_mismatch`, `mask_plane_issues`), so a 2D mask is refused for a Z-stack or time-lapse; manifest mask entries gain `axes` and `shape` (optional keys, version 1); `read_mask(z=, t=)` reads one plane; `scan_masks` scans plane by plane |
| H&E tissue mask (I1, BM15) | Opt-in only (`he-mask` extra; scikit-image, normalization's `stain` and the helper imported only when called). Fixed rules, provisional until an acceptance report is accepted: `he_tissue_v1` (white fixed at 255) and, the default since v0.10.1, `he_tissue_v2` (v1 on the plane rescaled to its white, the median of its brightest 0.1 %; v1 kept 0 % on grey-glass scans such as Zenodo 4550300); no per-call thresholds; sizes in pixels; colour maths from normalization only. One `uint8` region per image through BM12's publication with BM15's own line and comparator; an unverified code identity writes a mask never reused; freezing needs a new mask ID (design `docs/developer/design/he-tissue-mask.md`, owner decisions of 16 November 2026) |
| Settings (ADR 0011, Q89) | `defaults.toml` (package data) declares the run's (`common`) and Cellpose's (`cellpose`) settings with default, unit and help; `morphobricks_preprocessing.settings` loads, modifies, saves and passes them with the five shared names on the vendored `_brick_settings.py` (never edited; re-vendored from the Spec); the classes, CLI defaults and notebook widgets are copies held equal by `tests/test_settings.py`; no Cellpose CLI option |
| Notebook style | Follow the lab's NucleiSky and LabChronicle notebooks (see §7) |
| Widget widths | **99%**, never 100% |
| Waits | Every wait over about a second shows `notebook_progress.Wait`: done of total, the item, elapsed time, time left once measurable. Readers take a `progress` callback; no bare spinner (owner, 10 November 2026) |
| Disabled actions | Every disabled button has a visible `notebook_render.blocked_line` beside it saying what blocks it; a tooltip alone is a hidden refusal (owner, 10 November 2026) |
| One screen per step | The shipped notebook's steps fit 1366 x 768: one row of chips, explanations under *About this step*, details in collapsed panels, long lists scrolling in their own box (owner, 10 November 2026) |
| Paths and filenames in widget HTML and notebook text | **`<b>…</b>` / `**…**`, never `<code>` or inline code** |
| Things the user must confirm | **Large buttons** in a highlighted question box (`ConfirmToggle`), never small checkboxes |
| Statistics step | **Shipped notebook since v0.5.1: the collapsed *Compare groups* panel of the run step, for that run's table; no table chooser, no second intensity check (owner, 10 November 2026). The page below remains for `results_step()` without `steps()`.** "Step 4 · Calculate the statistics (optional)": clearly optional, writes nothing. A CSV chooser (Browse…) is prefilled with the table just computed, otherwise empty. Not calculated automatically |

---

## 6. Programming style

- **Python 3.11+** (MorphoBricks decision D01). Put `from __future__ import annotations` in every module, and type
  hints on all public functions.
- **Ruff is the authority.** Line length 100. Rules E, W, F, I, B, UP, NPY and D, with
  numpy docstring convention; D105 and D107 ignored; tests are exempt from D.
  - D401 needs an **imperative first line** in docstrings of functions and methods
    ("Return…", "Build…", "Show…"). Properties may say "True if…".
  - B023: bind loop variables in lambdas (`lambda f, i=index: …`).
- **NumPy-style docstrings** (Parameters / Returns / Raises) on public modules, classes and
  functions. Module docstrings explain the module's job and point to the contract section.
- **Comments explain *why*,** not *what*. Keep the density of the surrounding code.
- **Data and state:**
  - Small **frozen dataclasses** for settings and results; no global state.
  - Mappings exposed from results are read-only (`MappingProxyType`).
  - Functions take explicit inputs and return results.
- **Determinism:**
  - Sort folders, files and outputs.
  - The same inputs give byte-identical CSVs; tests check this.
  - Write files as UTF-8 with LF line endings (`newline="\n"`), atomically (temp file,
    then `os.replace`).
- **Messages are for biologists:** short sentences, plain words, a suggested action, the
  affected paths. Use `validation.plural()` for counts ("1 image", "3 images"). User-facing
  text uses British spelling ("analysed", "normalise", "colour"); identifiers keep existing
  names (`normalization`).
- **Console output (CLI) must be ASCII-safe.** Windows consoles (cp1252) turn "→" into
  "?", so use "->" in texts the CLI prints. `cli.py` also sets `errors="replace"`.
- **No new core dependencies** without asking. tkinter (for folder dialogs) is optional
  and imported lazily with a fallback.
- **Public API** is re-exported in `__init__.py`. `__all__` is sorted: constants, then
  classes, then functions.
- **Code from the normalization brick:** import it as
  `from morphobricks_normalization.<module> import ...`.

### Tests

- **Simulated data only**, generated in `tmp_path`: `tests/tiff_tree.py` (`write_data`,
  `write_tiff`, `make_tree`, `write_file`) and `tests/simulation.py`. Do not rely on
  example files.
- **Every acceptance check in plan §11 has a test.** A bug fix comes with a test that fails
  without it.
- **Proving "no pixels are read":** monkeypatch `asarray` on `TiffFile`, `TiffPage`,
  `TiffFrame` and `TiffPageSeries` to raise.
- **OME-Zarr test data:** `tests/zarr_tree.py` (`write_ngff`, `write_bioformats2raw`,
  `write_plate`) writes stores with zarr directly; 0.5 tests
  skip with zarr 2.18.
- **Proving "one page at a time":** spy on `planes._read_page`. To prove "only changed
  files are read", spy on `run.rows.iter_xyc_planes` (patch the submodule that uses a
  name: `run.pipeline.file_sha256`, `run.publish` for `os`/`shutil`). For planes in blocks,
  spy on
  `tiff_pieces._read_segment` and make `asarray` of every tifffile class fail.
- **Planes in blocks with small test images:** the memory limit
  `plane_layout(path, mapping, memory_limit=1).block_memory_estimate` gives the smallest
  blocks a file can be read in. Consume each lazy plane (and each `XycPlane`'s channels)
  before the next one (the file closes when `iter_planes`/`iter_xyc_planes` ends). The histogram tests, with an independent copy of the
  original whole-plane formulas (`reference_histogram`), are in the normalization brick.
- **Speed:** rerun tests use 8-bit images (256 bins). Wide 65,536-bin CSVs make every run
  about 1 s.
- **Platform-specific tests** (case-sensitive file system, POSIX permissions) skip with a
  reason on Windows.
- **Notebook widgets are tested headless:** build the pages, drive them with
  `button.click()` and `.value = …`, and assert on `.value` of HTML widgets. Tests skip
  if ipywidgets/matplotlib are missing; CI installs `.[dev,notebook,zarr]`. OME-Zarr
  tests skip without zarr; the release CI's Python 3.11 jobs pin zarr 2.18 and 3.13 jobs
  get zarr 3.
- **The notebook file is tested too:**
  - valid nbformat 4, with no outputs;
  - code cells hidden as Colab forms (`"cellView": "form"`) and titled `# @title <N>. …` (1. Install, 2. Mount Google Drive, 3. Run preprocessing);
  - Colab-only code and `/content` paths only inside the Colab guard; no magics;
  - the GitHub install pinned to `RELEASE_TAG`, equal to `current_version` and the
    version index;
  - exactly three code cells, in order: 1 installs and reports versions, 2 mounts Google Drive
    on Colab (a one-line note elsewhere), 3 displays only widgets built by `notebook_ui` and,
    run before cell 1, names cell 1 (`tests/test_notebook_setup.py`); every stop of a cell is
    one line without a traceback (the cell's `CellStop`, tested in a real kernel);
  - the buttons it names exist;
  - its cells execute, by `exec` and in a real kernel (`nbclient`, `tests/test_notebook_file.py`;
    cell 1's alternatives and the cells out of order in `tests/test_notebook_setup.py`).
- **No test changes the environment running it (#614).** Cell 1 pip-installs the release when
  it does not find the code it pins, which once replaced the package under test mid-suite. In a
  kernel, cell 1 runs through `test_notebook_file.for_this_checkout` (this checkout's version
  and, unless a test checks the refusal, the override), so it loads this checkout and never
  installs; `_execute` runs `no_pip.KERNEL_GUARD` first, and the session (`conftest.py`) refuses
  pip install/uninstall in pytest's process and fails when the installed distributions changed.
  In-process tests of cell 1 replace `subprocess.run` with a ledger (`installed_record`).

---

## 7. Notebook UI guidelines

The lab's standard is the notebooks in
[CellMigrationLab/nucleisky](https://github.com/CellMigrationLab/nucleisky) and
[CellMigrationLab/LabChronicle](https://github.com/CellMigrationLab/LabChronicle). They use
plain core ipywidgets with injected CSS and copy their helpers into each notebook; here the
helpers live in `notebook_style.py` so all steps stay consistent. The notebook UI must remain
compatible with both ipywidgets 7.7 (Colab) and 8 (modern JupyterLab). The user found the first,
plainer version "not interactive enough". Descriptive, guided and forgiving is the bar.

### Notebook file (`notebooks/MorphoBricks_Preprocessing.ipynb`)

- **Title cell:** `# 🔬 **MorphoBricks | Preprocessing**`, a purpose paragraph, "What the
  notebook does", "Quick workflow" (numbered, naming every button), a "Before you start"
  checklist, a 🛡️ safety blockquote, and an example folder tree in a `text` block with
  📂/📄.
- **Per step:** `___`, then `## <emoji> **Step N: <Verb phrase>**`, then numbered
  instructions naming each button in bold. Tips are blockquotes (`> 💡 Tip:`, `> 🩹`,
  `> ℹ️`). Mark optional steps "(optional)" in the heading and say why.
- **Code cells:**
  - Hidden, with metadata
    `{"cellView": "form", "collapsed": false, "jupyter": {"source_hidden": true}, "jupyterlabHideCode": {"locked": true}}`.
  - The first line is a Colab title: `# @title <N>. …`, numbered as the headings (LabConstrictor
    portability guide; every code cell, all hidden, plan Q58). Longer explanations go in Markdown cells.
  - Outputs are stripped.
  - Three code cells (owner, 10 November 2026, as ZeroCostDL4Mic and NucleiSky): **1. Install**,
    **2. Mount Google Drive**, **3. Run preprocessing**, each under a Markdown heading that
    explains it. Cell 3 checks that cell 1 ran (`SETUP_RECORD`), and otherwise stops naming
    cell 1; on Colab without Drive mounted it opens the app after one line saying that only
    files on the runtime are visible (owner, v0.5.1). No cell runs another.
  - A cell that cannot go on raises its own `CellStop` (a `RuntimeError` whose
    `_render_traceback_` returns the message), so Colab and JupyterLab show one line and no
    traceback (owner, v0.5.1). A stop caused by another error (the interface import, the Drive
    mount) names that error on the same line; an error that is not a stop keeps its traceback. Cell 1 checks the Python version before `import tomllib`.
  - Cell 1 is a standalone standard-library bootstrap: nearby checkout (or editable install)
    that is the clean `RELEASE_REF` commit, installed package whose PEP 610 `direct_url.json`
    names `REPOSITORY` at `RELEASE_REF` (never the version alone, #371; `_direct_url`,
    `_installed_commit` and `_replace_other_commit` are one text in both notebooks, tested;
    pip keeps a same-version install from another commit, so it is replaced with
    `--force-reinstall --no-deps`, never `--force-reinstall` alone under a running kernel),
    or GitHub installation of the release `RELEASE_TAG`, with missing requirements
    installed using the kernel's Python (`subprocess`, never `!pip`); on Colab with the
    `zarr` extra too. Colab-only code
    (cell 2's Drive mount) stays inside `if "google.colab" in sys.modules:`; no `/content` path
    outside it, and no custom widget manager is enabled. `current_version`
    and `notebook_name` are LabConstrictor's names; at each release the pin moves, and only
    in the release PR (plan §10, release checklist; §3 item 6).
  - Later cells are one call each, e.g. `notebook.folder_step()`.
- **Step 0** starts the notebook and shows a green "ready" card with the package version.
- **Runtime callouts:** Steps 0 and 1 carry "**Colab users:**" / "**JupyterLab users:**"
  blockquotes (Drive, output folder outside the experiment, one session per output folder
  on Drive, runtime wiped on disconnect, Browse… only locally).
- **Closing cell:** "✅ After running" checklist and "Common problems" that quote the real
  message texts (check they still match the code).
- **Text:** use bold, not inline code, in the markdown (fenced text blocks such as the
  folder tree are fine).

### Page layout (`notebook_style`)

- **Embedding steps 1 and 2 (Q26, Q31):** `folder_step` and `axis_step` keep this notebook's
  words by default; another brick (MorphoRelate) passes its own `title`, `purpose` and
  `intro` (HTML; `""` leaves the box out), `show_output=False` to hide the output folder
  card (shown again when the check reports `output_inside_experiment`), and `show_next=False` to hide the "What next?" box naming this notebook's
  steps. The widgets and their behaviour are the same either way. `show_design=False`
  leaves out the "Experiment design" card: confirming the labels then writes nothing
  (no `experiment_design.csv`, no output folder), the step's texts name neither the design
  nor step 3, and step 3 runs without a design.
- **Page and cards:** `ui.page(title, subtitle, children)` wraps a step in a grey page
  (`mb-root`) with a title and a one-sentence purpose. `ui.card(header, children)` gives a
  white card with an upper-case header. `ui.intro(html)` adds a blue "what happens here"
  box at the top of each step.
- **Help text:** `ui.help_text(html)` adds a **grey help line under every control**: what
  it is, what the default does, what happens if changed.
- **Status cards:** `ui.status(kind, title, lines)` is the single status-card component.
  - Green "ok": done, next step named.
  - Blue "info": waiting or neutral.
  - Amber "warn": please check.
  - Red "error": action required.
  - Errors are phrased as fixes ("Read the messages below; each one says what to do").
    Successes end with what to do next.
- **Other building blocks:**
  - `ui.working(text)`: spinner status while something runs.
  - `ui.tiles([(emoji, value, label)])`: headline numbers.
  - `ui.table(rows, numeric_from)`: scrollable, sticky header, right-aligned numbers.
  - `ui.checklist([(done, text)])`: ✅/⭕ lists.
  - `ui.path_list(paths)`: long lists folded behind "Show N more".
  - `ui.button(…, main=True)`: full-width (99%), 42 px tall main action at the bottom of
    a step, with a Font Awesome icon and a tooltip. Button style follows meaning: success
    = do it, info = look or preview, warning = change or undo or exclude.
  - `ui.ConfirmToggle(question, explanation, confirm_label, confirmed_text, undo_label)`:
    a yellow question box with a big green "Yes, …" button. Once confirmed the box turns
    green and shows an amber "Undo: …" button. Use it for **every** "the user checked
    this" moment (labels correct, preview looks right, missing axes are single planes).
- **Paths:**
  - `ui.ask_directory()` and `ui.ask_open_file()` open native Tk dialogs (topmost). They
    return None when no dialog is possible, so show "paste the path instead".
  - `ui.clean_path()` strips quotes and smart quotes and expands `~` and environment
    variables.
- **CSS:**
  - Forced light colour scheme and a system sans-serif font.
  - `overflow-x: hidden` on boxes inside pages, so ipywidgets boxes never show stray
    horizontal scrollbars.
  - Escape all dynamic text with `html.escape`.

### Interaction rules (learned)

1. **Gate, don't surprise.** Later steps are locked until earlier ones are confirmed. Step
   3 shows a "Before you run" checklist naming the first thing still to do, and Run stays
   disabled until it is empty.
2. **Inputs reset what depends on them.** Changing the experiment folder resets the
   preflight, the confirmations and the axis roles. Changing the output folder reads the
   experiment design from the new folder, or asks it again (#98); never carried over.
   Changing an axis role resets the preview confirmation. Choosing another CSV clears the
   old statistics.
3. **Explain every choice live.** Each axis card shows its length, the suggested role and a
   dropdown with descriptive options ("Z - depth (focal planes)"). Under it, a sentence
   updates with the choice ("3 depth slices, numbered z = 0 to 2; each becomes its own
   plane"), and a summary says how many planes of which size each image gives.
4. **Show what will happen before it happens.** "What will happen" lists the output folder,
   the files to be written, whether an earlier run exists and what will be reread, and
   (once the axis roles are confirmed, from the headers only, cached) which images will
   be read in blocks or cannot be read within the memory limit. A
   live line under the output folder shows where results go and warns if that is inside
   the experiment.
5. **Recommended settings first.** A ticked "Use the recommended settings" hides the
   advanced controls (bins with dtype-specific bounds and help, memory limit, recompute
   everything). Unticking reveals them, and re-ticking restores the defaults.
6. **Busy discipline.** Disable the button, change its label ("Computing…", spinner
   icon), and restore it in `finally`. The progress bar names the current image. Turn the
   bar green or red at the end.
7. **Previews must be checkable.** A file picker plus z/c/t sliders (hidden for axes of
   length 1 and until the preview is shown; the middle Z slice first). The image is
   stretched for display only (0.5–99.5 percentiles), and the caption gives the file,
   coordinates, size, dtype and value range. Problems reading a plane show as a status
   card, not a traceback.
8. **Results:** tiles (planes, read, kept, new, changed, removed, excluded, checks). The
   statistics table explains its columns. A cumulative intensity plot per group (up to
   12). Unexpected exceptions become a red card with the type and message; the traceback
   goes to the collapsed "Technical details (log)" accordion, which is fed by a
   `logging.Handler` attached during each action.
9. **Optional means optional.** Say so in the title and intro, write nothing, and do not
   compute it automatically.
10. **Visual check.** Before calling UI work done, render pages with
    `ipywidgets.embed.embed_minimal_html(...)`, serve the folder with
    `python -m http.server`, and look at them in a browser. This catches overflow and
    scrollbars, awkward order, and hidden-vs-shown states. Standalone renders lack
    JupyterLab styles and icons; say so when reporting.

---

## 8. tifffile knowledge (version 2026.x)

- **Axis codes** (`TIFF.AXES_NAMES`): X width, Y height, Z depth, S sample, I sequence, T
  time, C channel, A angle, P phase, R tile, H lifetime, E lambda, L exposure, V event,
  M mosaic, Q other, J column, K row.
- **How tifffile labels a plain stack:** it depends on how the file was written. Without
  metadata, `imwrite(..., metadata=None)` gives `IYX`; with `metadata={}` (a "shaped" series)
  it gives `QYX`. Both must be assigned by the user.
- **When writing test files:**
  - Pass `photometric="minisblack"`, or 3-sample stacks become RGB.
  - RGB contiguous is `YXS`; planar is `SYX` (`planarconfig="separate"`).
  - `volumetric=True` with `tile=(z, y, x)` stores a whole Z stack in one page.
- **Series:** `tif.series[0]` is level 0; OME pyramids have `series[0].levels`. Non-OME
  SubIFD writes create a second series.
- **Planes as pages:** `series.pages[i]` may be a `TiffFrame` (OME, compressed) and may be
  None for missing OME IFDs. `page.asarray()` decodes one page.
- **Splitting a series into pages:** the shape is page-selecting leading axes followed by
  the page shape. Find the split `k` where `prod(shape[:k]) == len(series.pages)` and
  `prod(shape[k:]) == keyframe.size`, with X and Y at or after `k`. Otherwise the layout
  is unsupported (planes would span pages).
- **Encoded size:** use `keyframe.databytecounts`.
- **Byte order:** dtypes may be big-endian; normalise them with `.newbyteorder("=")`.
- **OME details:** `tif.is_ome` and `tif.ome_metadata` hold the XML.
  - Channel names: `Pixels/Channel@Name`. Significant bits: `Pixels@SignificantBits`.
  - Write them in tests with
    `metadata={"axes": ..., "Channel": {"Name": [...]}, "SignificantBits": 12}`.
  - ImageJ "Labels" are slice labels, not channel names.

---

## 9. Environment gotchas (seen on Windows)

- **Line endings:** files must stay LF. Python's `Path.write_text` on Windows writes CRLF:
  write bytes, or pass `newline="\n"`.
- **Worktrees and the editable install:** an editable install in the main checkout's venv
  imports the *main* checkout's `src`. In a git worktree, run tests with `PYTHONPATH=src`
  so the worktree code is used.
- **Encoding:** set `PYTHONIOENCODING=utf-8` when printing widget HTML (emojis) to a
  Windows console.
- **Long inline scripts:** shell heredocs with non-ASCII characters ("…", emojis) can
  break; write the script to a file and run it instead.
- **What ruff touches:** ruff also lints and formats `.ipynb` code cells and Python code
  blocks inside Markdown files (it reformatted README/user-guide examples). Run
  `ruff format .` before `ruff format --check .`.

---

## 10. Commands

```bash
python -m venv .venv
pip install -e ".[dev,notebook,zarr]"
ruff check .
ruff format --check .
pytest
morphobricks-preprocessing check /data/exp1
morphobricks-preprocessing run /data/exp1 --axes ZCYX
morphobricks-preprocessing masks /data/exp1 --masks /data/exp1_masks
morphobricks-preprocessing convert /data/exp1 --to /data/exp1_named_axes --axes ZXY
morphobricks-preprocessing convert-mask --output /data/exp1_MorphoBricks_Preprocessing --mask TumorRegion --to-instances TumorObjects
jupyter lab notebooks/MorphoBricks_Preprocessing.ipynb
```

---

## 10a. ADR 0014 gates (one core, one orchestration, thin routes)

MorphoBricks-Spec ADR 0014 (accepted 5 December 2026) is effective for new code. Its gates are
the Spec's shared tool (S9), vendored into `tools/gates/` and pinned in `tools/gates.PIN`:
**never edit `tools/gates/`**; fix the Spec, then re-pin with the Spec's
`python tools/vendor_gates.py --into <this checkout> --commit <sha>` (`tests/test_gates_pin.py`
fails any changed byte). They run in `python tools/check.py` (and `--rules`) and in CI, where
they are also compared with the pull request's base branch:

```bash
python tools/gates/gates.py                                   # G3-G10 against the baseline
python tools/gates/gates.py --check-against origin/main       # G2: no entry new or grown, register not loosened
python tools/gates/gates.py --test-report tests.xml           # G1: the route tests ran and passed
python tools/gates/gates.py --rename OLD=NEW                  # code moved: move its entries (file::function)
python tools/gates/gates.py --lower-baseline                  # after a fix: lower or drop entries
pytest tests/test_route_equivalence.py                        # G10: Python, CLI, notebook
```

- **Python 3.11:** the gates run on Python 3.11 until Spec issue #103 is fixed (their G5 clone
  sizes depend on the Python version): the CI lint job uses 3.11, the baseline is in 3.11 sizes
  (as CellPatcher's), and `python tools/check.py` prints a warning on stderr on any other
  version. Run `--lower-baseline` on 3.11 only.
- **Register** `tools/gates_register.toml` (G3): each math home and its main definition, each
  scientific constant's home and value, the primitives' homes, the wrappers, the routes and
  refusals; add new math or constants there first. Format: `tools/gates/README.md`.
- **Baseline** `tools/gates_baseline.json` (G2): the migration of 6 December 2026 to the shared
  tool is the first baseline (515 entries since the re-pin to Spec `3ea85e5`, whose G14 adds
  the two untested Cellpose notebook routes; G8 wrapper imports of core modules are most of
  it). The five constants deferred until MorphoBricks-Spec#105 and the notebook's outlier-limit
  bound are registered with the literal scan on (L34, decision 65). It only shrinks. Raising it,
  or loosening the register, needs the owner's decision as an `Owner-decision: ...` trailer,
  quoting each subject in backticks, in a commit of the pull request.
- **Route tests** use the Spec's `tools/gates/equivalence.py` (tables bit for bit, records
  without the run's own timestamps, refusals by code); fast variants would use
  `tools/gates/fast_variants.py`.
- **Code rules** are the shared `tools/gates/code_rules.py`, vendored with the gates.
- **Still missing:** the notebooks are executed by this repository's own kernel tests
  (`tests/test_notebook_file.py`, `tests/test_notebook_cellpose_*.py`), not yet by the shared
  `tools/gates/notebooks.py` (their cells are rewritten from the release pins at run time);
  `tools/gates/notebooks.py` runs in CI and checks that each is excluded with a reason; the
  Cellpose notebooks have no route-equivalence test (two G10 and two G14 entries).
- **Still missing (S3, one orchestration per task; audit of 6 December 2026, updated by L9):**
  the notebook's folder check now starts from `dataset_check.check_folder` (as
  `validate_dataset` and strict answers do) and then writes check's report with
  `dataset_check.check_findings`; it does not call `validate_dataset` itself, which refuses an
  undescribed folder (the notebook checks the folder before its description exists). Its
  *Check and save* goes through `description_service` (`build_candidate`, `review_candidate`,
  `publish_saved_draft`), the service `register_dataset`'s strict answers use too
  (`publish_answers`); the two differ only in where the answers come from (the saved draft
  under its expected generation, or answers held in memory). Still separate: the combined
  notebook's mask registration (`notebook_mask_register`, cell 5, which declares the masks
  through the app's *Check and save*) and `register_masks`; the Cellpose notebooks'
  segmentation (`segmentation_cellpose_run`) and `segment_dataset`; the command line publishes
  fast mode only (no strict answers file). The run options of every route go through one
  resolver (`run_request.resolve_run_request`: given, else recorded, else default; Python's
  `settings=`, `run --settings`, the notebook's Load settings). The run (`plan_preprocessing`,
  `preprocess_dataset`), the mask check (`check_mask_step`), the tissue masks, the copies, the
  mask conversion and the calibration already share one function with the command line.

## 11. Status (current state, v0.10.0)

- **Released:** v0.10.0 (3 December 2026), a minor release with a breaking change of file
  format: the histogram table is `plane_histograms.parquet`, schema version 6 (Spec ADR 0008),
  with run manifest version 6 (version 5 manifests stay readable, their tables refused with
  `RUN_FOLDER_VERSION` until a run recomputes them); normalization pinned at v0.10.0; the
  wave's entry work in the release PR #612 (the ADR 0007 entry fixes: one allowed value fixes
  only a setting that would be asked, `"all"` for a channel list, the thread setting out of the
  identity, an empty histogram part on a feature output); before it the ADR 0007 entry pieces
  (J2-0), the run-level fits and border rule (ADR 0012), the ADR 0007 codes of `RunInputs.open`
  (#598, in part), `RUN_FOLDER_STALE` touched or changed, the ADR 0011 settings and the
  `settings` command, `declare-masks` (#587) and the `binary_to_instances` axis-order fix
  (#384); and the notebook tests that no longer pip-install (#619). Spec pin unchanged at
  `232fb38`.
  v0.9.1 (27 November 2026), a patch release: the Cellpose and Register fixes of
  the owner's Colab test of v0.9.0 (#574, #579, #580; merged as #582: weights on first use,
  pinned and checked, #577; cell 5's question and wait, #578; folders read on a press only) and
  the fixes of its external review (#584: Cellpose's own downloads refused and a private hashed
  copy loaded, Register bound to the segmented generation and complete only once described, no
  run opened on a folder edit, the DINOv3 code installed with Install Cellpose in the combined
  notebook), and the tifffile 2026.11.26 test fix (#585); normalization stays at v0.8.0, run
  manifest version 5 and the description unchanged.
  v0.9.0 (26 November 2026; the tag's own CHANGELOG dates it 24 November, when it was first
  prepared), a minor release, Stable 1: two notebooks
  (`MorphoBricks_Preprocessing` and `MorphoBricks_Preprocessing_Cellpose`, #441;
  `MorphoBricks_Cellpose` stays until the owner's Colab test), normalization pinned at v0.8.0
  (#471), the Spec pin at `232fb38` (fast mode, ADR 0006; draft file version 4), run integrity
  checked at read and open (#480, #489, #490, #491) and the conversion and publication fixes
  (#400, #447, #448, #467, #482, #488, #497); run manifest version 5 unchanged; released from
  its release branch (tag `v0.9.0` = `669a1f9`, never merged into `main`).
  v0.8.0 (19 November 2026), a minor release because of its breaking entries
  (`imagecodecs` required, codecs without a measured bound refused; no format change): lazy windows (#339,
  `docs/developer/design/lazy-windows.md`) with `window_map` / `map_windows` (#346), the array H&E tissue
  mask `he_tissue_mask_array` (#343), the `max_ram` worker planner (#341), window memory
  estimates as upper bounds (#349, #353, #355) and, from #356 (#357), windows sized from the
  decoded pages, a codec allow-list (`codec_bounds.TIFF_BOUNDED`; other codecs refused with
  `compression_not_bounded`), JPEG decoded by libjpeg alone with no LJPEG fallback, LZW and
  JPEG read with measured bounds, and `imagecodecs` a required dependency; normalization
  pinned at v0.7.1, Spec at `bf68d30`.
  v0.7.0 (17 November 2026), a minor release (new public API and a new report
  field; no format change): the opt-in H&E tissue mask (I1, Spec ADR 0005 BM15):
  `RunInputs.he_tissue_mask` / `preview_he_tissue_mask`, CLI `tissue-mask`, the notebook card
  **Make an H&E tissue mask**, the `he-mask` extra; rule `he_tissue_v1` **provisional** (not
  frozen); the lineage reader selects its schema by `operation` and refuses repeated keys;
  `RunStoppedError` for a stopped run (#322); `RunInputs.objects_read_plan` (#316); the
  notebook's *Tag channels* fast mode and **Images read at once**; `unreadable_planes` naming
  every failed plane (capped at 20 per image in the message, all in the run report's new
  `unreadable_planes` field and the notebook's report view); Spec `v29` reported by its one
  refusal; normalization pinned at v0.7.1, Spec at `bf68d30`.
  v0.6.1 (16 November 2026), a patch release: the fixes of an external audit of
  v0.6.0 (#314: the mask step records exactly the fingerprint it verified; worker parity
  compared on raw bytes, `written_at` the only field of a run's outputs excluded from byte
  identity (the conversion record `.morphobricks-conversion.json` of `convert` has its own
  `written_at` and the copies' `mtime_ns`); the lineage publication described as reader-consistent with rollback; `RunResult.workers` the thread
  pool's capacity) and the notebook's RGB header override checkbox (#313); no format change.
  v0.6.0 (16 November 2026), Spec ADR 0005 steps 2 and 2b (one policy for binary
  masks), a breaking minor release: resolver contract version 3 (`Provenance.mask_conversions`,
  `(mask_id, role)` requests, no Z-stack conversion), `RunInputs.read_objects`,
  `masks.binary.label_binary`, `mask_rules`, `masks.check_object_set`, strict binary at the mask
  step (BM11), the conversion helpers `RunInputs.binary_to_instances` and
  `RunInputs.classes_to_binary` with `mask_lineage.jsonl` (BM12; CLI `convert-mask`, notebook
  card **Convert a mask**), a `binary` check recorded before BM11 refused until the mask step
  runs again (#311); also images read in parallel by worker threads (`RunMode(workers=,
  max_ram=)`, CLI `--workers N|auto --max-ram`; #309), one decode per stored piece for a
  window's channels (#294) and the opt-in decoded-block cache `RunInputs.window_reader` (#304);
  normalization pinned at
  v0.7.0, Spec at `bf68d30`. v0.5.6 (15 November 2026) was a patch release for lazy loading: exact window reads
  of an image (`read_window`) and of a mask (`read_mask_window`, `mask_window_plan`) and a
  pixel-free `plane_shape` (contract section 9.1); no format change. v0.5.5 (14 November 2026)
  was a pin release: the normalization brick pinned at v0.6.1 (v0.5.4, the same day, brought the RGB header override (Spec RH1) and mask-only requests
  on RGB units; v0.5.3, 13 November 2026, pinned normalization at v0.6.0). The
  per-release history is in [CHANGELOG.md](CHANGELOG.md); the milestones PP-0 to PP-13 are in
  [docs/developer/archive/plan-milestones-v0.1-v0.4.md](docs/developer/archive/plan-milestones-v0.1-v0.4.md); the older
  status log of this file is in
  [docs/developer/archive/agents-status-history-v0.1-v0.3.md](docs/developer/archive/agents-status-history-v0.1-v0.3.md).
- **Scope:** 2-D per plane (a Z-stack is refused as `z_stack_not_supported`; since v0.5.2 the
  notebook saves Z-stacks as recorded projections); acquisitions may have different channel
  lists (v0.5.2, Stage 3 S3.3: manifest version 5, histogram table schema version 5; units of
  different image types stay refused); parent-label masks (resolver contract version 2); TIFF and OME-Zarr
  input read directly (the v0.3 TIFF to OME-Zarr export and the `_moved.py` re-exports were
  removed; since v0.5.2 `convert_experiment(store="ome-zarr")` writes recorded OME-Zarr copies);
  optional masks, the mask step and the notebook's **Describe the masks**; named-axis copies
  (`convert`, notebook card; conversion record version 4, v0.5.2); calibration; resumable,
  crash-consistent runs.
- **Command line:** `check`, `run`, `masks`, `calibrate`, `describe`, `convert` (`check`,
  `run` and `masks` need a published description, v0.5.1); `settings` (v0.10.0)
  writes the effective settings.
- **Next:** [docs/developer/roadmap.md](docs/developer/roadmap.md).
- **Not yet verified:**
  - the exact look of the notebook in a real JupyterLab;
  - the optional `jl-hidecode` JupyterLab extension, which keeps code cells collapsed. It
    is mentioned in the user guide but is not a dependency.
