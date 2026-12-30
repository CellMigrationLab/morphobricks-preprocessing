# Roadmap

What is not done. Finished work is in the [changelog](../../CHANGELOG.md), decisions in the
[decision ledger](plan.md). Stable 2, the version preprocessing stays at for a while, is **v0.12.0**.
Its goals are in issue
[#840](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/840).

## Open issues (29 December 2026)

| Topic | Issues |
|---|---|
| Report checks over time, over depth and on slides | [#871](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/871) |
| Volumes: what the first draft had and `main` does not | [#861](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/861), [#438](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/438) |
| Full-size stain maps and regions of the tissue mask (Spec ADR 0015 I2, IC4) | [#714](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/714) |
| Mask relations: a subset or a class of one population; how complete the masks were | [#644](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/644), [#166](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/166) |
| `convert`: a stated page reshape, or one common order of dimensions | [#144](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/144) |
| More experimental metadata: controls and contrasts | [#172](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/172) |
| Entry codes and records that differ from the Spec | [#618](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/618), [#662](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/662), [#665](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/665) |
| Release tags and notebook pins | [#597](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/597) |
| Speed, without a wrong result | [#108](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/108), [#378](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/378), [#570](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/570), [#613](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/613) |

Known limits without an issue: linked OME-TIFF sets are refused, not read; missing rows of CCITT
(fax) TIFFs cannot be detected; image levels and a cached mask reader
([lazy windows](design/lazy-windows.md#7-still-open)) wait for the Spec and for a user.

## Owner decisions

Numbers never change: other repositories cite them. Dates are in 2026.

1. Compare groups (step 4): its intensity checks were removed (14 December).
2. Large slides: G1 to G4 and A3 are in Stable 2 (14 December).
3. The SVS baseline step ([#294](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/294))
   was reopened, for `.svs` only (12 December).
4. The ADR 0005 BM15 amendment for the tiled tissue mask was accepted (13 December).
5. Spec #118: an automatic dead-code check after Stable 2; the unused functions are removed in Stable 2;
   flow IDs in docstrings after Stable 2 (15 December).
6. Documentation gates block at a release, not on every pull request (15 December).
7. No 0.10.2 tag: Stable 2 is the next minor version (15 December).
8. Z-stacks are opened in Stable 2 (16 December).
9. In Stable 2 (16 December): quality values of images read in parts do not depend on the memory limit;
   missing OME-Zarr chunks are counted, warned for images and reported for masks
   ([#739](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/739)); `run` refuses a
   run folder made by a newer version (Spec #138). "Newer" means a later `manifest_version` only; the
   refusal is `RUN_FOLDER_VERSION` (17 December).
10. After Stable 2 (16 December): read linked OME-TIFF sets directly (refused today) and make full-size
    stain maps ([#714](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/714)). The
    small image copies stay unused. Missing rows of CCITT (fax) TIFFs cannot be detected: a documented
    limit.

## Decided, not started

**Dead-code gate (Spec #118).** An automatic dead-code check, and flow IDs in docstrings, after Stable 2
(owner, 15 December 2026).

**Quick checks before analysis (owner, 2 November 2026).** Two optional checks that only flag fields of
view to look at. Nothing is excluded or corrected.

| | Q1, unusual fields | Q2, doubtful masks |
|---|---|---|
| Measures | One embedding per whole field (MorphoEmbed) | Area, solidity, eccentricity, border share, count and objects per parent (MorphoObjects) |
| Finds | Out of focus, debris, bubbles, empty fields | Tiny or merged objects, holes, cells without a nucleus |

Decided for both:

- A check runs when its brick is installed. Neither brick is needed for `check` or `run`, and no extra
  installs one: preprocessing finds the check through a Python entry point and never imports a brick
  by name.
- A field is compared only within its own condition and biological repeat, with the intensity checks'
  statistic. A group under their minimum of 5 images is "not checked", never "passed".
- A missing brick, a missing weight file or a failing check is reported as "not run", with the reason.
  Nothing is downloaded or replaced.
- Preprocessing owns the interface, the outlier statistic, the table and the report. The bricks own
  their algorithms.

Still to decide: the model of Q1, the time allowed per field, and where the two checks are offered.

**Mixed image types in one experiment.** RGB beside separate channels is refused
(`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`). It needs a dataset that asks for it and the owner's decision.
