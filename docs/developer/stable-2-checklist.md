# Stable 2 checklist (audit of 21 December 2026)

An audit of how close `main` (`f1cc26b`, the merge of #788) is to **Stable 2**, the release the
owner wants preprocessing to stay at for a while (goal stated in the [roadmap](roadmap.md#stable-2-owner-2026-12-12);
owner, 21 December 2026: "Stable 2 with most wanted features, including 3-D tested on the
OpticalFlow3D dataset, and Cellpose for time-lapses").

This page is a snapshot for planning. It changes no rule: where it and the
[contract](../advanced/contract.md) or the code disagree, the contract and the code describe the
present. Sources read: the roadmap, `CHANGELOG.md` and `changelog.d/`, the open issues and pull
requests on 21 December 2026, and MorphoFeature branch `claude/restart-doc`:
`docs/restart/ROADMAP-2026-12-19.md` (PP1–PP4), `PLAN-2026-12-17-ZSTACKS.md` (Z1–Z8, §8b, §11),
`PLAN-2026-12-21-CELLPOSE-TIMELAPSE.md`, `PARALLEL-PLAN-2026-12-21-PM.md` and
`HANDOFF-2026-12-18-CLOUD-QUESTIONS.md` (owner answers).

Legend: **Merged** (merge commit on `main`), **Open PR**, **Branch** (pushed, no PR),
**Not started**. "Blocker" means the tag cannot be made without it; "nice" means it may ship later.

## 1. Summary

- **Done:** the HTML report, inspection outputs and shared rendering, the consumer manifest,
  the volume record and hand-off (behind the closed gate), the large-image work (A3, B4, B5, G1,
  G4), the notebook fixes D2–D5, the refusal audit PP2, v0.11.1–v0.11.3, Cellpose for
  time-lapses (#757, #788).
- **The critical path is the Z-stack chain:** Z1 (#787 open) → Z2 → the real-volume gate →
  Z3 (opens the gate) → Z4, Z5, Z8 → the release. Nothing user-visible about Z-stacks has
  shipped yet: `z_stack_not_supported` and `RunInputs.open`'s `refuse_volumes` still refuse
  every stack on `main`.
- **Open PRs ready to merge independently:** #785, #789, #790, #791 (each touches its own files).
  #764 (roadmap) and draft #617 (volumes) are stale: see §5.
- **Owner-only items:** the lab-dataset report run (A1), the notebook run-through on Colab,
  JupyterLab and LabConstrictor (D1, H2), the batch review of real-data figures (R6).

## 2. Wanted features

### 2.1 Z-stacks (roadmap C, PP4; plan Z1–Z8)

| Item | Status | Tests that prove it | Gap | Class |
|---|---|---|---|---|
| C0 MorphoFeature guard (ADR 0009 P-2) | Merged in MorphoFeature | MorphoFeature's own | — | done |
| C1 consumer manifest, file, validator, early checks | Merged #684 (`b3f760c`) | `test_consumer_manifest.py`, `test_consumer_check.py`, `test_consumer_rules.py`, `test_consumer_record.py` | — | done |
| C2 discovery hardening | Merged #689 (`49e481e`), plus #768 (`409308c`), #781 (`d0097cc`) | `test_consumer_discovery*.py`, `test_consumer_snapshot.py`, `test_consumer_inventory.py` | owner R4 trimmed the rest: archive, not build | done |
| C3 volume record and hand-off, parts 1–6 | Merged #708, #709, #710, #713, #717, #720 (`76f516b` … `a0bc06d`) | `test_volume_record.py`, `test_volume_record_runs.py`, `test_volume_handoff.py`, `test_consumer_calibration.py`, `test_mask_volume_memory.py` | the gate itself (Z3) | done (closed gate) |
| C4 projection and mask fixes (#563, #436, #435, #71) | Merged #694 (`f69e414`); PP2 Q8 warning `projection_masks_3d` #780 (`7556aea`) | `test_projection_convert.py`, `test_notebook_projection.py` | — | done |
| Z7 public test volumes (idr0062A/6001240, BBBC050, tubhiswt-4D) | Merged #770 (`35a721e`) | `test_public_volumes.py` (opt-in, `MORPHOBRICKS_PUBLIC_VOLUMES`), `test_public_volumes_fetch.py` | fresh unpack on every fetch (jj-B3) | **#785 open: blocker** (gate evidence) |
| Z6 consumer manifests and guards in other bricks (C5) | fiberfeatures #364 merged; the `none` bricks switch to `check_consumer` in WAVE1 (owner D2) | each brick's suite | MorphoObjects, MorphoEmbed, MorphoRelate re-pins and guard switch; MorphoFeature manifest (R13) | **blocker for Z3** (owner Q4, 19 Dec) |
| Z1 plane read check and orientation pictures (module only) | **Open PR #787** (head `dffa9c5`, mergeable, clean) | `test_volume_check.py`, `test_volume_pictures.py` (synthetic TIFF pages/strips/tiles, OME-Zarr Z chunk 1 and 16, corrupt-last-plane, A4 plane choice) | review and merge | **blocker** |
| Z2 run writes volumes (staging, resume, no tables) behind the closed gate | Not started | to write: plan §4 Z2 and §11 A2 (tamper and resume tests, stale-table removal P99, golden checks v7 fixtures A7) | all | **blocker** |
| Real-volume gate (§11 A1 matrix rows 1–5, gate record) | Not started | to write: one gate record per run, exact raw-pixel comparisons, clean installs | needs Z2 + Z6 + a Z3 candidate branch | **blocker** (owner, 19 Dec) |
| Z3 open the gate (remove `z_stack_not_supported`, `--keep-z-stacks`, `z_stacks_not_chosen`, drop `refuse_volumes`) | Not started | to write: plan §4 Z3; rewrite `test_2d_planes_only.py`, `test_axes.py`, `test_axis_check.py`, `test_check_metadata_allow_z.py`, `test_planes.py`, `test_spec_mask_conversion.py` that pin the refusal today | closes #438 | **blocker** |
| Z4 report volume section and pictures (A2) | Not started | report golden pages (plan §4 Z4) | needs Z1, Z3 | **blocker** (public-release readiness, §11 A1) |
| Z5 notebook keep-or-project card, consumer pick, estimate (C6, A5) | Not started | headless widget tests, stubbed install (#614) | needs Z3, Z4 | **blocker** |
| Z8 docs (C7), changelog, release notes (H4) | Not started | doc examples through `<!-- example: NAME -->` | needs Z3–Z5 | **blocker** |
| OpticalFlow3D run on the volume route (§8b) | Not started; the consumer manifest already names `opticalflow3d` as an example (`test_consumer_manifest.py`) | its synthetic demo + one real TZYX run, flow fields equal its own TIFF reader | needs Z3 candidate; the OpticalFlow3D re-pin is in WAVE1 (M1) | owner goal; **not a gate** (owner, 19 Dec) — see Q1 |
| #750 Z step check across conditions and repeats | Not started | — | — | nice |

### 2.2 Cellpose for time-lapses

| Item | Status | Tests | Gap | Class |
|---|---|---|---|---|
| Segment each time point, `TYX` mask, one plane in memory, record, notebook progress (#744) | Merged #757 (`8540fad`) | `test_segmentation_time_lapse.py`, `test_route_equivalence_cellpose.py` | — | done |
| #759 a finished stack waits for the write lock (`STAGED_LOCK_WAIT` 120 s) | Merged #788 (`f1cc26b`) | `test_segmentation_write_lock.py`, `test_segmentation_time_lapse.py` | — | done |
| #760 left-over temporaries listed, never deleted (`segmentation_left_over`) | Merged #788 (`f1cc26b`) | `test_segmentation_time_lapse.py` | — | done |
| Frame-level resume | Not started | — | owner Q2 default: after Stable 2 | later |
| T × Z Cellpose (3-D per time point) | Refused (`segmentation_handoff._check_no_z`) | `test_segmentation_handoff.py` | owner Q3 default: after Stable 2 | later |
| Real-data check of a long time-lapse in Colab | Not started | section C of [`colab-release-check.md`](colab-release-check.md) | add a Cellpose time-lapse row to section C | nice (owner check) |

### 2.3 Other Stable 2 criteria (roadmap)

| Criterion | Status | Gap | Class |
|---|---|---|---|
| A. One HTML report, every route | Merged #656 (`aa2eedf`); audit step 1 #697; pictures #726, #725 (A4); A3 histogram parts #695 (`7694b69`) | A1 run on the lab's datasets (owner); A2 volumes = Z4; #718 scale bar | A1 **blocker (owner)**; #718 nice |
| B. Inspection outputs and shared rendering (ADR 0015) | B1 #660 (`920a406`), #682; B2 #683 (`adf67d2`); B3 #687 (`1ed9e06`), #711; B4 #669 (`ed04945`); B5 #670 (`9e49dfb`) | B4 not yet run on CMU-1; #714 full-size stain maps after Stable 2 (decision 10) | done; CMU-1 run nice |
| C. Consumer manifest (ADR 0009) | see 2.1 | — | done |
| D. Notebook | D2 #685, D3 #688, D4/D5 #686 merged | D1 run-through on Colab, JupyterLab, LabConstrictor (owner); #696 | D1 **blocker (owner)** |
| E. Data-flow gate (Spec #118) | Not adopted by the Spec | the criterion applies "once the Spec adopts it" | see Q4 |
| F. No open bug that can change a result or lose data | the roadmap's F list is closed; candidates in §4 | triage §4 | **blocker** for the confirmed ones |
| G. OME-Zarr and large images | G1 #690 (`918b59e`); G4 #294 closed 13 Dec | G2 #529 real-data lazy loading; G3 #570 workers slower | see Q3 |
| Run settings in `[common]` and `[entry]` (ADR 0013) | `[common]` documented; settings module re-vendor **#789 open** | merge #789; confirm `[entry]` with the re-vendored module | **blocker** (small) |
| PP2 warn, not refuse | Merged #780 (`7556aea`); Q1/Q2 manifest wave after Stable 2 (owner) | — | done |
| D4 square-pixel reader, resolver range R1 | Merged #786 (`57533f2`); near-square warning **#790 open** | merge #790 | **blocker** (bricks re-pin onto it) |
| GR1 public names other bricks import | **#791 open** | merge #791 | nice (helps WAVE1) |
| H. Release: one tagged commit, `RELEASE_REF`, release notes, Colab check | Not started | #597 one commit; H2 owner Colab check; H4 notes | **blocker**, last |

## 3. Release blockers and nice-to-have

**Blockers, in dependency order**

1. Merge #785 (fresh unpack: gate evidence) and #787 (Z1).
2. Z2.
3. Z6 guards in the `none` bricks (WAVE1 re-pins) — runs beside 1–2.
4. The real-volume gate (§11 A1, rows 1–5) on a Z3 candidate branch.
5. Z3, then Z4 ‖ Z5 ‖ Z8.
6. Merge #789 and #790; triaged bugs of §4 marked "Stable 2".
7. Owner: A1 lab datasets, D1 notebook run-through, R6 real-data figures review.
8. H1–H4: tag, `RELEASE_REF`, release notes, Colab check on the tagged commit.

**Nice-to-have (may follow Stable 2)**: #791 (unless WAVE1 needs it first), OpticalFlow3D run
(see Q1), #718, #750, B4 on CMU-1, G2/G3 (see Q3), the memory-plan overshoots (#692, #693, #721,
#743, #678), frame-level Cellpose resume, T × Z Cellpose.

## 4. Open issues triaged (93 open on 21 December 2026)

**Stable 2 (bugs that can change a result or lose data, or Z-stack scope).** Each is first
confirmed on `main` (roadmap F rule), then fixed with a regression test.

| Issue | Why | Files likely touched |
|---|---|---|
| #438 Z gate to the hand-off | closed by Z3 | Z3 files |
| #716 stacks that lost their end accepted as 2-D under a `YX` mapping | can change a result (wrong image read) | `size_checks.py`, `axes.py` (same files as Z3: do before Z3) |
| #445 `read_manifest` accepts ill-typed projection `z_range` | manifest integrity, Z scope | `manifest*.py` |
| #412 unusable-draft backup can follow a dangling link outside the output | can write outside the output | draft files |
| #549 a removal confirmation can authorise other folders | can lose data | notebook removal code |
| #426 mask status and relationship report published as two files | reader can see a mixed state | `mask_*` publication |
| #602 histogram rows reused without comparing code versions | reuse with uncertain identity (AGENTS.md §4) | `run/`, provenance — see Q5 |
| #763 v0.11.1 review follow-ups | check what is left after v0.11.1–v0.11.3; close or split | — |
| #696 notebook cell 1 refuses a version spelled differently | can stop the biologists' route | `notebook_install*` |
| #597 one commit for tag and `RELEASE_REF` | H1 | release files |

**Verify and close (the roadmap says done):** #573 (report, #656), #666 (B3, #687), #516 and #533
(D3, D4/D5), #529 / #570 only if Q3 says later.

**Later (after Stable 2):** #714, #718, #750, #609, #583, #615, #613, #665, #662, #673, #674,
#671, #672, #679, #681, #678, #692, #693, #721, #732, #743, #542, #420, #430, #531, #427, #403, #539, the consolidation and redundancy audits (#592, #593, #595,
#596, #598, #600, #601, #602 if Q5 says later, #603), entry wording (#616, #618, #626, #636),
mask relationships (#644), and the remaining "Lazy Sunday" performance and memory issues (#396 to #565, other than #412,
#426, #445 and #549 above).

## 5. Open pull requests

| PR | What | Files | Recommendation |
|---|---|---|---|
| #785 | public volumes unpacked afresh (jj-B3) | `tools/public_volumes.py`, its test and doc | merge first (gate evidence) |
| #787 | Z1 module | `volume_check.py`, `volume_pictures.py`, `planes.py`, `pyproject.toml` | review, merge; unblocks Z2 |
| #789 | settings re-vendor (Spec #146), shared changelog tool (Spec #147) | `_brick_settings.*`, `_io.py`, `tools/changelog.*`, CI | merge; later PRs then use the vendored changelog tool |
| #790 | near-square warning by D4 (max) | `pixel_size_checks.py`, contract, `gates_register.toml` | merge (owner trailer present) |
| #791 | `__all__` names for other bricks (GR1) | `__init__.py`, one test | merge; conflicts only with #617 |
| #764 | roadmap of 19 December | `roadmap.md` | stale (before v0.11.1–v0.11.3, PP2, #788): rebase into one roadmap update with this checklist |
| #617 (draft) | volumes, first step of #438 | 95 files, base `2051257` | close once Z3 lands; most of it is on `main` in parts (plan §1) |

## 6. Order of the remaining work and what runs in parallel

```text
Lane Z (one agent, sequential, preprocessing volume files):
  #785 + #787 → Z2 → real-volume gate (Z3 candidate) → Z3 → Z4 ‖ Z5 ‖ Z8
Lane W (other repositories, beside lane Z): WAVE1 re-pins + check_consumer guards (Z6), OpticalFlow3D re-pin
Lane S (small, any time before Z3): #789, #790, #791; then #716 (before Z3), #445, #412, #549, #426, #696
Lane O (owner): A1 lab datasets, D1 run-through, R6 figure review, answers to §7
Last: H1–H4 (tag, RELEASE_REF, notes, Colab check), then the bricks re-pin
```

Files each stream touches (to avoid conflicts):

| Stream | Files | Conflicts with |
|---|---|---|
| Z2 | `run/` staging and pipeline, `manifest_volume.py`, `volume_check.py` callers, checks v7 | #716 (no), Z3 |
| Z3 | `size_checks.py`, `metadata.py`, `axes.py`, `axis_review.py`, `conversion_plan.py`, `run_inputs_checks.py`, `cli_*` | **#716** (same files: land #716 first) |
| Z4 | `report_page_*.py`, `docs/developer/design/html-report.md` | #718 |
| Z5 | `notebook_*.py` (projection, run, axes cards) | #696, #549 (notebook files; different modules) |
| Z8 | `docs/advanced/*.md`, `docs/organise-your-data.md`, `docs/usage.md`, `changelog.d/` | #790 (contract.md; merge #790 first) |
| #789 | `_brick_settings.*`, `_io.py`, `tools/changelog.*` | none open |
| #790 | `pixel_size_checks.py`, contract, `gates_register.toml` | Z8 (contract) |
| #791 | `__init__.py` | #617 only |
| Bug fixes | §4 table | each other: none expected |

## 7. Owner questions (each with the default used while the owner is away)

1. **OpticalFlow3D: gate or strategy?** The 21 December goal says "3-D tested on the OpticalFlow3D
   dataset"; the 19 December answer made it a testing strategy, not a gate.
   *Default: run it on the Z3 candidate and record the result in the release notes; a failure
   there blocks the tag only when it shows a preprocessing defect (wrong voxels or calibration).*
2. **Z3 before Z4/Z5?** *Default: one coordinated wave; Z3 may merge earlier only with the CLI
   flag and notebook card still closed (§11 A1).*
3. **G2 (#529) and G3 (#570) in Stable 2?** They were put in Stable 2 on 14 December; neither has
   started. *Default: G2 a documented real-data check before the tag (no code unless it finds a
   bug); G3 after Stable 2 (performance, no result change).*
4. **Data-flow gate (Spec #118) criterion.** *Default: not a Stable 2 blocker unless the Spec
   adopts it before the tag (decision 5 already puts the dead-code check after Stable 2).*
5. **#602 histogram rows reused without comparing code versions.** *Default: confirm on `main`;
   if a reused row can come from another normalization version, fix it in Stable 2 (identity
   rule); else later.*
6. **Frame-level resume and T × Z Cellpose.** *Default: after Stable 2 (Cellpose plan Q2, Q3).*
7. **Stable 2 version number.** *Default: v0.12.0 (the next minor after v0.11.3; decision 7).*
8. **Roadmap update.** #764 is stale. *Default: close #764 and fold its still-valid parts (the
   refusal-audit criterion, workstream I) into one roadmap update that links this checklist.*

## 8. How this audit was made

`gh api` listings of open issues and pull requests on 21 December 2026; `git log` of merge
commits on `main`; searches of `src/` and `tests/` for the gate (`z_stack_not_supported`,
`refuse_volumes`), the consumer check and the Cellpose time-lapse code. No test was run for this
page, and no code was changed.
