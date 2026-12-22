# Stable 2 checklist

What still separates `main` from **Stable 2** (v0.12.0), the release preprocessing should then stay at
for a while (goal in the [roadmap](roadmap.md#stable-2-owner-2026-12-12); owner, 21 December 2026:
with 3-D tested on the OpticalFlow3D dataset, and Cellpose for time-lapses).

State of 22 December 2026, `main` at `4fd5ecb3`. This page changes no rule: the
[contract](../advanced/contract.md) and the code describe the present.

## 1. What is left before the tag

| # | Item | State |
|---|---|---|
| 1 | Acceptance test on real volumes (the Z-stack set is on `main`: #807, #814, #817) | done: the three rows below; open: the wording of the mask object counts (they are per plane, not per 3-D object), to be fixed before the release |
| 2 | Fixes from the audit of the reports | being written |
| 3 | Saturation | being written |
| 4 | H&E flags | being written |
| 5 | The tissue rule | being written |
| 6 | The illumination check | being written |
| 7 | Speed fixes on branch `claude/speed-0.12`: #853 (after a fix), #859 (if its review passes); #858 (merges when its CI is green) | #857 is merged; #854 does not go into v0.12.0 |
| 8 | The ChatGPT audit prompts `kd` and `jv` and their answers, triaged and fixed | after items 2 to 6 |
| 9 | The reports of the test datasets, read again (by a microscopist) | after items 2 to 6 |
| 10 | Full test suite, then: notes, `RELEASE_REF`, tag, Colab check on the tagged commit (#597) | last ([release checklist](release-checklist.md)) |

**Acceptance on real volumes (22 December 2026)**, tested on `main` e116a8f7 with #844 and #845; later merges are
covered by the full suite before the tag.

- *Masks on Z-stacks:* checked on public real data (idr0062a with manual labels; 12 BBBC050 embryos with two
  ground-truth mask types) and on a real time-lapse with computed masks. All 1,540 mask planes and their images
  equal an independent reading. Mismatched masks are refused. Open: mask object counts are per plane, not per
  3-D object (the wording is being fixed before the release).
- *OME-Zarr volumes:* the same volumes converted by the package, and four stores written independently with zarr
  (NGFF 0.4 and 0.5, pyramids, 3-D chunks, labels inside), give identical pixels, axes, sizes, channel names and
  masks. Not covered: stores written by other software.
- *Interrupted and resumed runs on Z-stacks:* 199 forced stops during staging, publishing, clean-up and the masks
  step, with one and three workers. Every resumed run gave result files byte-identical to an uninterrupted run,
  apart from the time written and the checksum that depends on it. Twelve stops left a harmless hidden
  temporary file.

Also open and wanted before the tag, small: the leftovers of draft #617 (#861), the text of the
intensity check when too few images can be compared (#852). Not in v0.12.0: #855 (one new image as a small
run, for live analysis), #854.

Done since the first version of this page: the Z-stack set (#807, #814, #817), #602 and #430
(rows of an earlier run kept after an upgrade; the folder tagged without confirmation), #696 and #796
(notebook cell 1), #596 and #820 (`otsu_separation`), the real-Cellpose time-lapse test.

## 2. Open issues

88 issues are listed in the table, the rest in section 1. Checked
against GitHub on 22 December 2026 (97 open). **Not blocking** means: no wrong result and no lost
data is known from it. The speed and memory issues were sorted from their text; their code was read for
only a few of them, so some may already be fixed.

| Group | Issues |
|---|---|
| Partly done; what is left is in other bricks or is clean-up | #369, #592, #593, #595, #596, #601, #603, #815, #861 |
| Edge cases, not blocking | #151, #403, #420, #427, #450, #531, #539, #542, #674, #681, #824, #825 |
| Memory limits near their bounds | #342, #350, #358, #359, #360, #383, #385, #393, #432, #671, #678, #679, #692, #693, #721, #743, #806 |
| Speed | #77, #78, #91, #102, #108, #141, #378, #380, #417, #419, #424, #425, #429, #444, #468, #522, #570, #613, #672, #732, #842 |
| Wanted later: masks, pictures, metadata, conversion | #144, #164, #166, #167, #172, #609, #644, #666, #714, #718, #750, #837, #856, #860 |
| Wanted later: entry, settings, refusals | #583, #598, #600, #615, #616, #618, #626, #636, #662, #665, #843 |
| Tests only | #152, #331, #802, #818 |

Kept open on purpose: #438 (closes after item 1 and the wording fix), #529 (lazy OME-Zarr on real data), #602 (the first part is
done; #837 is its follow-up), #840 (the roadmap issue). **Could be closed by the owner:** #297 (the branches
are gone), #573 (the report is merged; the lab check is with the owner), #763 (only a line in
the Spec's list of codes is left).

## 3. Older pull requests

| Pull request | Recommendation |
|---|---|
| #617 (first version of volumes) | close; what it still had is in #861 |
| #855 (a small run per new image) | draft for live analysis; after v0.12.0 |
| #854 | not in v0.12.0 |

## 4. Questions for the owner, with the default used until answered

1. **#837:** keep rows whose values did not change after an upgrade, with "values unchanged since version X"?
   *Default: after Stable 2.*
2. **#843:** `RUN_FOLDER_STALE` should say first "find out why the file changed"; this needs an ADR 0007
   amendment. *Default: after Stable 2.*
3. **#570 and the memory issues** in Stable 2? *Default: after it.*
4. **Resuming inside a time-lapse, and Cellpose on Z-stacks over time?** *Default: after Stable 2.*
5. **OpticalFlow3D:** does its test block the tag? *Default: only if it shows a fault of preprocessing.*
