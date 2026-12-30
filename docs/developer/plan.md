# Decision ledger

The owner's decisions about preprocessing, by question number. Code, tests and other repositories
cite them as "plan §12 question N" and the former plan's sections as "plan §N", so numbers and
section numbers never change.

This page says **what was decided and why**. The exact rule of today is in the
[contract](../advanced/contract.md); where the two differ, the contract and the code are right.
The full text of each question, with its history, is in Git:

```bash
git show v0.12.0:docs/developer/plan.md
```

New decisions are added at the end, with date and owner.

## Where the plan's sections went

| Cited as | Rule of today |
|---|---|
| plan §2, folder hierarchy | [contract §1](../advanced/contract.md), [Organise your data](../organise-your-data.md) |
| plan §3, axes | contract §2 |
| plan §4, histograms | normalization contract; [the histogram table](../advanced/histogram-table.md) |
| plan §5, passes and memory | contract §9 and the `planes` module: headers first, then one plane at a time; a plane over the memory limit is read in blocks with the same result |
| plan §6, output table | contract §9 |
| plan §7, incremental updates | contract §9, §9.2 and §9.4 |
| plan §8, messages | contract §8; [every message code](../advanced/user_guide.md#reference-g-every-message-code) |
| plan §9, statistics | normalization contract. Groups pool counts, never per-image statistics |
| plan §10, milestones (`PP-n`) | Done by v0.4.0; the [changelog](../../CHANGELOG.md) and Git |
| plan §11, acceptance checks | The test suite |
| design v0.4 §N | [archive/design-v0.4.md](archive/design-v0.4.md) |

## 12. Questions and decisions

"Replaced" means that a later decision changed it; the number is kept so that a citation still
leads somewhere.

### Input, folders and identity

- **1. Channel names.** Recorded from the header. Names that differ at the same channel number are
  the error `channel_names_differ`; there is no override. Outer spaces are trimmed and recorded,
  inner spaces compared exactly (#37, #42).
- **2. Several images in one file.** Level 0 only; more than one series is an error.
- **3. RGB samples axis.** `S` is proposed as C and confirmed like any role.
- **4. Significant bits.** Recorded for information; they never change the binning.
- **5. System files.** Ignored without a message; the check of `single` and of equal names ignores case.
- **6. Damaged files.** Excluded by an explicit list. Since v0.12.0 a damaged image among good ones
  is left out and named by itself (contract §6, §8).
- **7. A fourth folder level.** An error, so that no images are dropped silently.
- **12. OME-Zarr.** Read as input beside TIFF, level 0, with the axes its metadata declare; `zarr` is
  an optional extra. The conversion part is replaced by 46 and 59.
- **18. OME-NGFF labels.** Read as masks, never analysed as images.
- **20. Position identity (D02).** Condition, biological repeat, technical repeat and `position_id`
  (the image name without its extension). Two equal names in one folder are `duplicate_position_id`.
- **23. A folder named `single`.** Accepted in lower case when it is alone in its place: a level with
  one member.
- **36. Name endings (D85).** `position_id` also removes the endings of other image formats.
- **61. Technical repeats.** Only folders with an image to analyse are counted.
- **64. Links.** First only followed inside the selected folder. **Replaced** on 20 December 2026
  (PP2): a link out is followed, recorded and warned about; `link_loop` and `linked_twice` stay errors
  (contract §1).
- **70. Which folder may hold which.** The masks folder holds only masks: the experiment, the copies
  and the output folder may not be inside it. An output folder that holds both experiment and masks
  is allowed.
- **95. Linking to images kept elsewhere.** Asked on 4 December 2026; answered by PP2 (see 64).

### Axes, sizes and Z-stacks

- **17. Plane coordinates.** `z` and `t` are always written, 0 for an axis the image lacks. (`c` left
  the rows with 27.)
- **24, 25. Physical sizes.** Each axis keeps its own unit; OME-Zarr sizes come from the OME-NGFF
  scale. Nothing is assumed when the scale is missing.
- **38. Shared rules (D86).** Preprocessing owns the length units, label range (int32), header axes,
  identity text, source checks and the comparison of pixel sizes (equal within 0.1 % of the larger,
  not transitive). Other bricks call them (contract §16). A plain TIFF's resolution tags are never a
  calibration (D-c).
- **44. Masks one pixel high or wide.** 2-D masks: Y and X are never dropped as length-1 axes.
- **45. Axis check.** Roles are compared with the header. A Y/X swap or a contradiction is an error;
  nothing is read transposed. A plain stack is read with the confirmed roles and the warning
  `axes_not_named`.
- **49. Stated pixel sizes.** In `calibration.csv`; the most specific statement applies; the stated
  size wins over the header, with a warning. A run reads the file and never writes it.
- **53. Sizes of absent axes.** Not recorded; a statement for one is the warning
  `calibration_axis_absent`.
- **60. OME-Zarr axes and calibration.** Read only with the declared roles
  (`ome_zarr_axes_mismatch`); a store that does not name its axes is refused. A malformed scale is
  unknown and a warning, not an error.
- **66. Sizes that do not fit in micrometres.** Unknown, never infinite or zero, with a warning; a
  stated one is refused. Every command exits with 1 when it prints an error.
- **68. Sizes and plane counts are compared by role** once the roles are confirmed.
- **72. Units and partial sizes.** A size without a supported unit is unknown. `partial_pixel_size` and
  `non_square_pixels` warn and do not stop the run.
- **76. Z-stacks.** First refused. **Replaced** (Spec ADR 0010 VZ32): the user chooses, without a
  default, to keep them as volumes or to project them (`z_stacks_not_chosen`). Still true: one 2-D
  mask is never shared by several planes, and a time-lapse mask has its image's time points.
- **77. Projection.** By `convert --project max|mean|sum`, without a default. The pixel type depends
  only on the input type, the method and the number of slices; a result that is not exact is refused.
  Masks are never projected.

### Reading, histograms and checks

- **15, 16. Large planes.** Read in blocks when over the memory limit, with the same histograms, and
  said before and after the run. A plane stored compressed in one piece stops the run.
- **19. Normalization brick.** Owns histograms, table format, pooling and normalization.
- **21. Dataset consistency.** Balance, pixel sizes and plane counts are warnings and never block.
- **27. Channels in columns.** One row per plane of all channels; channels are read one at a time.
  Statistics are never pooled across channels unless asked (#104).
- **29. Image type.** Suggested from the headers, used only when confirmed; RGB needs three integer
  channels.
- **30. Intensity checks.** Computed from the table, never blocking; their limits are recorded.
- **34. Histogram range.** `minmax` by default, or `robust`; a changed range recomputes every row.
- **79. Different channels per unit.** Allowed: the same ID is the same stain, an absent channel stays
  blank, never zero. RGB units beside channel units stay refused
  (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`).
- **82. Several images at once.** One image per thread; outputs are the same for any number.
  `max_ram` only with `"auto"`; the reserve is 256 MiB. The default is `"auto"` under half the
  available memory on every route (owner, 7 December 2026).

### Masks

- **32. Masks.** A folder outside the experiment, paired by name; the mask step suggests how types
  relate and decides nothing. Plane identity: a mask names its own Z or T axis, never guessed (#36).
- **50. A mask that names X before Y** is refused (`mask_layout`); masks are never reordered.
- **56. The `masks` command** uses the run's recorded inputs; a changed value holds for that scan only.
- **67. `same_objects`** is a maximum one-to-one matching at the given overlap (contract §15.1).
- **74. A child split equally between parents** has no parent (`ambiguous_parent`).
- **75. A 2-D mask with named axes on a multi-plane image.** Replaced by 76. `check` takes
  `--missing-as-singleton` as `run` does.
- **80. `parent_labels`.** One value per parent, in any number of pieces. Pieces are counted
  8-connected everywhere.
- **81. Binary masks (Spec ADR 0005).** Connectivity 8, fixed; one helper converts, and each conversion
  is recorded once. A `binary` file holds 0 and at most one other value.
- **83. Old binary checks** made before that rule count as unchecked.
- **87. Hashing within one press.** A SHA-256 may be reused only while the file's identity is
  unchanged.

### Experiment design and description

- **22. Repeats and comparability.** Same folder name, same repeat, until the user pairs otherwise.
  Comparability is asked per repeat and never assumed.
- **40, 42, 43. Reading a design file.** One strict reader for every brick; an unreadable file is kept
  and refused, never replaced by a default.
- **57. Design template.** **Replaced:** `experiment_design.csv` is now derived from the description
  and never read back (contract §12).
- **62. Doubled or unnamed columns** in a design file are refused.
- **63. The design belongs to its output folder** and is never carried to another.
- **78. The description** (`morphobricks.toml`, Spec experiment-v1). Header names are proposed as IDs
  only when valid as they stand; a mask has no default representation; publication records are
  append-only. A description is required (`A_DESCRIPTION_REQUIRED`).
- **84. Fast mode.** The draft is always saved; publishing is refused while an image contradicts the
  one channel list.
- **94. Gaps for new users (v0.10.1).** `describe --id`, `declare-masks --ignore` with
  `ignored_masks.toml`, `tissue-mask` creating a masks folder: decided by the owner on 4 December 2026.
  The other choices of that pull request (the image type following the description,
  `--rgb-header-override [FOLDER]`, `check` reporting an undeclared mask type as an error) are
  **pending the owner's review**.

### Runs, outputs and reuse

- **8. A failed publication** leaves the earlier results; now by 69.
- **47. When a row is reused.** Same fingerprint, labels, roles and row-changing settings. A plain
  stack's confirmation covers only the files it was given for.
- **48. Modes.** `restart` and `full`. A later run takes every input it is not given from the earlier
  one and names each change. An exclusive lock guards the output folder.
- **51. Images added after a run.** Opening the run is refused (`UnrecordedFilesError`); there is no
  opt-out.
- **52. File permissions.** Those of a plain `open()`; an existing file keeps its own.
- **54. `z` and `t`** of a read are whole numbers, otherwise a `TypeError`.
- **55. A stopped run** says what it did write.
- **65. `--log`** may not write over an input or an output, and is checked first.
- **69. Resume and publication.** Rows are staged per image; the manifest is the commit; readers read
  by SHA-256 (contract §9.4). A folder swapped by a symbolic link was rejected: Windows, Drive and
  copied folders do not keep links.
- **71. An earlier run fills the notebook** by the run's own rule; an edited value stays.
- **73. Findings F1 to F11.** A rerun that differs only in its time keeps the earlier time. `convert`
  keeps the stored order of dimensions; a stated reshape or reorder is not in v0.4 (#144 keeps both
  options).
- **85. Earlier work** in the output folder is restored on the press of the scan button; *Start fresh*
  deletes nothing.
- **88. Folders are read only when a button is pressed**, never while typing.
- **92. `RUN_FOLDER_STALE`** says through its `reason` whether the content changed or the file was
  only touched; a touched file is still refused.

### Copies

- **59. Named-axis copies (`convert`).** Images only, into a folder the user names; the originals are
  only read. (1) X and Y sizes survive a relabelling only when equal. (3) The tree holds the whole
  experiment. (6) A changed original is refused, never updated in place. (8) 64-bit integers are
  refused as OME-TIFF. (14), (16) The record and the copies' SHA-256 are checked when a run is opened.
  (17) Header and pixels come from the same version of a file. (18) Memory sizes are parsed exactly.
  The other points are in contract §17.
- **46. Removed in v0.4.0:** `convert_tiffs`, the shims of the code that moved to normalization, and
  the functions that read a Y/X swap transposed.

### Notebook

- **26, 31. Embedding.** Other bricks may embed the first two steps with their own words, without the
  output folder and without the design ([development.md](development.md#notebook-ui-guidelines)).
- **58. One notebook file** for Colab and JupyterLab, pinned to one commit (`RELEASE_REF`). An
  installed package is trusted by its recorded commit, never by its version (#371). On Google Drive the
  lock cannot guard a folder across sessions: one session per output folder.
- **86. Cellpose weights.** Choosing a model and pressing the button is the consent to download it,
  from a pinned revision and checked by SHA-256. No model or device is ever replaced by another.
- **9, 10, 11, 13, 14.** Early layout questions of the notebook; replaced by the seven-step app.

### Settings and the entry of other bricks

- **89. Settings (Spec ADR 0011).** Declared once in `defaults.toml`; five functions with the same names
  in every brick; the `settings` command.
- **90. Entry pieces (Spec ADR 0007).** Built here and used by the other bricks (contract §21).
- **91. Run-level fits (Spec ADR 0012).** `fit_scaling`, the repeat groups and the border rule live
  here (contract §22).
- **93. Code identity.** `pip`, `setuptools` and `wheel` are left out of it, because no brick computes
  with them (3 December 2026, **for the owner's review**).
- **96. Python workflow.** One set of functions for every route (`workflow`), 4 and 5 December 2026.
  Decided by the owner: one core with thin routes; one rule for the image type (given, else described,
  else the earlier run's); the header's suggestion is never applied. **Pending the owner's review:** the
  names of the functions, the frozen `FastStatements` object, and that a Python publication never
  replaces a draft saved in the notebook.

### Releases

- **28, 33, 35, 37, 39, 41.** What v0.1.0 to v0.3.4 hold: the [changelog](../../CHANGELOG.md).
