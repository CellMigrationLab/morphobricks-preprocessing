# Stable 2 checklist

What still separates `main` from **Stable 2**, the release preprocessing should then stay at for a
while (goal in the [roadmap](roadmap.md#stable-2-owner-2026-12-12); owner, 21 December 2026: with
3-D tested on the OpticalFlow3D dataset, and Cellpose for time-lapses).

State of 22 December 2026, `main` at `dd21b8c` (the merge of #816). This page changes no rule:
the [contract](../advanced/contract.md) and the code describe the present.

## 1. What is left before the tag, in order

| # | Item | State | Size | Files |
|---|---|---|---|---|
| 1 | Acceptance test on real volumes, on the #807 candidate | in progress; the IDR OME-Zarr store needs a Colab session of the owner | medium | outside the package |
| 2 | Z-stacks kept by an explicit choice (Z3, closes #438) | #807, reviewed, waits for 1, 3 and 4 | large | axes, run, command line |
| 3 | Z-stacks in the report (Z4) | #814, draft | medium | `report_page_*` |
| 4 | The choice in the notebook (Z5) | #817, draft | medium | `notebook_*` |
| 5 | Documentation of Z-stacks (Z8) | partly in #807 and #817; then read the whole path once, and add Cellpose on a time-lapse to the [Colab check](colab-release-check.md) | small | `docs/`; after 2 to 4 |
| 6 | Rows of an earlier run are reused after an upgrade and recorded under the new versions (#602) | to do; needs question 1 | small | `run/reuse.py`, contract §9 |
| 7 | A folder whose channel tags were refused, saved as colour and set back to channels after a restart, is tagged without a confirmation (#430) | to do; the owner chose the fix on 24 November | medium | `notebook_channels_*`; after 4 |
| 8 | `otsu_separation` depends on the number of processors (part of #596) | #820 | small | `image_qc.py`, `image_qc_sums.py` |
| 9 | Notebook cell 1 refuses a version that is only spelled differently (#696) | #796, needs question 2 | small | the two notebooks |
| 10 | Test with the real Cellpose on a time-lapse | the check passed on 22 December; its opt-in test is on `claude/cellpose-real-timelapse-test`, without a pull request | small | one test file |
| 11 | Lazy OME-Zarr reading on real data (#529) | measured once on five public stores (#571); repeat on the candidate | small | none |
| 12 | MorphoFeature and fiberfeatures released with their Z-stack guards | default: before this release | medium | other repositories |
| 13 | Owner: reports of the lab's datasets, the notebook on Colab, JupyterLab and LabConstrictor, the figures on real data | to do | owner | none |
| 14 | Release: notes, `RELEASE_REF`, tag, Colab check on the tagged commit (#597) | last | medium | [release checklist](release-checklist.md) |

Items 6 to 11 do not depend on the Z-stack pull requests, except that 7 comes after #817.

**Checked on `main` for 6 and 7.** For #602, a run whose manifest named normalization 0.11.0 was run again
with 0.12.1: no image was read, and the new manifest named 0.12.1. For #430, the folder got the
tags of the shared list and nothing was listed for confirmation. This was seen on the notebook's
page layout; the step-by-step layout was not tried.

## 2. Done

| Item | Merged in | Proved by |
|---|---|---|
| Consumer manifest and its checks | #684, #689, #768, #781 | `test_consumer_*.py` |
| Volume record and hand-off | #708, #709, #710, #713, #717, #720 | `test_volume_record*.py`, `test_volume_handoff.py` |
| Plane read check and pictures of volumes (Z1) | #787 | `test_volume_check.py`, `test_volume_pictures.py` |
| A run writes volumes, behind the closed gate (Z2) | #793 | `test_volume_run.py` |
| Opening a run of volumes only | #804 | `test_volumes_only_open.py` |
| Public test volumes (Z7) | #770, #785 | `test_public_volumes*.py` (opt-in) |
| Guards of the other bricks (Z6) | in their repositories | a consumer manifest and `check_consumer` in CellPatcher, MorphoObjects, MorphoRelate, MorphoEmbed and fiberfeatures; MorphoFeature has its own guard |
| Projection and mask fixes | #694, #780 | `test_projection_convert.py`, `test_notebook_projection.py` |
| Cellpose for time-lapses | #757, #788 | `test_segmentation_time_lapse.py`, `test_segmentation_write_lock.py` |
| HTML report; reading its tables in parts | #656, #695, #697, #725, #726 | `test_report_page*.py` |
| Inspection pictures; tiled tissue mask; mask step in windows | #660, #669, #670, #683, #687 | `test_he_tissue_*.py`, `test_inspection_*.py` |
| Warn instead of refuse (refusal audit) | #780 | its tests |
| Shared settings, near-square rule, public names | #786, #789, #790, #791 | `test_brick_api_surface.py` and theirs |
| Helpers the other bricks can share | #816 | `test_fov_calibration.py`, `test_project_stack.py` and others |
| Bugs that could change a result or lose data: #412, #426, #445, #549, #716, #798, #801 | #534, #794, #795, #797, #799, #804, #805 | a regression test each |

## 3. Open issues

All 122 open issues of 22 December are listed here or in section 1. The first audit missed the
older ones. **Not blocking** means: no wrong result and no lost data is known from it.

| Group | Issues |
|---|---|
| Handled by someone now | #813 (waits for the owner), #819 |
| Partly done; what is left is in other bricks or is clean-up | #369, #592, #593, #595, #596, #601, #603, #815 |
| Edge cases, not blocking | #151, #403, #420, #427, #450, #531, #539, #542, #674, #681 |
| Memory limits near their bounds | #342, #350, #358, #359, #360, #383, #385, #393, #432, #671, #678, #679, #692, #693, #721, #743, #806 |
| Speed | #69, #77, #78, #84, #85, #91, #95, #97, #102, #106, #108, #141, #378, #380, #391, #396, #404, #407, #409, #413, #414, #415, #417, #419, #424, #425, #429, #444, #451, #468, #479, #508, #511, #512, #515, #518, #522, #526, #538, #541, #552, #553, #556, #557, #561, #562, #565, #570, #613, #672, #732 |
| Wanted later: masks, pictures, metadata, conversion | #144, #164, #166, #167, #172, #609, #644, #666, #714, #718, #750 |
| Wanted later: entry, settings, refusals | #583, #598, #600, #615, #616, #618, #626, #636, #662, #665 |
| Tests only | #152, #331, #802, #818 |
| Could be closed by the owner | #297 (the branches are gone), #573 (the report is merged; the lab check is item 13), #763 (only a line in the Spec's list of codes is left) |

Closed on 22 December because the fix was merged and tested: #449, #454, #516, #533, #673.

The speed and memory issues were sorted from their text. Their code was read for only a few of
them, so some may already be fixed.

## 4. Older pull requests

| Pull request | Recommendation |
|---|---|
| #764 (roadmap of 19 December) | close; its status is out of date. Keep its goals, the refusal audit and the "not planned" section in one new roadmap update that links this page |
| #796 (notebook cell 1) | keep; still needed and without conflict, waits for question 2 |
| #617 (first version of volumes) | close when #807 is merged |

## 5. Questions for the owner, with the default used until answered

1. **#602:** after an upgrade of preprocessing or normalization, read every image again instead of
   reusing the rows? This adds a condition to contract §9. *Default: yes, comparing the versions of
   the two packages, as resuming an interrupted run already does.*
2. **#796:** accept that cell 1 grows by four lines? It needs an `Owner-decision:` line.
   *Default: accept, as for #686.*
3. **#820:** keep `qc_version` 2, although the last digits of `otsu_separation` can change?
   *Default: keep it; the definition is the same.*
4. **OpticalFlow3D:** does its test block the tag? *Default: only if it shows a fault of
   preprocessing.* #807 reports that its synthetic movie and two real volumes read back exactly.
5. **#570 and the memory issues** in Stable 2? *Default: after it.*
6. **Resuming inside a time-lapse, and Cellpose on Z-stacks over time?** *Default: after Stable 2.*
7. **Version number?** *Default: v0.12.0.*
