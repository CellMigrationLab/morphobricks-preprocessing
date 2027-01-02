# Rules and message codes

The reference of preprocessing: what the three routes share, the folder rules, the images that can be
read, how Cellpose is used, what the notebook records, and every message code. To register a dataset,
start with [Organise your data](../organise-your-data.md) and [Register your dataset](../usage.md).

- [1. Three ways to run it, and where they differ](#1-three-ways-to-run-it-and-where-they-differ)
- [2. The notebook app](#2-the-notebook-app)
- [Reference A: the experiment folder and the masks folder](#reference-a-the-experiment-folder-and-the-masks-folder)
- [Reference B: Cellpose in detail](#reference-b-cellpose-in-detail)
- [Reference C: supported images](#reference-c-supported-images)
- [Reference G: every message code](#reference-g-every-message-code)

Commands are in the [command-line reference](cli.md), Python functions in
[Python workflows](python.md), settings in [Settings](settings.md) and output files in
[Outputs and quality control](outputs-and-quality-control.md#every-output-file-in-detail).

## 1. Three ways to run it, and where they differ

Every route needs a published experiment description (`morphobricks.toml` in the output folder) and
refuses a run without one (`A_DESCRIPTION_REQUIRED`).

| Step of the notebook | Python | Command line |
|---|---|---|
| 1. Images | `scan_dataset`, `validate_dataset` | `describe` (preview), `check` |
| 2. Axes and pixel size | `plan_preprocessing(axes=...)`, `workflow.update_calibration`, `workflow.convert_experiment` | `run --axes`, `calibrate`, `convert` |
| 3. Channels | `describe_dataset` with `FastStatements` or `workflow.DraftAnswers` | `describe --channels ... --image-type ...` |
| 4. Masks | `workflow.register_masks`, `validate_masks`, `convert_masks`, `generate_tissue_masks` | `declare-masks`, `masks`, `convert-mask`, `tissue-mask` |
| 5. Design | the same statements as step 3 | `describe --accept-ids --id --comparable --confirmed-on` |
| 6. Check and save | `register_dataset` | `describe --publish` |
| 7. Run | `plan_preprocessing`, `preprocess_dataset` | `run` |
| Cellpose | `workflow.segment_dataset` | none |

**Proven the same by tests** (listed in `tools/gates_register.toml`; every file, apart from times and
absolute paths):

1. The description, the folder check and the run, from a raw folder, on all three routes.
2. Answers given per acquisition: Python and the notebook.
3. One partial settings file over an earlier run, on all three routes.
4. The standalone Cellpose notebook and `workflow.segment_dataset`, with a stand-in for Cellpose.

`tests/test_run_workers_bytes.py` shows that 1, 2, 4 and auto workers write the same bytes.
`written_at` is the only field of a run's outputs excluded from byte identity, for the same inputs,
settings and output folder path; `run_execution.json` is not a result.

**Not proven:**

- **Masks.** The commands and the notebook call the same functions, but no test compares the outputs of
  declaring, checking, converting and generating masks.
- **Cellpose with the real model**, and cells 4 and 5 of the combined notebook, which are not built on
  `segment_dataset` and `register_masks`. Use one route for one experiment.

**Not offered:** the command line publishes one channel list for the whole experiment (fast mode);
[different layouts](describe-your-experiment.md#different-channel-layouts-strict-answers) need Python or
the notebook. Cellpose has no command.

## 2. The notebook app

The app explains itself step by step. This section is for people who write code beside it: what each
step records, and where. `MorphoBricks_Preprocessing.ipynb` opens it;
`MorphoBricks_Preprocessing_Cellpose.ipynb` opens the same app and adds two cells for Cellpose.

| Step | What is recorded | Where |
|---|---|---|
| Images | The headers read, for reuse | `check_headers.json`, `discovery_report.json` and `.txt` |
| Axes | Pixel sizes you state; copies you ask for. Roles are recorded by the run | `calibration.csv`; the folder of the copies |
| Channels, Masks, Design | Your answers | `morphobricks.draft.json` |
| Check and save | The published description | `morphobricks.toml`, `experiment_design.csv` |
| Run | The results | [the output folder](outputs-and-quality-control.md#the-output-folder) |

- **Nothing is confirmed for you.** Suggested roles, IDs, tags and image types count only after a click.
  Folders are read only when a button is pressed.
- **Earlier work in the output folder is restored** when the folders are scanned: unchanged headers, saved
  answers and a finished run. Work of another experiment folder or software version is not used. **Start
  fresh** deletes nothing.
- **Two sessions never overwrite each other.** The second save is refused (`R_DRAFT_CHANGED`).
- **A saved draft blocks the other routes.** `describe --publish` and Python refuse it
  (`R_DRAFT_EXISTS`).
- **An acquisition whose header contradicts its tags** is listed and stays untagged until it is confirmed on
  its own. A published ID never changes (`R_CONFIRMED_ID_CHANGED`).
- **The settings start from the earlier run's.** If another run is published meanwhile, the press is
  refused (`earlier_run_changed`) and nothing is written.

The draft's format is in [contract §18](contract.md#18-the-description-draft-morphobricksdraftjson), the
restore and the masks step in [contract §9.2](contract.md#92-modes-recorded-inputs-lock-and-report). Other
bricks can embed the first two steps: see the
[development guide](../developer/development.md#notebook-ui-guidelines).

## Reference A: the experiment folder and the masks folder

This is the complete folder reference. Worked examples of paired, unpaired and technical
repeats, patient material and masks are on the shared page
[Organise your data](../organise-your-data.md).

The folder you select is the **experiment folder**. Below it, up to three levels of folders
give each image its labels:

```
experiment/
    control/                  condition
        bio_rep1/             biological repeat
            tech_rep1/        technical repeat
                img_01.tif
                img_02.tif
            tech_rep2/
                img_01.tif
    treated/
        bio_rep1/
            img_01.tif        technical repeat: single
```

- Folder names are your labels. They only need to differ from their neighbours:
  `bio_rep1` under `control` and under `treated` are two samples of one biological repeat,
  paired by name.
- A branch may stop early. The missing labels are `single`, so `treated/bio_rep1/img_01.tif`
  has the technical repeat `single`. If the images are directly in the experiment folder,
  every label is `single`.
- Images are TIFF files or OME-Zarr images. An OME-Zarr image is a folder whose name ends
  in `.zarr` (usually `.ome.zarr`); it counts as one image, not as a folder level, so put
  it where you would put a TIFF file. TIFF and OME-Zarr images can be mixed.
- Only images in folders **without subfolders** are analysed. Images next to subfolders
  are an error (`tiff_outside_leaf`): a folder holds either images or subfolders, never
  both, so move them into a folder of their own.
- A folder may be named `single` (in lower case) when it is the only folder in its place:
  like a missing level, it means the level has one member, so `treated/single/img_01.tif`
  has the biological repeat `single`. A folder named `Single` or `SINGLE`, or a `single`
  folder next to other folders, is an error.
- Spell each name one way everywhere: two folder names of one level that differ only in
  upper/lower case are an error, next to each other (`Control` and `control`) or anywhere
  in the experiment (`control/Rep1` and `treated/rep1`).
- Folder and image names must not start or end with a space, and must not be `NA`, `nan`,
  `none`, `null`, `n/a` or `<NA>` (in any case): tables read those as a missing value. This is
  an error (`invalid_name`).
- Keep masks out of the experiment folder ([below](#masks-optional)). Images named like a mask of
  another image (`f1_mask.tif` beside `f1.tif`), or a folder named like a masks folder
  holding such files, are reported: an image named as a mask is an error (`image_named_as_mask`:
  rename it or exclude it), a masks folder inside the experiment a warning
  (`mask_folder_in_experiment`).
- Each image is one position (field of view), named after its file without the extension:
  `img_01.tif` and `img_01.ome.zarr` are both position `img_01`. The same name may be used
  in different folders (`tech_rep1/img_01.tif` and `tech_rep2/img_01.tif` are two
  positions), but two images in one folder must not share a name apart from the extension
  or upper/lower case. That is an error; rename one or move it out of the experiment.
- A fourth level of folders (below the technical repeat) is an error, so that no layer of
  images is dropped silently.
- Other files (`.txt`, `.csv`, ...) are reported and skipped. System files such as
  `.DS_Store`, `Thumbs.db`, `desktop.ini`, `__MACOSX`, `System Volume Information` and
  `$RECYCLE.BIN` are ignored without a message.
- Links (symbolic links, and junctions on Windows) are followed. A link to a file or folder
  outside the experiment folder (or the masks folder) is a warning (`link_outside_folder`)
  naming the link and its resolved target: the files behind it are read, fingerprinted and
  recorded as any other, and the run's report keeps the line. They could change or move
  through their other path: a changed file is refused when the run is opened, and so is a
  link out added after the run. A link back to a folder above it is an error (`link_loop`),
  and so is one file reached by two paths, a link and its target or two hard links
  (`linked_twice`): it would count twice.
- A mounted folder inside the experiment or masks folder (another disk, a network share such
  as Colab's Drive, or a Linux bind mount of another folder) is read as any other folder. The
  tools that write into the masks folder (Cellpose, the mask conversion helpers) refuse a link
  out of it or a mount point in it.
- An image or mask that has other names (a hard link, perhaps outside the folder) is a
  warning (`hard_linked_file`): it can change through a name the run does not see.

To change a label, rename the folder and check again.

### Masks (optional)

If you already have masks (segmentations of cells, nuclei, nucleoli, ...), keep them in a
**masks folder** next to the experiment folder, not inside it, and keep the experiment, the
named-axis copies (`convert`) and the output folder out of the masks folder: everything in it
is read as masks, so these are refused (`experiment_inside_masks`, `copies_inside_masks`,
`output_inside_masks`). Make one folder per kind of
mask, named as you like (`Cells`, `Nuclei`, ...), and inside each the same folders as the
experiment, with one mask per image under the image's name:

```
masks/
    Cells/
        control/bio_rep1/tech_rep1/img_01.tif
        control/bio_rep1/tech_rep1/img_02.tif
    Nuclei/
        control/bio_rep1/tech_rep1/img_01.tif
        control/bio_rep1/tech_rep1/img_02.tif
```

- OME-Zarr label images are discovered automatically. External TIFF masks must be stored in a
  separate masks folder. Give that folder with `--masks`, unless an earlier preprocessing run
  already recorded it.
- Inside the masks folder, a mask type can be named in one of two ways. Both ways may be mixed
  in one masks folder.

  **(a) One subfolder per mask type**, each mask named exactly as its image:

  ```
  my_experiment/ctrl/image_01.tif
  my_masks/Cells/ctrl/image_01.tif
  ```

  Declare it with `--type Cells=instances`.

  **(b) The mask type as the file-name ending**, after the image name and `_`, in the
  experiment's folders. Cellpose names its masks this way:

  ```
  my_experiment/ctrl/image_01.tif
  my_masks/ctrl/image_01_cp_masks.tif
  ```

  The mask type is `cp_masks`. Declare it with `--type cp_masks=instances:Cells`: the ending,
  then the mask ID you want to use.

  Do not combine the two. A file `my_masks/Cells/ctrl/image_01_cp_masks.tif` matches no
  image: the run warns and leaves it out.
- A mask is a TIFF label image with the width and height of its image: background 0,
  each object its own whole number (or a true/false mask). The extension may differ from
  the image's (`img_01.tiff` for `img_01.ome.tif`).
- A 2D mask belongs to an image with one plane. For a time-lapse, the mask needs the same
  time points as its image, one plane per time point, with its axes named in its metadata
  (an ImageJ hyperstack or OME-TIFF with axes `TYX`), or stated once for its kind of mask
  when its file does not name them (`--mask-axes Cells=TYX`, or **Mask axes** in the
  notebook). A plain stack whose axis could be depth or time is refused until
  its axes are stated.
- A 2D mask is never used for every plane of a time-lapse, whatever its metadata says:
  `check` and `run` stop with `mask_planes_mismatch`. Save one mask plane per time point. (The release
  candidates of v0.4.0 offered `--mask-axes Nuclei=YX` for one 2D mask shared by every
  plane; that option was removed and is now the error `shared_mask_not_supported`.)
- You may have any number of kinds of mask. Their folder names (or the part after the image
  name) are their names: they must differ by more than upper/lower case. If one image's name
  starts another's (`a.tif` and `a_b.tif`), a mask named `a_b_cells.tif` could belong to
  either and is refused: rename the masks or the images.
- The label images stored inside an OME-Zarr image (its `labels` group) are used as masks
  too, named after the label image, except for mask types listed in `ignored_masks.toml`
  (`declare-masks --ignore`).
- An image without a mask of one kind is reported; its objects of that kind cannot be
  measured.

Masks do not change `plane_histograms.parquet`. They are checked and recorded for the bricks
that measure objects. If your analysis uses masks, run the `masks` command, or
**Describe the masks** in the notebook, after preprocessing. It checks the mask
pixels against their declared representation and reports relationships between mask types.
Skip this step only if the downstream analysis does not use masks.

## Reference B: Cellpose in detail

These rules hold for `workflow.segment_dataset` and for the notebooks. The complete example is in
[Masks: Cellpose](masks.md#cellpose), the settings in
[Settings](settings.md#cellpose-settings-cellpose).

- **Installed separately.** Cellpose 4.2.1.1 and PyTorch are not dependencies; the notebooks install them
  when you tick the box. If the installation changes `numpy` or `opencv` while they are loaded, restart
  the runtime and run cells 1 to 3 again, then cell 4. Histograms are reused, except after an upgrade.
- **Output and channels.** A cell mask reads the cell channel, then the nuclear one if chosen; a nuclei
  mask reads the nuclear channel. Channels are chosen by ID. The notebooks also take a channel number
  (from 1), only when every image has the same channels in the same order; the number is turned into
  that ID once, and the record keeps it as `channel_number`. A channel that some images lack
  is refused (`A_SCOPE_INCOMPLETE`), and so are more than three channels.
- **Both** (notebooks) writes two mask types, `Cells` and `Nuclei`, each with its own record. A cell is never
  paired with a nucleus by label number: relate them by geometry.
- **Model.** `cpsam_v2` (default), `cpsam`, `cpdino`, `cpdino-vitb` or a model file of your own. A name or
  file that does not exist is refused; Cellpose itself would silently use `cpsam_v2`.
- **Weights.** Choosing a built-in model is your consent to download it. Only that file is downloaded, the
  first time, from Hugging Face (`mouseland/cellpose-sam`) at a pinned revision, and it must have its
  pinned size and SHA-256. A copy already on the computer is checked too; one that differs is refused and
  left in place. A failed download stops, and no other model is used instead.
- **DINOv3.** The code of the `cpdino` networks, installed at a pinned commit when there is none. Another
  commit is refused, not replaced. Restart when it was installed after Cellpose had been loaded.
- **Device.** `cuda`, `mps` or `cpu`. A GPU that is not available is refused, never replaced by the CPU. On
  `mps`, and when GPU memory is short, Cellpose itself computes some steps on the CPU; the record says so.
  Torch's "Sparse invariant checks are implicitly disabled" warning is hidden while Cellpose runs; it
  changes no result, and every other warning is shown.
- **Diameter** is in pixels; unset is the model's own scale, 0 is refused. **Normalisation** is always
  Cellpose's own, per image.
- **Time-lapses** are segmented one time point at a time into one mask with axes `TYX`. Labels are not linked
  over time. An image with more than one Z plane fails.
- **Result.** `<masks>/<type>/<the image's folders>/<image>.tif` (`int32`, 0 is the background) and
  `<masks>/<type>/segmentation_record.json`: the model file and its SHA-256, the source of the weights, every
  setting, the channels, the device, and each image as written, skipped or failed. An existing mask is
  kept unless you ask to overwrite. Files left by a stopped run are listed, never deleted.
- **Folders.** The masks folder may not be, hold or lie inside the experiment or output folder. A mask type
  that differs from an existing folder only in case is refused (`mask_type_differs_in_case`).
- **Then** declare the masks as `instances`, run preprocessing with the masks folder and check them. Cell 5 of the
  combined notebook does this in one press.

## Reference C: supported images

- **TIFF files:** `.tif` and `.tiff` (any case), including OME-TIFF and ImageJ hyperstacks.
  The axis roles must agree with the axes their metadata names; a file whose
  axes you know better than its header is saved as a named-axis copy first. A plain stack
  of pages without axis metadata is read with the roles you confirm (a warning).
- **Aperio SVS slides:** `.svs` (any case) files are read as RGB images (axes `YXS`, three colour
  samples). Only the full-resolution baseline image is analysed: the reduced resolution levels
  and the thumbnail, label and macro images are never read, and the warning
  `svs_baseline_only` says so. The pixel size is the slide's `MPP` (micrometres per pixel)
  when its description gives one; otherwise the slide is uncalibrated (state the size with
  `calibrate` if you know it). A large slide is read in windows or blocks, never whole. An SVS
  file with other images in it, or renamed `.tif`, is refused (`multiple_series`). Other
  scanner formats (for example Hamamatsu `.ndpi`) are not read yet: export the full-resolution
  image as TIFF or OME-Zarr first. A slide compressed with JPEG 2000 (TIFF compression 33003
  or 33005, used by some Aperio scanners) cannot be read in windows or blocks, as its decoding
  memory is not measured: a slide too large to read whole is refused
  (`compression_not_bounded`); export it again with JPEG or without compression.
- **Converting slides:** `convert --store ome-zarr` writes the baseline image only. With the
  default OME-TIFF store a slide whose roles agree with its header is copied byte for byte,
  so the copy keeps its label and macro images, which may show patient identifiers, and its
  Aperio description: use `--store ome-zarr` for a baseline-only copy to share. A slide that
  would be rewritten as OME-TIFF (an axis correction or a Z projection) is refused before
  anything is written (`svs_needs_ome_zarr_copy`): such a copy would no longer be a slide.
- **OME-Zarr images:** OME-NGFF 0.4 and 0.5 (needs the `zarr` extra; 0.5 needs Python 3.11
  or newer). Their axes (time, channel, z, y, x) come from their metadata, and they are
  read only with those roles: roles that give an axis another role (its depth as time,
  say) are an error, and an image whose metadata do not name its axes is not read (the
  axes are never guessed). Only the
  full-resolution level of a single image is read; a folder holding several images (a
  plate, or a bioformats2raw export with several series) is an error: export each image
  separately or exclude it.
- **Pixel types:** 8-, 16-, 32- and 64-bit signed or unsigned integers, 32- and 64-bit
  floats. All images of an experiment must have the same pixel type.
- **Z-stacks:** an image with more than one depth slice needs your choice; without one the run
  stops (`z_stacks_not_chosen`), every such image named. See
  [Z-stacks: keep them or project them](calibration-and-conversion.md#z-stacks-keep-them-or-project-them).
  A Z axis of one slice is fine. Time-lapses are supported.
- **Dimensions:** every image is split into planes along T (time); a plane holds every
  channel (C) of the image at that time point, one row of the table. All TIFF
  images must have their dimensions in the same order; the number of slices, time points
  and the size may differ. OME-Zarr images may store them in another order: they are
  matched by role, so z = 2, c = 1 means the same slice and channel in every image.
- **Channels:** images within one acquisition folder must have a consistent channel layout
  (an image without a channel dimension has one channel). Different acquisitions may have
  different channel lists or orders when each is described separately in the notebook. The
  simple command-line publication workflow requires one shared channel list and order for the
  experiment. Later analysis tools may require the selected channel to be present in every
  image being analysed.
- **RGB images:** RGB images must have exactly three colour channels containing red, green and
  blue in that order, with an integer pixel type. Declare them using `--image-type rgb
  --channels R,G,B`. TIFF files whose headers do not identify their interleaved colour samples
  as RGB may need `--rgb-header-override`. OME-Zarr colour images must be declared RGB
  explicitly. The three colour samples are treated as channels (C). The optional
  `tissue-mask` command has narrower requirements: 8-bit RGB, one depth plane and one time
  point.
- **Image type names:** the experiment description records separate-channel images as
  `channels` and colour images as `rgb`. The `run` command's `--image-type` option uses the
  older name `fluorescence` for separate-channel images. In the normal described workflow, use
  the published description as the authoritative record of what your channels represent.
- **Pyramidal images:** only the full-resolution level is read.
- **Not supported yet:** files with several positions or scenes (several image series; an
  Aperio SVS slide's associated images aside), and position or tile axes. Export each
  position as its own file.

## Reference G: every message code

Errors stop processing until they are resolved; warnings are reported and processing
continues.

| Message code | Severity | Meaning and what to do |
|---|---|---|
| `experiment_not_found` | Error | The folder does not exist. Select an existing folder. |
| `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` | Error | The published experiment description declares colour (RGB) acquisitions next to acquisitions of separate channels. This version processes one image type per experiment and nothing was processed: the message names the layouts and units. It is the run's only message then, error or warning: it is decided from the description, no header check follows it, and nothing else found in the folders (an unreadable image, a missing masks folder, an excluded path that does not exist, ...) is reported until the description declares one image type. Process them as separate experiments. Different channel lists or orders of one image type are accepted. |
| `partial_channel_coverage` | Warning | A biological repeat has a stain in only some of its wells or dishes (for example one technical repeat imaged an extra stain); the message counts wells or dishes (`rep1: PHASE in 1 of 2 wells or dishes`). The images are measured as acquired (the stain is blank where it was not acquired) and the coverage is in the manifest. Later analyses that pool the stain over the whole repeat refuse it (`A_SCOPE_INCOMPLETE`) unless you choose the wells or dishes that have it; that refusal counts images ("present in 2 of 4 images"). |
| `channel_missing_from_repeats` | Warning | A channel was imaged in some biological repeats and not at all in others (`PHASE: in 1 of 3 biological repeats (not in R1, R3)`). Check that the channels of each folder are declared correctly. If they are, the run needs no action: the images are measured as acquired (the channel is blank where it was not acquired), and a result about that channel rests only on the repeats that have it. |
| `R_MASK_CONTRADICTS_REPRESENTATION` | Error | The masks step found a file of a mask declared `binary` that is stored as floats, or holds, over all its planes together, a negative value or two or more different positive values (the message names the file and the values found, or its pixel type). A binary mask holds 0 and at most one positive value (an all-zero or all-foreground file is accepted), stored as integers or true/false. Declare the mask as `instances` in the description if every value is an object, or as `parent_labels` (grouped labels) if every value is one group, such as the mitochondria of one cell; or fix the file (save a float mask as integers). The file stays `not yet checked`, so an analysis that names the mask refuses it (`A_MASK_UNCHECKED`) without reading it. The report is written without it; in the notebook, **Describe the masks** shows an amber card naming how many files were refused, with each message. |
| `R_UNIT_NOT_FOUND`, `R_UNIT_NOT_DECLARED`, `R_UNIT_NOT_HOMOGENEOUS`, `R_CHANNEL_COUNT_MISMATCH`, `R_HEADER_CONTRADICTION`, `R_IMAGE_TYPE_CONTRADICTS_HEADER`, `R_MASK_TYPE_NOT_DECLARED` | Error | The published description and the folder or the image headers disagree (the message says where). Correct the description, publish it again and run again. |
| `R_IMAGE_TYPE_CONTRADICTS_HEADER` for colour scanner files, `R_RGB_OVERRIDE_NOT_THREE_SAMPLES`, `E_RGB_OVERRIDE_WITHOUT_RGB` | Error | Some scanners store colour (RGB) images with a header that does not say RGB (for example TIFF photometric *minisblack* with three samples per pixel). The acquisition declared `image_type = "rgb"` is then refused, and the message says so and names `rgb_header_override`. If the three samples are red, green and blue in this order, add `rgb_header_override = true` to that acquisition in `morphobricks.toml` (beside `image_type = "rgb"`; in the notebook, tick **Read these folders as colour (RGB) although their header does not say colour** on the Image type card of the Channels step; on the command line, only while a new fast-mode description is published, `describe ... --image-type rgb --channels R,G,B --rgb-header-override`; a published description is changed in the notebook) and publish again: the run then accepts the header and records the acquisition in the manifest as declared RGB with the header overridden (`image_type_header_overridden`, `header_photometric`). Every image whose header does not say RGB must have exactly three interleaved samples per pixel, else `R_RGB_OVERRIDE_NOT_THREE_SAMPLES` names the image (reported before `R_UNIT_NOT_HOMOGENEOUS`); the key on an acquisition that is not declared `rgb` is `E_RGB_OVERRIDE_WITHOUT_RGB`. Images of the acquisition that differ only in colour interpretation (some *minisblack*, some RGB) are then one layout. Images whose header already says RGB, or whose format states no colour interpretation (OME-Zarr), do not use the key; the manifest records, per image, whether it was used (`rgb_header_override_images`). Adding, removing or changing the key reopens the "same way" confirmation of that replicate. Only headers are read, never pixels. |
| `R_FAST_LAYOUT_CONTRADICTION` | Error | The published description is in **fast mode** (it has a `channel_layout` table: "every imaging unit has the same channels in the same order", Spec ADR 0006) and some images of the acquisitions that follow it (`channels_from = "experiment"`) contradict that list. One message lists **every** contradicting image, with its FOV key (condition, repeat and acquisition folders, then the image name) and path, and every contradiction found in it: `image_type` (the header says colour where the list is not, or the reverse), `channel_count` (another number of channels), `header_order` (header names of the list in another order) or `header_names` (a header name that is no confirmed name of any channel of the list), each with its C index and what was expected and found. It is decided from the image headers only, before any pixel is read; nothing is reordered, dropped or guessed, and nothing was processed. Tag the acquisitions of these images on their own (`channels_from = "unit"`, confirmed per acquisition), save the description and run again. When the contradiction is an `image_type` of colour scanner files whose header does not say colour (three interleaved samples), the suggested action names the RGB header override instead (`rgb_header_override = true`, the notebook's Image type card), once; while a new description is published from the command line, `describe` also names `--rgb-header-override [FOLDER]` (§5). An image whose header gives no channel names (or an empty name) needs no evidence and follows the list; the manifest records each image of a fast acquisition in `fast_layout_images` (`header_verified` true only when every channel was confirmed by its header name). In such acquisitions this one code replaces `R_CHANNEL_COUNT_MISMATCH`, `R_HEADER_CONTRADICTION`, `R_IMAGE_TYPE_CONTRADICTS_HEADER` and `R_UNIT_NOT_HOMOGENEOUS` (which stays for the other axes); `R_RGB_OVERRIDE_NOT_THREE_SAMPLES` keeps its priority. An acquisition tagged on its own is checked as in a description without fast mode. Experiments with extra channels in some acquisitions are refused here: tag those acquisitions on their own. |
| `folder_and_id_changed` | Error | *Check and save* (and publication) found an ID changed in the same save as a folder change of the same entity: for example a repeat ID `Day1 -> DayX` while one of its folders was renamed or removed, a condition ID changed while its folder was renamed, or a removed folder's ID typed for the new folder. Neither change is guessed from the other, so the message names the entity, its saved ID and its folders. Undo the ID edit: put the saved ID back (the folder change then saves on its own). A removed folder's ID stays used and is not given to another folder (experiment-v1 4.9). Nothing was published. |
| `R_DRAFT_CHANGED` | Error | Notebook: `morphobricks.draft.json` was changed since this notebook read or saved it (another notebook, or a program, saved its own answers in the same output folder). Nothing was saved or published, and the answers saved there are kept. Press **Scan the folders** in step 1 (**Check folder** on the one-page layout) to read them, then give your change again. |
| `R_DRAFT_EXISTS` | Error | Command line (`describe --publish`): the output folder holds `morphobricks.draft.json`, answers saved in the notebook that the command does not read. Nothing was published or written. Finish those answers and publish them in the notebook (step 1, **Check folder**, then **Check and save**), or, if they are not wanted, remove or archive that file yourself and run the command again. |
| `removal_mismatch` | Error | A saved folder is no longer in the description (neither under its folder nor under its IDs) and no **Yes, remove** confirms it, or a removal names a folder the description still holds. Confirm the removal of a folder that is gone, or undo the change; withdraw the removal of a folder that is still there, or check the folder again. Nothing was published. |
| `mode_switch_unconfirmed` | Error | The description would change between fast mode (one channel list for the experiment) and the strict per-acquisition mode, but you did not switch it: a published description keeps its mode when it is reopened. On the *Channels* step, answer **Is the channel order the same for the whole dataset?** again and press **Submit**, then save again. Nothing was published. |
| `E_FAST_LAYOUT_MISMATCH`, `E_FAST_MARKER_WITHOUT_LAYOUT` | Error | The description is refused by the reader: an acquisition marked `channels_from = "experiment"` lists other channels or another image type than `channel_layout` (`E_FAST_LAYOUT_MISMATCH`), or an acquisition has `channels_from` in a description without `channel_layout` (`E_FAST_MARKER_WITHOUT_LAYOUT`). In a description with `channel_layout` every acquisition must say `channels_from` (`E_MISSING_FIELD`). |
| `description_unreadable` | Error | `morphobricks.toml` or `morphobricks.records.jsonl` cannot be read; a folder at either path is named as a folder, not a file (#673). A description the reader refuses is reported with its own code (`E_*`, `R_FILE_SYMLINK`) and table path. |
| `unreadable_folder` | Error | A folder could not be opened. Check permissions. A later brick opening the run (`RunInputs.open`) raises `ExperimentFolderUnreadableError` with this code: images added to that folder since the run would be missed. |
| `store_unreadable` | Error | A folder inside an OME-Zarr image could not be listed, so whether it holds links leading outside the selected folder is not known. Check the folder's permissions (and that the drive is connected), then check again. |
| `link_outside_folder` | Warning | A link in the experiment or masks folder leads outside it (the message names each link and its resolved target). It is followed (PP2, owner 20 December 2026): the files behind it are read, fingerprinted and recorded as any other, and the run's report keeps the line. A changed file is refused when the run is opened (`RUN_FOLDER_STALE`); a link the run's report does not record (added since the run) is refused when the run is opened, and the mask conversion and segmentation helpers refuse any such link in the masks folder, which they write into. |
| `link_loop` | Error | A link leads back to a folder that holds it. Remove it. |
| `mounted_folder` | Error (writing masks) | A folder in the masks folder is a mount point: another disk or share (Colab's Drive), or a bind mount of another folder. The run reads it as any other folder; the tools that write into the masks folder (Cellpose, the mask conversion helpers) refuse it, as masks could be written outside the masks folder. Where the system's mount table cannot be read (macOS, Windows), only a mount of another device is seen. |
| `hard_linked_file` | Warning | An image or mask has other names (hard links; the message gives the number), perhaps outside the folder, so it can change through a name the run does not see. It is read as usual. Replace the hard link with a copy if it may change. |
| `linked_twice` | Error | One file is reached by two paths (a link and its target, two links, or two hard links), so it would count twice under two names; both are named. Keep one path to each file. |
| `reserved_folder_name` | Error | A folder is named `single` in another case (`Single`), or a folder named `single` has other folders beside it. Rename it to `single` in lower case, or give it a name of its own. |
| `case_conflict` | Error | Folders of one level have names that differ only in case, next to each other or anywhere in the experiment (`control/Rep1` and `treated/rep1`). Spell each name one way, or rename or merge them. |
| `invalid_name` | Error | A folder or image name starts or ends with a space, or is `NA`, `nan`, `none`, `null`, `n/a` or `<NA>` (any case), which tables read as a missing value. Rename it. |
| `duplicate_position_id` | Error | Two images in one folder have the same name apart from the extension or upper/lower case (`img_01.tif` and `img_01.ome.zarr`), so their positions cannot be told apart. Rename one, or move it out of the experiment. |
| `condition_folder_missing` | Error | With the repeat first, some repeats hold condition folders and others hold images directly. Move those images into a condition folder. |
| `folder_order_differs`, `folder_order_invalid` | Error | The output folder is already described with the other order, or its `folder_order.toml` cannot be read. Use a new output folder. |
| `folder_too_deep` | Error | Folders below the technical repeat. Move the images up, or select a lower folder as the experiment. |
| `output_inside_experiment` | Error | The output folder is inside the experiment. Choose another. `calibrate` refuses it too, before it creates the folder or writes `calibration.csv` (`OutputInsideExperimentError` from `write_calibration` and `update_calibration`). Without an experiment given or recorded in the output folder it cannot be checked: `calibrate` then prints a one-line note on stderr and goes on. |
| `no_images` | Error | No images to analyse (or all excluded). Check the folder. |
| `channel_name_not_in_header` | Warning | A name in your channel list is nearly, but not exactly, a channel name in the image headers. Correct a typing error; a name of your own needs nothing. A name unlike those in the headers gives no warning. |
| `damaged_images_left_out` | Warning | These images cannot be read: the file is damaged, incomplete or stored in a way that cannot be read. The run leaves them out, says why for each, and goes on; `run` then ends with exit code 3. They are missing from every result, never counted as fields without objects. Copy or export them again and run again. |
| `unreadable_tiff` | Error | TIFF files cannot be opened, and it is not one damaged file among others: no image can be read, or the computer is the cause (memory, disk, permission). `convert` reports each damaged file this way. Copy or export it again, or exclude it. |
| `unreadable_ome_zarr` | Error | A `.zarr` folder is not an OME-Zarr image that can be read; the message says why. That includes an image whose metadata do not name its axes (OME-NGFF 0.3 to 0.5 require them), and every OME-NGFF 0.1 or 0.2 store (their metadata never name the axes): the axes are never guessed. Re-save an 0.1 or 0.2 store as OME-NGFF 0.4 or later. Export it again as OME-Zarr (OME-NGFF 0.4 or 0.5) with its axes, or exclude it. |
| `ome_zarr_axes_mismatch` | Error | An OME-Zarr image declares an axis with several planes that the experiment has no role for (or has no X/Y), or the confirmed roles give one of its axes another role than its metadata declares (for example its depth `z` confirmed as time `T`); the message names each image with its declared axes and the confirmed roles. An OME-Zarr image is read only with the roles it declares. Check the axis roles, or process it separately. |
| `multiple_series` | Error | A file or OME-Zarr folder holds several images (positions, scenes, series, wells or fields). Export them separately, or exclude it. An Aperio SVS slide (`.svs`) is not refused for its thumbnail, label and macro images (see `svs_baseline_only`). |
| `linked_files_missing` | Error | A file is one part of an image stored over several files (an OME-TIFF set), and other parts are not beside it. Put all parts in one folder outside the experiment, open one in Fiji with **File > Import > Bio-Formats**, save the whole image with **File > Save As > OME-TIFF**, and use the new file. |
| `projected_copies_with_stacks` | Error | The experiment folder was made with `convert --project`, but an image in it still has several depth slices (it was excluded from the projection). A run is either projected or keeps its Z-stacks. Exclude the stack from the run too (and publish the description again if a folder is left empty), project every image, or put the original stacks in their own experiment folder. |
| `same_image_listed_twice` | Error | Several of the files are parts of one image, which would be counted once per file (an OME-TIFF set, or a Micro-Manager image over 4 GB). In Fiji, open one part with **File > Import > Bio-Formats**, save the whole image with **File > Save As > OME-TIFF**, and replace the parts by the new file. |
| `image_of_another_file` | Error | A file, usually renamed, opens as the image of another file of its OME-TIFF set, so its own pixels would not be read. Give the files their first names, open the set in Fiji with **Open all series**, and save each position as its own OME-TIFF file. |
| `svs_needs_ome_zarr_copy` | Error | `convert`: an Aperio SVS slide would be rewritten as an OME-TIFF copy (an axis correction or a Z projection), which is no longer an SVS file, so the copies could not be read. Nothing is written. Convert with `--store ome-zarr` (baseline only), or exclude the slide. |
| `svs_baseline_only` | Warning | Aperio SVS slides: only the full-resolution baseline image is analysed; the reduced resolution levels and the associated images (thumbnail, label, macro) are not read. No action needed if the baseline is the image to analyse. |
| `unsupported_dtype` | Error | Unsupported pixel type (e.g. float16). Convert, or exclude it. |
| `mixed_dtypes` | Error | Images have different pixel types. Process them separately or convert. With a saved experiment description the images are compared within each unit (and, in the run, among units of the same image type): colour (RGB) and fluorescence units in one description are not reported here but stop the run with `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`. |
| `different_channel_counts` | Error | Images of one folder have different numbers of channels (an image without a channel dimension has one). Folders may differ; the images of one folder (one acquisition) must not: move the others into a folder of their own, or exclude them. If a dimension got the channel role by mistake, correct the axis roles. |
| `inconsistent_dimensions`, `inconsistent_mapping` | Error | Images have their dimensions in a different order. Export them the same way or process separately; named-axis copies (`convert`) keep each image's order, so they do not solve this. |
| `missing_axes` | Error | Some images lack a dimension. Confirm they have one plane along it (step 2, or `--missing-as-singleton` for `check` and `run`), or export them again. |
| `ambiguous_missing_axes` | Error | It is unclear which dimension an image lacks. Export it again. |
| `axes_not_named` | Warning | The metadata of some images does not name their axes (a plain stack of pages, `IYX` or `QYX`), so which dimension is depth, time or channel comes only from the roles you confirm. The images are read with them, and the roles are recorded as confirmed by you. Check the roles with the preview. Before segmenting these images in other tools, consider saving named-axis copies (OME-TIFF) with the `convert` command, so every tool reads the same axes. |
| `axes_yx_swapped` | Error | The roles you confirmed give the Y and X the image header names the other way round, so the images are not read (never transposed). The message names the likely cause. Two fixes: correct the axes (if the header is right, choose its roles), or convert (save named-axis copies with your roles with the `convert` command, then run preprocessing on the copies). |
| `axes_contradict_header` | Error | The roles you confirmed contradict the axes the image header names (for example the header says channels, C, and you chose time, T). The images are not read under a contradicted declaration. The message names the likely cause, often the tool that saved the files: tifffile labels a 3-D stack saved with `imagej=True` or `ome=True` as `CYX`, and an ImageJ stack of slices reads as depth even for a time-lapse. The same two fixes as `axes_yx_swapped`. |
| `axes_x_before_y` | Error | The roles you confirmed put X before Y (for example a plain stack confirmed `TXY`). Reading them would transpose every plane, and nothing is ever read transposed. Save the images again with Y before X, or as OME-TIFF copies with Y before X (the `convert` command); if the roles are wrong, correct them. |
| `plain_stack_not_confirmed` | Error | Some images that do not name their axes (plain stacks) are new or changed since you confirmed the axis roles, so the confirmation does not cover them: a plain stack's roles are your statement about the images you checked, and are never applied to others. Check their roles with the preview and confirm them again (on the command line: give `--axes`). |
| `missing_xy_axis`, `duplicate_axis_role` | Error | X/Y missing or a role used twice. Correct the axis roles. |
| `unassigned_axis` | Error (a warning in `check`) | A dimension with several planes has no role. Choose Z, C or T. When the image headers do not name it, `check` and `describe` print one `run` command for each role that fits: use the right one. |
| `unsupported_axis` | Error | A position or tile dimension. Export each position separately. |
| `z_stacks_not_chosen` | Error | Images have more than one depth slice (Z-stacks) and no choice was made; every such image is named with its number of slices. Keep them as volumes (`--keep-z-stacks`, `RunMode(keep_z_stacks=True)`), for tools that analyse volumes. Or make 2-D projected copies first (`convert EXPERIMENT --to FOLDER --axes ROLES --project max|mean|sum`; the originals are only read) and run on the copies; or exclude the images. A Z axis of one slice is accepted. Found from the header's Z axis, and again from the axis roles you confirm (a plain stack given a Z role). |
| `plane_over_memory_limit` | Error (a warning in `check`) | An image is too large to open within the memory limit, usually because each plane was saved compressed in one piece, which can only be read whole. The message gives the `convert --store ome-zarr` command to run once (in the notebook, the button): it only reads the planes, with less memory than a run, so it names a higher memory limit only where the default one is too low. Preprocessing then reads the copies in pieces within the default limit; a later program that needs a whole image at once still needs the memory for it. It says so when this computer has too little free memory: use one with the memory it names, or export tiled TIFF files. `run` with a higher `--memory-limit` also reads the images as they are. In `convert`, only the higher limit is named; OME-Zarr images with too large chunks need it too, or an export with smaller chunks. |
| `compression_not_bounded` | Error (a warning in `check`) | Planes too large to read whole within the memory limit are stored with a TIFF compression whose decoding memory has not been measured (old-style JPEG, PackBits, Zstandard, WebP, JPEG 2000, ..., or JPEG in another form than 8-bit greyscale, RGB or YCbCr), so they are not read in blocks: only uncompressed, deflate (zlib), LZW, LZMA and 8-bit greyscale, RGB or YCbCr JPEG TIFF images are (decoded by imagecodecs, a required dependency: an image is also refused when the installed imagecodecs is missing, older than 2024.12.30 or, for JPEG, not built on libjpeg-turbo 3, and the message says so). The message names the compression. The message gives the `convert --store ome-zarr` command to run once (in the notebook, the button), as for `plane_over_memory_limit`: a conversion reads these planes whole. Or save the images again as uncompressed, deflate, LZW or LZMA TIFF files (tiled, for large images), or raise the memory limit so that their planes are read whole. The same refusal, from the header and before any pixel is read, stops window reads and `RunInputs.read_plane` of such an image whatever its size. |
| `unsupported_layout` | Error | The image cannot be read one plane at a time. Check the axis roles or export again. |
| `unreadable_planes` | Error | Pixel data cannot be read in any image, or the computer is the cause (memory, disk, permission); a damaged image among good ones is `damaged_images_left_out`. The message names each plane that failed (its T, Z and C index and the channel ID) and why, at most 20 per image followed by "and N more"; the run report lists every one (`unreadable_planes`; in the notebook's run report, under *Unreadable planes*, one folded list per image); no `plane_histograms.parquet` is written. Export again, or exclude the image. |
| `image_over_max_ram` | Error | `--workers auto --max-ram`: an image needs more working memory to read than the budget leaves (estimated from its header). Nothing was read. Raise `--max-ram`, or lower `--memory-limit` so its planes are read in smaller blocks. |
| `invalid_bin_count` | Error | Bin count outside the allowed range. Use the default or a value in range. |
| `experiment_not_recorded` | Error | `run` was given no experiment folder, and the output folder holds no v0.4.0 run that records one (or no output folder was given). Give the experiment folder. |
| `axes_not_confirmed` | Error | No axis roles were given and the output folder holds no earlier run that records them. Confirm the roles (`--axes`). |
| `output_locked` | Error | Another run is using the output folder; it is named with its computer, process and start time (a process on this computer that is no longer running is named as a lock that looks stale). Wait for it to finish; if it was stopped or the computer restarted, remove its lock (`--remove-stale-lock`). Nothing was written. |
| `run_manifest_not_a_file` | Error | The output folder holds a folder (or something else that is not a regular file) named `run_manifest.json`, where a run records its manifest, so no run can be published there. Nothing was read or written, and the folder is kept. Move or rename it, or choose another output folder, then run again. |
| `RUN_FOLDER_VERSION` | Error or warning | `run`, its plan or `masks`: the output folder holds a run made by a newer preprocessing (a later run manifest version); the message names both. Running here would replace that run, so nothing was read or written. Update first: install the current release of the MorphoBricks tool you are using, or choose a new output folder. **As a warning**, the output folder holds a run of an older version that is no longer read: nothing is taken over from it. Give the axes, the excluded images, the masks folder and any setting you changed again; otherwise an image left out before is analysed. A later tool opening a run (`RunInputs.open`) gives the same code, with the advice for the case: a newer file, update first as above; an older run manifest or run report, run preprocessing again into the same output folder (the description is kept; give the axes, the excluded images, the masks folder and any setting you changed again); an older histogram table, run preprocessing again (the description and the settings are kept); an older conversion record, convert the original images again into a new folder and run preprocessing on that. |
| `normalization_does_not_fit` | Error | The installed morphobricks-normalization records other settings than this version of preprocessing can write, so the run could not be opened afterwards. No image was read and nothing was written. Install morphobricks-preprocessing again (it brings the version it was made for), then run again. |
| `copy_folder_overlaps_experiment` | Error | `convert`: the folder for the copies is the experiment folder, inside it, or holds it. Choose a new folder outside the experiment. |
| `copy_folder_overlaps_masks` | Error | `convert`: the folder for the copies is the masks folder, inside it, or holds it; copies there would be read as masks. Choose a folder outside the masks folder. |
| `copy_folder_not_a_folder` | Error | `convert`: the path given with `--to` is a file. Choose a folder. |
| `copy_path_too_long` | Error | `convert` on Windows: a copy would have a file whose path, while it is written in the conversion's work folder, is longer than 259 characters, or a folder whose path is longer than 247, which Windows cannot handle. Nothing is written. Choose a folder for the copies with a shorter path, or shorten the names of the images or folders named. Not checked when Windows' long paths are enabled (the `LongPathsEnabled` setting). |
| `rgb_axes_contradict_header` | Error | `convert`: an image stored as RGB colour (three samples per pixel) was given axis roles that put the colour samples on another role than C, so the copies would mix colours with rows or columns (v0.10.1). Nothing is written. Give the stored order with the colours as C: an RGB TIFF stores them last, `--axes YXC`. |
| `ome_zarr_copy_needs_zarr` | Error | `convert`: OME-Zarr copies need version 3 of the zarr package and a recent numcodecs. Nothing is written. Install them (`pip install --upgrade "morphobricks-preprocessing[zarr]" "zarr>=3" "numcodecs>=0.16.6"`), or convert to OME-TIFF. |
| `copy_names_collide` | Error | An OME-Zarr copy: two images of one folder differ only by their extension, so their copies would have the same name. Nothing is written. Rename or exclude one of them. |
| `copy_folder_has_links` | Error | `convert`: the folder for the copies holds symbolic links (directory junctions on Windows) or mount points, named `link -> target`, through which the copies would be written elsewhere, perhaps over the originals. Nothing is written; remove them or choose a new, empty folder. |
| `copy_folder_unreadable` | Error | `convert`: a folder below the folder for the copies cannot be read, or disappeared while it was checked, so it cannot be checked for links or mount points; it is named. Nothing is written. Make it readable or remove it, or choose a new, empty folder. |
| `conversion_work_folder_in_use` | Error | `convert`: the folder for the copies holds the work folder of a conversion whose process still runs on this computer (its lock was probably removed by mistake). Nothing is removed or written. Wait for it to finish; if that process is not a conversion, move or remove the work folder yourself. Only Linux and macOS can tell whether a process runs, and only on this computer: on Windows, or for a conversion on another computer, the work folder is taken for one left by a stopped conversion and removed. The folder's lock is what keeps two conversions apart, so remove a lock (`--remove-stale-lock`) only once you are sure no conversion into that folder is running on any computer. |
| `conversion_work_folder_unowned` | Error | `convert`: the folder for the copies holds `.mbconv`, the name of the folder a conversion writes its copies in, but not as a conversion leaves it: its owner file is missing or not well formed, or it holds something else than that file and the folder `files`. An owner file of NUL bytes only is named as unreadable, possibly left by a power loss, so ownership cannot be proven. Nothing is removed or written. Move or remove it yourself, or choose a new, empty folder. |
| `conversion_work_folder_not_removed` | Error | `convert`: the folder for the copies holds the work folder of a conversion that was stopped, and it cannot be removed: a file in it may be open in another program (an antivirus, or a sync client such as OneDrive). Nothing is written, and the work folder is named. Close those programs or wait, then convert again; or remove the work folder yourself. |
| `copy_folder_not_empty` | Error | `convert`: the folder for the copies holds files and no conversion record. Nothing is overwritten; choose a new or empty folder. When the folder also holds the work folder of a stopped conversion, the message says the files named may be copies it had moved into place when it was interrupted: remove them, then convert again. |
| `copy_differs` | Error | `convert`: images in the folder of copies differ from the copies this conversion would write (an original changed, other roles, a copy changed, an image no longer in the experiment), or the folder holds copies of another experiment. Nothing is overwritten. Two cases concern copies of an earlier version. Copies made before version 0.12.0 lack the name of a single channel: they are used as they are, without this error, unless something else changed or an image was added. OME-Zarr copies of stacks whose axes have another order than time, channel, space always give this error. Results already made from these copies stay usable if the copies themselves were not changed. To convert again, convert into a new, empty folder, then describe the new copies and run preprocessing on them. |
| `cannot_convert_pixel_type` | Error | `convert`: images of 64-bit integers cannot be saved as OME-TIFF, and pixel values are never changed to fit. Convert to OME-Zarr (`--store ome-zarr`), or save them again with named axes in a 32-bit type if their values fit, or correct the roles. |
| `nothing_to_project` | Error | `convert` with a projection: no image has a depth axis (Z) under the roles you gave. Check the stored axis order: Z must be the axis of the slices of a stack. If these images have no depth dimension, omit `--project`. Nothing was written. |
| `projection_z_range_outside` | Error | `convert` with a projection: the slice range does not fit every image; the shorter images are named. Give a range every image has, or leave it out. |
| `projection_cannot_be_exact` | Error | `convert` with a projection: a sum or mean of that many slices of that pixel type could not be held exactly. Use max or mean, or a shorter slice range. |
| `projection_overflow` | Error | `convert` with a projection: a sum overflows to infinity (float64) at the pixels named. Use max, or mean if the values allow it. |
| `projection_undefined` | Error | `convert` with a projection: a sum adds an infinity to its opposite at the pixels named, which is undefined. Use max. |
| `projection_over_memory_limit` | Error | `convert` with a projection: one input plane and its running total (with the flags of a float sum or mean and 256 KiB for the arithmetic's temporaries) do not fit the memory limit. Increase `--memory-limit` only if sufficient RAM is available, or export smaller images for projection. |
| `projection_masks_3d` | Warning | `convert` with a projection: masks of the images have depth slices (Z), and masks are never projected. The images are projected (PP2, owner 20 December 2026) and those masks are not carried to the copies; a run that pairs them with the copies refuses them (`mask_planes_mismatch`). Create new 2-D masks from the projected images. |
| `projection_masks_axes_unknown` | Error | `convert` with a projection: masks have more than Y and X and their axes are not named, so it is not known whether they have depth slices. Check and export the mask axes correctly. If these masks belong to the original 3-D images, keep them separate from the projected experiment. |
| `projection_masks_unverified` | Error | `convert` with a projection and a masks folder: not every mask of the images to project could be looked at (the masks folder is missing or refused, a mask could belong to two images, at least one of them in use, or is behind a link that is not followed, a folder of the masks folder cannot be listed, or a mask's header could not be read), so it is not known whether they have depth slices. The message names the masks folder or the masks. If the masks folder has moved (also one recorded by the runs on the originals), give its current place with `--masks`; otherwise rename, re-save or remove the masks named. |
| `projection_zarr_not_supported` | Error | `convert` with a projection: projection of OME-Zarr source images is not supported in this release, and no projected copies were written. Export suitable TIFF copies of these images before projection, or process the TIFF images separately. |
| `source_changed_during_check` | Error | `convert`: an original changed while its metadata was read, so the metadata may not describe the file that would be copied. Nothing was written; convert again when nothing writes into the experiment. |
| `conversion_failed` | Error | `convert`: an image could not be copied (unreadable, changed while copied, or the folder cannot be written). The copies written by this conversion were removed; fix the cause and convert again, or exclude the image. |
| `conversion_record_not_written` | Error | `convert`: the copies were written but the conversion record (**.morphobricks-conversion.json**) could not be (a full drive, no permission to write the folder). The copies written by this conversion were removed and an earlier record and its copies were kept, so the folder is as it was. Free space or fix the permissions, then convert again. |
| `not_enough_space` | Error | `convert`: the copies would not fit on the drive. Free space or choose another drive. |
| `conversion_record_unreadable` | Error | The conversion record of a folder of named-axis copies (**.morphobricks-conversion.json**) cannot be read, or is not of version 4 (versions 1 to 3 were made before v0.5.2), so `run` stops and `convert` refuses the folder. Convert again into a new folder. |
| `conversion_source_changed` | Warning | An original changed or went missing after its named-axis copy was made; the copies hold the images as converted. If the originals were corrected, convert again into a new folder. |
| `copy_changed_after_conversion` | Error | An image of the folder of named-axis copies changed (its SHA-256; its time does not count), went missing or was added after the conversion, so the conversion record does not describe it, and the bricks (`RunInputs`) would refuse a run on it. The run stops before it writes anything but the report: convert the originals again into a new folder, and run preprocessing on that one (same output folder). |
| `source_changed_during_run` | Error | An image changed or went missing while the run was checking or reading it, so its rows would not describe it. No scientific outputs are published and sources are untouched; the discovery report is written. Wait until nothing writes to the experiment (an acquisition or a copy still running), then run again: the images already read resume from their staged rows. |
| `source_not_segmented` | Error | The run made by **Register the masks** (combined notebook, cell 5) is not of the images cell 4 segmented: an image added, missing or changed (its size, time or, where the segmented run recorded it, content SHA-256), another experiment folder, or content verification turned off for a run that verified content. Nothing is published; masks are never recorded for images other than the ones they were made from. Segment the images as they are now (cell 4: Open the run again, then Segment the whole experiment again), then register the masks again. |
| `mask_changed_during_check` | Error | A mask changed while its header was read, so the check cannot tell which version it describes. Wait until nothing writes to the masks (a segmentation or a copy still running), then check or run again. |
| `mask_changed_during_run` | Error | A mask changed or went missing after the run checked its header and before it published its results (its size or time, or for an OME-Zarr label image its files; also its content, unless content verification is turned off with `--no-verify-content`). Nothing is published; the discovery report is written. Wait until nothing writes to the masks, then run again: the images already read resume from their staged rows. |
| `mask_header_unbound` | Error | `scan_masks` called directly with masks found without their headers bound to the files' fingerprints (`find_masks(..., bind=True)` or `preflight(..., bind_headers=True)`), so their headers might describe other versions of the files. No mask is read and no report is made. Find the masks with their headers bound and scan again. The `masks` command and the notebook always bind them. |
| `mask_changed_during_scan` | Error | The `masks` command (or **Describe the masks**): a mask changed or went missing after its header was read or while its pixels were read. No report is written; an earlier `mask_relationships.json` is left as it was. Wait until nothing writes to the masks, then describe them again. |
| `mask_step_memory` | Error | The `masks` command (or **Describe the masks**): an image's masks are too large to read whole within the memory limit (1 GiB unless `--memory-limit`, or the notebook's memory setting, says otherwise) and cannot be read in row bands either: they are stored with Zstandard or PackBits compression, or in pieces that cannot be read apart, or one row does not fit, or a mask holds so many labels that their counts outgrow the limit. The masks are never read whole in their place. No report is written; an earlier `mask_relationships.json` is left as it was. Allow more memory, or, when the message says so, save the masks as tiled TIFF (uncompressed, deflate, LZW or LZMA) or OME-Zarr, then describe them again. |
| `mask_status_not_recorded` | Warning | The mask step read another masks folder than the one the run in this output folder recorded (or the run recorded none): its checks are not recorded as the run's, `mask_representation.json` is left as it was, and the report shows none of its relationships or refusals. To check the run's masks, run the mask step on the masks folder the run recorded; to use these masks, run preprocessing with this masks folder, then the mask step. |
| `mask_over_read_limit` | Warning | The `masks` command (or **Describe the masks**) with a memory limit above 1 GiB: it could read these masks, but they keep all their depth slices or time points together, so opening one needs more than 1 GiB, and the next steps and the other bricks will refuse them whatever the limit. Save each mask again (8-bit or 16-bit: open it in Fiji, **File > Save As > Tiff**), then run preprocessing and the mask step again. |
| `mask_without_pixels` | Error | The `masks` command (or **Describe the masks**): a mask plane has no pixels (a height or width of 0), so it has no objects to describe. No report is written. Save the mask again with its image's height and width. |
| `no_usable_planes` | Error | No plane has finite pixel values. Check the images. |
| `tiff_outside_leaf` | Error | Images sit in a folder that also holds subfolders, so they have no condition or repeat of their own. A folder holds either images or subfolders, never both. Move the images into a folder of their own, or out of the experiment folder. |
| `folder_order_unsure` | Warning | The folder names look like the other order (repeat first, or condition first). Both readings are shown; the order is not changed. |
| `non_tiff_file`, `empty_folder` | Warning | Files or folders that are skipped. |
| `image_named_as_mask` | Error | An image is named like a mask of another image (`f1_mask.tif` beside `f1.tif`; the endings `_mask`, `_masks`, `_cp_masks`, `_labels`, `_label`, `_seg`, `_segmentation`), and a mask is never analysed as an image. If it is a mask, move it into a masks folder outside the experiment, or exclude it; if it is an image, rename it. |
| `mask_folder_in_experiment` | Warning | A folder inside the experiment is named like a masks folder (`masks`, `ctrl_masks`, `CellLabels`) and holds files named like masks of the images; they would be analysed as images. Move it out of the experiment and give it as the masks folder, or rename it if these are images. |
| `planes_read_in_blocks` | Warning | Planes too large to measure whole within the memory limit are read and measured in blocks. The figure is the run's own need: one channel read and its histogram computed at once (mostly the histogram's working arrays). Reading every channel of a plane without a histogram, as `RunInputs.read_plane` and later bricks do, needs another amount (`xyc_plane_memory`), checked when they read; for a 30720 x 36864 x 3 `uint16` OME-Zarr mosaic about 14.8 GiB here and 8.6 GiB there. The results are the same; nothing to do. Raise the limit to read them whole, which is faster. |
| `chunks_too_large_for_windows` | Warning | `check` and `run`: an OME-Zarr image is stored in chunks so large that a later brick reading it in windows (a patch-window route, through `RunInputs.window_reader`) cannot read even one window within the memory limit: a chunk is decoded whole for any window it holds, so a store in one chunk per plane is decoded whole for every window. Preprocessing itself reads it (in blocks). The same image is refused when a window reader is opened on it, with the same advice. If it is an OME-Zarr copy written by `convert --store ome-zarr` or the notebook before v0.10.1 (one chunk per plane), convert the original images again into a new folder (copies are now written in chunks of about 512 x 512 pixels); otherwise save it again with chunks of at most 1024 x 1024 pixels along Y and X. |
| `missing_zarr_chunks` | Warning | `check` and `run`: chunks of an OME-Zarr image are not stored. The message names the image and how many of its chunks are missing. Writers usually leave out empty regions (zarr 3, ome-zarr-py, napari, ngff-zarr and dask do by default), and zarr reads such a chunk as the fill value (usually 0; undefined values for an array without one), so those pixels count as that value in the histograms and the image QC; the run goes on. An interrupted copy or download also loses chunks, and the files do not tell which: if the image was copied or downloaded, compare its number of files and bytes with the original's and copy it again if they differ. Only shard files are compared in a sharded array, and a store that is not a folder (a remote store) is not counted. A damaged chunk file is not this warning: it is refused when read (`unreadable_planes`). For an image with pyramid levels the warning counts only the chunks whose region the next level stores data for (a chunk or shard file there, not one covering the whole array or the whole level-0 shard): they may be lost, although empty chunks next to data are left out too. The others were probably left out as empty: they are a line of the report (*What was read from the files?*) and of the run's summary, not a warning. For masks (OME-Zarr label images) missing chunks are not a warning but a line of the report and of the run's summary. In a sharded pyramid whose levels share the shard shape, a lost shard file usually shows only in the left-out line, not in the warning: after a copy, compare the file count and size with the original. |
| `different_sizes` | Warning | Images have different widths or heights. Usually expected; otherwise check the camera settings. For a plain stack (no axes in its file), the sizes are compared once you confirm its axis roles, with those roles. |
| `W_MIXED_PLANES_AND_VOLUMES` | Warning | The run holds plane images and Z-stacks kept as volumes. Today every tool refuses such a run: split it into two experiments, or project the stacks. |
| `different_plane_counts` | Warning | Images have different numbers of time points or other planes (Z-stacks are left out: they have no pooled statistics). Images with more planes weigh more in pooled statistics. Check the acquisition if this is not expected. For a plain stack, compared with its confirmed axis roles, as `different_sizes`. |
| `different_frame_intervals` | Warning | `check` and `run`: the time between frames differs between the images of one condition, or between conditions, by more than 1 %. The message gives each time with its images (and their repeat folders) or conditions. Anything measured per frame, such as a speed, then means something different in those images: compare rates in time units. Check the acquisition settings or the metadata if this is not intended; the run goes on. Images without a recorded time are listed in the report (*What was read from the files?*, "Time between frames"), not compared. |
| `missing_frame_interval` | Warning | `check` and `run`: some time-lapse images record the time between frames and others do not. If you know it, export these images again with their metadata; the run goes on. When no image records a time, the report says so and there is no warning. |
| `different_z_steps` | Warning | `check` and `run`: the Z step (the distance between planes) differs between the Z-stacks of one condition, or between conditions, by more than 1 %. The message gives each step with its images (and their repeat folders) or conditions. A depth or volume counted in planes then means something different in those images: compare in micrometres. Check the acquisition settings, the metadata or `calibration.csv` if this is not intended; the run goes on. |
| `different_pixel_sizes` | Warning | The physical pixel size (from the metadata or `calibration.csv`) differs between images by more than 0.1 % (for example different objectives). Images outside the largest group of matching sizes are listed; when sizes only change by small steps from image to image, none is listed. Check the microscope settings if this is not intended. |
| `missing_pixel_size` | Warning | Some images have a pixel size (from the metadata or `calibration.csv`) and others do not, so it cannot be checked; images stated as measured in pixels count as without one, and the message says how many. State their sizes with `calibrate`, or export them again with metadata; if pixels are enough, there is nothing to do. |
| `unsupported_pixel_size_unit` | Warning | An image gives its pixel size or z-step in a unit that is not converted (only pm, Å, nm, µm, mm, cm and m are; for example inches), a time step (TIFF or OME-Zarr) in a unit that is not a known time unit (only nanoseconds, microseconds, milliseconds, seconds, minutes and hours are; for example days), or an OME-Zarr scale without a unit. The message names each image, axis and unit, and the units that are read. Those sizes are not used: the image is treated as uncalibrated on those axes. If the physical size matters, export it again with the size in a supported unit; a pixel size or z-step can instead be stated with `calibrate`, but a time step cannot (`calibrate` states only X, Y and Z): correct the time metadata and export the images again. Not reported for an axis whose size is stated. |
| `invalid_physical_calibration` | Warning | An image's metadata give a pixel size, z-step or time step that cannot be used (OME-XML in a TIFF that cannot be read; an ImageJ TIFF with a unit but no resolution tags; for OME-Zarr: `coordinateTransformations` that are malformed, of an unsupported type, stored in a separate file, or a scale that is zero, negative or not a number; for any image: a size too large or too small to be written in micrometres, such as `1e308 m`); the message names each image and what is wrong, with the value. The image is treated as uncalibrated on those axes; no size is made up. Correct the metadata, or state the sizes with the `calibrate` command: the warning goes once every lost pixel size and z-step is stated. A lost time step cannot be stated, so its warning stays until the metadata are corrected. |
| `partial_pixel_size` | Warning | An image has a pixel size along only one of X and Y (the other unknown or stated as pixels). Bricks that measure lengths will refuse it: nothing is completed or approximated. State both sizes with `calibrate`, or both as pixels. |
| `non_square_pixels` | Warning | An image's X and Y pixel sizes differ by more than 0.1 % of the larger (for example 0.5 and 0.51 µm). Bricks that measure lengths (perimeter, Feret diameter, axis lengths) will refuse it. If the pixels are square, state both sizes, equal, with `calibrate`; otherwise no action is needed if no lengths are measured. |
| `near_square_pixels` | Note (shown as a warning) | An image's X and Y pixel sizes differ by 0.1 % of the larger or less (for example 0.5 and 0.5004 µm): square pixels (owner decision D4). Bricks measure at both exact sizes and record both, never at their mean. No action needed. |
| `calibration_axis_absent` | Warning | `calibration.csv` states a size for an axis some images do not have (for example a Z size for 2D images or projections); the message names them. No size is recorded for an axis an image does not have. Give the statement a narrower target, or no action if it is meant for the other images. |
| `calibration_differs_from_header` | Warning | `calibration.csv` states a pixel size (or `pixels`) that differs from an image's metadata; the message names each image and axis with both sizes. The stated size is used. Correct or remove the statement if the metadata are right. |
| `calibration_target_not_found` | Error | `calibration.csv` names a folder or image that is not in the experiment (names are compared exactly, case included). Correct the target, or remove the line. |
| `calibration_target_root` | Error (reason) | Not a message of its own: the reason given inside the refusal of a pixel-size target of only slashes, backslashes and `.` steps (`/`, `//`, `\`, `.\`, `./.`, `.//`, `././`), which names no folder and is never read as the whole experiment. In `calibration.csv` the message is `calibration_unreadable` (below), naming the line and this reason, and the run stops, the file kept; `calibrate` and the notebook's calibration card refuse it and change nothing. For the whole experiment give the target `.` (in the notebook, **Use for all images**); otherwise give the folder or image. |
| `calibration_unreadable` | Error | `calibration.csv` cannot be read; the message names the line and what is wrong. The file is left as it is: correct it, or remove it to use the sizes in the metadata. |
| `unbalanced_images` | Warning | A condition and biological repeat has fewer than half or more than twice the median number of images. Check for missing, misplaced or duplicated images. |
| `repeat_missing_conditions` | Warning | A biological repeat is not found in every condition. It is still used. If it has another folder name in some condition, pair it in the experiment design (step 1). |
| `design_not_confirmed` | Error | Some repeat groups are not confirmed as comparable. Confirm them in the notebook's describe steps and save the description again. |
| `lab_links_invalid` | Error | The `--lab-links` file cannot be read, is not one JSON object with exactly `repository_url`, `commit`, `experiment_path` and optionally `repeat_codes`, or a value is of another type, empty, has spaces around it, or (`commit`) is not a full lowercase SHA, or (`repository_url`) holds a credential, a query string or a fragment; or `--confirm-repeat-codes` was given with nothing to confirm. Nothing is read or written. Correct the file. |
| `lab_links_repeat_codes_not_confirmed` | Error | The lab-tool links map repeat codes to biological repeats, and the mapping was not confirmed. Check each pair the run prints, then give `--confirm-repeat-codes`. |
| `lab_links_repeat_unknown` | Error | A lab-tool repeat code names a biological repeat the description does not declare (IDs are compared exactly; a folder name or display name is not an ID). Correct the file. |
| `lab_links_repeat_twice` | Error | Two lab-tool repeat codes name the same biological repeat; each repeat has exactly one code. Correct the file. |
| `lab_links_repeat_missing` | Error | The lab-tool repeat codes leave out a biological repeat of the description; a mapping names every repeat. Add its code, or leave `repeat_codes` out. |
| `rgb_not_possible` | Error | The image type RGB was chosen, but the images are not three channels of a whole-number pixel type. If the images are separate stains, describe them as separate channels. If they are genuinely RGB, verify that the stored colour-sample count and axis roles are correct. |
| `repeat_group_conflict` | Error | A repeat group holds two folders of the same condition. Move one into another replicate on the *Replicates* page and save the description again (*Check and save*). |
| `invalid_experiment_design` | Error | A repeat group has no usable name (empty, `NA`, `nan`, `none`, `null`, `n/a`, `<NA>`, or spaces around it), two repeat groups are spelled the same apart from upper and lower case, or a confirmation date is not written `YYYY-MM-DD`. It comes from a description edited by hand or rows built in code; correct the description (the message names the folder). |
| `image_intensity_outlier` | Warning (intensity check) | An image's median or high percentile in a channel is far from the other images of its condition and biological repeat. Look at it: it may be out of focus, contain debris or bubbles, or have been acquired differently. Exclude it if it is faulty. |
| `repeat_intensity_shift` | Warning (intensity check) | The brightest biological repeat of a condition is at least 1.5 times the dimmest (`repeat_fold_limit`), in the mean of their images' medians or 99.8th percentiles. Compared from 2 biological repeats on; the images (fields of view) of one repeat do not count as repeats. It does not say which of the two is unusual. Check whether they were prepared or acquired differently, and whether the same repeat differs in every condition; normalising per biological repeat in later bricks removes such differences. |
| `saturated_image` | Warning (intensity check) | More than the limit (default 1 %) of an image's pixels in a channel are at the largest value of its pixel type, so their true intensity is lost. Check the exposure, gain or laser power. |
| `saturated_signal` | Warning (intensity check) | More than 5 % of the signal of an image channel (the pixels above the image's own threshold) are at the largest value of its pixel type. The brightness of this stain is too low in that image: keep that in mind when you compare it with others. Look at the outlines before you measure its shape: where the brightest parts are cut off, edges can shift. |
| `tissue_mostly_lost` | Warning (intensity check) | A colour image has less than half the tissue of the other images of its condition and biological repeat. Open it: if the tissue was torn off, folded or out of the field, leave the image out. |
| `nearly_all_tissue` | Warning (intensity check) | 95 % or more of a colour image is taken as tissue. If it shows empty glass, look at its tissue mask before you use it. |
| `no_glass_found` | Warning (intensity check) | No clear area of empty glass was found in a colour image. Look at its tissue mask: pale tissue may be missing. |
| `glass_not_sure` | Warning (intensity check) | Much of a colour image is pure white, and a darker, even area was taken as the empty glass. Look at its tissue mask: pale tissue may be missing. |
| `no_intensity_spread` | Warning (intensity check) | An image's channel has the same 1st and 99.8th percentile (empty or blank), so it cannot be normalised on its own. Check the channel, or exclude the image. |
| `channel_unlike_others` | Warning (channel check) | A channel of one well or dish does not look like the same channel in the other wells or dishes of its condition: its level, brightness or contrast differ by about 1.8 times or more and by much more than wells or dishes usually differ. The message names the nearest other channel, or says it looks like a channel this well or dish does not have (for example a fourth channel only other repeats have). Look at the images of that well or dish in that channel: check its channel tag and how the images were exported, and whether the stain, exposure or acquisition differed. Nothing is changed or blocked. With very noisy data (wells differing by about 30 % per channel) false warnings are frequent (171 of 300 simulated runs without a swap warned); floats converted from whole numbers with medians near zero can warn falsely, and 16-bit and 0-1 float images agree only above the integer floor (a high percentile above about 333 counts). |
| `possible_channel_swap` | Warning (channel check) | Two channels of one well or dish look like each other's channel in the other wells or dishes (for example "DAPI and GFP look swapped"), or one channel clearly looks like another channel of the same well or dish: its channel tags may be in the wrong order. Check its channels against how its images were acquired; if they are swapped, correct them in the experiment description and run again. Nothing is changed or blocked. A swap made in every well or dish of a condition is not found: the check compares each well or dish with the other wells or dishes of its condition. When a channel could be swapped with two others, the pair whose two channels look most like each other is named, and the third channel gets its own "does not look like ... but like ..." warning; channel names never decide. |
| `ambiguous_channel_swap` | Warning (channel check) | Channels of one well or dish look exchanged in more than one way that the check cannot tell apart (for example "channels A, B and C look swapped in more than one way": its B looks like A or C), so no pair is named. Check the channel tags of every channel named against how the images were acquired, and correct its channels in the experiment description only once you know which are swapped; run again. Nothing is changed or blocked. |
| `image_outlier_not_assessable`, `repeat_shift_not_assessable`, `saturation_not_assessable` | Note (intensity check) | A check that could not be made, said so rather than left silent: for example a condition with only one biological repeat, which has nothing to be compared with, or values that are all the same (zero spread). Notes are not warnings: they are listed under **Notes** in the notebook and the printed checks, are not counted as warnings, and are not in `report.json`. No action is needed to continue. |
| `channel_without_finite_pixels` | Warning (intensity check) | An image's channel has no finite pixels (every value NaN or infinite), so its intensities were not checked and it cannot be normalised from its own pixels. Exclude the image, or fix the channel in the source data and run again. |
| `channel_names_differ` | Error | Channel names differ between images at the same channel number, so different stains would be pooled as one channel. Spaces at the start or end of a name are ignored (and noted in the manifest); otherwise names must match exactly, and names that differ only in inner spaces are quoted and reported as such. Check the channel order; export the images again with the same channel order and names, or exclude the images whose channels differ. |
| `non_finite_pixels` | Warning | NaN or infinite pixels are left out of the histograms and counted. |
| `mask_hierarchy_cycle` | Warning (mask step) | The direct parents of some mask types form a cycle (for example A inside B in some images, B inside C in others and C inside A), so no parent-child hierarchy can be inferred for them. The hierarchy lists them together as `[cycle: …]` with every link. Check those masks; nothing is guessed. |
| `no_finite_pixels` | Warning | Some planes have a channel without finite pixels; those channels are left out of group statistics. |
| `excluded_images`, `excluded_path_not_found` | Warning | Images excluded as requested, or an excluded path that matches no image. Exclude single images: a folder excludes nothing. |
| `typed_by_hand_placeholder` | Error (command line) | A word of the command is still `<type the path by hand>`, pasted from a printed Windows command. Type the word the line "Path to type by hand" gives in its place; nothing was read or written. |
| `manifest_section_digests_malformed` | Error (other bricks) | The run manifest's `experiment_description.section_digests` does not hold exactly the sections `conditions`, `channels`, `repeats` and `masks`, each a lowercase SHA-256 (`ManifestSectionDigestsError`, when the manifest is read). The manifest was changed after the run; the message names the field. Nothing is filled in: run preprocessing again. |
| `manifest_section_digest_mismatch` | Error (other bricks) | `RunInputs.open` found a section digest in the run manifest that is not the digest of that section of the published `morphobricks.toml` the run read (`SectionDigestMismatchError`); the message names each such section. The manifest was changed after the run, and later bricks key their caches on these digests, so the run is refused, never corrected. Run preprocessing again. |
| `manifest_channel_coverage_mismatch` | Error (other bricks) | `RunInputs.open` found a `channel_coverage` in the run manifest that is not the channel coverage of the published `morphobricks.toml` the run read (`ChannelCoverageMismatchError`); the message names `experiment_description.channel_coverage` and each biological repeat that differs. The manifest was changed after the run, so the run is refused, never corrected. Run preprocessing again. |
| `manifest_unit_record_malformed` | Error (other bricks) | A record of the run manifest's `experiment_description.units` is not an object with `repeat`, `condition`, `technical_repeat`, `channels` and `image_type_header_verified` of their types, or holds a field the run does not write (`ManifestUnitRecordError`, when the manifest is read). The manifest was changed after the run, or was written by a newer release that records a unit field this one does not know (refused, never ignored); the message names the unit record and the field. Nothing is filled in: run preprocessing again. A manifest written before v0.5.2 never reaches this check: its version is refused first. |
| `manifest_unit_record_mismatch` | Error (other bricks) | `RunInputs.open` found a unit record in the run manifest that is not a unit of the published `morphobricks.toml` the run read: an unknown repeat, condition or technical repeat, a unit recorded twice or not at all, other channels, or a declared `rgb_header_override` that the description does not declare (`UnitRecordMismatchError`); the message names the unit record and the field. Run preprocessing again. |
| `ignored_masks_invalid` | Error | `ignored_masks.toml` in the output folder cannot be read as `declare-masks --ignore` writes it (other keys, another version, a name twice or with a `/`, a link). `declare-masks` reads the list before changing it, so it cannot rewrite an unreadable one: move the file out of the output folder (keep it as a backup), recreate the list with `declare-masks --output FOLDER --ignore TYPE` for every mask type you still intend to skip, and run preprocessing again. |
| `masks_folder_not_found` | Error | The masks folder does not exist. Select the folder that holds one folder per kind of mask. Later bricks opening a run (`RunInputs.open(..., masks_root=...)`) refuse a masks folder given that does not exist or is a file with the same code (`MasksFolderNotFoundError`); it is never read as a folder without masks. Give the folder that holds the masks, or leave `masks_root` out to use the one the run recorded. |
| `masks_folder_unreadable` | Error | The masks folder, or a folder below it, cannot be listed (for lack of permission, an I/O error, a disconnected drive), so the masks in it would be missed; it is never taken for an empty folder. `check` and `run` name each such folder (`.` is the masks folder itself), a projection refuses with `projection_masks_unverified`, and a later brick opening the run (`RunInputs.open`, also with `masks_root=...`) raises `MasksFolderUnreadableError`. A folder inside the type folder of a mask type `ignored_masks.toml` lists is not an error (its masks are skipped), unless an image folder has the same name. A recorded masks folder that is no longer a folder raises `MasksFolderNotFoundError`. Check the folders' permissions (and that the drive is connected), or give another folder. |
| `output_inside_masks` | Error | The output folder is inside the masks folder, where the run's files would be read as masks. Choose another output folder. |
| `experiment_inside_masks` | Error | The experiment folder is inside the masks folder, where its images would be read as masks. Select the folder that holds only the masks, next to the experiment folder. |
| `copies_inside_masks` | Error | The masks folder holds named-axis copies (a conversion record), which would be read as masks. Move the copies out of the masks folder. |
| `masks_inside_experiment` | Error | The masks folder is inside the experiment folder, where its folders would be read as conditions and repeats. Move it next to the experiment folder. |
| `mask_names_differ_in_case` | Error | Two kinds of mask have names that differ only in upper/lower case. Rename one. |
| `duplicate_mask` | Error | An image has two masks of one kind (two extensions, or a file and an OME-Zarr label image of the same name). Keep one. |
| `unreadable_mask` | Error | A mask cannot be opened, or is incomplete (the end of the file is missing: copy it again), or holds several images, or the `labels` group of an OME-Zarr image cannot be read (it must list its label images). Save the mask again as a TIFF label image, or repair the OME-Zarr labels. |
| `mask_not_2d` | Error | A mask has dimensions other than Y and X that its metadata does not name as depth (Z) or time (T), for example a plain stack. (A mask one pixel high or wide is a 2D mask, not this error.) State the axes of its mask type once (`--mask-axes Cells=TYX`), or save it as a 2D label image, or with its axes named (an ImageJ hyperstack or OME-TIFF with axes TYX or ZYX). |
| `shared_mask_not_supported` | Error | A mask type is stated `YX` (`--mask-axes Nuclei=YX`): one 2D mask shared by every plane of its image. That option was removed: MorphoBricks v1 analyses 2-D planes, and a mask has the time points of its image. Remove the statement (a 2D mask needs none); for a time-lapse, save one mask plane per time point (`TYX`, named or stated). |
| `invalid_mask_axes`, `mask_axes_contradict_header` | Error | Axes stated for a mask type do not fit its masks (one role, Y, X, Z or T, per axis; Y and X once each), name a type that is not found, or contradict the axes a mask's metadata names. Correct the statement. |
| `mask_layout` | Error | A mask is stored with its Y and X the other way round from its image as read (its header names X before Y, for example `XY`, named in the message with the mask; or the image's height and width swapped). Masks are never transposed: save it again with `numpy.swapaxes(mask, -1, -2)`. |
| `mask_planes_differ` | Error | The masks of one image have different numbers of depth slices or time points. Make every mask of an image with the image's time points. A 2-D mask is never shared by several planes. |
| `mask_planes_mismatch` | Error (`check`, `run`) | A mask does not have the time points and depth slices of its image under the confirmed axis roles: the masks of a time-lapse must have the same T as their image, one plane per time point, and a 2D mask fits only an image with one plane, whatever its metadata names (it is never shared by several planes). Save one mask plane per time point, with the axes named (`TYX`) or stated (`--mask-axes Cells=TYX`); for a Z-stack kept as a volume, one per depth slice (`ZYX`); or check the axis roles. |
| `mask_size_mismatch` | Error | A mask does not have the width and height of its image. Check that it was made from that image at full resolution. |
| `mask_pixel_type` | Error | A mask's pixels are not whole numbers (for example decimals). Save it as an integer label image. |
| `mask_lossy_codec` | Error | A TIFF mask is stored with a lossy codec (JPEG, JPEG 2000, WebP, JPEG XL or JPEG XR), which changes pixel values, so its labels may not be the ones written. The message names each mask and its codec; nothing is read. Save the mask again from the segmentation, uncompressed or with a lossless codec (zlib, LZW or Zstandard). |
| `mask_missing` | Warning | Some images have no mask of a kind that other images have; their objects of that kind cannot be measured. Add the masks, or exclude the images. |
| `ambiguous_mask` | Error | A mask's name could belong to two images (one image name starts another's) or fit both layouts. Rename the masks or the images so each names one image and one kind. When every image it could belong to is excluded, it is not an error: it is listed with `mask_of_excluded_image` and ignored. |
| `mask_without_image`, `mask_outside_type_folder`, `mask_of_excluded_image`, `mask_in_inspection_folder` | Warning | Files in the masks folder that match no image of the experiment (check the folder and file names), OME-Zarr masks there (save them as TIFF files, or as label images inside the OME-Zarr images), other files directly in the masks folder, masks of excluded images (also a mask whose name could belong only to excluded images), or TIFF files put among the pictures of `tissue-mask`. They are not used. |
| `images_not_in_manifest`, `images_missing`, `images_changed`, `identity_differs`, `axis_mapping_mismatch` | Error (other bricks) | A later brick checked its images against this brick's run (`check_sources`): an image the run did not analyse, no longer there, changed since, recorded with other labels or position (or with none), or read with axes the run gave other roles. Run this brick again on the experiment as it is, or use the run's labels and axis roles. |
| `UnrecordedFilesError` | Error (other bricks) | The experiment holds images or masks that the preprocessing run neither recorded nor excluded, for example added after the run. Later bricks never look for images themselves, so they refuse rather than leave them out: run this brick again on the experiment as it is (with its masks folder, `--masks`, for masks), or exclude the images. Files the run ignores (non-image files, system files, masks matching no image) do not count. A run holding OME-Zarr images also needs the `zarr` extra here (`pip install "morphobricks-preprocessing[zarr]"`), so that their label images can be checked; an OME-Zarr image whose `labels` group cannot be read is refused too. |
| `bank_outlines_not_copied` | Warning | `run` on an image bank: some masks were not copied into it; the message says why (not enough space or memory, a folder that is read-only or locked, or an image of the older OME-Zarr form 0.4). They are used from the masks folder, so the results are the same. |
| `bank_outlines_replaced` | Warning | `run` on an image bank: mask files changed, so their copies in the image bank were replaced. Earlier runs on this image bank have to be run again. |
| `outlines_only_in_bank` | Warning | `check` and `run` on an image bank: some of its masks have no file in the masks folder (any more), or the masks folder of the earlier run is not there. They are used from the image bank. Nothing to do if this is right; to leave out a type of mask, use `declare-masks --ignore`. |
| `zarr_not_installed` | Error | OME-Zarr images need the `zarr` extra. Install it, or exclude the OME-Zarr images. |
| `A_DESCRIPTION_REQUIRED` | Error | The output folder has no published description. Nothing is written, and the exit status is 1. Publish it with `describe --publish`, `register_dataset` or the notebook's **Check and save**. |
| `R_CONFIRMED_ID_CHANGED` | Error | A saved ID was changed. Saved IDs never change: undo the edit. For a saved channel whose position or header name changed, the notebook asks for one click that records it. |
| `A_MASK_UNCHECKED` | Error (other bricks) | The masks step has not read this mask, or it changed since. If the masks folder was moved without the experiment, first run preprocessing again with `--masks` naming the new folder. Then, or if nothing was moved, run the masks step on this output folder: `morphobricks-preprocessing masks --output FOLDER`. |
| `A_SCOPE_INCOMPLETE` | Error (other bricks) | A tool asked for a channel that some images lack. Choose the units that have it, or a channel that all have. |
| `mask_files_not_recorded` | Error | `convert-mask`: the run recorded no file of this declared mask. Run preprocessing with the masks folder, then convert. |
| `mask_type_differs_in_case` | Error | A mask type differs only in upper or lower case from a folder already in the masks folder. Type the existing name, or choose another. |
| `cellpose_mask_not_binary` | Error | Notebook: Cellpose masks were answered as binary. They give each object its own number: register them as `instances`. |
| `default_cap_read_serially` | Warning | The default memory cap cannot hold the largest image, so the images are read one at a time. The results are the same. |
| `earlier_run_changed` | Error | Another run was published in the output folder since this one was planned. Nothing is written. Plan again. |
| `W_UNUSED_CHANNEL` | Warning | The description declares a channel that no folder uses. |
