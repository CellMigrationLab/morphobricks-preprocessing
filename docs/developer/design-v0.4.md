> **Historical design, frozen.** Cited across the bricks as "design v0.4 §N". Where it differs
> from the contract or the code, those describe the present.

> **Imported unchanged** from MorphoFeature `claude/restart-doc` (`574073e`, `docs/restart/preprocessing-design-v0.4.md`) on 2026-12-01 under CellMigrationLab/MorphoBricks-Spec#73 (owner decision C1). Code across the bricks cites it as "design v0.4 §N".
> - **§6** (manifest and `RunInputs`): where it differs from [docs/advanced/contract.md §9.1](../advanced/contract.md#91-reading-a-clean-run-runinputs-v040) (the current `RunInputs` contract), the contract wins. The manifest has moved past v2.
> - **§8** (release plan) is historical.
> - **§9** (code standards) is enforced by `tools/code_rules.py`, which is kept identical in every brick.

# Preprocessing design for v0.4 (consolidated)

**Status:** revision 3, 2026-11-01, **frozen**. It includes every finding of `archive/design-audit-2-2026-11-01.md` and the
owner's answers to that audit. It is **frozen once a short re-check confirms the audit's findings are closed**.
After that, change it only for a blocking defect, and record each change at the end with its date and reason.

This file replaces the axes sections of `dedup-decisions-2026-10-30.md`, `axes-redesign-2026-11-01.md` and
`archive/design-audit-2026-11-01.md` wherever they differ. Those files stay as history.

## 1. One step: discover, validate, process

**One entry point.** The API `run_experiment`, the CLI `run` and the notebook run the same code, before and
after segmentation. Masks are optional input. `check` is the same step, stopped after the report; it
writes only the report.

**Order:**
1. Discover.
2. Header checks.
3. Provisional report.
4. Stop on errors.
5. Histograms, with the pixel checks: readability, non-finite pixels, §4 range.
6. Dataset-wide checks.
7. Final report.
8. Publish.

**Modes.**
- **`restart`** is the default. It reuses the rows of unchanged files and processes new or changed ones.
- **`full`** recomputes every row and every check, and reuses no cached row.
- Both keep the user's confirmations: the design file, axis and mask-axis statements, stated calibration
  and image type.
- Both publish atomically, and only on success. Before success nothing is erased; a failed run leaves the
  last good run intact.
- Both list in the report what they reused, recomputed and replaced.
- The only files a run replaces or removes are:
  - `plane_histograms.csv`;
  - `run_manifest.json`;
  - the report files;
  - `mask_relationships.json`;
  - the staging folders.
- Source images, masks and anything else in the folder are never touched.

**When a row is reused.** A row is reused when its file is unchanged (fingerprint) and its roles,
`axes_from` and every setting that changes rows are unchanged: bins, histogram range, robust quantiles,
range-check limit. Anything else is recomputed, and the report gives the reason.

**Every check runs over the whole experiment on every run.** Only the per-plane rows, with their per-plane
range-check entries, are reused. This covers §4 aggregates, non-finite pixels and §11–§15.

**Resume after interruption.** Each file's rows are staged as soon as that file is read, keyed by the row
key above. Publishing stays atomic. At the start of the next run, staged rows that match their file's current
fingerprint and settings are reused, then the staging folder is removed. Staged rows that don't match
are discarded and reported.

**One output folder per experiment.** A later run reuses every recorded input and setting:
- the experiment root, masks folder and exclusions;
- mapping confirmations, mask-axis statements and stated calibration;
- image type and design;
- bins, histogram and intensity settings, and `missing_as_singleton`.

A value given explicitly that differs from the recorded one is used, and the report names the change and
its effect (rows recomputed, or none). Dropping the masks needs `--no-masks`. A v1 manifest in the folder
means no usable earlier results, and is reported.

**Concurrency.** A run holds an exclusive lock file in the output folder, created with `O_EXCL` and
recording the host, process ID and start time. A second run is refused and names the holder. A stale lock
is removed only after the user confirms. `RunInputs` takes a snapshot when it opens and refuses if the table
and manifest don't match.

**No-op runs.** A `restart` that changes nothing leaves the table byte-identical, so brick caches keyed on
its SHA-256 survive.

## 2. Discovery
- **Images:** every image across the supported condition/repeat folder structures (contract §1), TIFF and
  OME-Zarr.
- **Masks:**
  - TIFFs in a masks folder outside the experiment, paired by name (`find_masks`). `_cp_masks` and `_masks`
    are added to the mask suffixes.
  - OME-Zarr `labels/` stay a read-only mask source and are always used when present (no flag). They
    are fingerprinted per label image and left out of the image's own fingerprint.
- The notebook has a masks field, with mask-axis statements per mask type.

## 3. Validation (errors block; warnings don't)

**Existing checks.** Every existing check keeps its current severity:
- folders and names;
- readability, dtypes (mixed dtypes stay an error), non-finite pixels, memory and free disk;
- §11 dataset consistency;
- §12 design: `design_not_confirmed` stops a `restart` that has new unconfirmed repeats, and the report
  says so;
- §13 image type;
- §4 histogram range;
- §14 intensity;
- §15 masks;
- the normalization version.

The one change: **`image_named_as_mask` becomes an error.** Rename the file or exclude it.

**Axes.** `axes_from` takes the values `header`, `confirmed` (images) and `stated` (masks).
- **Named axes that agree:** a success message.
- **Plain stack** (the header names no axes): the user confirms the roles. A confirmation covers only the
  files it was given for. In a later run, a plain stack that is new or changed is listed and must be
  confirmed again. Recorded roles may be offered as the default, but they are never applied without an
  answer. The confirmation is recorded per file and comes with a warning recommending named copies.
  CLI `--axes` is needed only for plain stacks that are new or changed.
- **Y/X swap or other contradiction with the header:** an error, shown as one card. It names the likely
  cause (for example tifffile's `CYX` default for stacks) and offers two fixes: correct the axes, or
  convert (§5). Nothing is ever read transposed or under a contradicted declaration.

**Masks: names and pairing.**
- Each mask pairs with exactly one image and type.
- Unpaired masks, ambiguous masks and names that differ only in case are reported.
- Images named like masks are blocked.

**Masks: content.** Masks are checked **as stored** against the image as read, and are **never** converted
or reordered.
- **Checks:** Y/X and Z/T by role, and size. The dtype comes from the header.
- **Label values** (0 to int32 max) are checked by `RunInputs.read_mask` on every read, and by the
  optional `masks` step. `mask_relationships.json` is invalidated when any mask fingerprint changes.
- **2-D masks on images with one plane, and plain-page masks,** need no statement.
- **A plain-stack mask** gets its axes stated once per mask type (`--mask-axes Cells=TYX` / notebook). A
  statement also covers masks of that type added later; they are checked against the image's roles.
- **A 2-D mask on an image with several Z/T planes** is allowed only when stated for its type
  (`--mask-axes Cells=YX`: one plane shared by every plane), recorded as `stated`. Otherwise it is refused.
- **A mask in another layout** is refused, with a `swapaxes` hint. No option ever applies the swap.

**Calibration (moved into preprocessing in v0.4).**
- **Source per axis.** For each axis (Y, X, Z), the value comes from the header, or is stated by the user
  per experiment, condition, repeat or image.
- **What can be stated:** a size in a supported length unit (the `space_unit` / `to_micrometers` rule), or
  **"pixels"** (deliberately uncalibrated).
- **Storage.** Stated values are kept in `calibration.csv` in the output folder. The run never replaces it;
  it survives `full` and failed runs. Its SHA-256 is recorded in the manifest and checked by `RunInputs`.
- **Recording.** Each axis is recorded with its source: `header`, `stated` or `pixels`.
- **Conflicts.** A stated value that differs from the header is a warning naming the images, and the stated
  value is used.
- **Nothing is guessed.** An image without a value is uncalibrated, and the report says so. A mix of
  calibrated and uncalibrated images keeps its current severity (`missing_pixel_size`, a warning; confirmed by the owner 2026-11-01).
- **Checks.** §11 checks the resolved values. Changing the calibration recomputes no row.

## 4. Report
The report is written on **every** run, including runs that stop. It goes to `discovery_report.json`
plus a readable text version, and is shown in the notebook and CLI. It has `status: stopped | written`
and the SHA-256 of the manifest it describes. Bricks never read it.

It contains:
- the experiment root (and whether it changed), conditions, repeats and positions, with image counts;
- channels with their names; axes with `axes_from`; pixel sizes with their source, or "uncalibrated";
- design and image type;
- mask types: paired, unpaired and ambiguous masks, and images without masks;
- every warning and error, with its action;
- what the mode reused, recomputed and replaced, and why.

## 5. Conversion (the exception path)
- For files with axis errors.
- **Images only**, as named-axis **OME-TIFF** (BigTIFF when large). OME-Zarr output is not offered in v0.4.
- Copies **keep the source file name and folder structure**, so `source_relative_path`, `plane_id` and the
  FOV key stay the same.
- Pixel sizes follow the roles. A relabelled axis gets an unknown scale, never a guessed one.
- **Robust:**
  - `.partial` files;
  - the conversion record is written last, with source and copy fingerprints and relative paths;
  - a warning when a source changes after conversion.
- **After conversion:**
  - the run keeps the same output folder;
  - the recorded experiment root becomes the copy tree, and the report says so;
  - every row is recomputed;
  - the design, image type and calibration are kept.
- The notebook offers conversion only for files with errors; the CLI and API offer it always.
- **The old `convert_tiffs` and `ome_zarr_path` are removed in v0.4.**

## 6. Manifest v2 and the brick interface

**Manifest v2:**
- `files[]`: `roles`, `axes_from`, and pixel sizes per axis with unit and source; `calibration_sha256`;
- masks: `size`, `mtime_ns`, `roles`, `axes_from`, and the shared-2-D statement;
- the lock and staging metadata are not part of the manifest;
- optional `conversion_record_sha256`.

**`RunInputs.open(output, experiment_root=None, masks_root=None)`:**
- refuses v1 manifests;
- checks the table's and design's SHA-256 against the manifest;
- checks each file's fingerprint when it is opened and again when it is read.

It gives:
- `fovs()`: the FOV key, `plane_id`s, roles, channel names, dtype and `significant_bits`, from the
  manifest and never parsed;
- `pixel_sizes(fov)`: the value with unit and source, or unknown;
- `read_plane(fov, z, t)` (CYX), and `read_image(fov)` (TZCYX, lazy);
- `mask_types()`, and `read_mask(fov, type, z=None, t=None)`: the recorded pairing only, read by
  preprocessing's reader with `check_labels`, and a stated shared 2-D mask for any plane;
- `histograms()`, `design()` and `image_type()`.

**Bricks:**
- take no axis or calibration arguments for file runs, and never transpose;
- call no `find_masks`, `discover_experiment` or `position_id` for file runs;
- for in-memory arrays, keep a canonical-only layout argument (Y before X, no swaps);
- have no standalone exceptions: without a clean run, a brick refuses and gives the preprocessing command.

**Superseded in the bricks:**
- CellPatcher `image_axes`/`mask_axes` for file runs, `image_read_transposed`, its own `find_masks`
  pairing and its name parsing (`ids.py`);
- MorphoFeature's run-file axes and calibration, its FOV-table pixel-size columns, and `inputs.read_transposed`;
- MorphoRelate's own mask pairing and its calibration config;
- fiberfeatures' `spacing_cols`;
- the brick-side swap refusals;
- `check_declared_axes`/`declared_axes_transposed`: **removed in v0.4** (their swap-accepting meaning contradicts v0.4).

**Breaking:**
- mixed dtypes in MorphoRelate projects must be re-saved to one type;
- every v1 run must be redone.

## 7. Related decisions kept
- Labels are int32 (D-b).
- fiberfeatures `channels=` is built with this redesign: chosen by name, all channels by default.

## 8. Release plan (owner, 2026-11-01; from `plan-structure-audit-2026-11-01.md`)
Everything ships in v0.4.0, including resume and OME-TIFF conversion.

**preprocessing PRs, in order:**
- **PP-0:** tooling (code rules with a baseline) and removing duplicates, with no behaviour change.
- **PP-1:** #64, the axis check.
- **PP-2:** removals (`convert_tiffs`, `zarr_export`, the shims, the old axis functions).
- **PP-3:** split `run.py`.
- **PP-4:** manifest v2, `Fingerprint`/`RowKey`, per-file confirmation.
- **PP-5:** masks.
- **PP-6:** `RunInputs`, picklable, with contract tests, plus a `testing.make_clean_run` helper. **Tag v0.4.0rc1** after this PR.
- **PP-7:** modes, lock and report.
- **PP-8:** calibration.
- **PP-9:** split `notebook_ui.py`.
- **PP-10:** notebook cards.
- **PP-11:** OME-TIFF conversion.
- **PP-12:** staging and resume.
- **PP-13:** docs and the migration guide.

The old `claude/axes-convert` branch is abandoned. `claude/axes-discovery` is rebuilt into PP-4, PP-5 and PP-7.

**CellPatcher v0.2.0:** CP-1 (reading through `RunInputs`), CP-2a/b (file runs, removals, a new run-config version that records the manifest SHA), CP-3 (notebooks, docs, installers). **Tag v0.2.0rc1** after these.

**Bricks:** one PR each, pinned to both rc tags and including the migration, merged in this order: MorphoObjects, MorphoEmbed, fiberfeatures, MorphoRelate, MorphoFeature (last).

**Gate before the final tags:** a local test across all bricks (preprocessing run → CellPatcher → every provider through MorphoFeature), then the round-2 data-flow audit on the release candidates.

**Then the final tags:** preprocessing v0.4.0, then CellPatcher v0.2.0, then the bricks in the order above, then the matrix runner.

## 9. Code standards (all MorphoBricks repos, owner 2026-11-01)
- **Size:**
  - files at most 600 lines;
  - functions at most 60 executable lines;
  - complexity at most 15 (C901);
  - at most 8 parameters;
  - at most 50 statements.
- **Annotations:** every function, private and nested ones included (ANN), with `from __future__ import annotations`.
- **Docstrings:** NumPy style for public names, and at least an imperative line for private functions over 10 lines.
- **Layers:** each module is one of `pure`, `io`, `ui` or `orchestration`. Pure modules do no I/O and no UI; UI modules don't compute.
- **Ownership:** maths lives in its owner repo (normalization, preprocessing or CellPatcher; the bricks keep only their own algorithms). `RESERVED_NAMES` fails any copy outside the owner.
- **Enforcement:**
  - each repo's `tools/check.py` runs `tools/code_rules.py`, a copy of the shared file kept identical by a SHA-256 test;
  - a baseline that may only shrink, plus a `# noqa` count ratchet;
  - CI where it exists.
- **Embedding API:** preprocessing's `PreprocessingNotebook` and `notebook_style` are a declared, tested embedding API (MorphoRelate uses them).

## Change log
- 2026-11-01 (owner): a file whose **own header** names X before Y (for example OME/ImageJ `ZXY`) is still read and reordered to canonical Y-before-X, because the metadata names the axes. That is exact, not a guess. `RunInputs.read_plane`/`read_image` return canonical order the same way. Only *confirmed* (plain-stack) X-before-Y and header contradictions are refused.
- 2026-11-01 owner answers during PP-5: `mask_without_image` stays a warning. A plain-stack confirmation with X before Y is refused (nothing is read transposed; save again or convert). Tests are exempt from the annotation rule. Breaking old `PhysicalSizes` pickles is accepted (noted in the migration guide).
- 2026-11-01 revision 4: release plan (§8) and code standards (§9) from the plan-structure audit; old axis functions removed in v0.4.
- 2026-11-01 revision 1: consolidated.
- 2026-11-01 revision 3: re-check edits (calibration per axis and scope, `pixels`, `calibration.csv`; staged-row reuse; wording). **Frozen.**
- 2026-11-01 revision 2: audit 2 findings B-1 to B-3, M-1 to M-9 and the minor items; owner answers on
  resuming, shared 2-D masks, mixed dtypes, moving calibration into preprocessing, dropping `convert_tiffs`
  and keeping `labels/`.
