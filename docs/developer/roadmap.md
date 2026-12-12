# Preprocessing roadmap

Planned work. [Stable 2](#stable-2-owner-2026-12-12) comes first: it is the version
preprocessing should then stay at for a while. The sections after it are earlier plans, kept with
a note on where each now stands.

The v0.4.0 work itself (PP-0 to PP-13) is in
[the archived milestones](archive/plan-milestones-v0.1-v0.4.md) and in the frozen design
([`design-v0.4.md`](design-v0.4.md), imported unchanged from `CellMigrationLab/MorphoFeature`, branch `claude/restart-doc`, commit 574073e).

## Stable 2 (owner, 2026-12-12)

**Goal:** a version of preprocessing that stays stable for a while. Stable 2 is reached when every
item below is done, released under one tag and checked in Colab.

Preprocessing at Stable 2:

- **reports** what it recorded and checked, in one HTML report (`report.html`) written by every
  route;
- **tags 2-D and 3-D data**: a Z-stack is described, calibrated and recorded as a volume, never
  refused at the description step; preprocessing computes no histogram, normalization or QC for a
  volume, and hands it only to a consumer that accepts it (Spec ADR 0010);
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
- has **one tagged commit** that the README, the notebooks' `RELEASE_REF` and the release notes
  name.

### Where it stands (2026-12-12)

| Area | State |
|---|---|
| Shared entry pages (Organise your data, Register your dataset) | Merged (#655) |
| HTML report (#573) | Merged (#656); to be tested on the lab's datasets and in the notebook hosts |
| Volumes (ADR 0010, accepted 2026-12-03) | Draft #617, in conflict with `main`; may land only after MorphoFeature's guard against Z and mixed runs (ADR 0009 P-2) |
| Consumer manifest (ADR 0009, accepted 2026-12-03) | Not implemented; two PRs planned by the ADR |
| Inspection outputs (ADR 0015, accepted 2026-12-06) | Not implemented; fiberfeatures #308 waits on the rendering code |
| Data-flow gate (Spec #118) | Proposal; after the coordinated release |

### Workstreams

Sizes: S (a day or less), M (a few days), L (a week or more). One reviewable PR each unless
noted.

**A. HTML report**
- A1. Run on the lab's own test datasets and fix what they show (owner, then S–M).
- A2. Volumes in the report, after C3: Z count, Z calibration, "no histogram or QC computed", the
  consumer check when a consumer was chosen (M; a new section of
  [`html-report.md`](design/html-report.md)).
- A3. The mask step's rewrite reads the histogram table in parts (about 2.5 GiB at 600 images
  today) (M; only if large datasets are a Stable 2 target).
- A4. Previews through the shared rendering code once B1 exists (S).

**B. Inspection outputs and shared rendering (ADR 0015)**
- B1. Public rendering code (I1c): 8-bit PNG, longest side at most 1024 px, area-average
  downsampling, one image per channel, a fixed overlay palette, no metadata chunks,
  deterministic (M). Unblocks fiberfeatures #308.
- B2. The `inspection` setting, the `entry_settings.json` inventory block (I1a), the
  `inspection/` folder and `inspection.json` (M).
- B3. `tissue-mask` writes compressed registered masks with a `purpose` (I3) and their inspection
  outputs (S–M).
- B4. A tiled H&E tissue mask for whole slides (a whole-plane read is 8.8 GiB on CMU-1) (M–L;
  needs the ADR 0005 BM15 amendment).

**C. 3-D: tag, report and hand off (ADR 0009, ADR 0010)**
- C0. MorphoFeature's guard against Z and mixed runs, ADR 0009 P-2 (M; **MorphoFeature**; gates
  C3).
- C1. Consumer manifest, part 1: the file and its validator, the user's choice of consumer, the
  early checks at `describe` and at the hand-off, the `consumer_check` record (M–L).
- C2. Consumer manifest, part 2: discovery hardening (M).
- C3. Volumes: #617 rebased or rebuilt on current `main`: volumes described, tagged and
  calibrated (`W_AXIS_UNCALIBRATED`, `W_MIXED_PLANES_AND_VOLUMES`), no histogram rows for them,
  explicit Z requests, `RunInputs.check_consumer` (L).
- C4. Related issues, fixed with or before C3: #563, #436, #435, #71 (S each).
- C5. Consumer manifests in the other bricks: fiberfeatures `volumes`, every other brick what it
  accepts (S each; **other repositories**).
- C6. Notebook: keep the stack or project it as an explicit choice; the chosen consumer and its
  check (M).
- C7. Documentation: 3-D data in Organise your data and Register your dataset, and an advanced
  page on volumes and consumers (M).

**D. Notebook**
- D1. The owner's run-through on Colab, JupyterLab and LabConstrictor, including the report link.
- D2. Step 4 (Compare groups): keep it, or remove its intensity checks and their plotting code,
  about 300 lines (owner decision, then S).
- D3. Notebook state: #579, #574, #516, #513, #510, #507 (S each).
- D4. Notebook tests never pip-install into the running environment (#614) (S).
- D5. Notebook setup integrity: #532, #533 (S–M).

**E. Data-flow gate (Spec #118, once the Spec adopts it)**
- E1. Re-vendor the gates through the existing process (S).
- E2. Declare the entries: CLI commands, the notebook launcher and cells, and the public API other
  bricks import (S–M).
- E3. Audit run; remove the dead ends or justify them (M).
- E4. Flow IDs on every function and class, about 4,700, scripted in one PR (M).
- E5. Role-tag findings: orchestration code that computes (M).

**F. Correctness and data integrity.** First confirm each issue still applies on `main` (S), then
fix the confirmed ones:
- calibration and metadata: #559, #554, #555, #388, #452, #431;
- publication and drafts: #399, #442, #401;
- protected files and paths: #536, #537, #558;
- masks: #551, #550.

**G. OME-Zarr and large images** (in Stable 2 if large RGB slides are a target)
- G1. #569: reads exceed `memory_limit` on real OME-Zarr (M).
- G2. #529: lazy OME-Zarr loading tested on real data (M).
- G3. #570: more workers make OME-Zarr reads slower (M).
- G4. #294: the SVS baseline step, if the owner reopens it (S–M).

**H. Release**
- H1. One commit for the tag, the notebooks' `RELEASE_REF` and the README (#597) (S).
- H2. The Colab release check ([`colab-release-check.md`](colab-release-check.md)) on the tagged
  commit (owner and S).
- H3. Whether the documentation gates become blocking (owner).
- H4. Release notes: the report, volumes, the consumer manifest, inspection outputs (S).

### Order

```text
Now:      A1 lab datasets                      F confirm, then fix
          D1 run-through, D2 decision, D3-D5   B1 rendering, then B2, B3, A4
          C1 consumer manifest, then C2

Blocked:  C0 (MorphoFeature P-2)    then C3, C4, C6, C7, A2
          ADR 0005 BM15 amendment   then B4
          Spec adopts #118          then E1-E5

Last:     H1-H4, after every other item
```

### Owner decisions

1. Step 4 (Compare groups): keep, or remove its intensity checks (D2).
2. Large slides in Stable 2: G1-G4 and A3 now, or after?
3. Reopen #294 for the SVS baseline step?
4. The ADR 0005 BM15 amendment for the tiled tissue mask (B4).
5. Spec #118: accept it, and before or after Stable 2?
6. Blocking documentation gates at the release (H3)?
7. Whether the 0.10.2 tag ships first, with Stable 2 as the next minor after it.

### Not in Stable 2

Kept open, not blocking:
- the performance audit findings;
- the consolidation audits: #592, #593, #595, #596, #598, #601, #602, #603;
- mask relationship enhancements: #644, #164, #166, #108;
- entry refusal wording: #616, #618, #626, #636, #638;
- experimental metadata expansion: #172;
- conversion enhancements: #141, #144;
- the quick quality checks Q1 and Q2 below.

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

### When

After v0.4.0 and after the MorphoEmbed and MorphoObjects migrations to `RunInputs` (phase 1
of the MorphoBricks sequence). In the phase 2 triage, the owner places it in a bucket.

## P1. Explicit projection step (owner, 2026-11-05)

**Status (2026-12-12):** the projection step is built. Its refusal of Z-stacks without a
projection is superseded by Spec ADR 0010 (accepted 2026-12-03): Stable 2's workstream C keeps a
stack as a volume, with projection as an explicit choice beside it.

**Context:** v1 analyses 2-D planes only. Preprocessing refuses Z>1 and allows Z=1
(#173, plan question 76); the stated shared 2-D mask is removed. A Z-stack can still be
analysed in 2-D if the user projects it first, as a step of its own. 3-D analysis is a separate
project: [MorphoFeature#157](https://github.com/CellMigrationLab/MorphoFeature/issues/157).

**What it does:**
- writes new 2-D images; the source image is never changed;
- the user chooses the method: `max`, `mean` or `sum`, or keep one stated slice. There is no
  default;
- the manifest records the method and the source image's SHA-256;
- the projected image becomes the FOV, linked to its stack;
- a stack with 3-D masks is refused.

**Acceptance:**
- the output is deterministic: the same stack and method give the same bytes;
- the projection is recorded and visible in the run manifest;
- nothing is projected implicitly: a Z>1 image without a projection step is still refused.

## P2. Experiment schema (MorphoBricks-Spec#1)

An experiment-schema RFC is open at
[MorphoBricks-Spec#1](https://github.com/CellMigrationLab/MorphoBricks-Spec/issues/1). Its
feasibility audit is
[rfc1-feasibility-2026-11-05.md](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/65283b3dbfb53e8c5d22941a1bd82cf57764d35e/docs/audits/rfc1-feasibility-2026-11-05.md).
It recommends a reduced version after the release, in TOML or strict JSON rather than YAML.

Staged plan from the audit:
- **Stage 0:** owner decisions, then M0 (docs, schema, fixtures);
- **Stage 1:** an additive preprocessing v0.5 with a semantic channel API;
- **Stage 2:** mixed channel layouts, only if datasets need them.
