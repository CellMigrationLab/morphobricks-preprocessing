# Preprocessing report as one HTML page, design, 12 December 2026

Status: **proposal for review**, not implemented. Issue
[#573](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/573) (owner request of 26
November 2026). Checked against `morphobricks-preprocessing` branch `claude/gifted-thompson-gwlmul`
(`f24aea6d`), MorphoCoverage `8019a9c`, MorphoBricks-Spec `666be63` and the image QC design
(MorphoFeature `claude/restart-doc`, `docs/restart/archive/notes-2026-10-to-11/designs/image-qc-metrics-2026-11-21.md`).

## 1. Goal

Every route (notebook, Python, command line) writes the same self-contained `report.html` into the
output folder, with the look of MorphoCoverage's report, describing what preprocessing recorded.
The notebook stops being the only place where the checks are drawn. The page is a reading aid: it
adds no check, changes no value and decides nothing.

## 2. Owner decisions taken (12 December 2026)

| Decision | Choice |
|---|---|
| Paths in the page | Relative paths only: images and masks relative to the experiment folder; the experiment, output and masks folders by name only. |
| Mask validation | In the first version: the mask step rewrites the page after it validates the masks. |
| Images | Small vignettes of selected images, within a fixed budget. |
| Image QC metrics | The page must take future metrics without being redesigned (section 8). |
| Visual kit | MorphoCoverage's look: system fonts, its colour variables, light and dark, cards and status chips. |

## 3. What exists today (inventory)

| Element | Notebook | Command line | Python | Recorded in the output folder |
|---|---|---|---|---|
| Run summary, counts, files written | status line and tiles | `run_summary` | `RunResult` | `discovery_report.json/.txt` |
| Errors and warnings | issue cards | `format_issues` | `RunResult.issues` | report issues |
| Intensity warnings | table and what to do | `intensity_text` | `result.intensity.warnings` | as report issues; limits in the manifest |
| Intensity notes (checks not made) | Notes section | `intensity_text` | `result.intensity.notes` | **no** (contract §14 excludes them) |
| Box plots, repeat curves | matplotlib PNG | none | none | **no** (contract §14: notebook only) |
| Channel identity findings | table and what to do | `channel_identity_text` | `result.channel_identity` | warnings as report issues |
| Channel identity: not checked, scatter plot | yes | text only | `.not_checked` | **no** |
| Image QC metrics | none | none | `read_image_qc` | `image_qc.csv`, never shown |
| Mask validation | Describe the masks | `mask_report_summary` | `MaskValidation` | `mask_relationships.json`, `mask_representation.json` |
| Compare groups | on demand | none | `group_summaries` | no (user's choices) |
| Provenance | partly | paths | `read_manifest` | `run_manifest.json` |

`report_view.report_html` already renders `discovery_report.json` as HTML without widgets, and
`preview_render` already turns reduced planes into PNG bytes without matplotlib (per-channel
percentile contrast, flat and non-finite planes shown honestly, RGB composites, mask outlines).
Both are reused.

## 4. Architecture

### 4.1 One renderer, fed only from recorded files

`report_page.build(output_folder, staged=None) -> ReportData` reads the recorded files, and
`report_page.render(data) -> str` turns them into HTML. Both are pure apart from the reads.

- **Inputs:**
  - `run_manifest.json` (settings, limits, versions, `written_at`, files and fingerprints);
  - `discovery_report.json`;
  - `plane_histograms.parquet` and `image_qc.csv`;
  - the published `morphobricks.toml` (replicate IDs, through `run_labels`), when its SHA-256 is
    the recorded one;
  - `mask_relationships.json` and `mask_representation.json` when present.
- **Recomputed checks:** the intensity notes and the channel identity details are recomputed by
  the existing functions (`check_intensities` with the manifest's `intensity_checks`, then
  `check_channel_identity` with its recorded settings). This is what the notebook already does
  after a run. A test asserts that they equal `RunResult.intensity` and `RunResult.channel_identity`
  for the same run.
- **Version drift:** a page rebuilt under another normalization version could disagree with the
  run. So the page states the versions it was rendered with next to those recorded. Where they
  differ, the recomputed sections say so.
- **No other source:** no clock and no session state. The only pixels read are the vignettes'
  (section 6).

Rendering from files rather than from the run's memory costs one read of the histogram table. In
exchange:

- the run and the mask step share one code path;
- `write_report(output_folder)` can rebuild the page of an existing dataset;
- the page can never show something the folder does not record.

### 4.2 Where the page is written

| Writer | When | How |
|---|---|---|
| A completed run | In the publication folder, after `discovery_report.*`, before the commit | Built from the staged files; added to `MOVED_IN_ORDER` (last) and to `replaced_files`. |
| The mask step (`describe_masks`, CLI `masks`, notebook **Describe the masks**) | After `mask_relationships.json` and `mask_representation.json`, under the same lock | Rebuilt from the output folder, written atomically. |
| A later run that removes `mask_relationships.json` | Its own generation | The new page has no validation section, consistent with the folder. |
| Stopped or refused runs, `check` | Not in this version | Later (section 10). |

The page is not recorded in the manifest. It names the manifest SHA-256 it was built from, so
recording it in the manifest would be circular. Issue #573 proposed recording it; this design
does not, and says so in the contract.

### 4.3 Determinism (existing gates)

- **Worker byte identity** (`tests/worker_bytes.py`): every output file is compared byte for byte
  across worker counts. The page holds no workers, timings, memory figures or current time. Its
  date is the manifest's `written_at`. Numbers are formatted with fixed precision. Dictionaries
  are iterated in sorted order. SVG coordinates are rounded to 0.1 px. PNGs come from
  `preview_render.png_bytes` (zlib level 6, no timestamps): identical bytes on one machine; another
  zlib build may compress differently, which the existing gates (same machine) accept.
- **Route equivalence G10** (`tests/test_route_equivalence.py`, vendored gate): every route must
  write the page. It is compared as text with roots and ISO times masked. The manifest SHA-256
  line needs the same test hook as `discovery_report.txt` (test change only; the gate is not
  edited).
- **Output permissions:** the page is mode 0644 like every output; the test's expected names gain
  `report.html`.

### 4.4 Visual kit (copied, pinned)

MorphoCoverage's report code is private and tied to its own objects. A domain-free subset is
copied into `report_page_kit.py`, with a header naming the source commit (`8019a9c`) and files.
Both repositories are MIT, CellMigrationLab.

- **Taken:**
  - the CSS variables, light and dark (`prefers-color-scheme` plus a toggle) and print rules;
  - the system font stack;
  - the layout (sticky contents, cards), status chips, sortable tables, long tables with a
    show-all button, `details` folds, help tooltips and callouts;
  - a minimal script for sorting, show-all and the theme toggle. Its `localStorage` key is
    renamed to `mb-theme`.
- **Not taken:** Plotly, the glossary drawer, the embedded-download store and the lightbox.
- **Later:** a shared kit in MorphoBricks-Spec, copied like the documentation gates, once a third
  package needs it (a cross-repository decision).

## 5. Page content (first version)

The order follows #573: what would break the analysis first, then repeats, then images, then
conditions, then the summary. Every section has a status chip with a word, not a colour only:

- **OK:** checked, nothing found;
- **Please check:** at least one warning;
- **Problem:** at least one error;
- **Not assessed:** the check could not be made, or nothing was there to check.

A check that could not be made is never shown as OK.

0. **Header and At a glance.**
   - The experiment folder name, the date from the manifest, the preprocessing version and the
     manifest SHA-256.
   - One line per section with its chip and a one-sentence answer.
   - A sentence stating what the page is: a record of checks for review, not a decision.
1. **Metadata and description.**
   - Image type, and channels by ID in stored order.
   - Where the axis roles came from.
   - Pixel sizes with their source (header, calibration statement, missing).
   - Projection or conversion records.
   - The errors and warnings of the discovery report other than intensity, channel identity and
     masks.
2. **Do the channels look like themselves?**
   - Findings with what to do, and what was not checked with why (not recorded today).
   - Units of different pixel types not compared.
   - Brightness against contrast as SVG: flagged units circled, possible swaps as arrows from
     the reference.
3. **Biological repeats.**
   - Repeat-shift warnings.
   - The conditions with fewer than four biological repeats, where the shift check could not be
     made, with the rule.
   - Cumulative intensity curves of each repeat, one panel per condition, one tab per channel;
     shifted repeats dashed.
4. **Images.**
   - Image outliers, saturated images, images without spread, channels without finite pixels,
     and the checks not made.
   - Box plots of image medians and high percentiles per condition and repeat, one tab per
     channel. Boxes come from quartiles; individual points are drawn only for flagged images, so
     the page does not grow with the number of images.
   - A sortable table of flagged images, with vignettes (section 6).
5. **Image QC metrics** (section 8).
6. **Masks.**
   - Mask types and paired counts from the run.
   - After validation: each type's declared representation and its verification status, the
     relationships (parents, same objects, ambiguous parents), the hierarchy and the issues.
   - Before validation: "Not assessed: run the mask validation", with the step to run.
   - Vignettes with mask outlines for the sample images (section 6).
7. **Conditions.**
   - Descriptive only: repeats, images, and the median of image medians and high percentiles per
     condition and channel.
   - A visible sentence that nothing here is a statistical test, and that it should be read after
     sections 1 to 6.
   - No pooled comparison choices: those stay interactive in the notebook.
8. **Run summary.** The existing `report_view` content restyled: folders, design, what the run did
   (reused, recomputed and why, resumed, removed, excluded), unreadable planes, files written.
9. **Provenance.** Versions (recorded and rendering), run settings, intensity, channel identity and
   image QC settings, calibration and conversion records, every output file with its SHA-256 where
   the manifest records one.

Every path is relative to its folder. Each folder is shown by its name. Absolute paths stay in
`discovery_report.txt` and the manifest, as today.

## 6. Vignettes ("within reasons")

- **Selection** (deterministic, capped):
  - every image named by an intensity or channel-identity warning, worst code first, then path
    order, at most 24;
  - then one sample per condition and biological repeat (the first image in natural path order,
    labelled "sample", never "representative"), at most 24;
  - at most 48 images in total;
  - the page states the caps and how many images were left out.
- **Plane:** the image's first plane (`t = 0`); for a Z-stack, the middle slice, as
  `read_sample_plane` does. The page states the plane.
- **Reading:**
  - `read_plane(..., preview=True)` reduces a plane over the memory limit (large RGB slides);
    OME-Zarr reads use the chunks it needs.
  - Before any read, the image's fingerprint is compared with the manifest's. A changed image
    gets "not shown: the image changed since the run", never the new pixels.
- **Display:**
  - Reduced to at most 160 px on the long side.
  - Fluorescence: one grey tile per channel, labelled by channel ID, with per-channel percentile
    contrast from that plane (as `preview_render`).
  - RGB: one colour picture.
  - Flat and non-finite planes are labelled, never drawn as zeros.
  - Contrast is for display only, and the page says so.
- **Masks:** when the mask validation has run, the sample vignettes carry each mask type as
  `preview_render.mask_overlay_png` draws it for the declared representation: object outlines for
  `instances`, one colour per group for `parent_labels`, a tint of every non-zero pixel for
  `binary`. A representation that was not declared is never drawn.
- **Budget:** about 4 MB of embedded images. Beyond it, the later vignettes are dropped
  deterministically, and the page says how many.
- **Cost:** at most 48 plane reads per page, so the run reads these images a second time. The run
  summary in the page records the count.

## 7. Notebook, command line and Python

- **Command line:** `run` and `masks` print the page's path after their existing text. Nothing else
  changes.
- **Python:**
  - `RunResult.report_page` (a path, or None for stopped runs) and
    `MaskValidation.report_page`;
  - a new public `write_report(output_folder) -> Path` rebuilds the page;
  - `__all__` updated.
- **Notebook:**
  - The Run step shows a short verdict, the page's path and an **Open the report** control. The
    page is shown in an iframe inside a closed fold, so it is not stored in the notebook file
    until opened.
  - The interactive panels (Compare groups, editable limits) stay for now. They are removed only
    after the page has been used for a release.

## 8. Room for future image QC metrics

The image QC design plans "a notebook card and report section listing images that are outliers
within their condition and biological repeat on focus (`tenengrad`, `correlation_1`,
`local_focus_p10`, PLLS), emptiness (`foreground_fraction`) or unevenness (`tile_mean_cv`), with
thumbnails; flags only". It also lists later metrics:

- background SNR and noise;
- stripe and banding scores;
- bright artefacts;
- near-duplicate and exact-duplicate detection;
- time-lapse and Z-stack profiles;
- PLLS.

So the page is built from small registries rather than fixed sections:

- **`QC_METRIC_INFO`** in `image_qc.py`: for every name in `METRICS`, its family (focus,
  emptiness, unevenness, structure, histogram), plain meaning, direction (higher is sharper,
  emptier, …), unit, and the comparability caveats of contract §19 (same offset; same
  `read_in_blocks`; memory limit).
  - A coverage test fails when a metric has no entry, like the settings coverage test.
  - The image QC section renders every metric of the recorded `qc_version` from this table:
    distribution per condition and repeat (quartile boxes), blank cells with their
    `blank_reasons`, and the comparability caveat.
- **No flags yet.** The first version shows the QC metrics descriptively and flags nothing: no
  QC-metric check exists today, and the page must not invent one. A future check (for example
  robust outliers within condition and repeat) is added as a versioned check with its own codes,
  settings recorded in the manifest and tests. Its warnings then appear through the same section
  registry, with vignettes, without changing the page's structure.
- **Section registry** in `report_page.py`. Each section declares:
  - its key, title and order;
  - the issue codes it owns, so every report issue appears in exactly one section (tested);
  - its status rule and its renderer.
  - A new check or metric family is a new registry entry. An issue code that belongs to no
    section fails a test instead of disappearing.
- **Data model:** `ReportData` is a plain, JSON-serialisable structure. Writing it beside the page
  (`report_data.json`) for other apps is left for later; the structure allows it.

## 9. Contract, documentation and tests to change

- **Contract:**
  - §9.2 (files a run writes or replaces): add `report.html`, and the mask step's rewrite of it.
  - §14 and §14.1: the plots are no longer notebook-only; the page draws them, and records the
    notes and what was not checked.
  - §15 (mask step): it rewrites the page.
  - A new section for the page: inputs, determinism, the vignette rules, relative paths, and not
    recorded in the manifest.
  - §19: the QC metrics are shown descriptively, without flags.
- **Documentation:**
  - Outputs and quality control (the output table, plus a short "Reading the report" part);
  - the user guide's Reference F;
  - Register your dataset ("Check that it worked" points to the page);
  - the changelog.
- **Tests:**
  - the page is byte-identical across workers and across routes;
  - it is self-contained (no `http`, no `src="/`);
  - every value is escaped (folder and channel names with `<`, `&`, quotes);
  - no absolute path appears;
  - every report issue code is in one section;
  - the chips carry words;
  - the recomputed checks equal the run's;
  - vignettes are capped, deterministic, and omitted for changed images;
  - the mask step rewrites the page and a later run removes the validation section;
  - `QC_METRIC_INFO` covers `METRICS`;
  - the output-permission and manifest-digest lists are updated.
- **No new dependency:** standard library and NumPy only. matplotlib stays in the notebook extra.

## 10. Later (not in this version)

- Pages for stopped runs, refused runs and the `check` step (the pre-run report).
- The Cellpose segmentation record.
- QC-metric flags (a versioned check) and the later metrics of section 8.
- Plotly or other interactivity.
- What changed since the previous run.
- `report_data.json` for other apps.
- A shared report kit in MorphoBricks-Spec.
- Retiring the notebook's drawn panels.

## 11. Audit of this plan

| Risk | Finding | Handling |
|---|---|---|
| The page disagrees with the run | Recomputing from files could differ from the in-memory checks | One function each, the same inputs; equality test; versions shown when the renderer's differ from the recorded ones |
| A stale page after a crash | The page is moved after the manifest commit, like the other files | Covered by the existing publication record (`publication.json` replay); the mask step writes the page after its JSON files, atomically, under the lock |
| Vignettes show different pixels from the histograms | The source may change after the run | Fingerprint compared with the manifest before each read; refused images are listed, not drawn |
| Large datasets | Thousands of images, many channels, 65,536-bin histograms | Quartile boxes; points only for flagged images; curves resampled to 256 points; long tables collapsed; image budget |
| Large images (slides) | Whole-plane reads could exceed memory | `read_plane(preview=True)` reduces over the limit; at most 48 reads |
| Privacy | Absolute paths expose user names and folders | Relative paths and folder names only (owner decision) |
| Scientific overreach | A page can look like a verdict | Wording rules: flags only; a check not made is never OK; no tests between conditions; "sample", never "representative" |
| Route identity | The notebook could write a different page | One writer in the run and one in the mask step; G10 compares the files |
| Notebook size | An inline page could bloat `.ipynb` files | Shown only when opened, in an iframe |
| Spec | ADR 0007 rejects extra files in the outputs of downstream tools, not in the preprocessing folder; `RunInputs.open` never lists the folder | No Spec change needed; checked |
| Cost | A second read of up to 48 planes per page | Bounded; reported; measured in the PR (no claim without a benchmark) |

## 12. Questions for review

1. Is rendering from the recorded files (with the recomputation equality test) preferable to
   rendering from the run's memory?
2. Is it right not to record the page in the manifest?
3. Vignette selection: are flagged images plus one sample per repeat, capped at 48, a sound
   default? Should the reviewer be able to change the caps (a setting), or should they stay
   fixed for byte identity?
4. Should the mask step rewrite the whole page, or should the page link to a separate mask page?
5. Is hand-written SVG enough for the first version, or should interactive plots (Plotly, 1.5 MB)
   come first?
6. Should the image QC section stay descriptive until a versioned QC check exists, or should a
   first robust-outlier check be designed now?
7. Anything in the page that could be read as a scientific conclusion it does not support?
