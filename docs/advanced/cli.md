# Command-line reference

The command line, `morphobricks-preprocessing` (or `python -m morphobricks_preprocessing`, which
works the same way), runs preprocessing from a terminal or a script: it describes an experiment,
checks it, computes the histograms and checks, converts and declares masks. The notebook and
Python are the other two routes. For the standard workflow, follow
[Register your dataset](../usage.md); for what each route can and cannot do, see
[Three ways to run it](user_guide.md#1-three-ways-to-run-it-and-where-they-differ). This page
lists every command and option. Message codes are explained in
[Every message code](user_guide.md#reference-g-every-message-code). Installing the package also
installs the command; the optional extras (`zarr`, `he-mask`) are on
[Installation in detail](installation.md).

## Commands at a glance

| Command | What it does | Needs a published description? |
|---|---|---|
| `describe` | Previews the experiment description, or publishes it with `--publish` | No (it creates it) |
| `declare-masks` | Declares mask types (or skips them) in the published description | Yes |
| `check` | Checks folders, image headers and masks without reading pixels; suggests axis roles | Yes |
| `run` | Computes or updates the histogram table and prints the intensity and channel checks | Yes |
| `masks` | Checks the mask pixels of a run and reports how the mask types relate | Yes |
| `calibrate` | Shows or states pixel sizes in `calibration.csv` | No |
| `convert` | Writes named-axis copies, OME-Zarr copies or 2-D projections of the images | No |
| `convert-mask` | Writes new masks from a checked mask (objects, or one mask per class) | Yes (and a run) |
| `tissue-mask` | Writes a provisional H&E tissue region mask for 8-bit RGB images | Yes (and a run) |
| `settings` | Writes the effective settings to a file or the screen | No |
| `example` | Writes 12 small public images with cell and nucleus masks, to try the tools | No |

## The standard order

1. `describe my_experiment` to preview, then `describe ... --publish` to publish.
2. `declare-masks`, only if your analysis uses masks.
3. `check my_experiment`.
4. `run my_experiment` (with `--masks my_masks` if you use masks).
5. `masks --output my_experiment_MorphoBricks_Preprocessing`, only if you use masks.

```bash
morphobricks-preprocessing describe my_experiment
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels \
    --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment
morphobricks-preprocessing run my_experiment
```

This assumes that every image holds collagen and fibronectin in that order, that the image axes
are named correctly and that your biological repeats were prepared and acquired comparably.
Replace the channel names and date with your own and review the proposed IDs before accepting
them. The default output folder is `my_experiment_MorphoBricks_Preprocessing`, next to the
experiment folder; give it to the MorphoBricks tool that analyses your images.

`calibrate` (pixel sizes the images do not record) and `convert` (wrong or missing axis names,
OME-Zarr, Z-stacks) are used when needed; run preprocessing again after `calibrate`, and
describe the copies after `convert`. `convert-mask` and `tissue-mask` come after a run and are
followed by `declare-masks`, `run` and `masks` again.

## Describe your experiment (`describe`)

Use it first, and whenever you want to see how the folders compare with a published
description. Why each statement matters (IDs, pairing, comparability, channel layouts) is on
[Describe your experiment](describe-your-experiment.md).

```bash
morphobricks-preprocessing describe my_experiment
```

Without `--publish`, `describe` prints in plain language the draft description the folders
allow: the ID proposed for each condition, technical repeat and biological repeat, each repeat
with its folders and image counts, and every question still open with what you have to do
(choose or accept an ID, confirm that the folders of a repeat were prepared and acquired under
the same circumstances, say what each of two controls is compared against). It lists the open
questions only while some remain, each heading naming only the options that can answer what is
left (`--id`, `--accept-ids`, `--comparable`, `--confirmed-on`), and says when your options
answer them all.

- It reads the folder structure and, to compare a published description, the image headers. No
  pixel is read, and a preview writes nothing: no output folder, no draft, no description.
- A folder whose name cannot be an ID (such as `control` or `z`) gets no proposal and is never
  repaired: name it with `--id`.
- The draft is always built from the folders. An `experiment_design.csv` in the output folder
  (from an earlier version, say) is not read and proposes or prefills nothing.
- Images need not be three folder levels deep: images directly in condition folders
  (`my_experiment/ctrl/field_01.tif`) or in the experiment folder itself (one OME-Zarr mosaic,
  say) have the repeat and acquisition `single`.
- Nothing is confirmed by the command. An ID, the comparability of a repeat, a reference and the
  removal of a folder are your answers; the command never answers for you and never fills in a
  date.

### Publishing in fast mode

Fast mode is the default for a new description. When every imaging unit has the same channels
in the same order, state them once and publish in one command:

```bash
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels \
    --accept-ids --comparable --confirmed-on 2026-12-04 --publish
```

- `--channels` are the channel IDs of the tagged unit, the first acquisition in folder order with a
  readable image (the output names it and its header names), in source order C0, C1, ...; its header
  names are confirmed as those channels' header names.
- When the headers name the listed channels in another order, `describe`, `check` and `run` warn
  (`channel_order_differs_from_header`) and propose the header's order. The channels may be swapped:
  correct the list, or go on if you know that the header is wrong.
- When a listed name is nearly, but not exactly, a channel name in the headers, `describe` warns
  (`channel_name_not_in_header`). Correct a typing error; a name of your own needs nothing.
- Every image's header is checked against the list first. An image with other channels, names
  in another order, other names or another image type is listed
  (`R_FAST_LAYOUT_CONTRADICTION`) and nothing is written.
- Give `--comparable` only if the samples of each biological repeat were prepared and acquired
  comparably. Never give it just to get past the question.
- `--confirmed-on` is the day of your statements; it is never read from the clock.
- The same command given again [adds folders that joined since](#a-well-a-condition-or-a-day-added-later).
  Use the notebook to edit an existing
  description, change repeat pairing or describe acquisitions with different channel lists or
  orders, tagging those acquisitions on their own (see [Different channel
  layouts](describe-your-experiment.md#different-channel-layouts-strict-answers)).
- While the output folder holds answers saved in the notebook (`morphobricks.draft.json`), the
  command publishes nothing (`R_DRAFT_EXISTS`): finish and publish them in the notebook.
- If `describe` refuses to publish because some image headers do not name their axes or state
  their channel count, name the axes in the notebook or with
  [`convert`](#named-axis-copies-convert).

### Options

| Option | Meaning | Default |
|---|---|---|
| `EXPERIMENT` | The experiment folder (required) | |
| `--output FOLDER` | The folder that holds, or will hold, `morphobricks.toml` | `EXPERIMENT_MorphoBricks_Preprocessing` beside the experiment |
| `--exclude PATH` | Leave out an image, relative to the experiment folder (repeatable) | none |
| `--channels ID,ID,...` | Channel IDs in stored order, when all acquisitions share them. In PowerShell, put the list in quotes: `--channels "COL,FN"` | none |
| `--image-type channels\|rgb` | `channels`: separate stains or markers; `rgb`: colour images (then `--channels R,G,B`). Never inferred | none |
| `--accept-ids` | Accept every proposed ID; review them with a preview first | off |
| `--id FOLDER=ID` | Give a folder an ID without renaming it (repeatable) | none |
| `--planned FOLDER` | A folder you will add later, such as `control/day2/A01` (repeatable) | none |
| `--comparable` | Your statement that each biological repeat's folders were prepared and acquired comparably | off |
| `--confirmed-on YYYY-MM-DD` | The date of your statements | none |
| `--rgb-header-override [FOLDER]` | The three interleaved samples are R, G, B although the TIFF header does not say RGB (repeatable with a folder) | off |
| `--strict` | Per-acquisition channel descriptions, completed and published in the notebook | off (fast mode) |
| `--axes ROLES` | Your roles for the stored dimensions, as for `run`, when the image headers do not name them, for example `ZYX` | from the headers |
| `--missing-as-singleton`, `--no-missing-as-singleton` | Confirm that a dimension absent from an image has size 1, for example plane images beside Z-stacks | off |
| `--publish` | Validate and save the description; without it, show a preview only | off |
| `--consumer ID` / `--no-consumer` | Fast mode only: check the description for the app that will read the run (below) / check none | none: nothing is checked |
| `--consumer-manifest ID=PATH` | A bundled consumer manifest (repeatable) | none |

### Naming an ID yourself (`--id`)

`control` and `files` are reserved words of the description (`E_FORBIDDEN_FIELD`), so such a
folder gets no proposal and `--accept-ids` cannot accept one. Name it with `--id` (repeatable),
for a condition, biological-repeat or technical-repeat folder:

```bash
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels \
    --id control=ctrl --accept-ids --comparable --confirmed-on 2026-12-04 --publish
```

- The ID is used exactly as typed and checked with the notebook's rules. A forbidden word, an ID
  already used by another folder (also in another upper or lower case) or `single` for a folder
  that is not `single` is refused, naming the option to give again (`--id control=<ID>`), and
  nothing is written.
- The folder keeps its name; only the description's ID differs.
- A folder name used at two levels (a condition and a technical repeat both called `a`) needs the
  level: `--id condition:a=A1`, `--id repeat:a=...` or `--id technical:a=...`.
- When `--id` names every ID, `--accept-ids` is not needed. Without `--channels`, `describe --id`
  shows the draft with your IDs.
- `--id` is for a new fast-mode description. With a published description or `--strict` it is
  refused; name those IDs in the notebook.

### Colour files whose header does not say colour (`--rgb-header-override`)

Some scanners (and some public H&E datasets) store red, green and blue as three interleaved
samples per pixel under the TIFF photometric interpretation minisblack. Fast mode refuses them
(`R_FAST_LAYOUT_CONTRADICTION`, `image_type`) and adds a line naming this option. If the three
samples are red, green and blue in this order, say so:

```bash
morphobricks-preprocessing describe my_experiment --channels R,G,B --image-type rgb \
    --accept-ids --comparable --confirmed-on 2026-12-04 --rgb-header-override --publish
```

- Without a folder the statement covers every acquisition; `--rgb-header-override ctrl/repeat_01`
  (repeatable, an acquisition folder relative to the experiment) covers only that one. Both forms
  together are refused.
- Give the experiment folder before the option, or it is taken as the option's folder.
- It records `rgb_header_override = true` on those acquisitions, exactly as the notebook's Image
  type card does (see `R_IMAGE_TYPE_CONTRADICTS_HEADER`). An image that is not three interleaved
  samples is still refused (`R_RGB_OVERRIDE_NOT_THREE_SAMPLES`).
- It needs `--channels R,G,B --image-type rgb`; without `--channels` the command says so and
  writes nothing. It is a statement of a new fast-mode description only: for a published
  description, or in strict mode, record it in the notebook.

### When a description is already published

Without the options of a new description, `describe` changes nothing in a published one. It compares it with the folders instead: how
many acquisitions are as published, which are new or gone, which image counts changed, which
units' image headers no longer fit their published channels and which repeats must be confirmed
again. The headers are compared as the notebook compares them on reopening, so a header
rewritten under the same file names is a change on both routes.

A header change alone reopens no repeat (only a change of a unit's ordered channel list, its
folders or the pairing does): the repeat keeps its date, and `run` stops until the description
fits the headers again. Fix it in the notebook by giving the channel the new header name or
tagging the channels again; a saved header name that a new tag drops is confirmed there with
**Yes, this header name changed**.

### Outputs and exit status

| Situation | What `describe` prints | Exit |
|---|---|---|
| Preview (no `--publish`) | The draft, or the comparison with the published description | 0 |
| `--publish`, every question answered | Publishes `morphobricks.toml` and prints the next commands (for Z-stacks, those that keep them and those that make 2-D copies; you choose; none when their dimensions are arranged differently, with what to do) | 0 |
| `--publish` with a question open, or a draft from folders without the fast-mode options | `Not published. What is missing:` and every item | 1 |
| `--publish`, published description matches the folders | `Nothing to publish` | 0 |
| `--publish`, published description differs only in the image headers | No answer is missing; the run stops until the headers fit | 1 |
| `--publish`, published description no longer matches the folders | The new, gone or changed folders; the file is left as it is | 1 |
| Fast-mode options (`--channels`, `--image-type`, `--accept-ids`, `--comparable`, `--confirmed-on`) with a published description, answers unchanged | Adds the new folders, or says that nothing changed ([below](#a-well-a-condition-or-a-day-added-later)) | 0 |
| The same options with other answers, or `--id`, with a published description | Refused | 1 |
| An error (experiment folder not found, unreadable description, refused ID) | The error | 1 |

### A well, a condition or a day added later

Give the whole command that described the experiment again, with the day on which you confirm the new
folders:

```bash
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels \
    --accept-ids --comparable --confirmed-on 2026-12-05 --publish
morphobricks-preprocessing run my_experiment
```

- New folders are added. Every published answer stays, with its date.
- `--comparable` and `--confirmed-on` confirm the repeats that a folder joined, on the same day too.
- The new folders must have the same channels in the same order. If not, describe them in the notebook.
- An ID that is already published cannot be changed this way.

**Planned folders.** During an acquisition, name the folders before their images exist:

```bash
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels \
    --accept-ids --comparable --confirmed-on 2026-12-04 --publish \
    --planned control/day2/A01 --planned drug/day2/B01
```

- They are kept in `planned_folders.json` in the output folder, not in the description. The plan you give
  last replaces the one before.
- You can plan at any time, also on a later day: give the whole command with the day of the plan. The
  description and its dates stay as they are. Without `--publish`, nothing is saved.
- A live session can then measure their images as soon as they are saved, provisionally.
- When the acquisition ends, give the command again without `--planned`. It adds the folders and confirms
  their repeats, now that you have seen the images. `run` refuses folders that were not added.

## Declaring existing masks or adding new masks (`declare-masks`)

Declare each mask type before running preprocessing with those masks: right after publishing
the description, or later for masks added to an existing run. An undeclared mask type is refused
by `run` (`R_MASK_TYPE_NOT_DECLARED`). How to arrange the masks folder and what each
representation means for later tools is on [Masks](masks.md). With `--masks`, a warning names a
mask type whose first TIFF mask is not stored as whole numbers, which `run` refuses, and a type
declared `binary` whose first mask holds several values, which `masks` refuses. Only that one mask
is opened: `run` and `masks` still check them all.

Prerequisite: a published description in `--output`.

```bash
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing \
    --masks my_masks --type Cells=instances
morphobricks-preprocessing run my_experiment --masks my_masks
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

| Option | Meaning | Default |
|---|---|---|
| `--output FOLDER` | The output folder holding `morphobricks.toml` (required) | |
| `--type TYPE=REPRESENTATION[:ID]` | Declare a mask type (repeatable) | none |
| `--ignore TYPE` | Skip a mask type you do not use: its exact folder name, file-name ending or OME-Zarr label name (repeatable) | none |
| `--change-type` | Correct the representation of a type that is already declared: give the right one with `--type` | off: refused |
| `--masks FOLDER` | The masks folder, used to check the mask-type names (the pixels are checked later by `masks`) | none |

- `TYPE` is the mask type: its folder name, or the file-name ending of masks such as
  `image_01_cp_masks.tif` (see [Organise your masks](../organise-your-data.md#organise-your-masks)).
- `REPRESENTATION` is `instances` (one positive label per object, such as Cellpose output),
  `binary` (foreground and background: a region) or `parent_labels` (one label per group of
  objects). There is no default; nothing is guessed from the files.
- The mask ID is the mask type unless you give another after a colon. Give one when the type is
  not a valid mask ID (`--type nuclei-mask=binary:nuclei`), or to give a file-name ending a
  clearer name (`--type cp_masks=instances:Cells`).
- A type that is already declared otherwise is refused (`mask_already_declared`), so its meaning is
  never changed by accident. When the declaration was wrong, `--change-type` changes it on purpose;
  the refusal prints that command. The mask keeps its ID. Results made with the old representation
  are not used any more: an analysis refuses the earlier run (`RUN_FOLDER_STALE`) and the earlier
  mask check (`A_MASK_UNCHECKED`) until you have run `run` and `masks` again.
- `--masks` also checks each type against the masks folder (no folder there that differs only in
  upper or lower case). A type that has no folder and no masks there is named with the folders
  there are: a refusal when the type also needs an ID (`mask_type_not_found`), else a warning.
- OME-Zarr label images (`<image>.zarr/labels/<type>`) need no `--masks`. The command then prints
  the next commands without it (`run EXPERIMENT --output FOLDER`, the experiment folder left out
  when a run of the output folder records it).
- `check` reports an undeclared mask type exactly as `run` refuses it
  (`R_MASK_TYPE_NOT_DECLARED`, naming the type). Its fix names both ways out: `--type
  TYPE=instances` (or `binary` or `parent_labels`, each with what it means) to use it, `--ignore
  TYPE` to skip it.
- Ignored types are recorded in `ignored_masks.toml` in the output folder, and `check` and `run`
  skip them. A declared type cannot be ignored; do not declare and ignore the same type.
  Declaring an ignored type with `--type` uses it again. Run preprocessing after changing the
  list.

```bash
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing \
    --type Cells=instances --ignore OtherLabels
```

Outputs and exit status: the command updates the published description safely and prints what
it declared and the next commands (`run`, then `masks`). It exits with 0 on success, also when
every type was already declared as asked (an identical declaration changes nothing). It exits
with 1, writing nothing, when neither `--type` nor `--ignore` is given, when a `--type` is
malformed, or when a type is already declared otherwise and `--change-type` is not given. If the
ignore step fails after new declarations were saved, those declarations remain saved and the command says so. The Python equivalent is
`morphobricks_preprocessing.mask_declare.declare_masks`.

## Checking before a run (`check`)

Use it after publishing, and after changing images, masks or exclusions, to see what a run will
analyse. Prerequisite: a published description; without one, `check` prints
`A_DESCRIPTION_REQUIRED`, writes nothing and exits with 1.

```bash
morphobricks-preprocessing check my_experiment
morphobricks-preprocessing check my_experiment --masks my_masks \
    --exclude ctrl/repeat_01/field_03.tif
```

`check` reports an image whose header states another number of channels than the description, and an
acquisition whose images are all damaged or excluded, as `run` refuses them. An image whose pixels
are damaged is only found when `run` reads it; `check` says so when it passes.

`check` inspects the folders, image headers and supplied masks; it does not measure image pixels
and does not perform every validation of the published description that `run` performs. It
prints what will be analysed, the label tree, the number of images per condition and biological
repeat (with `!` marking unbalanced ones), the mask types found (each mask checked from its
header), the problems found, the suggested axis roles and the suggested image type. The
suggested roles are the headers' own, so without `--axes` the only axis finding it can give is the
`axes_not_named` warning of plain stacks; when all is well it says that every image names its
axes and the roles agree. It warns about an OME-Zarr image whose chunks are too large for a later
tool to read it in windows (`chunks_too_large_for_windows`), and about images that `run` refuses at
its default memory limit (`plane_over_memory_limit`, `compression_not_bounded`; `run --memory-limit`
takes a higher one).

In an output folder that already holds a run, `check` without `--exclude` or `--masks` uses that
run's exclusions, masks folder and mask axes, as the next `run` does, and says so. To check other
images or masks than the earlier run used, give `check` the `--exclude`, `--masks` and
`--mask-axes` options you will give `run`.

| Option | Meaning | Default |
|---|---|---|
| `EXPERIMENT` | The experiment folder (required) | |
| `--output FOLDER` | The output folder with the published description | `EXPERIMENT_MorphoBricks_Preprocessing` beside the experiment |
| `--exclude PATH` | Leave out an image, relative to the experiment folder (repeatable) | the earlier run's |
| `--axes ROLES` | The axis roles you will give `run` ([axis roles](#axis-roles---axes)). `check` then judges the images with these roles, and refuses what `run` refuses about them | the roles the headers suggest |
| `--masks FOLDER` | The masks folder (see [`run`](#computing-the-histograms-run)) | the earlier run's |
| `--mask-axes TYPE=ROLES` | The axes of a mask type (see [`run`](#computing-the-histograms-run); repeatable) | the earlier run's |
| `--missing-as-singleton`, `--no-missing-as-singleton` | Confirm that an image lacking a dimension has size 1 along it | the earlier run's answer, else no |
| `--keep-z-stacks`, `--no-keep-z-stacks` | Keep images with several depth slices as volumes: every run opens every plane to check it, and no histogram or QC metric is computed for them | the earlier run's choice, else none: Z-stacks stop with `z_stacks_not_chosen` |
| `--remove-stale-lock` | Remove the lock of a stopped run ([locks](#locks-logs-and-pasted-commands)) | off |

Outputs and exit status: `discovery_report.json` and `discovery_report.txt` in the output folder.
Exit 0 when no error was found, 1 when an error is reported (warnings do not change it).

## Computing the histograms (`run`)

`run` validates the description and the confirmed axis roles, then computes one intensity
histogram per channel of every image plane (`plane_histograms.parquet`). A rerun reads only new
or changed images, and every Z-stack kept as a volume. Prerequisite: a published description (`A_DESCRIPTION_REQUIRED`, nothing
written, exit 1 otherwise). The files it writes are described on
[Outputs and quality control](outputs-and-quality-control.md).

```bash
morphobricks-preprocessing run my_experiment
morphobricks-preprocessing run --output my_experiment_MorphoBricks_Preprocessing
```

### Axis roles (`--axes`)

`--axes` gives one role per dimension of the images, in their stored order: `X`, `Y`, `Z`, `C`,
`T`, or `-` for a length-1 dimension without a role. For example, `--axes CYX` is for images
stored as channels, then rows, then columns; `check` prints the suggested value. Roles are never
taken from metadata without being stated: `--axes` is needed only when some images are plain
stacks whose metadata do not name their axes. When every image names all its axes, `run` uses
those roles without `--axes`, and still checks them. When an axis has several planes and the headers
do not name it, `describe` and `check` print one `run` command for each role that fits, and you
use the right one. Images with several depth slices need a
choice, `--keep-z-stacks` or [`convert --project`](#projecting-z-stacks); without one, `check` and
`run` stop (`z_stacks_not_chosen`). With `--keep-z-stacks`, `check` prints what reading them will
take, and so does a `run` that reads every image. See
[Z-stacks: keep them or project them](calibration-and-conversion.md#z-stacks-keep-them-or-project-them).

`run` checks the axes with the roles given. When all is well it says that every image names its
axes and the roles agree, and names the plain stacks whose roles are recorded as confirmed;
otherwise it prints the errors naming the images, the likely cause and the two fixes, and stops
(exit 1). Axis problems are explained on
[Calibration, axes and conversion](calibration-and-conversion.md#axis-roles).

### What a rerun reuses

A later `run` in the same output folder needs neither the roles nor the experiment folder again:
it uses the experiment folder and everything else the earlier run recorded there. That covers
the axis roles (`--axes` is needed again only for plain stacks that are new or changed), the
masks folder and mask axes, the exclusions, the image type, the bins and the histogram and
intensity settings.

- An option given that differs from the recorded value is used, and the report names the change
  and its effect.
- Without an experiment folder and without one recorded, `run` stops with
  `experiment_not_recorded`. Giving an experiment folder other than the recorded one (for
  example after moving it) is reported as a change: every row is read again from the new place,
  and plain stacks must be confirmed again with `--axes`.
- A rerun that changes nothing leaves `run_manifest.json` exactly as it was, its `written_at`
  included, so later tools that recorded its SHA-256 still accept it; the report records the
  rerun. `written_at` is the only field of a run's outputs excluded from byte identity, given the
  same inputs, settings and output folder path; `run_execution.json` is not a result.
- The first run after an upgrade of preprocessing or normalization reads every image again and
  recomputes its histograms and image quality values. `run` says so before it starts, with the
  reason and roughly how long it takes; the runs after it reuse them.
- `--lab-links` is never taken over: give it to each run it belongs to.

### Image type

The description records separate-channel images as `channels` and colour images as `rgb`; the
`--image-type` option of `run` uses the older name `fluorescence` for `channels`. The published
description is the authoritative record of what your channels are: correct it there, not with
this option. The type a run uses is the one given (`--image-type`, or `image_type=` in Python),
else the one type the published description declares for every acquisition, else the earlier
run's; the rule is the same on the command line, in the notebook and in Python. `run` prints the
type and where it comes from. The type the image headers suggest is shown when it differs and
never applied. `rgb` for images that are not three channels of a whole-number pixel type stops
the run (`rgb_not_possible`).

### Options

| Option | Meaning | Default |
|---|---|---|
| `EXPERIMENT` | The experiment folder | the one the run in `--output` recorded |
| `--output FOLDER` | The output folder with the published description and results | `EXPERIMENT_MorphoBricks_Preprocessing` beside the experiment |
| `--axes ROLES` | Roles of the stored dimensions (see above) | the headers' named roles, or the earlier run's |
| `--image-type fluorescence\|rgb` | The image type (see above) | the description's one type, else the earlier run's |
| `--exclude PATH` | Leave out an image, relative to the experiment folder (repeatable) | the earlier run's |
| `--no-exclude` | Clear the earlier run's exclusions so every image is analysed again | off |
| `--masks FOLDER` | The external masks folder (see below) | the earlier run's |
| `--no-masks` | Stop using the recorded masks folder, with the mask axes stated for its masks (those of OME-Zarr label images are kept); deletes no file | off |
| `--mask-axes TYPE=ROLES` | The axes of a mask type (see below; repeatable) | the earlier run's |
| `--missing-as-singleton`, `--no-missing-as-singleton` | Confirm that a dimension absent from an image has size 1. Reconciles missing length-1 dimensions; does not keep Z-stacks (`--keep-z-stacks` does) | the earlier run's answer, else no |
| `--keep-z-stacks`, `--no-keep-z-stacks` | Keep images with several depth slices as volumes: every run opens every plane to check it, and no histogram or QC metric is computed for them | the earlier run's choice, else none: Z-stacks stop with `z_stacks_not_chosen` |
| `--mode restart\|full` | `restart` reuses the rows of unchanged images, except after an upgrade; `full` recomputes every row and check. Both keep your confirmations and replace the results only when the run succeeds | `restart` |
| `--verify-content`, `--no-verify-content` | Reuse rows (earlier or staged) only when each image's content SHA-256 is the recorded one, not only its size and modification time. This reads each file whole: twice for an unchanged image, three times for one the run computes (its pixels are read too). Turning it on or off recomputes every row; the manifest records an opt-out | the earlier run's choice, else on |
| `--settings FILE` | A settings file (TOML, or JSON by its `.json` suffix; see [`settings`](#writing-a-settings-file-settings)). Each `[common]` key it names is used, the others keep the earlier run's value, else the default; the run prints those left at their default. Options on the command line win over the file | none |
| `--bins N` | Bins per channel of an image plane | depends on the pixel type |
| `--histogram-range minmax\|robust` | Range of histograms that are not exact (float images, integer images with more values than bins): each plane's minimum to maximum, or between the robust quantiles with the pixels outside counted separately. 8- and 16-bit histograms are the same either way | `minmax` |
| `--robust-quantiles LOW HIGH` | Quantiles in percent of the robust range, also used by the range check | `0.01 99.99` |
| `--memory-limit SIZE` | Working-memory limit per plane, such as `2GiB` or `1.5GiB`: a whole number of bytes above 0 (`1.5` or `0.5B` are refused before anything is read) | `1GiB` |
| `--workers N\|auto` | How many images are read at once, each in its own thread; `1` reads one after another. `auto` without `--max-ram` reads small images (fewer than 4 million pixel values, all planes and channels) one at a time. A number drops a `max_ram` from the `--settings` file. Results are identical with any value; it is not recorded and changes nothing on the next run | `auto` |
| `--max-ram SIZE` | The memory budget of `auto` workers, such as `8GiB` (256 MiB of it kept for the run itself); `0` for no cap. Refused with a number of workers | half the memory available at the start, rounded down to 0.1 GiB |
| `--lab-links FILE` | Record lab-tool provenance from a JSON file (see below); changes no result | none |
| `--confirm-repeat-codes` | Confirm the `repeat_codes` of `--lab-links` for this run | off |
| `--consumer ID` / `--no-consumer` | Check the run for the app that will read it (below) / check none; never taken over from an earlier run | none: nothing is checked |
| `--consumer-manifest ID=PATH` | A bundled consumer manifest (repeatable) | none |
| `--outlier-limit N` | Robust deviations beyond which an image is reported | `3` |
| `--saturation-limit FRACTION` | Fraction of saturated pixels above which an image is reported | `0.01` (1 %) |
| `--min-images N` | Fewest images the image comparison needs | `5` |
| `--repeat-fold-limit N` | Report two biological repeats of a condition when the brightest is N times the dimmest or more; above 1 | `1.5` |
| `--image-fold-limit N` and 14 more | From which size the report page names something: one option for each of the [report page limits](settings.md#report-page-limits), its name with dashes | the limit's own default |
| `--log FILE` | Write technical details to a file ([rules](#locks-logs-and-pasted-commands)) | none |
| `--remove-stale-lock` | Remove the lock of a stopped run ([locks](#locks-logs-and-pasted-commands)) | off |

What each setting changes, and the matching settings-file keys, are on [Settings](settings.md).

Workers and memory: with `auto`, at most the number of CPUs, and as many images as the largest
image's estimated working memory fits in the memory cap. Without `--max-ram`, small images are
read one at a time. When the available memory cannot be read, or the default cap cannot hold
the largest image, images are read one at a time and this is reported. An image that alone
needs more than a `--max-ram` you give stops the run before any pixel is read
(`image_over_max_ram`).

`--exclude` and `--no-exclude` together are an invalid command line (exit 2).

### Masks in a run

`--masks FOLDER` names the external masks folder, separate from the experiment folder: one
subfolder per mask type, or the mask type as an ending of each file name
(`image_01_cp_masks.tif`). OME-Zarr label images are found automatically. `run` stops on a mask
error and records the masks in `run_manifest.json`. A masks folder other than the one an earlier
run recorded does not reuse the mask axes stated for that folder's masks: state them again (those
of OME-Zarr label images are kept). Each mask type must be declared first
([`declare-masks`](#declaring-existing-masks-or-adding-new-masks-declare-masks)).

`--mask-axes TYPE=ROLES` gives the axes of a mask type, one role (`Y`, `X`, `Z` or `T`) per axis
as stored, stated once per type: `Cells=TYX` for plain stacks of time points whose files do not
name their axes. A 2-D mask needs none. `Cells=YX` for masks of time-lapse images (one 2-D mask
shared by every plane) is refused (`shared_mask_not_supported`): a mask has its image's time
points. Masks are never reordered.

### The next app (`--consumer`)

A MorphoBricks tool that reads the run can declare in a
`morphobricks_consumer.toml` which images it accepts: time-lapses, volumes, RGB, several
channels, a channel count. With `--consumer ID` the run (or `describe --publish`) is checked
for that app from the image headers, before any pixel is read, and refused with
`R_CONSUMER_DIMENSIONS_NOT_ALLOWED` naming the app, every image it would refuse and why, and
what you can do here (leave the images out with `--exclude`, choose another app, or
`--no-consumer`). Nothing is published then. The tool must be installed in the same Python
environment, or its manifest file given as `--consumer-manifest ID=PATH`. A tool that declares
nothing (MorphoFeature today) cannot be named. Without `--consumer` nothing is checked and
nothing is refused: the run records which apps were available (`consumer_check` in
`run_manifest.json`, contract §9.6). `--consumer` with `--no-consumer`, or `--consumer` twice, is
a usage error (exit status 2).

```bash
morphobricks-preprocessing run my_experiment --consumer morphoobjects
```

### The lab-links file

`--lab-links` takes a JSON file of lab-tool links (for example LabChronicle). It is recorded in
`run_manifest.json` only (`lab_links`), and the notebook does not offer it.

- It holds exactly the keys `repository_url`, `commit` (the full 40- or 64-character lowercase
  SHA) and `experiment_path`, as non-empty text. It may also hold `repeat_codes`, which maps each
  lab-tool repeat code to a biological repeat ID of the description (for example
  `{"R001": "repeat_01"}`).
- Any other key, a value of another type, an empty value, spaces around a value, or a key given
  twice is refused before anything is read (`lab_links_invalid`).
- A `repository_url` holding a credential is refused (`lab_links_invalid`): a password,
  `user:password@` in any form, or a user name before `@` in a URL whose scheme is not `ssh`,
  `git+ssh` or `ssh+git` (because `https://TOKEN@host/...` carries a token). So is a query string
  or fragment (`?` or `#`). The refusal does not repeat the URL, and a credential is never
  written to the manifest. An SSH remote's login name (`git@host:lab/db.git`,
  `ssh://git@host/...`) is kept.
- With `repeat_codes`, the run prints each pair and refuses the file without
  `--confirm-repeat-codes` (`lab_links_repeat_codes_not_confirmed`), also when a code is spelled
  like the ID: the lab tool's codes and the description's IDs are separate names.
- The links change no result: no row, digest, cache or other file.

### What `run` writes and prints

`run` writes `experiment_design.csv`, derived from the description (an output for later tools;
nothing reads it back), and the report `discovery_report.json` and `discovery_report.txt` on
every run, also one that stops (`status` `stopped` or `written`, with the SHA-256 of the manifest
it describes). A run that stops says so, says that no table or manifest was written, and names
what it did write: the report. Only a run refused before it starts (another run holds the lock,
or no description is published) writes nothing.

After writing, `run` prints the intensity checks of the table, grouped by kind, each with the
channel, the image or biological repeat and the values compared, and what to do once per kind.
It also says how many images were not compared with others because their condition and biological
repeat has fewer images than `--min-images`: for those, "no intensity warnings" covers only the
checks of each image on its own.
Under **Notes** it lists the checks that could not be made (for example the repeat shift check
of a condition with only one biological repeat); these are not warnings. It draws no plots
(the report page, `report.html`, does).

Then it prints the channel check: the channels of each well or dish compared with the same
channels of the other wells or dishes of its condition (a treatment effect is not reported when
the condition has at least 3 others). It gives these warnings, and lists the channels it could
not check:

- `channel_unlike_others`: a channel does not look like the same channel elsewhere.
- `possible_channel_swap`: for example "channels DAPI and GFP look swapped".
- `ambiguous_channel_swap`: channels that look swapped in more than one way the check cannot tell
  apart (the pairs within `pair_tolerance`, 0.5 by default, of each other); it names them all and
  no pair.

A cycle of three channels (A shows B, B shows C, C shows A) is not a swap and gives three "does
not look like" warnings. A swap made in every unit of a condition is not found. The report page
shows the same check. These are warnings only:
nothing is changed or blocked, and the exit status does not change.

The channel check's limits, `pair_tolerance` included, are recorded in `run_manifest.json`
(`channel_identity`). They have no command-line option or notebook field. To apply others, call
`check_channel_identity` with `ChannelIdentitySettings(pair_tolerance=...)` from
`morphobricks_preprocessing.channel_identity` in Python, which recomputes nothing.

Read these warnings as prompts to look, not as verdicts:

- With very noisy data (units that differ by about 30 % per channel) false warnings are frequent:
  in a simulation, 171 of 300 runs without any swap gave a warning and 59 a false swap.
- Images stored as floating-point numbers but converted from whole-number data, with medians near
  zero (for example a sparse 8-bit channel stored as 0-1 floats), can give false "unlike others"
  warnings that the same images stored as 8-bit do not.
- The same experiment in 16 bits and as 0-1 floats gives the same findings only while the
  channel's high percentile is above about 333 counts; below that, the whole-number files have a
  floor that floats do not.

How to act on each warning is on [Outputs and quality control](outputs-and-quality-control.md).

Exit status: 0 when the run completed, 1 when it was refused or stopped (an axis, mask,
description or image error), 3 when it completed without a damaged image, which it names.
Other warnings never change it.

## Checking the masks (`masks`)

Run it after `run` when your analysis uses masks, before using the masks in another MorphoBricks
tool; skip it otherwise. It checks the mask pixels against their declared representation and
reports how the mask types relate. Prerequisites: a published description and a run whose masks
are declared ([`declare-masks`](#declaring-existing-masks-or-adding-new-masks-declare-masks)).

```bash
morphobricks-preprocessing masks my_experiment --masks my_masks
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

Like `run`, it uses what the run in the output folder recorded: the experiment folder, the masks
folder, the mask axes and the exclusions (`--no-exclude` clears the exclusions for this scan).
Without an experiment folder and without a run recording one, it stops with
`experiment_not_recorded`. A value you give that differs from the recorded one is used for this
scan and printed as a change; the run keeps its recorded value until you give it the new one.

It reads every image's masks, one image at a time, and prints for each mask type whether its
labels are separate objects (`instances`), labels spread over many pieces (`grouped`, such as
mitochondria labelled with their cell's number; pieces are counted 8-connected, so two pixels
touching only at a corner are one piece), a single value per image (a true/false mask or one
object) or empty. Then it prints which types lie inside which, with the counts behind it (for
example how many cells hold 0, 1, 2, or 3 or more nuclei), and the hierarchy of direct parents:

```text
Hierarchy (direct parents only):
    Organoid
        Cells
            Nuclei
                Nucleoli
            Vesicles
```

- Nucleoli inside nuclei inside cells have the nuclei as their direct parent.
- Two mask types are reported as segmenting the same objects when at least 90 % of the objects
  of both are matched one to one, each object matched at most once (two halves of one cell are
  one match, not two).
- An object that lies exactly as much in two or more objects of the other type is given no
  parent, whichever has the lower number. When that share would make it inside (a nucleus exactly
  half in each of two cells), it is not counted as inside and is listed under "Objects given no
  parent" (`ambiguous_parent` in the report); a smaller tied share is counted as split.
- These are suggestions from the pixels, not decisions: you name each mask type and check the
  relationships in the tools that use them.
- Label 0 is the background and objects have positive labels. A mask with a negative value stops
  the command with a message naming the mask, and no report is written.

| Option | Meaning | Default |
|---|---|---|
| `EXPERIMENT` | The experiment folder | the one the run in `--output` recorded |
| `--output FOLDER` | The output folder of the run | `EXPERIMENT_MorphoBricks_Preprocessing` beside the experiment |
| `--masks FOLDER` | The masks folder | the run's |
| `--mask-axes TYPE=ROLES` | The axes of a mask type, as for `run` (repeatable) | the run's |
| `--exclude PATH` | Leave out an image (repeatable) | the run's |
| `--no-exclude` | Clear the run's exclusions for this scan | off |
| `--verify-content`, `--no-verify-content` | Also compare each mask's content SHA-256 before and after it is read (each mask is read whole twice more) | the run's setting, else off |
| `--log FILE` | Write technical details to a file | none |
| `--memory-limit SIZE` | Working-memory limit of the mask reads, such as `2GiB`: an image's masks are read whole when they fit, else by row bands with the same results; masks that cannot be read within it are refused (`mask_step_memory`), never read whole | `1GiB` |
| `--remove-stale-lock` | Remove the lock of a stopped run | off |
| `--inside-pixel-share X` | Share of a child's pixels in one parent for it to be inside | `0.5` |
| `--inside-object-share X` | Share of the children inside for a mask type to be inside another | `0.9` |
| `--parent-larger-share X` | Share of the inside children whose parent is larger | `0.9` |
| `--same-objects-iou X` | Minimum overlap of two objects, divided by their combined area, for a match | `0.5` |
| `--same-objects-share X` | Share of the objects of both types matched for "the same objects" | `0.9` |
| `--grouped-label-share X` | Share of a grouped mask's pixels carrying the parent's label | `0.99` |
| `--grouped-median-pieces X` | Median pieces per label above which a mask is grouped | `2` |

The thresholds are fractions from 0 to 1. For example, `--inside-object-share 0.8` calls a type
inside another when 80 % of its objects (not 90 %) lie inside, and `--same-objects-iou 0.7` asks
for a closer match before two types count as the same objects. The values used are printed and
written in the report.

Outputs and exit status: `mask_relationships.json` in the output folder (see
[Outputs and quality control](outputs-and-quality-control.md)). The output folder's lock is held
from before the first mask is read until the report is written: when another run holds it, the
command stops with `output_locked` before reading any mask. A mask that changes after its header
was read or while its pixels are read (a segmentation still writing it) stops the command with
`mask_changed_during_scan`, naming the mask; no report is written and an earlier
`mask_relationships.json` is left as it was. A mask too large for `--memory-limit`, such as a
whole-slide tissue mask, is read by bands of rows with the same report; masks that cannot be read
so (a Zstandard or PackBits TIFF over the limit) stop the command with `mask_step_memory` before
any mask is read. The command exits with 1 when an error blocks it or
when no masks are found, and 0 otherwise. Problems with masks are on
[Troubleshooting](troubleshooting.md#masks-and-segmentation).

## Stating pixel sizes (`calibrate`)

Each image's pixel size (X and Y) and z-step (Z) come from its metadata. When the metadata give
none, or the wrong one, state them in `calibration.csv` in the output folder. Nothing is ever
guessed: an image with neither is uncalibrated, and the report says so. When and why to calibrate
is on [Calibration, axes and conversion](calibration-and-conversion.md).

Prerequisite: none (no published description is needed), but the sizes are recorded only by the
next `run`: run preprocessing again after every change.

```bash
morphobricks-preprocessing calibrate my_experiment --size . XY 0.65 um
morphobricks-preprocessing run my_experiment
```

```bash
# 0.65 um pixels for the whole experiment; a 2 um z-step for one condition
morphobricks-preprocessing calibrate my_experiment --size . XY 0.65 um --size treated Z 2 um
# one image measured in pixels on purpose (deliberately uncalibrated)
morphobricks-preprocessing calibrate my_experiment --pixels treated/repeat_01/field_01.tif XY
# show the statements, or remove one (the metadata are used again)
morphobricks-preprocessing calibrate my_experiment
morphobricks-preprocessing calibrate my_experiment --remove treated Z
```

| Option | Meaning | Default |
|---|---|---|
| `EXPERIMENT` | The experiment folder, to find its default output folder | none (give it or `--output`) |
| `--output FOLDER` | The output folder | `EXPERIMENT_MorphoBricks_Preprocessing` beside the experiment |
| `--size TARGET AXES SIZE UNIT` | State a physical pixel size (repeatable) | none |
| `--pixels TARGET AXES` | Use pixel units for these axes on purpose; the pixels are not rescaled (repeatable) | none |
| `--remove TARGET AXES` | Remove the statements for TARGET along AXES; the metadata are used again (repeatable) | none |
| `--remove-stale-lock` | Remove the lock of a stopped run | off |

Without `--size`, `--pixels` or `--remove`, the command shows the current statements. Removals are
applied first, then the statements in the order given.

- The target is `.` (the whole experiment), a folder (a condition or repeat) or an image,
  relative to the experiment folder with `/`, spelled exactly as on disk. Only `.` and `./` are
  the whole experiment. A target of only slashes, backslashes and `.` steps (`/`, `//`, `\`,
  `.\`, `./.`, `.//`, `././`) names no folder and is refused (`calibration_target_root`); `.\`
  and `./.` were read as the whole experiment before and are no longer accepted. A line of
  `calibration.csv` edited by hand to such a target (for example `/`) now stops the run with
  `calibration_unreadable`, naming the line.
- The most specific statement applies: an image's own over its folder's, a folder's over the
  whole experiment's.
- Each axis is stated on its own (`XY` states both with the same size), so Y and X never trade
  sizes.
- Units are pm, Å, nm, µm (`um`, `micron`), mm, cm or m.

You may also edit the file in a spreadsheet. Its columns are `target,axis,size,unit`, with an
empty size and the unit `pixels` for a pixel statement:

```text
target,axis,size,unit
.,X,0.65,um
.,Y,0.65,um
treated,Z,2,um
treated/repeat_01/field_01.tif,X,,pixels
treated/repeat_01/field_01.tif,Y,,pixels
```

What a run does with it:

- A run reads the file and never changes or removes it (also with `--mode full`, or when it
  stops).
- The next run records each image's sizes with their source (`header`, `stated` or `pixels`),
  names the change in its report, and recomputes no row.
- A stated size that differs from the metadata is a warning (`calibration_differs_from_header`);
  the stated size is used.
- A Z (or time) size is recorded only for images that have that axis: a max projection whose
  metadata still give the z-step of its stack gets no Z size, and a statement for an axis some
  images lack is a warning naming them (`calibration_axis_absent`).
- In Python, `write_calibration(calibration, output_folder)` writes the file.

`calibrate` never writes inside the experiment folder. An output folder that is the experiment
folder or inside it (also through a link) is refused with `output_inside_experiment` before
anything is created or written. The check is against the experiment folder you give or, with
only `--output`, the experiment the run in that output folder recorded. With only `--output` and
no run there yet, no experiment is known, so give the experiment folder too
(`calibrate my_experiment --output my_experiment_MorphoBricks_Preprocessing ...`). The command
still runs in that case, but prints a note on the error output (stderr) that it could not check
that the output folder is outside the experiment. The note is not an error and does not change
the exit status.

Outputs and exit status: `calibration.csv` in the output folder (written holding the folder's
lock), and the statements printed. Exit 0 on success; 1 when neither the experiment nor
`--output` is given, when the output folder is inside the experiment, when another run holds
the lock, or when a statement or the file is refused (`Nothing was changed`).

## Named-axis copies (`convert`)

`convert` writes copies of the images in a new folder; the originals are only read. Use it when
the metadata of some images name their axes wrongly (the errors `axes_yx_swapped`,
`axes_contradict_header`, `axes_x_before_y`) or not at all (the warning `axes_not_named`) and you
are sure of the roles; to save images as OME-Zarr; or to project Z-stacks to 2-D (without
`--project` their copies keep every slice). The reasons and
worked examples are on [Calibration, axes and conversion](calibration-and-conversion.md).
Prerequisite: none; it works on the original experiment.

```bash
# Correct axis metadata: write copies whose metadata name your roles
morphobricks-preprocessing convert my_experiment --to my_experiment_named --axes CYX
# Save a large fluorescence mosaic as OME-Zarr, so later tools can read it in windows
morphobricks-preprocessing convert my_experiment --to my_experiment_zarr --axes CYX --store ome-zarr
# Make maximum projections of Z-stacks (2-D copies)
morphobricks-preprocessing convert my_experiment --to my_experiment_max --axes ZCYX --project max
```

These axis orders are examples: give the stored order of your images. RGB TIFFs store their
colour samples last, so use `YXC` rather than `CYX`. `convert` does not check the order against
the file, so look at a copy.

| Option | Meaning | Default |
|---|---|---|
| `EXPERIMENT` | The original experiment folder (required) | |
| `--to FOLDER` | The folder for the copies: new or empty, outside the experiment, or the folder of an earlier conversion of this experiment (whose unchanged copies are kept) (required) | |
| `--axes ROLES` | Your roles for the original images, in stored order, exactly as for `run`; never taken from the metadata (required) | |
| `--store ome-tiff\|ome-zarr` | `ome-tiff`: correct the axis metadata where needed and copy the other images as they are; `ome-zarr`: convert every image read to OME-Zarr | `ome-tiff` |
| `--project max\|mean\|sum` | Project the Z slices of each image; Z must be among the roles | no projection; no default method |
| `--z-range START:STOP` | With `--project`: the Z slices to project | all slices |
| `--mask-axes TYPE=ROLES` | With `--project`: the axes of a mask type whose files do not name them, as for `run` (repeatable). Masks are never projected | none |
| `--exclude PATH` | Copy this image unchanged instead of converting it (repeatable); give the same exclusion whenever you describe, check or run the copies | none |
| `--missing-as-singleton` | Confirm that an image without a particular dimension has size 1 along it | off |
| `--output FOLDER` | The output folder of your runs on the originals, named in the next commands printed and where the masks folder is looked up | `EXPERIMENT_MorphoBricks_Preprocessing` |
| `--masks FOLDER` | The masks folder of the originals, to keep the copies out of it and check that projection can proceed; masks are never converted | the one recorded in `--output` |
| `--memory-limit SIZE` | Working-memory limit per plane | `1GiB` |
| `--remove-stale-lock` | Remove the lock of an earlier conversion into `--to` that was stopped | off |
| `--log FILE` | Write technical details to a file | none |

### What the copies are

`convert` writes the experiment's folders and file names into `--to`. The images with axis
problems become OME-TIFF whose metadata name your roles (Y and X are written rows then columns);
every other image is copied as it is. Each plane of a copy holds exactly the pixel values
preprocessing reads from the original with your roles: same pixel type, nothing rescaled. Large
planes are read and written in blocks within `--memory-limit`.

- Masks are never converted: keep using your masks folder, and keep the copies out of it
  (`copy_folder_overlaps_masks`; give `--masks` if your runs' masks folder is not the one
  recorded in the default output folder).
- Pixel sizes follow the roles. An axis you give another role than its metadata gets no size in
  the copy: after a Y/X swap the copy has no X or Y pixel size (the metadata's X size belongs to
  the axis you call Y), unless the metadata give X and Y exactly the same size, which is then
  kept. A depth step is never written as a time step. State the missing sizes with
  [`calibrate`](#stating-pixel-sizes-calibrate) if you know them.
- `convert` keeps each image's stored order of dimensions (`ZXY` stays three dimensions in that
  order, with your roles). It does not reorder images, so it cannot solve
  `inconsistent_dimensions` (images arranged differently, for example `CZYX` among `ZCYX`):
  export those images again in the same order, or process them as a separate experiment.
- A plain stack that holds several dimensions in one sequence of pages (for example channels and
  depth slices interleaved, read as `IYX`) cannot be converted either: one role per stored
  dimension cannot say how the pages split, and nothing guesses it. Save it again with its
  dimensions (for example as a hyperstack in Fiji, which writes ImageJ metadata naming them),
  then check it again.
- Images of 64-bit integers cannot be saved as OME-TIFF (`cannot_convert_pixel_type`); OME-Zarr
  (`--store ome-zarr`) keeps them as they are.
- Images whose planes cannot be read within the memory limit, and a folder without the space for
  the copies, are refused before anything is written. An original that changes while `convert`
  reads its metadata is refused (`source_changed_during_check`); convert again once nothing
  writes into the experiment.

The command prints what it wrote and the next commands, with the suggested `--axes` for the
copies and the output folder of your runs on the originals. Give that folder with `--output`:
without it the default output folder is named, which only works if your runs used it.

### The copies are a new experiment folder

Describe and publish the copies before `check` and `run`:

```bash
morphobricks-preprocessing describe my_experiment_max
morphobricks-preprocessing describe my_experiment_max --channels COL,FN --image-type channels \
    --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment_max
morphobricks-preprocessing run my_experiment_max
```

Projected copies always need their own description and output folder. Named-axis and OME-Zarr
copies are the one exception: if the originals already have a published description, give
`run` on the copies the output folder of your runs on the originals with `--output`. The design,
image type and stated pixel sizes are kept (the copies have the same names), the report says the
experiment is now the folder of copies, and every row is computed again. If you confirmed that
missing dimensions have size 1, confirm it again (`--missing-as-singleton`): the copies do not
add those axes.

### The conversion record

The conversion record, `.morphobricks-conversion.json` in the folder of copies, lists every image
with its original's and its copy's size and modification time, the copy's SHA-256, the roles,
the pixel sizes, the channel names and the significant bits.

- The run records the record's SHA-256 and warns when an original changes after the conversion
  (`conversion_source_changed`).
- A copy that changed (also a change that keeps the copy's size and time), went missing or was
  added since the conversion stops the run before anything but the report is written
  (`copy_changed_after_conversion`, an error). Later tools would refuse such a run: convert the
  originals again into a new folder and run on that one.
- Checking the copies reads each of them whole, so `check` and `run` on a folder of copies, and
  opening their run, take about one read of the copies longer.
- Later tools reading the run on the copies refuse it if the record is changed or removed
  afterwards, or if a copy no longer has the SHA-256 the record gives.
- A folder of copies made before v0.5.2 has a record of version 1, 2 or 3. `convert`, `run` and
  later tools read version 4 only and refuse it (`conversion_record_unreadable`, naming its
  version); nothing is converted. Convert the originals again into a new folder.

### Running `convert` again, and refusals

Running `convert` again with the same images and roles reuses the copies and only adds new
images; when nothing is added the record is left as it was. It never overwrites anything else:

- a folder holding other files, copies of other images or copies made with other roles is
  refused (`copy_folder_not_empty`, `copy_differs`);
- so is a folder holding a link or mount point anywhere below it (`copy_folder_has_links`), or a
  folder below it that cannot be read (`copy_folder_unreadable`); convert into a new folder then.

If it fails (`conversion_failed`, or `conversion_record_not_written` when its record cannot be
written), the folder is left as it was. The copies are written in a hidden work folder, `.mbconv`,
and moved into place together.

- If a conversion is killed while it writes the copies (the computer stopped, the Colab session
  ended), the next one removes that work folder, which the conversion marked as its own, and
  converts as if nothing had happened.
- If it is killed while it moves the copies into place, the copies already moved stay there
  without a conversion record. The next conversion cannot check them, so it refuses the folder
  (`copy_folder_not_empty`), names them and says they may be such copies. Remove those files (or
  convert into a new folder), then convert again.
- A file or folder named like a copy with `.partial` added is never removed: it is not the
  conversion's.

### OME-Zarr copies (`--store ome-zarr`)

`--store ome-zarr` writes every image that is read as an OME-Zarr image (OME-NGFF 0.4, named
`<image>.ome.zarr`, so its position ID is unchanged), with the same plan, lock, conversion record
and refusals as the OME-TIFF copies. The notebook's **Also save a copy as OME-Zarr** and Python's
`convert_experiment(..., store="ome-zarr")` write the same copies.

- RGB colour TIFFs are converted too (`--axes YXC`: their three samples become the copy's channel
  axis). OME-NGFF has no field for colour, so describe the copies with `--image-type rgb
  --channels R,G,B`; `run` then uses the type `rgb` the description declares.
- Aperio SVS slides (`.svs`) are written as their full-resolution baseline only. The default
  OME-TIFF store copies a slide unchanged (with its label and macro images) when its roles
  agree with its header, and refuses to rewrite one (`svs_needs_ome_zarr_copy`): use
  `--store ome-zarr` for slides.
- Writing the copies needs no extra package; reading OME-Zarr images needs the `zarr` extra.
- The copies are stored in chunks of one plane by at most 1024 x 1024 pixels (since v0.10.1;
  before, one chunk per plane), so a later tool can read a large slide in windows. Copies written
  before v0.10.1 are not rewritten by a new conversion into the same folder: convert into a new
  folder.

```bash
morphobricks-preprocessing convert my_experiment --to my_experiment_zarr --axes YXC --store ome-zarr
morphobricks-preprocessing describe my_experiment_zarr --channels R,G,B --image-type rgb \
    --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing run my_experiment_zarr
```

### Projecting Z-stacks

Whether to project Z-stacks or keep them is
[your choice](calibration-and-conversion.md#z-stacks-keep-them-or-project-them). `--project max`, `mean` or
`sum` writes projected copies; there is no default method, and `--project` without one is an invalid command line (exit 2). `--z-range 2:10` uses only those
slices of every image, zero-based with the end excluded (`4:5` is slice 4 alone); every image
must have them. `--z-range` or `--mask-axes` without `--project` is refused (exit 2). In Python:
`convert_experiment(..., projection=Projection("max", (2, 10)))`.

```bash
morphobricks-preprocessing convert my_experiment --to my_experiment_max --axes ZCYX \
    --project max --z-range 2:10
```

- Every image is written as a 2-D OME-TIFF (or a 2-D OME-Zarr image with `--store ome-zarr`) of
  the same folders and names. Its axes are your roles without Z (`ZCYX` becomes `CYX`), each
  (t, c) is projected on its own, and the Z size is not written to the copy (the record lists it
  as dropped).
- The pixel type depends on the input type and the method, never on the data. A maximum keeps
  it. A sum of 8-bit or 16-bit images is 32-bit and exact (`int32` for signed ones; 32-bit
  images give 64-bit floats holding the exact integer). A mean is a 64-bit float. A sum or mean
  that could not be exact is refused (`projection_cannot_be_exact`), never wrapped or clipped. A
  NaN stays NaN; a sum that overflows to infinity is refused (`projection_overflow`).
- The copy's OME-XML says how it was made, and the conversion record (version 4) holds the
  method, the slices used, the source's SHA-256, the types, the rounding and the dropped Z size of
  every image.
- Masks are never projected. Masks with depth slices are the warning `projection_masks_3d`: the
  images are projected and those masks are not carried (a run pairing them with the copies
  refuses them);
  2-D masks stay where they are and are used as they are, with the warning
  `masks_on_projected_images`: check that they were made on, or for, the projection. With
  `--masks`, masks of the images to project that could not be looked at (a masks folder that is
  missing or cannot be listed, a mask that could belong to two images or whose header cannot be
  read) stop the
  projection too (`projection_masks_unverified`): a mask not looked at is not taken for 2-D.
  A mask that could only belong to excluded images is ignored.
- OME-Zarr source images are not projected in this release (`projection_zarr_not_supported`):
  export TIFF copies of them first, or process the TIFF images separately. `describe` prints no
  `convert --project` command when an image is OME-Zarr.
- One folder holds one method and one slice range (`copy_differs` otherwise).
- The next commands printed name a new output folder (by default the copy folder's name with
  `_MorphoBricks_Preprocessing`): the projected copies are a different source, so the
  description, the design and the stated pixel sizes are entered again.
- A run on the copies records the projection in its manifest (`projection`: the method, the
  slices used, the source SHA-256 of every image), and the report says, for example, "max
  projections of slices 1:4". It reads the conversion record strictly: a record that is missing
  or does not match the run is refused, never read as a plain image.

### In the notebook

When step 2's axis check reports these images, a **Make named-axis copies (optional)** card
appears under it and calls the same functions as the command:

1. The roles are yours: those confirmed with **Confirm axis roles** (possible with only
   `axes_not_named`) or, while axis errors keep that button disabled, the roles shown once you
   pressed **Yes, the preview looks right** and then **Yes, write the copies with these roles**.
   Changing a role, or the answer about missing axes, takes that answer back. Nothing is taken
   from the header.
2. The folder for the copies is required and has no default: paste it or use **Browse…** (on
   Google Colab, **Copy path** in the **Files** panel). It is checked with the command's rules
   (`copy_folder_overlaps_experiment`, `copy_folder_overlaps_masks` against the masks folder of
   step 1 or of the run in the output folder, `copy_folder_not_a_folder`).
3. **What will happen** shows the command's plan from the headers only: the images written as
   OME-TIFF (with their axis code), those copied as they are (with `excluded`), the space needed
   and the free space. Any error that would stop the conversion, or a drive without the space,
   keeps **Make named-axis copies** disabled.
4. **Make named-axis copies** writes the copies with a progress bar, holding the folder's lock.
   Refusals are shown on the card with what to do. A folder locked by a stopped conversion shows
   its holder and **Remove the lock of a stopped run** (the rule of `--remove-stale-lock`).
5. Afterwards the card shows the folder, what was written, copied and reused, the path of the
   conversion record and what to do next. **Check the copies in step 1** sets the experiment
   folder to the copies, keeps the output folder (an empty box is filled with the originals'
   default) and checks again. Confirm the labels, the axis roles and the image type again; the
   design and stated pixel sizes are kept. If you pressed **Yes, they have a single plane
   there**, press it again. The card lists the copies whose relabelled Y or X has no pixel size
   (unless the header gave X and Y the same size): state them under **Pixel sizes** in step 1.

The card is not shown when another brick embeds step 1 without the output folder
(`folder_step(show_output=False)`).

Exit status of `convert`: 0 when the copies were written or reused; 1 when the conversion was
refused or failed; 2 for an invalid command line (including `--project` without a method and
`--z-range` or `--mask-axes` without `--project`).

## Converting a mask (`convert-mask`)

Some tools need objects where your segmentation gave a binary mask, or one mask per tissue class
where it gave a class image. `convert-mask` writes such masks as new files in your masks folder;
your mask is only read, and nothing is overwritten. The task is explained on
[Masks](masks.md#converting-a-binary-mask-to-objects).

Prerequisites: a published description and a run whose source mask is declared and has been
checked by [`masks`](#checking-the-masks-masks).

```bash
# the 8-connected objects of the binary mask TumorRegion, as the instances mask TumorObjects
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing \
    --mask TumorRegion --to-instances TumorObjects
# one binary mask per class value of the class image Tissue: Tissue_class1, Tissue_class2, ...
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing \
    --mask Tissue --to-classes Tissue
# the numbered cores of the tissue mask Tissue, as the instances mask TissueCores
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing \
    --mask Tissue --to-cores TissueCores
```

| Option | Meaning | Default |
|---|---|---|
| `--output FOLDER` | The output folder of the run (required) | |
| `--mask ID` | The declared mask ID of the source (required) | |
| `--to-instances NEW_ID` | Write the 8-connected objects of a binary mask as the instances mask NEW_ID | one of the three is required |
| `--to-classes PREFIX` | Write one binary mask `PREFIX_class<value>` per class value of a class image | one of the three is required |
| `--to-cores NEW_ID` | Number the separate pieces of a tissue mask as the instances mask NEW_ID | one of the three is required |
| `--smallest-core-mm2 AREA` | With `--to-cores`: the smallest area of a core, in mm². Smaller pieces get no number | `0.05` |
| `--image PATH` | Convert only this image, relative to the experiment folder (repeatable) | every image with a file of the mask |
| `--memory-limit SIZE` | The most memory a conversion may use, such as `4GiB`. A mask is converted whole, and one that needs more is refused before it is read; with `--to-cores` it is read in parts within the limit | no limit on the size of a mask; one that keeps its depth slices or time points together is refused when opening a plane needs more than `1GiB`. With `--to-cores`: `1GiB` |

- `--to-instances` takes a mask declared `binary`, with one depth slice (each time point is
  labelled on its own).
- `--to-classes` takes a class image (one 2-D plane of whole numbers, 0 the background) declared
  `parent_labels` or `instances`. Each class value v present gives `PREFIX_classv`; an image
  holding only 0 gives none ("no class present").
- `--to-cores` takes a binary mask with one depth slice and one time point, of an image with a
  pixel size. It is read in parts, so a whole slide fits; `--memory-limit` then bounds the rows
  read at once (default 1 GiB). Please check the number of cores it prints
  ([Numbering tissue cores](masks.md#numbering-tissue-cores)).
- A declared mask of which the run recorded no file is refused before anything is written
  (`mask_files_not_recorded`), as in the notebook.
- The new files go to `<NEW_ID>/<the image's folders>/<image name>.tif` in the masks folder, next
  to a `mask_lineage.jsonl` that records, for each file, the mask it was made from, how, and a
  digest of both. Running the same command again changes nothing.
- It stops at the first refusal and says why: a mask that is not declared, not checked yet or
  changed since the masks step (`A_MASK_UNCHECKED`: run `masks` again), a mask of the wrong kind,
  a label image inside an OME-Zarr image (only masks in the masks folder are converted), or a new
  mask ID that is already declared or whose files exist and were not made by this conversion.
  Images converted before the refusal stay converted.

Then, as the command prints: declare each new mask (its source type is its ID; `instances` for
`--to-instances` and `--to-cores`, `binary` for `--to-classes`), run preprocessing and `masks` again, and use it
like any mask. Python's `workflow.convert_masks` runs the same conversions, and the notebook card
**Convert a mask (optional)** under **Describe the masks** the first two.

Exit status: 0 when every image was converted (or was already), 1 at the first refusal, 2 when
`--output`, `--mask` or one of `--to-instances`, `--to-classes` and `--to-cores` is missing.

## An H&E tissue mask (`tissue-mask`)

For H&E images (a unit declared `image_type = "rgb"`), `tissue-mask` writes a binary region mask
of the tissue: everything but the empty glass. The task, with its preview, is explained on
[Masks](masks.md#he-tissue-masks).

Prerequisites: a published description and a completed run; 8-bit RGB images with three colour
channels, one depth plane and one time point; and the `he-mask` extra (see
[Installation in detail](installation.md)). Without it the
command names the extra to install and writes nothing (exit 1).

```bash
morphobricks-preprocessing tissue-mask --output my_experiment_MorphoBricks_Preprocessing \
    --to HETissue
```

| Option | Meaning | Default |
|---|---|---|
| `--output FOLDER` | The output folder of the run, holding `morphobricks.toml` (required) | |
| `--to NEW_ID` | A new, unused mask ID, such as `HETissue` (required) | |
| `--image PATH` | Create a mask only for this image, relative to the experiment folder (repeatable); other images receive no mask | every image of a unit declared rgb |
| `--masks FOLDER` | Only when the run has no masks folder: the new, empty masks folder to create and record | `<experiment>_masks` beside the experiment folder |
| `--rule RULE` | `he_tissue_v3`, the only rule: every kind of tissue (it kept 98.7 % of the tissue outlined on the cores used for development) | `he_tissue_v3` |
| `--route ROUTE` | `auto` (the whole image at once when it fits the memory budget, else by tiles), `whole_plane` or `tiled`; both write the same mask, and neither switches by itself after a refusal | `auto` |
| `--memory-limit SIZE` | The working-memory budget of each mask, for example `4GiB` (read as `run --memory-limit` reads it); a route that cannot be made to fit is refused, starting with the value to type | `1GiB` |
| `--workers N` | Threads computing the tiles of the tiled route. Each needs about 700 MiB more of `--memory-limit`; when it does not hold them all, fewer are used and the command says so. The masks do not depend on it | `1` |
| `--inspection MODE` | The pictures written for each mask, in `<mask ID>/inspection/`, one folder per image: `thumbnails` (nine pictures an image, at most 1024 pixels a side, usually 3 to 6 MB together: each channel, the mask over it, the two stain maps and what the mask leaves out), `none` (only the mask) or `full` (the same nine pictures: the mask is the full-resolution region). A reused mask keeps its pictures | `thumbnails` |

Inspect the masks (the notebook's preview, or the printed "kept" share) before declaring them.
The rule, its limits, where the files go, retries and reuse, and how a run without a masks folder
gets one are explained on [Masks](masks.md#he-tissue-masks). The command stops at the first
refusal; the masks of images written before it remain, as does a masks folder it created.
Run one `tissue-mask` at a time for a mask ID: two at once can lose lines of `mask_lineage.jsonl`.

Then declare the mask as `binary`, run preprocessing and `masks` again; the command prints these
commands with your folders. Use the mask as a region (in the next tool's settings,
`region_mask = "HETissue"`, for example in fiberfeatures), never as a set of cells or as
cell-mode labels.

The whole H&E route on the command line, for scanner TIFFs with no masks, a condition folder
named `control` (which cannot be an ID) and a header that does not say colour:

```bash
morphobricks-preprocessing describe my_experiment --channels R,G,B --image-type rgb \
    --id control=ctrl --accept-ids --comparable --confirmed-on 2026-12-04 \
    --rgb-header-override --publish
morphobricks-preprocessing run my_experiment
morphobricks-preprocessing tissue-mask --output my_experiment_MorphoBricks_Preprocessing \
    --to HETissue
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing \
    --type HETissue=binary --masks my_experiment_masks
morphobricks-preprocessing run --output my_experiment_MorphoBricks_Preprocessing
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

`tissue-mask` creates and records `my_experiment_masks` (the run had none) and prints the last
three commands with your folders. If the images are OME-Zarr with label images you will not use,
skip them first with `declare-masks --output ... --ignore LABEL`.

The notebook card **Make an H&E tissue mask (optional)** and Python's
`workflow.generate_tissue_masks` run the same function; see [Masks](masks.md#he-tissue-masks).

Exit status: 0 when every selected image has its mask; 1 at a refusal (the run cannot be opened,
no RGB image, an ID already declared, an image of the wrong kind, a missing `he-mask` extra).

## Writing a settings file (`settings`)

`settings` writes the settings a run would use: the package defaults, or a settings file merged
onto them, every value checked. Edit, keep or share the result, then give it to
`run --settings`. It reads no experiment and writes nothing else, so it needs no description.
What every key means is on [Settings](settings.md).

```bash
morphobricks-preprocessing settings -o my_settings.toml
morphobricks-preprocessing settings --from my_settings.toml --section cellpose -o my_settings.json
```

| Option | Meaning | Default |
|---|---|---|
| `-o FILE`, `--output FILE` | The file to write: TOML, or JSON for a `.json` name | the standard output (TOML) |
| `--from FILE` | A settings file (TOML, or JSON for a `.json` name) merged onto the defaults; it may set only what it changes | the defaults |
| `--section NAME` | Write only `common` and this section, such as `cellpose` (repeatable) | every section |
| `--overwrite` | Replace the file given with `-o` if it exists | refused |

Exit status: 0 when written; 1, with nothing written, for an unknown section or key, a value a
run or Cellpose would refuse, an existing file without `--overwrite`, or a file that cannot be
read or written.

## Writing the example images (`example`)

```bash
morphobricks-preprocessing example --output example
```

`--output FOLDER` is a new or an empty folder. The command writes the images, their masks and a
README with the source and the licence, always the same bytes, then prints the next command. Exit
status: 0 when written; 1, with nothing written, for a folder that already holds something. What
the images show is on [Example data](example-data.md).

## Locks, logs and pasted commands

Locks. `check`, `run`, `masks` and `calibrate` hold a lock on the output folder, and `convert` on
the folder of copies. A command that finds another run's lock stops (`output_locked`) without
writing. `--remove-stale-lock` removes the lock left by a run that was stopped or whose computer
restarted. Give it only when no other run uses the folder, on any computer: only Linux and macOS
can tell whether a process on this computer still runs. When the holder is known to be still
running on this computer, the lock is kept and the command stops (exit 1).

Logs. `--log FILE` (`run`, `masks`, `convert`) writes technical details to a file. It is checked
before anything is written and opened only once the other options are checked. A file inside the
experiment or masks folder (given, or recorded by the earlier run), inside the folder of the
copies (`convert`), or named as one of the files the brick writes or keeps in the output folder
(`plane_histograms.parquet`, `run_manifest.json`, the reports, `experiment_design.csv`,
`calibration.csv`, `mask_relationships.json`, `mask_representation.json`, `ignored_masks.toml`,
the description `morphobricks.toml`, its draft `morphobricks.draft.json` and the unused drafts
`morphobricks.draft.unused-N.json`, `morphobricks.records.jsonl`, `morphobricks_entry.json`, the
lock, the notebook's copy folders `ome_zarr` and `projected_...`) is refused and nothing is written.
For `convert`, the output folder is the originals' (`--output`, or the default next to the
experiment) and the masks folder is `--masks` or the one recorded there, as the conversion uses
them. Any other name in the output folder is fine, for example `run.log`.

Commands printed for you. When a step prints the next command to run, each folder or name in it
is quoted for the shell of your system: POSIX single quotes on Linux and macOS (bash, zsh); on
Windows, bare or in double quotes, as `cmd.exe` and PowerShell both read them. No Windows quoting
keeps `%` (and `!`) literal in `cmd.exe`, or `$` and the backtick in PowerShell: a folder such as
`C:\data\%USERNAME%` would become another folder when pasted, and PowerShell runs `$( ... )`
inside double quotes. A printed command therefore never holds such a word (nor `"` or the
typographic quotes): it says `"<type the path by hand>"` instead, and a separate line, `Path to
type by hand where a command says <type the path by hand> (not a command): ...`, gives the word.
Do not paste that line; type the word into the command yourself, quoted for your shell (in
PowerShell, in single quotes; in `cmd.exe` a `%` cannot always be kept literal, so rename the
folder or run from Python). Every command refuses a word holding the placeholder before reading
or writing anything (`typed_by_hand_placeholder`, exit 1), also where the word is optional, such
as an `--exclude` path.

## Exit statuses

Every command uses the same statuses:

| Status | Meaning |
|---|---|
| 0 | Completed. Warnings, intensity and channel warnings included, never change it |
| 1 | Refused or stopped: an error was reported (no published description, a locked folder, an invalid statement, a blocking image or mask problem). The message says what was and was not written |
| 2 | The command line could not be read: an unknown option, a missing required option, an invalid value such as `--memory-limit 1.5`, or options that cannot be combined (`--exclude` with `--no-exclude`, `--z-range` without `--project`) |
| 3 | `run` only: completed without the images that are damaged. The message names each one and why (`damaged_images_left_out`) |

Read the command's final message before proceeding. The meaning of each code it prints is in
[Every message code](user_guide.md#reference-g-every-message-code), and common fixes are on
[Troubleshooting](troubleshooting.md).
