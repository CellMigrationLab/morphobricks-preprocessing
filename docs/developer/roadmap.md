# Preprocessing roadmap

Unfinished work only. [Stable 2](#stable-2-owner-2026-12-12) comes first: it is the version
preprocessing should then stay at for a while. After it come the quick quality checks and the
one open part of the experiment schema. Finished work is in the changelog; earlier plans are in
the [history](README.md#history).

**Ecosystem goals served** ([Spec roadmap §0](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/main/docs/roadmap.md#0-ecosystem-goals-owner-19-december-2026), owner, 19 December 2026): goal 1 (preprocessing
refuses only what a named consumer cannot consume, otherwise reports and registers; ends in
Stable 2), goal 3 (the data-flow gate, workstream E) and goal 5 (growing runs for smart
microscopy, after Stable 2); goal 3 comes right after goal 1 in the owner's priority order and
adds a function index. Work packages: PP1 (v0.11.1), PP2 (refusal audit, workstream I),
PP3 and PP4 (Z-stacks, Stable 2), GATE1 (the gate's pilot here), LIVE1. The order across the
repositories is kept there, not here.

## Stable 2 (owner, 2026-12-12)

**Goal:** a version of preprocessing that stays stable for a while. Stable 2 is reached when every
item below is done, released under one tag and checked in Colab.

Preprocessing at Stable 2 (ecosystem goal 1: nothing is refused at description for
preprocessing's own sake; a refusal comes only from a named consumer's manifest or from a
data-integrity failure, and everything else is described, recorded and reported):

- **reports** what it recorded and checked, in one HTML report (`report.html`) written by every
  route;
- **opens Z-stacks** (owner, 16 December 2026): a Z-stack is described, calibrated and recorded
  as a volume, never refused at the description step, and handed only to a consumer that accepts
  it (Spec ADR 0010). A run reads every plane once more to check it. The report shows the middle
  plane and a maximum projection, both marked "for orientation only". Test data: public Z-stacks;
- **reads the requirements of the downstream brick or analysis pipeline** when the user names
  one: its consumer manifest says whether it accepts planes, volumes or mixed runs and which axes
  it needs calibrated, and a mismatch is refused early, naming the consumer (Spec ADR 0009);
- **owns the shared rendering code for inspection thumbnails** that the other bricks call (Spec
  ADR 0015 I1c);
- **passes the Spec's data-flow gate** once the Spec adopts it
  ([MorphoBricks-Spec#118](https://github.com/CellMigrationLab/MorphoBricks-Spec/issues/118)): no
  dead ends, Flow IDs, role tags;
- has a **notebook tested on Colab, JupyterLab and LabConstrictor**, without leftover display code;
- has **no open bug that can change a result or lose data**;
- has **no refusal left that is neither a consumer requirement nor a data-integrity failure**
  (workstream I, the refusal audit);
- keeps its **run settings in `[common]` and `[entry]`** (Spec ADR 0013, amended 16 December 2026),
  like the other bricks in the same release;
- has **one tagged commit** that the README, the notebooks' `RELEASE_REF` and the release notes
  name.

### Where it stands (2026-12-19)

v0.11.0 is tagged (19 December 2026). The v0.11.1 fixes are under way: #761 and #762 merged,
#763 and the remaining review follow-ups open. The Z-stack work (C3-C7, A2) follows the owner's
Z-stack plan of 17 December 2026 (Z1 plane read check, Z2 volumes written behind the closed
gate, Z3 the gate opened with a keep-or-project choice, Z4 report, Z5 notebook, Z6 other bricks'
manifests and guards, Z7 public test data, Z8 documentation). Owner's priority order of
19 December 2026 (Spec roadmap §0): preprocessing comes second, right after the ongoing work:
PP1 (v0.11.1), then PP2 (refusal audit) and PP3 (Z6/Z7) in parallel, then PP4 (Z1-Z5, Z8)
and Stable 2, so that downstream analysis is unblocked; the data-flow gate's pilot with the
function index (goal 3) follows right after Stable 2. The table below is the state of 12 December 2026 with the later
changes marked.

| Area | State |
|---|---|
| Shared entry pages (Organise your data, Register your dataset) | Merged (#655) |
| HTML report (#573) | Merged (#656); to be tested on the lab's datasets and in the notebook hosts |
| Volumes (ADR 0010, accepted 2026-12-03) | Draft #617, in conflict with `main`; MorphoFeature's guard (ADR 0009 P-2, C0) is merged; rebuilt in parts as Z1-Z8 of the Z-stack plan (19 Dec) |
| Consumer manifest (ADR 0009, accepted 2026-12-03) | Not implemented; two PRs planned by the ADR |
| Inspection outputs (ADR 0015, accepted 2026-12-06) | Rendering code (B1) merged (#660), contract §23; `inspection = "thumbnails"` in `SPEC_DEFAULTS` (#664); the setting, inventory, folder and `inspection.json` (B2) on `claude/b2-inspection-setting` |
| Data-flow gate (Spec #118) | Proposal; after the coordinated release |

### Workstreams

Sizes: S (a day or less), M (a few days), L (a week or more). One reviewable PR each unless
noted.

**A. HTML report**
- A1. Run on the lab's own test datasets and fix what they show (owner, then S–M).
  Audit of ten reports on 15 December 2026 (microscopist and biologist). Step 1, wrong or
  missing sentences, is done ([design §3a](design/html-report.md)); step 2, larger pictures with
  the worst images first, comes with the shared previews (A4); step 3, new checks (masks that do
  not fit their image, illumination), needs a design.
- A2. Volumes in the report, after C3: Z count, Z calibration, "no histogram or QC computed", the
  consumer check when a consumer was chosen (M; a new section of
  [`html-report.md`](design/html-report.md)).
- A3. The mask step's rewrite reads the histogram table in parts (a whole read held about
  3.6 GiB at 600 images) (M; in Stable 2, owner decision of 14 December 2026).
  Done on `claude/a3-histogram-parts`: `histogram_parts`, `histogram_pools` and
  `report_page_table` ([contract §9.5](../advanced/contract.md#95-report-page-reporthtml)); the
  measure is `tools/benchmark_histogram_parts.py`. Still reading the whole table, by their API:
  the run itself (the writer takes every row), `RunInputs.open` (`records`), the notebook's
  Compare groups step and `intensity.check_table`. The parts use normalization internals
  reviewed for 0.11.0 only (`histogram_parts.REVIEWED_NORMALIZATION`): another version is read
  whole, and a pin bump fails a test until they are reviewed again.
- A4. Previews through the shared rendering code (owner decision 5 of 15 December 2026): first
  what they need of it (`inspection_display`, [contract §23.1](../advanced/contract.md#231-pictures-that-are-not-inspection-files-inspection_display)),
  then the report page's pictures (both done), then the notebook's, with their own timing. A scale bar and
  the channel names on the pictures are #718.

**B. Inspection outputs and shared rendering (ADR 0015)**
- B1. Public rendering code (I1c): 8-bit PNG, longest side at most 1024 px, area-average
  downsampling, one image per channel, a fixed overlay palette, no metadata chunks,
  deterministic (M). Unblocks fiberfeatures #308.
  Done: `inspection_render` (with `inspection_reduce`), merged in PR #660; constants and rules in
  [contract §23](../advanced/contract.md#23-inspection-thumbnails-spec-adr-0015-i1b-i1c). The
  closed-list default `inspection = "thumbnails"` was added to `SPEC_DEFAULTS` separately (#664).
- B2. The `inspection` setting, the `entry_settings.json` inventory block (I1a), the
  `inspection/` folder and `inspection.json` (M).
  Done on `claude/b2-inspection-setting`: `inspection_inventory` and `inspection_output`
  ([contract §24](../advanced/contract.md#24-inspection-outputs-the-setting-the-inventory-the-folder-spec-adr-0015-i1-i1a-i2)).
  Not done: `"full"` on an OME-Zarr run (refused); preprocessing's own run writes no
  `inspection/`.
- B3. `tissue-mask` writes compressed registered masks with a `purpose` (I3) and their inspection
  outputs (S–M).
  Deflate strips, `purpose` `"tissue_region"`, one `<mask ID>/inspection/`
  for every image (`inspection_append`; owner decision of 15 December 2026);
  masks written before are refused, naming a rebuild ([contract §15.3](../advanced/contract.md#153-derived-region-masks-the-he-tissue-mask-spec-adr-0005-bm15)).
  The stain maps and the excluded regions were added to the pictures in a follow-up (owner
  decision of 15 December 2026). Not met: ADR 0015 I2 and IC4, full-resolution stain maps and
  regions with `"full"` (#714).
- B4. A tiled H&E tissue mask for whole slides (a whole-plane read is 8.8 GiB on CMU-1) (M–L).
  Implemented (PR #669) after the ADR 0005 BM15 amendment of 13 December 2026 (TM1-TM11):
  `route="auto"` (default), `"whole_plane"`, `"tiled"`; the same file and lineage line on both
  routes (TC1-TC10 tests). Not yet run on a real whole slide (CMU-1).
- B5. A windowed mask step (owner answer of 13 December 2026: a separate item from B4) (M).
  Implemented on `claude/b5-windowed-mask-step` (on `main` after PR #669): `masks
  --memory-limit` and `prepare_mask_step(memory_limit=)`; each image's masks are read whole when their plan fits,
  else by row bands with exactly the same report, status file and issues (tested against the
  whole-plane step with bands of one row up), or refused (`mask_step_memory`); measured on a
  synthetic 40,000 px tissue mask (peak 13 MiB against 4.6 GiB). Review of PR #670: the
  binary rule's values bounded, the whole-plane plan bounded from header facts (labels and pairs
  a pixel type can hold), so camera-size masks are read whole as before. Not done:
  mask conversion (`convert-mask`, BM12) still reads a plane whole; bands thinner than the
  file's tiles decode each tile several times (a reader cache would avoid it).

**C. 3-D: tag, report and hand off (ADR 0009, ADR 0010)**
- C0. MorphoFeature's guard against Z and mixed runs, ADR 0009 P-2 (M; **MorphoFeature**; gates
  C3).
- C1. Consumer manifest, part 1: the file and its validator, the user's choice of consumer, the
  early checks at `describe` and at the hand-off, the `consumer_check` record (M–L).
- C2. Consumer manifest, part 2: discovery hardening (M): the metadata reader (zip and
  `pathlib` roots, `sys.meta_path` finders), the `RECORD` hash and ownership checks, the
  component-by-component reads and the `[snapshot]` verification.
- C3. Volumes: #617 rebased or rebuilt on current `main`: volumes described, tagged and
  calibrated (`W_AXIS_UNCALIBRATED`, `W_MIXED_PLANES_AND_VOLUMES`), no histogram rows for them,
  explicit Z requests, `RunInputs.check_consumer` (L). In parts: each image's size and
  calibration in the run record (`claude/volumes-1`), the rest of the record
  (`claude/volumes-2`), calibration in effect (`claude/volumes-3`), hand-off reads (`claude/volumes-5`), resolver contract 5
  (`claude/volumes-6`), the Z gate
  opened, the notebook's choice (C6).
- C4. Related issues, fixed with or before C3: #563, #436, #435, #71 (S each).
  Done on `claude/c4-projection-mask-fixes`: #563 (masks not looked at stop a projection,
  `projection_masks_unverified`), #436 (the notebook offers the slices every image has under its
  own mapping), #435 (the flags made in blocks, 256 KiB of scratch in the estimate). #71
  (owner decision of 15 December 2026, option C): one plane of a mask that keeps many planes in
  one page or chunk is read in parts (`masks.parts`), or refused over the limit.
- C5. Consumer manifests in the other bricks: fiberfeatures `volumes`, every other brick what it
  accepts (S each; **other repositories**).
- C6. Notebook: keep the stack or project it as an explicit choice; the chosen consumer and its
  check (M).
- C7. Documentation: 3-D data in Organise your data and Register your dataset, and an advanced
  page on volumes and consumers (M).

**D. Notebook**
- D1. The owner's run-through on Colab, JupyterLab and LabConstrictor, including the report link.
- D2. Step 4 (Compare groups): remove its intensity checks and their plotting code, about 300
  lines (decided 14 December 2026: remove; done in this change, *Compare groups* itself stays).
- D3. Notebook state: #579, #574, #516, #513, #510, #507 (S each). Done: #574 and #579 shipped in
  v0.9.1 (#582); #507, #510, #513 and #516 fixed in the D3 pull request.
- D4. Notebook tests never pip-install into the running environment (#614) (S; done: the
  guard earlier, the stubbed install of cell 1 as shipped in the D4/D5 change).
- D5. Notebook setup integrity: #532, #533 (S–M; done in the D4/D5 change).

**E. Data-flow gate (Spec #118; the pilot here right after Stable 2, owner, 19 December 2026)**
- E1. Re-vendor the gates through the existing process (S).
- E2. Declare the entries: CLI commands, the notebook launcher and cells, and the public API other
  bricks import (S–M).
- E3. Audit run; remove the dead ends or justify them (M).
- E4. Flow IDs on every function and class, about 4,700, scripted in one PR (M).
- E5. Role-tag findings: orchestration code that computes (M).
- E6. The function index (goal 3): every function tagged with its category and aim, beside its
  Flow ID; the generated index that sessions search before writing code (M).

**F. Correctness and data integrity.** (19 December 2026: every issue listed below is closed.) First confirm each issue still applies on `main` (S), then
fix the confirmed ones (#559, #554 and #431 are fixed by #658, with #411, #525, #540, #564 and
#638 outside this list):
- calibration and metadata: #555, #388, #452;
- publication and drafts: #399, #442, #401;
- protected files and paths: #536, #537, #558;
- masks: #551, #550.

**G. OME-Zarr and large images** (in Stable 2: owner decision of 14 December 2026, with A3)
- G1. #569: reads exceed `memory_limit` on real OME-Zarr (M). Done in #690 for `read_plane` and
  its previews; windows, run blocks and xyc reads are followed up separately.
- G2. #529: lazy OME-Zarr loading tested on real data (M).
- G3. #570: more workers make OME-Zarr reads slower (M).
- G4. #294: the SVS baseline step (reopened by the owner on 12 December 2026, narrowed to
  `.svs`; implemented on `claude/svs-baseline`, awaiting review). NDPI stays separate (S–M).

**I. Refusal audit (ecosystem goal 1, owner, 19 December 2026)**
- I1. List every refusal preprocessing raises at `describe`, `run`, the hand-off and the
  notebook, and class each: a named consumer's requirement (manifest, ADR 0009), a data-integrity
  failure, or neither (S-M).
- I2. Turn each "neither" into a description, a record and a report line, or ask the owner to
  keep it with a reason (one PR per group, S each).

**H. Release**
- H1. One commit for the tag, the notebooks' `RELEASE_REF` and the README (#597) (S).
- H2. The Colab release check ([`colab-release-check.md`](colab-release-check.md)) on the tagged
  commit (owner and S).
- H3. Whether the documentation gates become blocking (owner).
- H4. Release notes: the report, volumes, the consumer manifest, inspection outputs (S).

### Order

```text
Now (19 Dec): v0.11.1 (#763 and the review follow-ups)

Then:     A1 lab datasets                      F confirm, then fix
          D1 run-through, D3-D5   A4 (B1 done, #660; B2 done, #683; B3 in review)
          B5 review
          C1 consumer manifest, then C2

Next:     I1-I2 refusal audit (PP2) with Z6/Z7 (PP3), then
          C3, C4, C6, C7, A2 (Z-stacks as Z1-Z5, Z8: PP4; C0 merged)
After:    Spec #118 pilot here right after Stable 2 (GATE1): E1-E5 and the
          function index (every function tagged by category and aim)

Last:     H1-H4, after every other item
```

### Owner decisions

1. Step 4 (Compare groups): keep, or remove its intensity checks (D2). (14 Dec 2026: remove)
2. Large slides in Stable 2: G1-G4 and A3 now, or after? (14 Dec 2026: G1-G4 and A3 are in Stable 2)
3. Reopen #294 for the SVS baseline step? (Decided 12 December 2026: yes, `.svs` only.)
4. The ADR 0005 BM15 amendment for the tiled tissue mask (B4). (Accepted 13 December 2026.)
5. Spec #118: accept it, and before or after Stable 2? (15 Dec 2026: an automatic dead-code check
   after Stable 2; the 15 unused functions are removed in Stable 2; Flow IDs in docstrings after
   Stable 2.)
6. Blocking documentation gates at the release (H3)? (15 Dec 2026: yes, at a release, not every PR.)
7. Whether the 0.10.2 tag ships first, with Stable 2 as the next minor after it. (15 Dec 2026: no
   0.10.2 tag; Stable 2 is the next minor.)
8. Z-stacks: refused in Stable 2, or opened? (16 Dec 2026: opened in Stable 2.)
9. In Stable 2 (16 Dec 2026): quality values of images read in parts do not depend on the memory
   limit; missing OME-Zarr chunks are counted, warned for images and reported for masks (#739); a
   run folder made by a newer version is refused by `run` (Spec #138). (17 Dec 2026: newer means a
   later `manifest_version` only, not a later recorded release; the refusal is `RUN_FOLDER_VERSION`
   with Spec ADR 0007 A14's newer-run message; #747.)
10. After Stable 2 (16 Dec 2026): reading linked OME-TIFF sets directly (they are refused now);
    full-size stain maps (#714). The small image copies stay unused. CCITT (fax) TIFFs: missing
    rows cannot be detected, a documented limit.

### Not in Stable 2

Beyond the seven goals (kept by the owner, 19 December 2026); not blocking. The consolidation
audits go with the gate's clean-up (GATE2), the performance audit with the per-brick
performance package after GATE2, #164 and #166 with the live work (LIVE1, LIVE2); the rest are
per-brick packages after the release wave, ordered by the owner:
- the performance audit findings;
- the consolidation audits: #592, #593, #595, #596, #598, #601, #602, #603;
- mask relationship enhancements: #644, #164, #166, #108;
- entry refusal wording: #616, #618, #626, #636, #638;
- experimental metadata expansion: #172;
- conversion enhancements: #141, #144;
- the quick quality checks Q1 and Q2 below.

Also beyond the seven goals (kept by the owner, 19 December 2026): owner decision 10 above
(linked OME-TIFF sets, full-size stain maps #714) and the quick quality checks below.

## Quick quality checks before analysis (owner, 2026-11-02)

**Goal:** preprocessing stays a *quick* step, but it points the user to fields of view (FOVs)
worth a look before any analysis. Two checks are planned:
- outlier images, from whole-FOV embeddings;
- possibly wrong masks, from quick per-object measurements.

Both only **flag**. The user looks at the flagged FOVs and decides. Nothing is excluded,
corrected or re-annotated automatically.

### Q1. Outlier FOVs from whole-FOV embeddings (MorphoEmbed)

- **What it does:**
  - embeds each FOV as a whole, with no patching, through MorphoEmbed;
  - flags FOVs whose embedding lies far from the other FOVs of the same condition and
    biological repeat. Typical causes are out-of-focus fields, debris, bubbles, empty fields,
    or other acquisition settings.
- **What it complements:** the intensity checks, which already flag images whose median or
  high percentile lies far from their group. The embedding check catches what intensities
  miss, such as texture, focus and content.

### Q2. Quick mask check (MorphoObjects)

- **What it measures:** a small, fast set of per-object measurements through MorphoObjects,
  such as area, solidity, eccentricity, the share of objects touching the border, the
  object count per FOV, and objects per parent (nuclei per cell). They are summarised per FOV
  and mask type.
- **What it flags:** FOVs whose masks look unlike the others of the same condition and
  biological repeat (out of distribution), for example:
  - many tiny or merged objects;
  - holes;
  - over- or under-segmentation;
  - cells without a nucleus or with several nuclei.
- **What the user does:** checks the annotation quality of those FOVs.
- **What it complements:** the `masks` step, which already counts objects and checks
  containment between mask types; this extends it with shape statistics and outliers.

### Rules for both

- **Fast by design.** A time budget per FOV is set and benchmarked on the real datasets
  (fiberfeatures `experiment_001`, MorphoRelate HPMEC) before release:
  - Q1: one embedding per FOV from a downscaled whole field; CPU must be usable, and GPU is
    optional and explicit;
  - Q2: only cheap region properties, with no texture features.
- **Optional.** These are extras; `check` and `run` never need them.
- **Same rules as every brick:**
  - no guessed axes or channels;
  - no implicit model download, model swap, or CPU/GPU fallback; the model and its weights
    are explicit and recorded;
  - the channels used are stated;
  - every FOV that could not be scored is reported, never treated as normal.
- **Comparisons only within a group.** A FOV is compared with the FOVs of its own condition
  and biological repeat, as in the intensity checks. That way a real difference between
  conditions is not flagged as an error. A group too small to compare (below the
  intensity checks' minimum of 5 images) is reported as "not checked", not as passed.
- **Outlier statistic.** Robust deviations from the group median, reusing the intensity
  checks' statistic and thresholds where they fit (no second copy, §9). For embeddings, a
  robust distance in the embedding space; which one is decided with a benchmark.
- **Output.** The flags go to the run's report and to a QC table in the output folder, with
  the model, its weights' identity, the measurement set, thresholds and versions, so a rerun
  can tell whether they are still valid.

### Where the code lives (owner, 2026-11-02)

**Decision:**
- each check runs when its brick is installed: Q1 when MorphoEmbed is installed, Q2 when
  MorphoObjects is installed;
- a check whose brick is missing is skipped;
- neither brick is ever needed for `check` or `run`.

**Design (to keep the dependency one-way):**
- **The bricks register their checks.** MorphoEmbed and MorphoObjects depend on preprocessing,
  so preprocessing never imports them by name. Each brick declares its check through a Python
  entry point, for example group `morphobricks_preprocessing.quick_checks` with names
  `embedding_outliers` and `mask_outliers`. Preprocessing finds the installed ones with
  `importlib.metadata.entry_points`.
- **No extra of preprocessing installs the bricks,** since that would be a circular
  install. Users install the bricks they want.
- **The algorithms stay in the bricks:**
  - MorphoEmbed: the whole-FOV embedding;
  - MorphoObjects: the quick per-object set.
  Both read the images and masks through `RunInputs`.
- **Preprocessing owns the rest:**
  - the hook's interface (a versioned protocol: inputs, the result table, the provenance it
    must return);
  - the outlier statistic, shared with the intensity checks;
  - the QC table's format;
  - showing the flags in the report, the CLI and the notebook.
- **A skipped check is reported, never silent.** For example: "embedding check not run:
  MorphoEmbed is not installed (`pip install …`)". A skipped check is never read as passed,
  so the report keeps three outcomes apart: flagged, checked with nothing found, and not
  run.
- **A hook that fails, or returns an incompatible protocol version, is reported as not run,
  with the reason.** Preprocessing does not fall back to another method.
- **When the checks run:**
  - in the notebook, after the run, as an optional step that lists which checks are
    available;
  - on the command line, through a `quick-checks` command (or `run --quick-checks`), so
    the default run stays as fast as today.
- **Model and device for Q1 come from MorphoEmbed's own explicit settings.** Its weights must
  already be present; a missing weight file is "not run", never a download.

**Still to decide:**
- the default model for Q1;
- the per-FOV time budget;
- whether MorphoFeature also offers the same checks as a "quick QC" preset.

### Status

Not started: no code and no issue yet. **Dependencies:** MorphoEmbed and MorphoObjects reading
`RunInputs`, and an entry-point protocol for optional checks. **Main unresolved decision:** the
default model and per-FOV time budget of Q1 (it needs a benchmark), and whether the checks
belong in preprocessing or a MorphoFeature "quick QC" preset.

## Not planned (owner, 19 December 2026)

Mixed image types in one experiment (RGB units beside fluorescence units, refused with
`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`): not planned.

The explicit projection step (formerly P1) is built (`projection.py`); its open follow-ups are
in workstream C4 and the list above.
