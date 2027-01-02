# Architecture of the preprocessing brick

This page describes how `morphobricks_preprocessing` is built today: which package owns what, the
stages from an experiment folder to a registered dataset, the principal modules of each stage, and
how the Python, command-line and notebook routes share one core. It is for developers and coding
agents maintaining the package.

It names principal modules only. Each module's docstring is the detailed reference; the
guarantees a consumer may rely on are in the [contract](../advanced/contract.md); the public
Python surface is in [python.md](../advanced/python.md) and the commands in
[cli.md](../advanced/cli.md). Work still to do is in the [roadmap](roadmap.md). MorphoBricks-Spec
ADRs are cited by number.

## 1. Overview

```text
            Python                     CLI                          Notebook
     (workflow.py, dataset_*)   (cli.py, cli_*.py)        (notebook_ui.py, notebook_*.py)
              |                         |                               |
              +------------- thin routes (layer "ui") -----------------+
                                        |
        orchestration: dataset_scan  dataset_describe  dataset_check  dataset_run
                       description_service  run_request  dataset_masks  dataset_tissue
                       dataset_field  dataset_open_image  dataset_folder
                                        |
   +------------------------------------+---------------------------------------------+
   | 1 scan/describe   scan_dataset, describe_dataset        nothing written           |
   | 2 publish         register_dataset -> morphobricks.toml (+ experiment_design.csv) |
   | 3 validate        validate_dataset -> discovery_report.json (headers only)        |
   | 4 plan            plan_preprocessing                     nothing written          |
   | 5 preprocess      preprocess_dataset -> run.run_experiment -> one generation      |
   |                   (plane_histograms.parquet, image_qc.csv, run_manifest.json, ...)|
   | 6 masks           register_masks, validate_masks -> mask_relationships.json       |
   | 7 open            RunInputs.open  -> downstream bricks                            |
   +----------------------------------------------------------------------------------+
                                        |
          core: discovery, metadata, axes, planes, windows, masks, image_qc, manifest
                                        |
          morphobricks_normalization: histograms, table format, pooling, intensity checks
```

Every route reaches the same orchestration function for a task, and the orchestration calls the
same core. A route collects answers and shows results; it computes nothing of its own.

## 2. What preprocessing owns, and what normalization owns

`morphobricks_normalization` is a pinned dependency (see `pyproject.toml`) and owns the maths and
formats shared with later bricks:

- histogram semantics and binning (`histogram`, `dtypes`, `ranges`: `PlaneHistogram`,
  `histogram_with_range_check`, `HistogramSettings`, default bin counts);
- the plane-histogram table: its records (`records.PlaneRecord`), its format and schema version
  (`table_format`) and its Parquet writer and reader (`parquet_io`, Spec ADR 0008);
- image summaries, pooled histograms and the intensity checks with their findings and
  statistics (`summaries.image_summaries`, `checks.intensity_checks`,
  `IntensityCheckSettings`);
- the colour maths the H&E tissue rules name (`stain`, the `histology` extra).

Preprocessing owns everything around those: finding and describing the experiment, reading
image headers and pixels, checking axes, calibration and masks, computing each plane's histogram
**by calling normalization**, measuring the image QC metrics in the same pass, recording what it
read, and publishing the run folder that every later brick opens. `intensity` is
thin: it calls normalization's summaries and checks on the table and turns the results into the
brick's report; no histogram or intensity statistic is reimplemented here. `channel_identity`
compares those summaries and the image QC of each channel between the repeats.

## 3. Layers

`pyproject.toml` (`[tool.morphobricks.code-rules.layers]`) assigns every module one layer, and the
ADR 0014 gates enforce it:

- **pure**: no I/O and no UI (for example `axes`, `axis_check`, `image_qc`, `projection`,
  `mask_pairs`, `run.phases`);
- **io**: reads or writes files (`manifest`, `entry_record`, `image_qc_table`, `settings`);
- **orchestration**: ties the others together (`dataset_*`, `run.pipeline`, `run_request`);
- **ui**: `cli*.py` and `notebook*.py`; they may not import `numpy`, `pandas`, `scipy`,
  `tifffile`, `zarr` or `pyarrow` (`[wrappers]` in `tools/gates_register.toml`).

Importing the package is inert: Cellpose, `torch`, scikit-image and normalization's `stain`
module are imported only inside the functions that need them.

## 4. Stages from discovery to a registered dataset

`workflow` (`src/morphobricks_preprocessing/workflow.py`) gathers the public names of the
dataset workflow in one place, and its docstring tables what each step reads and writes. The
stages are:

| Stage | Public function | Principal modules |
|---|---|---|
| Scan | `scan_dataset` | `dataset_scan`, `discovery`, `draft`, `description_reconcile` |
| Describe | `describe_dataset` | `dataset_describe`, `dataset_strict`, `fast_answers` |
| Publish | `register_dataset` | `description_service`, `run.description_file`, `design_derive` |
| Validate | `validate_dataset` | `dataset_check`, `run.preflight`, `run.check_step` |
| Plan | `plan_preprocessing` | `dataset_run`, `run.planned`, `run.recorded`, `run_request` |
| Preprocess | `preprocess_dataset` | `run.pipeline`, `run.steps`, `run.rows`, `run.resume` |
| One new image (experimental) | `register_field` | `dataset_field`, composing the stages above, with `field_source`, `field_files`, `field_fit` and `field_masks`; `field_segment` makes its masks; `field_session` for one image after another, with `run.image_reads`; `live_images` reads the images so far, `live_checks` makes the messages about each, `live_limits` holds the limits that leave one out |
| One call for a form or a viewer | `prepare_open_image`, `prepare_folder` | `dataset_open_image` and `dataset_folder`, both over `dataset_prepare`, composing the stages above; `open_image_files` writes the pixels, `prepare_names` the names |
| Open | `RunInputs.open` | `run_inputs`, `run_inputs_resolve`, `sources`, `unrecorded` |

`run.preflight` is pass 1 (folders and headers, no pixels) and `run.run_experiment` is pass 2;
both live in the `run` package (`src/morphobricks_preprocessing/run/`).
`run_experiment` is one step in a fixed order: discover, header checks, provisional report, stop
on errors, histograms with the pixel checks, dataset-wide checks (intensity, channel identity),
final report, publish. It holds the output folder's lock throughout.

Every route refuses an output folder without a published description, with one code,
`A_DESCRIPTION_REQUIRED` (`required_description`, Spec ADR 0002 AR10).

## 5. Scientific descriptions and their publication

The experiment description `morphobricks.toml` (Spec experiment-v1) is the source of every
scientific fact a run uses: condition, repeat and channel IDs, references, pairings, image type,
comparability and declared masks. Nothing is guessed from names.

- **Draft.** `draft` holds what discovery can say before the user answers: proposed IDs, the
  default pairing and every open question. A draft is never read as a description. The notebook
  saves its answers in `morphobricks.draft.json` (`run/draft_file.py`, `draft_answers`,
  `draft_format`), which records the base SHA-256 of the published file and the pinned Spec
  commit.
- **Answers.** A Python caller gives either `FastStatements` (fast mode, Spec ADR 0006: one
  channel layout for the experiment) or strict per-acquisition `DraftAnswers`
  (`dataset_strict`). Reopening a published file turns it back into answers
  (`published_answers`); removed folders need a `Removal`, and changed image counts a
  `recorded_on` date given by the caller. Nothing reads the clock.
- **Candidate, confirmation, publication.** `description_service` is the one service behind the
  notebook's *Check and save* and Python's strict answers: `build_candidate`,
  `review_candidate` (the candidate checked on its exact bytes,
  `description_candidate.check_candidate`), then `publish_saved_draft` (notebook) or
  `publish_answers` (Python).
- **The one writer.** `run.description_file.publish_description` writes the file under the
  output folder's lock: it refuses a symbolic link, checks the base SHA-256, writes with the
  canonical writer (`description_write`), reads the exact bytes back with the strict reader,
  appends `morphobricks.records.jsonl` and derives `experiment_design.csv` (an output only,
  ADR 0002 AR11). It is all or nothing.
- **Reading.** `description_file.read_description` is every consumer's entry point; the strict
  reader is `description_read` with its phases (`description_structure`,
  `description_identity`, `description_semantics`, `description_warnings`), and the model is
  `description`. Nothing is converted, defaulted or repaired.

## 6. Validation, axes and calibration

- **Issues.** Checks return `validation.ValidationIssue` objects: an error blocks, a warning is
  reported (contract §8). Refusals of shared Spec rules have one constructor each
  (`mask_rules`, `run_folder_errors`, `entry_errors`).
- **Headers.** `metadata` inspects TIFF headers without reading pixels (`inspect_image`,
  `inspect_images`), with `zarr_input` for OME-Zarr (`zarr_batches` reads a large plane a few chunks at a time, `zarr_damage` names a damaged one,
  `zarr_missing` counts its chunks with no file, #739), `frame_intervals` for the time between
  frames (`frame_times` reads OME `DeltaT`, #749), `tiff_axes` and `ome_header` for the axes
  and channel names the metadata states, `physical_sizes` for OME, ImageJ and OME-NGFF pixel
  sizes, and `svs_slide` for the Aperio SVS baseline rule and `MPP` (contract §2). Shared
  with the bricks (contract §16): `pixel_shapes` (square pixels from a run's recorded sizes, D4,
  B1, B2) and `fov_calibration` (the calibration a provider is given for one image). `dataset` checks the folder balance and repeats (contract §11).
- **Axes.** `axes.AxisMapping` is prefilled from the axes the metadata names and confirmed by the
  user for the experiment; `axis_review.review_axes` resolves it per file and
  `axis_check` reports disagreements with the header. `dataset_run.resolve_axes` decides the
  roles a run uses: given, else recorded, else those every image's metadata names, else the user
  must state them. Images whose axes are wrong or unnamed are copied with named axes by
  `conversion` (`convert`), never reinterpreted in place.
- **Image type.** `image_type` reviews fluorescence versus RGB; the declared type is the
  description's.
- **Calibration.** `calibration` resolves each image's pixel size per axis from its header or
  from `calibration.csv` in the output folder, which the user writes with
  `run.calibrate.update_calibration` (`calibrate`); a run reads it and never writes it. An axis
  with no size stays uncalibrated, never guessed.
- **Folders.** `folder_rules`, `links` and `mounts` refuse overlapping experiment, masks and
  output folders, links leaving the walked folder and mount points; `run/output_guard.py`
  applies them before anything is written.

## 7. Reading images and windows

- **Planes.** `planes` reads the 2-D planes of a TIFF file or an OME-Zarr image under the
  confirmed mapping, one TIFF page or one OME-Zarr plane at a time, never a whole volume. A
  plane whose working memory is over `memory_limit` (default 1 GiB) is read in blocks of rows
  (TIFF strips or tiles through `tiff_pieces`), with identical histograms; `plane_binning`
  estimates the cost. `plane_memory` counts what a TIFF read holds besides its pixels (the
  block before, a piece's decoded copies, the header); a read with no histogram counts it all.
- **Codecs.** `codec_bounds` names the compressed TIFF codecs whose read memory is measured; the
  bounded readers refuse any other codec from the header, before a pixel is read.
- **Windows.** `windows.read_window` reads an exact half-open rectangle of one plane (Spec ADR
  0004), decoding only the strips, tiles or chunks it covers (`window_tiff`, `window_source`).
  `window_reader.WindowReader` shares decoded pieces between windows through
  `block_cache.BlockCache`; `window_map` maps a function over windows in threads, results in
  window order; `window_memory` bounds a read's working memory; `window_chunks` names OME-Zarr
  stores whose chunks are too large for windowed reads. The design is
  [lazy-windows.md](design/lazy-windows.md). Consumers reach windows only through
  `RunInputs` (`run_inputs_window`).
- **Statistics for other bricks.** `run_inputs_statistics` is the only way a consumer reads
  histogram and QC rows (`histograms`, `image_qc`), and the only place that refuses them for a
  volume. `for_image` gives a worker one image's rows. `run_inputs_planes` reads whole planes and
  never chooses a slice of a Z-stack.
- **Workers.** `run/workers.py` decides how many images a run reads at once, each image in one
  thread: `workers` (an integer or `"auto"`) and `max_ram`. By default it is
  `"auto"` under half the memory available when the run starts, and one image at a time when the
  largest has fewer than 4 million pixel values or when that memory is unknown or too small; an image
  whose estimate exceeds a cap you give is refused (`image_over_max_ram`). Workers are operational:
  they enter no key, manifest or table, and `run/execution.py` records them separately in
  `run_execution.json`. The memory figures come from `memory_figures.process_memory`, shared with the bricks
  (contract §16).
- **Viewing.** `image_view` and `preview` read planes for display only.

## 8. Histograms and image QC

`run/rows.py` computes the table's rows, one per XYC plane (every channel at one Z and T), with
`morphobricks_normalization.histogram.histogram_with_range_check` and the bin count from
normalization's `dtypes`. In the same pass `image_qc` measures each channel's QC metrics (Otsu
share, entropy, focus measures, neighbour correlation, tile variation; `image_qc_sums` for a
block, `image_qc_seams` for the pairs across block edges, `image_qc_moments`), written to
`image_qc.csv` by `image_qc_table` and recorded in the manifest by `image_qc_record` (contract
§19). The values do not depend on the blocks (`plane_blocks`) a plane is read in. An undefined
metric is blank, never zero.

From the same blocks `illumination.TileMeans` reduces each channel to 64 x 64 tile means;
`run/light_step.py` compares them within each biological repeat for uneven light and fixed shadows
(`illumination_data`) and puts the result in the run's report (`illumination_text` words it;
`report_page_illumination` is its cards, one among the first and one beside the repeats; its pictures are the last left out).
Design: [illumination-check.md](design/illumination-check.md).

From another reduced image of about 512 pixels, `image_points.spots` takes the bright spots of one
channel (`run.spot_stain` chooses it from a sample). A run keeps both for each image
(`small_copy.SmallCopy`, staged with its rows). They tell images that show one field, or a part of
it: `image_points` matches the spots, by groups of four after NucleiSky, `image_twice` compares the
small copies where an image has too few spots or nothing moved, and `run/twice_step.py` also reads the few images
with equal histograms to find turned or mirrored copies. Both go into the run's report. For films
`image_moves` follows the small copies from time point to time point; for kept Z-stacks `plane_series`
measures each slice during the read check. `run/series_step.py` records both (`slices_and_time`), and
`report_page_slices` and `report_page_moves` make the findings. In a run of kept Z-stacks of one depth, the read check
also adds up the slices of one time point; `run.rows.measured_planes` measures the sum as a plane image, and
`stack_sum` keeps the values in the run's report and gives them to the page. The other
checks of single images need no pixel and are made from the recorded outputs: `image_focus`,
`image_groups` (unlike the others of the repeat: the values of `image_unlike`, made with the run's warnings),
`image_channels` (also for `live_checks`) and `image_outlines`. `image_checks.image_checks` runs
them all; each gives a `CheckResult` (`image_checks_model`), which `image_checks.finding` words as a
card and a finding.

After the rows, `intensity.check_intensities` and `channel_identity.check_channel_identity`
compare images, repeats and units from normalization's summaries (and the image QC rows); they
change no row.
`signal_checks` then looks at the part that holds the signal (saturation of the pixels above the
threshold; for colour images, the tissue by `he_tissue_share`, with the tissue rule's constants on
the histograms) and records its values in the run's report (contract §14.2).

## 9. Masks

Masks are optional label images in a masks folder outside the experiment, one subfolder per
mask type mirroring the experiment's folders (contract §15). There are four separate steps:

1. **Find or make them.** `masks` (package) finds and header-checks them (`find_masks`);
   `mask_checks` compares their Y, X and planes with the image's by role.
2. **Register them.** `dataset_masks.register_masks` (`declare-masks`) declares each mask type's
   representation (`instances`, `binary` or `parent_labels`, never inferred) in the description
   through `mask_declare.declare_masks`; `ignored_masks.toml` lists skipped types.
3. **Record them.** Preprocessing runs again; the manifest records each mask's fingerprint and
   roles (`mask_record`).
4. **Validate them.** `dataset_masks.validate_masks` (`masks`) runs
   `run.mask_step.prepare_mask_step` and `check_mask_step`, which reads every mask once
   (`mask_scan.scan_masks`), checks binary representation file-wide
   (`mask_representation`, ADR 0005 BM11), counts relationships between types (`mask_pairs`) and
   writes `mask_relationships.json` and `mask_representation.json` under the lock.

Derived masks:

- **Conversion.** `dataset_mask_convert.convert_masks` (`convert-mask`) uses
  `RunInputs.binary_to_instances` and `classes_to_binary` (`mask_conversion`), each file with its
  line in `mask_lineage.jsonl` (`mask_lineage`). That publication is reader-consistent with
  rollback, not atomic like a run's generation.
- **H&E tissue masks.** `dataset_tissue.generate_tissue_masks` (`tissue-mask`) writes one `uint8`
  region mask per RGB image with a fixed, provisional rule (`he_tissue_rule`,
  `he_tissue_mask`; ADR 0005 BM15), compressed with its `purpose` (`he_tissue_file`; ADR 0015
  I3), its reuse checks in `he_tissue_reuse` and its inspection folder in
  `he_tissue_inspection` (I1, I2), and needs the `he-mask` extra; `he_tissue_array` applies the
  rule to an array with no run. Design: [he-tissue-mask.md](design/he-tissue-mask.md).
- **Cellpose (optional).** Cellpose is not a dependency. `segmentation_handoff` gives a
  segmentation tool the images by channel ID and writes its masks (`segmentation_mask_stack`
  checks the labels and builds a time-lapse's `TYX` mask one plane at a time, #744);
  `segmentation_left_over` reports what a killed run left, never deleting it (#760);
  `segmentation_cellpose*`
  load a pinned model on the named device with no silent substitution, and
  `segmentation_record` keeps `segmentation_record.json`. `dataset_segment.segment_dataset` is
  the headless batch; `cellpose_install` and the `notebook_cellpose*` modules serve the
  Cellpose notebooks.

## 10. Output publication

A run's outputs (`plane_histograms.parquet`, `image_qc.csv`, `experiment_design.csv`,
`run_manifest.json`, `run_execution.json` and the report files) are one **generation**,
published by `run/generation.py` (contract §9.4):

1. The generation is written into `.publish/` and flushed, then the publication record
   `.publish/publication.json` names every file with its SHA-256 and the files it removes.
2. **Commit:** the new `run_manifest.json` replaces the old one with one `os.replace`, and the
   folder is flushed. Before this nothing in the output folder has changed.
3. The other files are moved into place and `.publish/` is removed.

A generation is committed exactly when its manifest has left `.publish/`. Whatever takes the lock
next first finishes a committed publication or discards an uncommitted one
(`finish_publication`). `RunInputs` reads each file by the SHA-256 the manifest names, so it never
sees two generations mixed.

- **Lock.** `run/lock.py` (on `lock_file`) creates `.morphobricks-preprocessing.lock` with
  `O_EXCL`, naming its holder; a second writer is refused at once, and a stale lock is removed
  only after the user confirms it.
- **Restart and reuse.** `run/modes.py` has `restart` (the default: reuse the rows of unchanged
  files) and `full`. `fingerprint` defines "the same file, read the same way"; `run/reuse.py`
  decides which earlier rows are reused, and with `verify_content` (on by default) the row key
  includes each image's content SHA-256 (`source_content`).
- **Recorded inputs.** `run/recorded.py` takes every input a run is not given from the earlier
  run in the same folder; `run_request.resolve_run_request` resolves the settings for every route
  (given, else recorded, else `defaults.toml`, Spec ADR 0011, `settings`).
- **Recovery.** `run/staging.py` stages each file's rows in `.staging/` as soon as it is read, so
  an interrupted run resumes them (`run/resume.py`) under the same row key. A file that changes
  during the run is never published (`source_changed_during_run`).
- **Manifest.** `manifest` (with `manifest_files`, `manifest_fields`, `manifest_versions`,
  `manifest_volume`, `manifest_checks`, `manifest_closed`) records the labels, axis roles, each image's size, pixel
  sizes and their source, settings, package versions, each file's fingerprint, the description's
  digests, the table's digests and the run's warnings. Only version 8 is written and
  read; a key it does not know is refused.
  A run of an older version is replaced by the next run, with a warning.
- **Report.** `discovery_report` writes `discovery_report.json` and `.txt` on every run,
  including runs that stop; a stopped run writes only its report.

## 11. `RunInputs` and the downstream handoff

`run_inputs.RunInputs` is how every other brick reads a run (contract §9.1, Spec ADR 0007):

- `RunInputs.open` refuses a folder without a published description, an unsupported manifest,
  outputs whose SHA-256 differs from the manifest's, images or masks changed or gone, and files in
  the experiment the run neither recorded nor excluded (`unrecorded`). With `verify_content` it
  hashes every image and mask once.
- Every later read checks the file's fingerprint again (`sources.check_sources`).
- `resolve_request` (`run_inputs_resolve`, `run_inputs_request`) is the one interpreter of the
  description for an analysis run: the images and Z planes covered, with their record
  (`run_inputs_scope`), channels by canonical ID per image, masks by declared ID and role, and
  refusals (`run_inputs_refusals`) such as `A_SCOPE_INCOMPLETE`, `A_MASK_UNCHECKED` and
  `A_MASK_NOT_INSTANCES`.
- Reads: `read_plane`, `read_window`, `window_reader`, `read_mask`, `read_mask_window`,
  `read_objects`, `histograms`; repeat groups come from the description, not from
  `experiment_design.csv`.
- A brick's own entry output (`<run folder>__<brick_id>`) is recorded and published by
  `entry_record` and `entry_publish` (`morphobricks_entry.json`, ADR 0007), with its settings
  from `entry_settings`; `entry_defaults` lists the defaults it used.

`RunInputs` is picklable: it holds paths and the records read at open.

Bricks render their inspection thumbnails with `inspection_render` (with `inspection_reduce`),
pure modules that reduce arrays or windows read through `window_reader` and write 8-bit PNG
bytes (contract §23, Spec ADR 0015 I1c; `inspection_key` adds a legend and a caption; `inspection_display` draws pictures that are
not inspection files, the report page's, contract §23.1); they read and write no file themselves. Their orchestration
writes the `inspection/` folder and `inspection.json` with `inspection_output.InspectionWriter`,
against the inventory `entry_declaration` reads from their `entry_settings.json`
(`inspection_inventory`; contract §24); `inspection_append` adds one image's to a folder written
image by image (`tissue-mask`).

## 12. Routes: Python, CLI and notebook

Spec ADR 0014 requires one core, one orchestration per task and thin routes. Here:

- **Python** calls the `dataset_*` functions exported by `workflow` (and `RunInputs`).
- **CLI** (`cli.py`, entry point `morphobricks-preprocessing`) parses arguments and prints.
  `describe` calls `dataset_scan.scan_dataset` and `dataset_describe.describe_fast`; `check`
  calls `dataset_check.validate_dataset`; `run` (`cli_run`) calls `dataset_axes.resolve_axes`,
  `plan_preprocessing` and `preprocess_dataset` with the settings resolved by
  `run_request.resolve_run_request`; `masks` calls
  `run.mask_step.prepare_mask_step` and `dataset_masks.check_mask_step`; `declare-masks`,
  `tissue-mask`, `convert-mask`, `calibrate`, `convert` and `settings` call
  `register_masks`, `generate_tissue_masks`, `convert_masks`, `update_calibration`,
  `convert_experiment` and `settings`.
- **Notebook** (`notebooks/MorphoBricks_Preprocessing.ipynb`) calls only `notebook_ui`, whose
  `PreprocessingNotebook` shows the seven steps of `notebook_steps` through `notebook_stepper`.
  Its Z-stacks card (`notebook_z_stacks`) takes what it says from `z_stack_service`, whose cost is
  the arithmetic of `volume_estimate`.
  The folder check starts from `dataset_check.check_folder`, *Check and save* uses
  `description_service`, the run step (`notebook_run`) calls `plan_preprocessing` and
  `preprocess_dataset`, the mask step `check_mask_step`, and the tissue-mask card
  `generate_tissue_masks`.

Known differences remain: the notebook's folder check does not call `validate_dataset` (which
refuses an undescribed folder); the combined Cellpose notebook registers masks through
`notebook_mask_register` rather than `register_masks`; the command line publishes fast mode only.
`tools/gates_register.toml` and its baseline record the open ones.

The gates are the Spec's shared tool, vendored byte for byte in `tools/gates/` (never edited
here; see its README) and pinned in `tools/gates.PIN`. `tools/gates_register.toml` names the math
homes, constants, wrappers and routes; `tools/gates_baseline.json` holds the known exceptions and
may only shrink. `tests/test_route_equivalence.py` (G10) checks that every route writes the same
outputs. `python tools/check.py` runs the gates; see [development.md](development.md).

## 13. The HTML report

Each completed run publishes `report.html`, one self-contained page of 19 questions in the design's reading order
([html-report.md](design/html-report.md), contract
§9.5):

- `run/report_step.py`: `write_run_page` writes the page into `.publish/` from what the run holds
  in memory, so it moves with its generation; a page that cannot be built becomes
  `report_page.failure_page` and the publication goes on. `refresh_page` rewrites it after the
  mask step, under the lock.
- `report_page_model.PageInputs` holds everything one page shows, all of one generation;
  `report_page.render_report` renders it. `report_page_sections` holds the one table of the 19 questions
  (`SECTIONS`): what draws each, its warnings and its notes. `report_page_card` draws every section the same
  way, `report_page_coverage` counts what was looked at, `report_page_actions` makes the findings (in the order of
  `report_page_causes`). The parts are in `report_page_experiment` (images, files, channels, steps),
  `report_page_alike` (repeats, conditions) with `report_page_repeat_map` (both maps) and `report_page_strips`
  (the images of each repeat), `report_page_illumination`, `report_page_images` (focus, signal,
  unlike, twice), `report_page_film_checks`, `report_page_volumes`, `report_page_masks`, `report_page_outlined`
  and `report_page_together`
  (objects, tissue). `report_page_decided` plots the value that decides in a check with its limit, `report_page_number_map` and
  `report_page_unlike` numbers in shaded squares, `report_page_measures` the other measures. `report_page_pair` draws the images any check names; `report_page_example` chooses the
  representative image, never one of those `report_page_single` names while there is another, `report_page_shots` and `report_page_mask_shots` the other pictures, and `report_page_pictures` reads them (a Z-stack as its
  maximum projection: `report_page_whole`). The plots are in
  `report_page_svg`, the figure legends in `report_page_legends`, the shared kit in `report_kit*.py`. The words are
  in `report_text/*.toml`, read by `_report_text.texts` (AGENTS.md, section 7). The vendored plotly bundle is in
  `report_assets/`.
- `report_findings` turns the warnings into data, with the page's texts on what was not checked. `run/report_step.py` writes it beside the page (`report_findings.json`), and
  `RunInputs.report_findings` (`run_inputs_findings`) reads it; `pass_findings_on` there writes it into a brick's output.
- The page holds no clock, worker count, duration or absolute path, so it is deterministic.

`report` is the plain-language summary the CLI and the notebook show; it reads no image and
writes no file.
