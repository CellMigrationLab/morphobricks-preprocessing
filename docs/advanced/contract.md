# Preprocessing Brick Contract

This document states the rules other bricks can rely on. A change to a file's format changes
that file's version, as the section on the file says (run manifest: `manifest_version`, §9;
histogram table: `schema_version`, §5).

Sections 3–7 (pixel types, histograms, the histogram table, group statistics, normalization
parameters) are defined by the [normalization brick's contract][normalization contract]
(§1.2 and §6), whose code computes them (`morphobricks_normalization`). They keep their
numbers here as short pointers, with the rules this brick adds for a whole experiment; any
change to them goes through the normalization brick.

The notebook's step numbers here are those of its embeddable pages: 1 `folder_step`, 2 `axis_step`,
3 `run_step`, 4 `results_step`. The app shows the same cards in seven steps
([user guide](user_guide.md#2-the-notebook-app)).

[normalization contract]: https://github.com/CellMigrationLab/morphobricks-normalization/blob/main/docs/advanced/contract.md

## 0. Every run is described (Spec ADR 0002 AR10/AR11)

**Every run needs a published experiment description** (`morphobricks.toml` in its output
folder, experiment-v1). Without one every route refuses the run with the one code
`A_DESCRIPTION_REQUIRED`, before anything is read or written, naming the fix, both routes that
publish one: the notebook's describe steps and *Check and save*, or the command line's
`describe ... --publish` (fast mode; without `--publish` it shows what is still open):

| Route | Refusal |
|---|---|
| `run_experiment` | `RunResult(written=False)` whose first issue is the error `A_DESCRIPTION_REQUIRED`, with `output_inside_experiment` / `output_inside_masks` when the folders given say so (their paths are compared; no image header and no recorded run is read); no report, no lock, nothing in the output folder (`required_description.undescribed_issues`). |
| `prepare_mask_step` (and the command line's `masks`) | `MaskStep.refusal` is the error; nothing is read. |
| Command line `check`, `run`, `masks` | The error is printed, exit status 1, before the recorded run is read, `--log` opened or `--remove-stale-lock` applied; nothing written. |
| `RunInputs.open` | `DescriptionRequiredError` (a `RunInputsError`, `code == "A_DESCRIPTION_REQUIRED"`). |
| Notebook | The run waits for *Check and save*; there is no undescribed notebook (`PreprocessingNotebook` has no `describe` argument). |

There is no undescribed run. `experiment_design.csv` is an output only, derived from the
description (§12); no route takes a design as input. The name refusals `R_FOLDER_NOT_NFC` and
`R_MASK_TYPE_NAME_INVALID` always apply. Run manifests of versions other than 8 are refused (§9: "run preprocessing again"). The FOV key is `condition`, `biological_repeat`,
`technical_repeat` and `position_id` (the image file stem; Spec ADR 0002 AR11 (2)): a position is
always read together with the canonical condition, repeat and technical-repeat IDs (§9.1), never
as an identity alone.

## 1. Folder hierarchy and labels

```
<experiment root>/<condition>/<biological repeat>/<technical repeat>/<image>.tif     condition_first (default)
<experiment root>/<biological repeat>/<condition>/<technical repeat>/<image>.tif     repeat_first
```

| Rule | Detail |
|---|---|
| Images | TIFF files (`.tif`, `.tiff`, any case), Aperio SVS slides (`.svs`, any case; a TIFF variant whose baseline image alone is read, §2 "Series", issue #294) and OME-Zarr images: folders whose names end in `.zarr` (any case, usually `.ome.zarr`). An OME-Zarr folder is one image, never a subfolder, and is not entered. Both may be mixed in one experiment. |
| Order | Stated when the experiment is described (`folder_order`: `scan_dataset`, `describe --folder-order`, the notebook's Order of the folders) and kept in the output folder's `folder_order.toml` (`version`, `folder_order`), which every later step reads; without the file, condition first. It applies to the images and the masks. `folder_order.labels_of` is the one place where folder names become labels: the description, the manifest and every later brick hold labels in the one order condition, biological repeat, technical repeat. The other order for an output folder already described is the error `folder_order_differs`. Names that look like the other order are the warning `folder_order_unsure`, never a change. |
| Leaf folder | A folder that contains images and no subfolders. Only images directly in leaf folders are analysed. A folder holding both images and subfolders is the error `tiff_outside_leaf` (OME-Zarr images included): its images have no level, and every MorphoBricks brick refuses such a folder rather than skip them. |
| Missing levels | A branch may stop early; the missing labels are `single`. If the root itself is the leaf, all three labels are `single`. With the repeat first, the condition folder is missing in every repeat or in none (`condition_folder_missing`): a condition `single` is the only condition (experiment-v1 §3.2). |
| Skipped levels | Not possible: a level only exists below its parent level. |
| Folders named `single` | `single` is the MorphoBricks value of a level with one member, the value missing levels get. A folder named `single` in lower case is accepted as that value when it is the only folder in its place (system folders aside): `<condition>/single/<image>.tif` gives the biological repeat and the technical repeat `single`, the labels of `<condition>/<image>.tif`. It stays an error (`reserved_folder_name`) when it is spelled in another case (`Single`, a different label) or has other folders beside it (its level would then have several members, one called `single`). |
| Uniqueness | Folder names need only be unique among siblings, ignoring case. Two folder names of one level (condition, biological repeat or technical repeat) that differ only in case are the error `case_conflict`, whether siblings or anywhere in the experiment (`ctrl/Rep1` and `treated/rep1`; decision D-e, §16). |
| Names | Every label and `position_id` passes `check_identity_text` (§16): no leading or trailing whitespace, and not `""`, `NA`, `nan`, `none`, `null`, `n/a` or `<NA>` in any case, which table readers turn into a missing value. A folder or image name that fails is the error `invalid_name` (decision D-e). |
| Depth | At most three folder levels below the root. A folder below the technical-repeat level is an error. |
| Links | A symbolic link to a file or folder (on Windows also a directory junction) is followed (PP2, owner 20 December 2026). One whose real path (`os.path.realpath`) leaves the experiment folder, itself resolved, is the **warning** `link_outside_folder`, naming each link and its resolved target; its files are recorded and fingerprinted as any other. `RunInputs` refuses a link out that its run's `discovery_report.json` does not record (added since the run), and the mask conversion helpers refuse a link out of the masks folder. A link to a folder on its own path (the folder holding it, or one above) is the error `link_loop`; one file reached by two paths (a link and its target, two links, a linked folder and its target, or two hard links: the same device and inode, from the one `stat` taken per image or mask; owner, 2 November 2026) is the error `linked_twice`, naming both. A broken link is reported by its reader (`unreadable_tiff`, `unreadable_mask`), never skipped. Hidden and system names (§1) are skipped before any link is looked at, so a hidden link is never followed; a link *to* a hidden folder is followed, so its files are found once, under the link's name. The links inside an OME-Zarr store are held to the same rule, though the store is not entered as a folder level: its folders are listed and only its links resolved, about 84 ms per 20,000 store files on each discovery (accepted by the owner, 2 November 2026). The masks folder follows the same rule (§15), with `RunInputs` (§9.1) and `convert` (§17) refusing the same links; one helper, `links.LinkGuard`, walks both folders. |
| Mount points | A mount point below the experiment or masks folder (another disk or share, a bind mount) is read as any other folder, with no warning, and its files are recorded as any other (owner, 24 December 2026). It is refused only where files are written: in the masks folder by the mask conversion helpers and the Cellpose segmentation (`mounted_folder`), and in a copy tree (`copy_folder_has_links`, §17). A mount point is a path listed in Linux's `/proc/self/mountinfo`, or a folder on another device (`st_dev`) than the folder written into. **Not seen:** a mount made after the check; and, where no mount table can be read (macOS, BSD, Windows, a Linux without `/proc`), a mounted single file or a mount of the same device. |
| Unlisted store folders | A folder inside an OME-Zarr store (in the experiment or the masks folder) that cannot be listed (permissions, a disconnected drive) is the error `store_unreadable` (#392), naming each such folder: its links are not known, so the store is not taken as checked. Like the link errors, `RunInputs` (§9.1) and `convert` (§17) refuse it too (`links.LINK_CODES`). |
| Hard links | An image or mask whose link count is above 1 (`st_nlink`, from the one `stat` taken per image or mask; it has other names, perhaps outside the folder, through which it can change) is the warning `hard_linked_file`, naming it and its count (owner, 3 November 2026). It is read and fingerprinted as any other file; the files inside an OME-Zarr store are not counted. |
| System files | Dot-files and dot-folders (`.DS_Store`, `._*`, `.ipynb_checkpoints`), `Thumbs.db`, `desktop.ini`, `__MACOSX`, and the folders Windows keeps at a drive's root, `System Volume Information` and `$RECYCLE.BIN` (any case; #763), are ignored without a warning. |
| Scope | A group is identified by its full label path, e.g. `(control, bio_rep1)`. |
| Positions | Every image is exactly one position (field of view): files with several positions, scenes, series or tiles are refused (§2). Its `position_id` is the image name without its extension (`.tif`, `.tiff` or `.zarr`, any case, with a preceding `.ome`, or `.svs`): `img_01.ome.tif` gives `img_01`; a name that is only an extension (`.tif`, `.ome.zarr`) is refused. `discovery.position_id` is the one function every MorphoBricks brick names positions with (cross-brick decision D85, 29 October 2026), so it also removes the other image extensions bricks read (`.png`, `.jpg`, `.jpeg`, `.bmp`, `.gif`, `.npy`; naming only: this brick still analyses TIFF, Aperio SVS and Zarr images only). A position is identified by `condition`, `biological_repeat`, `technical_repeat` and `position_id` (cross-brick decision D02, 26 October 2026), so equal names in two technical repeats are two positions. Two images in one leaf folder with the same `position_id`, ignoring case (`img_01.tif` and `img_01.ome.zarr`), are an error (`duplicate_position_id`): the brick does not guess which is which. |
| Masks in the experiment | Masks belong in a masks folder outside the experiment (§15); discovery screens for masks it would analyse as images (decision D-i, `mask_name_issues`, §16): `image_named_as_mask` (an error: rename the file or exclude it; an excluded file is not reported) for an image named after another image's `position_id`, then `_mask`, `_masks`, `_cp_masks`, `_labels`, `_label`, `_seg` or `_segmentation` (any case, anywhere in the experiment: `f1_mask.tif` beside `f1.tif`; `A1_2.tif` and `f1_DNA.tif` are images), and `mask_folder_in_experiment` for a folder named like a masks folder (`masks`, `ctrl_masks`, `CellLabels`) holding images named as masks of the other images (`<position>` or `<position>_<anything>`), a warning: such files may be images. |
| Paths | `source_relative_path` is relative to the experiment root, with `/` separators. |

## 2. Axes

Roles X, Y, Z, C, T. Exactly one X and one Y; each role at most once. Non-singleton axes
must have a supported role. One confirmed mapping per experiment. A row of the table is
an XYC plane: every channel of an image at one Z and T position (§5). Plane coordinates
`z` and `t` are zero-based and always written: an axis the image does not have, or has
with length 1 and no role, has coordinate 0. Channels are numbered from 0 in the image's
channel order; an image without a C axis has one channel.

| Rule | Detail |
|---|---|
| Prefill | Axis labels from metadata: `X`, `Y`, `Z`, `C`, `T` keep their role; the RGB samples axis `S` becomes C when there is no other `C`. Every other label is left unassigned for the user to choose. |
| Axis check | Every TIFF's confirmed roles are compared with the axes its own header names (`named_axes`, §16), position by position (`header_axis_issue`, `axis_disagreements`): a named axis keeps its letter as role, except that the RGB samples `S` may be C when the header has no C, and a length-1 axis may have no role. Confirmed roles that give the named Y and X the other way round are the **error** `axes_yx_swapped`; any other role for a named axis (`ZYX` confirmed `TYX`, a named angle or lambda axis given a role) is the **error** `axes_contradict_header` (a named axis longer than 1 without a role is `unassigned_axis`, a position axis `unsupported_axis`). Roles confirmed for a plain stack that put X before Y, such as `TXY`, are the **error** `axes_x_before_y` (owner decision of 1 November 2026): nothing is ever read transposed, so the images are saved again with Y before X, or as OME-TIFF copies with Y before X. Each error names every file with its header axes and confirmed roles and the likely cause (`likely_axis_cause`: tifffile labels a 3-D stack saved with `imagej=True` or `ome=True` `CYX`; an ImageJ stack of slices reads as Z; rows and columns exchanged), and offers two fixes: correct the axes, or save named-axis copies and run preprocessing on them. Such an image is never read: not transposed, not under a contradicted declaration. An axis the metadata does not name (a plain stack `IYX`, `QYX`, `QQYX`, or shaped metadata with a placeholder `QYX`; a plain 2D `YX` page and RGB `YXS` are named, decision D-d) takes the role the user confirmed: the image is read with it, with the **warning** `axes_not_named` recommending named copies before segmenting in other tools, and recorded as `axes_from: "confirmed"` (`AxisReview.axes_from`; `"header"` for every other image). A confirmation covers only the files it was given for, as they were then (`axis_check.ConfirmedAxes`, made by `fingerprint.confirm_axes` with each file's fingerprint): a plain stack outside it, new or changed since (another fingerprint), is the **error** `plain_stack_not_confirmed` and must be confirmed again; it is never read with roles confirmed for other images. An `AxisMapping` given to `run_experiment` confirms every file the run finds. OME-Zarr images take their roles from their OME-NGFF axes and never have these issues: confirmed roles that contradict those axes are `ome_zarr_axes_mismatch`, whatever the arrangement ("OME-Zarr axes" below, issue #72). Since one mapping covers each TIFF arrangement, all files of one arrangement pass or fail together. The notebook shows these codes as one card; when the roles agree with every header, the notebook and `run` say so ("Axes checked"). |
| Unsupported axes | Position-like axes (tile `R`, mosaic `M`, row `K`, column `J`) cannot have a role. If they hold more than one plane, the file is an error. |
| Singleton axes | An axis of length 1 needs no role; its index is always 0. |
| Missing axes | A file lacking axes the mapping has is read with those axes as length 1 only when the user confirmed this and only one arrangement fits; its coordinates for them are 0. The confirmation is `missing_as_singleton` (`run_experiment`, the notebook's step 2), `--missing-as-singleton` for both `check` and `run` (one option, `cli_run.add_missing_as_singleton`; not given, it is the earlier run's answer in the output folder, else no, resolved by the shared Python API, `dataset_check.taken_over`). `check` answers the metadata's `missing_axes` with the review of the suggested roles under that confirmation (`run.check_step.suggested_review(pre, missing_as_singleton=)`): the review's `missing_axes` or `ambiguous_missing_axes`, or nothing when every file fits, as `run` reports for the same roles. |
| Notebook readiness | Confirming a valid singleton mapping resolves its missing-axis error for running; folder, exclusion and all other metadata errors still block processing. |
| Series | Only the first image series, at full-resolution level 0. A file with more than one series is an error (`multiple_series`), with one exception: an Aperio SVS slide (issue #294, owner decision of 12 December 2026). A file named `.svs` (any case) that `tifffile` identifies as Aperio SVS (`TiffFile.is_svs`) is one image, its `Baseline` series (the first) at level 0, when every other series is one of the associated images `tifffile` names `Thumbnail`, `Label` and `Macro` (each at most once) and every page of the file belongs to the baseline, its reduced levels or one of them (`svs_slide.associated_images`). The associated images are listed in `TiffMetadata.ignored_series` and stated by the **warning** `svs_baseline_only` (recorded with the other issues in the discovery report); they and the reduced levels are never decoded, only their headers parsed, and every reader opens `series[0]` only, by window or block as for any TIFF. Anything else keeps `multiple_series`: a `.svs` file with another series or a page outside them, and every other multi-series TIFF, an Aperio file named `.tif` included. A `.svs` file that `tifffile` does not identify as Aperio SVS is `unreadable_tiff`. Other whole-slide formats (Hamamatsu NDPI, Leica SCN, ...) are not read: their extensions are `non_tiff_file`, and renamed `.tif` they are `multiple_series`. A slide's colour samples follow the RGB rules of §13 (photometric RGB, three samples). |
| One image, one file | An image is listed once. `tifffile` opens an image stored over several TIFF files (an OME-TIFF set whose files name each other, a Micro-Manager image over 4 GB) from each of these files. `TiffMetadata.stored_in` names the files its planes are in (empty for an ordinary file). Two or more listed files with a stored file in common are the **error** `same_image_listed_twice`; a file that stores no plane of the image it opens as is the **error** `image_of_another_file`, also when the other file is not listed. Both are found from the headers, by `check` and `run` (issue #733). No file is left out silently. Files that open as several positions keep `multiple_series` or `unsupported_axis`. A file that names other files but opens as its own position is accepted. Parts described only in a `.companion.ome` file are not found, nor parts whose files `tifffile` no longer joins because they were renamed or are links with other names. A file whose header names other files for planes of its image, and those files are not beside it, is the **error** `linked_files_missing` (`TiffMetadata.missing_files`), found from the header too. Only the files of the image opened are named, never the file itself (a renamed file is known by its UUID). |
| OME-Zarr axes | Taken from the OME-NGFF metadata (0.4 and 0.5; 0.3 axis names): a time axis is T, a channel axis C, space axes named z, y, x are Z, Y, X; any other axis has no role. **Nothing is guessed** (issue #73): the version the metadata state is read before the axes. An OME-NGFF 0.1 or 0.2 store is unreadable (`unreadable_ome_zarr`) whatever it contains: its metadata do not name its axes, and the order its specification fixes (`t, c, z, y, x`) is never assumed; the message says to re-save it as OME-NGFF 0.4 or later (owner decision, 2 November 2026). A store of OME-NGFF 0.3, 0.4 or 0.5 without `axes` (which those versions require), and a store without `axes` that states no version or another one, is unreadable too (`unreadable_ome_zarr`, naming what is missing; there is no confirmation path); so are `axes` that are not a list. **Every OME-Zarr image is matched by the roles it declares** (issue #72), whatever its arrangement: with the experiment mapping's arrangement, a confirmed role that is not the axis's declared letter (`ZYX` confirmed `TYX` or `ZXY`; an axis of no known type, `QYX`, confirmed `CYX`) is the error `ome_zarr_axes_mismatch`, naming each image with its declared axes and confirmed roles, and the image is never read under them (`axes.ome_zarr_mapping`, also used by `file_mapping_for`). Images in another order are matched by role: a Z, C or T axis the experiment lacks is allowed only with length 1, an axis without a role only with length 1, and experiment roles the image lacks follow the missing-axes rule; otherwise `ome_zarr_axes_mismatch` is an error. Its lengths are read by role too, whatever its arrangement: the axis-length checks (`unassigned_axis`, `unsupported_axis`) and the axis-length and plane-count summaries of the notebook and the report take each dimension's length from the image's axis with that role (`axes.file_axis_lengths`, issues #388, #452). An OME-Zarr image cannot be converted (§17), so these are not axis-check errors. |
| OME-Zarr images | Only level 0 (the first dataset of the first multiscales image) is read. A store with more than one image (several multiscales, a bioformats2raw folder with several series, a plate, a well with several fields) is an error (`multiple_series`). A chunk with no file is read as the array's fill value, as zarr reads it (writers usually leave out empty regions; a bad copy loses chunks too): `check` and `run` count such chunks from the store's folder listing, without opening a file (in a sharded array only shard files are compared: a shard that is there counts all its chunks as stored, whatever its index or nested shards hold; a store that is not a folder, such as a remote fsspec store, is not counted). With pyramid levels (owner decision, 17 December 2026) a level-0 chunk not stored may be lost when a chunk or shard file of level 1 covering part of its region (by the ratio of the two levels' shapes) is stored, and was probably left out as empty otherwise (no chunk data is read, so empty chunks next to data are also in the warning). A level-1 file that covers the whole array, or, with level 0 in shards, the whole level-0 shard of the chunk, is no sign of data there. The warning counts only the chunks that may be lost (if the levels cannot be compared, all chunks not stored), and those left out are `image_chunks_left_out` in `discovery_report.json` (per image `missing`, `chunks`, `fill_value`; only when there are some), a line of `discovery_report.txt`, of *What was read from the files?* in `report.html` and of `report.run_summary` (`RunResult.image_chunks_left_out`). Without a level 1 every chunk not stored is in the warning. The warning is `missing_zarr_chunks`, naming the image and the number (`zarr_missing.chunk_warnings`, #739); the run goes on. In a sharded pyramid whose levels share the shard shape, a lost shard file usually shows only in the left-out line, not in the warning: after a copy, compare the file count and size with the original. A chunk file that is there but damaged is refused when read (#735). |
| OME-Zarr labels | The label images of an image's OME-NGFF `labels` group (0.4 and 0.5) are listed with `ngff_label_names` and opened, level 0, with `open_ngff_labels` (by name; the name may be left out when there is one). They are never analysed; later bricks such as patch extraction use them as masks. |
| Experiment mapping | Defined on the TIFF arrangement when the experiment has TIFF files; in an experiment of OME-Zarr images only, on their arrangement with the most axes. |
| Channel names, significant bits | Recorded in the run manifest when metadata provides them; not part of the histogram table. Channel names that differ at the same channel index are the error `channel_names_differ` (issue #37): channels are matched by their number, so two stains at one number would be pooled as one channel. Only named channels are compared; a channel without a name in some images is not. Names are read without leading and trailing whitespace, for every image (TIFF, OME-Zarr and this brick's own copies), so `DAPI ` and `DAPI` are one name; the manifest records it (`channel_names_trimmed`, §9). Whitespace inside a name is compared exactly (`DA PI` and `DAPI` differ), with no override. An OME-Zarr channel label that is not text is malformed metadata: the image is unreadable (`unreadable_ome_zarr`), never read as an unnamed channel. |
| Physical sizes | Read with the header, recorded in the manifest (`files[].pixel_sizes`, §9), not part of the histogram table, and compared between images in the folder check (§11, in micrometres with each axis's own unit; a size without a known unit cannot be compared): `PhysicalSizes` with the size of one step along X, Y, Z and T and each axis's unit (OME-NGFF unit names). TIFF: OME `PhysicalSize{X,Y,Z}` with their own units (micrometres when left out) and `TimeIncrement`, or ImageJ resolution, `spacing` and `finterval` with `unit`, `yunit`, `zunit` (a time step is always validated; ImageJ's `tunit` is also read as `msec`, `µsec`, `minute` and `hr`, which OME `TimeIncrementUnit` is not, and is matched exactly except the names `sec`, `min`, `minute` and `hr`, read in any case: a symbol or a spelling with an SI prefix has its meaning in its case (`Ms` and `Msec` are megaseconds, `S` a siemens, `H` a henry), so `Ms`, `MSEC`, `S` or `H` is a unit that is not a known time unit and is never read as `ms`, `msec`, `s` or `h` (the time twin of #554); given in a unit that is not a known time unit, it is None and its unit as written is in `unsupported_units` with the axis `T`, issue #555; seconds only when the unit is left out), or, for an Aperio SVS file, the `MPP` (micrometres per pixel) of the baseline's description as the size of X and Y (issue #294): a slide without `MPP` is uncalibrated, it is never inferred from the magnification (`AppMag`), and an `MPP` that is not a positive finite number, or is given twice with different values, gives no size and is named by `invalid_physical_calibration`. OME-Zarr (0.4 and 0.5): the `scale` of level 0's `coordinateTransformations`, times the multiscales entry's own `scale` when given, with each axis's `unit` (common spellings such as `µm`, `um`, `micron` and `s` given as UDUNITS-2 names, other length units as written); a time step is read only in a known time unit (`nanosecond`, `microsecond`, `millisecond`, `second`, `minute`, `hour`, any case, or the symbols `ns`, `µs`/`us`, `ms`, `s`/`sec`, `min`, `h`): in any other unit, a valid OME-NGFF unit such as `day` or `picosecond` included, it is None and its unit as written is in `unsupported_units` with the axis `T`, as for TIFF (#555, owner decision of 13 December 2026), never read as seconds or kept in that unit. Length units are the microscopy units of MorphoBricks decision D-a2 (§16): `pm`, `Å`/`angstrom`, `nm`, `µm` (`um`, `micron(s)`, `micrometer(s)`, `micrometre(s)`), `mm`, `cm`, `m`, and the names of each in US and British spelling (`nanometre`, ...); ImageJ's escaped micro sign (`\u00B5m`) is recognised. A size in any other unit (`inch`, `decimeter`, ...) is not converted to micrometres, so it cannot be compared: that axis is uncalibrated, and the unit as written is kept in `PhysicalSizes.unsupported_units` (axis letter and unit, information only, not part of equality) so that the folder check names it (`unsupported_pixel_size_unit`, §11). A plain TIFF's resolution tags (no OME or ImageJ metadata, for example 300 dpi with the unit inch) are never a pixel size (decision D-c): such an image has no calibration. Nothing is guessed: what the metadata does not give is None. Nothing is dropped silently either (issue #94): a calibration given but malformed (`coordinateTransformations` that are not a list, a transformation of a type other than `scale`, `translation` and `identity`, more than one scale, a scale in a separate file (`path`) or not one number per axis) gives no sizes, and a scale value of X, Y, Z or T that is not a positive finite number gives none on that axis; each is recorded with what is wrong (`PhysicalSizes.invalid`, `ngff_scale.read_scale`) and named by the warning `invalid_physical_calibration` (§11). The same holds for a size that is not a positive finite length in micrometres once converted (issue #93: `1e308 m` overflows to infinity, `1e-320 pm` underflows to zero; also an OME-Zarr level-0 scale times the image's scale that does so), from any TIFF or OME-Zarr metadata: the size is None, never `inf`, and `PhysicalSizes.invalid` gives the axis and the value; an OME-Zarr scale without a unit is kept with the unit None (in `PhysicalSizes`, with `""` in `unsupported_units`; the run records it as unknown, and `unsupported_pixel_size_unit` names it), except on the axes a multiscales entry's `metadata` lists as `unknown_scale` (the placeholder scale of an unknown size in this brick's OME-Zarr copies, `convert --store ome-zarr`, §17), whose sizes are None. |
| Depth slices | A Z-stack (an image with more than one depth slice) is described, calibrated and checked as it is. **A run needs an explicit choice, with no default** (Spec ADR 0010 VZ32): keep the 3-D stacks as **volumes** (the notebook's Axes step, `run --keep-z-stacks`, `RunMode(keep_z_stacks=True)`), or make recorded 2-D projected copies (`convert --project max\|mean\|sum`, §17) and run on the copies. The choice to keep is recorded (`z_handling` `"kept"`, §9) and a later run in the same folder takes it over; `--no-keep-z-stacks` withdraws it. Without a choice, `check` and `run` stop with the **error** `z_stacks_not_chosen` before any pixel is read, naming every such image with its number of slices: from the Z axis its header names (`metadata.check_metadata`) and again under each image's confirmed roles (`review_axes`, which supersedes it; `size_checks.z_stack_issues`; a plain stack confirmed with a Z role counts, and an image the mapping does not fit is measured by its header). An image whose header names Z but whose roles are confirmed otherwise (an ImageJ stack of time points that tifffile reads as Z, confirmed `T`) is the axis error `axes_contradict_header` instead, never read. Every plane of a volume is decoded once in the run (§5); the file itself is read more often when its content is checked (`verify_content`); no histogram, normalization or QC metric of it is computed. A Z axis of one slice, and an image without one, are planes; nothing is squeezed, projected or guessed when an image is read. Time-lapses (T > 1) are accepted; their masks need the same T (§15). |
| Plane counts | Images may have different numbers of time points or planes along an unassigned dimension; this is a warning (§11). |
| Channel counts | Spec ADR 0003 (owner decision of 11 November 2026): imaging units may have different channels. Each unit lists its channels by canonical ID in the published description (experiment-v1 §4.4: entry *i* is C*i*); the same ID is the same stain; an image's channel count must match its unit (`R_CHANNEL_COUNT_MISMATCH`). Inside one unit (a leaf folder) every image has the same number of channels: along the C axis, 1 without one (also when a missing C axis is confirmed as length 1). A different number there is the error `different_channel_counts` naming the folder, found from the headers before any pixel is read: in the folder check (the `C` dimension, or the RGB samples `S` when there is no `C`), and again with the confirmed axis roles, which decide (§11); a run names it `R_UNIT_NOT_HOMOGENEOUS`. Images of different folders are never compared. Units of different image types (RGB beside channel units, Spec `v29`) stay refused with `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`. |

## 3. Pixel types

Defined by the [normalization brick's contract][normalization contract] §1.2.1: integers
int8–uint64 and float32/float64, everything else rejected, with their default and allowed bin
counts. This brick adds: one dtype per experiment (`mixed_dtypes` error), and all planes of an
experiment use the same bin count. In a run the pixel type is compared among the units that
declare the same `image_type` (`mixed_dtypes`), and the notebook's folder check compares images
inside each unit; units of different image types (RGB and fluorescence) are refused as
`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` (different channel lists are allowed, mixed image types are
not), not as `mixed_dtypes`. It is decided from the description alone, after preflight has read
and bound every header but before any header check and before any pixel read, and is then the
run's only issue, error or warning (issues #321, #334): no header check runs after it, and
nothing preflight found is reported beside it (discovery such as `unreadable_tiff`, the masks
such as `masks_folder_not_found`, the exclusions such as the warning `excluded_path_not_found`,
the conversion record, the lab-tool links' repeat codes). Only what stops a run before it holds
the output folder (no published description, an output folder inside the experiment or the
masks, a locked output folder) comes first. In a run, the per-type and per-unit checks and the
Spec's `R_*` codes take the place of an experiment-wide `mixed_dtypes` and
`inconsistent_dimensions` (the arrangement of dimensions is the axis review's,
`inconsistent_mapping`).

## 4. Histogram semantics

Defined by the [normalization brick's contract][normalization contract] §1.2.2 and §1.4:
each plane is binned over its own exact range by default; integer bins have whole-number
limits, float bins equal widths; every pixel is within half a bin of its representative; a
plane read in blocks gives exactly the row of the whole plane.

The histogram range and its check (normalization contract §1.4):

| Rule | Detail |
|---|---|
| Range | `HistogramSettings.histogram_range` of the normalization brick: `minmax` (default, each plane's minimum to maximum) or `robust` (bins between the plane's `robust_quantiles`, default 0.01 % and 99.99 %, the pixels outside counted as underflow and overflow). It applies to histograms that are not exact (float planes, and integer planes with more values than bins); exact 8- and 16-bit histograms are the same either way. One setting per run, recorded in the manifest (`settings.histogram`, §9); changing it, or any other `HistogramSettings` value, recomputes every row. |
| Range check | Every plane is binned with the brick's `histogram_with_range_check`, which returns the histogram and its `RangeCheck` in the same passes over the pixels (whole or in blocks, with the same result). The memory estimate of a plane includes the check: the measured peak per pixel of its arrays by pixel type (`plane_binning.HISTOGRAM_BYTES`; 10 bytes for `uint8`, 12 for `uint16`, 42 for 32-bit types) and the tables of `estimate_histogram_memory`. |
| Warning | `narrow_histogram_range`, one per channel, from the brick's `range_check_issues`: in the named planes the central range (1st to 99.8th percentile) covers fewer than `min_central_bins` (100) bins. With the default range it says how many bins the robust range would give and suggests computing the statistics again with it. Only this brick reports it. The narrow planes are recorded in the manifest (`narrow_histogram_ranges`, §9), so a later run that keeps their rows reports them again without reading the images. |
| Run and command line | `run_experiment(..., histogram_settings=...)`; `run --histogram-range minmax|robust` and `--robust-quantiles LOW HIGH`. The notebook offers the range in step 3's **Settings** (the recommended settings use `minmax`). |

## 5. Histogram table (`plane_histograms.parquet`, schema version 6)

**Schema version 6 ([Spec ADR 0008](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/main/docs/adr/0008-plane-histograms-v6.md)).**
The table is `plane_histograms.parquet`, written and read by the normalization brick: defined by
the [normalization brick's contract][normalization contract] §6.2 (columns) and §6.1 (shared and
per-channel columns). This brick writes it with that brick's writer next to `run_manifest.json`
(§9), with plane coordinates and labels as in §1–§2: one Parquet table, one row per XYC plane (an
image at one Z and T position), `plane_id` = `<source_relative_path>::z=…,t=…` (normalization's
`records.make_plane_id`), rows sorted by path, then `z`, then `t`.

**Channels (Spec ADR 0003 HV1–HV3).** The presence column `channels` (the plane's canonical
channel IDs in its unit's source order, `;`-separated) follows the plane columns; then the
per-channel columns of **every channel ID the description declares**, sorted, named
`<Category>_<Feature>_<ID>` (`Intensity_MinIntensity_DNA`, `Histogram_Bins_DNA`): each channel's
extrema, valid pixel count and binning range, its non-zero bins and their counts in two list
columns (`Histogram_Bins_<ID>`, `Histogram_Counts_<ID>`), and its underflow and overflow as centred
moments (`Histogram_{Underflow,Overflow}{Count,Mean,Std}_<ID>`; `0`, `0.0`, `0.0` with the
default min-max range, §4). A channel absent from a plane's unit has all 13 of its columns null,
never a zero or empty histogram. Written with `write_plane_histograms(records, path,
channel_ids=...)` (each image's staged rows with its own IDs).

Its **identity is its content digest** (normalization's `content_sha256`, PQ6), recorded in the
manifest as `histogram_table_content_sha256` beside the file's SHA-256,
`histogram_table_sha256` (§9); serial, parallel and resumed runs in one environment write the
same bytes, and other `pyarrow` versions the same content digest. A run folder of version 5
(`plane_histograms.csv`) is refused by `RunInputs.open` (`RUN_FOLDER_VERSION`, with the fix), and
the next run recomputes every row, writes `plane_histograms.parquet` and removes the old table.
There is no converter (PQ7).

**A damaged image is left out, and the run goes on** (owner decision of 25 December 2026). A failed channel measurement fails its
whole image (HV3): none of its rows is in the table, never a part of them. The image is named in the
warning `damaged_images_left_out`, on the report page and in the manifest's `damaged_images`, and
`run` exits with status 3. So is an image whose header cannot be read.
An OME-Zarr folder without a metadata file it needs is a copy that stopped, so it is damaged too. `image_at_fault` (§21) says
whose fault it is. These still stop the run: too little memory, a disk or permission error or a
missing package (`unreadable_tiff`, `unreadable_ome_zarr`, `unreadable_planes`), an image that
changed after the run first read it (`source_changed_during_run`, checked for the damaged ones too,
just before the results are published), and an experiment in which no image can be read. A
conversion leaves out nothing: it reports each damaged image as an error.

When `unreadable_planes` stops the run, no table of this run is published. Its message names
each failed plane, as the reason of a damaged image does: `<image>, plane t=<T>, z=<Z>, c=<C> (channel <ID>): <cause>`, an axis the
image does not have left out, the channel ID from the description, `;`-separated, by image in
sorted order and then in the order the planes are read; once a channel fails the image's
remaining planes are still measured so that every failed one is named, and none of its rows is
staged. A TIFF strip or tile that decodes to fewer pixels than its place in the page is such a
failure, with every version of `tifffile` (#723; from 2026.11.12 it fills them with zeros), and
so is a page whose header does not list all its strips or tiles, unless its pixels are stored in
one run. Each page of an uncompressed stack is read where its own header places its strips,
whatever the first page's layout; a strip that is not stored (offset 0) is zeros (#728). An
image page that stores no pixels at all is therefore a plane of zeros, without a warning: TIFF
allows it (GDAL writes such files). A mask page that stores none is refused on every route
(`ValueError`, in a window `PlaneReadError`): it would read as a mask without objects (#731). A
mask page with only some strips or tiles left out is read, with background there. A page in
another file of an image stored over several files whose header gives another size or pixel
type than the first page's (in windows and blocks also another codec or tiling) is refused
(`PlaneReadError`), and so is a file whose pages have 0 rows or columns while its OME or
`tifffile` metadata gives the image a size (#731). Refused
too: a stack whose header places only its first plane, in separate strips, and an uncompressed
page whose rows per strip hide some of the strips it lists. One exception: missing rows of a
black-and-white image or mask with CCITT (fax) compression are read as zeros, with every version
of `tifffile`, because its decoder does not say how many rows it found. An image that cannot be
read plane by plane at all (or, with content verification, hashed) is named with its cause alone
(`<image>: <cause>`). The message names at most 20 failed planes per image, in that order,
followed by `and <N> more in <image>` and "The run report lists every failed plane." (owner
decision of 17 November 2026), and says once per image what to do about pages missing from its
file; the run report lists every one under `unreadable_planes` (image: every failed plane, the same
for any number of workers). The issue's
`paths` are the images.

**Volumes (Z-stacks the user chose to keep, §2).** A volume has no rows: instead, every plane `(t, z, c)` of it is read
once in every run (the read check, `volume_check.check_volume`), never kept from an earlier run.
A plane that cannot be read fails its volume, as above, its failure written
`<image>: <code>: <message>` with one of three codes: `volume_plane_unreadable` (a plane that
cannot be decoded, named by `t`, `z` and channel), `volume_planes_incomplete` (a plane read twice,
not in the image or never read: the check needs every plane exactly once) and
`volume_check_memory` (a plane that cannot be read within the memory limit even in blocks: the
check is never skipped). An axis with one plane and no role is
read at its only plane, as in a plane image; a longer axis without a role is refused before any
read. The check and its orientation pictures are staged in
`.staging/volumes/`, bound to the image's fingerprint (with an OME-Zarr store's file inventory),
the check's version, the run's memory limit (only when the pictures did not fit it) and the
fingerprints of the masks the picture's plane choice read; an
interrupted run resumes a staged volume only while all of these are unchanged and every picture
has its recorded SHA-256. A run whose every image is a volume writes no histogram or image QC
table (`statistics_artifacts` `not_computed`, ADR 0010 VC1) and removes an earlier run's
(`replaced`: "removed: every image of this run is a volume").

| Rule | Detail |
|---|---|
| Reading | The channels of a plane are read and binned one at a time; only one channel's pixels are in memory, next to the finished histograms of the plane's other channels. The memory estimate of a plane includes those histograms (five arrays per bin and channel), and one decision, whole or in blocks, covers every channel of every plane of an image. |
| Histograms | Each channel's histogram, whole or in blocks, equals the independently computed reference histograms (science goldens, `tests/test_histogram_goldens.py`). |
| Earlier versions | A table of any other schema version is never read or converted: its run is refused (§9, `RUN_FOLDER_VERSION`) and the next run recomputes every row. |

This brick fills `position_id` in every row with the image's position identifier (§1;
cross-brick decision D02: one file is exactly one position here).

## 6. Group statistics

Defined by the [normalization brick's contract][normalization contract] §1.2.3: groups
pool their planes' (representative, count) pairs and never average per-plane statistics.

This brick's optional group statistics (`group_summaries`, the notebook's *Compare groups*) pool
**one channel at a time** (issue #104): one summary per group and channel, with
`xyc_plane_count` (XYC planes) and `channel_histogram_count` (histograms pooled) reported
apart. Channels are pooled together only when asked (`pool_channels=True`), and the
summary then says so (`channel` None, shown as `all channels (pooled)`). Channels are matched
by canonical ID. A channel that only some planes of a group have is refused
(`ChannelScopeIncompleteError`, Spec `A_SCOPE_INCOMPLETE`, naming each group and channel with
"present in k of n planes"), unless the caller explicitly asks to summarise only the planes that
have it (`partial_channels="planes_with_channel"`), which each summary records
(`planes_without_channel`). They are shown in the notebook and, per biological repeat, on the
report page (`report.html`, §9.5), which leaves them out, saying so, when a channel is only partly
present; no data table is written, so no file schema depends on them.

## 7. Normalization parameters

Defined by the [normalization brick's contract][normalization contract] §1.2.4: every
method is an offset and a scale, `(pixels − offset) / scale`.

## 8. Validation severities

| Severity | Situations | Effect |
|---|---|---|
| Error | Experiment design not confirmed (`design_not_confirmed`) or a repeat group holding two folders of one condition (`repeat_group_conflict`) in the design the run derives from its description (§12); image type RGB for images that are not three channels of an integer type (`rgb_not_possible`, §13); mixed dtypes; images with different numbers of channels (`different_channel_counts`, §2) or different channel names at the same channel number (`channel_names_differ`, §2); unreadable TIFF (header or pixel data) or OME-Zarr folder in a leaf folder that is not excluded, when no image can be read or the computer is the cause (§5); OME-Zarr images without the `zarr` extra; OME-Zarr images whose declared axes do not fit the experiment's roles or that the confirmed roles contradict (`ome_zarr_axes_mismatch`, §2); OME-Zarr images that do not name their axes, and every OME-NGFF 0.1 or 0.2 store (`unreadable_ome_zarr`, §2); every image excluded; more than one image series in a file; unsupported sample format or axis; an image with more than one depth slice for which no choice was made (`z_stacks_not_chosen`, §2); missing/duplicate X or Y, duplicate roles, unassigned non-singleton axis, inconsistent mapping; an image whose confirmed roles swap Y and X, contradict its header or put X before Y (`axes_yx_swapped`, `axes_contradict_header`, `axes_x_before_y`, §2); a plain stack not confirmed for its current fingerprint (`plain_stack_not_confirmed`, §2); a plane whose pixels cannot be read (`unreadable_planes`, §5); plane that cannot be read within the memory limit, not even in blocks (for example a plane stored compressed in one piece); a plane over the memory limit stored with a TIFF compression whose decoding memory is not measured, which is never read in blocks (`compression_not_bounded`, §9.1 *Codecs*, #356); folder named `single` in another case, or beside other folders (§1); folders of one level differing only in case, anywhere in the experiment (`case_conflict`); folder or image names with outer whitespace or reading as a missing value (`invalid_name`, §1); images in one leaf folder with the same position identifier (§1); links that loop or reach one file twice (`link_loop`, `linked_twice`, §1); a store folder that cannot be listed (`store_unreadable`, §1); folder below the technical-repeat level; images in a folder that also holds subfolders (`tiff_outside_leaf`, §1); output folder inside the experiment or inside the masks folder (`output_inside_masks`, §15); experiment or named-axis copies inside the masks folder (`experiment_inside_masks`, `copies_inside_masks`, §15); images named as masks of other images (`image_named_as_mask`, §1); no usable planes; no axis roles given or recorded (`axes_not_confirmed`, §9.2); another run holding the output folder's lock (`output_locked`, §9.2); a copy tree whose conversion record cannot be read (`conversion_record_unreadable`, §17), or whose copies changed, went missing or were added since the conversion (`copy_changed_after_conversion`, §17: the bricks would refuse the run); an image that changed or went missing while the run checked or read it (`source_changed_during_run`, §9.4; no scientific outputs are published and sources are untouched; the discovery report is written); a mask that changed while its header was read (`mask_changed_during_check`) or after it, before the run's commit (`mask_changed_during_run`, §9.4, issue #160; the same); a `calibration.csv` that cannot be read (`calibration_unreadable`) or that states sizes for a target that is neither a folder nor an image of the experiment (`calibration_target_not_found`, §9.3); no experiment folder given or recorded (`experiment_not_recorded`, §9.2); when masks are given, a masks folder missing or inside the experiment, a masks folder or a folder below it that cannot be listed (`masks_folder_unreadable`), mask names differing only in case, two masks of one type for an image, a mask whose name could belong to two images or types, or a mask that is unreadable, has axes other than Y, X and named or stated Z/T (`mask_not_2d`), has stated axes that do not fit it or contradict the axes its metadata names (`invalid_mask_axes`, `mask_axes_contradict_header`), is stated `YX` (`shared_mask_not_supported`, §15), is stored with X before Y (its header's or its stated axes; refused by `check` and `run` too, never recorded with empty axes) or with its image's Y and X sizes swapped (`mask_layout`; never transposed), is of another size than its image (in `run`, its image's Y and X under the confirmed roles; not reported for an image with an axis error), is not of integers or booleans, has other depth slices or time points than the image's other masks or, in `run`, than the image (§15) | Processing is blocked |
| Warning | Images whose metadata does not name their axes, read with the confirmed roles (`axes_not_named`, §2); Aperio SVS slides read by their baseline image only (`svs_baseline_only`, §2); links that leave the experiment or masks folder (`link_outside_folder`, §1); damaged images left out of the run (`damaged_images_left_out`, §5); images or masks that have other names (hard links, `hard_linked_file`, §1); in a tree of named-axis copies, sources changed or gone since the conversion (`conversion_source_changed`, §17); folders named like a masks folder holding images named as masks (`mask_folder_in_experiment`, §1); intensity checks of the written table (`image_unlike_others`, `repeat_intensity_shift`, `saturated_image`, `no_intensity_spread`, `channel_without_finite_pixels`, §14), reported apart from the run's issues; channels of a unit that do not look like the same channels of the other units (`channel_unlike_others`, `possible_channel_swap`, `ambiguous_channel_swap`, §14.1), reported the same way; files that are not images; empty folders; images excluded by the user, or excluded paths that match no image; non-finite pixels; different image widths or heights; different numbers of depth slices, time points or other planes; physical pixel sizes that differ or are known for only some images; a calibration in the metadata that cannot be used (`invalid_physical_calibration`, §2); a pixel size in an unsupported unit or without a unit (`unsupported_pixel_size_unit`, §2); a stated pixel size that differs from the header (`calibration_differs_from_header`, §9.3; the stated size is used); unbalanced numbers of images; biological repeats missing from some conditions (§11); a declared channel that only some units of a biological repeat list (`partial_channel_coverage`, §9) or that some biological repeats do not have at all (`channel_missing_from_repeats`, §9); planes without finite pixels while others remain; channels whose central intensity range covers too few histogram bins (`narrow_histogram_range`, §4); planes over the memory limit that are read in blocks; images without a mask of a type other images have, masks matching no image, masks of excluded images, files outside the mask-type folders (§15) | Processing continues; the item is reported |

The refusal of §0 (`A_DESCRIPTION_REQUIRED`), the Spec's `R_*` codes and §9's `lab_links_*`
codes are errors too: processing is blocked.

Every message states what happened in plain language, lists the affected paths, and suggests an
action. Technical details go to the diagnostic log. The command line's log (`--log FILE`, issue
#99) is checked before it is opened, and opened only after the other arguments: it is refused
inside the experiment or masks folder (given, or recorded by the earlier run in the output
folder), inside `convert`'s folder of copies, as a folder or in a folder that does not exist,
and as or inside a file or folder the brick writes or keeps in the output folder
(`plane_histograms.parquet`, an earlier run's `plane_histograms.csv`, `run_manifest.json`,
`image_qc.csv`, the report files,
`run_execution.json`, `check_headers.json`, `experiment_design.csv`, `calibration.csv`,
`mask_relationships.json`, `mask_representation.json`, `ignored_masks.toml`, `folder_order.toml`, the description
`morphobricks.toml`, `morphobricks.draft.json`, `morphobricks.records.jsonl`,
`morphobricks_entry.json`, the lock, `.morphobricks-conversion.json`, the publication and
staging folders `.publish` and `.staging` (§9.4), the mask step's records `.mask_scan` (§15.1), the one registry `log_target.PROTECTED_OUTPUTS`, issue #536), or with a name that
begins `morphobricks.draft.unused-` or `projected_` and a projection method (`projected_max`,
`projected_mean`, `projected_sum`: `log_target.PROTECTED_PREFIXES`, the unused drafts and the
notebook's folders of projected copies, `projected_mean_z2-5`, ...). For
`convert`, the output folder and masks folder are the ones the conversion resolves
(`cli_convert.originals_scope`: `--output` or the default output folder of the originals, and
`--masks` or the masks folder recorded there, with the experiment and masks folders recorded
by the run in it; issue #537). Paths are compared resolved and, for the folders that
exist, by device and inode (another spelling of a folder on a file system that ignores case);
a name in the output folder is also compared as written, so a protected name that is itself a
link out of the output folder (directly or through other links) is refused as that name;
output names ignore case. Any other name in the output folder is allowed. When the output folder holds a `run_manifest.json`
that cannot be read (corrupt, another version, a folder), the experiment and masks folders it
recorded are not known: only a log directly in the output folder is allowed then (no
experiment or masks folder can be the output folder itself, §15).

**Write-target rule for other bricks (owner, 3 November 2026).** That rule is public as
`write_target_refusal(path, *, protected_folders, protected_files={}, output=None,
output_names=())` (`morphobricks_preprocessing.write_target`, exported by the package), so
another brick that writes a file its user names (MorphoFeature's `--to-segment`) applies
preprocessing's rule rather than a copy of it. It returns None when `path` may be written,
else the reason as a clause for the caller's own message (`"it is inside the masks folder
(/data/masks)"`; `--log` words it as above). It refuses, in this
order, and the first refusal is returned: a path that is one of `protected_files` (by
resolved path, or `os.path.samefile`: "it is the {name} ({file})"); a path inside, or equal
to, one of `protected_folders` (by resolved path, and for a folder that exists by device
and inode of each existing folder above the path: "it is inside the {name} ({folder})");
the folder `output` itself or a path that is, or is inside, one of its `output_names`
(ignoring case, resolved and as written, so a protected name that is a link out of `output`
is refused too: "it would write over the run's {name}"); an existing folder ("it is a
folder"); and a path whose folder does not exist ("its folder {folder} does not exist").
Mapping keys name what is protected; None values are left out. An existing file with another
name (a hard link) is not refused, unless it is one of `protected_files`. It only reads the
file system (`stat`) and writes nothing; the caller writes right after, so what changes in
between is not seen: a file created at the path, the path or a folder above it replaced by a link into a protected folder, or a protected folder created. A single string
as `output_names` is refused (`TypeError`), not compared letter by letter.

In notebook step 1, message details start collapsed with orange warning and red error
counts visible outside the dropdown. Collapsing details does not change severity or
whether processing is blocked. The consistency issues of §11 are shown in their own
**Dataset consistency** panel, next to the balance table, and not repeated under the
other messages.

## 9. Run manifest (`run_manifest.json`, manifest version 8)

UTF-8 JSON next to `plane_histograms.parquet`, written only when the run succeeded. Its
replacement is the commit of the run's outputs: they are one **generation**, published
crash-consistently (§9.4), and the manifest names the table and the design by their SHA-256.

**File permissions.** Every file the brick writes in the output folder (the table, the
manifest, the design, `image_qc.csv`, the report files, `run_execution.json`, `calibration.csv`
and `mask_relationships.json`) gets the permissions a plain `open()` would give it: a new file
`0666` without the process's umask (`0644` with the usual umask `022`), so colleagues can
read the results in a shared folder; a file that already exists keeps its own mode, as the
user set it. On Windows file modes do not apply.

Only one run writes to a given output folder at a time, enforced by a lock (§9.2). The
publication protocol (§9.4) does not change any file's schema or statistical
interpretation.

| Key | Meaning |
|---|---|
| `manifest_version`, `schema_version` | Manifest format (`"8"`) and histogram table format (`"6"`), written as JSON **strings**, not numbers. Version 8 is the only version written and read. Every manifest carries `experiment_description`, and every file entry (and each `masks` entry) holds a `content_sha256` exactly when `settings.verify_content` is true; the reader and the writer refuse a manifest that does not. Any other version is refused, never converted: `read_manifest` raises `ManifestVersionError` (a `ManifestFormatError` whose text is the `RUN_FOLDER_VERSION` message of §21.1 for the case: a newer run, or another one) and `RunInputs.open` refuses the run folder with `RUN_FOLDER_VERSION`; the next run in that output folder reads every image again and replaces it. A manifest whose `schema_version` is not the current one makes the next run recompute every row. |
| `written_at` | UTC time of writing, ISO 8601. `written_at` is the only field excluded from byte identity (owner decision of 16 November 2026): two runs of the same inputs and settings write byte-identical outputs except for this value (and the manifest SHA-256 the report names, which follows from it), whatever their number of workers; the tests compare the manifest's raw bytes under a fixed clock, never with the field deleted. A rerun whose manifest would differ from the earlier one only in `written_at` keeps the earlier time, so the manifest's bytes and SHA-256, which later bricks pin, stay the same; the report still records the rerun. |
| `experiment_root` | Absolute path of the experiment folder, for information. |
| `dtype` | Pixel type of the experiment. |
| `settings` | `bin_count`, `memory_limit` (bytes), `missing_as_singleton`, `exclude` (sorted relative paths), `histogram` (`HistogramSettings.to_dict()` of the normalization brick: `library_version`, `histogram_range`, `robust_quantiles`, `min_central_bins`, §4; required), `verify_content` (JSON boolean, below: `true` when the run verified content, `false` when it opted out, so that an opt-out is on record (#159); required). No `settings` key and no `files[]` key the writer always writes is defaulted when absent: such a manifest is refused, naming the key. |
| `axis_mapping` | `axes` (file axis labels) and `roles` (`X`, `Y`, `Z`, `C`, `T` or null per axis). |
| `labels` | One entry per leaf folder: `folder` (relative path, `.` for the root) and its three labels. |
| `files` | One entry per analysed file, sorted by path: `relative_path`, `size` (bytes), `mtime_ns`, the three labels, `axes`, `singleton_roles`, `shape` (the sizes the image was read with, one positive integer per letter of `axes`), `z_count`, `t_count` and `c_count` (the sizes of its confirmed `Z`, `T` and `C` roles, 1 for an absent role), `image_kind` (`"plane"`, or `"volume"` when `z_count` is over 1), `plane_statistics` (`"computed"`, or `"not_computed_volume"`), `plane_count` (its XYC planes, `t_count` × `z_count`) and `statistics_rows` (its rows in the histogram table: `t_count`, or 0 for a volume) (Spec ADR 0010 VC2, VC3: required for every image, plane images included, each checked against `shape` and `roles` when written and when read; the table must hold exactly one row per time point, at z = 0, of each plane image), `channel_names` (list, null for unnamed channels; empty if none in metadata), `significant_bits` (null if not in metadata), `read_in_blocks` (true when the image's planes are over the memory limit and are read in blocks; the histogram rows and, for a pixel type of at most 16 bits, the image QC rows are the same either way, §19; with it a changed memory limit recomputes the image QC rows; required), `position_id` (the image's position identifier, §1: its name without the extension, never edited; required: an entry without it, with null, or with another value than `position_id(relative_path)` is refused naming the entry, by the reader and the writer), `channel_names_trimmed` (true when leading or trailing whitespace was removed from the image's channel names as they were read, §2; `channel_names` holds the trimmed names; required), `raw_channel_names` (the header's channel names as read, untrimmed; written only when not empty; optional), `channel_ids` (the image's canonical channel IDs in source order, its unit's confirmed list; required; part of the row key, so rows recorded under other IDs are recomputed), `roles` (the role of each of the file's `axes`, `X`, `Y`, `Z`, `C`, `T` or null, from the file's own mapping: an OME-Zarr image in another order than `axis_mapping` has its own roles, so later bricks read these rather than rebuild them from `axis_mapping`; required). For an OME-Zarr image, `size` is the total size of its files, `mtime_ns` the time of its newest file, and `inventory_sha256` (issue #86; only for OME-Zarr images) the SHA-256 of its inventory: one line per file (its path relative to the image with `/`, a NUL, its size, a NUL, its `mtime_ns`, a newline), sorted by path, its root `labels` group left out; links to folders inside the image are followed, as the reader follows them, and links that reach one folder twice are refused. Adding, removing, renaming, resizing or touching any chunk or metadata file changes it; an OME-Zarr image entry without it counts as changed (recomputed; `RunInputs` refuses it). Like a TIFF file's size and time it is metadata only: a file rewritten with the same size and its time set back is not seen, only hashing the content would. `roles` is required, with `axes_from` (required): `header` when the metadata names every axis and the roles agree, `confirmed` for a plain stack whose roles the user confirmed (§2); and `pixel_sizes`, one entry per role `X`, `Y`, `Z`, `T` with `value`, `unit` (OME-NGFF name) and `source`: `header` (the image's metadata) or `stated` (`calibration.csv`, §9.3) with a value (a positive finite number with a unit), or `pixels` (stated as deliberately uncalibrated) with `value` and `unit` null; `unknown` with `value` and `unit` null for an axis nothing gives a size, or that the image does not have (never guessed); and the derived `reason`: `W_AXIS_UNCALIBRATED` for an `X` or `Y` (and the `Z` of a volume) whose source is `unknown` or `pixels`, else null (Spec ADR 0010 VC4). Any other combination is refused, also a unit of the wrong kind (a `Z` in seconds), a null source and a missing or extra key. The conversion and projection records (§16) keep their own form: a null source, no `reason`. The reader refuses an entry without `roles`, `axes_from` or `pixel_sizes`, and the writer refuses to write one (never defaulted). `content_sha256` (only in a `verify_content` run): the SHA-256 of the image's bytes, or for an OME-Zarr image of one line per file (its path relative to the image with `/`, a NUL, the file's SHA-256, a newline) over the files its inventory covers, in path order (`source_content.source_content_sha256`). |
| `histogram_table_sha256` | SHA-256 of the bytes of the table written with this manifest (`plane_histograms.parquet`): **integrity**, compared by `RunInputs`, reuse and publication. |
| `histogram_table_content_sha256` | The table's content digest (Spec ADR 0008 PQ6): **identity**, the same whatever `pyarrow` version or platform wrote the bytes; what consumers record as provenance (ADR 0007's `run_folder` entry, the scaling fit's record). `RunInputs` reads the table through normalization's checks and refuses one whose content digest differs. Always written: both digests and `image_qc` are null exactly when every image is a volume (`statistics_artifacts`). A manifest missing either digest, or holding `csv_sha256` (version 5's key, no alias), is refused (ADR 0002 AR11 (7)). |
| `experiment_design_sha256` | SHA-256 of the `experiment_design.csv` the run derived from its description and wrote with the table (§12), so later bricks can check that the design they read is the one the run wrote. |
| `masks` | The masks paired with the images (§15), when the run was given a masks folder or its OME-Zarr images have label images (always used): `folder` (absolute path of the masks folder, null when only OME-Zarr label images were used), `types` (sorted mask-type names) and `files` (one entry per image and mask type, sorted by image then type: `image`, `type`, `path`, `source` `folder` or `ome-zarr`, `axes` and `shape`: the mask's axes and lengths without its length-1 axes other than Y and X, `YX` for a 2D mask (`[1, 512]` for a mask one pixel high), with `Z` and/or `T` for a mask with depth slices or time points, e.g. `TYX` and `[50, 512, 512]`; §15). Absent when the run had no masks. Optional key: the table does not depend on the masks. `axes`, `shape`, `roles` and `axes_from` are always written; `RunInputs.open` refuses a mask entry without `axes` or `roles`. A later brick reads `axes` before using a mask and never applies a 2D mask to several planes. `axes` are the mask's axes as stored (its header's letters: `IYX` for a plain stack), and each mask entry also has `size` and `mtime_ns` (its fingerprint, the size and modification time `source_signature` gives: the mask file, or the label image's folder; and `inventory_sha256` for an OME-Zarr label image), `roles` (one per axis of `axes`, what each is read as: `TYX` for that plain stack stated `--mask-axes Cells=TYX`), `axes_from` (`header`, or `stated` when the axes were stated for its mask type), and `content_sha256` exactly when `settings.verify_content` is true (issue #609: the SHA-256 the run took of the mask, as of an image; not repeated in `experiment_description.masks`). When the open verifies content, `RunInputs.open` hashes the masks whose fingerprint differs and gives the reason `touched` or `content` as for images (`fingerprint` for a mask that is gone); then it hashes every mask whose content the run recorded, and refuses one rewritten with its size and time kept (`content`; owner, 24 December 2026). A mask is read as stored, never reordered. |
| `image_type` | `fluorescence` or `rgb`, the image type the user confirmed (§13); null when the run was given none. Always written; read as null when absent. Changing it recomputes nothing. |
| `channels_from_rgb_samples` | `true` when the C role is the RGB samples axis of images stored as RGB colour (§13), `false` otherwise; null when not decided. Always written; read as null when absent. |
| `intensity_checks` | The limits of the intensity checks run on the table (§14): `IntensityCheckSettings.to_dict()` of the normalization brick (`library_version`, `outlier_limit`, `saturation_limit`, `min_images`, `repeat_fold_limit`); always written. Changing the limits recomputes nothing. |
| `channel_identity` | The limits of the channel-identity check run on the table (§14.1): `ChannelIdentitySettings.to_dict()` (`outlier_limit`, `min_reference`, `mad_floor`, `min_log_difference`, `swap_limit`, `swap_ratio`, `partner_ratio`, `pair_tolerance`, all required); always written. Changing the limits recomputes nothing. |
| `narrow_histogram_ranges` | The channel planes whose range check found the central range too narrow (§4), sorted by plane and channel: `relative_path`, `plane_id`, `channel` and the fields of the normalization brick's `RangeCheck` (`histogram_range`, `central_percentiles`, `central_bins`, `robust_quantiles`, `robust_limits`, `outside_robust_count`, `robust_central_bins`, `min_central_bins`). Empty when there are none. Always written; read as empty when absent. |
| `conversion_record_sha256` | SHA-256 of the conversion record (`.morphobricks-conversion.json`) in the experiment root when the experiment is a tree of named-axis copies (§17); null otherwise. `RunInputs` checks it: a record changed or gone since the run is refused, as for `calibration_sha256`. A changed record changes no row (the copies are checked by their fingerprints like any image). |
| `calibration_sha256` | SHA-256 of the output folder's `calibration.csv` as the run read it (§9.3); null when there was none. `RunInputs` checks it. |
| `ignored_masks` | Optional (key left out when nothing is skipped): `{"types": [sorted names], "file_sha256": "..."}`, the mask types and OME-Zarr label images the run skipped as the output folder's `ignored_masks.toml` lists them (`declare-masks --ignore`) and that file's SHA-256. Those types are left out of mask discovery (no header check, no record, no `R_MASK_TYPE_NOT_DECLARED`); `RunInputs.open` does not count their files as unrecorded and refuses a list changed, removed or added since the run (`RUN_FOLDER_STALE`). The manifest version is unchanged: a reader without this key refuses the skipped files as unrecorded. |
| `damaged_images` | Optional (key left out without any): one entry per image the run left out because it cannot be read, sorted by path: `{"relative_path": "...", "reason": "...", "size": ..., "mtime_ns": ...}`, with `inventory_sha256` for an OME-Zarr folder. The next run tries each again. While the file is unchanged the run folder opens (`unrecorded.py`); once it changes, it is an image the run did not record (`RUN_FOLDER_UNRECORDED`). A later brick must report these images as failed, never as fields without objects. |
| `experiment_description` | Always present (every run is described, §0; experiment-v1 §4.5a, §4.6, §9.3). An object: `sha256` (of the exact bytes the run read: provenance, never a cache key), `schema_version`, `section_digests` (`conditions`, `channels`, `repeats`, `masks`), `units` (one object per declared unit: its repeat, condition and technical repeat IDs and `image_type_header_verified`, false for a format whose header states no colour interpretation and for a unit whose header was overridden; only for a unit declared `rgb` with `rgb_header_override = true` whose TIFF header does not say RGB and whose images all have three interleaved samples (Spec experiment-v1 §4.4b, amendment RH1), `image_type_header_overridden` (true) and `header_photometric` (the header's photometric interpretation, for example `minisblack`; distinct ones joined by `, `); for every unit declared `rgb`, `rgb_header_override`: the declared key (`true` or `false`, absent in the file is `false`; owner answers of 14 November 2026: declared and effective are recorded separately); for a unit that declares it `true`, `rgb_header_override_images`: a list sorted by `image` (relative path) of objects `image`, `override` (`used`: it lifted a header that does not say RGB; `unused`: it did not) and `header_photometric` (that image's own header colour interpretation, kept as evidence; null for a format that states none), an `unused` item adding `unused_reason` (`header_already_rgb`: header-verified; `no_colour_interpretation`, for example OME-Zarr: not header-verified). Homogeneity (`R_UNIT_NOT_HOMOGENEOUS`) compares the effective image type, so images of an overridden unit that differ only in colour interpretation are one layout; `R_RGB_OVERRIDE_NOT_THREE_SAMPLES` is reported before it. These keys are additive (optional on read, checked when present); and, only for a unit that has such images, `images_without_header_channel_names`: a list sorted by `image` (relative path) of objects `image`, `header_names` (`none` when the header names no channel, `partial` when only some) and `channel_positions` (the zero-based C positions without a header name). Such an image passes the header checks, needs no evidence and the confirmed layout is used (§4.3); it is listed, not warned about, and the key is omitted for a unit whose images are all fully named; RGB units list nothing), `masks` (per declared mask ID: `source_type`, `representation`, `status`, `images_with_masks`, `images` and each file with its fingerprint and its own `status`) and `records` (the lines of `morphobricks.records.jsonl`, copied unchanged). A mask file is `checked` only when the mask step recorded it in `mask_representation.json` with the same fingerprint, representation and source type; otherwise `not yet checked`. Each unit record also lists its `channels` in source order; in a fast-mode description (Spec ADR 0006, `channel_layout`) every unit record adds `channels_from` (`experiment` or `unit`, as published) and a unit with `channels_from = "experiment"` adds `fast_layout_images`: one object per checked image, sorted by `path`, with `path`, `fov_key` (an object: `condition`, `biological_repeat`, `technical_repeat`, `position_id`), `header_verified` (true exactly when every channel's evidence is `header`) and `channels`, one object per index of the list: `c`, `channel`, `header_name` (as read, never normalised: `""` for a stated empty name, null when the format states none) and `evidence` (`header`, or `statement`: no name, accepted under the user's statement); additive keys, checked when present, and `channel_coverage` classifies every biological repeat for every declared channel ID: `status` `full` (every unit of the repeat lists it), `partial` (some do; also the warning `partial_channel_coverage`) or `unavailable` (none do; the warning `channel_missing_from_repeats` when another repeat has it), with `units_with`, `units` and the units `lacking` it (`condition/technical repeat` IDs). A run refuses units of different image types (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`); units with different channel lists are accepted. |
| `projection` | Only for a run on a tree of Z-projected copies (the key is left out otherwise; issue #176). An object with exactly `method` (`max`, `mean` or `sum`), `z_range` (`[start, stop]` requested for the experiment, or null for every slice), `conversion_record` (`{file, sha256}`: the record these facts come from, the same SHA-256 as `conversion_record_sha256`), `source_root`, `images` (one per analysed image, unique and sorted by path, which `read_manifest` checks: `relative_path`, `source_relative_path`, `source_content_sha256`, `source_z_size`, `z_range` (the slices used), `source_dtype`, `output_dtype`, `dtype_rule`, `rounding`, `significant_bits_dropped`), `masks_paired` (the masks paired with projected images, sorted) and `warnings` (`["masks_on_projected_images"]` exactly when `masks_paired` is not empty). |
| `lab_links` | Only for a run given lab-tool links (Spec experiment-v1 §9.3); the key is left out otherwise. An object with exactly the keys the user gave, recorded verbatim: `repository_url`, `commit` and `experiment_path` (each non-empty text with no outer whitespace, control character (Unicode `Cc`) or bidi control (U+061C, U+200E, U+200F, U+202A–U+202E, U+2066–U+2069; #416), other format characters such as ZWNJ and ZWJ kept; `commit` a full lowercase hexadecimal SHA of 40 or 64 characters) and, when given, `repeat_codes` (each lab-tool repeat code to a canonical biological repeat ID, written sorted by code). Input: `run --lab-links FILE` (a UTF-8 JSON object; any other key, a value of another type, an empty value or a key given twice in one object is refused before anything is read, `lab_links_invalid`), or `run_experiment(mode=RunMode(lab_links=LabLinks(...)))` (`read_lab_links`, `LabLinks`, `LabLinksError`). Nothing is trimmed, guessed or filled in. A `repository_url` holding a credential (a password, `user:password@`, in any form; a user name before `@` in a URL whose scheme is not `ssh`, `git+ssh` or `ssh+git`, because `https://TOKEN@host/...` carries a token there), a query string or a fragment (`?` or `#`) is refused (`lab_links_invalid`), and the refusal does not repeat the URL: a credential is never written to the manifest. An SSH remote's login name (`git@host:lab/db.git`, `ssh://git@host/...`) is kept. `repeat_codes` are used only when the user confirmed them for this run (`--confirm-repeat-codes`, `LabLinks(repeat_codes_confirmed=True)`, `read_lab_links(confirmed=True)`; never read from the file): equal strings are not evidence. They must name every biological repeat of the published description exactly once and no other ID (compared exactly: a source folder or display name is not an ID). Each refusal is a run error reported together, before any pixel is read: `lab_links_repeat_codes_not_confirmed`, `lab_links_repeat_unknown`, `lab_links_repeat_twice`, `lab_links_repeat_missing`. **Provenance only:** the links are never written to `morphobricks.toml` (`labchronicle`, `provenance` and `source_database` stay `E_FORBIDDEN_FIELD`, `i99`), and they are in no section digest, description SHA-256, row key, staging key, mask-step check, design, table or report: a run with, without or with changed links publishes the same files apart from this key, and so the manifest's own SHA-256 (which the report records, and which later bricks that pin the manifest see change). Not a recorded input (§9.2): a run not given links records none. The reader checks the entry as the input is checked; a malformed one makes the manifest malformed. |
| `image_qc` | The image QC table written with the run (§19): an object with exactly `file` (`"image_qc.csv"`), `sha256` (of the table), `qc_version` (`"2"`) and `settings` (`qc_version`, `correlation_lags` `[1, 4, 16]`, `tile_grid` `[8, 8]`, `entropy_bins` `64`). Written by every run: anything else makes the manifest malformed. The next run reuses earlier rows only when the table has this SHA-256, the same `qc_version` and settings, and a row for each channel of each histogram row; otherwise every row is recomputed, with the reason (§19). `RunInputs.open` checks the table (Spec ADR 0010 VC3, P90): a missing file, or one with another SHA-256, is `RUN_FOLDER_STALE`; a table without exactly one row for each channel of each histogram row, with that row's identity, is refused naming the row (the run refuses to write one). The refusal says that running preprocessing again rebuilds it by reading every image again. |
| `consumer_check` | Required (Spec ADR 0009, §9.6), read strictly: exactly one of two forms, a closed field set each, every field typed; anything else makes the manifest malformed (`ManifestFormatError`), never dropped. **Unchecked** (no consumer named): exactly `{"consumer": null, "available": [...]}`, the consumer IDs available when the run started, unique and sorted (`[]` when none). **Checked** (the run was checked for a consumer and passed): exactly `consumer` (a Token), `display_name` (not blank), `schema_version` (the integer `1`), `manifest_sha256` (the exact bytes checked), `sources` (non-empty, sorted `package` before `bundled`: `{"kind": "package", "distribution", "version"}` with the normalized distribution name or `{"kind": "bundled", "path"}`, the path as given), `dimensions` (the checked file's `[dimensions]` copied exactly: `min_channels` and `max_channels` only when it declares them), `snapshot_members_sha256` (the SHA-256 of the canonical JSON of the verified `[snapshot]` members, sorted by name, each `{name, distribution, version, value, file_sha256}`; null without `[snapshot]`), `state_sha256` (the candidate-state fingerprint checked) and `outcome` (`"passed"`: a refused check publishes nothing). Provenance only: no consumer reads it (owner answer O5), and it is never a recorded input (§9.2). It is part of the manifest's bytes, so another pick changes the manifest's SHA-256 (and so the identity of a brick's `run_folder` entry, ADR 0007). |
| `checks` | Required (Spec ADR 0010 VC5): the run's recorded warnings, a list sorted by code, `[]` when there is none. Derived from the `files` entries and the description; `RunInputs` computes it again and refuses any difference, `1.0` or `true` for `1` included (`ManifestFormatError`). Each object has exactly `code`, `axis` (null), `counts`, `images` (each image once, sorted: `fov_key`, the source labels and position ID; `path`; `z_count`; `source`, null) and `places`. `W_AXIS_UNCALIBRATED`: one object when any image has an X or Y (or, on a volume, a Z) without a length; `counts` says how many images lack each axis. `W_MIXED_PLANES_AND_VOLUMES`: one object when the run holds plane images and volumes; `counts` is `{"planes", "volumes"}` and `places` lists each condition, biological repeat and imaging unit holding both (`level`, canonical `key`), then the run. Neither blocks anything. |
| `statistics_artifacts` | Required (Spec ADR 0010 VC1): `{"state": "computed"}`, or `{"state": "not_computed", "reason": "all_volumes"}` when every image is a volume and no histogram or QC table is written. Refused when it disagrees with the entries, the digests or `image_qc`. |
| `z_handling` | Required (Spec ADR 0010, owner answer VZ32): null when no image had several Z slices to choose for, `{"projected": method}` for a run on projected copies (`projection`), `"kept"` for a run with volumes, which the user chose to keep (§2). A later run in the folder takes `"kept"` over. There is one value per run, so a tree made with `convert --project` that still holds a Z-stack (one excluded from the projection) is refused by `check` and `run` (`projected_copies_with_stacks`), unless the stack is excluded from the run too. |
| `small_copies` | Required and always null: reserved for the small pictures the report keeps. Any other value is refused. |
| Older versions | Refused (see `manifest_version`): no row of an older run is reused and nothing is taken from it; the next run reads every image again. |
| Row reuse | No row is reused unless the earlier run recorded the same versions of `morphobricks-preprocessing` and `morphobricks-normalization` as the installed ones (`versions` below; #602), or earlier ones whose rows have the same values (`versions.ROW_VALUES_SINCE`: preprocessing from 0.12.0, normalization from 0.12.1; never a later version than the installed one, nor a version that is not a plain release number; #837, owner decision of 23 December 2026). Both the version of the earlier run and the oldest one that computed any of its rows (`versions` below) must be such a version, so rows kept over several upgrades are recomputed when a later release raises the limit above the version that computed them. Otherwise the next run after an upgrade recomputes every row once, with the reason in the report. Staged rows of another version are always discarded (§9.4). The same values means: histograms equal, image QC metrics within 1e-12 of the stored reference (`tests/test_row_values.py`; the last digits can differ between computers). A file's rows are then reused only when its row key is the earlier run's (`fingerprint.RowKey`, one rule for "the same file, read the same way"): its fingerprint (`fingerprint.Fingerprint`: size and modification time, and for an OME-Zarr image the inventory digest), labels, axes, roles, `singleton_roles`, `axes_from`, the path it is read from (so moving or converting the experiment recomputes it), its canonical `channel_ids`, its `content_sha256` in a `verify_content` run, and the settings that change rows (bins, histogram range, robust quantiles, range-check limit; and, for an image whose planes are read in blocks, the memory limit, which sets the blocks: the image QC rows of a float or 32-bit image can differ with them in their last digits, §19). **The identity rule is the fingerprint, which is metadata**: its known blind spot is a file rewritten with the same size whose modification time (for an OME-Zarr image, every changed file's) is set back to its earlier value; its earlier rows are then reused, its staged rows resumed, and `RunInputs` accepts it. |
| Content verification (on by default, #159) | Every run does it unless it opts out with `RunMode(name, verify_content=False)` (`run_experiment(mode=...)`, CLI `--no-verify-content`, the notebook's "Verify each image's content" box unticked); the opt-out is recorded as `settings.verify_content: false`. It closes that blind spot: each analysed image's `content_sha256` is taken after its fingerprint and recorded; it is part of the row key, so an earlier or staged row is reused only for the same content; every recorded image (reused, resumed or read; an OME-Zarr image by the same store digest) is hashed once more as the last step before the commit, after the generation is staged, flushed and recorded and right before the manifest's rename (`staged_generation(before_commit=...)`), and a mismatch is `source_changed_during_run`: the publication folder is discarded and the earlier generation is intact, as for a fingerprint change; an image that cannot be hashed is `unreadable_planes`; and `RunInputs.open` of such a run checks every image's content SHA-256 once (reads after `open` check the fingerprint). It is a recorded input (`settings.verify_content`): a run given none keeps the recorded choice (true for a first run); turning it on or off recomputes every row ("content verification (verify_content) was turned on/off"), is reported as the change `verify_content`, and discards staged rows of the other mode with that reason. It reads every analysed image whole twice more per run (when its entry is made and before the commit) and once for each `RunInputs.open`. An image read is not hashed again after its pixels are read (owner decision of 22 December 2026): content changed during the read is found by the check before the commit; it costs about 3 seconds per 1.5 GB read, measured at 1 GB/s of SHA-256. Masks are hashed too (issue #160): each mask's content SHA-256 is taken once the header checks pass and again as the last step before the commit, and a mismatch (or a mask that cannot be hashed) is `mask_changed_during_run`; the manifest records it (`masks`, above). Not covered: a change between the header read and the first hashing with its metadata kept (the rows are of the hashed content, the header may be of the earlier one); an image replaced with its metadata kept while it is read, and put back with its metadata before the check before the commit, or, when the run stopped before that check, before a later run that resumes its staged rows (the check discards the staged rows of each image it refuses); and a change in the moment between the last hashing and the rename, or after the commit (`RunInputs.open` hashes again). |
| Flags | `missing_as_singleton`, `verify_content`, `read_in_blocks`, `channel_names_trimmed` and `channels_from_rgb_samples` are JSON booleans (`true`/`false`); any other value (`"false"`, `0`) makes the manifest malformed, never read as true or false, and `write_manifest` refuses to write one (`ValueError`), so a written manifest always reads back. |
| `versions` | Versions of `morphobricks-preprocessing`, `morphobricks-normalization` (which computes the histograms and writes the table), `pyarrow` (which writes the table), `numpy`, `tifffile` and Python. They are those of the code loaded by the run, read once when the package is imported (a package installed later in the same process is not named). The versions of `morphobricks-preprocessing` and `morphobricks-normalization` are those of the run, and they computed every row of the table and of `image_qc.csv` unless the run kept rows of an earlier version (*Row reuse* above, #837). It then also has `morphobricks-preprocessing (oldest kept rows)` or `morphobricks-normalization (oldest kept rows)`, or both: the oldest version that computed any kept row, taken over from run to run while any row is kept (so it can be older than the rows still there), and also named in the text report. Without such a name every row is of the run's own version. A run that finds a version whose rows may have other values (or none) recomputes every row (#602). Only version numbers are compared, so two development copies with the same number are not told apart; the version of code that is not installed (`0.0.0+unknown`) equals none, itself included. The other versions are never compared. No version is used to read the run, so a different one never causes a refusal of a reader; `run` refuses a newer run by its `manifest_version` only (§9.2). An object of package name to version text; it may be empty, and its names are not fixed. |

#### Which keys a version 8 manifest has

Version 8 is closed (Spec ADR 0010 VC15): it has the keys listed here and no other, at every level,
and no later release adds one to it (a new key takes a new version). `read_manifest` and
`RunInputs.open` refuse (`ManifestFormatError`) a key that is not listed, naming it, because the run
was made by a newer version or the file was changed; a missing key that every run writes; a key
written only when it applies that is there but null; a value of another JSON type than the one
written (`1.0` for `1`); and a key written twice in one object. Nothing is ignored or filled in. The
keys below the ones listed here (those of `settings`, `labels`, `checks`, `image_qc`,
`narrow_histogram_ranges`, `experiment_description` with its `units`, ...) are the ones the table
above gives for each entry, and are closed the same way.

An update of the software never makes a run unreadable. What names the software that wrote the run is
checked to be text and never compared by a reader: `settings.histogram.library_version`,
`intensity_checks.library_version` and `versions`. A setting that a later
`morphobricks-normalization` adds is not asked of an older run; writing it takes a new manifest
version. An installed `morphobricks-normalization` whose keys are not exactly version 8's, one more
or one less, is refused before any image is read (`normalization_does_not_fit`, by the plan and the
run), and no such manifest is ever written: leaving the key out would hide a setting that shaped the
numbers. The settings of `image_qc` must be this version's when its `qc_version` is; with another
`qc_version` the run opens, its `image_qc.csv` must still be the file the run wrote, and its rows are
not read.

A refused manifest gives nothing to the next run, which otherwise takes the axes, exclusions, masks
folder and settings from it: they must be given again, and the refusal says so. The description
(`morphobricks.toml`) is a file of its own and is kept. A manifest of a later version says to update
preprocessing first instead, because running this version into the same folder would replace it;
`run` refuses that folder (`RUN_FOLDER_VERSION`, §9.2).

A reader that compares or hashes the manifest of a run it opened uses `RunManifest.recorded_data()`
(the manifest's data) or `recorded_sha256()` (the SHA-256 of that data as canonical JSON: sorted
keys, compact, ASCII). `to_dict()` is the writer's: it gives the same data and refuses a manifest
that could not be read back. The SHA-256 of the file's bytes is `RunInputs.manifest_sha256`.

"Always, may be null" means that the key is there in every manifest and its value may be null.

| Key | Written | When it is null, or when it applies |
|---|---|---|
| `manifest_version` | always | - |
| `schema_version` | always | - |
| `written_at` | always | - |
| `experiment_root` | always | - |
| `dtype` | always | - |
| `settings` | always | - |
| `axis_mapping` | always | - |
| `labels` | always | - |
| `files` | always | - |
| `histogram_table_sha256` | always, may be null | every image is a volume |
| `histogram_table_content_sha256` | always, may be null | every image is a volume |
| `experiment_design_sha256` | always, may be null | no design was written |
| `image_type` | always, may be null | none was given |
| `channels_from_rgb_samples` | always, may be null | not decided |
| `intensity_checks` | always, may be null | not recorded |
| `channel_identity` | always, may be null | not recorded |
| `narrow_histogram_ranges` | always | an empty list when there are none |
| `conversion_record_sha256` | always, may be null | the images are not named-axis copies |
| `calibration_sha256` | always, may be null | there was no `calibration.csv` |
| `versions` | always | an object of package names; its keys are not fixed |
| `experiment_description` | always | - |
| `consumer_check` | always | one of its two forms (§9.6) |
| `checks` | always | an empty list when there are none |
| `statistics_artifacts` | always | - |
| `z_handling` | always, may be null | no image had several Z slices |
| `image_qc` | always, may be null | every image is a volume |
| `small_copies` | always, may be null | always null in this version |
| `masks` | only when it applies | the run has masks |
| `projection` | only when it applies | the images are Z projections |
| `lab_links` | only when it applies | lab-tool links were given |
| `ignored_masks` | only when it applies | mask types were skipped |
| `damaged_images` | only when it applies | images were damaged and left out |
| `files[].relative_path` | always | - |
| `files[].size` | always | - |
| `files[].mtime_ns` | always | - |
| `files[].condition` | always | - |
| `files[].biological_repeat` | always | - |
| `files[].technical_repeat` | always | - |
| `files[].axes` | always | - |
| `files[].singleton_roles` | always | - |
| `files[].plane_count` | always | - |
| `files[].channel_names` | always | - |
| `files[].shape` | always | - |
| `files[].z_count` | always | - |
| `files[].t_count` | always | - |
| `files[].c_count` | always | - |
| `files[].image_kind` | always | - |
| `files[].plane_statistics` | always | - |
| `files[].statistics_rows` | always | - |
| `files[].significant_bits` | always, may be null | the image states none |
| `files[].read_in_blocks` | always | - |
| `files[].position_id` | always | - |
| `files[].channel_names_trimmed` | always | - |
| `files[].roles` | always | - |
| `files[].axes_from` | always | - |
| `files[].pixel_sizes` | always | - |
| `files[].channel_ids` | always | - |
| `files[].raw_channel_names` | only when it applies | the header names a channel |
| `files[].inventory_sha256` | only when it applies | the image is an OME-Zarr folder |
| `files[].content_sha256` | only when it applies | `settings.verify_content` is true |
| `masks.files[].image` | always | - |
| `masks.files[].type` | always | - |
| `masks.files[].path` | always | - |
| `masks.files[].source` | always | - |
| `masks.files[].axes` | always | - |
| `masks.files[].shape` | always | - |
| `masks.files[].size` | always | - |
| `masks.files[].mtime_ns` | always | - |
| `masks.files[].roles` | always | - |
| `masks.files[].axes_from` | always | - |
| `masks.files[].inventory_sha256` | only when it applies | the mask is an OME-Zarr label image |

`masks` itself has exactly `folder` (null when only OME-Zarr label images were used), `types` and
`files`. An entry of `masks.files` also has `content_sha256` exactly when `settings.verify_content` is
true. Each mask of `experiment_description.masks` has exactly `source_type`, `representation`,
`status`, `images_with_masks`, `images` and `files`, whose entries are those of `masks.files` with a
`status`. In both, `shape` is a list of whole numbers, one for each letter of `axes` and of `roles`
(`Y`, `X`, and `T` or `Z`, each once), `source` is `folder` or `ome-zarr`, `axes_from` is `header` or
`stated`, `status` is `checked` or `not yet checked`, and `representation` is `instances`, `binary`
or `parent_labels`. A mask in `masks.files` recorded without its axes (`axes` or `roles` empty) is
read, and `RunInputs.open` refuses it with its own advice. Each of
`experiment_description.records` is one record of `morphobricks.records.jsonl`.

Channel names come from a TIFF's OME metadata and an OME-Zarr image's `omero` metadata;
significant bits from OME metadata. Significant bits are for information only; channel names
must agree between images at each channel number (§2), and later bricks that name channels
should check their names against `channel_names` when it is not empty.

### 9.1 Reading a clean run (`RunInputs`)

Bricks read a run's files only through `RunInputs.open(output_folder, experiment_root=None,
masks_root=None, *, verify_content=None, progress=None)` (`verify_content`: §21.1; `progress(phase,
done, total, path)` is told what is checked and changes nothing). It refuses, with a
`RunInputsError` (the folder states with their Spec ADR 0007 `RUN_FOLDER_*` code, §21.1), when it
opens the run:

- an output folder that is not a run (`RUN_FOLDER_NOT_A_RUN`) or holds a stopped run
  (`RUN_FOLDER_STOPPED`, *A stopped run* below), and one without a published description
  (`A_DESCRIPTION_REQUIRED`, §0);
- a manifest of a version other than 8 (`RUN_FOLDER_VERSION`, run preprocessing again
  into the same output folder); nothing is converted;
- a `plane_histograms.parquet`, `experiment_design.csv`, `calibration.csv` or
  `ignored_masks.toml` whose SHA-256 is not the manifest's or that is gone, and a
  `calibration.csv` or `ignored_masks.toml` added since the run (`RUN_FOLDER_STALE`); a table
  whose content digest is not the manifest's `histogram_table_content_sha256`, or whose rows name
  other channels than the manifest records for their image. A run whose every image is a volume
  records no table (`statistics_artifacts` `not_computed`): none is looked for, and asking for its
  statistics is `VOLUME_STATISTICS_NOT_COMPUTED`, never a stale run;
- for a run on named-axis copies (§17): a conversion record whose SHA-256 is not the manifest's
  `conversion_record_sha256` (changed or gone since the run, `RUN_FOLDER_STALE`) or of another
  version than 4 (`RUN_FOLDER_VERSION`); a copy of a recorded image whose fingerprint or SHA-256
  is not the record's (or that the record does not list); and a manifest whose `projection` is
  not exactly what the record gives for the recorded images and masks (or that has none for
  projected copies, or a `projection` without a conversion record: projected copies are never
  read as plain images);
- a run whose experiment (as recorded or given), named-axis copies or output folder is inside
  its masks folder, or whose masks folder is inside its experiment (§15's folder rules;
  `RUN_FOLDER_LAYOUT`);
- recorded images (or masks-folder masks) none of which is where it is looked for
  (`RUN_FOLDER_MOVED`), and an image or mask changed or gone since the run (`RUN_FOLDER_STALE`,
  with its `reason`, §21.1);
- a mask recorded without axes or roles: the message says to save the mask again with its last
  two axes swapped (`numpy.swapaxes`) and run again, never "changed or missing" (masks are never
  transposed);
- another run publishing throughout the open (`RUN_FOLDER_BUSY`).

Every read checks the file's fingerprint again (metadata: a rewrite of the same size with its
time set back is not seen). With `verify_content` true, or None for a run that recorded content
SHA-256s (§9), `open` also checks every image's and mask's `content_sha256` once; true for a run that
recorded none is `RUN_FOLDER_CONTENT_NOT_RECORDED` (§21.1).
The copies' SHA-256 is checked once, when the run is opened, for every
image the run recorded (`conversion_check`): each copy is read whole then, so opening a
run on named-axis copies costs one read of those copies (the excluded images' copies are
not read). Checking on every read instead would read a copy whole for each of its planes.
Reads after `open` check the fingerprint, as for any image. `RunInputs.projection` is the run's `RunProjection` (`method`, `z_range`, `conversion_record`, `source_root`, `images` and `image(relative_path)` with each image's slices used, types, rule and source SHA-256, `masks_paired`, `warnings`), or None for a run on images that are not projected copies, so a brick can carry the projection into its own records without reading the conversion record.

`RunInputs.manifest_sha256` is the SHA-256 of the exact `run_manifest.json` bytes the snapshot's `manifest` was parsed from (read once, at `open`): a brick names the run it read by it, never by hashing the file later, which may be another run published since at the same path. It is None only in a `RunInputs` built by hand, and it takes no part in equality.

It also refuses an experiment holding files the run neither recorded nor excluded
(`UnrecordedFilesError`, a `RunInputsError` with `code = "RUN_FOLDER_UNRECORDED"`, §21.1):
images that preprocessing's own discovery (`discover_experiment`) would analyse, and masks it would pair with a recorded
image (masks folder by `find_masks`'s pairing; OME-Zarr label images of recorded images),
less those the run recorded and the images it excluded. Its `files` (`UnrecordedFiles`:
`images`, `masks`) names them, and the message says to run preprocessing again to record them,
or exclude them there. Files discovery ignores or refuses (non-image and system files, images outside a leaf folder or below the technical repeat, masks that
pair with no image or belong to an excluded image) do not count. `open` always runs this
check: it lists folders and reads OME-Zarr label metadata, never a pixel or a TIFF header,
so a brick never leaves out an image added since the run and never discovers files itself.
Label images are never skipped (owner, 2 November 2026): a run holding OME-Zarr images is
refused without the `zarr` extra (`ZarrNotInstalledError`, a `RunInputsError` with
`code = "zarr_not_installed"`), naming `morphobricks-preprocessing[zarr]`, and so is a recorded
OME-Zarr image whose `labels` group cannot be read (`RunInputsError`; the message names it). A
`masks_root` given for a run that recorded no masks folder makes every mask there paired with a
recorded image unrecorded (`RUN_FOLDER_UNRECORDED`). A `masks_root` given is used as given,
never replaced by the recorded folder: one that does not exist, is a file or is an empty path (`""`, `Path("")`, `"."` or `Path(".")`: the last two are not read as the working directory, give the folder's path) is refused with
`MasksFolderNotFoundError` (a `RunInputsError`, `code = "masks_folder_not_found"`), and one that
cannot be listed with `MasksFolderUnreadableError` (`code = "masks_folder_unreadable"`), each
message starting with its code and naming the path, so a mistyped folder is never read as a
folder without masks. An existing empty folder is accepted: it holds no mask.
`unrecorded_files(manifest, experiment_root, masks_root, output_folder=None)` gives the same
list without raising (it raises `ZarrUnavailableError` or `NgffError` for those two cases, and
`LinkRefusedError` for a link the folder rules refuse, which `open` reports as
`RUN_FOLDER_LAYOUT`, and `MasksFolderUnreadableError` for a folder of the masks folder that
cannot be listed, whose masks it would miss).
It gives:

- `fovs()`: `Fov` records with the FOV key, `plane_id`s, axes, roles, `axes_from`, channel
  names, dtype, `significant_bits`, and the Z, T and C counts, from the manifest (only the
  `plane_id`s come from the table), never parsed. A kept Z-stack is a `Fov` too: its
  `image_kind` is `"volume"`, `z_count` is over 1, and it has no `plane_id`s, because no
  histogram is computed for it;
- `pixel_sizes(fov)`: value, unit, source (`header`, `stated`, `pixels` or `unknown`) and
  `reason` per role, as the manifest records them (§9; Spec ADR 0010 VC4): `unknown` has no
  value, and `reason` is `W_AXIS_UNCALIBRATED` for an X or Y without a length. A header size is recorded only with a supported unit (a
  length unit of decision D-a2, or a time unit): one without a unit or in another unit
  (OME `pixel`, `inch`) is unknown, never a value of no unit (named by
  `unsupported_pixel_size_unit`);
- `read_plane(fov, z=None, t=0)`, a `(C, Y, X)` array of the stored values, and
  `read_image(fov, *, volume=False)`, a lazy `(T, Z, C, Y, X)` `LazyImage`. No slice of a Z-stack
  is chosen for the caller (Spec ADR 0010): for an image with several Z planes, `read_plane`
  without `z` and `read_image` without `volume=True` are a `RunInputsError` before any pixel is
  read; for an image with one Z plane, `z` is 0 and `volume` changes nothing. Both are in canonical order: an image whose own header
  names X before Y (for example `ZXY`) is returned Y before X, as the run read it; nothing
  else is reordered. The memory limit of `read_plane` (default 1 GiB) counts only reading
  the plane, not the histogram arrays a run needs, and it counts reading **every
  channel**. It is therefore another figure than the run's
  (`PlaneLayout.memory_estimate`, named by `planes_read_in_blocks`: one channel read and
  measured); the texts name them apart (for example, for the 30720 x 36864 x 3 `uint16` mosaic in
  1024 x 1024 chunks, 14.8 GiB for the run, 8.6 GiB for `read_plane`): the `(C, Y, X)` result is allocated once and filled straight from
  the decoded pages, a page holding several channels (interleaved RGB, planar samples) is
  decoded once for all of them, and only one page is held at a time. Before any pixel is
  read, `read_plane` raises `PlaneMemoryError` when the bound of that whole read
  (`plane_channels.xyc_plane_memory`) is over the limit: for TIFF the result, the decoded
  page (each page read sized from its own byte counts), per decoding thread one encoded and two
  decoded strips or tiles (for JPEG two encoded and three decoded, and five decoded for
  pixels not stored in whole bytes) and the codec's state, and the parsed header; for OME-Zarr the result, the plane
  returned for one channel and three times the chunks decoded at once (five times when a large plane is read in
  parts, *Codecs* below). The bound depends on the machine: it counts
  tifffile's decoding threads, which tifffile sets from the CPU count (or
  `TIFFFILE_NUM_THREADS`), so one plane can be accepted on one computer and refused at the same
  limit on another. The bound is measured (tracemalloc, and peak RSS on Linux) for deflate,
  deflate with a predictor, LZMA and uncompressed TIFF and for OME-Zarr; a TIFF stored with any
  other compression is refused from its header before any pixel is read
  (`CompressionNotBoundedError`, *Codecs* below). The values are bitwise those of reading each
  channel alone;
- `read_window(fov, *, t, z, bounds, channels, level=0, memory_limit=...)` (owner decisions of
  14 November 2026): an exact window of one plane as a `(C, h, w)` array of the
  stored values, in the stored pixel type, bitwise the same as that slice of `read_plane`.
  `bounds = (y0, y1, x0, x1)` are half-open `pixel_edge` bounds in the plane frame (Spec ADR
  0004), Y before X whatever the stored order; `channels` are canonical channel IDs, read in the
  order given, chosen before anything is decoded. Reading is aligned on the stored pieces (TIFF
  strips or tiles, OME-Zarr chunks) and touches only those the window intersects; only the
  window is returned. Channels that share stored pieces (TIFF samples stored interleaved, such
  as contiguous RGB strips or tiles, and OME-Zarr chunks longer than 1 along C) are read
  together: each piece the window intersects is decoded once for all of them; channels
  stored apart (a page per channel, planar samples) are read each from its own pieces.
  `window_plan` gives `pieces` (intersected in one plane) and `reads` (pieces read in all). Refused, never padded, filled or clipped: bounds that are not four whole
  numbers, empty, or outside the plane (`WindowBoundsError`); a level other than the
  full-resolution level 0, the declared policy (`WindowLevelError`); no channel or a channel
  twice (`WindowChannelError`; an ID the image lacks is `ChannelNotFoundError`); TIFF pages the
  block reader cannot split (subsampled colour other than JPEG's, an NDPI JPEG header, a plane whose axes are not
  the page's rows and columns: `WindowLayoutError`, never read whole instead); a TIFF stored with
  a compression whose decoding memory is not measured (`WindowCompressionError`, a
  `WindowLayoutError` and a `CompressionNotBoundedError`, *Codecs* below); a window whose
  working memory, estimated from the header (`windows.window_plan`), is over the limit
  (`WindowMemoryError`): the result, then for TIFF one strip or tile at a time, written straight
  into it, and for OME-Zarr every chunk the window intersects and zarr's copy of the channels
  read together. A TIFF stored compressed in one strip or tile is decoded whole, and the
  estimate counts it. The image's fingerprint is checked as for `read_plane`; no content digest
  is computed (a run with `verify_content` checks content once, at `open`). A caller records,
  with what it computes from a window, the image's recorded fingerprint (`size`, `mtime_ns`,
  and `inventory_sha256` for OME-Zarr), `level`, `bounds`, `channels`, `t` and `z`. It does not
  replace `read_plane`;
- `window_reader(fov, *, cache_bytes, memory_limit=...)` (opt-in): a
  `run_inputs_window.RunWindowReader` on one position whose `read_window(*, t, z, bounds,
  channels, level=0)` takes `read_window`'s arguments, checks and refusals and gives bitwise the
  same windows, but keeps the decoded compressed TIFF strips or tiles and OME-Zarr chunks in a
  bounded least-recently-used cache (`block_cache.BlockCache`) shared by every window it reads,
  so that a grid with margins decodes each piece about once per plane; `stats()` gives the
  decodes, hits, evictions and bytes held. The cache holds at most `cache_bytes` (a whole number
  above 0, below `memory_limit`; a piece larger is used once and not kept), counts in each
  window's memory estimate (a window whose own working memory and `cache_bytes` together are
  over `memory_limit` is `WindowMemoryError`; an OME-Zarr image whose chunks are so large that
  even a window of one pixel is over `memory_limit` with this cache is refused when the reader
  is opened, `WindowMemoryError` naming the chunks and what to do: a chunk is decoded
  whole for any window; `check` and `run` warn about such an image first,
  `chunks_too_large_for_windows`, from `window_chunks.check_window_chunks`, which counts a
  cache of one chunk; `window_chunks.window_chunk_need(path, mapping)` gives that figure for a
  consumer's own check), and is safe to share between threads (a piece
  asked by several at once is decoded once, and every thread that waited gets that decode, also
  when the piece is not kept; a kept piece is immutable, its bytes in a read-only buffer; the
  cache is per process, never shared). Pieces are kept under the image's path, the
  fingerprint the run recorded for it, the level and the page and piece (TIFF) or chunk
  (OME-Zarr). The fingerprint is checked before each window (`RunInputsError`, as for
  `read_window`) and again after it: an image changed during a read is refused
  (`windows.WindowSourceChangedError`) and the cache emptied, never served. Uncompressed TIFF
  pieces are read from the file as without a cache, never cached. There is no hidden or global
  cache: `read_window` keeps none. The same reader for a file outside a run is
  `window_reader.WindowReader(path, mapping, *, cache_bytes, memory_limit=..., fingerprint=None)`
  (its `read_window(*, bounds, channels, z=None, t=None, level=0)` and `window_plan(*, bounds,
  channels, z=None, t=None, level=0)`, whose `channels` are C indices).
  `RunWindowReader.window_plan(*, t, z, bounds, channels, level=0)` is the window's
  `windows.WindowPlan` from the header, with `read_window`'s checks, its `memory_estimate`
  counting `cache_bytes`. A plan is the plan of the plane read: a compressed TIFF window's
  pieces are sized from the headers of the very pages and pieces the read decodes (its channels'
  pages at its T and Z), never from the first page's; `windows.window_plan` and
  `WindowReader.window_plan` given neither `z` nor `t` plan a window of any plane, sized from
  the series' largest piece (so does `mask_window_plan`, which takes no plane). A window's `memory_estimate` is meant as an upper bound of the
  read's peak, checked by measurement for the codecs of `codec_bounds.TIFF_BOUNDED` and, for
  OME-Zarr, an estimate held by the measured stores of `codec_bounds.ZARR_MEASURED`, not an upper
  bound for every store (*Codecs* below; a TIFF stored with any other compression is
  refused): the result, the pieces, the decode's buffers, the codec's state, the parsed header and,
  through a cache, the frozen copy of a kept piece. Both readers have `close()`, `closed` and are context
  managers: closing drops the cache at once (also when the `with` block fails), a later window or
  plan is `window_reader.WindowReaderClosedError`, a window being read meanwhile finishes bitwise
  and keeps nothing; a reader holds no open file between windows. One reader per image is meant
  to be shared by every thread reading it (`docs/developer/design/lazy-windows.md`).
  `window_cache_plan(fov, *, window, margin, channels)` (`window_reader.cache_plan` for a
  file) returns a `window_reader.CachePlan` from the header: `cache_bytes`, the cache a
  grid of `window` px windows with `margin` px margins read row by row needs to decode each
  piece once (`piece_rows` = `ceil((window + 2 × margin) / piece) + 1` rows of `per_row` pieces
  of `piece_nbytes`, for each of `groups` of channels stored apart; 0 for uncompressed TIFF
  pieces), a figure for the caller to cap with its own budget. Many windows of one reader in
  threads (`window_map`, design note §5): `map_plan(reader, windows, *, channels,
  workers, t=None, z=None, max_in_flight=None)` checks every window from the header (no pixel
  read; `t` and `z` required for a `RunWindowReader`) and returns a `MapPlan`: the windows'
  checked bounds, `workers`, `max_in_flight` (at least `workers`, default `2 × workers`),
  `cache_bytes`, `window_bytes` (the largest window working memory, cache excluded),
  `in_flight_bytes` (the `max_in_flight` largest added), `held_bytes` (the largest window as
  delivered, the one the caller holds while the next is read) and `memory_estimate`
  (`in_flight_bytes + held_bytes + cache_bytes`; `fn`'s own memory and the results the caller
  keeps beyond the last one are not counted).
  `map_windows(plan, fn, *, memory_budget)` refuses a plan whose `memory_estimate` is over
  `memory_budget` (`WindowMemoryError`) before any pixel is read, then returns a `WindowMap`
  iterator of `fn(bounds, window)` called in `workers` threads, in the plan's window order
  whatever finishes first, with at most `max_in_flight` windows submitted and not yet
  delivered, plus the one the caller holds; `iter_windows(plan, *, memory_budget)` yields `(bounds,
  window)` the same way. The first error in window order is re-raised, its type unchanged, with a
  note naming the window, after the results before it; an error, `close()`, leaving its `with`
  block or dropping it cancels the windows not started and waits for the running ones, leaving
  no thread; the reader is never closed by it. `WindowMap.cancel()` asks it to stop from any
  thread (issue #350): no window is started any more, those waiting for a worker included, the
  result being waited for is delivered when its window was started, then the map ends with
  `finished` false. `summary()` gives a `MapSummary` (windows,
  delivered, finished, workers, max_in_flight) for the caller's record; workers never change a
  result and never enter an identity. Invalid `workers` or `max_in_flight` are refused, never
  adjusted; nothing falls back to processes or retries;
- `plane_shape(fov)`: the `(height, width)` of the position's planes, Y before X whatever the
  stored order (the frame of `read_window`'s bounds, the last two sizes of `read_plane`), from the
  header and the recorded axes only: no pixel is read and no content digest computed; the
  fingerprint is checked as for every read;
- *Codecs* (owner decision of 18 November 2026): the readers that plan their memory from
  stated upper bounds before any pixel is read (for OME-Zarr, estimates: see below; window reads
  and their plans, `read_window`,
  `window_reader`, `window_cache_plan`, `map_plan` and the mask windows below; `read_plane`'s
  read of every channel; planes over the memory limit read in blocks, in `check`, `run`,
  `convert` and a reduced preview) decode only the TIFF codecs whose bound is measured, listed in
  one place, `codec_bounds.TIFF_BOUNDED` as `(compression, predictor)`: uncompressed (1, no
  predictor), deflate (8 `ADOBE_DEFLATE` and 32946 `DEFLATE`, the same decoder in tifffile;
  without a predictor or with the horizontal predictor 2), LZMA (34925, no predictor), and,
  decoded by imagecodecs (owner decision of 18 November 2026: measured, then read), LZW (5, without a predictor or with the horizontal predictor 2) and JPEG (7) in the
  measured form only: 8-bit samples, greyscale or interleaved RGB or YCbCr, subsampled at most
  2 × 2, no NDPI header (`codec_bounds.jpeg_unmeasured`; another form is refused naming it).
  Every compressed codec is decoded by imagecodecs, a required dependency (2024.12.30 or later;
  JPEG with libjpeg-turbo 3): `deflate_decode`, `lzma_decode` and `lzw_decode` in tifffile's
  table, never the standard library's `zlib` or `lzma`; a JPEG piece by imagecodecs' compiled
  libjpeg decoder called directly (`jpeg_decode` from imagecodecs 2026.11, `jpeg8_decode`
  before), never through tifffile or a decoder that falls back to LJPEG (`ljpeg_decode`) when
  libjpeg refuses a stream: what libjpeg refuses is refused (`jpeg_piece`); any other decoder, an older imagecodecs or a missing one is refused before any
  pixel is read, naming it (`codec_bounds.decoder_unmeasured`).
  Their estimates count the C library's memory, which `tracemalloc` does not see (LZW's code
  table; libjpeg's state, rows and a progressive piece's coefficients), checked against the peak
  resident memory of the read (`tests/test_codec_memory.py`); a JPEG piece that decodes
  to more pixels than its piece, or to other than 8-bit ones, is refused by every read
  (`jpeg_piece`; a JPEG page is decoded piece by piece); the estimate does not cover it. A TIFF
  stored with any other compression or predictor (old-style JPEG, PackBits,
  Zstandard, WebP, JPEG 2000, JPEG XL, PNG, LERC, the floating-point predictor, ...) is refused
  there from its header, before any pixel is read: `CompressionNotBoundedError` (code
  `compression_not_bounded`; for a window `WindowCompressionError`), naming the compression and
  the fix (save the image again as a TIFF that is uncompressed or compressed with deflate, LZW
  or LZMA, tiled for a large image, or as OME-Zarr; for planes over the limit, also raising the
  limit so they are read whole); `check_planes` reports such images over the limit as the error
  `compression_not_bounded`, not `planes_read_in_blocks`. No bound is invented for an
  unmeasured codec. The OME-Zarr codecs the measurements cover are recorded in
  `codec_bounds.ZARR_MEASURED` (Blosc with LZ4, the default of zarr format 2 arrays, OME-NGFF
  0.4; Zstandard, the default of zarr format 3 arrays, OME-NGFF 0.5); OME-Zarr reads are not
  refused by codec. An OME-Zarr plane read without a histogram (`planes.read_plane`, whole or
  as a reduced preview read in blocks) is planned as a window read is (#569): each chunk it
  touches three times (stored, decompressed, decoded) and the result twice (a sharded array's
  output per shard, or a copy to native byte order or to Y before X). A plane of 64 MiB of decoded chunks or more
  is read into the result 32 MiB of chunks at a time, or one larger chunk (`window_memory.zarr_batch`;
  owner, 24 December 2026), with the same values; then only the chunks and pixels of one part count beside
  the result, so a large plane needs about what a TIFF does. For a plane read whole with zarr 3's
  default codec pipeline, the three copies count only for the chunks zarr decodes at once (its
  `async.concurrency`, for each shard read at once, and one for each worker thread), and the
  second result only for a copy or for the output of the shards read at once, with the stored
  bytes of those shards (`plane_memory.zarr_flight`, #693). For a preview's block
  also the block before it, still held while the block is read. Such a read fetches only the
  chunks it decodes (zarr's merging of a shard's byte ranges across gaps is turned off for it,
  `zarr_input.without_coalescing`), and the plan adds what zarr reads hold whatever their
  size (`window_memory.ZARR_OPEN_BYTES`, 768 KiB, as a window's does) and, for each chunk smaller
  than 3 KiB, zarr's own objects for it (`window_memory.zarr_objects`, #701). That plan is an
  **estimate, not an upper bound** (owner, 19 December 2026): it held
  the traced peak (`tracemalloc`, warmed reads) of the stores measured
  (`tests/test_zarr_plane_memory.py`: OME-NGFF 0.4 and 0.5 with the default codecs, sharded and
  not), and the plane is read whole only when it fits the limit, but it does not count, so far:
  a sharded array's whole shard index, which zarr reads and decodes in full (at least two 8-byte
  integers per inner chunk of the shard, for every shard fetched, also of the time points, depth
  slices and channels not read: a tall shard of tiny chunks can need more than the plan); the list of block ranges a reduced
  preview builds for the whole plane before its first block (one pair per block); codec
  pipelines other than `codec_bounds.ZARR_MEASURED`, or that turn off partial shard reads (a
  whole shard is then decoded); and memory outside Python's allocators (codec libraries, first
  use of zarr). Measured overshoots are tracked: #692 (`RunInputs.read_plane`, 1.06 times on a
  sharded store), #743 (previews with many tiny reads). Planning these terms
  is later work. Windows (`read_window`, a `WindowReader`, `read_mask_window`)
  and every channel of a plane at once (`RunInputs.read_plane`) also fetch only the chunks they
  decode (#691), so a sharded store held their estimates where measured
  (`tests/test_zarr_shard_memory.py`; the same terms are not counted);
  a plane's channels are read one after the other, each let go before the next (#692). A sharded
  image is then read in more, smaller reads (1,284 instead of 16 for one plane measured), which
  is slower on slow or remote storage: copy sharded images to the local disk first. A run's
  plan, with a histogram, counts for a block the larger of the read, which holds each chunk
  stored and decoded, and the binning (#721; owner decision of 23 December 2026). A block over the
  limit takes fewer chunks, or the plane is refused: only at limits below about twice the chunks
  of a block, where the read went 1.01 to 1.22 times over the plan before. Not
  covered: whole TIFF planes read within the memory limit (`planes.read_plane` of a TIFF
  plane), and every read with a histogram (the run's histograms, the conversion, of TIFF or
  OME-Zarr planes), whose estimates are not stated as an upper bound for any codec;
- `read_mask_window(fov, mask_type, *, t, z, bounds, level=0, memory_limit=...)`: an exact window
  of one mask plane as a `(h, w)` array, bitwise the same as that slice of `read_mask`, in the
  mask's stored integer (or boolean) pixel type: labels are unchanged, never relabelled, cast or
  made binary, whatever the declared representation (`instances`, `binary`, `parent_labels`).
  Bounds, level and memory are refused exactly as `read_window` refuses them (`WindowBoundsError`,
  `WindowLevelError`, `WindowLayoutError`, `WindowMemoryError`), and only the TIFF strips or tiles
  and OME-Zarr chunks the window intersects are read. `z` and `t` are whole numbers (0 for an axis
  the image lacks), as for `read_window`. The mask is refused exactly as `read_mask` refuses it:
  no recorded mask of that type, `MaskUncheckedError` (`A_MASK_UNCHECKED`) for a mask the mask
  step has not checked, a mask changed since the run or stored with other axes or another shape
  than recorded; a mask whose header names X before Y is refused as `read_mask` refuses it, and a
  1-D array stored as one page (which `read_mask` reads as a row) is refused with
  `WindowLayoutError`, never read whole. `check_labels` is applied to the window's pixels. No
  content digest is computed. `mask_window_plan(fov, mask_type, *, bounds, level=0,
  memory_limit=...)` is the same check and the `windows.WindowPlan` from the header only: `shape`
  `(h, w)`, `dtype` the mask's stored type, `pieces` and `memory_estimate` (from the mask's own
  bytes per pixel), `channels` empty;
- `read_mask_volume(fov, type, *, t=None, memory_limit=)` (Spec ADR 0010 VC9): every Z plane of a
  mask at one time point, `(Z, Y, X)` with the image's `z_count` (1 for a plane image), in the
  pixel type of `read_mask`. The labels are as stored: an object keeps its value in every plane,
  nothing is relabelled or converted, and a `binary` mask must hold one positive value over all the
  planes read. `t` may be left out only when the mask has one time point. Working memory over
  `memory_limit` (default 1 GiB) is a `PlaneMemoryError` before any pixel is read, with the amount
  needed: the planes, one more if there are several, what opening one plane takes, which is much
  more for a file that keeps several planes together, and the file's header. A limit above 1 GiB
  lets such a file be read. The file is opened once, and a mask that changed while it was read is
  refused (`RUN_FOLDER_STALE`). `read_mask` still needs `z`
  for a mask of several Z planes;
- `read_objects(selection, mask_id, t, z, *, memory_limit=)` (Spec ADR 0005 BM2, BM6; contract version 3 below):
  the one helper that reads a resolved selection's `(mask_id, "objects")` use as a new `int32`
  array of the plane's shape, applying the recorded conversion, whole planes only (no window
  argument). An `instances` mask without a conversion gives its stored labels, checked by
  `check_labels`, never relabelled (an `instances` mask holding 0 and 1 is one object).
  `conversion = "connected_components"` gives `masks.binary.label_binary` of the stored plane
  (also `morphobricks_preprocessing.label_binary`): 8-connected (`CONNECTIVITY = 8`, the 3 × 3
  `STRUCTURE` of ones that the mask step's piece counter imports), numbered 1 to n with no gap
  in row-major order of each component's first pixel; a plane with no foreground gives zero
  objects, an all-foreground plane one object. `label_binary(mask, *, name="the mask")` takes a
  plain 2-D `numpy.ndarray` only (anything else, a `(1, Y, X)` stack included, is a
  `ValueError`; nothing is cast, thresholded or squeezed, the input is not changed) and first
  calls `mask_rules.check_binary_values` on it, the per-plane **read guard** of the mask step's
  file-wide rule: a float, complex or other non-integer dtype, a negative value or two distinct
  positive values is `MaskContradictsRepresentationError` (`R_MASK_CONTRADICTS_REPRESENTATION`,
  the mask step's message). More components than `LARGEST_LABEL` is a `ValueError` naming the
  count and the limit (counted before the `int32` output is filled; never wrapped, widened or
  truncated). A mask ID with no `objects` use in the selection (a mask used only as a region
  is read with `read_mask` or `read_mask_window` and never labelled), a `parent_labels` mask or
  a conversion that does not fit the declared representation is a `ValueError`; the mask is
  otherwise refused exactly as `read_mask` refuses it. The read stays inside the selection (Spec
  ADR 0010 VC8): an image that is not of this run, or a `(t, z)` that is not one of
  `selection.planes`, is a `RunInputsError` naming both, before any pixel is read;
- `objects_read_plan(selection, mask_id)`: what one `read_objects` plane costs, from
  the mask's header only (no pixel read, no content digest), refused exactly as `read_objects`
  refuses the selection and the mask. An `ObjectsReadPlan` (`masks.objects`, also
  `morphobricks_preprocessing.ObjectsReadPlan`): `shape` `(h, w)`, `stored_dtype`, `dtype`
  (`int32`), `conversion`, `stored_bytes` (the stored plane), `result_bytes` (the `int32` result,
  4 bytes per pixel whatever the stored type: 4 times `stored_bytes` for a `uint8` mask),
  `conversion_bytes` and `memory_estimate` = `stored_bytes + result_bytes + conversion_bytes`,
  the peak working memory of the read (a `uint8` `instances` mask: 5 times `stored_bytes`; an
  `int32` one 8 bytes per pixel, the stored plane and the copy returned), counting the decoded
  plane only: a compressed file's encoded pieces held while they are decoded (up to the plane's
  compressed size, up to `stored_bytes` for a mask that does not compress), an OME-Zarr chunk
  that also holds other planes and a few kilobytes of header are not counted. They are in
  `read_bytes`, an upper bound of what reading the plane holds before the result is made;
  `peak_bytes`, the larger of the two, is what a given `memory_limit` is compared with (#359). Without a
  conversion `conversion_bytes` is 0. With `connected_components` it is
  `masks.binary.labelling_bytes(shape, stored_dtype)`, an upper bound for every plane of that
  shape and type of what `label_binary` allocates beside its input and its result: the larger of
  its value check (`numpy.unique`'s sorted copy, the stored bytes per pixel plus 2) and its
  labelling (the boolean foreground, 1 byte per pixel; SciPy's label table, 8-byte entries for at
  most one provisional label per 2 × 2 block plus one line, counted three times for its
  doublings; its two line buffers; and the `int64` labels of a plane that could hold more
  components than the `int32` limit). A region read's estimate stays `mask_window_plan`'s, from the stored type;
- `mask_types()` and `read_mask(fov, type, z=None, t=None, *, memory_limit=)`: the recorded pairing only, read
  as stored through the recorded `axes` and `roles` by preprocessing's reader with
  `check_labels`; a mask changed since the run is refused. `mask_read_memory(fov, type)` gives what one such read may hold, from the
  header only;
- **masks read whole (issues #359, #671; owner decision of 23 December 2026).** `read_mask`,
  `read_objects`, the mask conversions (`binary_to_instances`, `classes_to_binary`,
  `convert-mask`) and the notebook's mask pictures hold a whole plane. When the user gives a
  `memory_limit` (`--memory-limit`; in the notebook, a memory limit other than its default), each
  is refused with `MaskMemoryError` before any pixel is read when it could hold more. Without one
  (None, the default), no mask is refused for its size, also inside the other bricks, and only the
  rule below applies, at 1 GiB. A default limit may come later, when every brick can pass its own.
  Counted from the header, as an upper bound: 4 times what the plane is decoded
  from (`READ_FACTOR`), the header, and what is made of the plane (`peak_bytes`;
  `masks.whole.conversion_memory`). A region over it is read with `read_mask_window`. The
  library functions `masks.read_mask` and `read_mask_file` keep the rule below;
- **masks that keep several planes together (issue #71; owner decision of 15 December 2026).** A
  mask saved one plane per page, or of one plane, is read by its page, with no limit. One plane of
  a mask that keeps several in one TIFF page or OME-Zarr chunk (a volumetric page; a Fiji stack
  over 4 GiB, whose one page stands for all) is read in parts: only the strips, tiles or chunks it
  crosses, through the window reader, or the plane alone at its place in the file when the stack is
  uncompressed and contiguous. The pixels and pixel type are those of the whole read. Before any pixel is read,
  what is held beside the plane is estimated, and over the limit the mask is refused with
  `masks.parts.MaskMemoryError` (a `PlaneMemoryError` and a `ValueError`) naming the file, its
  size, the memory needed and how to save it again: for one compressed tile or chunk holding too
  many planes, and for a TIFF that cannot be read in parts (Zstandard, PackBits, or rows and
  columns that are not the page's), which is read whole only when 4 times the bytes it decodes
  (`masks.parts.READ_FACTOR`) fit. The limit is that of image planes, 1 GiB, for `read_mask`,
  `read_objects`, `read_mask_file`, the mask conversions and the notebook's mask pictures
  (each but `read_mask_file` takes another `memory_limit`), and the mask step's own in the mask step, which warns of a mask these reads will
  refuse (`mask_over_read_limit`, looked for only when its limit is above 1 GiB);
- **a mask that is not the file its header described is refused, never read as another plane (PR
  #712).** An uncompressed ImageJ or OME-TIFF stack without its end opens as one 2-D image. Every
  read compares the stored axes and shape with those recorded (`masks.layout.check_recorded`), and
  the header check refuses a one-plane TIFF whose header shows that more should follow: a link to
  a next page the file does not hold, or an ImageJ count of several planes with part of a second one
  in the file (`masks.header.MaskDamagedError`, a `ValueError`; `unreadable_mask` in `check`, `run`
  and the mask step). Images get the same header check when their header is read (PR #795, issue
  #716): `inspect_tiff` reports a one-plane TIFF (Y, X and samples) whose header shows that more
  should follow as unreadable (`readable=False`; `unreadable_tiff` in `check` and `run`), never
  as a 2-D image. So is a stack with a page header that is missing or cut: a file cut exactly
  between two pages opened as a shorter stack (OME-TIFF, or pages without metadata), and one cut
  inside a header could give another plane's pixels. So is an image, of one plane or several, whose
  last page has a strip or tile that ends beyond the file. `check` and `run` therefore name every
  such image at once, before any pixel is read; other missing pixels are found when their page is
  read (`unreadable_planes`);
- `z` and `t` are whole numbers (Python or NumPy integers; `read_mask` also takes None); any
  other value, such as a `plane_id`, is a `TypeError` naming the expected arguments. A `z` or
  `t` outside the image (`Fov.z_count`, `Fov.t_count`) is an `IndexError` for both reads.
  There is no read by `plane_id`: a row gives its `z` and `t`;
- `histograms(fovs=None)`, the histogram rows as read when opened, and `image_qc(fovs=None)`, the
  image QC rows (§19), read when called from the file whose SHA-256 the run recorded (Spec ADR
  0010 VC6). Both in table order: of the images named (`Fov` or path), or of every image.
  Statistics are not computed for a volume: one among `fovs`, or anywhere in the run without
  `fovs`, is `VolumeStatisticsNotComputedError` (`VOLUME_STATISTICS_NOT_COMPUTED`, with `what` and
  `volumes`), never an empty result. `fovs` empty or naming an image twice is a `ValueError`, an
  image that is not of the run a `RunInputsError`. These are the only ways to read rows: the former
  field `records` is internal. `image_qc` refuses a table of another `qc_version`, and a run of an
  old version that records none. It reads and hashes the whole table on every call, so a brick
  calls it once, in its parent process, and gives each worker its rows;
- `require_plane_statistics(fovs)`: that refusal alone, with `what = "normalization"`. A brick calls
  it before it fits, loads, applies or reuses a normalization, and before it computes or reuses a
  QC metric;
- `for_image(fov)`: the same run with the histogram rows of one image only, to send to a worker
  process. Planes, masks, objects, pixel sizes and that image's statistics are read as from the
  whole run. What needs the rows of other images is a `RunInputsError`: `fovs()`,
  `resolve_request`, `repeat_groups` and other images' statistics. Resolve the request first;
- there is no `design()` (Spec ADR 0002 AR11
  (3)): `experiment_design.csv` is an output only, its SHA-256
  checked at `open` against the manifest's `experiment_design_sha256` but never read back; a
  brick takes the repeat groups from the description (`Fov.repeat_group`,
  `resolve_request`);
- **semantics of a published description** (every run has one, §0: an output folder without
  a published `morphobricks.toml` is refused at `open` with `DescriptionRequiredError`,
  `A_DESCRIPTION_REQUIRED`, before its manifest's version is read; a manifest of a version this
  release does not read is `RUN_FOLDER_VERSION`). `Fov.repeat_group`, `Fov.condition_id`, `Fov.technical_repeat_id` (the canonical
  IDs, added beside the unchanged `Fov.key`, whose condition, repeat and technical repeat stay
  the source folder labels: owner decision Q8, experiment-v1 §3.4), `Fov.channel_ids` (the
  canonical channel ID of each C index, as the unit declares them; a unit whose channel count
  is not the image's, or folders that name no declared unit, is a `RunInputsError`: nothing is
  guessed) and `Fov.image_type` (the unit's declared type, `"rgb"` or
  `"channels"` for a unit that declares none, experiment-v1 §4.4b; from the published
  description only, never from a header, and never None on a `Fov` of `fovs()`).
  `CANONICAL_ID_COLUMNS` (`repeat_group`, `condition_id`, `technical_repeat_id`) are the names
  under which every brick writes these IDs, right after `position_id`, in each of its FOV-level
  and object-level tables (owner decision 114 of 9 December 2026), so that one brick's table
  reaches MorphoCoverage, which pairs repeats by `repeat_group` and names conditions by
  `condition_id`; `canonical_ids(fov)` gives them, in that order, for a `Fov` or a
  `FovSelection`, and raises `RunInputsError` naming the image when one is missing (a `Fov`
  built by hand): nothing is filled from a folder label. Each position
  carries its own unit's type, through `FovIdentity` (`fov_identity`), the one source of
  `Fov.image_type` and `FovSelection.image_type` alike. There is no run-wide image type
  and no `RunInputs.image_type()`; the manifest's `image_type` (§9, §13) is a record of the command line's review, not an input of a brick. `channel_index(fov, channel_id)` gives the C index, `ChannelNotFoundError` for a
  channel the image lacks (never a default). `references()` is the condition reference graph
  (condition ID to the ID it references, or `None`); `mask_semantics()` maps mask ID to
  `MaskSemantics(source_type, representation, source_channels)`; `mask_check_status(mask_id,
  fov)` is `checked` or `not yet checked`. `description()` reads the published
  `morphobricks.toml` again and returns it only if it is the file whose SHA-256 the run
  recorded (`RUN_FOLDER_STALE` otherwise, also at `open`); a draft, a file not named
  `morphobricks.toml` (`description_consume.read_published_description`) or a published file
  with an unconfirmed repeat is refused with `DraftRefusedError` (`A_DRAFT_REFUSED`). `read_mask`
  of a mask file the mask step has not checked (§15; `mask_representation.json`) is refused with
  `MaskUncheckedError` (`A_MASK_UNCHECKED`); the error classes carry the Spec code as `code`. `ChannelNotFoundError` is `A_SCOPE_INCOMPLETE`: one rule and one code for a channel that no image has and for one that some images lack, and its message names the image. `section_digests()` returns a copy of the manifest's `experiment_description.section_digests` (SHA-256 of the `conditions`, `channels`, `repeats` and `masks` sections; the published file is not read again). They are checked before any consumer sees them: reading the manifest refuses a record that does not hold exactly those four sections, each 64 lowercase hexadecimal digits, with `ManifestSectionDigestsError` (a `ManifestFormatError`, `code = "manifest_section_digests_malformed"`), and `open` recomputes the digests of the published description whose SHA-256 it checked and refuses any section recorded otherwise with `SectionDigestMismatchError` (a `RunInputsError`, `code = "manifest_section_digest_mismatch"`); each message starts with its code and names the field. The recorded digests are never filled in, repaired or replaced by the recomputed ones. `open` likewise recomputes `channel_coverage` from that description (`channel_plan.channel_coverage`) and refuses a manifest recording any other (a biological repeat missing, extra or with another entry) with `ChannelCoverageMismatchError` (a `RunInputsError`, `code = "manifest_channel_coverage_mismatch"`), naming the field and each repeat that differs; nothing is repaired. The unit records of `experiment_description.units` are checked the same way: reading the manifest refuses a record that is not an object with `repeat`, `condition` and `technical_repeat` (non-empty text), `channels` (a list of channel IDs) and `image_type_header_verified` (true or false), or with a field the writer does not write, with `ManifestUnitRecordError` (a `ManifestFormatError`, `code = "manifest_unit_record_malformed"`); `open` refuses a record that names no unit of the published description, a unit recorded twice or not at all, other `channels` or `channels_from` than the unit's, and a declared `rgb_header_override` recorded for a unit not declared `rgb`, missing for one declared `rgb` or other than the description's, with `UnitRecordMismatchError` (a `RunInputsError`, `code = "manifest_unit_record_mismatch"`). Each message names the unit record (`experiment_description.units[i]`) and the field; nothing is filled in or skipped.

- **The request resolver (resolver contract version 5.0: the major `RESOLVER_VERSION` 5 with `RESOLVER_CONTRACT_VERSION` (5, 0), owner decision R1, §16 *Resolver versions*; Spec ADR 0002
  "Resolver contract version 3" to "version 5", experiment-v1 §4.5b, ADR 0005 and ADR 0010).** `resolve_request(request)`
  is the one
  interpreter of a described run for an analysis, on every route (a brick's direct run and a run
  through MorphoFeature alike; `run_inputs_request`, `run_inputs_resolve`). A `Request` names
  canonical channel IDs, masks by ID with a role (`objects` or `region`) and, for a `binary`
  mask used as objects, the explicit `binary_mask_policy` (`connected_components`,
  experiment-v1 §4.5c), the planes (`plane`, one selection per (t, z), or `volume`, every Z of
  one t), the images it covers (`fov_subset`) and the Z planes it reads (`z_indices`; both in
  "Version 5" below), the consumer's `Capabilities` (`rgb_support`, `volume_support`,
  `parent_labels_support`, all False by default) and the explicit `device` (`cpu` or `cuda`; recorded, never chosen here). It returns
  an immutable, picklable `ResolvedRequest`: one `FovSelection` per image covered (the unchanged key,
  `repeat_group`, `condition_id`, `technical_repeat_id`, the unit's declared `image_type`
  (`rgb` or `channels`, the position's `Fov.image_type`), the C
  index of every requested channel **in that image** (`channel_indices`, `index_of`), the masks
  as `MaskSelection(mask_id, source_type, representation, role, check_status, conversion)` and
  the `PlaneSelection`s to read), the `refusals`, the `coverage` of every biological repeat per
  channel and mask (`full`, `partial`, `unavailable`; experiment-v1 §8) and the `Provenance`
  (the resolver version, the description's SHA-256 and section digests as the manifest recorded
  them, the request, `mask_conversions` and `fov_scope`). A refused request has no selections: no
  subset is taken. **Version 5:**
  - `Request.fov_subset` (Spec ADR 0002 AR12) is None, every image of the run, or a non-empty tuple
    of FOV keys exactly as `Fov.key` gives them. Only the user chooses them: the resolver and the
    bricks never build the list from what is missing. Everything is then about those images alone:
    the selections, the counts of every refusal, and the coverage (no row for a repeat without a
    chosen image). `RunInputs.open` still checks every file of the run. A key the run does not have
    is `A_FOV_NOT_IN_RUN` (`FovNotInRunError`), the only refusal then given, with no coverage and
    `fov_scope` None; a brick passes it on word for word.
  - `Request.z_indices` (Spec ADR 0010 VZ11, VC13) is None or a non-empty, strictly increasing tuple
    of `int` from 0 (no NumPy integer), only with `planes = "plane"`: that request selects exactly
    those Z planes of every time point of every image covered, and needs no `volume_support`. A Z
    plane an image does not have is `A_Z_INDEX_NOT_IN_IMAGE` (`ZIndexNotInImageError`), one per such
    image, with nothing selected. A `plane` request without it on a Z-stack is
    `A_VOLUME_NOT_SUPPORTED`, one per Z-stack: no plane is chosen for the consumer.
  - `Provenance.fov_scope` (`run_inputs_scope.FovScope`) says what was covered, for a refused request
    too. Its `as_record()` has the keys `fov_subset` (`all` or `explicit`), `selected`, `run_images`,
    `repeats` (`repeat_group`, `selected`, `run_images`), `selected_biological_repeats` (not the N of
    a comparison), `fovs`, `excluded`, `z_indices` and `scope_digest`, in that order. A brick writes
    it unchanged under `fov_scope` in its run record, sends the same `fov_subset` and `z_indices` in
    every request of one analysis, and reuses or adds to an output or a cache entry only when its
    `scope_digest` is the same. `resolver_part` (§21) writes it, so it is part of the entry's
    identity; the order in which the request names the images is not. `ENTRY_OUTPUT_EXISTS` says what
    each of the two outputs covers, with both modes and both digests.

  **Version 3 (Spec ADR 0005):** a `MaskRequest` is identified by `(mask_id, role)`, and
  a consumer sends one entry per use (each object set, each region or fraction use, a fraction
  being a `region`) without merging them; a mask ID may appear in any number of entries.
  Entries of one `(mask_id, role)` with the same conversion collapse into one `MaskSelection`,
  so `FovSelection.masks` holds one per `(mask_id, role)` in the order of its first entry (the
  `objects` one carries the conversion, the `region` one none); `A_SCOPE_INCOMPLETE`,
  `A_MASK_UNCHECKED` and the coverage are computed once per mask ID. The same mask ID requested
  as `objects` with two different conversions (a policy and none count as two) is the one
  `ValueError` `{mask_id!r} is requested as objects with two different conversions ({a!r} and
  {b!r}); one run converts a mask at most one way`, `a` and `b` in request order. `Provenance.mask_conversions` holds one
  `MaskConversion(mask_id, conversion, connectivity, labeller)` per mask ID whose selection has
  a conversion, in request order (none for a refused request): `connected_components` with
  `connectivity` 8 and `labeller` `morphobricks_preprocessing.RunInputs.read_objects`, or
  `parent_labels_as_area` with both None. `MaskConversion.as_record()` is the record
  `{"mask_id", "conversion", "connectivity", "labeller"}` in that key order, which every consumer
  copies as is under `mask_conversions` in its run record. A `binary_mask_policy` on a position
  with more than one Z plane is `A_VOLUME_NOT_SUPPORTED` (one refusal per such position, naming
  it), for a `plane` or a `volume` request, with or without `volume_support`; the labeller
  labels 2-D planes only. Consumers accept exactly the resolver versions they support (`{5}`),
  checked with normalization's `contracts.refuse_resolver_version` (Spec ADR 0005 BM10). Every
  applicable refusal is reported, each a `Refusal(code, subject, message, files)`:
  `A_SCOPE_INCOMPLETE` for a channel or mask some or all images lack ("present in k of n
  images", k may be 0, and the message then gives the names these images do have; an undeclared mask ID is 0 of n), `A_MASK_UNCHECKED` ("k of n
  files"), `A_MASK_NOT_INSTANCES` (a `binary` mask as objects without the policy, and a
  `parent_labels` mask as objects always, with or without `parent_labels_support`: it is never
  split, relabelled or converted, and the message offers no policy; built by
  `mask_rules.refuse_not_instances`, the one constructor of the code, which
  `masks.check_object_set` also raises for an in-memory object set that is not a plain integer
  `numpy.ndarray`), `A_RGB_NOT_SUPPORTED` (`rgb` units without `rgb_support`) and
  `A_VOLUME_NOT_SUPPORTED` (`VolumeNotSupportedError`, the resolver contract's own code: a
  volume without `volume_support`, then a Z-stack asked for as planes without `z_indices`, then a
  conversion of a Z-stack; built only by `run_inputs_refusals.volume_refusals`), and last
  `A_Z_INDEX_NOT_IN_IMAGE` (`run_inputs_refusals.z_index_refusals`). `ResolvedRequest.require()` returns the selections or raises the first
  refusal's error class with every refusal in its text. The resolver reads the manifest, the
  published description and `mask_representation.json` only (both read on every call; the
  parse of the same bytes is reused, by content, so a file rewritten since is parsed again): no
  pixel, no kernel, no brick,
  CellPatcher or provider import (a test scans its modules), and it writes nothing. It converts
  nothing: a recorded policy comes back as `MaskSelection.conversion` and in the record, and
  `read_objects` (a reading module, not the resolver) applies it on every route, so all routes
  give the same objects. A
  `parent_labels` mask in the role `region` comes back with `representation = "parent_labels"`
  and, for a consumer without `parent_labels_support`, `conversion = "parent_labels_as_area"`
  (`PARENT_LABELS_AS_AREA`): that consumer reads every non-zero pixel as inside and 0 as outside,
  records the marker with the mask ID in its run provenance or output and shows it to the user
  ("`Mito`: parent_labels used as an area; grouping not kept"); with the capability it comes back
  with no conversion and the consumer reads the groups. The
  `device` is checked for its spelling only and recorded in the provenance; the consumer refuses
  `cuda` without a GPU and never switches. A malformed request (a channel ID twice, one mask ID
  as objects with two conversions, an unknown role,
  policy, plane kind or device, a malformed `fov_subset` or `z_indices`, a policy on a mask that is not `binary` or in a `region` role
  (on a `parent_labels` mask the message says it is never converted),
  channels or masks not a tuple of `str` IDs or of `MaskRequest`, a capability that is not a
  `bool`) is a `ValueError`, not a refusal. Every run the resolver sees is described: a run
  without a published description is refused by `open` with `A_DESCRIPTION_REQUIRED` (§0;
  `DescriptionRequiredError`, the resolver contract's other own code, MorphoBricks-Spec ADR 0002
  AR10, AR11 (1)), so there is no undescribed path.

A `RunInputs` is picklable, so worker processes can use it.
`morphobricks_preprocessing.testing.make_clean_run(folder, ...)` writes a tiny experiment of
named-axis OME-TIFFs (optionally with masks), publishes its description
(`testing.clean_description`: conditions `ctrl` and `drug`, one repeat `rep1`, channels `ch1`..,
one `instances` mask per mask type, or the representation given with
`mask_types={type: representation}`; `design=True` makes `ctrl` the reference of `drug`), and
runs preprocessing and, with masks, the mask step: a described run, for the bricks' tests.
`make_clean_run(folder, description=<bytes, text or Description>)` (also `testing.make_described_run`)
writes instead the tree a published experiment description declares (`image_count` tiny images per
member, `rgb` units as RGB colour, one mask per image for each declared mask ID in `mask_types`;
`make_described_run(..., masks=IDS, mask_images=PATHS)` writes the masks for the named images only,
a declared subset as `testing.described_images(description)` lists them, for a run with partial
masks such as Spec `v09` on 2 of 6; nothing is chosen at random, and a path outside
the tree, an empty subset or a subset without masks is a `ValueError` before anything is written),
publishes the bytes as `morphobricks.toml`, runs preprocessing and the mask step, and returns
the same `CleanRun` with `description` set; setting `axes`, `shape`, `pixel_size`, `design` or
`seed` to other than its default is then a `ValueError`. Tested for the Spec fixtures `v03 v08 v09 v13 v28 v30 v33 v34`.

**A stopped run.** A run that preprocessing stops (for example Spec fixture `v29`,
`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`) publishes no `run_manifest.json`, and its refusal is only in
its report (§9.2), which bricks never read. `RunInputs.open` reads it for them
(`run_inputs_stopped.stopped_run_refusal`, the one reader of the report on the bricks' side), only
when the output folder holds no `run_manifest.json`, before anything else of the run is read and
before any image or mask is opened:

- the final report of a `run` step (`report_version` `"1"`, `step` `"run"`, `status`
  `"stopped"`, `provisional` false) raises `RunStoppedError`, a `RunInputsError` with
  `code = "RUN_FOLDER_STOPPED"` (the `RUN_FOLDER_*` family that Spec ADR 0007, accepted on
  30 November 2026, gives the folder states `open` refuses, §21; a runtime code outside
  experiment-v1 §8). Its public attribute `issues` is the stopped run's **error** issues
  (`ValidationIssue`), in the report's order, each with its `code`, `message`, `paths` (in the
  report's order) and `action` (the suggested action) exactly as the report records them:
  written back with the report's own serialiser, each is byte-equal to the report's entry.
  Nothing is sorted, trimmed, translated or filled in; warnings are not carried. The message
  starts with `RUN_FOLDER_STOPPED: ` and names the output folder, the errors' codes and the
  first error. A brick passes the refusal on unchanged (Spec ADR 0005 propagation rule) and
  never reads the report itself;
- a report that cannot be read (not UTF-8, not JSON, a key given twice, `NaN`), that is not of
  the shape report version 1 writes (`step`, `status`, `provisional`, and `issues` as objects with
  exactly `code`, `severity`, `message`, `paths`, `action`, all text but `paths`, a list of text,
  and `severity` `error` or `warning`), or that says the run stopped without recording an error
  raises `RunReportUnreadableError`, a `RunInputsError` with
  `code = "RUN_FOLDER_REPORT_UNREADABLE"` and the public attribute `path` (the report file, also
  named in the message). Nothing is guessed from such a file;
- a report of another `report_version` (text) is `RUN_FOLDER_VERSION` (§21; the owner's answer to
  Spec ADR 0007 question 8, 30 November 2026), naming the report file;
- no report, the report of `check` (always `stopped`), a provisional report (a run killed, or
  still reading, after its header checks) and a `written` report are `RUN_FOLDER_NOT_A_RUN`
  (§21).

A folder that holds a manifest is opened as above, whatever its report says: a stopped run keeps
the last good generation (§9.2), so `open` reads that generation and refuses it, if at all, with
the refusals above (stale files, `A_DRAFT_REFUSED`, ...), never with `RUN_FOLDER_STOPPED`. Both
errors are exported at the package's top level and are picklable with their attributes.

**The pinned surface.** `tests/test_brick_api_surface.py` pins, by name and type, what the
consuming bricks use: `RunInputs`'s public methods and their signatures (`open` with
`verify_content`, `fovs`, `pixel_sizes`, `read_plane`, `read_image`, `plane_shape`,
`read_window`, `window_reader`, `window_cache_plan`, `mask_types`, `read_mask`,
`read_mask_window`, `read_mask_volume`, `mask_window_plan`, `mask_read_memory`, `read_objects`, `objects_read_plan`,
`histograms`, `image_qc`, `require_plane_statistics`, `for_image`,
`description`, `section_digests`, `images_without_header_channel_names`, `channel_index`,
`references`, `mask_semantics`, `mask_check_status`, `require_checked`, `resolve_request`,
`check_consumer` and `check_consumer_file` (Spec ADR 0010 VC10, §9.6), `report_findings` (§9.5),
`repeat_groups` (Spec ADR 0012), and the Spec ADR 0005 helpers `binary_to_instances`,
`classes_to_binary`, `tissue_to_cores` (§15.2), `he_tissue_mask` and `preview_he_tissue_mask` (§15.3)), its two
properties `files` (the manifest entries) and `projection`, and no other public name (there is
no `design` and no `image_type`); the fields and types of `Fov`, `RunInputs`, the resolver's records (`Request`, `MaskRequest`, `Capabilities`, `ResolvedRequest`,
`FovSelection`, `MaskSelection`, `PlaneSelection`, `Provenance`, `MaskConversion`, `Refusal`,
`RepeatCoverage`), `ObjectsReadPlan`, `CleanRun`, `MaskConversionResult` and `ConvertedMask`;
`RESOLVER_VERSION` and `RESOLVER_CONTRACT_VERSION`; the signatures of `make_described_run`, `make_clean_run` and
`described_images`, and those of the Spec ADR 0005 helpers (`masks.binary.label_binary`,
`masks.check_object_set`, `mask_rules.refuse_not_instances`, `refuse_binary_values`,
`check_binary_values`, `mask_conversion.check_class_image`, `mask_lineage.content_sha256`,
`run_inputs_refusals.volume_refusals`); the exported error classes; `RunMode`'s fields and
`RunResult.workers`; and the root export `histogram_metrics`. A change to any of them changes
that test, this section and the CHANGELOG together.

### 9.2 Modes, recorded inputs, lock and report

| Topic | Rule |
|---|---|
| Modes | `run_experiment(mode=...)` (`"restart"`, `"full"` or a `RunMode`), CLI `--mode`: `restart` (default) reuses the rows whose `RowKey` is unchanged and that the installed versions computed (§9) and reads new or changed files; `full` recomputes every row and check and reuses no row. Both keep the user's confirmations (axis and mask-axis statements, stated calibration, image type) and publish only on success; a failed or stopped run leaves the last good run intact. |
| Files a run replaces or removes | Only `plane_histograms.parquet`, `image_qc.csv` (§19), `run_manifest.json`, `experiment_design.csv` (when the run has a design), the report files (`discovery_report.json`, `discovery_report.txt`, `report.html` with `report_findings.json`, §9.5), the execution record `run_execution.json` (owner decision 51: workers, cap, memory basis and why the default read one image at a time; it names its generation's `manifest_sha256`, is never in the manifest; preprocessing reads its report limits again, §14.1a, and no other brick reads it), `mask_relationships.json`, an earlier run's schema version 5 `plane_histograms.csv` (removed at publication, reported as removed; Spec ADR 0008), the publication folder `.publish` and the staging folder `.staging` (§9.4); never `calibration.csv` (§9.3). `mask_relationships.json` is removed by a `full` run and by a `restart` whose masks entry (§9) differs from the earlier run's (or when no readable earlier manifest records it). Source images, masks and anything else are never touched. |
| A folder, or anything else that is not a file (a named pipe), at `run_manifest.json` | Never removed or replaced (it is not one this brick writes). `run` (and `run_experiment`, `plan_preprocessing`) refuses it before anything is written, not even the lock, the report, the command line's `--log` or the removal of a stale lock (`run_manifest_not_a_file`, an error naming the folder, a run bound to an earlier generation included; a folder that appears there while a run holds the lock is `earlier_run_changed` for a bound run, and `run_manifest_not_a_file` when it appears before the publication: nothing is published). Readers take it as an unreadable manifest, as a corrupt one (`read_manifest` and `RunInputs.open` raise `ManifestFormatError`; `masks`, `convert` and the recorded inputs find no earlier run), never a raw `IsADirectoryError`. |
| A run made by a newer preprocessing (Spec ADR 0007 A14, Q-A14; owner, 16 and 17 December 2026) | `run` (and `run_experiment`, `plan_preprocessing`) and the mask step (`masks`, `validate_masks`, `prepare_mask_step`) refuse an output folder whose `run_manifest.json` records a later `manifest_version` (a whole number, written as text, above the one written), before anything is read or written, not even the lock or the command line's `--log`. The error is `RUN_FOLDER_VERSION` with A14's message for a newer run (`run_folder_errors.run_folder_version_newer`): `RUN_FOLDER_VERSION: {path} was written by a newer preprocessing (run manifest version {found}; this one, {release}, reads 8). Update first: install the current release of the MorphoBricks tool you are using, which brings its own preprocessing. Do not run preprocessing {release} into this folder: it would replace the newer run. Nothing was read or written.` Only `manifest_version` is read, so a manifest of a later version is understood; the preprocessing release a run records (`versions`) is not compared to refuse a run (owner, 17 December 2026); it only decides whether rows are reused (§9). A `manifest_version` that is not a whole number, and a manifest that is not a JSON object, are left to the readers (`run/newer_run.py`). An older one is replaced by the new run, with the **warning** `RUN_FOLDER_VERSION` (`older_run_issues`): the message names both versions and says that the axes, excluded images, masks folder and settings of that run are not taken over, and the action what to give again. The folder check gives it, so `check`, `run`, `masks`, the notebook and the report hold it; `declare-masks` prints it. |
| Recorded inputs | One output folder belongs to one experiment. An input not given is taken from the earlier run's manifest: experiment root, axis mapping with the per-file plain-stack confirmations at their recorded fingerprints (a new or changed plain stack must be confirmed again), exclusions, masks folder and mask-axis statements (statements given are added per mask type), image type, bins (not across pixel types), histogram and intensity settings, `missing_as_singleton`, `verify_content`; the stated calibration is the output folder's `calibration.csv` (§9.3). A value given that differs is used and reported as a change with its effect (rows recomputed, or none); for the calibration, `calibration.csv` added, edited or removed since the earlier run read it (`calibration`, "no row is affected; the pixel sizes of N images change"). Masks are dropped only with `masks_folder=False` / `--no-masks`, which also drops the mask-axis statements recorded for the masks folder's masks (those of OME-Zarr label images are kept); a masks folder given that differs from the recorded one drops them the same way, so each plain stack of the new folder is `mask_not_2d` until its axes are stated again, even for a mask type of the same name, and the `masks_folder` change names the statements dropped; exclusions are cleared with `exclude=[]` / `--no-exclude`. The lab-tool links (§9 `lab_links`) are not a recorded input: they belong to the run they are given to, so a run not given them records none, and they are never listed as a change. A manifest of a version this release does not read gives nothing. |
| Experiment root | `run_experiment(experiment_root=None, output_folder=...)` and CLI `run --output FOLDER` use the recorded experiment root; without one, `ValueError` (API) or `experiment_not_recorded` (CLI). Another root than the recorded one is a change: every row is read again, and the recorded plain-stack confirmations are not applied there (each plain stack must be confirmed again). |
| `masks` command | Uses the recorded inputs the same way: the experiment argument is optional when `--output` holds a run manifest recording it (`experiment_not_recorded` otherwise), and the masks folder, mask-axis statements and exclusions are the recorded ones unless given (`--no-exclude` clears the exclusions). A value given that differs is used for that scan and printed as a change; the manifest is not changed (the next run records only what it is given). The pairing with the recorded inputs, the scan and the write under the lock are `run.mask_step.prepare_mask_step(experiment_root, output_folder, exclude=, masks_folder=, mask_axes=)` (a `MaskStep`: the preflight, the output folder, the input changes, the blocking issues, or the `experiment_not_recorded` refusal) and `run.mask_step.describe_masks(step, thresholds=, progress=)` (a `MaskStepResult`: the report and the file written, or the `output_locked` refusal with no mask read and nothing written: the lock is taken before the first mask is read and held to the write; `ValueError` for masks whose pixels cannot be used), shared with the notebook; the command only prints their results. |
| Axis roles | `mapping=None` uses the recorded roles; without any, the run stops with `axes_not_confirmed`. CLI `--axes` is needed for the first run of an experiment with plain stacks and for plain stacks that are new or changed; when every readable image names all its axes (`header_axes`) and the suggested mapping gives each a role, the first run uses those roles. `convert` always needs `--axes` (§17). |
| Lock | `.morphobricks-preprocessing.lock` in the output folder, created with `O_CREAT \| O_EXCL`, JSON `host`, `pid`, `started_at`; held by `run`, by `check` while it writes its report, by `masks` from before its first mask read to the write of `mask_relationships.json` (a locked folder is refused before any mask is read), by `calibrate` and `write_calibration` while they change `calibration.csv`, by `describe`'s writes of the draft and the published description, by `declare-masks`, and by the notebook's writes; removed on every exit, and removed when the lock file cannot be written. A second run is refused with `output_locked`, naming the holder, and writes nothing; when the holder is a process on this computer that is no longer running (POSIX), the message says the lock looks stale and how to remove it, and the lock is kept. `remove_stale_lock(output)` / `--remove-stale-lock` (every command) removes a lock only on that request, never one of a process still running on the same computer (checked on POSIX). Not written inside the experiment. The lock is not part of the manifest. |
| Report | `discovery_report.json` (report version 1) and `discovery_report.txt`, written on every run that holds the lock, also when it stops: `step` (`run` or `check`), `status` (`stopped` or `written`; `check` is always `stopped`), `provisional` (true for the report written after the header checks, before any pixel is read), `manifest_sha256` (the manifest published with it; null unless `written`), `experiment_root` and `experiment_root_changed`, `conversion` (for a tree of named-axis copies, §17: `record`, `sha256`, `source_root`; null otherwise), `output_folder`, `masks_folder`, `excluded`, `groups` (labels, position identifiers, image counts), `channels`, `channel_names`, `images` (per image `axes`, `roles`, `axes_from`, `pixel_sizes` by role with unit and source, `header`, `stated` or `pixels`, for every role known, also when X or Y is not, or `"uncalibrated"` when no role is known; a reader counts the pixel size as known only with both an X and a Y entry), `calibration` (`file`, `sha256` and the `statements`), `design`, `repeat_groups`, `image_type`, `masks` (per type paired masks and images without one; unpaired and ambiguous masks; and, only when an OME-Zarr label image has chunks with no file, `missing_chunks`: per label image `missing`, `chunks` and `fill_value`, null for an array without one, #739, also a line of `discovery_report.txt`, of *Masks* in `report.html` and of `report.run_summary`, never an issue), `frame_intervals` (#749; only when some image is read with a T role: `tolerance` 0.01 (images and conditions are compared within it), `regularity_tolerance` 0.05 and, per readable image, `frames` (1 for an image without T), `seconds` (the time between frames, or null when none is recorded), `source` (`OME TimeIncrement`, `ImageJ finterval`, `OME-NGFF scale`, or `OME Plane DeltaT (mean)` when only an OME-TIFF's plane times give it; null with no time), `delta_t` (`shortest`, `mean`, `longest` seconds between consecutive frames from OME `Plane` `DeltaT` of channel 0 and depth 0, or null) `regular` (every step within `regularity_tolerance` of the mean step; null without `DeltaT`) and `step_agrees` (a stated step and the mean `DeltaT` agree within `tolerance`; null unless both exist); also a line of `discovery_report.txt` and a table of *What was read from the files?* in `report.html`), `z_steps` (#750; only when some image is read with more than one plane along Z: `tolerance` 0.01, `even_tolerance` 0.05 and, per such image, `planes`, `micrometers` (the recorded Z step, or null), `source` (`header`, `stated` or null), `positions` (`shortest`, `mean` and `longest` distance between consecutive planes from OME `Plane` `PositionZ` of channel 0 and time point 0, and `in_micrometers`, false when the file gives them no length unit; or null), `evenly_spaced` (every distance within `even_tolerance` of the mean; null without positions) and `step_agrees` (the step and the mean distance agree within `tolerance`; null unless both are known in micrometres); the positions never give a Z step; also lines of `discovery_report.txt` and a table of *What was read from the files?*), `illumination` (only in the report of a run that reached its rows; the light check, `version` 2 of its definition; `version` 1 assessed no group of under 30 images ([design](../developer/design/illumination-check.md)): its `settings` and, in `groups`, one entry per biological repeat, channel and image size (`repeat_group`, `channel`, `size` as Y and X, `images`, `images_sha256` of their paths, and `images_used` when they were compared) with `status` `assessed` or `not_assessed` (then a `reason`: `few_images`, `colour_images`, `z_stacks`, `small_images`, `images_not_read`, `mostly_zero_images`, `zero_area`, `same_scene` or `no_light`), and for an assessed one `darkest_corner`, `uneven`, `shadow`, `shadow_limit`, `shadow_area` and `shadow_depth` (with 10 to 29 images only uneven light is judged, by a stricter limit: `shadow`, `shadow_area` and `shadow_depth` are then null), with a `picture` of 64 x 64 pixels (`png`, and `low` and `high`, what its black and white stand for); also lines of `discovery_report.txt` and a card of `report.html`; an observation, never an issue), `slices_and_time` (only with a kept Z-stack or a film; `version` 1: `slices`, per Z-stack and channel the `signal` of every slice (99.8th percentile minus median), and the shares of pixels at the highest value (`high`) and cut off at 0 (`zero`), or null when all are under 0.1 % or not counted, one text of values per time point; `moved`, per film and channel how far each time point lies from the first, as a share of the side of the image, `-` where not measured; `repeated`, per film the time points equal to an earlier one, both from 0), `stack_sums` (only when every image is a kept Z-stack, all with the same number of slices; per Z-stack whose slices could be added up within the memory limit, the sum of the slices at the middle time point: `summary`, the values of its histogram as in §7.1's image summary, and `qc`, per channel the measures of `image_qc.csv`; for the page only, not a row of any table), `acquisition_times` (per image the time in its header: OME `AcquisitionDate`, else TIFF `DateTime`; only when a file holds one), `mode`, `reused`, `recomputed` (file: reason), `removed`, `resumed` (files whose rows an interrupted run had staged, reused without reading their pixels, §9.4), `staged_discarded` (file: why its staged rows were not reused), `replaced` (file: what happened), `input_changes`, `unreadable_planes` (image: every failed plane of an image whose pixels could not be read, in sorted order of the images; the `unreadable_planes` error names at most 20 per image), `issues` (code, severity, message, paths, action). For people only: bricks never read it; a brick gets a stopped run's error issues from `RunInputs.open` (`RunStoppedError`, §9.1), the one reader of the report for the bricks. A published report is part of the run's generation (§9.4). |
| `check` | The same step stopped after the report; it writes the report only (`run.check_step.write_check_report`; no design template: `experiment_design.csv` is derived by the run, §12). The command line's `check` refuses an output folder without a published description first (§0). It judges the roles given with `--axes` (`validate_dataset(axes=...)`), else those confirmed for the earlier run in the output folder, as the next `run` takes them, else those the headers suggest; they are read by the run's own rule and refused as `run` refuses them (#914). Without roles it still reports, as `run` does, a described image whose header states another number of channels and an acquisition whose images are all left out (damaged or excluded). Images that `run` refuses at its default memory limit (`plane_over_memory_limit`, `compression_not_bounded`) are warnings here, since `run` takes another limit. The notebook's **Check folder** writes the same report with the same functions (`run.check_step.suggested_review`, `write_check_report`): it is the first step of describing the experiment, so it runs before *Check and save*; nothing when an embedding brick hides the output folder (`folder_step(show_output=False)`). |
| Exit status | Every command (`check`, `run`, `masks`, `calibrate`, `describe`, `convert`, `convert-mask`, `tissue-mask`, `declare-masks`, `settings`, `example`) exits with status 1 when it prints an error and 0 otherwise; warnings never change it, with one exception: `run` exits with 3 when it completed without damaged images (`damaged_images_left_out`, §5). Options argparse cannot read exit with 2. `check`, `run` and `masks` exit with 1 on `A_DESCRIPTION_REQUIRED` (§0). `check` exits with 1 on every error it reports: the preflight's, the axis check's and a refused write of its report (`output_locked`, `output_inside_masks`). |
| Notebook | Step 3 offers the mode (`restart`, `full`) with its effect, and lists before the run the inputs that differ from the recorded ones with their effect (`run.planned.planned_changes(given, output_folder, *, calibration=None)`, from `resolve_inputs` and `calibration_change`: the changes the run then reports). After a run it names the mode, the files replaced and the input changes, and shows the report; a stopped run says what it wrote. A refusal `output_locked` (check, run or a stated size) shows the holder (computer, process ID, start time) and a **Remove the lock of a stopped run** button: `remove_stale_lock` only on that click, never the lock of a process still running on the same computer; on Google Drive one session per output folder. |
| Notebook masks | Step 1 has an optional masks folder; **Check folder** pairs it with `preflight(masks_folder=, mask_axes=)`, the masks folder and statements being those the run would use (`run.planned.planned_masks`, from `resolve_inputs`: given, else recorded). The **Masks** card shows each mask type (`mask_review.mask_type_rows`), the images without one and the masks' issues (`masks.issues`, and `mask_checks.mask_issues` once the roles are confirmed, as `run`). Mask axes are asked per type only where needed (`mask_review.mask_axes_questions`: `mask_not_2d`, `invalid_mask_axes`, `mask_axes_contradict_header`, and `mask_planes_mismatch` of 2-D masks, answered `YX`), with only the statements `masks.stated.mask_roles` accepts for every mask of the type; nothing is preselected or applied until **Check the masks** (`run.preflight.remasked`, which keeps the other answers). The run is given the same `masks_folder` and `mask_axes`; a masks folder not given reuses the recorded one, and **Drop the recorded masks** gives `masks_folder=False`. Step 3 is gated on masks without errors and on a pairing that matches the masks folder and statements chosen. `folder_step(show_output=False)` shows neither and pairs no masks folder. The mask step (`mask_relationships.json`) is step 3's **Describe the masks** (next row). |
| Notebook mask step | Step 3's **Describe the masks (optional)** card. Its button is enabled when step 1's output folder holds a run manifest that recorded masks (`run.mask_step.recorded_masks(output_folder)`, a `RecordedMasks` from the manifest's `experiment_root`, `written_at` and `masks` keys): after a run in this session, or for an earlier run in a reopened notebook. The help line names the run it describes (output folder, when written, experiment folder, masks folder and mask types). The output folder is the one step 1 shows (default: next to the experiment folder); the experiment folder typed in step 1 only locates it, and the recorded one is read. A click runs the `masks` command's step with the run's recorded inputs (`prepare_mask_step(None, output_folder)`, the path the CLI's `masks --output` takes: experiment folder, masks folder, mask-axis statements, exclusions) and the default thresholds (the notebook offers no threshold; the command line's options change them), with a progress bar per image, then `describe_masks`, which reads the masks and writes `mask_relationships.json` holding the lock throughout. The card shows the mask types, the relationships with their counts (`mask_text.mask_type_rows`, `mask_relationship_rows`), masks of the same objects and the hierarchy (`mask_hierarchy_lines`), labelled as suggestions to check, and the path written. The *Mask* and *Declared kind* columns come from the published description the masks were checked against, read under the lock (`MaskStepResult.description`, issue #550), never from the notebook's unsaved answers. A file refused on its own (`R_MASK_CONTRADICTS_REPRESENTATION`, in `MaskStepResult.issues`) leaves the report written without it: the card is then amber, says how many mask files were refused and that they stay `not yet checked`, and lists each refusal with its message (issue #551). A refused step changes nothing: `experiment_not_recorded`, errors found since the run (an experiment or masks folder moved or removed, a mask changed; shown with their messages), no masks, masks that cannot be used (a red card), and `output_locked` (the lock card with **Remove the lock of a stopped run**). A new run clears the card. `folder_step(show_output=False)` hides the card; the pinned embedding API is unchanged (the click handler is private). |
| Notebook restore (owner decisions of 25 November 2026) | Every notebook **Check folder** whose headers are bound to fingerprints also writes `check_headers.json` (record `morphobricks-preprocessing check headers`, format 1; under the lock, after the report): `experiment_root` (resolved), `written_at`, `versions` (`package_versions()` and zarr's, or `absent`) and, per analysed image whose fingerprint held while its header was read, that fingerprint and every field of `TiffMetadata` and its `PhysicalSizes` by name (`check_record`). When the output folder is set and no check is on screen, the notebook restores the folder's earlier work (`notebook_restore`): only for the experiment folder the record or the run manifest records (an empty box is filled from it; another folder restores nothing; a record and a manifest naming different folders restore nothing). The folder boxes are read once typed (`continuous_update=False`). Once the user answers, confirms, saves or runs, the restored state is theirs and another output folder no longer clears it. The check runs as Check folder runs it with `preflight(..., recorded=...)`: an image whose fingerprint now equals the recorded one keeps its recorded header (`Preflight.headers_reused`); every other image's header is read. The header of a file that did not open, or that other files can change, is always read again (`TiffMetadata.read_with_others`: an OME-TIFF header that names another file, a Micro-Manager file; issue #733). A record of another root, other versions, other header fields or format, or that cannot be read reuses nothing, and the message says why. Not reused: mask headers, the conversion record and the projection marker of each TIFF (`projection_record_missing`), which the check reads as always. The draft, the published description and the run's recorded inputs are read by the existing paths; nothing is confirmed. A run is shown as finished only when its manifest's `experiment_description.sha256` is the published file's now (unchanged since the folders were checked), its `experiment_root` is the folder, its files are exactly the images analysed now with their recorded fingerprints, and `RunInputs.open(output)` opens it (its refusal is shown otherwise; `earlier_work.run_mismatch`); its output folder is then `PreprocessingNotebook.restored_run`, which the combined notebook's cell 4 opens through `RunInputs`. *Start fresh* writes and deletes nothing. A restore writes what Check folder writes (the report and the record). |

### 9.3 Calibration (`calibration.csv`)

| Topic | Rule |
|---|---|
| Source per axis | For X, Y and Z, an image's size comes from its header (`header`) or from a statement in the output folder's `calibration.csv` (`stated`, or `pixels`: deliberately uncalibrated). The time step comes from the header only. An axis with neither is uncalibrated: no value, no source, never a default. A Z or T size is recorded only for an image whose roles include Z or T: a max projection's header may still give the z-step of its stack, and that is not a size of the projection (a singleton role of an axis the file lacks, `missing_as_singleton`, does not count). |
| File | UTF-8 CSV, columns `target,axis,size,unit`, one statement per line. `target`: `.` for the whole experiment, or a folder (a condition or a repeat) or an image, relative to the experiment folder with `/`, compared exactly (backslashes, a leading `./` and a trailing `/` are normalised; an absolute path, a drive, or an empty, `.` or `..` component elsewhere is refused). `axis`: `X`, `Y` or `Z`. `size`: a positive finite number in plain ASCII decimal notation (`0.65`, `1e-3`; not `0,65` or `1_0`); empty with the unit `pixels`. `unit`: a length unit of decision D-a2 in any spelling `space_unit` reads (written back as its OME-NGFF name), or `pixels`. The reader (`read_calibration`) is strict: other columns, a value missing or extra, outer whitespace, a target outside the experiment folder, an unknown axis or unit, a size that is not a positive number or not a positive finite length in micrometres once converted (`1e308 m`), or two statements for one target and axis are refused naming the line (`CalibrationFormatError`). A UTF-8 byte-order mark and Windows line endings are read. |
| Precedence | The most specific statement covering an image applies: the image's own, then the deepest folder's, then the whole experiment's. Statements are per role: Y and X are stated and recorded on their own, and nothing exchanges them. |
| Writing | A run reads `calibration.csv` and never writes, replaces or removes it, so it survives `full`, stopped and failed runs. The user writes it by hand, with `write_calibration(calibration, output_folder)` (holding the output folder's lock; `OutputLockedError` while a run holds it) or with the CLI `calibrate` (`--size TARGET AXES SIZE UNIT`, `--pixels TARGET AXES`, `--remove TARGET AXES`; without them it prints the statements), which reads, changes and writes the file under the lock (`run.calibrate.update_calibration`), so two changes never overwrite each other. Neither writes inside the experiment: the output folder is checked against the experiment given (`calibrate EXP --output FOLDER`, `experiment_root=` of both writers), else the one the run in the output folder recorded, before the folder is created, locked or read; the experiment folder itself or a folder inside it (links followed) is `output_inside_experiment` (`OutputInsideExperimentError`, a `ValueError` with that `code`, from the writers). Without an experiment given and without a run in the output folder no experiment is known, and the folder is used as given (it is not refused, for existing command lines); the CLI `calibrate` then prints one line on stderr, `Note: no experiment was given and none is recorded in <output folder>, so it was not checked that the output folder is outside the experiment (give the experiment folder to check it).`, and the writers (which take `experiment_root=None`) say nothing. |
| Checks | `calibration_unreadable` (error: the file cannot be read; left as it is); `calibration_target_not_found` (error: a target that is neither a folder nor an image of the experiment, excluded images included); `calibration_differs_from_header` (warning, naming each image and axis with both sizes: a stated size not the header's by the D-a rule, or `pixels` where the header gives a size; z-steps only for images with more than one depth slice; the stated size is used); `calibration_axis_absent` (warning: a statement covers images without that axis, for example a Z size for the whole experiment with 2D images; the images are named, and the size is not recorded for them). The §11 pixel-size checks run on the resolved sizes; a header size in an unsupported unit is not reported on an axis that is stated. `check` and the notebook's folder check (`preflight`) use the same sizes. |
| Notebook | Step 1's **Pixel sizes** card shows each image's X, Y, Z and T sizes with their source (`header`, `stated`, `pixels`, or uncalibrated) and states or removes statements per target, axes and unit with `calibration_entry` and `update_calibration` (under the lock; no second rule set), then reads the file again (`run.preflight.recalibrated`) without resetting the answers given. Before the axis roles are confirmed it shows the sizes the folder check found; after, those fitted to the confirmed roles (`run.preflight.fit_calibration`: no Z or T size for an image without that axis), as the run records them. The calibration messages are shown on the card. |
| Recording | Each manifest entry's `pixel_sizes` records the resolved sizes with their source (§9); the manifest records `calibration_sha256`; the report shows each image's sources and the statements, and its text counts the Z and T sizes of the images with that axis. Changing the calibration recomputes no row: the next `restart` records the new sizes, reuses every row and names the change (§9.2). `RunInputs` refuses a `calibration.csv` changed, removed or added since the run (`RUN_FOLDER_STALE`). |

When an image has no X or Y size in a length unit (none known, or stated in pixels), the run
report has one warning, `W_AXIS_UNCALIBRATED` (Spec ADR 0010 VZ30): how many images lack each axis,
every such image, and the fix (state the size in `calibration.csv` and run again). It is the
`checks` object of the run manifest (§9) in words, and it blocks nothing. The report page shows it
as its card *Give the pixel size*, or as one plain line when the images are stated in pixels; the
notebook, when there is nothing else, as *no problems found, no pixel size in micrometres*. The terminal shows it before the other messages and names the first
three images only; the reports name every one. `check` says in one line how many images have no size
in micrometres, so that it can be stated before the run.

When a run holds plane images and volumes, the report, the terminal and `check` give one warning,
`W_MIXED_PLANES_AND_VOLUMES` (Spec ADR 0010 VZ31): how many of each, the conditions, biological
repeats and imaging units holding both (`check` names the folders, the run the description's IDs),
and the fix. It blocks nothing.

### 9.4 Staging, resume and publication

| Topic | Rule |
|---|---|
| Staging | As soon as a run has read one image, that image's rows are staged in the output folder's `.staging` folder: a `<id>.parquet` with its rows (a small `plane_histograms.parquet` of that image's rows, written and read with the normalization brick's own writer and reader), a `<id>.qc.csv` with its image QC rows (§19) and then `<id>.json` (staging version 4, which added the bright spots to the small copy; a record of another version is discarded and its image read again) naming the image, its staging key and the SHA-256 of both rows files. The staging key is the image's row key (§9: fingerprint, labels, axes, roles, `singleton_roles`, `axes_from`, read path, bins and histogram settings) with the pixel type, the table's schema version, the image QC `qc_version` and the versions of `morphobricks-preprocessing` and `morphobricks-normalization`. A rows file without its record (killed between the two) was never staged. |
| Resume | A run killed part-way (a crash, a kill, a lost Colab session) is resumed by the next run: each image that needs new rows whose staged key is the key it would have now (and whose fingerprint is still that; with content verification, whose content SHA-256, part of the key, too) takes its staged rows without its pixels being read (`RunResult.resumed`, report `resumed`). Any other staged rows are discarded and reported with the reason (report `staged_discarded`): the image changed since its rows were staged; its roles, labels, folder or row settings changed; the experiment's pixel type changed; another version staged them; they could not be read (reported under the image the record names, else the record's file name); the table already holds its rows; the image is no longer analysed; a `full` run (which reuses no staged row). Nothing is reused when identity is uncertain. A run that stops keeps `.staging`, so the next run resumes; a run that publishes removes it after the commit. Every check still runs over the whole experiment. A resumed table is byte-identical to an uninterrupted run's. |
| Source changes during a run | Each image's header is read between two fingerprints that must agree (`preflight(bind_headers=True)`), and that fingerprint is the one its manifest entry records; the image must still have it just after its pixels are read (only then are its rows staged); and every analysed image (reused, resumed or read) is fingerprinted again just before the commit (in a `verify_content` run also hashed again, as the last step before the manifest's rename, above). An image that changed or went missing at any of these points is the error `source_changed_during_run` naming it: no scientific outputs are published and sources are untouched; the discovery report is written; the earlier generation is kept, and the rows staged so far stay staged (the changed image's own rows are not staged, or are discarded by the next run). Masks are bound the same way: each mask's header is read between two fingerprints that must agree (`find_masks(bind=True)`, `MaskFile.bound`; else `mask_changed_during_check`), that fingerprint is the one its manifest entry records, and every mask must still have it right before the commit; a mask that changed or went missing is the error `mask_changed_during_run` naming it, with what changed, and nothing is published (`mask_binding`). Source masks are checked as late as practicable (right before the manifest's `os.replace`, in `before_commit`), and so is every image's fingerprint, after the report page is written (last, once the contents are hashed), and ordinary concurrent edits are detected. The source files are not locked and not snapshotted (owner decision of 8 November 2026, issue #222), so a change in the instant between that final check and the manifest replace is not detected: the manifest binds the images and masks as they were at that final check. |
| Workers | `RunMode(workers=..., max_ram=...)` (`run_experiment(mode=...)`, CLI `run --workers N\|auto`, `--max-ram SIZE`): how many images are read at once, each whole (every plane and channel) in its own worker thread. A worker only reads its image with the run's reader and checks it after the read (fingerprint), and returns its rows or `failed` / `changed`; the calling thread alone resumes staged rows (before any worker starts), stages each image's rows as soon as its worker returns, aggregates them in the sorted order of the images, runs the dataset-wide checks, publishes and calls `progress`. `None` (default, owner decision of 7 December 2026: every route, the CLI, `RunMode`, `preprocess_dataset` and `defaults.toml`): `run.workers.default_workers()`, that is `"auto"` with `max_ram` half of `run.workers.available_memory()` at the run's start, rounded down to 0.1 GiB, and one image after the other when that is unknown or below 0.5 GiB; with that default cap only, an image whose estimate is over the budget makes the run read one image at a time instead of refusing (the outputs are the same). Within that default cap, small images are read one at a time (owner decision of 22 December 2026, #613; `run.workers.SMALL_IMAGE`): when the largest image still to read has fewer than 4,000,000 pixel values (every plane and channel), recorded as `serial_reason` `small_images`, which is not a warning. A number, or a cap the user gives (`0` included), is not changed by it. `1`: one image after the other in the calling thread. A whole number `N`: `N` threads (at most one per image to read). `"auto"`: `min(images to read, CPUs this process may use)` and, with `max_ram` (bytes; only with `"auto"`), at most `(max_ram - 256 MiB) // largest`, where `largest` is the largest image's working-memory estimate from its header (`planes.plane_layout` under the run's memory limit: one plane, or one block when its planes are read in blocks, plus `8 × bins` per 2-D plane for its rows; never the size on disk; 256 MiB are kept for the run itself). Every image is counted as the largest (conservative); an image whose estimate alone is over that budget stops the run before any pixel is read: the error `image_over_max_ram` naming those images. The memory limit itself is never changed. The outputs are byte for byte those of the serial run with any value (every file, the manifest included: `written_at` is the only field excluded from byte identity, see §9); the number of workers is in no row key, staging key, manifest or table (`RunResult.workers` only: the size of the thread pool the images were read with, `min(workers planned, images to read)`, which is the most images read at once and the most distinct threads that read them, not a count of the threads used, since a pool starts a thread only when no idle one is waiting; 1 when they were read in the calling thread or none was read). Failures are the serial ones: `unreadable_planes`, `source_changed_during_run` (never staged), and an unexpected exception in a worker is raised by `run_experiment`, with a note naming the image, once the images not yet started are cancelled and those being read have finished; nothing is published, and what was staged is resumed by the next run. No serial fallback, no process backend, no plane- or channel-level parallelism. The notebook's **Images read at once** (step 3) uses the same default (`available_memory()`: Linux `MemAvailable` lowered to the control group's remaining limit; Windows `GlobalMemoryStatusEx`; elsewhere the physical memory); `--max-ram 0` and `max_ram = 0` in a settings file mean no cap. Once the axis roles give every analysed image's layout, and while the user has changed neither the workers nor the cap, the notebook starts at 1 when that default cap is below what the largest image needs (`run.workers.max_ram_needed`: its working-memory estimate, as above, plus the 256 MiB, so exactly when `"auto"` would refuse with `image_over_max_ram`) and says so ("Images read at once: 1, because the default memory cap (X GiB) is smaller than the largest image (Y GiB); outputs are identical for any number", Y rounded up to 0.1 GiB); values the user set are kept, with their refusal (D4b). Where the figure is the physical memory (`run.workers.memory_is_physical`: macOS), the cap's line says "physical memory". |
| Generation | The run's published files: `plane_histograms.parquet`, `image_qc.csv` (§19), `experiment_design.csv` (with a design), `run_manifest.json`, `run_execution.json`, the report files, the report page and its findings (`report.html`, `report_findings.json`, §9.5), and the files the generation removes (`mask_relationships.json`, §9.2, and an earlier run's schema version 5 `plane_histograms.csv`). |
| Publication | (1) The whole new generation is written into `.publish` in the output folder and flushed to disk, then `.publish/publication.json` (publication version 1: each file's SHA-256 and the files removed). (2) **Commit, the one atomic step:** `os.replace` of the new `run_manifest.json` over the old one, then the output folder is flushed (`fsync` of the folder, POSIX), so the commit is on the disk when it returns and a power cut after it keeps the new generation. Nothing in the output folder changes before it. (3) The other files are moved into place (`os.replace` each), the removed files removed, `.publish` deleted, then `.staging`. |
| Interrupted publication | Whatever next takes the output folder's lock (§9.2 *Lock*) first finishes a committed publication or deletes an uncommitted `.publish`, record first (the earlier generation is then untouched) (`run.generation.finish_publication`), and removes the temporary files a killed process left of the reports written under that lock (`discovery_report.json`, `discovery_report.txt`, `mask_relationships.json`: only a regular file whose whole name is the writer's, issue #863). **Committed** means the staged manifest was moved: the record is there, `.publish/run_manifest.json` is not, and the manifest in place is the record's; the remaining moves and removals are then done. A `.publish` that still holds its staged manifest, or holds no record, is not committed, also when the manifest in place is byte-identical to the staged one (an identical rerun refused before its commit); a `.publish` whose record cannot be removed is left whole (its staged manifest keeps it uncommitted) for the next holder of the lock. A failure to move a file after the commit (for example a table held open on Windows) raises `PublicationIncompleteError`: the new generation is current, and the next holder of the lock finishes the moves. A record that is there but cannot be read (not UTF-8 JSON, not an object, another `publication_version`, `files` not an object or `removes` not a list, or not a readable file) while `.publish` holds no staged manifest, or a well-formed record whose manifest is not the one in place (missing, or changed since: a record without its staged manifest exists only after the commit, as a discard removes the record first), is **uncertain** (issue #399): the generation may be committed and `.publish` may hold its only copy of the table, so nothing is moved, removed or discarded, and `PublicationIncompleteError` names the folder for the user to look at (restore the record, or move the files the manifest names into place or delete `.publish`, then run again); a missing record without a staged manifest is what an interrupted discard leaves, and is discarded, except when it may be a committed generation whose record was lost (only a `.publish` still holding `report.html`, which a generation stages after its manifest and moves last; a run interrupted while it staged its files, before its manifest, is discarded): a staged file whose SHA-256 the manifest in place records while the output folder's file of that name is another (its only copy), or a manifest in place that cannot be read, keeps everything as uncertain (`PublicationIncompleteError`). Before a committed publication is finished, every file its record names is checked: in `.publish` with its recorded SHA-256, or, already moved, in the output folder with it; a file that does not match, a file the record names that is not one a run publishes, or a file in `.publish` the record does not name keeps everything (`PublicationIncompleteError` naming them), so a changed staged table never replaces the output's. |
| What readers see | **Through the manifest** (`RunInputs`): exactly one generation, the old or the new one, never a mix: each file the manifest names is read by its SHA-256 from the output folder or, while a publication is unfinished, from `.publish` (`run.generation.published_path`), and the read is repeated if the manifest changed meanwhile (`read_stable`). **A plain reader of `plane_histograms.parquet` alone** always reads one whole table of one generation (each move is one rename): the old one until it is moved. A reader that opens several output files without the manifest can pair files of two generations while a publication's step 3 runs or after a kill in it, until the next holder of the lock finishes it: read several files through `RunInputs`, or check `histogram_table_sha256` and `experiment_design_sha256`. |
| Windows | The same protocol. `os.replace` replaces a file atomically on NTFS too, but fails while another program has the file open: at the commit nothing has changed then (the run raises, the earlier generation is kept); after it, `PublicationIncompleteError` as above. Folders are not flushed (Windows cannot open them; NTFS journals the rename itself, but a power cut right after the commit may bring back the earlier manifest, which is then a whole earlier generation); the kill tests (SIGKILL at every step) run on POSIX only. |

### 9.5 Report page (`report.html`)

| Topic | Rule |
|---|---|
| What | A self-contained HTML page for people, written by every completed run (the same renderer on every route) and again by the mask step. Bricks never read it. Design: [html-report.md](../developer/design/html-report.md). |
| Source | One verified generation: the run's own data when it publishes; otherwise the output folder read as `RunInputs` reads it (manifest, description, histogram table) with the image QC table checked against the manifest's SHA-256 and the full identity of the histogram rows (`QcRow.identity_of`). The run's report is used only when it is `written` and names that manifest; otherwise the page says the run's own warnings are not available. Findings a page recomputes use the recorded settings and are shown only when the recorded package versions are the running ones. The mask step reads the histogram table in parts (roadmap A3): rows of at most 64 MiB of dense histograms at a time, each part checked by the table's rules with the rows before it, the content digest column by column, each image summarised when its last plane is read and each repeat's pixels pooled per channel as the rows come, so the histograms it holds grow with the repeats and channels, not with the images (a whole read held about 3.6 GiB for 600 three-channel 16-bit images; small per-image records still grow with the images). The checks, refusals and every value are those of a whole read: a table it cannot read so (a refusal, rows not in the run's order), a changed normalization internal or a normalization version other than the one reviewed is read whole, with a warning logged. |
| Publication | Staged and moved last with the generation (`MOVED_IN_ORDER`), listed in `publication.json`, protected from log targets. Not in the manifest (it names the manifest's SHA-256 in a `<meta name="morphobricks-run-manifest-sha256">` element and in its text). A page that cannot be built is replaced by a short page saying why; the run is never stopped by it. The mask step, under the lock, first marks the published page as possibly outdated, then writes its records, then writes the page again without the mark; an interrupted step leaves the marked page, never one presenting an earlier validation as current. Relationships are shown only when the step's scanned masks are the manifest's (identity and the fingerprint bound at header read), with the SHA-256 of `mask_relationships.json`. |
| Byte identity | It repeats the manifest's `written_at` and SHA-256, the only values that differ between two runs of the same inputs (§9); every other byte is the same for any number of workers and on every route. |
| Content | Paths relative to their folders only; no network request; plotly.js 4.1.1 embedded once; at most 4,000 points per figure and 60,000 per page, never exceeded, with what is left out stated; each repeat's pooled percentiles and cumulative distribution from `report.group_summaries` and `intensity.repeat_distributions` (no repeat pooled over only the planes that have a channel); pictures, some with mask outlines, within fixed limits (160 reads, 1,080 pixels per side, WebP, 320 kB each, 2.4 MB in all; drawn by §23.1's rules, pictures that are compared with one range; one over 320 kB is reduced further and gives its size, while the 2.4 MB have room for it), read with the recorded memory limit and only from images and masks whose fingerprint (and, with `verify_content`, the image's content) is the recorded one before and after the read, a mask outline only from the mask the manifest records (its image, type, path, source and roles) and, for a masks-folder mask, from the masks folder the manifest records: a mask with the same path and fingerprint in another masks folder (the mask step given another folder) is not drawn, and the page says why (no content digest is recorded for masks: the outline is checked by fingerprint, size and modification time); any absolute path other than the recorded folders written `<path>`; the page at most 8 MiB (8 × 1024² bytes): beyond it pictures are left out first (examples, then repeats, then the images a card names; each place says so), then the figures, then the sections. |

**The findings of the page, as data (`report_findings.json`).** Every finding the page shows: under `findings`
the warnings that can look like a difference between conditions, or hide one, to solve first; under `others` the
page's other warnings and its notes. Page and file come from one table of the page's questions (`report_page_sections`). It is staged with the page and moved just before it; the mask step removes it
where it marks the page as possibly outdated, and writes it again with the page. A page that cannot be
built is published without a record; an earlier one then stays only when the rerun is identical (the
same manifest: the same findings, unless a limit of the report page was changed, §14.1a), and otherwise names another manifest and is refused. It is not in the manifest, nor in the page's list of output files.

| Key | Meaning |
|---|---|
| `findings_version` | `"2"`, a string. Version `"1"` had no `others`. |
| `manifest_sha256` | The SHA-256 of the `run_manifest.json` it belongs to. |
| `not_checked` | The page's own texts on what was not checked: each question of the page that was not looked at in every image, followed by why; that no image has a pixel size although all have the same number of pixels ("The magnification could still differ between the images."); and what no check looks at in the films, projections or colour images of this run ("No check looks for: ..."). Empty when none applies. |
| `findings` | What to solve before conditions are compared: one object per finding, in the page's order, with exactly the keys below. |
| `others` | The page's other findings, as `findings`: warnings that cannot look like a difference between conditions (a missing pixel size), and notes. |
| `code` | What kind of finding it is: the code of the recorded warning it is about, else one of the page's own (below). Several findings can have one code. |
| `title` | The title on the page. |
| `conditions` | The IDs of the conditions it concerns (`Fov.condition_id`), sorted; `null` when it concerns the whole run: every condition, or nothing that names one. |
| `masks`, `channels` | The mask and channel IDs it is about, sorted; empty when it is about none in particular. |
| `images` | The images of the run it names, by relative path, sorted, all of them also where the page shortens a long list; empty when it names none. |

The lists of one finding are separate, not pairs: saturation in one channel of `ctrl` and in another
of `drug` is one finding with both conditions and both channels, and does not say which goes with which.

The codes of the checks of single images (`image_checks`): `same_image_twice` (the same file),
`same_pixels_twice`, `same_field_twice`, `image_less_sharp`, `repeat_less_sharp`, `image_unlike_others`,
`image_channels_exchanged`, `outline_number_unlike_others`, `cut_outlines_unlike_others`.
An image with several channels has the code `image_less_sharp` when two of them or more are less sharp;
in a single channel it is only listed on the page. `image_unlike_others` is also the code of the run's
warning (§14): both name the same images, but for time points of films saved as one file each.

The page's other codes: `outlines_missing`, `objects_cut_by_stack`, `dark_time_point`,
`background_differs`, `only_channel_unlike_others`, `uneven_light` (uneven light or a fixed shadow), `steady_brightness_change`,
`outlines_without_partner`, `time_points_without_outline`, `numbered_cores`, `cut_at_camera_limit`,
`signal_cut_at_zero`, `same_slice_twice`, `dark_slice`, `stack_cut_at_end`, `signal_changes_with_depth`,
`slice_cut_off`, `film_moves`, `time_point_twice`, `brightness_follows_order`, `outlines_may_not_match`, `outlines_cover_image`,
`mask_refused`,
`mask_to_check_again`, `mask_changed`, `mask_without_outline`, `missing_z_step`,
`one_file_per_time_point` and `one_file_per_slice`. In `others` only: `no_control_marked`,
`channels_without_name`, `time_point_unlike_others`, `small_size_difference`,
`film_brightness_varies` (a film that changes as much as the limit, but not steadily),
`repeats_in_one_condition`, `one_repeat_per_condition` and
`repeat_shift_of_named_images` (repeats that differ only because of an image another check names).

`RunInputs.report_findings()` returns a `ReportFindings`: `findings` and `others` (`ReportFinding`
objects, tuples for the lists, None for `null`) and `not_checked`. `RunInputs.open` does not look at the file, and a run without it can be used. A record that is
missing, cannot be read, is of another version or names another manifest than the one opened is a
`RunInputsError` that says which: never an empty result. No finding means only that the checks that
were made found nothing to solve first: read `not_checked` with it. A brick passes the record on with `pass_findings_on` (§21.6), which
writes it with `report_findings.findings_json` (the same bytes), and a brick that has no run folder reads it with
`parse_findings` (exported by the package): there is no second reader or format. What no run checks (focus, debris,
bleed-through, stitching) is said on the page only.

A run with volumes (Spec ADR 0010) also has a section *Z-stacks* and the orientation pictures the run
made (one plane and the maximum over Z per channel, within the picture limits above). No picture
is another output file: the mask step keeps those of the page it replaces when that page names the same
manifest, and otherwise the page says how to get them back.

The page shows the recorded warnings `different_sizes`, `different_pixel_sizes`,
`missing_pixel_size` (§11) and `W_AXIS_UNCALIBRATED` (§9.3) as **one card about the size of the images** (`report_page_size`; owner
decision D53), computed from each manifest entry's `shape`, `roles` and `pixel_sizes`. The codes,
their messages and *What was read from the files?*'s table of warnings stay as they are.

| Images | Card |
|---|---|
| Every pixel size known | The areas in µm². *Please check* when the largest area is at least `image_area_fold_limit` (1.25) times the smallest, else a note. The words tell apart the same pixels with another pixel size, the same area with other numbers of pixels, and another area. Areas within 1 % are called about the same; other pixels with one recorded pixel size can also be binned images whose pixel size was left as it was, so the card asks to check that first; pixel sizes are compared by `same_pixel_size` (§16). |
| Some or no pixel size known | The card *Give the pixel size* says it too: the sizes in pixels, and the area only of images that have a pixel size. There is no second card for any of the four warnings. |
| Images stated in pixels (`calibration.csv`, §9.3) | Not asked for (owner decision, 25 December 2026): one plain line, "12 of 12 images are measured in pixels, as you stated; lengths cannot be compared in micrometres", at the top and in *What was read from the files?*. When no other image lacks a size there is no card for `W_AXIS_UNCALIBRATED`, which *What was read from the files?* lists as a note; `different_sizes`, `different_pixel_sizes` and `missing_pixel_size` (some images in pixels, others with a size) keep their general cards. An image with neither a size nor a statement still gets *Give the pixel size*. |
| Z-stacks with the Z step stated in pixels | Not asked for (owner decision, 25 December 2026): no card *Give the Z step*. With X and Y in pixels too, the line above says it; else one plain line, "2 of 2 Z-stacks have their Z step in pixels, as you stated; depths cannot be compared in micrometres". Some Z steps in pixels and others in µm keep the general card of `missing_pixel_size`. A Z-stack with neither a step nor a statement still gets *Give the Z step*. |
| A volume, or a size that gives no finite area | Not compared: *Give the pixel size* only asks for a missing size (`W_AXIS_UNCALIBRATED`), and each of the other three warnings keeps its own general card. |

The page compares the pixels inside and outside the outlines of each mask in every channel
(`mask_follow`; the design's section 7), draws a mask on the channel it follows best, and names the
images in which a mask follows none although it does in at least half of the others. This is shown
only: no other output file holds it, and no warning code, exit code or exclusion depends on it. The
page of a run compares up to 24 images, that of the mask step up to 2,000 (an even sample beyond)
and says how many. The mask step's numbers of objects count an object once per plane of a mask with
depth slices, then sum (§15): the page, the notebook and the command line say so beside them.

After the mask step, the page also gives the **whole objects** of each declared mask, in its words
"whole outlines"
(`report_page_objects`; owner decision D51), from the step's counts (§15.1) of the run's images.
A card (*Know this*; *Please check* when the run's own values say that many cells may have no outline in
some conditions: `foreground_fraction` of the channel the mask follows, against the outlined
area, in images whose `otsu_separation` is above `clear_stain_limit`, 0.65)
names the images with fewer than 10 whole objects, only for a mask whose
typical image (the middle value over the images with that mask) has 10 or more; *Masks* has one
line per mask with the middle number of each condition and the share of objects the border cuts, or,
when no object of any image touches the border, that they may have been removed before. An image without a
checked mask is not counted, an image whose mask is empty has 0. A time-lapse image has the middle
value of its time points. `binary` and `parent_labels` masks and masks with depth slices are said
to be not checked. Before the mask step, after a repeated run, and when the step read other masks
than the run recorded, the page says that the outlines are not counted and what to run. The card names the
conditions its images are in when these are at most half of the run's conditions and fewer than the
images. No object is left out for its size, and nothing is excluded or recorded.

### 9.6 Consumer check (Spec ADR 0009)

The next app (the **consumer**: MorphoFeature, OpticalFlow3D, ...) may declare in a
`morphobricks_consumer.toml` which image dimensions it admits; a run or a description checked
for it refuses a mismatch **early**, naming the consumer. A manifest only narrows: it adds
refusals, never lifts one of preprocessing's own (a Z-stack without a choice stays `z_stacks_not_chosen`), and
never replaces the consumer's own runtime refusal. `requires_calibration` reads the calibration record of §9.

| Topic | Rule |
|---|---|
| The file | `schema = "morphobricks-consumer"`, `schema_version = 1`, `consumer` (a Token, NFC), `display_name`, `[dimensions]` (required: `multichannel_support`, `rgb_support`, `time_support`, `mixed_volume_support` booleans, `volume_support` `none`/`planes`/`volumes`, `requires_calibration` a list of `x`, `y`, `z`; optional `min_channels`, `max_channels` integers ≥ 1) and an optional closed `[snapshot]`. Read from its exact bytes in the five phases of experiment-v1 §6 (decode, header, structure, identity, semantics: `E_FILE_ENCODING` ... `E_CONSUMER_RULE_CONTRADICTION`), every error of the first failing phase reported with its table path (`consumer_manifest.read_manifest_bytes`). Exact types: a boolean is never an integer. |
| Where it is found | A consumer package declares the entry point `[morphobricks.consumers] <ID> = "<package>"`. The installed packages are found with the standard library's own finder of `importlib.metadata` in the folders of `sys.path` (`consumer_metadata`); no entry point is loaded, no program is imported and no other finder is called: a manifest is read as data. The file is located through the declaring distribution's `RECORD`: `<package>/morphobricks_consumer.toml` and `<package>/__init__.py` each listed exactly once, listed by no other distribution of the same folder, a regular file with no symbolic link (nor its package folder), with the size and `sha256` the `RECORD` gives, if it gives them, and within its bound (1 MiB for a manifest); anything else is `E_CONSUMER_SOURCE_UNSAFE`. So is a distribution without a `RECORD` (an `*.egg-info`), one without a name or version ("malformed distribution metadata") and one found more than once, by the name its metadata gives ("ambiguous distribution"): nothing is chosen by `sys.path` order. A LabConstrictor app bundles a manifest as `(ID, path)` pairs: `consumer_manifests=[("<ID>", path), ...]` (a mapping is refused) or `--consumer-manifest ID=PATH` (repeatable); no folder is scanned. Metadata that cannot be read makes the search incomplete: every consumer is then unavailable, naming it; it is never an error: any failure inside discovery is such an unknown source, so a run with no pick never fails because of discovery (the bundles declared then stay named, unavailable, never "not found"; a bundle path the system cannot open is an unreadable bundle). A `[snapshot]` is verified only by a complete search. |
| Snapshot | A consumer whose rule depends on the plug-ins installed beside it lists them in `[snapshot]`; it is verified at every discovery (`consumer_snapshot`): the entry points of its group, each name declared once (`E_CONSUMER_ENTRY_POINT` otherwise, naming every declaration with its distribution and folder), each value `MODULE:ATTRIBUTE` (`E_CONSUMER_ENTRY_POINT`), each member's `<P>/<member_file>` and `<P>/__init__.py` located as protected files of its distribution's `RECORD` (`P` the first component of the module; `E_CONSUMER_SOURCE_UNSAFE`), and the installed members compared with the written ones on name, normalized distribution, version, value and the member file's SHA-256, both ways: any difference is `E_CONSUMER_SNAPSHOT_STALE`, naming every added, removed and changed member. Nothing is imported and no derived value is recomputed. |
| Classifying an ID | Over all its candidates, in this order: a **conflict** (`R_CONSUMER_MANIFEST_CONFLICT`: IDs that differ only by case, two declaring distributions, or two different byte contents; the bundled file never wins, O2), else **invalid** (`R_CONSUMER_MANIFEST_INVALID`: any file error, `E_CONSUMER_ID_MISMATCH`, `E_CONSUMER_ENTRY_POINT`, `E_CONSUMER_SOURCE_UNSAFE`, an unreadable bundle, an incomplete search; `E_CONSUMER_SNAPSHOT_STALE` for a stale `[snapshot]`), else **available**. An unavailable consumer blocks nothing unless it is named. |
| The pick | `run --consumer ID` / `describe --consumer ID`, `preprocess_dataset(plan, consumer=ID)`, `register_dataset(..., consumer=ID)`, `RunMode(consumer=ConsumerRequest(...))`; matched exactly. `--consumer` and `--no-consumer` together, or `--consumer` twice, are a usage error (exit status 2). Without a pick nothing is checked and nothing is refused (O1): the run behaves as before and records the available IDs. The pick is not a recorded input (never taken from the earlier run's `consumer_check`) and not a settings key. An ID with no candidate is `R_CONSUMER_NOT_FOUND`, naming the available IDs, a case-folded near match and the unavailable ones. |
| The rules | Decided from the confirmed axis roles and image type, never from pixels: `time` (`T` > 1), `volume` (`Z` > 1 with `none`), `mixed_volumes` (volumes and planes in one run with `planes`/`volumes` and `mixed_volume_support = false`), `calibration` (an axis of `requires_calibration` whose recorded `reason` is `W_AXIS_UNCALIBRATED`: no size, or one stated in pixels; `x` and `y` of every image, `z` of a volume only); then `rgb`, `multichannel` (`C` > 1) and `channel_count` (`min_channels`, `max_channels`): an RGB image is judged by `rgb_support` alone. The phase-2 rules (`rgb`, `multichannel`, `channel_count`) are not computed while the image type is not established (`R_IMAGE_TYPE_CONTRADICTS_HEADER`, `R_RGB_OVERRIDE_NOT_THREE_SAMPLES`, or an `image_type` contradiction of `R_FAST_LAYOUT_CONTRADICTION`). One `R_CONSUMER_DIMENSIONS_NOT_ALLOWED` lists every offending image (FOV key, path) with every kind, names the consumer and the manifest's SHA-256, and offers the fixes preprocessing has: exclude the images, another consumer or `--no-consumer`; for volumes a recorded projection copy; never a tool that does not exist. Nothing is dropped, sliced, projected or converted. |
| When | The run: after the header checks, before any pixel is read, reported with every other refusal; with `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` no consumer check is computed; without confirmed roles or with an axis error (a Z-stack included) the rules are not computed (the run is refused anyway). `describe --consumer` (fast mode, with the roles the headers name) and `register_dataset(..., consumer=)`: before the description is written. A refused check publishes nothing. |
| Pinned re-check | A pass pins the manifest's SHA-256, its sources and the state's fingerprint (`state_sha256`: the canonical JSON SHA-256 of the consumer, the bytes, the sources, the verified `[snapshot]` members sorted by name (null without one), every included image's FOV key, path, header fingerprint, roles, image type and spatial calibration, the exclusions and `calibration.csv`'s SHA-256). Immediately before a description is written, and before the run's generation is staged, the ID is discovered again: no candidate is `R_CONSUMER_NOT_FOUND`; a conflict `R_CONSUMER_MANIFEST_CONFLICT`; anything else that differs `R_CONSUMER_MANIFEST_INVALID` with `E_CONSUMER_CHANGED_SINCE_CHECK`, listing every reason found (no longer valid, other bytes, other sources, another state). `calibration.csv` is read again for it, so a file edited since the check is refused, naming it and the images whose sizes changed (P115). Nothing is published, and the earlier generation stays current. |
| The consumer's own guard (Spec ADR 0010 VC10) | `RunInputs.check_consumer(consumer, *, volume_support, mixed_volume_support, requires_calibration)`, called by every brick with the values of its own manifest before any read and before reusing a result: a run made with no consumer check was checked for none. `RunInputs.check_consumer_file(package)` is the same call with the ID and values read from the `morphobricks_consumer.toml` the package ships; it returns the run, and a file with errors is a `ValueError` naming them. It applies the rules `volume`, `mixed_volumes` and `calibration` to the recorded sizes (`Fov.z_count`, `pixel_sizes`), reads no pixel, and raises `ConsumerDimensionsNotAllowedError` (`code` `R_CONSUMER_DIMENSIONS_NOT_ALLOWED`) naming every offending image. Rules a manifest could not declare are a `ValueError`. `capabilities_for(volume_support)` gives the resolver's `Capabilities` (`volume_support` true for `"volumes"` only). |

### 9.7 One image as a run of its own (`workflow.register_field`, experimental)

**Experimental:** the function, its refusal codes, `registered_field.json` and the rules below may
change in a later release. No other section depends on them.

**Provisional** (owner decision, 22 December 2026): the date in `confirmed_on` was given for a whole
repeat, and the small run holds one image of it. It carries the date for use during the acquisition
only, and its record says so (`provisional`, `provisional_because`). The run itself is an ordinary
one: a reader of its output folder alone does not see the mark. The analysis comes from the run of the
whole experiment.

| Topic | Rule |
|---|---|
| What | One TIFF image of an experiment that is described and has a run, in a new folder: `experiment/` holds a copy at the same relative path, `preprocessing/` an ordinary run of it without the report page (`report.html`, §9.5; its `report_findings.json` is written, and `validate_masks` on the folder makes the page of an image with masks; an image of a run that keeps its Z-stacks has it), and `registered_field.json`, written last. A folder without that file is not complete. The experiment and its output folder are only read. |
| Taken over | The published description's answers for the image's acquisition folder, its repeat's `confirmed_on` unchanged (never the current day; provisional, as above); the `calibration.csv` statements that cover the image; the run manifest's image type, `missing_as_singleton`, Z-stack choice and settings (bin count for the same pixel type only). The image's manifest entry equals the one a run of the whole experiment records. A reference condition is left out: its folder is not in the small run. |
| A projected copy | The image's own entry of the experiment's conversion record (§17) is written beside the copy, so the small run records how the image was projected, as the whole run does. Without that entry the image is refused (`projection_record_missing` among the issues). |
| Never guessed | An acquisition folder that is neither in the description nor planned (`planned_folders.json`, written by `describe --planned`: the IDs of each folder and the day of the statement; its channels are those every described folder has) is refused (`field_not_described`). The axis roles are those the image's header names, else those given. |
| Finished file | Size and modification time must not change for `settle_seconds`, during the copy, or before the record is written (`field_still_written`); a file whose pixels or first-page header values end beyond the file is refused (`field_not_readable`). |
| Fits the experiment | An image the experiment's own run would refuse is refused (`field_does_not_fit`, with that run's issues): pixel type, axis roles, channel names and count, a name that differs from another image's only by extension or case, or that an image already there continues as a mask's would (`image_03_mask.tif` beside a new `image_03.tif`). The run's own checks compare it with one recorded image that is unchanged, of the same folder where there is one (`experiment_changed` without any). An image the run excluded is refused (`field_excluded`). |
| Planes of only zeros | Refused (`field_has_empty_planes`, naming the channels), since they may not be saved yet, unless the caller states that they were measured (`allow_zero_planes=True`). A plane saved in part is not noticed. |
| Its masks | `masks` names declared mask IDs; without it the small run has none. They come from the masks folder the experiment's run recorded (`masks_folder_not_found`), in either layout of §15, are copied to `masks/`, recorded by the small run with the axes stated for the experiment's, and validated: its `mask_relationships.json` is about this image alone. A mask not there yet refuses the image (`field_mask_missing`); one that another image of the experiment could have too refuses it as the whole run does (`field_does_not_fit`, issue `ambiguous_mask`); one that cannot be read, does not fit the image or contradicts its declared representation too (`field_mask_not_accepted`). An ID the description does not declare is `mask_not_described`. An all-zero mask means no objects. |
| The new folder | Created in one step, before the wait, and refused if it exists (`field_folder_exists`). After a refusal or an interrupt only what the call itself wrote is removed. |
| `registered_field.json` | `record`, `format` (1), `provisional` (always true) and `provisional_because`, `image`, `size` and `mtime_ns` of the original, `masks` (mask ID -> `path` in the masks folder, `size`, `mtime_ns`), `experiment_root`, `experiment_run`, and the SHA-256 of the description and run manifest taken over (`description_sha256`, `run_manifest_sha256`). |
| Masks made here | `field_segment.FieldSegmenter` segments one image with Cellpose as the experiment's masks of that type were made, by the batch of `segmentation_record.json` that wrote each mask still there: the same model file (SHA-256), tool version, channels, device and every parameter given to Cellpose. More than one way is refused (`masks_made_differently`), as is none, or no mask that still has its recorded `mask_sha256` (`masks_not_recorded`; one that has it is enough, so some may be corrected by hand), another tool (`masks_not_from_cellpose`), a model or device not available (`segmentation_not_available`) and any difference once the model is loaded (`segmentation_differs`). The image is registered without masks, segmented by `segment_dataset`, and its mask written and recorded in the experiment's masks folder; a mask already there is kept. The small run stays in the folder given, since the record names it, without the copy of the image. A failure of Cellpose refuses the image (`field_not_segmented`); the small run stays, since the failure is recorded, and another attempt needs another folder (`field_folder_exists`). After an interrupt it is removed, unless a mask was made from it. |
| Several images | `field_session.FieldSession` registers images one after another by the rules of this section, and writes the same files. The source of each mask is given when it is opened: `folder` (as `masks` above) or `cellpose` (made as in the row above); without one there is no mask. The description, run manifest, `run_execution.json` (the report limits), `calibration.csv` and `planned_folders.json` are read again when the file, its size or a time of it changed. A header and the statistics of an image's pixels are used again only while its size and modification time are unchanged. A mask of a type declared `cellpose` is used only if it still has the `mask_sha256` that its record gives, made in the way the others were, and only while the image has the size and modification time recorded by the run that its record names (for a small run, those in `registered_field.json`; a run that is no longer there says nothing); else the image is refused (`mask_already_there`) and the mask is not touched. When the experiment was run again after its images were segmented, that run records the image as it was then. An image saved again while Cellpose worked is refused (`field_still_written`). |
| Messages at once | Only with `FieldSession(fields_folder=...)`, in which every small run then is. The checks are those of the run (§14, §14.1, §14.2) with the limits that the first run recorded, on the images so far: those of the first run and those registered so far, each only while its size and modification time are the ones measured. `image_unlike_others` is the run's own (§14), worked out again with each new image, and names the channels in which the value is above its limit. For the swapped channels each image is a unit of its own, and only two channels that look like each other's are named. `few_whole_outlines` and `outlines_without_partner` use the counts of the mask step (`outline_checks`); the second is named from `unmatched_outlines_limit` and 2 times the share in the other images. Everything is read from the small runs, so a session opened again gives the same messages. |
| `live_messages.json` | Beside `registered_field.json`, written after it: `record`, `format` (1), `image`, `messages` (`code`, `text`, `image`, `about`, `warning`) and `left_out` (`channel`, `setting`, `value`, `limit`). |
| Images left out | None, unless the caller gives limits (`leave_out`, the `[live]` settings). An image beyond one is marked (`RegisteredField.left_out`), recorded with the value and the limit, and no other image is compared with it. Its files and its small run stay, and the run of the whole experiment is not told. A value that was not measured is beyond no limit. |
| Refusals | `workflow.FieldRefused` (`code`, `message`, `action`, `issues`). A damaged `calibration.csv` is one of them (`calibration_not_readable`). |

Enforced by `test_dataset_field.py`, `test_field_masks.py`, `test_field_segment.py`,
`test_field_session.py` and `test_live_messages.py`.

### 9.8 Images prepared in one call (`prepare_open_image`, `prepare_folder`)

Both are thin routes over the steps of [Preprocessing from Python](python.md): they add no reader,
check or file format to a run folder, and refuse with `workflow.NotPrepared` (`code`, `message`,
`action`, `issues`). What a call wrote is removed when it is refused or interrupted.

| Topic | Rule |
|---|---|
| `prepare_open_image(planes, masks, pixel_size, name, output)` | Pixels in memory, no file read. `<output>/<name>_open_image/` holds `experiment/<name>.tif` (OME-TIFF with named axes, the channel names as given, and the pixel size), `masks/<ID>/<name>.tif`, `preprocessing/` (an ordinary run without the report page, §9.5) and `open_image.json`, written last. A folder without that file is not complete. The run folder equals the one the same pixels give when they are saved as a file and go through the usual steps. |
| Nothing stated | The image is in no condition or repeat folder, so its levels are `single` (§1). The description needs a comparability statement and its day: they are true of one image, which is compared with nothing, and are the day of the call. `open_image.json` says so (`stated`, `comparable_because`). A program that compares conditions must not take such a run as evidence for one. |
| Masks of an open image | A boolean array is declared `binary`, whole numbers `instances`. |
| `open_image.json` | `record`, `format` (1), `stated`, `comparable_because`, `name_given`, `pixel_size_um` (null when not known), `channels` and `masks` (ID -> `name_given`; for a mask, also `representation`). |
| `prepare_folder(images, masks, answers, output, check)` | With `check` true, only folder names and image headers are read, nothing is written, and the table and every problem are returned. With `check` false, `<output>/<images>_MorphoBricks_Preprocessing/` is the run folder; it equals the one the usual steps write. It needs `accept_ids=True` (`table_not_confirmed`) and no problem (`not_ready`). |
| IDs | A folder, channel or mask name that cannot be an ID is given one that can, and a warning says which (`name_changed`). |
| Never written over | A folder that exists is left as it is; the next free name ending in `_2`, `_3`, ... is used. |

Enforced by `test_prepare_open_image.py` and `test_prepare_folder.py`.

## 10. Removed features

No current guarantee; the section number is kept because other sections and modules refer to
it. A run folder of another manifest version than 8 is refused, never
converted (§9). Named-axis copies, OME-Zarr included, are the separate step `convert` (§17).

## 11. Dataset consistency (folder check)

The folder check reads only folder names and image headers. It gathers every consistency
issue of an experiment in one place. These checks are warnings: they never block processing,
and each names the affected images or folders and what to check. The exception is
`different_channel_counts`, an error: the images of one folder (one imaging unit) must have
the same number of channels (§2).

| Code | Severity | Rule |
|---|---|---|
| `unbalanced_images` | Warning | Images are counted per condition and repeat group (§12; by default the biological-repeat folder), technical repeats added up. A count below half or above twice the median of all counts (exactly half or twice is balanced) is reported, with the biological-repeat folders. |
| `repeat_missing_conditions` | Warning | With more than one condition, a biological repeat not found in every condition is reported, with its folders. Repeats are matched across conditions by their repeat group (§12; by default the folder name). It is still used. |
| `different_pixel_sizes` | Warning | The physical pixel size (X by Y) differs between images (Z steps: `different_z_steps`). Sizes are compared in micrometres by the shared rule of decision D-a (§16): two sizes are the same when they differ by at most 0.1 % of the larger, on every axis. The warning is given exactly when, on some axis, the smallest and the largest size differ, that is when some two images differ. The images are grouped by single linkage (`pixel_size_groups`) and those outside the largest group are listed. When every image is linked to the others by near-equal sizes (1.0, 1.0009, 1.0018 µm), the sizes drift, no image stands out, and the message says that none is listed for that size. So 1.0004 and 1.0006 µm are the same size. |
| `missing_pixel_size` | Warning | The pixel size (or the z-step of images with more than one depth slice) is known for some images and not for others. Nothing is reported when no image has it. |
| `different_frame_intervals` | Warning | `check` and `run` (#749): the time between frames differs between images with more than one frame of one condition (the message gives each time with its image count and repeat folders; the images outside the largest group are listed), or between conditions whose images agree (each condition's mean time; the images of the conditions outside the largest group are listed). Two times are the same when they differ by at most 1 % of the larger (`frame_intervals.FRAME_INTERVAL_TOLERANCE`), exactly 1 % included whatever the rounding (0.99 and 1 are the same). The times are the metadata's (`frame_intervals` in the report), converted to seconds; an image without a recorded time is not compared (the report says so). Nothing is corrected and the run is not refused. |
| `different_z_steps` | Warning | `check` and `run` (#750): the Z step (header or `calibration.csv`) differs between images read with more than one plane along Z, within one condition (the message gives each step with its image count and repeat folders) or between conditions whose images agree, by the rules of `different_frame_intervals`. Two steps are the same when they differ by at most 1 % of the larger (`z_steps.Z_STEP_TOLERANCE`; owner decision of 23 December 2026). An image without a recorded step is not compared. Nothing is corrected and the run is not refused. |
| `missing_frame_interval` | Warning | `check` and `run` (#749): some time series (images with more than one frame) record a time between frames and others do not; the images without are listed and cannot be compared. When none records a time, only the report says so. |
| `unsupported_pixel_size_unit` | Warning | An image's metadata give a pixel size or z-step (OME `PhysicalSize{X,Y,Z}`, ImageJ resolution or `spacing`, OME-Zarr level-0 scale) in a length unit that is not one of decision D-a2 (§16), for example OME `in` or ImageJ `inch`; or give an OME-Zarr scale of X, Y or Z, or a time step, without a unit; or give a TIFF time step (OME `TimeIncrement`, ImageJ `finterval`) in a unit that is not a known time unit (`ns`, `µs`/`us`, `ms`, `s`/`sec`, `min`, `h`, exactly in OME-XML; an ImageJ `tunit` also as `msec`, `µsec` (ImageJ writes `\u00B5sec`), `minute` or `hr`, but not `usec`, all exactly except `sec`, `min`, `minute` and `hr`, which are read in any case), for example `d`, `day` or ImageJ `Ms` (a megasecond, never read as `ms`), or with a blank unit, or an OME-Zarr time step in a unit that is not a known time unit (`second`, `minute`, ..., §2), for example `day` (issue #555: the step is unknown, never read as seconds or kept in that unit; the unit is named as written). The size is not converted and the axis is treated as uncalibrated: a size without a unit is never taken as micrometres or seconds. The exception is the axes a multiscales entry lists as `unknown_scale` (this brick's OME-Zarr copies, §17), whose sizes are unknown and not named. The warning names each image, its axes and the unit as written ("X and Y without a unit"), so the missing calibration is never silent. Not reported: an axis whose size is stated in `calibration.csv` (§9.3), a unit without a size, and a plain TIFF's resolution tags (decision D-c). The run is not refused. |
| `invalid_physical_calibration` | Warning | An image's metadata give a calibration that cannot be used (issue #94): OME-Zarr `coordinateTransformations` that are not a list or of an unsupported type, more than one scale, a scale stored in a separate file or not one number per axis, or a scale value of X, Y, Z or T that is not a positive finite number; or, from any TIFF or OME-Zarr metadata, a size that is not a positive finite length in micrometres once converted (issue #93: `1e308 m`, `1e-320 pm`); or OME-XML in a TIFF that cannot be parsed; or TIFF metadata whose bytes cannot be read (`OSError`, `struct.error`, `TiffFileError` while a tag is read), or an ImageJ `XResolution` or `YResolution` tag that is missing or unreadable while the other is given (tifffile drops a tag it cannot read with only a log message), with a unit; or an ImageJ unit with neither resolution tag ("a unit without a resolution"); or, from `read_physical_sizes`, a TIFF file without pages ("no pages": tifffile opens it with only a log message; in the folder check such a file is `unreadable_tiff`); `read_physical_sizes` also gives a file it cannot open as a TIFF no sizes with the reason in `invalid` (in the folder check such a file is `unreadable_tiff`), and raises any other exception as the defect it is; or a size of OME-TIFF (`PhysicalSizeX/Y/Z`, `TimeIncrement`) or ImageJ metadata (`spacing`, `finterval` and the resolution tags, with a unit) that is itself not a positive finite number (`inf`, `NaN`, zero, negative or not a number); or an ImageJ `XResolution` or `YResolution` tag, with a unit, that is not two whole numbers (a tag of another type). The message names each image and what is wrong, with the axis and value. Its sizes are unknown on those axes (never a substituted value) and recorded as uncalibrated; the warning is in the `check` and `run` issues and the report (`discovery_report.json`). An image is not named once every size the malformed calibration leaves unknown (X and Y, and Z or T with more than one plane) is stated in `calibration.csv`; a time step cannot be stated there, so a lost time step of a time series is always named. A calibration that is not given (no transformations, or no scale) is not reported. The run is not refused. |
| `partial_pixel_size` | Warning | An image's recorded pixel size (header or `calibration.csv`) is known in micrometres along only one of X and Y; the other is unknown or stated as `pixels`. The message names each image with both sizes. Bricks that measure lengths refuse such an image (calibration decision 8, 2 November 2026): a partial calibration is never completed or approximated. The run is not refused. |
| `non_square_pixels` | Warning | An image's recorded X and Y sizes are both known and differ by more than 1e-3 relative to the larger of the two in micrometres (`pixel_shapes.square_pixels`, owner decision D4: the API itself stays exact; a smaller difference is square, see `near_square_pixels`). The message names each image with both sizes. Bricks that measure lengths (perimeter, Feret diameter, axis lengths) refuse such an image; areas and intensities are exact. The run is not refused. |
| `near_square_pixels` | Warning (a note) | An image's recorded X and Y sizes differ, but by 1e-3 or less relative to the larger (`|x - y| <= 1e-3 * max(x, y)`, for example 0.5 and 0.5004 µm): square pixels by owner decision D4. Every brick measures at both exact per-axis sizes and records both (B2), never at their mean. No action needed; no recorded value changes. |
| `different_channel_counts` | Error | The number of channels differs between images of one folder (one acquisition): the `C` dimension, or the RGB samples `S` when there is no `C`; once the axis roles are confirmed, the length of the C axis (1 without one), which replaces the header's count. The images not having the folder's most common number are listed, with each number's image count. Folders may have different channels (§2); the images of one folder must not: move the others into a folder of their own or exclude them. A run names the same problem `R_UNIT_NOT_HOMOGENEOUS` (§2). |
| `different_plane_counts` | Warning | The number of time points (`T`) or planes along any other dimension except X, Y, Z, C and S differs between images. A Z-stack is left out: it has no statistics to pool. A missing dimension counts as 1. Channels are compared by `different_channel_counts`. Before the axis roles are confirmed (`check`, preflight) the axes each header names are compared, and a plain stack (its header names no axes, §2) is left out; once they are confirmed (`run`, the notebook's run, `AxisReview.combined_issues`) each image's time points under its confirmed roles are compared instead, and the header version is dropped. An image whose confirmed roles contradict its header (an axis error, never read) is compared by its header. |
| `different_sizes` | Warning | The image width or height differs between images (TIFF and OME-Zarr). The other dimensions are compared by `different_plane_counts`. As for `different_plane_counts`, the header's Y and X before the roles are confirmed (a plain stack left out) and the confirmed Y and X after. |

| Rule | Detail |
|---|---|
| Counts | Only images to analyse count: excluded images are left out, a folder whose images are all excluded is not a biological repeat, and a technical-repeat folder whose images are all excluded is not counted as a technical repeat. A biological repeat with images directly in its folder has no technical-repeat folders (count 0); so has one whose only technical-repeat folder is named `single` (§1: the level's value `single`, like a missing level). When images are excluded, the balance table's text (`BalanceTable.not_counted()`: the CLI `check`, the notebook's consistency card and design card) says how many and names the folders not counted (`BalanceTable.excluded_images`, `excluded_folders`). |
| Balance table | Conditions as columns, repeat groups as rows (§12; by default the biological-repeat folder name, `single` when there are no biological-repeat folders); each cell holds the number of images and of technical-repeat folders. |
| Pixel sizes | TIFF: OME `PhysicalSizeX`, `PhysicalSizeY`, `PhysicalSizeZ` with their units (micrometres when not given), or ImageJ resolution tags and `spacing` with the ImageJ unit (unknown without a unit), or an Aperio SVS file's `MPP` in micrometres for X and Y (§2). OME-Zarr: the level-0 scale (`coordinateTransformations` of the first dataset, times the image's own scale when given) with the axis units; a scale without a unit is unknown. Sizes are never guessed. The checks run on the sizes each image is recorded with: its header's, or those stated in `calibration.csv` (§9.3); a size stated `pixels` counts as unknown, and `missing_pixel_size` says how many such images it lists. |
| Panel | The notebook shows the balance table with the issues `mixed_dtypes`, `inconsistent_dimensions`, `missing_axes`, `inconsistent_mapping`, `different_sizes`, `different_channel_counts`, `different_plane_counts`, `channel_names_differ`, `different_pixel_sizes`, `missing_pixel_size`, `unsupported_pixel_size_unit`, `invalid_physical_calibration`, `partial_pixel_size`, `non_square_pixels`, `near_square_pixels`, `unbalanced_images` and `repeat_missing_conditions`. The command line `check` prints the balance table and every issue; with a published description, the checks that compare images across folders (`channel_names_differ`, `mixed_dtypes`, `inconsistent_dimensions`) are replaced by the description's per-unit checks (§2), as in the run. `run` reports the same warnings; its channel and dimension refusals are the description's per-unit codes (`R_UNIT_NOT_HOMOGENEOUS`, `R_CHANNEL_COUNT_MISMATCH`, §2), not `different_channel_counts` or `channel_names_differ`. |
| Outputs | The checks write no file of their own (their issues are in `check`'s and `run`'s report, `discovery_report.json`); `plane_histograms.parquet` and `run_manifest.json` do not depend on them. |

## 12. Experiment design (`experiment_design.csv`, schema version 1): an output only

A **repeat group** is one biological repeat across all conditions: later bricks pool it over
the conditions. The pairing of biological repeats, the confirmation that each repeat group is
comparable and the reference (control) conditions are answers of the published description (§0,
Spec ADR 0002 AR10/AR11). `experiment_design.csv` is **derived** from that description
(experiment-v1 §11, `design_derive.derive_design`): written by the publication and by every run,
never read back by preprocessing or any other brick (Spec ADR 0002 AR11 (3)). The interface is
`write_experiment_design`, `DESIGN_COLUMNS`, `design_derive`, the manifest's
`experiment_design_sha256`, the rows as `DesignTable` (read-only) with the run's check
`reconcile_design`/`design_issues`, and the strict `parse_design_bytes` (for tests and for
checking a written file).

| Column | Meaning |
|---|---|
| `condition`, `biological_repeat` | The condition's and the biological repeat's source folder labels, as in `plane_histograms.parquet` (`single` when absent) |
| `repeat_group` | The repeat ID of the published description the folder belongs to |
| `control` | `true` when another condition names this condition as its reference |
| `image_count`, `technical_repeat_count` | The member's image count recorded in the description, and its number of technical-repeat units (0 for the single unit `single`); excluded images are not counted (§11) |
| `confirmed` | `true` (a published repeat is always confirmed) |
| `confirmed_on` | Date of the repeat's confirmation (ISO 8601) |
| `schema_version` | `1` |

| Rule | Detail |
|---|---|
| Rows | One per condition and biological-repeat folder with images to analyse, sorted by condition, then biological repeat. UTF-8, LF line endings, header row, the columns in the order above; booleans written `true`/`false`. The same design gives the same bytes. |
| Pairing | By default repeats with the same folder name in different conditions are one group, named after the folder. The user may move a folder into another group. A group holds at most one folder per condition (`repeat_group_conflict`, an error). A group not found in every condition is used as it is, with the warning `repeat_missing_conditions` (§11). |
| Confirmation | Per repeat group: the user confirms that its images were prepared and acquired the same way, so they are comparable (the notebook's "same way?" on *Check and save*; `describe --comparable`). A group is confirmed when all its rows are. Without biological-repeat folders (every condition `single`), the whole experiment is one group and the question is asked once. Missing technical-repeat folders need no question. |
| Controls | None, one or several conditions, from the references of the published description; every row of a condition has the same value. Recorded only. |
| Run's check | The run brings the derived rows up to date with the folders found (`reconcile_design`): folders in them keep their group, control mark and confirmation (added or removed images within a folder keep it too); a folder found but not described joins the group named after it, inherits its condition's control mark, and that group is refused as not confirmed (`design_not_confirmed`); folders no longer found are dropped. Nothing is read from the output folder. |
| Reading | `parse_design_bytes` parses the file exactly as `write_experiment_design` writes it (UTF-8 without a byte-order mark, the columns in order, `true`/`false`, whole counts, `YYYY-MM-DD`, identities as §16, a header naming a column twice or not at all refused naming it, issue #83), only to check a file written by this brick; it raises `DesignFormatError` naming the line and column. `design_issues` gives `invalid_experiment_design` for an unusable repeat-group name or date in rows built in code, and `write_experiment_design` refuses to write them. `DesignTable.repeat_groups()` gives the `{(condition, biological_repeat): repeat_group}` mapping. |
| Notebook | The pairing is answered on the design card and kept in the draft (`morphobricks.draft.json`), confirmed with the rest on *Check and save*; the notebook never writes or reads `experiment_design.csv`. The card is built on the draft: one row per folder of the draft's base with the repeat it is paired with (`PreprocessingNotebook.pairing`); a change is a draft answer at once, and a replicate whose folders it changes is asked "same way?" again. There are no comparability questions or control boxes on the card (they are on *Check and save* and the references). |
| `describe` command | `describe EXPERIMENT [--output FOLDER] [--exclude PATH] [--publish] [fast-mode options]` (among them `--missing-as-singleton`, the answer that an image lacking an axis has one plane along it, such as a plane image beside Z-stacks, and `--axes ROLES`, the roles of images whose headers do not name them, in Python `FastStatements(axes=)` or `axes=`) prints the draft experiment description (experiment-v1 §12) in plain language: the proposed ID of each condition, technical-repeat folder and biological repeat (no proposal, with the rule's code, for a folder that cannot be an ID: never repaired; a folder label that is not Unicode NFC is `R_FOLDER_NOT_NFC`), each repeat with its folders and image counts and whether it is confirmed (and the date), the references, and every open question with what the user has to do. The draft is always built from the folders (`draft.draft_from_discovery`); no file of the output folder, `experiment_design.csv` included, is read to propose or prefill it (experiment-v1 §7). When `morphobricks.toml` is published (`run.description_run.load_description`), the folders and their image headers (no pixel is read) are compared with it (`reconcile_observe.observe_folders`, `description_reconcile.reconcile`: unchanged, new, gone, image counts, repeats to confirm again, headers changed). Every answer is the user's, never read from the clock: given in the notebook, or stated as fast-mode options (fast mode, Spec ADR 0006, is the default for a new description: `--channels`, `--image-type`, `--accept-ids`, `--id FOLDER=ID`, `--comparable`, `--confirmed-on`, `--rgb-header-override`, and `--planned` for folders to come). `--publish` publishes only when no question is open and every decision is confirmed, and in fast mode only after every image header was checked against the channel list (a contradiction lists every image, `R_FAST_LAYOUT_CONTRADICTION`, and nothing is written); otherwise it prints what stopped it (`Not published. What is missing:` with every item, or `Not published:` with the reason) and exits with status 1. Without fast-mode options, or with `--strict` (the per-unit mode, whose answers are given in the notebook), the command holds no answers, so `--publish` refuses every draft built from folders. For a published description that matches the folders it says `Nothing to publish` (exit 0); a new, gone or changed folder is listed and the file is left as it is, except that the whole fast-mode command given again adds the new folders and confirms the repeats they joined (every published answer stays with its date; another answer is refused); a published description that no longer matches the image headers is left as it is and the command exits with status 1. While the output folder holds a saved `morphobricks.draft.json`, `--publish` (fast mode included) publishes nothing and exits with status 1 (`R_DRAFT_EXISTS`, `run.description_file.DraftExists`, checked by `publish_description` under the output folder's lock): the notebook's answers, a tag review's refused units among them, are published only by `run.draft_file.publish_draft`. Without `--publish` the command writes nothing and takes no lock. An error (experiment folder not found, discovery errors, unreadable description or records) is exit status 1. |
| Run | The run derives the design from the published description and writes it with the table, published before the manifest, which records its SHA-256 (§9). `run_experiment` takes no design. `plane_histograms.parquet` does not depend on the design. |

## 13. Image type

Later bricks normalize `fluorescence` images channel by channel and `rgb` images with
StarDist's percentile method over the three colour channels together ([normalization
contract][normalization contract] §3.3 and §5). The type is the user's choice; this brick suggests it, asks for it after the axis roles, and records it.

| Rule | Detail |
|---|---|
| Types | `fluorescence` (any number of channels, every pixel type) and `rgb` (exactly three channels of an integer pixel type, the rule of the normalization brick's `check_rgb`). |
| RGB samples | A TIFF image is stored as RGB colour when its first series has the photometric interpretation RGB with three samples per pixel (`tifffile` axis `S`; `TiffMetadata.rgb_samples`). RGB with an alpha sample, several grey samples and OME-Zarr images are not. |
| Suggestion | `rgb` when every analysed image is stored as RGB colour, the confirmed C role is on its samples axis, and `rgb` is possible; also `rgb` when the published description declares every acquisition `rgb` and `rgb` is possible (OME-Zarr images, OME-Zarr copies of RGB TIFFs included, state no colour interpretation; `declared_image_type`); `fluorescence` otherwise. `review_image_type` gives the suggestion, why, and why `rgb` is not possible (from the headers and the confirmed axis roles; no pixels are read). |
| Confirmation | Never applied without the user's confirmation. The notebook proposes it at the quick scan (display only, from the headers; nothing is recorded there) and asks on the Channels step once the axis roles are confirmed (owner, 12 November 2026), pre-filled only when every header agrees and recorded only by a click (**Validate**); folders of different types are refused (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`). Changing the axis roles or the folder asks again. The run takes the type the saved description states. Every route (command line, notebook, Python) uses one rule, `image_type.run_image_type` (owner decision of 5 December 2026): given, else the one type the published description declares for every acquisition, else the earlier run's; the headers' suggestion is printed, never applied. |
| Run | `run_experiment(..., image_type=...)` records the type and `channels_from_rgb_samples` in the manifest (§9). `rgb` for images that cannot be RGB is the error `rgb_not_possible`; any other value raises `ValueError`. Without a type the manifest records null. |
| Outputs | `plane_histograms.parquet` and `experiment_design.csv` do not depend on the type: a plane of an RGB image is one row with channels C0, C1 and C2, as for any image. Changing the type on a later run reads no image again. |

## 14. Intensity checks

After the table is written, the images' intensities are checked from its rows alone, with
the normalization brick's `image_summaries`, `intensity_checks` and `unchecked_channels` ([normalization
contract][normalization contract] §7): no image is read and nothing is written
apart from the limits in the manifest.

| Rule | Detail |
|---|---|
| Summaries | One per image, all Z and T planes pooled per channel: median, 1st and 99.8th percentiles, saturated fraction (normalization contract §7.1). |
| Warnings | `image_unlike_others` (one value for each image, above 2.5; see the next row), `repeat_intensity_shift` (the brightest biological repeat of a condition at least `repeat_fold_limit` times the dimmest, in the mean of their images' medians or high percentiles; compared from 2 biological repeats that have the channel, normalization `repeat_comparison.MIN_REPEATS_JUDGED`), `saturated_image` (more than `saturation_limit` of the pixels at the type's maximum), `no_intensity_spread` (1st and 99.8th percentiles equal); then `channel_without_finite_pixels` (an image channel without finite pixels, whose blank summaries the four checks cannot see, from the normalization brick's `unchecked_channels`, normalization issue #57). One warning per image, or pair of repeats, channel and compared value, naming the channel `C<i>`, the image or the two `<condition>/<biological repeat>`, the value and the group value or limit. Comparisons stay within a condition, so treatment effects are never reported. |
| Images unlike the others | `image_unlike.unlike_values`. In each channel, ten measures of an image: `tile_mean_cv`, `foreground_fraction`, `otsu_separation`, `otsu_threshold`, `normalized_variance`, `correlation_4`, `correlation_16` and `entropy` of `image_qc.csv`, and the median and 99.8th percentile of the summaries. `tile_mean_cv`, `otsu_threshold`, `normalized_variance`, the median and the percentile are compared as ratios (log2; the first three from 1e-6, the brightness from 1 grey level, or for decimal numbers from a thousandth of the usual 99.8th percentile of the channel), the others as differences. Each is compared with the median of the *other* images of the condition and biological repeat, and the difference is divided by `sqrt(1 + 1.57 / n)`, `n` being the number of others. It is then counted in spreads: 1.4826 times the median absolute deviation of these differences over all conditions of the biological repeat, never less than the median of that over the repeats, nor than 0.14 for a ratio, 0.02 for a share or a correlation and 0.2 bit for the entropy. The root mean square of the ten is the distance of the image in that channel; its value is that of its largest channel, divided by the median of all images of the run (at least 0.5). A measure without a value is left out. Named above 2.5, from 4 images in a condition and biological repeat on (`image_check_limits.UNLIKE_LIMIT`, `UNLIKE_FEWEST`); these are not settings. `run` and the notebook say how many images are in smaller groups (`IntensityReport.not_compared_lines`). `IntensityReport.unlike` holds every image's values. `check_intensities` and `check_table` read only the histogram table, so they do not make this comparison; `image_unlike.with_unlike` adds it. |
| Notes | Checks that could not be made (severity `info`, normalization contract §7.2): `repeat_shift_not_assessable` (among others for every condition with fewer than 2 biological repeats that have the channel), `saturation_not_assessable`. `IntensityReport.notes` holds them and `IntensityReport.warnings` the rest. They are listed in a **Notes** section of the printed checks and of the report page, in plain text, are never counted as warnings, and are not in the run report (`discovery_report.json`). |
| Limits | `IntensityCheckSettings`: `outlier_limit` 3.0, `saturation_limit` 0.01, `min_images` 5 (provisional in the normalization brick), `repeat_fold_limit` 1.5. `outlier_limit` and `min_images` are those of the outlines of an image, and `min_images` also of its sharpness and channels; neither changes `image_unlike_others`. `run_experiment(..., intensity_settings=...)` uses them and records them in the manifest (`intensity_checks`, §9); they change no row. |
| Stopped run | `RunResult.report_written` is True for every run that held the lock, also one that stops (it wrote its report); False for a run refused before (the lock, an output folder inside the experiment). A stopped run's summary (`report.run_summary`, the CLI, the notebook) says that no table or manifest was published and names what was written: the report (`discovery_report.json`, `discovery_report.txt`). |
| Run | `RunResult.intensity` holds the summaries, warnings and notes (`IntensityReport`) of a written table, None otherwise. The warnings never block and are kept apart from `RunResult.issues`. |
| Notebook | After a successful run, a summary of the warnings under the run's result, the **Intensity check limits** (a collapsed **Check settings** panel; changing a limit changes nothing on screen and the next run records it) and a link to the report page (`report.html`), which holds the findings, the **Notes** and the plots (§9.5). **Compare groups** (pooled statistics and a distribution plot per group) shows no intensity checks (owner decision of 14 December 2026). Nothing is written. |
| Command line | `run` prints the warnings after the run, grouped by kind with what to do once per kind, and draws no plots; `--outlier-limit`, `--repeat-fold-limit`, `--saturation-limit` (a fraction) and `--min-images` set the limits. |

### 14.1 Channel identity (possible swaps)

Right after the intensity checks, `channel_identity.check_channel_identity` asks whether each
tagged channel of each imaging unit looks like the same channel of the other units, from the
same image summaries (owner answers of 21 November 2026): intensity only, no pixel read, warnings and a plot, never blocking.

| Rule | Detail |
|---|---|
| Signature | Per imaging unit (condition, biological repeat, technical repeat) and channel ID, the median over the unit's images of `level` = log(median + o), `bright` = log(high percentile + o) and `spread` = log(high − low percentile + o). The percentiles are the summaries' own, 1st and 99.8th (§14). The offset `o` is 0.003 × the median of the channel's own positive high percentiles among the images of that pixel type, and at least one count for integer pixel types (the smallest step measured, so a median of 0 or 1 count is not a large ratio). The log is therefore scale-free (16-bit and 0–1 float images with the same relative differences give the same findings while the integer floor is not in effect, that is when the channel's median high percentile is above about 333 counts), and a bright channel does not change a dim channel's offset or verdict. When a unit's channel is measured against another channel's reference, its values are summarised again with that channel's offset, so both are on one scale. **Limit:** float images converted from integer data whose medians are near zero get no floor (a float has no smallest step) and can give false `channel_unlike_others` warnings (a sparse 8-bit channel with medians of 0 or 1 count, stored as float/255, warned in 173 of 200 simulated runs; stored as 8-bit, in none). The saturated fraction is kept beside the signature, not compared. An image channel without finite pixels is left out; a unit channel with no image left or with a negative low percentile, a unit whose images have different pixel types, and a channel without any positive intensity in its pixel type have no signature and are listed as not checked (never filled in). A unit whose images have different pixel types does not enter the offsets either. A channel a unit has but cannot be checked (for example with negative intensities) still counts as one the unit has, so a look-alike of it is never worded as a channel the unit does not have. |
| Reference | For unit `u` and channel `c`: the per-component median and MAD × 1.4826 (at least `mad_floor`) of `c`'s signatures in the other units of `u`'s condition, never `u` itself. A treatment effect is therefore not reported when the condition has at least `min_reference` other units with the channel. With fewer, the other units of the experiment are the reference and the finding says "compared across conditions" (a treatment effect may then be reported); with fewer still, `c` of `u` is not checked (listed, not a warning). Units are compared only with units of the same pixel type; different types are named as not compared. **Limit:** a swap made in every unit of a condition is not found, since it is what that condition looks like. |
| Distance | `d(u, c -> c')`: root mean square of the robust z-scores of `u`'s `c` signature against the reference of `c'`. |
| Reported | A unit channel is reported when `d(u, c -> c) > outlier_limit` and at least one component is more than `outlier_limit` robust deviations and at least `min_log_difference` from the reference (the components named as off: level, brightness, contrast). Only unit channels compared with a reference count as checked; with none, the summary says that no channel could be checked. |
| `possible_channel_swap` | Either a mutual pair: `u`'s `c` is reported, its nearest other channel `c'` is one of `u`'s channels, `partner_ratio × d(u, c -> c') < d(u, c -> c)` and `partner_ratio × d(u, c' -> c) < d(u, c' -> c')`, both within `outlier_limit` (`u`'s `c'` reported or not): a candidate pair, whose strength is the larger of `d(u, c -> c')` and `d(u, c' -> c)` (smaller is stronger). The pairs are chosen greedily from the strongest, and a channel is in one pair at most (#395): one warning per chosen pair, "`c` and `c'` look swapped", with both channels' distances, naming the unit once. Or a clear look-alike of another channel `c'` of the unit, not in a chosen pair: `d(u, c -> c') <= swap_limit` and `swap_ratio × d(u, c -> c') < d(u, c -> c)` ("does not look like `c` but like `c'`"). Channel names and the order of the images never decide which pair is chosen. A cycle of three or more channels (A shows B's content, B shows C's, C shows A's) has no mutual pair: each channel keeps its own "does not look like `c` but like `c'`" warning (locked by a test). |
| `ambiguous_channel_swap` | When the strongest remaining candidate pair shares a channel with other remaining pairs of the unit (directly or through each other) whose strengths are within `pair_tolerance` (a recorded limit, default 0.5; owner decision of 24 November 2026) of it, none of them is chosen: one warning naming every channel of the group, each with its own distance and its distances to the channels it could be swapped with, "look swapped in more than one way … no pair is named" (the pairs are "within 0.5 robust deviations of each other in the larger of their two cross distances", with the limits' `pair_tolerance` in place of 0.5, and a channel with several alternatives adds that those alternatives "look alike in the other units, which is why no pair can be chosen"); those channels are paired with nothing else. Check every channel named. |
| `channel_unlike_others` | Every other reported unit channel: names the unit (`condition/biological repeat/technical repeat`), the channel, the components off and the distances; "Nearest channel: `c'`" when another channel's reference is nearer than its own, or "It looks like `c'`, a channel this unit does not have" for a clear look-alike of a channel the unit lacks (never called a swap). |
| Limits | `ChannelIdentitySettings`: `outlier_limit` 3.5, `min_reference` 3, `mad_floor` 0.2, `min_log_difference` 0.6 (natural-log units), `swap_limit` 1.0, `swap_ratio` 3.0, `partner_ratio` 2.0, chosen with a simulation (2 conditions × 4 units × 3 channels, between-unit variation of 10 % and 20 %; PR #364), and `pair_tolerance` 0.5 (#395; finite and at least 0, at 0 only exact ties are ambiguous; half a robust deviation, below the spread of the references, not taken from that simulation). With very noisy data (units differing by about 30 % per channel) false warnings become frequent: in that simulation 171 of 300 runs without any swap give a warning and 59 a false swap; read the warnings as prompts to look, never as verdicts. The run uses the defaults and records them in the manifest (`channel_identity`, §9, beside `intensity_checks`); other limits are applied by calling `check_channel_identity(result.intensity.summaries, settings)`, which recomputes nothing. No limit, `pair_tolerance` included, has a command-line option or a notebook field: they are set through the settings API only. |
| Run | `RunResult.channel_identity` (`ChannelIdentityReport`: signatures, findings, warnings, not checked, the number compared, pixel types and offsets) for a written table, None otherwise; its warnings are in the run report beside the intensity warnings and kept apart from `RunResult.issues`. |
| Command line | `run` prints them after the intensity checks, grouped by kind with what to do, then what was not checked. |
| Notebook | The findings are on the report page (`report.html`, **channel identity**); the notebook draws no channel-identity plot (owner decision of 14 December 2026). Nothing is written. |

### 14.1a The limits of the report page (`report_limits`)

`report_limits.ReportLimits` holds from which size the report page names something (names,
defaults and meaning: [settings](settings.md#report-page-limits)), with `saturated_signal_limit` and
`lost_tissue_limit` of §14.2. They are `[common]` settings (`RunMode(report_limits=...)`),
given over recorded over default. They are recorded in `run_execution.json` (`report_limits`, every
key), never in the manifest: a changed limit reads no image again, changes no row and no
measurement, and leaves the manifest as it was. It can change `report_findings.json` (§9.5), and so
what later programs say of the run. A program that already measured sees the same manifest and keeps
the list it copied until it measures into a new output folder; when it uses its output again, it warns
that the list has changed (§21.4). A page made later, and the next run, read them there; a
record without usable limits gives the defaults. A value out of its range is refused (`ValueError`).

### 14.2 The part that holds the signal (`signal_checks`, version 1)

`signal_checks.signal_checked` completes the checks of §14 where a share or a median of **all**
pixels says more about the empty background than about the sample. It uses the run's own tables; only
the images of an 8-bit colour run are read once more (`run.signal_step`), and an image whose rows are
taken over from the earlier run is not: its recorded values are kept when the version and the
rule are the same. Its values are in `discovery_report.json` under `signal_checks` (`version`,
`saturation`, `tissue`), from which the mask step writes the same findings again. Its warnings are
prompts to look: no exit code, table column or exclusion depends on them. A run without the field, or
with another version, keeps the findings of §14 alone.

**Images that are there twice.** `discovery_report.json` holds under `images_twice` the pairs of single
planes that the run found (`run.twice_step`): `version`; `pairs`, each with its two `images`, `found`
(`same_pixels_twice`, `same_field_twice`, or `same_values` when the pixels could not be compared), `how` (as
it is, turned or mirrored), `score` (0 to 1), `channel` and `spots`; and `not_compared`, the images
that were not compared with all others for the same field, with the reason; `compared`, the number of
pairs of images that were; and `closest`, the pair with most of the spots it needs of those that are
not one field, as in `pairs`, its `spots` with the number `needed` (null without one). A run of an
earlier version has neither of these two, and a run that reads no image again keeps what it has. Images of one pixel size
are compared by their bright spots, so a field moved, turned or shared in part is found: a pair's
`spots` then says how many are `matched` of those `shared`, the `share` of the field in common, the
`turn` in degrees without its direction, the `shift` in pixels and, where the images were hardly moved,
in which channels their small copies are `alike` and `differ`; `score` is the part that meets. `onto` (the
turn in degrees, then `x` and `y` in pixels) lays the first image on the second: a point is turned about
the first pixel, then moved; the page draws the edge of each image on the other from it. The
field `spots` beside `pairs` holds the bright spots of each image (`small_copy.packed`), with which a
later run compares new images without reading the earlier ones again. Where an image has too few spots,
a pair's `spots` is null and `score` is the likeness of the small copies in the least alike
`channel`. Three images alike are two pairs. No warning, exit code, table or exclusion depends on it.

| Rule | Detail |
|---|---|
| Signal | The pixels above the image's own Otsu threshold, already measured per plane as `foreground_fraction` (§19); the mean over the planes of a stack, a plane of one value counting as none. |
| `saturated_signal` | More than `saturated_signal_limit` (5 %) of the signal is at the pixel type's maximum: `saturated_fraction` (all pixels, §14) / `signal_fraction`. The limits here hold as written: shares closer than 1e-12 count as equal, so the rounding of a share decides nothing. `saturated_image` keeps its name, meaning and limit. Values are recorded for every image channel with a saturated pixel. |
| Not judged | An image channel whose signal is under 0.1 % of the image (a few bright specks would be judged), of one value, or of decimal numbers (no maximum): `saturated_signal_fraction` is null. An image without background is judged on the brighter of the two classes of the threshold. Colour images are not judged, and `saturated_image` is not given for them either, whatever their bit depth: a stain is dark there, and the pixels at the maximum are bare glass. Their share stays in the page's table. |
| Colour images | `image_unlike_others` and `repeat_intensity_shift` compare the median grey level of the **stained** pixels, not the median and 99.8th percentile of all pixels, which are those of the bare glass; the other measures of `image_unlike_others` are those of each colour in `image_qc.csv`. The message on the repeats says so. The other checks of §14 stay on all pixels, and the histogram table is unchanged. |
| Stained, tissue | The pixel test of `he_tissue_v3` itself (§15.3), on the image's joint histogram of `R + G + B` and each colour: `he_tissue_glass.plane_white` finds the bare glass, and a pixel is stained (tissue) when its `R + G + B` is under 0.965 of the glass's and it is not exact black (filling, empty as in the mask). White filling is not tissue either. The histogram table cannot give it, as it holds each colour on its own. `tissue_fraction` is the share of such pixels among all pixels of the image, filling included, as the mask's kept share; `median` their median grey level per colour. No mask is needed, and the rule's clean-up is not made: on the seven public H&E cores the mask keeps 0 to 5 points more. `glass_found` is false when the image shows no clear glass: its palest tissue is then taken for it. It is `"unsure"` when exact white holds more pixels than the glass that was found: filling, or clipped glass on which pale tissue was taken for the glass. In both cases a `tissue_mostly_lost` message says that the glass is not clear. |
| `tissue_mostly_lost` | `tissue_fraction` below `lost_tissue_limit` (half) of the median of the other images of the condition and biological repeat, from `min_images` images on. |
| `nearly_all_tissue`, `no_glass_found`, `glass_not_sure` | From the same recorded values: `tissue_fraction` of 0.95 or more, `glass_found` false, `glass_found` `"unsure"`. |
| 8-bit only | Colour images of more than 8 bits have no tissue rule: `tissue` is null and the checks of §14 apply as they are, without `saturated_image`. |

## 15. Masks (optional)

Masks are segmentations made elsewhere: label images of cells, nuclei, nucleoli, vesicles or
any other object, one per image and mask type. This brick finds them, checks them and
describes how they relate, for the bricks that measure objects. It never changes a mask, and
`plane_histograms.parquet` does not depend on the masks.

```
masks/                         masks folder, outside the experiment folder
    Cells/                     one folder per mask type, named by the user
        control/bio_rep1/tech_rep1/img_01.tif
    Nuclei/
        control/bio_rep1/tech_rep1/img_01.tif
```

| Rule | Detail |
|---|---|
| Layout | Either one subfolder per mask type, each mirroring the experiment's folders (`<type>/<condition>/.../<image>.tif`), or the experiment's folders with the type after the image name (`<condition>/.../<image>_<type>.tif`, as segmentation tools often write it, e.g. MorphoRelate's JUMP-Target-2 conversion); the two may be mixed. Any number of mask types. The label images of an OME-Zarr image (its OME-NGFF `labels` group, with the `zarr` extra) are masks too, of the type named by the label image; they are always used when present, with or without a masks folder. Each label image has its own fingerprint in the manifest, and the `labels` group is left out of its image's fingerprint (`source_signature`), so adding or changing a label image does not recompute the image's rows. |
| Pairing | A mask belongs to the image in the same leaf folder with the same `position_id` (§1), ignoring upper/lower case; its file is a TIFF (`.tif`, `.tiff`, optionally `.ome`, any case). Excluded images have no masks: their masks are reported apart (`mask_of_excluded_image`, warning) and not used. A file whose pairing is ambiguous (see Names) only between excluded images is reported there too, as information, and ignored by `check`, `run`, the mask step and the notebook (owner decision D58 of 15 December 2026, the rule of §17's projection: `MaskInventory.ambiguous_excluded`); with at least one analysed candidate it is still the error `ambiguous_mask`. |
| Names | A mask type is named by its folder, by the suffix after the image name, or by its label image. A file that could belong to two images (an image name that starts another's, `a_b_cells.tif` beside images `a` and `a_b`) or fit both layouts is the error `ambiguous_mask`. Two names differing only in case are the error `mask_names_differ_in_case`; one image with two masks of one type (two extensions, or a file and a label image) is the error `duplicate_mask`, except a file and its copy in an image bank, which are one mask (§17, "Masks in an image bank"). |
| Header checks | From the headers only, no pixels read (`check`, `run`, `preflight`): once its length-1 axes other than Y and X are removed (Y and X are kept whatever their length, so a mask one pixel high or wide, or a single pixel, is a 2D `YX` mask; a TIFF whose series has no Y or X but is one 2D page, such as a 1D array `tifffile` saved as `{"shape": [N]}` and reads as `X`, is that page, `YX` of 1 row), a mask has Y and X and at most a depth axis Z and a time axis T, each named so in its own metadata (TIFF axes as `tifffile` reads them, e.g. an ImageJ hyperstack or OME-TIFF; OME-NGFF axes for a label image); any other or unnamed axis, such as a plain stack that could be depth or time, is `mask_not_2d` and is never guessed, unless the axes are stated for its mask type (`--mask-axes Cells=TYX`, `mask_axes={"Cells": "TYX"}`: one role, Y, X, Z or T, per axis of the header with length-1 axes other than Y and X left out; recorded as `axes_from: "stated"`; a statement that does not fit is `invalid_mask_axes`, one that contradicts an axis the metadata names is `mask_axes_contradict_header`, one for a type not found is `invalid_mask_axes`; a statement `YX`  is `shared_mask_not_supported`: a 2-D mask needs no statement, and none is shared by several planes, below). Masks are never converted or reordered: a mask whose X is stored before its Y, or whose Y and X are its image's swapped, is `mask_layout`, with a `numpy.swapaxes` hint; the message names each mask with its header axes (`Cells/a.tif: header axes XY: X is stored before Y`). Unlike an image whose own header names X before Y (read in canonical order), a mask is never reordered, so `run` refuses it too; a manifest never records a mask without axes. A mask has the Y and X sizes of its image (`mask_size_mismatch`; `check` and `preflight` compare with the Y and X the image's header names, and not for a plain stack, whose Y and X are not named; `run` compares with the image's Y and X under the confirmed roles, `mask_size_issues`, and leaves out the masks of an image with an axis error (§2), which is never read) and integer or boolean pixels (`mask_pixel_type`; a mask holding a negative label or a label above 2,147,483,647, the int32 limit every brick shares (§16, decision D-b), raises an error when its pixels are read); the masks of one image have the same depth slices and time points (`mask_planes_differ`); a mask that cannot be opened, or holds several series, is `unreadable_mask`, as is an OME-Zarr image's `labels` group that cannot be read or does not list its label images (path `<image>/labels`), so its mask types never disappear unreported. All are errors. |
| Lossy codecs | A TIFF mask stored with a lossy codec (TIFF compression 6, 7, 33007 or 34892: JPEG; 33003, 33004, 33005 or 34712: JPEG 2000; 50001: WebP; 50002 or 52546: JPEG XL; 22610 or 34934: JPEG XR) is `mask_lossy_codec` (error), naming each mask and its codec (`Cells/a.tif: JPEG`): such a codec changes pixel values, so the labels read may not be the ones written (#360, owner decision of 24 November 2026). It is refused from the header, before any pixel is read, by the inventory (`check`, `run`, `preflight`, the mask step) and by the direct reads (`read_mask`, `read_mask_file`, the mask windows: `MaskLossyCodecError`, a `ValueError` whose message starts with the code). The mask is never decoded, repaired or converted: save it again uncompressed or with a lossless codec (zlib, LZW, Zstandard). |
| Planes | A mask belongs to the image's planes (issue #36): its Z and T lengths (1 for an axis it lacks) must equal the image's under the confirmed axis roles, checked by `check` and `run` (`mask_planes_mismatch`, error; `mask_plane_issues`; not for an image with an axis error, §2). So a 2D mask belongs only to an image with one plane, and is refused for a time-lapse: the masks of an image with T > 1 must have the same T, one mask plane per time point, named in the mask's metadata (`TYX`) or stated for its type (`--mask-axes Cells=TYX`). A 2-D mask is never shared by several planes, whatever its metadata names (owner decision of 5 November 2026; a statement `YX` is `shared_mask_not_supported`). A mask's plane at index `i` along Z or T belongs to the image's rows with `z = i` or `t = i`. `read_mask(..., z=, t=)` reads one plane and requires `z` and `t` for a mask with those axes. `check` compares by the roles the headers suggest, so it refuses what `run` will refuse; an image with an axis its header does not name has no role for it yet, so its masks are left to `run`; the `masks` command does not compare with the image. For a Z-stack kept as a volume, the masks must have the same Z, one mask plane per depth slice (`ZYX`). |
| Folder | The masks folder must exist (`masks_folder_not_found`), it and every folder below it must be listable (`masks_folder_unreadable`, naming each folder that is not, `.` for the masks folder itself: never taken for an empty folder; an empty readable folder holds no mask) and be outside the experiment folder (`masks_inside_experiment`), where its folders would be read as labels. The experiment may not be inside the masks folder (`experiment_inside_masks`), where its images would be read as masks of a type named after its folder, and the masks folder may not hold named-axis copies (`copies_inside_masks`: a conversion record, §17, anywhere in its tree, OME-Zarr stores not entered). The output folder may not be inside it (`output_inside_masks`), where the run's files would be read as masks; `check`, `run`, `masks` and `calibrate`, and the writers of the draft and of the description (`run.draft_file.save_draft`, `description_service.publish_answers`), check this against the masks folder given or recorded by the run in the output folder before they create the output folder, take its lock or write anything (`calibrate` and the description writers raise `OutputInsideMasksError`). Paths are compared resolved, every link followed (the rule of §1's links), and, for the folders that exist, by device and inode (another spelling of a folder on a file system that ignores case); the output folder against the experiment (`output_inside_experiment`) and the copy tree against the experiment (`copy_folder_overlaps_experiment`, §17) are compared the same way, with one helper, `links.relative_inside`. `check` given no `--masks` exits with 1 and the error when the recorded masks folder holds the output folder. An output folder that holds both the experiment and the masks folder (their parent) is allowed: the run writes only its named files and folders at its top level, and neither the experiment nor the masks walk enters it. `RunInputs.open` refuses a recorded run that breaks these rules (§9.1). All errors. |
| Warnings | `mask_missing` (images without a mask of a type that other images have: their objects of that type cannot be measured), `mask_without_image` (files matching no image of the experiment, and OME-Zarr masks, each named once: they are not read from the masks folder), `mask_of_excluded_image` (masks of excluded images, not used), `mask_outside_type_folder` (files directly in the masks folder that are not TIFF masks), `mask_in_inspection_folder` (TIFF files in `<mask type>/inspection/` that are not `tissue-mask`'s pictures, §15.3: never read as masks). |
| Run | `run_experiment(..., masks_folder=..., mask_axes=...)` stops on a mask error and records the masks in the manifest's `masks` key (§9). Without masks, the run and its outputs are unchanged. |

### 15.1 The mask step (`mask_relationships.json`, report version 4)

The optional mask step reads every image's masks, one image at a time, and describes each
mask type and every ordered pair of types over the whole experiment. Pieces are counted
8-connected (a pixel joined to its 8 edge and corner neighbours: the 3 × 3 structure of ones
`masks.binary.STRUCTURE`, imported from the one labeller's module, not restated, Spec ADR 0005
BM1; owner decision "8-connected everywhere", 11 November 2026); label 0 is background and every object has a positive label: a mask holding
a negative value (possible in a signed integer type, which the header check accepts) raises
an error when its pixels are read, and no report is written, so the background or a negative
value is never counted as an object. Every conclusion is a suggestion with its evidence:
the user names the masks and confirms or corrects the relationships. The step holds the
output folder's lock (§9.2) from before the first mask is read to the write of the report;
another run holding it refuses the step (`output_locked`) before any mask is read.

**Strict binary (Spec ADR 0005 BM11, experiment-v1 §4.5).** The files of every mask declared `binary` are checked first, **file-wide**
(`mask_representation.binary_refusals`): each file is read between two fingerprints, its planes
as stored (no label check), and the distinct values of all its planes are united (reading stops
once the union holds a negative value or two positive ones; a float file is refused from its
pixel type without a pixel read); `mask_rules.check_binary_values` then checks the stored dtype
first (signed or unsigned integers or booleans; never float, complex or object, even with whole
values) and then the values: {0, v} for one v > 0. An all-zero file (zero objects) and an
all-foreground file {v} are accepted. A refused file is `R_MASK_CONTRADICTS_REPRESENTATION`,
recorded as a `ValidationIssue` with the error's code and message verbatim and no action
(`{path} is declared binary but holds the values [3, 7]; ...`, the non-zero values found,
ascending, at most ten, or `... has pixel type float32; ...`), never recorded as `checked` in
`mask_representation.json` (so a request naming the mask is `A_MASK_UNCHECKED` without a read),
and left out of the scan and of `mask_relationships.json`; the other masks are scanned and the report is written. A file whose planes hold {0, 3} and {0, 7} is refused with
`[3, 7]`, though each plane alone would pass. At the mask step the header's `mask_pixel_type`
error is not raised for a file of a mask declared `binary` (the binary rule refuses it with its
own code); `check` and `run` still refuse every float mask with `mask_pixel_type`.
`instances` and `parent_labels` files are recorded as checked once read (pixels prove neither).

**The value rule in the record (owner, 16 November 2026; Spec ADR 0002 AR10).** The record of
every mask declared `binary` in `mask_representation.json` names the rule its files were checked
by: `"value_rule": "BM11"` (`mask_representation.BINARY_VALUE_RULE`), between `representation`
and `files`. A `binary` record without it or naming another rule counts as checked for none of its
files: a request or a read naming the mask is `A_MASK_UNCHECKED` before any read, and
`mask_check_status` and the manifest's mask status say `not yet checked`. Running the mask step
again applies BM11 and
writes the rule. `instances` and `parent_labels` records carry no rule.

**The folder in the record.** Each checked masks-folder file of
`mask_representation.json` also names `folder`, the masks folder it was read from (resolved),
after its fingerprint; label images inside an OME-Zarr image name none. A file counts as checked
only when its `folder` is the masks folder the run's manifest records (`masks.folder`, compared
as written), so a copy of the masks folder with the same paths and fingerprints never checks the
run's masks; a masks folder given as `masks_root` (a moved folder) does not change it. A
record without `folder` is `not yet checked`. The mask step on another masks folder than the run in the output
folder recorded (or with none recorded) writes no `mask_representation.json` and leaves an earlier
one as it was, shows none of its refusals on the report page, and returns the warning
`mask_status_not_recorded`.

**Masks edited since the run (24 December 2026).** Only `run` records the masks, so the mask step on
the run's own masks folder first compares them with the run, by the fingerprints it took with their
headers (no file is read for it). A mask edited or removed since is the error `RUN_FOLDER_STALE`, and one
added to a recorded mask type `RUN_FOLDER_UNRECORDED`, with the text of `RunInputs.open` (§21.1), which
would refuse the run: no mask is read, nothing is written (the report page stays as it was), and the action gives the commands, `run` and
then `masks`. With `verify_content` a mask edited with its size and time kept is found from the SHA-256
the scan takes anyway: the step then ends with `RUN_FOLDER_STALE` and writes no report.

The masks are bound to their fingerprints (issue #165, as a run's sources, §9.4): the step
fingerprints each mask before and after its header is read (`prepare_mask_step`;
`mask_changed_during_check` when they differ), and the scan fingerprints each image's masks
before their first plane is read and again after their last. A mask that no longer has the
fingerprint taken with its header, that went missing, or whose fingerprint changed during
its scan raises `MaskChangedError` (a `ValueError`; the error `mask_changed_during_scan`,
naming the masks and what changed): no report is written, nothing half-written is left (the
report is written whole, by one rename, only after every image is scanned), and an earlier
`mask_relationships.json` is left as it was. With `verify_content` (`prepare_mask_step(...,
verify_content=True)`, CLI `masks --verify-content`; by default the recorded run's setting)
each mask's content SHA-256 is also taken before and after its scan and must not change.

**Resuming (issue #164).** As soon as an image's masks are read, and have not changed meanwhile,
their counts are kept as one JSON record in `.mask_scan` in the output folder
(`run.mask_records`). A later mask step reads only the images without a usable record: one whose
masks (type, file, axes, shape, pixel type, fingerprint, and content SHA-256 under
`verify_content`), masks folder, thresholds and package versions are all those it names, and whose
own SHA-256 is right. So a changed mask makes only its image read again, and a file changed with its
size and time kept is found only with `verify_content`, as for images (§9.4). The report is made
from the same counts, kept or just read, and has the same bytes either way. With `verify_content` the run and the mask step also keep there, by
the same rules and the image's own content, what the report page found each mask to follow (§9.5):
the next page compares only the other images, and has the same bytes either way. Only while the
change time of the image and of each mask (`st_ctime`) has not moved since before they were hashed;
where there is none (Windows, OME-Zarr folders) nothing is kept or used. Some USB, network and FUSE
drives keep no true change time either, and the package cannot tell: there the numbers are kept, and
a file rewritten between its hash and its comparison, with its size and modification time kept, is
not noticed. Records are never a
result: `mask_relationships.json` alone says that the step finished. They are kept after it, removed
once a finished step no longer has their image, and may be deleted at any time. The step on
another masks folder than the recorded one keeps none. The command line and the notebook's card say
how many images were not read again ("6 of 8 images unchanged, counts reused";
`MaskStepResult.reused`). The strict binary check above still reads
every `binary` mask.

A mask plane of no pixels (a height or width of 0) stops the scan with a `ValueError` naming
the mask (`mask_without_pixels`, #568): it has no labels, and would otherwise count
as an image of its mask type and as a plane of at most one label in its kind. A TIFF mask page
that stores no pixels, or has a damaged part, stops it too, whether the planes are read whole or
band by band (#731).
A chunk of an OME-Zarr label image that has no file is read as the fill value (zarr's rule;
writers usually leave out empty regions), never refused: `find_masks` counts such chunks from
the store's folder listing, without opening a chunk (in a sharded array whole shard files only;
a store that is not a folder is not counted)
(`MaskInventory.missing_chunks`, #739), and the run's report and summary name the mask and how
many are missing. A chunk file that is there but damaged is refused when read (#735).
Unchanged masks scanned again give the same report. The scan reads only masks whose headers are
bound (issue #480): a header is evidence about one version of a file, so `scan_masks` given
masks found without `bind=True` (`find_masks`; `preflight` without `bind_headers=True`)
raises `MaskUnboundError` (a `ValueError`; the error `mask_header_unbound`, naming the masks)
before any mask is read, and makes no report; it never uses such a header to choose the
depth slices and time points read. The `masks` command and the notebook bind the headers
(`prepare_mask_step`).

**Reads within the memory limit (owner, 13 December 2026; Spec ADR 0005 BM15 amendment).** The mask step works within a memory limit (`prepare_mask_step(...,
memory_limit=)`, bytes, None for 1 GiB; CLI `masks --memory-limit SIZE`; the notebook's memory
setting). Each image's route is chosen **before any mask pixel is read**, from its masks' headers
and the limit only (`mask_scan_windows.plan_reads`, called by `describe_masks` before the binary
rule and the scan), and never changed after a refusal:

- **whole plane** when the whole-plane plan fits the limit; the planes are read whole. The plan is an upper bound on one plane's reads and working memory, from
  header and storage facts only (`whole_plane_estimate`, no pixel read): 1 MiB (`B_FIXED`);
  every mask's plane, all held at once; the largest read of one of them, 4 times the bytes its
  storage decodes for one plane (`READ_FACTOR`, measured 1.0 to 3.6;
  `masks.read.plane_read_pixels`: one page of a TIFF stored a plane per page; the strips or
  tiles the plane crosses, at their full depth, of a TIFF page holding several planes; the plane
  alone of an uncompressed stack that is read at its place in the file; the whole series of any other TIFF layout;
  each page padded to whole tiles or strips; and for an OME-Zarr label image every chunk the plane
  crosses, whole along Y and X and its full extent along Z and T); 38 bytes per
  pixel plus 2 per byte of the widest pixel type (`B_PIXEL`, `B_PIXEL_ITEM`; measured 29.0 for
  `bool`, 33.8 `uint8`, 34.7 16-bit, 38.0 32-bit and 50.0 64-bit labels); 112 bytes per label
  each mask can hold (`B_LABEL`, measured 91.0 on a plane of distinct labels): at most one per
  pixel and at most the positive values of its pixel type (`label_bound`: 1 for `bool`, 255 for
  `uint8`, 65,535 for `uint16`, up to 2,147,483,647); and 48 bytes per pair of labels sharing a
  pixel (`B_PAIR`, measured 43.9), for the pair of masks that can share the most: at most one
  per pixel and at most the product of their labels. A plane taken from a TIFF read whole is
  copied out of it, and each plane's masks are released before the next plane is read. At the
  default 1 GiB, two or three 4096 x 4096 `uint8` masks (at most 255 x 255 pairs) or a single
  `uint16` mask, stored a plane per page, take this route, as do three 2048 x 2048 `uint16`
  masks; two 4096 x 4096 `uint16` masks (a pair of labels per pixel possible, about 1.6 GiB)
  and masks of 32-bit labels from about 2500 x 2500 pixels are windowed, and refused if stored
  with Zstandard or PackBits;
- **windowed** otherwise: each plane is read in full-width bands of rows, top to bottom
  (`masks.window.open_mask_windows`, the mask windows' reader, which decodes only the TIFF
  strips or tiles and OME-Zarr chunks a band covers), never whole. The band is the tallest whose
  plan, every mask of the image read at once (the window reads' own estimates) plus 160 bytes per
  pixel (`B_BAND`, measured 104 for a band of distinct labels, 12 to 69 for others;
  `tools/benchmark_mask_step.py`), fits half the limit; the
  other half holds the running sums.

Both routes give **exactly** the same results: the same report bytes, the same
`mask_representation.json` and the same issues, codes and messages (`mask_stream`; tested on
many masks with bands of one row up): label sizes and the pixels each pair of labels shares are
integer sums over the bands (`int64`, merged by sorting); the pieces of every label are counted
by the same run-joining kernel inside each band (`mask_pieces`), and the pieces touching a band's
top row are joined to those still open at the previous band's bottom row with the same
8-connected reach, each join of two pieces counted apart taking one from the label's count (a
streamed union carrying one row of runs); the pair counts are then computed from the sums by the
one function both routes call (`mask_pairs.overlap_counts`). The label check is decided on the
whole plane's smallest and largest values (a negative value or a label above the int32 limit is
reported with the plane's own extreme, and the first mask in order that fails is the one named),
and the binary rule unites the distinct values of every band of a plane before it checks them,
so it stops after the same plane with the same values. On both routes the binary rule keeps only
the 11 smallest distinct non-zero values of a file (`KEPT_VALUES`): they decide the rule exactly
(a negative value is among them whenever there is one; two positive values are whenever there are
two and no negative one) and are all its message names (10 and "..."), so its memory does not grow
with the number of labels. Fingerprints and the content SHA-256 bind the reads as before. One
order differs: the windowed route reads every band of every mask of a plane before the label
check, so a mask whose stored pieces cannot be decoded is reported even when an earlier mask, in
order, holds a value that is not a label (the whole-plane route reads and checks one mask after
another, and reports the label); a read error's wording comes from the reader used. Either way
the image is refused and nothing is written.

An image whose masks cannot be read within the limit is refused with `MaskStepMemoryRefused` (a
`ValueError`, code `mask_step_memory`), never read whole in its place: masks the window reader
cannot read in parts (a codec whose read memory is not measured, such as Zstandard or PackBits,
or a layout it cannot split) or a band of one row over half the limit, before any mask is read
(`No pixel was read and nothing was written.`); and running sums that outgrow the rest of the
limit, counted three times over for their merges (`SUMS_FACTOR`; a mask with millions of
labels), during the read (`Nothing was written.`). The message names the image and says to allow
more memory; only for storage that cannot be read in parts does it also say to save the masks as
tiled TIFF (uncompressed, deflate, LZW or LZMA) or OME-Zarr.
`check_mask_step` turns it into the error `mask_step_memory` (failure `masks_unusable`), and
nothing is written: an earlier `mask_relationships.json` and `mask_representation.json` are left
as they were. `scan_masks`, `binary_refusals` and `check_representation` take the same
keyword-only `memory_limit`; None (their default) reads every plane whole, unplanned.

What the limit bounds: each plane's reads and the working memory of its scan, on either route.
It does not bound what the step keeps across planes and images for its summary: the pieces of
every label of every plane of an image's masks (8 bytes per label per plane, `sum_planes`), held
until that image is counted, and about three times that for every image of one mask type while its
median is taken (`_summary`); nor the counts kept per image and per pair of masks (a few
integers). A time-lapse of many planes of distinct labels
can therefore exceed the limit by that much (100 planes of 4096 labels: about 10 MiB); this is
not planned.

| Kind of mask | Rule |
|---|---|
| `empty` | No foreground in any image. |
| `one_value` | Every image's mask has at most one foreground value: a binary mask, or a single object (only the user can tell which). |
| `grouped` | The median number of pieces per label, over every label of every image, is more than 2: each label is spread over many pieces, as in a mask of mitochondria whose pixels carry their cell's label. |
| `instances` | Otherwise: each label is one object. |

A mask with depth slices or time points is scanned one plane at a time, each plane like an
image of its own: objects are never matched across planes, `objects` counts a label once per
plane it is in, and `images` still counts images.

For a child type and a parent type, the counts are summed over the images (and planes) with
both masks.
Each child object's parent is the parent object sharing most of its pixels. When two or more
parents share exactly that many (a child lying half in each of two cells), the child has
**no parent**, so that no count depends on how the objects are numbered (owner, 3 November
2026): it is never `inside`, and when
the tied share would have made it inside it is counted as `ambiguous_parent`. Each child is
counted once in `inside`, `ambiguous_parent`, `split_between_parents` or `outside_parents`.

| Relation of child to parent | Rule (default thresholds; the values used are written in the report) |
|---|---|
| `same_objects` | At least 90% of the children and 90% of the parents are matched one to one at an intersection over union of at least 0.5: two segmentations of the same objects. The matches are a maximum matching of the pairs at or above the threshold, in each plane: each object is matched at most once, and as many objects as possible are matched. Two children that each cover half of one parent are one match, not two (issue #67). |
| `grouped_by` | The child is `grouped`, at least 90% of its objects are inside as below, and at least 99% of its pixels carry the label of the parent object under them. |
| `inside` | At least 90% of the child objects have at least half of their pixels in one parent object, and that parent is larger than the child for at least 90% of them. |
| `none` | Otherwise. |

| Evidence (per pair) | Meaning |
|---|---|
| `children`, `parents` | Objects of each type. |
| `inside`, `inside_parent_larger` | Children with at least half of their pixels in one parent, which is their parent (no tie); of those, children whose parent is larger. |
| `ambiguous_parent` | Children with at least half of their pixels in a parent, for which two or more parents share that many pixels exactly: they have no parent and are not `inside`. `masks`, the notebook's **Describe the masks** and the relationship table name them. |
| `split_between_parents`, `outside_parents` | Children touching parents but with less than half of their pixels in any one (tied or not); children touching no parent. |
| `parents_with_0_children`, `parents_with_1_child`, `parents_with_2_children`, `parents_with_3_or_more_children` | How many `inside` children each parent holds (two nuclei in one cell counts as 2); a child with no parent counts for none. |
| `child_pixels`, `child_pixels_with_parent_label` | Child pixels; those whose label equals the parent label under them. |
| `children_matched_one_to_one`, `parents_matched_one_to_one` | Objects matched one to one (the maximum matching above, at an intersection over union of at least 0.5); the two counts are equal. The number of matches does not depend on which of several equally large matchings is found, so it is deterministic. |
| `children_not_matched`, `parents_not_matched` | Objects of each type left without a match. |
| `children_over_iou_with_several_parents`, `parents_over_iou_with_several_children` | Objects with two or more partners at or above the threshold: a split or merged segmentation. Above 0.5 an object can overlap only one partner that much, so these are 0 at a threshold above 0.5. |

**Thresholds.** The numbers above are defaults (`DEFAULT_THRESHOLDS`), and each may be
changed: `inside_pixel_share` (0.5), `inside_object_share` (0.9), `parent_larger_share`
(0.9), `same_objects_iou` (0.5), `same_objects_share` (0.9), `grouped_label_share` (0.99)
and `grouped_median_pieces` (2). Shares and the intersection over union must be above 0
and at most 1, the median number of pieces at least 1; an unknown name or another value
raises `ValueError` before any mask is read (`mask_thresholds`). The command line takes
one option per threshold (`--inside-object-share 0.8`, ...); the notebook's **Describe the
masks** uses the defaults (§9.2).

**Hierarchy.** A relation `inside` or `grouped_by` is **direct** unless another type lies
between: nucleoli inside nuclei inside cells have the direct parent nuclei, and the
relation nucleoli inside cells is kept in the report but not in the hierarchy. A type may
have several direct parents (cells inside an organoid and inside a region of the slide), and
two types that are the same objects are both kept.

**Cycles (issue #105).** Relations come from pairwise evidence summed over the images with
both masks, so types seen together in different images can form a cycle (A inside B, B
inside C, C inside A). No parent-child hierarchy can then be inferred, and none is guessed:
`MaskReport.hierarchy_cycles` names each group of types in a cycle, and the hierarchy text
(`mask_report_summary`, `mask_hierarchy_lines`, the notebook) starts with the named warning
`mask_hierarchy_cycle` listing every type and link of the cycle, then shows the group as one
`[cycle: A, B, C]` entry; every type is listed. `mask_relationships.json` records the
cycle only through its links: its `hierarchy` keeps every direct link, cycles included.

**Whole objects.** While it holds a plane, the step also counts each mask's objects and those the
image border cuts, for the report page (§9.5): `MaskReport.objects`, one `ImageObjects` per image
and mask type with a `PlaneObjects` (`objects`, `cut`, `whole`) per time point. An object is one
label of one plane, in however many pieces and however small; it is cut when the border rule
(§22) names it. For a mask with depth slices `planes` is None and `volume` holds the number of
different labels of the whole stack, per time point: the page's "Objects", beside the number
counted once per slice (`objects` of the file). No pixel is read for
it, and the counts are not in `mask_relationships.json`.

The report is UTF-8 JSON (two-space indent, LF), written atomically to the output folder:

| Key | Meaning |
|---|---|
| `report_version` | `4` (pieces are counted 8-connected; a tie between parents gives no parent, counted as `ambiguous_parent`; the one-to-one matches are a maximum matching). |
| `thresholds` | The thresholds used, all seven. |
| `images` | Images scanned (every image with at least one mask). |
| `masks` | Per mask type: `kind`, `images`, `objects` (labels over all images) and `median_pieces_per_label`. |
| `hierarchy` | Per mask type, its direct parents (sorted; empty for none). |
| `same_objects` | Pairs of types that are the same objects, each pair sorted. |
| `relationships` | Every ordered pair with a relation other than `none`: `child`, `parent`, `relation`, `direct` and `evidence`. |
| `pairs` | Every ordered pair of types found together in at least one image, `none` included, in the same form. |
| `versions` | As in the manifest (§9); information only. |

The step is the command `masks` and the functions `find_masks` and `scan_masks`; it reads
each image's masks once and holds only one image's masks in memory. Masks of one image with
different depth slices or time points (`mask_planes_differ`, §15) are an error; no 2-D mask
is shared by several planes (owner decision of 5 November 2026). A mask that cannot be read
as the planes its header gave, or holds a label outside 0 to 2,147,483,647 (§16), when its pixels
are read raises an error.

### 15.2 Mask conversion helpers (Spec ADR 0005 BM12)

A mask is converted only on purpose, into **new** mask files; the source is never changed.
`RunInputs.binary_to_instances(fov, mask_id, *, output_mask_id, memory_limit=None)` and
`RunInputs.classes_to_binary(fov, mask_id, *, output_prefix, memory_limit=None)` (module `mask_conversion`; the
command `convert-mask` and the notebook card **Convert a mask** call them) take the opened run,
a position and a declared mask ID, never paths, and return a `MaskConversionResult`
(`operation`, `image`, `mask_id`, `source_path`, `representation` to declare each output with,
`outputs`: `ConvertedMask(mask_id, path, class_value, line, published)`, and `note`).
`RunInputs.tissue_to_cores` is a third helper, below; the notebook card does not offer it.

| Helper | Converts | Writes |
| --- | --- | --- |
| `binary_to_instances` | a mask declared `binary` (its file passed the file-wide binary rule), one Z plane, any number of time points | one `int32` mask `output_mask_id`: each plane `label_binary` of the source plane (8-connected, 1 to n), equal to `read_objects` plane for plane; declare it `instances` |
| `classes_to_binary` | a 2-D `(Y, X)` class image of signed or unsigned integers declared `parent_labels` or `instances`, classes 0 (background) to 2,147,483,647 | one `uint8` mask `<output_prefix>_class<value>` per class value present, ascending: 1 where the image holds it, 0 elsewhere; none, with the note `no class present`, for an all-zero image; declare each `binary` |

**Numbered tissue cores** (Spec ADR 0005, amendment accepted on 24 December 2026). `RunInputs.tissue_to_cores(fov, mask_id, *, output_mask_id,
smallest_core_mm2=0.05, memory_limit=None)` (module `tissue_cores`; `convert-mask --to-cores`)
converts a mask declared `binary` of one 2-D plane. It writes one `int32` mask, declared
`instances`: the 8-connected pieces of the plane of at least `smallest_core_mm2` (pixels x pixel
height x pixel width), numbered 1 to n by their first pixel, row by row; smaller pieces are 0. Its
line has the operation `tissue_to_cores`, `connectivity` 8 and, after `helper_version`, four keys
more: `smallest_area_mm2`, `pixel_size_um` (`{"Y", "X"}`), `count` and `touching_border` (the
numbers of the cores on the image border, ascending). An image without a recorded pixel size in a
unit of length is refused (`ValueError`), as are several depth slices or time points and a limit
that is not a number above 0. The mask is read twice in bands of rows planned within `memory_limit`
(default 1 GiB) and written in deflate strips; the bands never change a byte. No other mask or line
changes. Everything below holds for it too. A version without this operation refuses the line.

**Refused before any pixel is read and anything written** (a `ValueError` naming the mask ID
and file unless a code is named): an undeclared mask ID (`'{id}' is not a mask of this run's
description; it declares 'A', 'B'`); a label image inside an OME-Zarr (`'{id}' for {image} is a
label image inside an OME-Zarr; the conversion helpers convert masks in the masks folder only. Image
bank: use the originals`);
a representation the helper does not convert; a file the mask step has not checked or whose
fingerprint is not the one recorded when it was checked (`MaskUncheckedError`,
`A_MASK_UNCHECKED`, the resolver's message for that file); `binary_to_instances` on a file with
more than one Z plane; for `classes_to_binary`, from the header, a file that is not one 2-D plane
or not of an integer type. Then the pixels: `binary_to_instances` refuses a plane `label_binary`
refuses (`R_MASK_CONTRADICTS_REPRESENTATION`, verbatim); `classes_to_binary` applies
`mask_conversion.check_class_image(pixels, *, mask_id, path)` (no `check_labels`), whose
messages follow `'{id}' ({path}) `: `has {ndim} dimensions (shape {shape}); a class image is one
2-D plane of class values; a one-hot or multi-channel stack is not converted`, `has pixel type
{dtype}; a class image holds non-negative integer class values` (bool included), `holds
negative values (smallest {v}); class 0 is the background and classes are positive`, `holds
class values above 2147483647 (largest {v}); a class value must fit an int32 label`. A source
that changes while it is read is `MaskChangedError`.

**Outputs and collisions.** An output goes to `<output mask ID>/<the image's folders>/<the
image's position ID>.tif` in the run's masks folder (the type-folder layout discovery pairs with
that image), whatever the source's layout, never in the experiment folder. An output mask ID (and
a prefix) must pass the mask ID rules of experiment-v1 §3.2 (Label, Token, NFC, `single`, the
reserved list and the `in` part). Refused, never overwritten, before anything is written: an
output mask ID the description declares; one differing only in case from a declared mask ID or
mask source type (§3.2 `E_ID_CASE_COLLISION`: it could never be declared next to it); a mask type of that name (any case; in either layout,
or recorded by the run) holding a file without a published lineage line of the same operation;
an existing output file, unless it is the **same conversion already published**: a lineage line
whose `source` equals the current source in every key, whose `output` `root`, `mask_id` and
`path`, `operation`, `connectivity`, `class_value`, `helper` and `helper_version` equal this
call's, and whose `output.content_sha256` is the file's digest now. That call is a no-op
(`published` False). Another source with identical pixels is a collision.

**Lineage** (`mask_lineage.jsonl`, one line per output in its mask-type folder, UTF-8, LF). Keys
in this order: `source` and `output` (each `root` = `"masks"`, `mask_id`, `path` relative to the
masks folder with `/`, `axes` as recorded, `shape`, `dtype` in little-endian NumPy form,
`content_sha256`), `operation`, `connectivity` (`8` / null), `class_value` (null / the class),
`helper` (`morphobricks_preprocessing.RunInputs.<operation>`), `helper_version` (the package
version). `content_sha256` is the lower-case hex SHA-256 of the UTF-8 bytes of
`json.dumps({"axes", "dtype", "shape"}, sort_keys=True, separators=(",", ":"))`, one `0x0A`
byte, then every plane's pixels in stored axis order, C order, little-endian
(`mask_lineage.content_sha256(pixels, *, axes)`); never the file's bytes or its fingerprint. The
reader (`mask_lineage.read_lineage`) refuses a line that is not such a record, or whose `root`
is not `"masks"`, naming it.

**Publication** is reader-consistent with rollback, not atomic, per output: (1) the pixels go to a temporary file in
the target folder (named `.<file name>.<random>.conversion.tmp`), synced, and re-read to check
the digest; (2) `mask_lineage.jsonl` is replaced by a synced temporary file holding its previous
lines and the new one; (3) the temporary file is renamed to the output. A failure in (1) or (2)
leaves no output, no line, no temporary file and no folder created by the call; a failure in (3)
restores the previous lines. A line whose output does not exist is pending: readers ignore it,
and the next publication of that output removes it and leftover temporary files first.
`classes_to_binary` publishes class by class; a retry reuses the classes already published and
continues. Mask discovery skips `mask_lineage.jsonl` and the temporary files; `RunInputs.open`
does not count a published output of a mask type the run did not record as an unrecorded mask
(no description of the run can declare it), so a retry can open the run again. The user then
declares each output (source type = the output mask ID), runs preprocessing and the mask step
again, and reads it like any mask. There is no lock: run one conversion of a masks folder at a
time.

### 15.3 Derived region masks: the H&E tissue mask (Spec ADR 0005 BM15)

An opt-in helper, never run by default, computes a `binary` **region** mask from one declared
RGB image with a named, versioned, fixed rule whose colour maths is normalization's
(`docs/developer/design/he-tissue-mask.md`). `RunInputs.he_tissue_mask(fov, *, output_mask_id,
rule="he_tissue_v3", route="auto", memory_limit=1 GiB, workers=1)` writes it and returns
`TissueMaskResult` (`image`, `mask_id`, `path`, `line`, `published`, `reusable`, `fractions`,
`execution`, `glass_found`, `warnings`); `RunInputs.preview_he_tissue_mask(fov, *, rule="he_tissue_v3", memory_limit=1 GiB)`
computes it in memory and returns `TissueMaskPreview` (`E`, `H`, `od`,
`od_floored` exactly as normalization returns them, the components, `fractions`, the rule record,
the code identities and `white`, the white `E`, `H` and `od` were measured against); it writes nothing. The command `tissue-mask` and the notebook card
**Make an H&E tissue mask** call them. scikit-image (the `he-mask` extra:
`pip install "morphobricks-preprocessing[he-mask]"`, which installs
`morphobricks-normalization[histology]`), normalization's `stain` module and the helper's module
(`he_tissue_mask`) are imported only when a method is called, never by `import
morphobricks_preprocessing`, `RunInputs.open` or another command.

**One rule is known, `he_tissue_v3`, and it is provisional** (rule record `status`
`"provisional"`) until the acceptance report of the design is accepted; freezing gives a new
record and so a new mask under a new output mask ID, never a relabelled one. `he_tissue_v1` and
`he_tissue_v2`, which left out nuclei and red blood cells for fibre measurements, were removed in
v0.12.0 (owner decision of 24 December 2026): they are refused as unknown rules, and the lineage
lines and masks they wrote are still read. Pieces are 8-connected, "under N" means fewer than N
pixels, a disk is `x*x + y*y <= r*r`, the structuring element is clipped by the image border
(never padded or wrapped; the opening's erosion counts only pixels inside the image), and every
size is in pixels: no pixel size is read or used. `od_floored` is
`optical_density(rgb_yxc(rgb, "CYX"), check_white((255, 255, 255)))`'s count (normalization
contract §3.6).

**The rule `he_tissue_v3`** aims to keep every kind of
tissue: nuclei, dense epithelium, pale stroma, red blood cells and folds. It does not keep all of it:
of the tissue outlined by eye on eight 512 px areas of the seven public cores it was developed on, it
keeps 98.7 % (94.6 to 100 % per core), and 0.5 % of the glass outlined there. A pixel
is tissue when its grey is more than 3.5 % darker than the image's bare glass. **The glass** is found
from the exact joint histogram of the plane (`he_tissue_glass.plane_white`), pixels at 255 in all
three channels left out: of the levels of `R + G + B` whose band of 2 % on each side holds at least
1 % of all pixels and no fewer than any level in that band, in which each channel varies by less
than 4 % of its median (10th to 90th percentile), and which are at least 30 % of the 99.9th
percentile, the one with the most pixels (the brighter of two equal ones); its colour is the median
of each channel in the band. Pure white is the glass instead when it holds at least 1 % of the
pixels and either there is no such level, or the level is at 98 % of pure white or more and holds no
more pixels. With neither, no glass is found, and the colour is the median of each channel over the
pixels whose `R + G + B` is at least 0.95 times its 99.9th percentile. **The pixel rule**: one
component, `background`: `(R + G + B) / (glass R + G + B) >= 0.965`, on the pixels as read, in
float64, a pixel of exact black (0, 0, 0) counting as 1 (the filling of a canvas is empty space); opened by a disk of radius 2; then pieces under 800 px removed (they stay tissue), unless
the opened background is the whole image (a very small blank image stays empty); then the pieces of
the rest under 200 px added (they become background). `keep = not (background)`. No stain map takes
part (`E` and `H` are still computed on the plane rescaled to the glass, for the preview and the
pictures). Record: version 3, `white.peak`, `white.pure_white` and `white.otherwise`, the quantity
`(R+G+B)/glass(R+G+B), 1 where R=G=B=0`, the clean-up steps `fill_gaps_smaller_than_px` and
`absorb_islands_smaller_than_px`. The lineage's `fractions` keep their five keys: `nuclei` and
`red_cells` are 0.0, as neither is left out. Limits: a plane with no bare glass takes its palest
tissue as glass; so does one where even tissue of one colour covers more pixels than the glass, and
then without a warning (seen on made-up images, on none of the nine test images); glass more than 3.5 % darker than the glass found (uneven light, stitched tiles)
is kept; narrow gaps; an empty lumen more than
3.5 % darker than the outside glass is kept. Areas under different rules
are not comparable.

**One mask ID, one rule.** A mask type holding a published tissue mask of another rule record
(another rule, version or status) is refused before any pixel is read and before anything is
written (`ValueError`), naming a free ID.

**Warnings, never refusals.** `warnings` (on `TissueMaskResult`, `TissueMaskPreview`,
`TissueMaskArray` and, with each image, `TissueMasks`) holds plain sentences, printed by the
command and shown by the notebook card, also for a reused mask: when `fractions["kept"]` is at
least 0.95, when the plane shows no bare glass (`glass_found`
False: the search above found neither a level nor pure white; from the joint histogram, so the same
on both routes), and when pure white holds more pixels than
the level taken as the glass (`glass_found` `"unsure"`): white filling round a pale glass and pale
tissue on clipped glass cannot be told apart. None is recorded in the lineage line, and none changes the mask.

**Inputs, refused before any pixel is read** (a `ValueError` naming the position): the position
is resolved by its image path from `RunInputs.fovs()`, and a caller's `image_type`, axes, counts
or dtype are ignored; an image that is not the run's (`RunInputsError`); a unit not declared
`rgb`; more than one Z plane or time point; a pixel type other than `uint8` or a C count other
than 3; a run without a masks folder (not for the preview); an unknown rule; scikit-image missing
(`ImportError` naming the extra); an output mask ID refused as in §15.2 (experiment-v1 §3.2, a
declared ID, a case collision with a declared mask ID or source type, a mask type holding files
without a published `he_tissue_mask` line); a mask type holding a lineage line without
`purpose` (below); an existing output whose line differs from this call
in anything known before the read; an `inspection` other than the three values, an image key
the inspection writer cannot name (§24) or an `inspection/` the new mask's pictures cannot go
into (below). The plane is read with `RunInputs.read_plane` and its
fingerprint checked again after the read.

**Output (Spec ADR 0015 I3: a registered mask).** One `uint8` `(Y, X)` file, `1` kept and `0`
excluded, at `<output mask ID>/<the image's folders>/<position ID>.tif` in the masks folder,
published with its lineage line as in §15.2 (`publish_file`, the pending-line rollback). The file
is **compressed** (`he_tissue_file.write_mask`): one page, the axes named `YX`, strips of
`rows_per_strip(X) = max(1, 262144 // X)` rows (at most the image's height), each compressed on
its own with deflate at level 6 (TIFF compression 8, no predictor), the same bytes from either
route; it is re-read, its header checked and its pixels' digest compared before the line is
written. Compression changes the file's bytes, not the pixels `output.content_sha256` covers.
An all-zero mask is written as computed.
Declare it `representation = "binary"`, run preprocessing and the mask step again, and request
it as a region; it is never an object set (as objects it is `A_MASK_NOT_INSTANCES`). In memory,
never pass it as cell-mode labels: a `uint8` 0/1 array is one object there.

**Routes (Spec ADR 0005 BM15 amendment of 13 December 2026, TM1-TM11).** The mask is computed
on one of two routes that write **the same file, byte for byte, and the same lineage line**: the
whole-plane route (the plane read at once, as above) and the tiled route (for whole slides). The
route is an execution choice, never part of an identity: the rule record, `rule_sha256` and the
lineage keys are those of either route, and a mask written on one route is reused by the same
call on the other. `generate_tissue_masks(..., route=...)` takes a route or a
`RouteChoice(route, memory_limit, workers, inspection)` (the command's `--route`, `--memory-limit`, read as
`run`'s, and `--workers`). The notebook card offers the same four in a closed **Advanced** section
(issue #680: **Route**, **Memory budget**, **Workers**, **Inspection pictures**), built from the
same `RouteChoice` values, `parse_size` and `parse_threads` and refusing a wrong value in the card
before anything is read, its refusals naming those controls; untouched, its call is the defaults'. An unknown route or a budget or worker count that is not a whole number
of at least 1 is refused before anything is written. `route="auto"` (the default) takes the
whole-plane route when its plan (`Y * X * 112` bytes, plus about 6.3 MB for the joint
histogram and its counting buffer, whatever the plane's size) fits `memory_limit`, else the tiled route, decided
from the header before any pixel is read; `"whole_plane"` and `"tiled"` choose one. A route
whose plan is over the budget is refused naming the other route, and **no route switches to the
other by itself** after a refusal. The tiled route reads the plane by windows (`RunInputs`
window reads, ADR 0013): three row-band passes, one per channel, give the source
`content_sha256` (C order over `CYX`, as the whole-plane digest) and one exact
integer joint histogram of `R + G + B` and each channel, from which the white is taken by the
one function both routes call (`he_tissue_rule.white_from_histogram`, NumPy's `linear`
percentile and median reproduced on counts); the existing output is compared after these passes.
The mask is then computed by core tiles of 4096 px: the per-pixel stage on fixed 1024 px grid windows, the background's clean-up on the core tile with a halo
taken from the rule record (1002 px; clipped by the image
border, never padded), and only the core written. A rule step whose reach is not in the reach
table, a plan that cannot be made to fit `memory_limit` (below), a source layout the window reader cannot plan, or a context
window, grid window or band of 2^51 pixels or more is refused (`TiledRuleRefused`,
`TiledMemoryRefused`, `TiledLayoutRefused`, `reason` `rule_step`, `memory`, `layout` or
`window_size`), never approximated. The source fingerprint is checked before the first pass,
after each channel's pass, and after the write, before the mask is published; a change refuses
the call and nothing is published. **Memory (TM9).** Per worker, the tiled plan takes the larger
of two stages that never overlap within one worker: the per-pixel stage `A + S^2 * (b_pixel + 3)`
plus one window's read, and the clean-up `A * (b_clean + 2) + 2 T^2` (`A` the largest context
window's area, `T` the tile; a tile keeps copies of its cores, never their contexts). The plan is
then the largest of the passes' own terms (the bands, two live at once, with their per-pixel
histogram buffers; the workers, the per-pixel cache and the tiles waiting to be written; the
output re-read with its 1 MiB cache), plus what lives through every pass: two joint
histograms (the sum and one band's) and their counting buffer, the source reader's cache, and
the bookkeeping, a fixed 1 KiB for each grid window, core tile and band (their bounds, floored
counts and digests). The bookkeeping grows with the plane's area, so the plan does too, slowly
(about 12 MB for a 120 000 x 90 000 px plane); it is counted from the header, never left out.
A plan over `memory_limit` is made to fit without changing the mask (`he_tissue_tiled.fitted_plan`):
the source reader's cache (asked: what the image needs, at most an eighth of the budget) is made
smaller, down to a quarter; then one worker fewer is tried, again from the full cache; the last
worker may go without a cache. The budget is never raised, nor the tile size or the pictures
changed. What still does not fit is refused, the message starting with the `--memory-limit` that
is enough. The constants are measured, not guessed: `tools/benchmark_tissue_tiles.py --stages` measured
the per-pixel stage at 89.07, the clean-up at 14.0 and the whole-plane rule at 89.02 bytes per
pixel; the plan uses `b_pixel = 96`, `b_clean = 16` and, for the whole-plane route, 112 bytes per
pixel (`he_tissue_tiled.B_PIXEL`, `B_CLEAN`, `B_WHOLE`). The clean-up's piece sizes are at most
one `int64` per 2 x 2 pixels (the most 8-connected pieces a map can hold), within `b_clean`. A
plan bounds the working memory of the route's arrays and records, not the process's resident
memory: the interpreter, the libraries and the allocator come on top. The tiles are written in
place into an uncompressed working file (one strip, beside the output, never published), read
back by bands for its digest, each tile's digest compared with the computed one, then compressed
band by band into the mask file (the whole-plane route's strips and bytes), whose digest, read
back by bands, must equal the working file's; `fractions` are integer counts over the plane. The
working file needs the mask's uncompressed size on disk while the mask is written. Before an
existing mask is reused on either route (on the whole-plane route before it is read whole), or a
tiled one is published, its stored header is checked against the plan (one page, `(Y, X)`,
`uint8`, deflate strips of the planned height) and only then its digest compared: a file that is larger, of another dtype or of another
layout is not the mask, even when its planned rectangle holds the same bytes. The inspection
thumbnail makes the same check. `workers` threads compute tiles on the tiled route; the output does not depend on
them. `TissueMaskResult.execution` records the route (`route`, `chosen_by`, `memory_estimate`,
`memory_limit`; on the tiled route also `tile`, `sub_window`, `halos`, `passes`, `workers`, `workers_asked`,
`reader_cache`, `reader_cache_asked` and `whole_plane_estimate`); nothing about the route is written beside the mask. The preview is
whole-plane only and refuses a plane whose whole-plane plan is over `memory_limit`, naming the
written mask's inspection thumbnail (`he_tissue_thumbnail.tissue_mask_thumbnail(run, result)`,
the ADR 0015 rendering of the mask read by windows, a `Thumbnail` whose `png` is the picture) as
the way to look at a whole slide; the notebook card **Make an H&E tissue mask** shows it after
writing an image computed by tiles. The command line shows no picture. The mask step
(`masks`) reads a mask over its memory limit by row bands, with the same results (§15.1).

**Lineage line** (BM15 schema, same `mask_lineage.jsonl`), keys in this order: `source`
(`root` `"experiment"`, `image`, `axes` `"CYX"`, `shape` `[3, Y, X]`, `dtype` `"|u1"`,
`content_sha256` of the pixels read), `output` (§15.2's file object, `root` `"masks"`),
`operation` `"he_tissue_mask"`, `rule` (the complete canonical rule record, with the SHA-256 of
`skimage.color.hed_from_rgb` as imported, float64 little-endian C order), `rule_sha256` (SHA-256 of
`json.dumps(rule, sort_keys=True, separators=(",", ":"))`), `code` (`preprocessing` and
`normalization`, each `distribution`, `version`, `verified`, `record_sha256`, `vcs_commit`,
`reason`), `reusable` (both identities verified), `numpy_version`, `scikit_image_version`,
`scipy_version`, `image_type` `"rgb"`, `rgb_header_override` (`declared` and that image's
recorded override item, or null), `pixel_size` (the recorded X and Y size, unit and source, or
null; information only), `fractions` (`kept`, `nuclei`, `red_cells`, `background` of all pixels,
and `od_floored`), `helper` `morphobricks_preprocessing.RunInputs.he_tissue_mask`,
`helper_version`, `purpose` `"tissue_region"` (the last key, Spec ADR 0005 BM15 as amended on
15 December 2026, ADR 0015 I3: one of `tissue_region`,
`cells`, `nuclei`, `fibres`, in the producer record only; a reader refuses another value under
`he_tissue_mask`). A code identity is verified only for a non-editable install whose `RECORD` is
readable (its exact bytes hashed) and places at least one import package, each of its import packages
loaded from that installation, and the installed `RECORD` the
one noted when the package was loaded (`replaced_since_loaded`: a package replaced in a running
Python runs its earlier code; issue #539, owner decision of 23 December 2026). The installed files are not hashed again, so a file edited by hand in an installed package is not noticed (owner decision of 24 December 2026); otherwise `verified` is false and `reason` names the first failed check.

**Retry (BM15's own comparator).** An existing output is the same computation, and the call is a
no-op (`published` False), only when both lines are `reusable`, they are equal in every key
except `output.content_sha256` and `fractions`, and the file still has its digest. Anything else
is refused, never overwritten: another source (equal pixels included), code identity (the same
commit with another `RECORD` included), library version or rule record (provisional and frozen
included), and every line with `reusable` false. An unverified mask is written but never reused.
The stored file must also be laid out as written (one page, the planned shape, `uint8`, deflate
strips of the planned height) before its digest is compared.

**Masks written before compression and `purpose`** (preprocessing 0.10: uncompressed, one strip, a
line without `purpose`; Spec ADR 0015 F3) are no longer read (owner, 26 December 2026): their line
is refused, before any pixel is read, naming the rebuild (another output mask ID, declared `binary`
and checked by the mask step; or the old mask type removed and the command run again). Nothing is
converted in place. An uncompressed file under a line with `purpose` is a collision ("stored
uncompressed").

**Inspection outputs (Spec ADR 0015 I1, I2; `he_tissue_inspection`).** `inspection =
"thumbnails"` (the default; the command's `--inspection`, `RouteChoice(..., inspection)`),
`"none"` or `"full"`, outside the identity (§24). The pictures go to
`<output mask ID>/inspection/<image key>/` in the masks folder, for example
`HETissue/inspection/CTRL/rep1/single/a/tissue.R.png`: ADR 0015 I1's
`<output>/inspection/<image key>/`, where `<output>` is the folder this command writes, the
mask-type folder. It is never the preprocessing run folder: a generated mask leaves "the run
folder [...] unchanged" (ADR 0015 IC5), and ADR 0007 RE9 keeps every output out of it. It is not
the root of the masks folder either, where each folder is a mask type and two mask IDs would
share one image key. `tissue-mask` is not an ADR 0007 entry (it writes no run record, and an entry
may not write into the masks folder); that its pictures go into the masks folder is the owner's
decision (15 December 2026). One `inspection/`, with one `inspection.json` (`brick` `"tissue-mask"`)
at its root, serves every image of the mask ID. Written through §24's writer, it holds for each
of an image's channel IDs `<image key>/input.<channel>.png` (the RGB plane as read,
`colour_scale` `"measured"`, limits 0 and 255) and `<image key>/tissue.<channel>.png` (the mask,
a boolean region, over that channel). That is the declared inventory
(`he_tissue_inspection.declaration()`, declared in the code: with no entry there is no
`entry_settings.json` to hold it, ADR 0015 I1a; IC1 checks an image's pictures before its mask is
published). Once an image, with a legend (§23), `he_tissue_shown` adds `stain_hematoxylin.png` and
`stain_eosin.png` (kind `transform`: the `H` and `E` signals, `colour_scale`
`"display_only"`; the rule compares neither, and the caption says so) and
`excluded.png` (kind `region`: the rule's one component, the background, after
clean-up, together exactly the mask's 0, in `OVERLAY_PALETTE` 3 over the green channel;
`source` names the `regions` and the `channel_index`). So an image has nine
pictures. None is declared `full`: the mask file is the full-resolution region, and full-resolution
stain maps and regions, which ADR 0015 I2 and IC4 require, are missing (#714), so `"full"` writes the same
pictures (`inspection.json` records `"full"`). `"none"` renders and writes nothing but the mask.
The pictures come from what the run measured: the
whole-plane route reduces the plane and the mask it holds; the tiled route reduces each
channel's row bands as its source passes read them (regrouped on the thumbnail's blocks) and the
mask by windows of its working file, once checked; the stain signals and the regions left out
are summed as each window and tile is computed (`BlockSums`); both give the same bytes (§23).

Masks are published image by image, and so are their pictures. Each image's are written under a
hidden temporary name in the masks folder (`mask_lineage.staging_prefix`, from the mask's path),
checked, then moved into `inspection/` once the mask is published (§24, `put_image`); the folder
therefore holds the images written so far (a run of some images, `--image`, adds those; a later
run adds the others), and no run touches another image's pictures. A failure before
the mask is published leaves nothing, and a staged folder a stopped process or a failed rename left is removed by
the next call for that mask (`roll_back_pending`, and before any read), which also drops the
entries of `inspection.json` whose pictures were not put in place. A mask published just before
the process stopped is then reused without pictures, or beside those of the earlier mask it was to
replace, and says which.

Before any read, a new mask is refused when `inspection/` is not exactly what its `inspection.json`
names (a file or folder added, a picture missing, no record, another brick's, a link); when it was
written with another `inspection` (its one record names one value); or when what it holds for this
image is not exactly the pictures `tissue-mask` writes for it. Those, left by a mask no longer
there, are replaced when the mask is written again, and refused with `"none"`, which writes none
in their place. So a picture edited under its own name is
replaced too: keep edits elsewhere. Nothing else is ever removed or overwritten. A new mask with
`"none"` is refused beside this image's pictures whatever else the folder holds. With pictures, an image in a
condition folder named `inspection` is refused too: its mask would be in that folder.

**A batch lists the folders once** (`generate_tissue_masks`, the command `tissue-mask` and the
notebook card; owner decision of 22 December 2026, #468). The files of the output mask type and
what `inspection/` holds are read before the first image, then kept up with what the batch itself
writes (`he_tissue_reuse.BatchChecks`). A mask of the same type that another program adds while
the batch runs is therefore found after the last image, not before the next one: the type folder is
then listed again and the lineage read once, and a mask without its line, of this call or another's,
makes the batch fail (exit 1), naming it and what to do (`he_tissue_reuse.lost_lines`). Each image's own mask path, pictures
folder and lineage lines are still checked before it is computed, so no mask and no picture of
another program is overwritten. `inspection.json` is the one file the batch writes again for each
image: it is read again when another program wrote it since the last image, so that the entries of
another call for the same mask ID are kept (two calls that write it at the same moment can still
lose entries: one process at a time). An `inspection/` removed while the batch runs is made again, with
the pictures of the images still to come. `RunInputs.he_tissue_mask` lists the folders at each call.

A reused mask keeps the inspection it was written with (owner answer 3):
`TissueMaskResult.inspection_note` and the command say so when another was asked (a reused mask
without pictures is said to have none, without guessing why). Each picture's `source` names the
mask's path, its rule and the digests of the image and the mask it shows (`image_sha256`,
`mask_sha256`, its lineage line's `content_sha256`); when they are not those of the reused mask's
line, the note says that the pictures are of an earlier mask (a process stopped before they were
replaced). `TissueMaskResult.inspection` names
the folder of the pictures a call wrote. Mask discovery skips `<mask type>/inspection/` when it
holds `inspection.json`, so the mask step never takes the pictures for masks; a TIFF file there
that the record does not name is the warning `mask_in_inspection_folder`. One process at a time
writes a mask type: two at once can lose pictures. The lineage is read again right before a mask's
line is written, and a mask of another rule written meanwhile under the ID refuses this one there;
nothing is locked, so two calls that write their lines in the same instant can still lose one, which
the check after the last image reports, or mix two rules. The pictures are in
no run record: `tissue-mask` writes none. Memory: both plans count the pictures,
`B_INSPECTION` = 128 bytes per thumbnail pixel (at most 128 MiB) and `B_SHOWN` = 48 per pixel of
the pictures with a legend (at most 42 MiB); measured 145 of 176 together.

**Reading.** `mask_lineage.read_lineage` selects the schema by `operation`: BM12's two operations
select §15.2's keys, `he_tissue_mask` selects these; a line of neither operation is refused, as
are BM12 keys under a BM15 operation and the reverse, a `root` of `"experiment"` anywhere but a
BM15 `source`, and a `rule_sha256` that is not its rule's digest. A key repeated in one JSON
object at any depth is refused in both schemas.

### 15.4 The H&E tissue mask of an array, with no run

`he_tissue_mask_array(rgb, *, rule="he_tissue_v3") -> TissueMaskArray` (owner decision of
17 November 2026: in preprocessing) computes §15.3's rule on one image array in memory, for
users who have pixels but no MorphoBricks run (a script, another brick's folder command). **The
rule is the same provisional `he_tissue_v3`**, and the computation is the run route's own: the
array is moved to `(3, Y, X)` and given to the one function `RunInputs.he_tissue_mask` and
`preview_he_tissue_mask` call after their read (`he_tissue_mask.rule_on_plane`), never a copy,
so the mask is bitwise equal to the file the run route writes for the same pixels (tested on the
synthetic image of the design, four PI-style images, the §1 boundary colours and a crop of a real core). The rule's limits are
tested on both sides (`test_he_tissue_v3.py`, `test_he_tissue_rule.py`).

**Inputs, refused before any computation**, nothing converted and no axis guessed: an input that
is not a plain `numpy.ndarray` (a subclass such as a masked array, a list, `None`: `TypeError`;
for a subclass the message suggests `np.asarray(rgb)`); a rule that is not one ID, a `str` (a
list, `None`: `TypeError`, in the run route too);
a pixel type other than `uint8`, or a shape other than `(Y, X, 3)` (R, G, B last) with `Y, X >= 1`
(`ValueError` naming what was found); an unknown rule (`ValueError`); scikit-image missing
(`ImportError` naming `pip install "morphobricks-preprocessing[he-mask]"`). The input checks
import nothing of the extra; scikit-image, normalization's `stain` module and the helper's
module are imported only past them, never by `import morphobricks_preprocessing`. Like the run
route it takes no pixel size (sizes are pixels), no white (found from the plane) and no thresholds.

**Result.** `TissueMaskArray` (frozen): `mask`, boolean `(Y, X)`, `True` kept (a region, BM3;
being boolean, an in-memory consumer refuses it as an object set, BM4); and `record`, a frozen
`TissueMaskArrayRecord`: `rule_id` (`"he_tissue_v3"` by default), `operation` (`"he_tissue_mask"`),
`rule_text` (the complete rule record in its canonical JSON, keys sorted and no spaces: exactly
the text `rule_sha256` is the SHA-256 of, as UTF-8; `rule` returns it as a new dict, with
`rule_version`, `status` `"provisional"` and `provisional`), `rule_sha256`, `code` (BM15's code
identities of `preprocessing` and `normalization`, read-only, `verified` and `reason` as found),
`code_verified` (both verified: the run route's `reusable`), `numpy_version`,
`scikit_image_version`, `scipy_version`, `fractions` (`kept`, `nuclei`, `red_cells`,
`background`, `od_floored`), `helper` `morphobricks_preprocessing.he_tissue_mask_array` and
`helper_version`. These values equal the run route's lineage line in every key the two share
(`operation`, `rule`, `rule_sha256`, `code`, the three library versions, `fractions`).
`to_dict()` gives them as plain JSON values, keys in that order, for a caller to record.

**Not a run artifact (Spec ADR 0005 BM15).** BM15 governs a derived region mask written in a
run: a file in the masks folder with its lineage line, declared by the user and checked by the
masks step. This function reads no run, writes nothing and makes no lineage line, so nothing it
returns can be declared, checked or reused as a run's mask, and its record has no `source`,
`output`, `image_type`, `rgb_header_override` or `pixel_size`. An unverified code identity is
stated, not refused (nothing is reused in memory). **For MorphoBricks runs the run route
(§15.3, with lineage) remains the route.**

### 15.5 Segmentation hand-off (masks made by an outside tool, by channel ID)

`morphobricks_preprocessing.segmentation_handoff` and `.segmentation_record` (numpy and
tifffile only; no segmentation tool is imported or required) are what a segmentation notebook
needs from this brick. They make no decision for the tool and guess nothing.

| Function | Rule |
|---|---|
| `images_to_segment(inputs, mask_type, masks_root)` | The run's images with no mask of that type, decided by **preprocessing's own pairing**: the masks folder and the label images inside OME-Zarr images (the discovery the run and the mask step use), checked by the run's own rules (`mask_names_differ_in_case`, `duplicate_mask`), so the list and the next run cannot disagree: either layout of §15, any case in folders, name and type (`cells` is `Cells`), any TIFF extension; an OME-Zarr image with a label image of the type has its mask and is not listed. Excluded images are not in the run, so never listed. Refuses a masks folder that breaks the folder rules (§15 Folder) or that the run itself would refuse (an ambiguous mask, a link leaving the folder), and a mask type that is not one folder name. |
| `segmentation_input(inputs, channel_ids, fov, z=0, t=0)` | The channels **by canonical ID** as a `(C, Y, X)` array of the stored values, in the order of `channel_ids`. Resolved with `RunInputs.resolve_request(Request(channel_ids))` and `require()`: every refusal of the resolver passes through with its code and message (`A_SCOPE_INCOMPLETE` for a channel some images lack: choose channels every image has; `A_RGB_NOT_SUPPORTED`). Each channel is read at the C index the image stores it at (`FovSelection.index_of`), never at a position. An image with more than one Z plane is refused (Z stacks are not supported, #438); a time-lapse is read one time point at a time (`t`, from 0). `resolve_segmentation(inputs, channel_ids)` resolves once for the whole run and returns a `SegmentationPlan` whose `read(fov, z=0, t=0)` gives the same array; `segmentation_input` resolves on every call, so a batch uses the plan. |
| `mask_path(masks_root, mask_type, fov)` | `<masks>/<type>/<the image's folders>/<position ID>.tif` (the first layout of §15). |
| `write_mask(masks_root, mask_type, fov, labels, inputs, *, overwrite=False)` | Checks the labels first, then writes: 2D, the image's Y and X (header only), an integer or boolean type (floating point is refused even when whole), values from 0 to 2,147,483,647. Writes `int32` with zlib compression and the axes named `YX`, to a temporary file moved into place, so a reader never sees half a mask. A mask that the run's pairing finds for this image and type (any case, either layout, any extension, or a label image inside an OME-Zarr image) is refused, naming it, unless `overwrite=True`; then only the file at `mask_path` is replaced, and a twin elsewhere is still refused. Without `overwrite` the name is first claimed with an exclusive create (`O_CREAT | O_EXCL`, which fails if anything is there) and the finished file is then moved over that empty placeholder, so two writers never replace each other's mask and no hard links are needed (a Google Drive mount has none); a failed move removes the placeholder (only while empty), and a process killed in between leaves an empty file that the next write refuses as an existing mask. The masks folder may not be inside the experiment or the output folder, nor hold either (the folder rules of §15; a masks folder inside the run's output folder is a `SegmentationError`). Images with more than one Z plane are refused. **Time-lapses (T > 1, #744):** `labels` is one such label plane per time point, in order (a `(T, Y, X)` array or any iterable of planes; fewer or more planes than the image's time points are refused). They are written one plane at a time, each checked as above, into one `int32` zlib-compressed TIFF with one page per time point and the axes named `TYX` (BigTIFF when the uncompressed stack would pass 4 GiB), so the mask step reads them without `mask_axes`; at most one plane is held in memory. The temporary file is finished before the type's write lock is taken, then published under the lock as above. Labels are not linked across time points: each plane is segmented on its own, and the same number at two time points does not mean the same object. |

`<masks>/<type>/segmentation_record.json` (`SegmentationRecord`, `SegmentationBatch`,
`write_record`, `read_record`, `mask_sha256`, `record_version` 2, the only one read) is provenance only and an
**append-only history of batches**, so a second batch (another model, other parameters) never
erases how the first batch's masks were made. A batch holds `batch_id` (unique in the file),
`tool` and `tool_version`, `model` (`name`, `file` or null, `sha256`), `parameters` (a JSON
object), `channel_ids`, `purpose` (`cells` or `nuclei`, the output chosen, or null when it was not
stated; one of the producer record's words, never read from the type's name), `device` (`cuda`, `cpu` or `mps`, always stated), `run_folder`,
`run_manifest_sha256` (of the manifest the run was read from, `RunInputs.manifest_sha256`; a job given another is refused), and `images`: one entry per image (its path relative to the experiment,
once per batch), `status` `written`, `skipped` or `failed`, a `message` (required for
`failed`) and `mask_sha256`, the SHA-256 of the file written (required for `written`, null
otherwise). The Cellpose batch writes the `message` of a time-lapse's `written` entry as its number of time points and that its labels are independent per time point, not linked across time points (no key of its own). `new_batch_id()` makes a batch ID that is unique (the UTC start time and 8 random hex characters, so two batches started in the same second differ); an ID chosen by the caller must be unique too, since a repeated one is refused only when the record is written, after the masks. `write_record` holds an exclusive lock file (`.segmentation_record.lock`, beside the record, created with `O_CREAT | O_EXCL` and removed at the end only while it still names this writer; the run's own lock, `lock_file.exclusive_lock`) while it reads, changes and rewrites the record, and refuses at once, naming the holder, when another writer holds it (it never waits; delete the file only when no writer is running). `write_record` adds a batch; the same `batch_id` again (a batch written as it
progresses) is accepted only if everything but the images is equal and no earlier entry is
dropped or changed, otherwise it is refused and the file is left as it was.
`SegmentationRecord.latest(image)` gives the newest written entry of an image. The record is
checked on writing and on reading; an unknown version, an unknown or missing key, a value
outside its set, a batch ID twice or an image twice in a batch is refused, never repaired.
The mask type is checked with the rules the masks step applies to a discovered type
(`check_identity_text`: no surrounding whitespace, not `NA`, `nan`, `none`, `null`, `n/a` or
`<NA>`; Unicode NFC; one folder name) before anything is written. The masks step skips this
file silently when it is directly in a type folder (it is not a mask; the same name deeper
warns `mask_without_image`), and nothing reads it to decide anything.

The helper refuses what the run would refuse, before writing: an ambiguous mask or a link
leaving the folder, **any discovered mask type** that cannot be a `source_type` (the run's
`_description_name_issues`: `R_MASK_TYPE_NAME_INVALID`, a decomposed name; also for a type
other than the one asked for), a mask type spelled in two ways (`mask_names_differ_in_case`)
and an image with two masks of the type (`duplicate_mask`). A mask type whose name differs only
in case from an entry of the masks folder, even an empty folder or one holding only a record
(`cells/` when `Cells` is asked), is refused by `images_to_segment`, `write_mask`,
`write_record` and so `run_batch` (`check_mask_type_folder`, `mask_type_differs_in_case`,
#459), the same on every file system, naming both: on Windows and macOS they are one folder.
Use the existing folder's exact name or another mask type; nothing is renamed or merged, and
the exact name stays allowed. A mask is never silently replaced:
without `overwrite` the name is claimed exclusively, so it works on a file system without hard
links (a Google Drive mount) too.

`write_mask` holds one exclusive write lock per mask type, `<masks>/<type>/.segmentation_write.lock`
(the run's lock file mechanism, `lock_file.exclusive_lock`), from the check for another mask of
the image to the published file, **in both modes**: an overwriting writer and a default writer
can never replace each other's mask. A held lock is refused at once, naming its holder; only a
finished time-lapse stack (staged before the lock is taken) first waits for it, up to
`STAGED_LOCK_WAIT` (120 s, #759), then is refused the same way and removed. A killed writer leaves it, and the message says to delete it. Like the
record's lock it is a dot-file, skipped by the masks step. The optional `on_published(path)` callback runs right after the publish, still under the lock (take a hash and write the provenance there; it is not called when the write is refused). If it raises (any exception, `KeyboardInterrupt` too), the write is **rolled back under the same lock** and the error propagates: with `overwrite=True` the earlier mask was first copied to a hidden file beside it (`.<name>.previous.<random>`, a dot-file the masks step skips, removed once the callback returns) and is moved back over the new one byte for byte, with its mode; a new mask is removed. A rollback that cannot restore or remove is a `SegmentationError` naming both files, and the copy is kept. The rollback is unconditional: it happens on **every** exception from the callback, even one raised after the callback had durably committed its provenance, so a callback that commits must reconcile its own post-commit failures (keep the mask and not raise, or undo its commit) before it raises; `write_mask` has no committed-state protocol. The provenance record is written atomically (a temporary file replaced into place) but **not fsynced**: that protects readers from a half-written record, not a power loss, after which a record or mask may be missing or stale. A lock holder carries a random
token, so a lock deleted and retaken is never removed by its earlier holder. Limits: the lock
protects the writers of one computer (not a Drive folder open in two Colab sessions); a
reader may briefly see a **zero-byte placeholder** at the mask's name while a mask is being
written (the claim before the move); and preprocessing must **not be run on the masks folder
during a batch** (a run could read that placeholder or a half-written batch). A placeholder
left by a killed writer is deleted by hand.

The shipped Cellpose notebook builds on this hand-off and adds no rule of its own to the masks
(`segmentation_cellpose`, `segmentation_cellpose_model`; Cellpose, `torch` and `dinov3` are
imported only inside functions, so importing the brick and discovery stay inert). Cellpose
4.2.1.1 is pinned and is not a dependency. Each of its silent behaviours is a refusal here: a
model is one of `cpsam_v2`, `cpsam`, `cpdino`, `cpdino-vitb` or an existing file, checked before
loading, and the weights file the loaded model reports must be the one asked for; a device
(`cuda`, `mps`, `cpu`) is always stated and an unavailable one is refused. After loading, **every parameter and every
buffer of the loaded network (`model.net`) must be on a device of the requested type** (`cuda:1`
counts as `cuda`; the index is not compared); a network that lists no tensors is refused.
Cellpose's own `model.device` is not evidence (it only repeats the device it was given), and
nothing beyond the network's tensors is verified. The device is the placement of the network's tensors; Cellpose's own post-processing is not
covered by it: Cellpose may move the flow-threshold quality step to the CPU when GPU memory is
short, and always computes the masks from the flows on the CPU on `mps`; that is Cellpose's
behaviour, **not refused**, and the batch records it as a note. Built-in weights are never
downloaded by Cellpose: choosing a built-in model and loading it is the consent to download that
model's file (owner, #574), which `segmentation_cellpose_weights` fetches from
`mouseland/cellpose-sam` at a pinned commit (`WEIGHTS_REVISION`) and accepts only with its
pinned size and SHA-256 (`PINNED_WEIGHTS`); a copy already in Cellpose's model folder must match
too, else it is refused and left as it is; the file's identity (device, inode, size, modification
time) taken when it is hashed must be unchanged right before and after Cellpose loads it, else
the load is refused. A failed or blocked download is a refusal naming the
model and the URL (a local write error names the folder instead); nothing partial is kept and no other model is used. Cellpose is then given
the file's absolute path. While `model.eval` runs, torch's `UserWarning` starting "Sparse
invariant checks are implicitly disabled" from the `torch` or `cellpose` modules is filtered
(`warnings.catch_warnings`, never a global filter); it does not affect results. More than
three channels are refused (Cellpose reads the first three by position); a blank diameter is
the model's native scale, never an estimate and never 0, and a diameter that gives fewer than one
flow iteration (`int(200 / rescale)` is 0) is refused, never raised to 1. The batch's `model` holds the model
name, the weights file name (or the custom file's path) and its SHA-256, and its `parameters`
every effective setting (diameter in pixels or null with its meaning, thresholds, the **full**
normalisation dictionary given to Cellpose (its defaults read from its module at call time, with
the user's values applied) and the flow iterations `niter` (`int(200 / rescale)`, passed
explicitly), batch and tile size, `channel_axis` 0, device type, versions, `weights_downloaded`,
`weights_source` (the pinned URL, `.../resolve/<revision>/<name>`), `weights_repository` and
`weights_revision` (all three null for a model file), the device `notes` and, for a DINOv3
model, `dinov3_commit`, `dinov3_source` and `dinov3_installed`). The batch ID is the record's
`new_batch_id()`. The DINOv3 package (the code of the `cpdino` networks) is installed on the
first load of a `cpdino` model when none is installed, with `--no-deps` at a pinned commit, the
head of its default branch on 22 November 2026, which is **not verified against `cpdino`**; a
DINOv3 of another commit is refused, not replaced. Cellpose imports it only when first imported
(`cellpose.vit`), so a DINOv3 installed after that needs a restart, and the load says so.
Two-dimensional images only. **A mask the batch publishes is never left without its record
entry**: each mask's SHA-256 and the record write (the batch so far, the same batch ID growing)
happen in `write_mask`'s `on_published`, **under the type's write lock**, before the next image
starts (lock order: the type's write lock, then the record's lock; never the reverse). So a
second batch cannot publish this type between a mask and its record entry, and the latest record
entry of an image always names the bytes on disk. An entry that would not be the image's newest
(a batch recorded after this one started already wrote the image) is refused. If hashing,
that check or the record write fails, even by an interrupt, `write_mask` rolls the write back under
the same lock (an overwritten mask restored byte for byte, a new one removed; a rollback that
cannot is a loud error naming the files), the image is `failed` with the error and `rolled back:
earlier mask restored` or `rolled back: the new mask was removed`, the images not yet started are
`failed` as `not started`, and the batch stops (`BatchResult.stopped`). A retry without
`overwrite` shows an existing mask as `skipped` only when its SHA-256 is that of its latest
`written` entry; otherwise (no entry: `exists without provenance (not made by a recorded batch)`,
another SHA-256, a twin elsewhere, or not readable) it is `needs_attention` in the table and the
counts (recorded as `skipped` with that reason); the model that made it is not guessed.

## 16. Shared rules for other bricks

Rules every MorphoBricks brick applies in one way live here as public functions; other bricks
call them instead of keeping copies (the code rules' `RESERVED_NAMES` fail a copy).

| Rule | Function | Detail |
|---|---|---|
| Length units | `space_unit(text)`, `to_micrometers(value, unit)`, `SPACE_UNITS`, `UnsupportedUnitError` (`physical_sizes`) | Microscopy units only: `pm`; `Å`/`angstrom`; `nm`; `µm`/`um`/`micron(s)`/`micrometer(s)`/`micrometre(s)`; `mm`; `cm`; `m`; with each name in US and British spelling and in the plural (`nanometre`, `millimeters`, ...). Symbols of two letters or fewer are matched exactly (`Mm` is not `mm`), longer names in any case; ImageJ's `\u00B5` is decoded. `space_unit` returns the OME-NGFF name (`"micrometer"`), None when no unit is given, and refuses any other unit by name (`UnsupportedUnitError`); `to_micrometers` converts a positive finite length (any real number: Python or NumPy integers and floats such as `np.float32`; a bool, complex or text is a `ValueError`), None when the length or its unit is not known, from the shortest decimal of the value's double (`repr`) with its point moved by the unit's power of ten and rounded once (no binary factor, no `decimal` context): a value parsed from a decimal of at most 15 significant digits is the decimal written, so the same length written in any of these units gives the double that length written in micrometres gives (`9` nm is `0.009` µm and `108.37` nm is `0.10837` µm); at 16 or 17 digits two decimals can give one double, and the one written is not known; the result is always positive and finite: a length that overflows or underflows in micrometres (`1e308 m`, `1e-320 pm`), or a whole number beyond the float range, is a `ValueError` naming it (defined in `length_units`, re-exported by `physical_sizes`). `PhysicalSizes.micrometers` converts with it, and is None for such a size. This brick's readers (§2) use the same table. |
| Plain-TIFF resolution | `read_physical_sizes` | A TIFF's resolution tags give a pixel size only with OME or ImageJ metadata and a unit; a plain TIFF (scanner or image-editor dpi) is uncalibrated, never converted from inches or centimetres. An Aperio SVS file's pixel size is its `MPP` (micrometres per pixel, in the description; §2), never its resolution tags or magnification. |
| Labels | `check_labels(pixels, name)`, `LARGEST_LABEL` (`masks`) | A mask holds whole-number labels from 0 (background) to `LARGEST_LABEL` = 2,147,483,647: MorphoBricks labels are int32 in every brick. A negative label, a label above the limit, or a pixel type that is not integer or boolean is refused with a `ValueError` naming the mask and the value. `read_mask`, `read_mask_file`, the mask window reader, `piece_counts`, `pair_counts`, `scan_masks` and `border_rule.checked_labels` call it. |
| Header axes | `header_axes(meta)`, `named_axes(meta)`, `series_axes_from_metadata(series)` (`metadata`); `PLACEHOLDER_AXES`, `OPEN_AXIS` (`axis_names`); all at the package top level | The axes an image's own metadata names, as `tifffile` reads them with length-1 axes left out (`tifffile` keeps Y and X even of length 1, so an image one pixel high is `YX`): OME, ImageJ and `tifffile` "shaped" metadata (`{"axes": "CYX"}`), a plain 2D `YX` (or `YXS` RGB) TIFF, and an OME-Zarr image's OME-NGFF axes. None when an axis is a placeholder (`I`: a plain stack of pages; `Q`: shaped without axes, or an OME-NGFF axis of another type), or the image does not open: the file does not say which dimension is depth, time or channel. `named_axes` gives the rule position by position, with `?` (`OPEN_AXIS`) for a dimension the metadata does not name: a placeholder, and, in a plain stack of pages without axis metadata (`IYX`, `QYX`, `QQYX`; `TiffMetadata.axes_from_metadata` False, from `series_axes_from_metadata`; True, the strict reading, for a header built by hand), the `Y` and `X` too, which only say where each page's rows and columns are stored (a (Y, X, C) array written without metadata reads as `QYX`). `header_axes` gives axes exactly when nothing is open. The axis check (§2) compares confirmed roles with `named_axes`. |
| Mask files | `read_mask_file(path, *, z=, t=)` (`masks`) | Reads one plane of a TIFF mask or of an OME-Zarr label image (`<image>.zarr/labels/<name>`) given by its path, with `read_mask`'s rules (§15): its axes are its own metadata's, Y and X plus at most a Z and a T axis named so, length-1 axes other than Y and X left out (a mask one pixel high or wide is read as a 2D array); any other or unnamed dimension (a plain stack, `IYX`; a `C` axis) is refused, the message giving the header's axes and shape and the dimension that is not named, never taken for depth or time; `z` and `t` are required for a mask with that axis; integer or boolean pixels; labels checked with `check_labels`. A mask that keeps several planes together is read in parts, or refused over 1 GiB (§9.1, issue #71). A `ValueError` names the file and the problem. |
| Identity | `FOV_KEY`, `check_identity_text(value, field)`, `check_plane_index(value, axis)`, `check_identity_case(keys)`, `MISSING_TEXT`, `IdentityError` (`discovery`) | `FOV_KEY` = (`condition`, `biological_repeat`, `technical_repeat`, `position_id`), the position key of §1. `check_identity_text` accepts a label or `position_id` that is text without leading or trailing whitespace and not `""`, `NA`, `nan`, `none`, `null`, `n/a` or `<NA>` in any case (`MISSING_TEXT`); `check_plane_index` accepts None or an integer of at least 0, a Python `int` or a NumPy integer (returned as a plain `int`), and refuses everything else (bool, float, `"1"`) without converting it. Both raise `IdentityError` (a `ValueError`) naming the field and the value. Discovery applies the text rule to every folder and image name (`invalid_name`) and refuses names of one level that differ only in case anywhere in the experiment (`case_conflict`, §1). `position_id` keeps its own scope: unique within its technical repeat, ignoring case (`duplicate_position_id`). `check_identity_case` applies the same case rule to identities a brick reads from a table, one key per row in `FOV_KEY` order (or the three labels): a label of one level spelled two ways anywhere in the run, or two `position_id` values of one technical repeat equal ignoring case, raise `IdentityError` naming both spellings; the same key may repeat (several planes of one position). |
| Sources of a run | `check_sources(manifest, experiment_root, relative_paths, *, image_axes=, identities=)` (`sources`), `source_signature` (`inventory`), `file_sha256` (`manifest`) | The checks a brick makes before using a run's table for some images; file runs are read through `RunInputs` (§9.1), which also checks masks. Only a manifest of a version this package reads is read at all (§9: version 8). Each image must be in the manifest (`images_not_in_manifest`), still exist (`images_missing`), and be unchanged by `source_signature`: its size and modification time; for an OME-Zarr folder its files' total size, newest time and inventory digest, so a rewritten chunk counts (`images_changed`). Its recorded `position_id` must be the one its name gives; with `identities` (`FOV_KEY` order), its labels and `position_id` must be the caller's (`identity_differs`, also for an entry without a `position_id`). With `image_axes`, the caller's axes must give each axis the role recorded for the file (`FileEntry.roles`; an entry without roles fits no axes, nothing is resolved from the header in their place); an axis without a role (length 1) fits any letter (`axis_mapping_mismatch`). **Axes naming a letter more than once (case ignored, `"YYX"`) are a caller error: `check_sources` raises `ValueError` for the whole call, naming the image and letters, before any image is checked and with no issue list returned, as for `image_axes` or `identities` missing an entry**. All errors, naming their images. `check_sources` does not read the table: a brick checks the table's own bytes with `file_sha256` against the manifest's `histogram_table_sha256` (its `histogram_table_content_sha256` is the table's content identity, and it holds no `csv_sha256`). |
| Masks named as images | `mask_name_issues(leaves, mask_names=(), excluded=())`, `images_named_as_masks(leaves, suffixes=MASK_NAME_SUFFIXES)`, `mask_folder_part(path)`, `MASK_NAME_SUFFIXES`, `MASK_FOLDER_WORDS` (`mask_names`; `mask_name_issues` also from `discovery`) | Discovery's error `image_named_as_mask` and warning `mask_folder_in_experiment` (§1), for every brick. Names are compared in lower case across the whole experiment; the longest `position_id` owns a file, an image of the same folder first. `mask_names` adds the caller's expected mask names (`cells` for `f1_cells.tif`) to `MASK_NAME_SUFFIXES`; `discover_experiment` gives none. A folder counts as a masks folder when a word of its name (`CellLabels` is `Cell` and `Labels`) is in `MASK_FOLDER_WORDS`. `images_named_as_masks` returns the `(image, owner)` pairs of that detection for the caller's own name endings (`["_cells"]`), for a brick that acts on the files itself. |
| Pixel sizes | `same_pixel_size(a, b, roles=("X", "Y"))`, `pixel_size_groups(sizes, roles=)`, `PIXEL_SIZE_TOLERANCE` (`physical_sizes`) | Two pixel sizes are the same when `|a - b| <= 1e-3 * max(a, b)` on every compared axis, in micrometres; one rule for a declared size against a header and for two headers. `same_pixel_size` takes `PhysicalSizes` (converted with `micrometers`) or sizes already in micrometres, one per role, and returns None when either is unknown (no size, or a unit that cannot be converted), never True. The rule is not transitive (1.0 ≈ 1.0009 ≈ 1.0018, but 1.0 ≠ 1.0018), so there is no per-image grouping key: `pixel_size_groups` links images by single linkage, so images of two groups always differ while the extremes of one group may drift; unknown sizes are left out; the largest group first. A size that cannot be converted to a positive finite length in micrometres (`1e308 m`) is unknown, never infinite, and an infinite or NaN value is never the same as any other. The folder check's `different_pixel_sizes` uses both (§11). |
| Square pixels (owner decisions D4, B1, B2, 21 December 2026) | `pixel_shape(sizes)`, `PixelShape`, `square_pixels(x, y)`, `SQUARE_PIXEL_TOLERANCE`, `PIXEL_SHAPES` (the public namespace `pixel_shapes`: `from morphobricks_preprocessing import pixel_shapes`) | The one square-pixel reader for every brick that measures lengths. `pixel_shape` takes `RunInputs.pixel_sizes(fov)` and reads X and Y: both lengths (`header` or `stated`) give `square` when `|x - y| <= 1e-3 * max(x, y)` in micrometres (the larger, never the mean; `square_pixels`), else `not_square`, with the **exact** per-axis sizes `x` and `y`: inside the tolerance a brick computes at both sizes and records both, never at their mean (B2). Both stated as `pixels` give `pixels` (B1: allowed, lengths in pixels, unit `pixel`). An axis nothing gives a size (`unknown`) with no length on the other gives `unknown`: a fact, never reported as `pixels`, and the caller decides (it blocks only a brick that declares it needs a size). One length with the other `pixels` or unknown gives `partial`, never completed or mixed. `PixelShape.refused` is true for `partial` only: every brick refuses it. A caller that refuses uses its own coded error and `PixelShape.reason`, which `unknown` and `partial` both have (no shared code exists for these yet). A size that is not positive and finite, or not a length, or two sizes whose product is not a normal float64, is a `ValueError`. |
| Calibration of one image (calibration version 1) | `read_fov_calibration(value)`, `recorded_fov_calibration(sizes)`, `FovCalibration`, `FovCalibrationError`, `FOV_CALIBRATION_VERSION`, `FOV_CALIBRATION_STATUSES` (the public namespace `fov_calibration`: `from morphobricks_preprocessing import fov_calibration`) | The one reader of the calibration a MorphoFeature provider is given: `{"version": 1, "y": {"size_um", "source"}, "x": {"size_um", "source"}}`, sizes in micrometres. **It reports what it finds and the caller decides what its brick refuses.** `status` is `length` (both axes have a size: `size_um` is `(Y, X)`, exact, never averaged), `pixels` (both stated as pixels), `unknown` (no axis has a size and nothing gives at least one of them), `partial` (a size on one axis only) or `absent` (`None`: no calibration was given at all). `reason` is a sentence for the last three. `status`, `square` and `reason` are `pixel_shape`'s own (`square` is true for declared pixels, None without a usable size), so the two readers agree on every image. Unknown and absent are never turned into stated pixels nor into a size of 1. Only a value that is not a calibration is a `FovCalibrationError` (a `ValueError`): another shape or version, a size that is not positive and finite, a size its source does not allow, two sizes whose product is not a normal float64. `recorded_fov_calibration` takes `RunInputs.pixel_sizes(fov)`, and `as_mapping()` gives the mapping back. |
| Resolver versions (owner decision R1, 21 December 2026) | `RESOLVER_VERSION`, `run_inputs_request.RESOLVER_CONTRACT_VERSION` | The major bumps only for a breaking change, the minor for a compatible one. `RESOLVER_VERSION` (5) and `provenance.resolver_version` stay the integer major, so a consumer comparing them with `{5}` keeps working across minor bumps; `RESOLVER_CONTRACT_VERSION` is `(5, 0)`. |
| Z projection of an array | `project_stack(stack, method, *, axis)` (`projection`, also at the package top level), `ProjectionRefused` | A Z-stack already in memory, projected as a projected copy is (§17): `max` in the input type; `sum` exact (uint32 or int32 for 8- and 16-bit integers, float64 for 32-bit ones); `mean`, and a sum of floats, in float64, slices added in ascending order. The axis is given, never guessed; the other axes are kept in order. Refused with the copy's codes: 64-bit integers and every other type outside its table (`cannot_convert_pixel_type`), a sum that could not be exact, an overflow, an undefined sum. It records nothing: a brick that projects an array says so in its own record, and for files the projection is the recorded copy. |
| Shortest path inside an object | `path_lengths(objects, starts, spacing=(1.0, 1.0))` (`object_paths`, also at the package top level) | For every pixel of an instance mask, the length of the shortest path to it from the starting pixels of its own object: 8-connected steps of the pixel height, the pixel width (`spacing`, `(dy, dx)`) or `sqrt(dy^2 + dx^2)`, added in path order in float64 and compared strictly, with no tolerance (a step whose square leaves the float range is never taken). All objects are searched in one call and a path never crosses into another label, even one that touches. 0 at the starts; **infinite** where no path leads (the background, an object or a piece without a start): a caller that wants NaN replaces the infinite values. A `ValueError` for a mask that fails `checked_labels`, starts that are not true/false, have another shape or lie outside the objects, and a pixel size that is not finite and above 0. A copy in a brick is not refused yet: the name joins `RESERVED_NAMES` once the bricks call this one. |
| Distance to an object's edge | `edge_distances(objects, spacing, *, border_is_edge)` (`object_edges`, also at the package top level) | For every pixel of an instance mask, the Euclidean distance to the nearest pixel outside its own object, another object included; 0 in the background. float64, in the unit of `spacing`, `(dy, dx)`: the values of SciPy's exact transform (`distance_transform_edt`) with that sampling. With `spacing=(1, 1)`, `rint(distances**2)` is the exact whole-number square. `border_is_edge` has no default: True counts the pixels beyond the image as outside, False only the pixels of the image; an object that covers the whole image then has no edge and its distances are infinite. A `ValueError` for a mask that fails `checked_labels`, a border rule that is not True or False, and a pixel size that is not finite and above 0. Memory is not limited: about 0.8 GiB for an `int32` image of 4,096 x 4,096 pixels that one object fills (50 bytes per pixel). |
| Memory of this process | `process_memory(figure)`, `MEMORY_FIGURES` (`memory_figures`, also at the package top level) | Bytes, or None when the platform does not say; the caller chooses the figure, there is no default. `"available"`: what the process could still use now (Linux `MemAvailable`, lowered to each control group's limit minus its usage; Windows' available physical memory; elsewhere the physical memory), the figure of a run's default workers (`run.workers.available_memory`). `"total"`: the physical memory lowered to each control group's limit, the same whatever else is running, for a refusal that must not depend on the moment. The control groups are the one the process is in, each above it, and the mount (a container's own), cgroup v2 and v1. |
| Experiment design | (none: there is no design reader for bricks) | `experiment_design.csv` is an output only (Spec ADR 0002 AR11 (3)); no brick reads it for its repeat groups. A brick takes `repeat_group` from the published description through `RunInputs` (`Fov.repeat_group`, `resolve_request`, `RunInputs.repeat_groups()`, §22). `RunInputs.open` refuses a design file whose SHA-256 is not the manifest's (`RUN_FOLDER_STALE`, §21.1). |
| Binary masks (Spec ADR 0005) | `masks.binary.label_binary(mask, *, name)` (also `label_binary`), `CONNECTIVITY`, `STRUCTURE`, `labelling_bytes(shape, dtype)` (§9.1 `objects_read_plan`); `masks.check_object_set(value, *, name)` (also `check_object_set`); `mask_rules.refuse_not_instances`, `refuse_binary_values`, `check_binary_values`, `MaskContradictsRepresentationError` | The one labeller of a `binary` mask (8-connected, 1 to n in row-major order of first pixels, `int32`, §9.1 `read_objects`) and the one constructor of each shared refusal. `check_object_set` refuses an in-memory object set that is not a plain `numpy.ndarray` of a signed or unsigned integer dtype with `A_MASK_NOT_INSTANCES`: the array message (`'cells' is a bool array, not an object set. ...`) or the non-array one (`'cells' is a list (not a plain NumPy array), not an object set. ...`); a boolean array is a region only. `check_binary_values(values, *, dtype, path)` is the binary value rule (§15.1). No other code builds these messages (a test scans the source). |
| Mask conversion helpers (Spec ADR 0005 BM12) | `RunInputs.binary_to_instances(fov, mask_id, *, output_mask_id, memory_limit=)`, `RunInputs.classes_to_binary(fov, mask_id, *, output_prefix, memory_limit=)`, `RunInputs.tissue_to_cores(fov, mask_id, *, output_mask_id, smallest_core_mm2=, memory_limit=)`, `MaskConversionResult`, `ConvertedMask`; `mask_conversion.check_class_image(pixels, *, mask_id, path)`; `mask_lineage.content_sha256(pixels, *, axes)`, `read_lineage`, `LINEAGE_FILENAME` | New mask files written on purpose from a checked mask, with their `mask_lineage.jsonl` lines (§15.2); the source is never changed and nothing is overwritten. |
| Analysis refusals | `VolumeStatisticsNotComputedError` (`VOLUME_STATISTICS_NOT_COMPUTED`, built only by `run_inputs_statistics.refuse_volume_statistics(volumes, what)`), `ChannelNotFoundError` (`A_SCOPE_INCOMPLETE`), `MaskNotInstancesError` (`A_MASK_NOT_INSTANCES`), `RgbNotSupportedError` (`A_RGB_NOT_SUPPORTED`), `DraftRefusedError` (`A_DRAFT_REFUSED`), `MaskUncheckedError` (`A_MASK_UNCHECKED`), `RunInputsError.code` (`run_inputs_error`, exported at the package top level) | The Spec's analysis-layer codes (experiment-v1 §8) as one class each, all `RunInputsError` subclasses (a `ValueError`) with the code as the class attribute `code` (`None` on `RunInputsError` itself), so a brick matches the class or the code and keeps no copy. Preprocessing raises `A_DRAFT_REFUSED`, `A_MASK_UNCHECKED` and `A_SCOPE_INCOMPLETE` itself (§9.1); `A_MASK_NOT_INSTANCES` (a mask that is not `instances` used as an object set) and `A_RGB_NOT_SUPPORTED` (`rgb` units given to a brick that does not declare RGB support) are found by `resolve_request` (§9.1) against the consumer's declared capability, and a brick raises them through `ResolvedRequest.require()` (or reports its `refusals`). A brick writes the code in its message text, as preprocessing does. The classes pickle, so a worker process can raise them. `RunInputs.section_digests()` (§9.1) gives the description's section digests for cache keys. `Fov.image_type` (§9.1) is each position's declared `rgb` or `channels`; there is no run-wide image type. `RunInputs.resolve_request()` (§9.1) is the one interpreter of a described run for every route: a brick builds a `Request` and reads through the `FovSelection`s it returns, so channel-by-ID, scope, mask-representation and RGB rules have one implementation; `VolumeNotSupportedError` (`A_VOLUME_NOT_SUPPORTED`) and `DescriptionRequiredError` (`A_DESCRIPTION_REQUIRED`, raised by `RunInputs.open`) are the resolver contract's own codes (MorphoBricks-Spec ADR 0002), not experiment-v1 §8's. |
| Experiment description | `read_description(path)` (`description_file`), `description_consume.read_published_description(path)` (the published `morphobricks.toml` only), `run.description_file.publish_description` (the only writer), `draft.draft_from_discovery`, `description_reconcile.reconcile` | A brick reads the **published** `morphobricks.toml` through `RunInputs` (§9.1) and never a draft: a draft is internal to preprocessing, is never named `morphobricks.toml` and is refused with `A_DRAFT_REFUSED` (experiment-v1 §12). The command line shows the draft (`describe`, §12) and confirms nothing: the user's answers are the only way an ID, a repeat or a removal becomes confirmed. |

## 17. Named-axis copies (`convert`)

The exception path for images whose axes are wrong or not named: they are saved again as named-axis
OME-TIFF copies with the roles the user confirmed, and the user then runs preprocessing on the
copies. `convert_experiment(experiment_root, mapping, destination, *, exclude=,
missing_as_singleton=, memory_limit=, progress=, masks_folder=, mask_axes=, projection=, store=)`
(`conversion`), the CLI `convert EXPERIMENT --to FOLDER --axes ROLES [--output FOLDER] [--masks
FOLDER] [--exclude PATH ...] [--missing-as-singleton] [--memory-limit SIZE] [--project max|mean|sum
[--z-range START:STOP]] [--store ome-tiff|ome-zarr] [--remove-stale-lock] [--log FILE]`. Masks are
never converted (§15). `--output` is the output folder of the runs on the originals (default: the
experiment's default one), named in the printed next commands and where the recorded masks folder is
looked up. An OME-TIFF copy keeps its source's stored order of dimensions, and an OME-Zarr copy has
the order OME-NGFF requires (see "OME-Zarr copies"). One mapping is read for the whole experiment,
so `convert` does not solve `inconsistent_dimensions`, and the message says so.

| Rule | Detail |
|---|---|
| What is converted | Every image with an axis error (`axes_yx_swapped`, `axes_contradict_header`, `axes_x_before_y`, §2) or unnamed axes (`axes_not_named`) under the mapping given; it is never taken from the headers. Every other image is copied byte for byte: its header names its axes as confirmed, it is an OME-Zarr image (with its label images), or it is excluded (`exclude`: never read). So the copy tree is the whole experiment. The command and the API are offered for any experiment; an experiment without these images is copied as it is. |
| Checks first | The experiment is checked with the mapping as a run would check it (folders, headers, `review_axes`), from the headers only. The axis errors are what the conversion corrects; any other error stops it before anything is written, and so do images of a type OME-TIFF cannot hold (`cannot_convert_pixel_type`: `int64`, `uint64`; pixel values are never changed to fit), Aperio SVS slides the OME-TIFF store would rewrite (`svs_needs_ome_zarr_copy`, see "OME-Zarr copies") and images to convert whose planes cannot be read within the memory limit, not even in blocks (`check_planes`: `plane_over_memory_limit`, `compression_not_bounded`, `unsupported_layout`; `planes_read_in_blocks` is a warning; a conversion counts what reading a plane holds, `check_planes(measure=False)`, and no histogram or image QC, so an image a run refuses for its memory may still be converted; `run` and `check` then name this command, with a `--memory-limit` only where the default is too low, and `convert` names the limit only). `memory_limit` must be a whole number of bytes above 0 and `missing_as_singleton` True or False (`ValueError` before anything is read); the CLI's `--memory-limit` (`run`, `convert`) is parsed exactly (`cli_run.parse_size`, no floating point): a size that is not a whole number of bytes above 0 (`1.5`, `0.5B`) is refused while the command line is read, before anything is read (`1.5GiB` is 1610612736 bytes). One metadata epoch: each image is fingerprinted before and after its header is read (`preflight(bind_headers=True)`); an image whose two fingerprints differ (or that went missing) is `source_changed_during_check` and nothing is written. The copy's axes, sizes, channel names, significant bits and pixel type come from that header (the header is not read again for them), and the fingerprint taken with it is the one recorded as the source's and checked before and after the copy is written. A plane the reader gives in another pixel type than that header's is refused (`conversion_failed`), never cast. The axis errors and `axes_not_named` are not reported: each converted image's record entry gives its code. |
| Copy tree | A folder the user names (`--to`), outside the experiment and not holding it (`copy_folder_overlaps_experiment`; a file is `copy_folder_not_a_folder`), and neither inside the masks folder, where the copies would be read as masks, nor holding it (`copy_folder_overlaps_masks`; the masks folder given with `--masks`/`masks_folder=`, else the one recorded by the run in the default output folder, or in the notebook the one checked in step 1, else the one recorded in its output folder; without one known, the run refuses copies inside its masks folder, `copies_inside_masks`, §15): holding no link or mount point below it (else `copy_folder_has_links`, nothing written: a write through one would land outside it; a folder below it that cannot be listed, or disappears during the check, is `copy_folder_unreadable`, named), new or empty (else `copy_folder_not_empty`, nothing overwritten), or the copy tree of an earlier conversion of the same experiment. A tree an earlier version wrote without the name of an image's single channel is kept whole, its copies and its record unchanged, when that is the only difference and no image was added (`conversion_reuse.earlier_copies`, issue #856, owner decision of 23 December 2026); otherwise it is refused as a whole. The originals are only read. Each image keeps its relative path and file name (an OME-TIFF may end in `.tif`), so `source_relative_path`, `plane_id` and the FOV key are the originals'. |
| Copies | Uncompressed OME-TIFF, BigTIFF when the pixels and 1 KiB per page (for its directory) would take more than 4 GiB less 32 MiB. Axes: every axis with a role in the source's order, then Y and X (`ZCYX`); an axis without a role (length 1) or missing (`missing_as_singleton`) is not added. Each plane is the plane the run reads under the confirmed roles (`iter_planes`), bit for bit: same pixel type (in native byte order), no rescaling, NaN and infinities kept; a Y/X swap and X before Y are written rows (Y) then columns (X). Planes over the memory limit are read in blocks and each block is written to its place: no plane is held whole when it does not fit the limit. The copy's metadata names every axis, so `check` and `run` read it with `axes_from: "header"`. |
| Pixel sizes | They follow the roles; a relabelled axis gets an unknown scale, never a guessed one (`copy_axes`). A size the source header gives is written only for the role the header names it for, and only when the user confirmed that role for that same axis; otherwise it is left out and the record says why. One exception (owner decision of 2 November 2026): a Y or X relabelled as the header's other one of Y and X (a Y/X swap, X before Y) keeps the header's size when the header gives X and Y exactly equal, same value and unit, since nothing can be exchanged; otherwise both are unknown in the copy (state them in `calibration.csv`, §9.3, if known). A Y/X swap therefore never exchanges the sizes of Y and X. A z-step is never written as a time step. A plain stack's Y and X confirmed Y before X keep the header's sizes. Units are written as OME symbols (`µm`, `s`, ...). Channel names are written when the C axis keeps its role and every channel is named; significant bits as they are. |
| Safe | The copy tree's lock (`.morphobricks-preprocessing.lock`, §9.2's rule; `--remove-stale-lock`) is held throughout (`run.lock.folder_lock`: unlike a run's lock it never finishes or discards a `.publish` folder, which in a copy tree is not a run's and is refused as any other file); a second conversion is `output_locked` (a lock left by a conversion on this computer that is no longer running is called stale and kept, as in §9.2). Each copy is written in the conversion's work folder, `.mbconv/files/<relative path>` in the copy tree (a short name, as Windows limits a path to 259 characters), the source's fingerprint checked before and after; the conversion makes that folder (it must not exist) and writes its owner file `owner.json` (exactly `kind` `morphobricks-preprocessing conversion work folder` and the lock `holder`: `host`, `pid`, `started_at`, `token`) into it before any copy. Once every copy is written they are moved into place, then the record is written (atomic, with the file-mode rule of §9; its SHA-256 is that of the bytes written, so nothing can fail once it is in place), and the work folder is removed, only while its owner file still holds this conversion's token (a lock removed by mistake may have let another conversion take it over; it is then left). On Windows (`os.name == "nt"`), a copy with a file whose path in the work folder would be longer than 259 characters, or a folder whose path would be longer than 247 (`mkdir`'s limit; an OME-Zarr copy's deepest chunk and its folder, a folder copied byte for byte's deepest file and folder, a file copy's folder), is refused when the conversion is planned (`copy_path_too_long`, the copies named; also in the preview); neither limit applies when Windows' long paths are enabled (`HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled` is 1, read with `winreg` on Windows only; unreadable counts as disabled). `not_enough_space` is refused before writing, after a work folder left by a conversion that is gone was removed (it does not count against the space): its `files` first, then its owner file and the folder, so one is still owned while its files are being removed (once its owner file is unlinked, a failed `rmdir` leaves the folder unowned, for the user to remove); a removal the file system refuses (a file held open by an antivirus or a sync client) is `conversion_work_folder_not_removed`, naming the folder, and nothing is written. Any failure or interruption removes the work folder, the copies already moved into place (each where nothing was; a copy interrupted between its rename and being listed for the roll-back included, recognised as the very file or folder moved by device and inode, never by its name alone) and the folders it made, so the folder is left as it was; a read or write failure is `conversion_failed`, anything else is raised again. The record is part of that transaction (issue #442): when it cannot be written (serialised, written to its temporary file or renamed into place), the copies this conversion moved into place and the folders it made are removed as for any failure, an earlier record and the copies it names stay byte for byte, and the error is `conversion_record_not_written`; the next conversion then converts as if nothing had happened. The copies are removed only while the record in place is still the earlier one (or still absent): an interruption right after the new record's rename keeps them, as that record names them, and the next conversion reuses them. A conversion killed before its clean-up leaves its work folder: the next conversion removes it only when it holds a well-formed owner file (a `holder` with a host, a process ID, a start time and a 32-hex-digit token) and nothing else but the folder `files`, and that holder is not known to be running (the lock's liveness check, `run.lock.holder_running`; in the same process, only while its conversion runs). That check tells only on POSIX, and only for a process on this computer: on Windows, and for a holder on another computer, the holder counts as gone. The copy tree's lock is the real guard; removing it (`--remove-stale-lock`, `remove_stale_lock`) means the user confirms that no conversion is running into that folder on any computer. A work folder that is empty, or holds only an empty owner file or one cut short (it begins as a conversion writes it but is not whole JSON), was left by a kill between making the folder and writing that file: it is removed by unlinking that one file and an `rmdir`, never refused. A conversion killed while it moved its copies into place leaves those already moved without a record: the next one refuses them as `copy_folder_not_empty` (they cannot be checked, so they are not reused), and when an owned work folder is there the message says they may be copies from an interrupted move, to be removed before converting again. A holder known to be running (POSIX, this computer) is refused as `conversion_work_folder_in_use`; anything else under that name as `conversion_work_folder_unowned` (an owner file of NUL bytes only, which a power loss before its `fsync` can leave, is named as possibly left by a power loss); nothing is removed then. Nothing else is removed: a `<name>.partial` file or folder beside a copy is not the conversion's, so without a record it is `copy_folder_not_empty`, and with one it is left as it is. Right before each copy is written and before each is moved into place, the folders on its way are checked again for a link or mount point (one `lstat` per level; `copy_folder_has_links`, everything written removed), a file found where a copy goes is never overwritten (`conversion_failed`), and the clean-up after a failure removes nothing through a link or mount point. A link swapped in between that check and the write or move is not caught: writes relative to an open folder that follow no link (`dir_fd`, `O_NOFOLLOW`, `renameat`) are not available on Windows nor to the OME-Zarr writer, which writes by path. New files get the mode a plain `open()` gives. |
| Repeat | A copy already in the tree is reused when its source (fingerprint and axes), roles, copy axes, pixel sizes, unknown sizes (roles and reasons), channel names, significant bits, the copy's fingerprint and the copy's SHA-256 (read whole) are as recorded; a new image is added; when every copy is reused the record is kept as it was (same SHA-256). One exception is under "Copy tree". Anything else (a source changed, other roles, a copy changed, an image no longer in the experiment, another experiment's copy tree, a file at a new image's place that the record does not list) is `copy_differs`: nothing is overwritten. A conversion record that cannot be read, or of another version than 4, is `conversion_record_unreadable`. |
| Conversion record | `.morphobricks-conversion.json` in the copy tree's root (a dot-file, so discovery skips it): `record_version` (the text `"4"`), `source_root`, `mapping`, `projection` (null, or `{method, z_range}`: the method and slice range of a tree of Z-projected copies, see "Projected copies" below), `missing_as_singleton`, `written_at`, `versions`, and per image `relative_path`, `action` (`converted` or `copied`), `reason` (the axis code, `excluded`, or null), `source` and `copy` fingerprints (`size`, `mtime_ns`), `copy_sha256` (the copy's SHA-256, computed in one pass after it is written; an OME-Zarr copy's is the SHA-256 of its files' relative paths and SHA-256s in path order, its `labels` group left out as for fingerprints: `content_hash`), `source_axes`, `roles`, `copy_axes`, `pixel_sizes` (by role, as §9), `unknown_sizes` (role: why), `channel_names` (as the copy holds them; `[]` for none), `significant_bits` (or null), `projection` (null, or the projected copy's provenance, below) and, only for an image converted or projected into an OME-Zarr copy, `source_relative_path` (below). Only version 4 is read (Spec ADR 0002 AR10): a record of any other version, 1 to 3 included, or whose `record_version` is not text, is refused everywhere it is read (`convert`, the run's `review_conversion`, `RunInputs`), never converted, with a message to convert the originals again into a new folder. `read_conversion_record(folder)` reads it with its SHA-256. |
| Projected copies | A tree made with a Z projection holds, for every image, a 2-D copy of its Z-stack made with the record-level `projection` `{method, z_range}` (`max`, `mean` or `sum`; there is no default method; `z_range` is `[start, stop]`, zero-based, stop excluded, the same for every image, or null for every slice). An entry has the action `projected` and a `projection` object with exactly: `source_relative_path`, `source_content_sha256` (the source's content as read while writing), `source_z_axis` (`{letter, index}` of the header's Z axis, or null for an image without one, which is one slice), `source_z_size`, `z_range` (the slices actually used), `method`, `source_dtype`, `output_dtype`, `dtype_rule`, `rounding` (`none`, `float64, one division` or `float64 addition, z ascending`), `nan_policy` (`propagate`), `dropped_sizes` (`{"Z": {value, unit, source}}`, or `{"Z": null}` when the source gave no Z size: the Z size is never written to the copy) and `significant_bits_dropped` (a reason, or null: kept for `max`, dropped for `sum` and `mean`). Excluded images stay plain copies (`copied`, reason `excluded`). The output type depends only on the input type, the method and the slice count (never on the data): `max` keeps the type; `sum` of `uint8`/`uint16` is `uint32`, of `int8`/`int16` is `int32`, of `uint32`/`int32` is `float64` holding the exact integer, of floats is `float64`; `mean` is `float64`; 64-bit integers are refused (`cannot_convert_pixel_type`). A sum or mean whose worst case (the type's extreme times the slices) could not be held exactly is refused (`projection_cannot_be_exact`), never wrapped or clipped. A NaN makes its pixel NaN, infinities are kept. The reader refuses an entry whose output type or rounding is not the table's for its method, a projected entry in a record without a projection (and the reverse), and a method or range that is not the record's. The reuse key holds the projection (everything of it except the content SHA-256, which the write computes), so another method or range into the same tree is `copy_differs`. Masks are never projected: `convert_experiment(..., projection=Projection(...), masks_folder=)` scans the masks folder from the headers only; masks of the images to project that have depth slices are the warning `projection_masks_3d` (PP2, owner 20 December 2026: the images are projected, those masks are not carried, and a run pairing them with the copies refuses them, `mask_planes_mismatch`), and masks with more than Y and X whose axes are neither named nor stated (`mask_axes=`, `convert --mask-axes`, as for a run; `projection_masks_axes_unknown`), or stated wrongly or against their header (`invalid_mask_axes`, `mask_axes_contradict_header`), refuse the projection before anything is written; 2-D masks are left alone. A scan that could not look at every mask of the images to project is no proof that they are 2-D (issue #563): a masks folder that is missing or refused by the folder rules, masks that could not be paired with one image (`ambiguous_mask`; not raised for a mask whose candidate images are all excluded, D58) or sit behind a link that is not followed, a folder of the masks folder that cannot be listed (`masks_folder_unreadable`), and a mask of an image to project whose header was not read (`unreadable_mask`, `mask_lossy_codec`) refuse the projection (`projection_masks_unverified`, naming each inventory error); masks of excluded images (also a mask that could belong to several images, all of them excluded), missing masks and other mask problems do not. The other refusals, all before anything is written: `svs_needs_ome_zarr_copy` (an Aperio SVS slide projected to the OME-TIFF store), `nothing_to_project` (no image has a Z role), `projection_z_range_outside`, `projection_cannot_be_exact`, `cannot_convert_pixel_type`, `projection_over_memory_limit` (one input plane, the running plane, the output plane when it is another type, a one-byte flag per pixel for a float sum or mean, and 256 KiB for the arithmetic's temporaries must fit `memory_limit`; the flags' masks are made in blocks of at most 32,768 pixels, issue #435) and `projection_zarr_not_supported` (OME-Zarr images are not projected yet). The copy's OME-XML holds an `Image/Description` with the method, slices, source, source SHA-256 and types, and a UUID derived from it, so one projection of one source is the same bytes; the source's content SHA-256 is taken before and after the projection and the source fingerprint before and after, and a source that changed is refused. A sum that overflows to infinity (`projection_overflow`) or adds an infinity to its opposite (`projection_undefined`) stops the conversion and is never written. Excluded images are copied byte for byte. |
| OME-Zarr copies | `convert_experiment(..., store="ome-zarr")` (the image bank; the notebook's **Work on an image bank**, written to `<experiment>_image_bank` beside the experiment; default `"ome-tiff"`) writes every image that is read as an OME-Zarr image instead of an OME-TIFF: also the images whose headers name their axes as confirmed, which are otherwise copied byte for byte. Excluded images and OME-Zarr images are copied byte for byte. With `projection` the projected copies are OME-Zarr. A copy is named after its image with `.ome.zarr` in place of the TIFF extension, in the same folder, so its position ID is the same; an Aperio SVS slide (§2, `slide.svs` gives `slide.ome.zarr`) is written as its baseline only, level 0, with its `MPP` as the X and Y scale, while the default OME-TIFF store copies a slide byte for byte (its header names its axes), so the copy keeps its label and macro images, which may show patient identifiers, and its Aperio description (owner decision 9; use the OME-Zarr store for a baseline-only copy to share). A slide the OME-TIFF store would rewrite (converted for an axis error or unnamed axes, or projected) is refused before anything is written (`svs_needs_ome_zarr_copy`): its copy would keep the `.svs` name without being an Aperio SVS file, so the copy tree could not be read; two images that would get one copy name are refused (`copy_names_collide`). In the record the entry's `relative_path` is the copy's path and `source_relative_path` (a key written only for such an entry: required there and refused on any other entry, so a source is never looked for at a copy's path) is the source's path relative to `source_root`; `significant_bits` is null (OME-NGFF has no field for it). The store is OME-NGFF 0.5 (Zarr version 3), the only form written (0.4 is still read), written directly: one array `0`, compressed without loss (Zstandard, level 3), little-endian, in chunks of one plane by about 512 x 512 pixels that fit the image (1080 pixels are 2 chunks of 540), up to 8 x 8 chunks of every plane side by side in one file (a shard), so an image of up to about 4096 pixels a side is one file; written block by block as the planes are read, beside which at most one row of chunks waits for its pixels; each edge chunk at full size with zeros (the `fill_value`) outside the image, one level only (no pyramid), metadata as sorted JSON, so one copy of one source is the same bytes. The axes are in the order OME-NGFF requires: time, channel, then space (`copy_axes` of the record; a `ZCYX` stack gives `CZYX`). Without zarr 3 and a numcodecs with CRC32C these copies are refused before anything is read (`ome_zarr_copy_needs_zarr`). Each plane is the plane read under the confirmed roles, bit for bit; the axes are the roles (`t`, `c`, `z`, `y`, `x`) with the units of the copy's sizes, the level-0 `scale` holds the sizes and 1 for an unknown one, which is named under the multiscale's `metadata.unknown_scale` and so read as unknown; channel names are under `omero.channels[].label`, each channel with the `color` (`FFFFFF`) and `window` (the pixel type's whole range as `min`, `max`, `start`, `end`) that OME-NGFF requires, display only and never read from the pixels; a projected copy's description is under `morphobricks.description`. Writing and reading the copies need the `zarr` extra with zarr 3. Plan, lock, work-folder writes, reuse, the copy's SHA-256 and the checks of the run on the copies are those of the other copies. |
| Masks in an image bank | A folder of OME-Zarr images with a conversion record is an image bank. A run on one (`run_experiment`) with a masks folder copies each mask of an analysed image into it before any pixel is read, once the headers were checked without an error, and then reads only the image bank (`image_bank.copy_outlines`, under the folder's lock). A label image is written below `<image>/labels/<type>` in the form of the images, with the values of the file, in bands within the memory limit; its group's attributes hold `morphobricks.mask`: `size`, `mtime_ns` and `content_sha256` of the file, and `true_false: true` for a true/false mask, which is stored as `uint8` 1 and 0 (OME-NGFF labels are integers) and read back as true and false by `RunInputs`. It is written under `.<type>.partial`, renamed, and listed in the `labels` group last, so an interrupted copy is never taken for a mask. An image's fingerprint counts neither its `labels` nor the time of its folder, so the image and its conversion record stay unchanged. A mask file and its copy are one mask (`masks.copied.counted_once`, used by `check`, `run`, `RunInputs.open` and the segmentation hand-off): the copy is used while the file is unchanged or gone, and the file once it changed; the next run then replaces the copy (`bank_outlines_replaced`), and earlier runs refuse their changed mask as for any other change. For a finished run (`RunInputs.open`, the mask step), the file it read is used, not a copy made since. The masks folder the earlier run used may be gone when copies exist (`outlines_only_in_bank`); one newly given that is not there is `masks_folder_not_found`. A label image that is not such a copy is never replaced, and nothing is written into a folder without a conversion record. A mask that cannot be copied (an OME-NGFF 0.4 image, no space, a folder that cannot be written, over the memory limit, the folder locked) is read from its file (`bank_outlines_not_copied`). The mask conversion helpers (§15.2) refuse masks in an image bank: they are used on a run of the original images. |
| The run on the copies | The user runs preprocessing on the copy tree with the same output folder (`--output`): the recorded experiment root becomes the copy tree and the report says so (`experiment_root_changed`, and `conversion` with the record, its SHA-256 and `source_root`; the text says "named-axis copies of ..."); every row is recomputed (the row key includes the read path, §9); the design, image type and calibration are kept (same relative paths). The manifest records `conversion_record_sha256`, and for projected copies the `projection` summary (§9); the report says "max projections of slices 1:4 (2 images) of <source>" (and `conversion.projection` in `discovery_report.json`). Masks are paired as usual (the image has no Z now, so 2-D masks fit; a mask with depth slices stays `mask_planes_mismatch` and stops the run), and the run warns `masks_on_projected_images`, naming the method, for masks paired with projections, in the report and the manifest's `projection.warnings`. The run and `check` warn when a source changed or went missing after the conversion (`conversion_source_changed`) and refuse a copy that changed (its SHA-256; its times do not count, so the folder can be copied to another disk: each copy is read whole, so `check` and `run` on a copy tree cost one more read of the copies), went missing or was added since (`copy_changed_after_conversion`, an error: the run stops after the header checks, before any pixel is read, writing only its report, since `RunInputs` would refuse the run; the message says to convert the originals again into a new folder); an unreadable record stops the run (`conversion_record_unreadable`). `check` and `run` also read the OME `Image/Description` header (first page's description tag only, no pixels) of every analysed TIFF the record does not list as `projected`: a description that begins "MorphoBricks Z projection:" in a tree with no record, or whose record does not list the image as projected, is refused as `projection_record_missing` (plain images are unaffected). `RunInputs` reads the copies like any images, and refuses a run whose conversion record changed or went missing since (`conversion_record_sha256`; `RUN_FOLDER_STALE`), is of another version than 4 (`RUN_FOLDER_VERSION`, §21.1), or whose recorded images' copies no longer have the recorded fingerprint and SHA-256 (§9.1). |
| Notebook | Step 2's **Make named-axis copies (optional)** card, under the axis check, shown only when it reports images with `axes_yx_swapped`, `axes_contradict_header`, `axes_x_before_y` or `axes_not_named` for the roles being edited (offered only for files with errors), and not with `folder_step(show_output=False)`. The roles are the user's: those confirmed in step 2, or the roles shown once the preview is checked and the card's own question is answered; any change of a role or of the missing-axes answer takes it back. A required folder for the copies (Browse…, or pasted) checked with the command's rule (`copy_folder_issues`); `preview_conversion` (`conversion_plan`, headers only, writes nothing) gives what will be converted and copied byte for byte (the command's `plan_conversion`), the space needed and the free space; then `convert_experiment` with a progress bar, under the copy tree's lock. Refusals use the existing cards (the lock card with **Remove the lock of a stopped run**, the rule of `--remove-stale-lock`). After the copies: the record's path, and **Check the copies in step 1**, which sets the experiment folder to the copy tree, keeps the output folder and checks again; the card says that the missing-axes answer must be given again and lists the copies whose relabelled sizes are unknown (`ConversionResult.unknown_sizes`), to state under **Pixel sizes**. |

## 18. The description draft (`morphobricks.draft.json`)

The answers a user has given while describing an experiment, before any `morphobricks.toml` is published (experiment-v1 §10, §12). It lives in the output folder, is never named `morphobricks.toml`, has no `schema` key, and no consumer reads it as a description (`RunInputs` refuses a draft: `A_DRAFT_REFUSED`). It holds **answers only**: the folders, counts and proposals are derived again from the folder (`draft_from_discovery`) on every resume, so a changed folder is never hidden by an old file. Code: `draft_answers.py` (the answers, `apply_answers`, `description_from_draft`), `draft_format.py` (strict bytes), `run/draft_file.py` (`new_answers`, `save_draft`, `load_draft`, `publish_draft`).

One JSON object, UTF-8, two-space indent, sorted keys, LF, a final newline, no duplicate key and no `NaN`. Every key below is required except `tag_review`; a key of this list is the only key allowed at its level.

| Key | Value |
|---|---|
| `format` | `"morphobricks-description-draft"` |
| `version` | `4` (an integer; any other value, versions 1 to 3 included, is refused as an unknown version, never read as a newer or older one) |
| `base_sha256` | The lower-case hex SHA-256 of the exact bytes of the published `morphobricks.toml` the draft was derived from, or `"absent"`. Missing or any other value: `R_DRAFT_BASE_MISSING` |
| `spec_commit` | The 40-digit MorphoBricks-Spec commit the rules are pinned to (`SPEC_COMMIT`, equal to `tests/spec_fixtures/PIN.toml`) |
| `conditions` | Condition **source folder** → object with only the keys that were answered, from `id`, `display_name`, `reference` (the source folder of the condition it is compared with, or `""` when the user answered that it is compared with nothing; absent means not answered), `target`, `treatment_key` |
| `technical_repeats` | Technical-repeat source folder (`single` for none) → its confirmed ID |
| `repeats` | The pairing label of the draft's repeat (the folder name) → object with only the answered keys, from `id`, `confirmed_on`, `display_name` |
| `pairing` | Condition source folder → source repeat folder → the pairing label of the repeat the user paired that folder with (only folders not in the repeat of their own name; applied to the draft first, so the `repeats` keys are the paired labels; refused with `pairing_after_confirmation` once a repeat is named or confirmed, `unknown_key` for a folder the draft lacks). A reference to the condition itself or one that closes a loop is refused when saved (`E_REFERENCE_SELF`, `E_REFERENCE_CYCLE`). |
| `units` | `condition folder` → `source repeat folder` → `technical-repeat folder` → `{channels, image_type?, display_name?, rgb_header_override?, channels_from?}`; `channels` lists, for C0, C1, ... in order, a channel ID (every position needs a label the user declared, for example `unused`; an empty string is refused) or `null` (not tagged yet); `image_type` is `"rgb"` or `"channels"` (an ordinary channel image; absent means not answered), any other value is refused; `rgb_header_override` is a boolean (absent is false): `true` records that the user confirmed a colour unit whose header does not say colour (experiment-v1 §4.4b); the notebook sets it only on an `rgb` unit and drops it when the unit's type changes; `channels_from` as under `channel_layout` |
| `channels` | Channel ID → `{display_name?, header_names?}` (the label list of the notebook's *Your channels* screen; `header_names` are the raw header names of the cells the user tagged with that label: the tag is the alias confirmation, of the name the cell's header has when it is tagged. At each tag the names no tagged cell has any more are dropped, and only the names of the cells just tagged are added: a tag saved while the header had another name never confirms the name it has now, so `R_HEADER_CONTRADICTION` stays until that cell is tagged again) |
| `masks` | Mask ID → `{source_type, representation, source_channels?, display_name?}` (the notebook's *Your masks* screen: one answer per mask type, `representation` `instances`, `binary` or `parent_labels` (*grouped labels*, Spec experiment-v1 §4.5b) with no default and never the mask step's `grouped` kind; the ID is the mask type's folder name when it is a valid mask ID, else typed by the user; `source_channels` are declared channel IDs) |
| `channel_layout` | `null` for a strict per-unit draft, else the user's fast-mode statement (Spec ADR 0006, experiment-v1 §4.3a): `{channels, image_type, confirmed_on}`, the ordered channel IDs of the tagged unit, `channels` or `rgb`, and the day of the statement. A unit's object then also takes `channels_from` (`experiment`: published with this list materialised, or `unit`: tagged on its own); a unit with no answer in a fast-mode draft is drafted `experiment` (a new unit), never `unit`. A marker in a strict draft is refused (`channels_from_without_layout`) |
| `switch_mode` | `true` only when the user switched a published file between fast and strict mode (the notebook's tick, or in the guided channel step the answer to *Is the channel order the same for the whole dataset?*: fast mode only for *Yes* with one channel count); publication refuses a candidate whose mode differs from the published one without it, and a recorded switch that changes nothing (`mode_switch_unconfirmed`, experiment-v1 §10: no reader or reconciliation switches the mode). A published file reopens in its own mode: its `channel_layout` and markers are the draft's answers |
| `tag_review` | Optional: written only while it is not empty; a draft without it is valid. What the channel step's **Submit** (`notebook_channels_submit.py`, written in the same draft write as the tags) refused and the user confirmed (`repeat_review.py`), so a new notebook on the draft keeps the owner rule that a refused unit counts only when that unit is confirmed: `{refused, confirmed}`, two lists. `refused`: `{unit, tags, reference, aliases}`, the unit as `[condition, repeat, technical repeat]`, the row's tags at the click, the row's reference unit (the same three folders, or `null` for a unit whose images disagree) and the aliases (label → header names) as they were when the unit was first refused, which its header is read against. A unit whose saved image type is changed from `rgb` is also recorded in `refused` by that change, whatever its history, until its channels are confirmed (owner decision of 24 November 2026, #430): `tags` empty, itself as `reference`, no `aliases`; a record it already has is kept, and an earlier confirmation of it is dropped. `confirmed`: `{unit, tags, names}`, the tags the user confirmed and the unit's own header names (text or `null`) then. A unit is listed once in each list. Read strictly: `null`, an unknown or missing key, a wrong type or a unit twice is refused, never dropped |
| (not a draft key) | The guided channel step's answer and row choices that were not submitted are in the notebook form only, never in the draft, and have no effect until **Submit** (owner decision D59 of 15 December 2026). A new check of the folder keeps them for the same draft and published file; they are dropped, with a line in the card, when the images read again leave no row for them, have another number of channels or lack a label a row uses. Images that became colour while the draft still says separate channels do not drop them, and Submit accepts them: the image type is the draft's answer. A submitted answer is not kept as unsubmitted. |

Rules.

- **A draft is the user's answers and nothing else.** A proposed ID is not an answer: an ID, a channel, a mask representation or a confirmation is in the file only if the user gave it. A repeat is confirmed when its `confirmed_on` is present; that day is the calendar day of the user's answer, given by the caller (experiment-v1 §4.4a): library code never reads the clock.
- **Publishing** (`publish_draft`, the notebook's *Check and save*) publishes under the lock and writes the derived `experiment_design.csv` (Spec experiment-v1 §11) in the same publication (`publish_description(..., write_design=True)`); in a described run nothing else writes that file, so the draft (which carries the pairing) and the CSV cannot disagree. The design is derived and checked by the design writer before anything is written, so `DesignFormatError` writes nothing. Then the description, the whole new records file and the design are each written in full to a synced temporary file beside it, and only once all three are on disk are they renamed into place: a failed write (a full disk, permissions) raises before any published file changes and leaves no temporary file. A rename allocates no space; if one still fails, the files already renamed are put back byte for byte from the bytes read before (never decoded, so a hand-edited design that is not UTF-8 comes back as it was; the file mode is kept) and the error is raised. A new description is therefore never left with the previous design; the draft is kept and can be published again. A symbolic-link `experiment_design.csv` is refused (`R_FILE_SYMLINK`) before anything is written. This holds for an exception in the process. It does not hold for a process killed between two renames, which can leave them unmatched, nor when a put-back after a failed rename itself fails: that failure is named in a note on the error raised. Reopening a published file with no draft takes its answers from the file; removed folders are removed only on the user's *Yes, remove* (`removals`).
- **Saving** (`save_draft`) is atomic (temporary file, one replace) and under the output folder's lock, after each answer. The answers are applied to the draft and the exact bytes are read back with the strict reader first, so an answer that would be refused on resume (a `spec_commit` other than the pinned one, `spec_commit_mismatch`; an ID the reader would refuse, a folder the draft does not have, a date that is not a real day) is refused when saved and nothing is written. An incomplete draft can be saved. The file is replaced, not merged. A writer that names the generation it holds (`expected=`, `draft_generation`: the SHA-256 of the file's bytes, or `"no draft"` when there is none) replaces the file only while it is still that generation, checked under the same hold of the lock; otherwise `DraftFileError` code `R_DRAFT_CHANGED` (`DraftChanged`) and nothing is written, so two notebooks on one output folder never write older answers over newer ones. Under the same hold of the lock, the answers' `base_sha256` must equal the SHA-256 of the file published now (or `absent` if there is none), as at resume, else `R_PUBLISHED_FILE_CHANGED` (`PublicationRefused`) and nothing is written or copied (issue #401): answers based on another published file never replace a draft. With `keep_previous=True` the draft being replaced is first copied, after that check, to the first free `morphobricks.draft.unused-N.json`, never over an existing copy; if that copy cannot be written (`UnusedDraftNotKept`), nothing is written. A symbolic link at the draft's path is refused and never replaced.
- **Reading** is strict and never repairs: bytes that are not UTF-8 JSON, a byte-order mark, a duplicate key, `NaN`, another `format`, an unknown `version`, an unknown key at any level, a missing key, a value of the wrong type or a date that is not a real `YYYY-MM-DD` day are `DraftFileError` (`code`: `malformed`, `unknown_version`, `unknown_key`, `R_DRAFT_BASE_MISSING`, `R_FILE_SYMLINK`; the other codes, `no_draft`, `spec_commit_mismatch` and `R_DRAFT_CHANGED`, come from resume, save and publication, below). Reading accepts any 40-digit `spec_commit`; whether it is the current one is decided at resume and save, below.
- **Resume** (`load_draft`; a missing file is `DraftFileError` code `no_draft`): the file's `spec_commit` must equal the pinned `SPEC_COMMIT`, else `DraftFileError` with code `spec_commit_mismatch` (owner decision, 2026-11-08): the confirmations in the file were given under other rules, so none is carried forward. The message names both commits, says the published `morphobricks.toml` is untouched and says to start a fresh draft from the folders. Library code never rewrites the stored commit and never deletes or replaces the stale draft; the caller derives a fresh draft and saves it, which replaces the file. `publish_draft` resumes first, so it refuses the same way and writes nothing. Then the file's `base_sha256` must equal the SHA-256 of the file published now (or `absent` if there is none), else `R_PUBLISHED_FILE_CHANGED` (`PublicationRefused`); the draft is never merged with the new file, it is derived again from it. An answer keyed by a folder or repeat the draft no longer has is `DraftError` (`unknown_key`), never moved to another folder. In the notebook's described run, a repeat's `confirmed_on` read from the draft file is kept only when every unit the repeat has now has its whole saved channel list and image type and no unit with a saved answer has left it (experiment-v1 §10: a new or removed unit or member reopens the confirmation); otherwise it is dropped and the repeat is asked again, and the card names it. The same holds for an answer given in the draft with no published file: a change of a unit's declared channel list, image type or grouping after the confirmation drops it.
- **Draft to description** (`description_from_draft(draft, answers, *, channel_counts=None)`, pure): refuses with `DraftIncomplete`, listing **every** missing confirmation once (`id_pending`, `repeat_not_confirmed`, `confirmed_on_missing`, `unit_channels_missing` for a unit with no channel list, `unit_image_type_unanswered` for a unit whose image type is not answered `channels` or `rgb` (an old draft without one reopens with the question asked, never as `channels`), `unit_type_not_kept` for a unit that follows `channel_layout` but was answered another image type than the list's (publishing would write the list's type over the answer, #825), `unit_channel_untagged` for a position still `null`, `channel_undeclared` for a channel a unit names that is not declared; with `channel_counts`, the channel count of each unit's image now read through the confirmed axis roles, also `unit_channels_stale` for tags saved for another count and `unit_channel_count_unknown` for a unit without a count), otherwise returns the `Description`. A unit tagging one label at two positions is refused by `apply_answers` before anything is saved (`E_DUPLICATE_CHANNEL_IN_UNIT`). Nothing is confirmed for the user. `used_ids` is the draft's retired IDs plus every ID confirmed now. The description is then validated by the strict reader at publication; the function does not repeat the reader's rules.
- **Publication** (`publish_draft(..., channel_counts=...)`, the counts required; with `expected=`, the generation guard of `save_draft`): under one hold of the lock the draft is resumed, the description built with the counts, published with all the checks of `publish_description` (symbolic link, base, transition, strict reader on the exact bytes) together with the derived `experiment_design.csv` (whole or absent, as above), and then the draft file is deleted. A unit that *Tag channels* refused (`tag_review`) and that nobody confirmed with the tags it has now is `DraftIncomplete` with the question `unit_review_unconfirmed` (issue #531; a colour unit is never held); the message says to confirm the folder on the *Channels* step. `publish_answers` (answers held in memory, Python) does not make this check. Any refusal writes nothing: the draft and the published file stay byte for byte as they were. If the draft cannot be deleted after a successful publication, the error is raised and the publication stands; the leftover draft records a base that no longer matches and is refused on resume.

## 19. Image QC metrics (`image_qc.csv`, `qc_version` 2)

Per-plane image QC metrics, measured in the histogram pass from the pixels it already reads (no
extra read). They describe how a plane looks, not how bright it is: they are flags for
review (a rare phenotype can look like a QC outlier), never a reason to exclude an image, and
nothing in this brick acts on them. Nothing is normalised before measuring; the raw
intensities, the extrema and the saturation stay in `plane_histograms.parquet`.

**The table.** UTF-8 CSV, LF line endings, one row for each channel of each row of
`plane_histograms.parquet` (the channels the plane's unit lists), sorted by `source_relative_path`,
`z`, `t` and `channel`. Columns: `position_id`, `image_file`, `z`, `t`, `condition`,
`biological_repeat`, `technical_repeat`, `source_relative_path`, `plane_id` (the histogram
table's values), `channel` (the canonical channel ID), `read_in_blocks` (`true`/`false`),
`qc_status`, the metrics below, `blank_reasons`, `qc_version`. A metric that is undefined for a
plane is **blank, never zero**; floats are written with `repr`. `qc_status` is `measured`,
`non_finite_pixels` (a float plane with NaN or infinite pixels: the pixel metrics are blank, the
histogram metrics use its finite pixels) or `no_finite_pixels` (every metric blank).

**Why a metric is blank (`blank_reasons`).** One cell per row: `metric=reason` for every blank
metric, in column order, separated by `;` (empty when no metric is blank). The reasons:
`no_finite_pixels` and `non_finite_pixels` (the two statuses above), `constant_plane` (the Otsu
metrics of a plane of one value), `no_pairs` (a correlation whose lag is not shorter than the
plane's height or width: no pixel pair that far apart), `no_variance` (a
correlation whose pairs are all one value), `non_positive_mean` (a ratio metric of a plane whose
mean `m <= 0`, and `tile_mean_cv` when the mean of its 64 tile means is not positive) and
`plane_too_small` (a side under 3 pixels for `tenengrad` and `laplacian_variance`, under 16 for the
tile metrics). The reader (`read_image_qc`) and the writer are strict: another header, status,
version, flag, reason, or a value that is not a finite number refuses the table, and so does a
combination no measurement makes: a status with metrics it blanks (`no_finite_pixels` with a value,
`non_finite_pixels` with a pixel metric, `measured` without an `entropy`), a blank metric without a
reason or a reason for a metric that has a value, the three Otsu metrics not blank together, and a
value outside its range (`foreground_fraction` and `otsu_separation` in 0 to 1, `entropy` in 0 to 6,
correlations in -1 to 1, the ratio metrics and `tile_mean_cv` not negative). A table refused this
way is not reused: its rows are recomputed (see "Reuse and resume" below).

**The metrics** (`m` is the plane's mean over all its pixels; every ratio metric is divided by
`m` or `m²`, so multiplying the intensities by a constant, or an 8-bit, 16-bit or float copy of
one image, gives the same value; the ratio metrics are blank when `m <= 0`). **Scale-free only
under pure multiplication.** A pedestal or background offset (`I -> a * I + b`, a camera offset,
an uneven background that was not subtracted) changes `m` to `a * m + b` and leaves the variance
and the differences at `a²` times theirs, so it changes `normalized_variance`, `tenengrad`,
`laplacian_variance`, `local_focus_median`, `local_focus_p10` and `tile_mean_cv` (all divided
by `m²` or by a mean): the same sample with more background reads as less sharp and less
uneven. The correlations, `otsu_fraction`-type shares (`foreground_fraction`, `otsu_separation`)
and `entropy` do not change under an offset. Nothing is subtracted before measuring (the raw
intensities are in `plane_histograms.parquet`), so compare these metrics between images that
share an offset (same camera and settings), or read them next to the histogram table's minimum
and median. **Related metrics:** `tenengrad` is, up to the pixels at the plane's edge,
`normalized_variance * (1 - ρ₂)`, where `ρ₂` is the Pearson correlation of pixels two apart
(the mean of the two directions): the mean squared central difference is `σ²(1 - ρ₂)`
(tested), so Tenengrad is the variance seen at the finest scale and adds the structure scale
that `correlation_1` and `correlation_4` give; they are not independent evidence of focus.

| Column | Definition |
|---|---|
| `otsu_threshold` | Two-class Otsu threshold on the plane's histogram (each bin at its representative value, a robust-range tail at its mean; exact for integer histograms with one bin per value, the default for 8- and 16-bit images): the value of the highest bin of the lower class. Blank for a plane of one value. |
| `otsu_separation` | Otsu's separability: between-class variance at the threshold over the total variance (0 to 1). Two-class Otsu always splits. **Baseline:** on unimodal noise it splits the noise at its middle, giving `foreground_fraction` about 0.5 and a separation of `2/π ≈ 0.637` for Gaussian noise (tested on Gaussian noise: within 0.01 of `2/π`). A sparse field of bright cells reads above 0.85 (tested), but a dense field with a unimodal histogram (smoothed noise, tested) reads near `2/π` as well, so **`otsu_separation` does not tell an empty field from dense content** (it measures how two-class the histogram is, not how much is in the field); use `correlation_1` for that. |
| `foreground_fraction` | Share of the finite pixels above `otsu_threshold`. |
| `entropy` | Shannon entropy in bits of the histogram regrouped into 64 equal bins from the plane's minimum to its maximum (relative to the plane's own range; 0 for a plane of one value). |
| `normalized_variance` | `var / m²` (population variance; the squared coefficient of variation). CellProfiler's FocusScore is `var / m`, which changes with the intensity scale; divided by `m²` it is scale-free (design principle). |
| `tenengrad` | `(mean(gx²) + mean(gy²)) / m²` with central differences `gx = (I[y, x+1] - I[y, x-1]) / 2` over every pixel that has both neighbours in X (and `gy` likewise in Y). This is a central-difference Tenengrad, **not** the classical Tenengrad of the 3 x 3 Sobel operator (Krotkov): values are not comparable with Sobel-based ones. See the relation to `normalized_variance` above. |
| `laplacian_variance` | Variance of `I[y-1,x] + I[y+1,x] + I[y,x-1] + I[y,x+1] - 4 I[y,x]` over the pixels with all four neighbours, `/ m²`. |
| `correlation_1`, `correlation_4`, `correlation_16` | Pearson correlation of every pixel with its neighbour `k` pixels to the right, and (separately) `k` pixels below, over every such pair; the mean of the two. Blank when either direction has no pair (a plane not wider and taller than `k`, or read in blocks no more than `k` rows or columns across) or a constant side. These are Pearson correlations of pixel pairs at a distance, **not** CellProfiler's `MeasureTexture` "Correlation", which is a Haralick feature of a grey-level co-occurrence matrix of quantised intensities. **The emptiness marker:** `correlation_1` is about 0 (under 0.05 in absolute value, tested on simulated camera noise, Poisson shot noise plus Gaussian read noise) for an empty field of camera noise, where neighbouring pixels are independent, and at least 0.9 on fields with extended or blurred structure (tested); the Otsu metrics cannot show this. Optics and sensor binning can correlate noise, so read it as a flag, not a verdict. |
| `local_focus_median`, `local_focus_p10` | Each tile of a fixed 8 x 8 grid (tile edges at `floor(i * side / 8)`): its population variance `/ m²` (the plane's mean, so a dark tile is not inflated); the median and the 10th percentile over the 64 tiles (NumPy's default linear interpolation). Blank when a side is under 16 pixels. **`local_focus_p10` is content coverage, not focus:** when more than about 6 of the 64 tiles hold only background, the 10th percentile is the variance of that background (over `m²`), so it falls with the share of the field that is empty, not with blur (a sparse field of cells reads low at any sharpness). Read focus from `local_focus_median` on dense fields and from `tenengrad` and `laplacian_variance`. |
| `tile_mean_cv` | Population standard deviation of the 64 tile means over their mean: uneven content or illumination (never interpreted as illumination alone). |

**Planes read in blocks** (`read_in_blocks` true). The metrics are those of the whole plane,
whatever the blocks (owner decision of 16 December 2026, `qc_version` 2). Every metric is a
combination of sums over the plane (counts, sums of the pixels, of their squares and of the
products of each pixel with its neighbour at an offset); each block adds its own pixels, pairs
and Laplacian centres, and the pairs and centres that cross a block edge are added from the
rows above the block's band and the columns left of the block, which are kept while the plane is
read (`image_qc_seams`): the blocks come in raster order, and each pair or centre is added once,
when its last pixel arrives. The histogram metrics come from the histogram. So the memory limit,
which sets the blocks (with the file's strips, tiles or chunks), changes no value: for a pixel
type of at most 16 bits every sum is exact and a plane read whole or in any blocks gives the same
bytes (tested on blocks down to one pixel, a step exactly on a block edge, TIFF strips and tiles,
OME-Zarr 0.4 and 0.5 and sharded chunks, at three memory limits); for a float or 32-bit plane
the sums are rounded in float64, and the offset of a float32 plane is subtracted in float32, so its
last digits can differ with the blocks (measured
for float32, relative: up to `1.1e-8` on the test kit; more on made-up smooth images without any noise, where `laplacian_variance` differed by `1e-4`, and by 2 % when the image was one wide blur; up to `3.5e-7` on a made-up OME-Zarr image of
random noise in shards, for a `correlation_4` near zero, `3e-12` absolute; owner decision of 17 December 2026: float sums are not made exact, the difference is documented).

**Numerics.** For a pixel type of at most 16 bits the sums are taken about a whole number near
the block's mean (its rounded mean); every partial sum held in float64 is a whole number below
`2**53` and the partial sums are added as integers (`int64`, then Python integers), so every
sum is exact and does not depend on the blocks or the summation order. The metrics are then
computed once, from the sums about the plane's own offset (the rounded mean of a fixed grid of
its pixels, every `side // 16`-th row and column, the offset a plane held whole has). For a float or 32-bit image
the sums are centred on the block's mean (a float image) or rounded mean and taken in a fixed
order: the same machine gives the same bytes for the same blocks; another processor may change
the last digits. Workers do not change the table. The sums use
`numpy.vecdot`, so the dependency floor is NumPy 2.0 (`pyproject.toml`; the other floors were
raised with it to releases that import with NumPy 2: SciPy 1.13, Matplotlib 3.8.4 and, for the
`he-mask` extra, scikit-image 0.24).

**Memory.** The working memory of the QC sums is part of the estimate of a whole plane and of a
block (`image_qc.qc_memory`, added by `plane_binning.Binning`, so a plane is read in blocks when
the histogram and the QC sums together do not fit the limit; it also enters the workers' per-image
estimate): the float64 band buffer of `min(64, block height) + 16` rows of the block's width, the
column sums, the thin strips of the window sums, NumPy's casting buffers and, for a float block,
the one-byte-per-pixel mask of the finite scan. It is an upper bound, checked against the measured
peak (`tracemalloc`) over blocks of different shapes and types. A block of a plane read in blocks
also counts what the sums across its edges keep and make (`image_qc_seams.seam_memory`): 16 rows of
the plane's stored width, twice (the rows kept above the band and those kept for the next), as
the pixel type, 16 columns of the block's rows, twice, and the int64 or float64 copies of the thin
strips summed; checked the same way over the blocks of whole planes, the rows kept included.

**Reuse and resume.** The table is an output of the histogram step and follows its rules (§9,
§9.4): reused rows keep their QC rows; staged rows are staged with theirs; rows computed by another
version of preprocessing or normalization are recomputed (§9); an earlier table that is
missing, changed (SHA-256), of another `qc_version` or settings, or not holding exactly one row for
each channel of each histogram row, with that row's full identity (position, image, Z, T, labels,
path, plane ID and channel, not only plane ID and channel), recomputes every row, with the reason
in the report. Changing the metric definitions changes `qc_version`. **The memory limit** changes
no histogram row and, for a pixel type of at most 16 bits, no image QC row, but it sets the blocks,
on which the last digits of a float or 32-bit plane's metrics can depend: when the earlier run or
this one reads any plane in blocks, another `memory_limit` recomputes every row
(`rebuild_reason`: "the memory limit changed from X to Y ..."); with whole planes on both sides it
changes nothing. Staged rows record the limit in their key for an image read in blocks
(`RowKey.block_limit`) and are resumed only under it (reason in `staged_discarded`). The limit is
compared, not the resulting partition: a change that leaves the blocks as they were still
recomputes.

**Not measured:** the power-spectrum slope (PLLS: its cost per plane is over the design's
limit), background noise or SNR, stripes, bright artefacts, near-duplicates, time-lapse and
Z profiles. The channel-identity check does not use the metrics yet.

## 20. Header reading for other tools

Other tools (for example the OpticalFlow3D Profiler, on single-channel TZYX time-lapses) may read
image headers and run the header checks without a run. The stable entry points are:

| Entry point | What it gives |
|---|---|
| `inspect_tiff(path)` (TIFF), `inspect_image(path)` (TIFF or `.zarr`) | A `TiffMetadata`: shape, dtype, axes the header names, channel names, series count, physical sizes; no pixels are read. For an Aperio SVS slide (`.svs`, §2) these describe the baseline, the associated images it is read without are in `ignored_series`, and `check_metadata` gives `svs_baseline_only` instead of `multiple_series`. `stored_in` names the files of an image stored over several files (§2); `read_with_others` is true when other files can change how this one opens |
| `read_physical_sizes(path)` | A `PhysicalSizes`: pixel sizes X and Y, z-step, time step (`t`, with `time_unit`) and a unit per axis; ImageJ `finterval` and OME `TimeIncrement` are read; `time_from` names the source of the time step and `delta_t` gives an OME-TIFF's `Plane` `DeltaT` spacing (shortest, mean, longest, in seconds; #749), both for information only, not part of equality |
| `check_metadata(files, allow_z=True)`, `inspect_images(root, paths, allow_z=True)` | The `ValidationIssue` list of the header checks (§8) |

Z is read: ImageJ and OME TZYX stacks give axes `TZYX` and the Z size. Only preprocessing's own
experiment checks ask for a choice about Z-stacks by default (`z_stacks_not_chosen`, §2): `check_metadata(files)` and
`inspect_experiment` keep that refusal, and `allow_z=True` switches off that one error; unreadable
files, several series, pixel types, arrangement, channel counts and names, sizes, plane counts,
pixel sizes and units are still checked. `case_conflict` is not a header check: it comes from
folder discovery (`discover_experiment`, §1), so it is not reported from headers alone.

The base install depends on `morphobricks-normalization` through a git URL pinned to a release tag
or a full commit (`pyproject.toml`; it is not on PyPI), so a tool that installs this package needs
git access to that repository.

## 21. Run-folder entry: refusals, settings, record (Spec ADR 0007)

Spec ADR 0007 (accepted 30 November 2026, with its revision of that day and its later amendments)
gives every analysis brick one entry on a validated run folder. Preprocessing holds the pieces
every brick shares; it has no entry of its own (it writes the run folder).

**21.1 The run-folder refusals** (`run_folder_errors`). `RunInputs.open` refuses a folder state
with one `RunFolderError` (a `RunInputsError`) per code, built by the code's one constructor; its
`str()` is the ADR's text, which ends "Nothing was read or written.", and `paths` names the files
(the message lists at most ten, then ", and k more"). Refused before any pixel or mask is decoded.
**At read time** (Spec ADR 0007, "A refusal at read time"): a file found
changed after the open returned, when a brick reads it (`read_image`, `read_plane`, the window and
mask readers, `description()`, the run-level scaling fit), is `RUN_FOLDER_STALE` built with
`run_folder_stale(..., at_read=True)`: the same code, paths, reasons and text, ending "The file(s)
named were not read." instead, since other files may have been read by then. **At the end** of the
mask step, a mask changed since the run is the same again with `at_end=True`, ending "Do not use
results computed from the file(s) named.", since it was read.

| Code | When | Constructor |
|---|---|---|
| `RUN_FOLDER_NOT_A_RUN` | no folder, not a folder, or no manifest and no stopped run's report | `run_folder_not_a_run` |
| `RUN_FOLDER_STOPPED` | the run stopped (§9.1, unchanged) | `RunStoppedError` |
| `RUN_FOLDER_REPORT_UNREADABLE` | the stopped run's report cannot be read or is malformed (§9.1) | `RunReportUnreadableError` |
| `RUN_FOLDER_VERSION` | the run manifest, histogram table (the manifest's `schema_version`), conversion record or run report of another version; `reason` names the file kind and version; the text depends on the case (below) | `run_folder_version` |
| `RUN_FOLDER_STALE` | a file the run recorded changed or is gone (image, mask, table, image QC table, design, calibration, `ignored_masks.toml`, description, conversion record), or `calibration.csv` or `ignored_masks.toml` added; `reason` is `fingerprint`, `content`, `added` or `touched` (below), and `reasons` maps each file to its own | `run_folder_stale` |
| `RUN_FOLDER_MOVED` | every recorded image missing at the experiment root (or every mask at the masks root) | `run_folder_moved` |
| `RUN_FOLDER_UNRECORDED` | images or masks added since the run (`UnrecordedFilesError`, with `files`) | `run_folder_unrecorded` |
| `RUN_FOLDER_BUSY` | another run kept publishing while the folder was opened | `run_folder_busy` |
| `RUN_FOLDER_LAYOUT` | the folder rules (`masks_folder_issues`) or the link rules refuse the layout | `run_folder_layout` |
| `RUN_FOLDER_CONTENT_NOT_RECORDED` | content verification asked for (`RunInputs.open(..., verify_content=True)`) of a run that recorded no content SHA-256 (`settings.verify_content` false); `paths` is the run folder. Text: `RUN_FOLDER_CONTENT_NOT_RECORDED: {run folder} recorded no content hashes (the run had verify_content off), so its images' content cannot be checked. Run preprocessing again with verify_content on, or open it without content verification (verify_content=False or None). Nothing was read or written.` | `run_folder_content_not_recorded` |

**The `RUN_FOLDER_VERSION` messages** (Spec ADR 0007 A14, accepted 17 December 2026; issue #751).
`{what}` is the file (`run manifest`, `histogram table`, `conversion record` or `run report`),
`{found}` its version as written (`repr` when it is not text), `{expected}` the versions this
preprocessing reads of it (`8`, `6`, `4`, `1`) and `{release}` the installed
preprocessing. **Newer** means that `{found}` is a whole number, written as text, above every
version read of that file; any other value is not newer. Every reader gives them:
`RunInputs.open`, `read_manifest` (`ManifestVersionError`, the same text) and the histogram table
readers; `run` and the mask step give the first for a newer run manifest (§9.2).

| Case | Message |
|---|---|
| Newer, any file | `RUN_FOLDER_VERSION: {path} was written by a newer preprocessing ({what} version {found}; this one, {release}, reads {expected}). Update first: install the current release of the MorphoBricks tool you are using, which brings its own preprocessing. Do not run preprocessing {release} into this folder: it would replace the newer run. Nothing was read or written.` |
| Not newer: run manifest or run report | `RUN_FOLDER_VERSION: {path} was written by another preprocessing ({what} version {found}; this one reads {expected}). Run preprocessing {release} again into the same output folder; nothing is converted. The experiment description (morphobricks.toml) is kept. Give everything else again: the axes, the excluded images, the masks folder and any setting you changed. Nothing was read or written.` |
| Not newer: histogram table | `RUN_FOLDER_VERSION: {path} was written by another preprocessing ({what} version {found}; this one reads {expected}). Run preprocessing {release} again into the same output folder; nothing is converted. The experiment description (morphobricks.toml) and the settings of the old run are kept. Nothing was read or written.` |
| Not newer: conversion record | `RUN_FOLDER_VERSION: {path} was written by another preprocessing ({what} version {found}; this one reads {expected}). Convert the original images again into a new folder, then run preprocessing {release} on that folder. Nothing was read or written.` |

**The `RUN_FOLDER_STALE` reasons** (`STALE_REASONS`; Spec ADR 0007, "Stale reasons"):

| `reason` | Meaning |
|---|---|
| `fingerprint` | the file's size or modification time differ, or it is gone, and whether its content changed is not known (no content SHA-256 recorded for it, or the open did not verify content) |
| `content` | its SHA-256 differs from the recorded one |
| `touched` | its size or modification time differ but its content SHA-256 is the recorded one (an image or a mask, when the open verifies content); refused at the open |
| `added` | `calibration.csv` or `ignored_masks.toml` added since the run |

**A stale image's or mask's reason.** An image or mask whose fingerprint (size, modification
time) is not the recorded one is `RUN_FOLDER_STALE`, always refused when the run is opened. When the open verifies content
(below), the images and masks whose fingerprint differs, and only those, are hashed: `touched` when the
content SHA-256 is the recorded one, `content` when it differs, `fingerprint` when the file is gone
or its entry records no SHA-256. Otherwise the
reason is `fingerprint`: whether the content changed is not known. With several files, `reason` is
the strongest (`added`, then `content`, then `fingerprint`, then `touched`: `touched` means every file named was
only touched) and `reasons` is `{path: reason}`. The text is the ADR's either way. A file of the
output folder (table, design, calibration, description, conversion record) keeps its reason.

**`RunInputs.open(..., verify_content=None)`.** None (default): as the run recorded
(`settings.verify_content`): a run that recorded content SHA-256s has every image, and every mask whose
content it recorded, hashed once at open. `False`: fingerprints only, nothing read whole (a rewrite keeping size and time is
not seen; a mismatch is `fingerprint`). `True`: the content check; a run that recorded no
SHA-256 is refused with `RUN_FOLDER_CONTENT_NOT_RECORDED` before any image is checked. Any other value
is a `TypeError`. Reads after the open check fingerprints only, whatever the mode, with one
exception: the run-level scaling fit from the table (§22) also hashes each image it fits again
when the run recorded content SHA-256s.

`A_DESCRIPTION_REQUIRED` and `A_DRAFT_REFUSED` keep their classes (a draft stays
`A_DRAFT_REFUSED` before a stale description). OME-Zarr images without the `zarr` extra are
`ZarrNotInstalledError` (`zarr_not_installed`). Refusals outside the ADR's table keep their text
and code (`manifest_section_digest_mismatch`, ...) or stay uncoded: a mask recorded without axes
or as shared, an OME-Zarr labels group that cannot be read, a table row whose channels are not
the manifest's, a manifest that cannot be parsed (`ManifestFormatError`), a caller's path that is
no image of the run.

**Whose fault an error of reading is.** A brick that reads a run image by image records a damaged
image as failed and goes on (`execution.failed_images`, exit status 3); any other error stops it.
`image_at_fault(error)` tells the two apart for an exception raised by a read of this package. It
also looks at the errors it was raised from (`__cause__`), because a decoding error of any kind
is raised as a `PlaneReadError`.

| `image_at_fault` | Errors |
|---|---|
| True: this image fails, the next is read | an image or a mask that is damaged or incomplete; one stored in a way that cannot be read (`compression_not_bounded`, `WindowLayoutError`, `mask_lossy_codec`); mask values that cannot be used (a label out of range) |
| False: the run stops | too little memory (`MemoryError`, `PlaneMemoryError` and its kinds); a read the system refused (`OSError`: no permission, no file, a disk or network error); a package or codec that is not installed; a refusal of the run (`RunInputsError`, such as `RUN_FOLDER_STALE`) or any other coded one (`R_MASK_CONTRADICTS_REPRESENTATION`); a request that does not fit the image (window bounds, level or channels); a programming error (`TypeError`, `IndexError`, `AttributeError`, ...) |

`MASK_DAMAGED` is the `code` of the error of a mask file that is damaged or incomplete, whether its
header or its pixels show it: `masks.header.MaskDamagedError` (a `ValueError`), and
`masks.window.MaskReadError` (a `PlaneReadError` too) from a window read. Its text does not repeat
the code. An OME-Zarr label image whose metadata cannot be read is an `NgffError`, without a code.

**21.2 Entry refusals** (`entry_errors`). `EntryError` (`code`, `message`, `fix`, `subjects`;
`as_json()` for the command line's stderr): `ENTRY_SETTING_MISSING`, `ENTRY_SETTING_INVALID`,
`ENTRY_OUTPUT_PLACE`, `ENTRY_OUTPUT_EXISTS`, `ENTRY_OUTPUT_INCOMPLETE`, `ENTRY_IDENTITY_UNCERTAIN`,
one constructor each, with the ADR's texts under its revision R2 (choices are settings) and its
amendment of 4 December 2026 (A12): when the brick's own code is verified and a library of its
identity is what is uncertain (the first one the record lists, `entry_identity.uncertain_library`),
the fix of `ENTRY_IDENTITY_UNCERTAIN` cases (a)-(b) names that library, its version and why
(`uncertain_code_fix`: no `RECORD`, with the `pip install --force-reinstall --no-deps
"<name>==<version>"` that writes one, or an editable install) instead of telling the user to
reinstall the brick; a brick replaced while Python runs (§15.3's `replaced_since_loaded`, issue
#539) is told to restart Python, not to install anything. These are the six codes preprocessing builds; ADR 0007 and ADR 0015 I4 also
name `ENTRY_MASK_OTHER_RULE`, for which preprocessing has no constructor.

**21.3 Settings** (`entry_settings`, `entry_declaration`). A brick declares its settings in its
ADR 0011 `defaults.toml` plus a static `entry_settings.json` keyed `<section>.<key>` (`type`,
`allowed` as a list or `{"from_folder": ...}`, `required`, `affects_values`, `recorded_fact`, `must_give`;
`required` is `"always"`, `"never"` or `{"when": ...}` another setting `equals` a value or, for a
list setting, `contains` it); the
key sets are equal, closed-list keys excepted. A setting that has a default may be left out of the
settings file: the default is used and recorded as one (ADR 0007 RE5, amended 26 December 2026). A
value reaches an entry run from the settings
file (`given`), an earlier output (`record`), the Spec's closed list (`spec_default`:
`execution_route`, `scoring_unit`, `fov_subset`, `keep_border_objects = false`,
`inspection = "thumbnails"`, `design = "paired"`, `format = "parquet"`), the notebook's
device (`notebook_default`), one allowed value (`fixed`) or the brick's `defaults.toml`
(`brick_default`; `execution_default` for an execution setting, `affects_values` false), in this
order. A default that is not an allowed value on this folder is not used. A setting without a
default is the person's choice: left out while required, or left at its `"<CHOOSE: ...>"`, it is
`ENTRY_SETTING_MISSING`. So is a setting declared `"must_give": true` where `required` holds: its default fits one study and
would mislead in another, so it is not used, and the refusal shows it as the usual value
(`SettingDeclaration.usual_text`). Where `required` does not hold, that default is used as any other.
The settings file to fill still writes it out. `identity` holds values, not sources: a short file and a full file with
the same values give the same identity, so one reuses the other's output. `entry_settings.SOURCES`
holds these seven and the two sources ADR 0007 A2 and A5 add, which a brick sets itself in its
record (`resolve_settings` never gives them; issue #663): `fitted` (`entry_settings.FITTED`, a
value the brick fitted, recorded under its own key beside the value as given, for example
CellPatcher's `cell.patch_size_fitted`) and `off` (`entry_settings.OFF`, a setting off by
default and left out of the settings file, recorded as `{"value": null, "source": "off"}`), both
with `affects_values` true, since both are in the identity. The device has no Spec value: the
closed list names it only for the notebook default, except in fiberfeatures, whose default device
is `cuda` (`entry_declaration.BRICK_DEFAULTS`; Spec ADR 0002 AR9, owner decision of 15 December
2026). There, when nobody named a device, `resolve_settings` asks the brick's `cuda_problem` once:
where the GPU is not usable the value is `cpu`, its source stays `spec_default`, and
`EntrySettings.device_default` holds the declared default and the reason, and an
`EntryDeviceWarning` says so. `build_record` writes it to `execution.device_default`, outside the
identity, and the notebook card shows it after *Check* and after *Run*. Such a device declares
`allowed` `["cpu", "cuda"]`. A named device, one from an earlier output's record included, is never
replaced. The notebook card shows this default and gives no device while it is left there; the
settings file to fill holds it as a comment. **The defaults used are said** (`entry_defaults`), from
the record's `settings` part: `defaults_text(settings)`, also `EntryResult.defaults_text()`, is the list every brick's `check` prints,
one paragraph per section, a long list or table shown by its size, and `""` when no default was
used; `settings_used_text(settings)` is the text of `settings_used.toml`, an ordinary settings file
with `# default` behind each value that was left out. The record check (`check_entry_record`) requires each recorded setting to
hold `value`, `source` and `affects_values`, and does not restrict `source` to `SOURCES` (ADR 0007
lists the sources but does not say the record check refuses another). The closed list here is
`entry_declaration.SPEC_DEFAULTS`, with `BRICK_DEFAULTS`. Beside the `<section>.<key>` settings,
`entry_settings.json` holds one more key, the `inspection` inventory, declared with the
`common.inspection` setting (§24).

**21.4 The record** (`entry_record`, `entry_identity`, `entry_publish`). `morphobricks_entry.json`
(sorted keys, UTF-8, LF, one-space indent, final newline), written last and never over an
existing record: `entry_version` (1), `brick`, `run_folder`, `source`, `resolver`, `settings`,
`execution`, `locations`, `outputs`, `identity` (the SHA-256 of the canonical JSON (sorted keys,
compact) of `entry_version`, `brick` without its thread setting `threads` and its `uncertain`
reason, `run_folder` without its path and the table's file SHA-256, `resolver`, and the values of
the settings with `affects_values`) and `written_at`. Reuse or refuse
(`reuse_or_refuse`) follows ADR 0007 RE10. When the reused output holds a `report_findings.json`
(§9.5) whose `findings` are not those of the run folder's, one `UserWarning` says that the list has
changed since the output was measured; the output and its record stay as they are, and nothing is said
when either list is missing or cannot be read. Publication is exclusive (`publish`). The libraries
of `brick` are the brick's requirements, directly or through another, every extra included,
**except the installers `pip`, `setuptools` and `wheel`** (ADR 0007 A10,
`entry_identity.INSTALL_TOOLS`), which are neither listed nor followed; a name the brick passes in
`libraries` is identified whatever it is. That rule is one public function,
`result_libraries(distribution, libraries=())` (the public namespace `entry_identity`:
`from morphobricks_preprocessing import entry_identity`), with `library_identity(name)` (version,
Git commit and `RECORD` SHA-256 of one library, and `uncertain`: `EDITABLE_INSTALL` or
`RECORD_MISSING`), `direct_requirements(distribution)` and `thread_setting(threads)`: a brick that
keys anything else by the libraries it computes with (MorphoFeature's cache) uses them and keeps no
copy. `write_entry_record` of a record whose `brick` is
`uncertain` writes it and then warns (ADR 0007 A11; `EntryIdentityWarning`, text
`identity_warning`) that the output will never be reused, naming the reason and the fix.

**21.5 Test helpers.** `testing_spy.decoder_spy` counts every pixel-decoding route;
`testing_folder_states.derive_state` and `report_state` make the folder states of ADR 0007 row E2.

**21.6 The entry's public names.** A brick imports these from the package itself
(`from morphobricks_preprocessing import output_files`) and keeps no copy.

| For | Names |
|---|---|
| The two setting refusals | `InvalidSetting`, `MissingSetting`, `entry_setting_invalid(problems)`, `entry_setting_missing(brick, missing)`; `entry_error_json(error)` is the one JSON object a command line writes for any refusal; `refusal_text(refusal)` is that object as text for a person, which every command prints first (the object stays the last line of stderr) |
| The defaults used | `defaults_text(settings)`, `settings_used_text(settings)` (§21.3) |
| The settings file | `PLACEHOLDER` (`"<CHOOSE:"`: a value that starts with it is still missing), `BINARY_MASK_POLICIES` (the values `entry.binary_mask_policy` may take) |
| The parts of the record | `brick_identity`, `run_folder_part(inputs)`, `source_part(inputs, images, masks)`, `resolver_part(provenance)`, `output_files(folder)`, `build_record`, `recorded_settings(record)` |
| The output folder | `ENTRY_FILENAME`, `check_output_place`, `default_output`, `staging_folder`, `write_entry_record`, `check_entry_record`, `reuse_or_refuse`, `publish`, `EntryResult`, `EntryIdentityWarning`, `identity_warning` |
| An image that cannot be read | `image_at_fault(error)`, `MASK_DAMAGED` (§21.1) |
| A feature's definition | `definition_sha256(content)`: the SHA-256 of the fields as canonical JSON (sorted keys, compact, UTF-8, a tuple as a list, an enum member as its value); the rule never changes, because recorded hashes depend on it |
| preprocessing's findings | `pass_findings_on(inputs, folder, brick)`: writes the opened run's findings file (§9.5) into the brick's output folder, before its record is written, for the programs that read this output; the bytes are the run folder's. `False`, with one `UserWarning` that says why, and no file, when the run has no readable one: the brick goes on. `parse_findings(content)`: the manifest's SHA-256 and the `ReportFindings` of the bytes of a findings file that a brick passed on (§9.5) |
| How many images at once | `workers_within_memory(images, bytes_each, *, most=None)` -> `(workers, sentence)`: one worker per image, at most one per CPU (or `most`), and all together at most half of the free memory (§16, "Memory of this process"), at least 1. A number the user gave is used as is, without calling this. The sentence says why when memory lowered the number, else `""`. `bytes_each` is the brick's own measured estimate for the largest image: what a worker holds before it reads, plus bytes per pixel value times height x width x channels |
| A file's digest | `file_sha256(path)`: the lower-case hexadecimal SHA-256 of the file's bytes, read in blocks of 1 MiB, so its size does not matter; the one file digest of every manifest and record |

`output_files` gives each file of a folder but the record, relative with `/`, sorted, with its
`file_sha256`; a link, or anything that is not a regular file or folder, is an `EntryRecordError`
(a `ValueError`).

## 22. Run-level fits and the border rule (Spec ADR 0012)

**Repeat groups** (`RunInputs.repeat_groups()`, `run_inputs_groups`). The one source of a run's
biological-repeat groups: `RepeatGroups.groups` maps each `(condition, biological_repeat)`
folder pair to the repeat group the published description gives its FOVs (`Fov.repeat_group`),
sorted; `repeats_digest` is the description's `repeats` section digest; `record()` is
`{"source": "experiment_description", "repeats_digest", "groups": {"<condition>/<repeat>":
group}}`. A FOV without a group is `missing_repeat_group` (its images as `paths`); the images of
one folder pair in several groups `repeat_group_conflict` (the run manifest as `paths`). No pixel
is read.

**Scaling fit** (`fit_scaling`, `scaling_fit`). On an opened run, with normalization's
`NormalizationSettings` (scope `biological_repeat`, `fov` or `plane`), the channel IDs and optionally
the FOV keys and the names of the groups to fit (`groups`; the planes that make a group stay the
same, and only theirs are read, #615): normalization's `scope_groups`, then `fit` per group,
nothing else computes a value. From the run's plane histograms (default; each image fingerprinted
again and content-hashed when the run verified content, `RUN_FOLDER_STALE` when it changed; a caller
that has just opened the run may leave the hashing out with `check_content=False`, which has no
effect when `RunInputs.open` did not hash the images itself (`content_verified` is False), and then
an image changed after opening with its size and time kept is not found; exactly one row per plane with each
fitted channel at the run's C index, `FIT_HISTOGRAM_MISSING`; normalization's default bin count
and, unless exact, the min-max range, `FIT_HISTOGRAM_BINNING`) or from the images
(`source="images"`, each plane read once with `read_plane` and histogrammed by normalization).
A group with no finite pixel or no spread is `FIT_GROUP_UNDEFINED`. With
`partial_channels="planes_with_channel"` a channel is fitted from the planes that have it, its
`n_fovs` and `n_planes` count those, a group without it has no entry for it, and a channel no image
has is a `ValueError`. By default a fitted channel a FOV lacks
is refused before normalization runs: from the table as `FIT_HISTOGRAM_MISSING` ("no histogram
of this channel"), from the images as an uncoded `ValueError`; normalization's
`A_SCOPE_INCOMPLETE` (`ChannelScopeIncompleteError`) is passed on unchanged if normalization
raises it. Another scope or source, no channel, a channel twice, or an unknown or repeated FOV
key or group is a `ValueError`. `ScalingFit.by_repeat_name(clip)`, `by_fov(clip)` and
`by_plane(clip)` give the plain-data `scaling` providers read (per channel `method`, `offset`,
`scale`, `clip`, `n_fovs` for a repeat, `n_planes`); one repeat folder name in two groups is
`FIT_REPEAT_NAME_AMBIGUOUS`. `ScalingFit.record()` holds `fit` (`repeat_scaling`), `settings`
(normalization's `to_settings()["common"]`), `inputs` (the channels), `n_fovs`, `n_planes`,
`histogram_source`, `plane_histograms` (table route), `repeat_groups` (`biological_repeat`
scope) and `groups` (only when some were asked for); it holds no `scope_digest`. Normalization's warnings about the groups are in `ScalingFit.issues`,
those of one group's fit in its `parameters.issues`. Two differences from Spec ADR 0012's record (#665): ADR 0012 names `settings` as
`NormalizationSettings.to_dict()`, which normalization v0.10.0 removed; `to_settings()["common"]`
is what MorphoFeature's own scaling record and CellPatcher's `normalization_settings` write and
what MorphoEmbed's record is compared with, so it is kept. ADR 0012 also lists "the
`scope_digest` of `fovs`" (ADR 0002 AR12), but that digest covers the request's `fov_subset`
mode (`all` or `explicit`) and its `z_indices`, which `fit_scaling` is not given (its `fovs` is a
list of keys either way), so
it is not recorded rather than recorded with a guessed mode.

**Border rule** (`border_labels`, `border_rule`). The non-zero labels with a pixel on the image
border, after the label check `checked_labels` (2-D, at least one pixel, preprocessing's
`masks.check_labels`; a `ValueError` naming the mask otherwise). Every brick that removes border
objects calls it, under the setting `keep_border_objects` (default `false`, a Spec default, §21.3).

**Refusals** (`fit_errors`). `FitError` (`code`, `message`, `fix`, `subjects`, `paths`), one
constructor per code of `FIT_CODES`: `missing_repeat_group`, `repeat_group_conflict`,
`FIT_HISTOGRAM_BINNING`, `FIT_HISTOGRAM_MISSING`, `FIT_GROUP_UNDEFINED`,
`FIT_REPEAT_NAME_AMBIGUOUS` and `FIT_NO_OBJECT` (`fit_no_object`, raised by CellPatcher's
crop-extent fit, not by preprocessing); the message ends with the fix; a caller adds its provider
with `with_subjects`, never by rewording. The error pickles with every field.


## 23. Inspection thumbnails (Spec ADR 0015 I1b, I1c)

Preprocessing owns the rendering code every brick calls for its inspection outputs (ADR 0015
I1c, owner answer 6): `morphobricks_preprocessing.inspection_render` (with its reduction step
`inspection_reduce`, whose names it re-exports), pure modules that read and write no file.
Bricks own only their scientific transforms; none keeps a copy of these rules (ADR 0014 S8).
This section fixes the rendering; the `inspection` setting, the `inspection/` folder and
`inspection.json` are §24.

| Rule | Value (the constant, defined once in the modules) |
|---|---|
| Longest side | at most `MAX_SIDE` = 1024 pixels |
| Size rounding | one whole factor `f = ceil(max(H, W) / 1024)`; the thumbnail is `ceil(H / f) × ceil(W / f)` |
| Downsampling | area average of each `f × f` block; a block cut by the bottom or right edge averages the pixels it holds; float64 sums added in a fixed order (block offsets row by row), so windows give the bytes of the whole array |
| Axes | a 2-D array is `YX`; a 3-D array declares `axes`, `"CYX"` or `"YXC"` (`AXES`), never guessed |
| Large planes (ADR 0004) | read window by window (`read_reduced`, `reduce_windows`), never whole; windows are block-aligned (multiples of `f`, or the plane's edge) and do not overlap, together covering every block once (`thumbnail_windows`, at most `WINDOW_SIDE` = 4096 pixels per side by default); a brick's windows with halos are cropped to their cores; anything else is refused; a pyramid level is reduced as its own plane |
| Non-finite values | refused (`RenderError`) by default, in the source and again in the reduced values before colour (an overflowing sum) |
| Undefined pixels (opt-in) | with `undefined="nan"` (`UNDEFINED_MODES`), a NaN pixel is undefined (an infinity is still refused): a block holding at least one defined pixel is the mean of its defined pixels (`Reduced.defined` is their share); a block with none is drawn `UNDEFINED_COLOUR` = (255, 0, 255) and the picture is RGB; `display_only` limits come from the drawn blocks only, none when no block is drawn |
| Channels | one 8-bit image per channel (grey; RGB with undefined blocks) |
| `colour_scale = "measured"` | the given limits `(low, high)`, finite, `low < high`; `round(255 × clip((v - low) / (high - low), 0, 1))`, half to even; when `high - low` overflows float64, every term is halved first (the same ratio), so finite values never give NaN |
| `colour_scale = "display_only"` | limits from the thumbnail's own values: of `n` sorted values, ranks `floor((n - 1) × 0.5 / 100)` and `ceil((n - 1) × 99.5 / 100)` (`LOW_PERCENTILE`, `HIGH_PERCENTILE`); if equal, the minimum and maximum; if still equal the thumbnail is flat, drawn `FLAT_GREY` = 128 with limits `(v, v)` |
| Overlays | boolean regions only (a label image is turned into the region it marks by the brick), at most 7, in the order given: region `k` in `OVERLAY_PALETTE[k]` = (230, 159, 0), (86, 180, 233), (0, 158, 115), (240, 228, 66), (0, 114, 178), (213, 94, 0), (204, 121, 167) (Okabe and Ito, without black); each blended at `OVERLAY_OPACITY` = 0.4 times the share of the thumbnail pixel it covers, then outlined in full colour where its coverage is at least `OUTLINE_COVERAGE` = 0.5 next to a pixel where it is not; a later region is drawn over an earlier one; rounded once, half to even; a block drawn `UNDEFINED_COLOUR` keeps it under every region, so the record's `undefined` counts what the picture shows |
| Class images | 2-D integer images with 2 to `MAX_CLASSES` = 256 declared, distinct classes (more, or a value not declared, is refused: a label image of object IDs is never drawn as classes); each block takes the class with the most pixels, a tie going to the class declared first; declared class `k` is coloured `OVERLAY_PALETTE[k]` for `k < 7`, then HSV hue `((k - 7) × CLASS_HUE_STEP) mod 1` (`CLASS_HUE_STEP` = 0.618033988749895), saturation `CLASS_SATURATION` = 0.65, value `CLASS_VALUE` = 0.9, each channel `round(255 × c)`; the record's `colour_scale` is `display_only` with no limits and its `classes` |
| Pictures with a legend (`inspection_key`, opt-in: `InspectionWriter.keyed`) | the same geometry, colours and encoder, then a white band of `KEY_ROWS` = 144 rows (at least `KEY_WIDTH` = 624 wide) with a title, a legend and up to four lines of text in fixed 5 × 7 dot letters, never a system font; the file stays within 1024 pixels a side, so `f = ceil(max(H / 880, W / 1024))` (`keyed_grid`) |
| Windows that split blocks (`BlockSums`) | whole-number sums (a float first rounded to a multiple of 2⁻³⁰), so any windows in any order and from any thread give the same bytes; a window given twice counts once |
| File | 8-bit PNG (grey or RGB), chunks IHDR, IDAT and IEND only, unfiltered rows, one zlib stream at level `ZLIB_LEVEL` = 3; no time, host, path or text |
| Record | `Thumbnail.record()`: `colour_scale`, `limits` (or null), `size`, `source_size`, `factor`, `regions`, `undefined` (thumbnail pixels drawn undefined), `classes` (or null): plain data for an `inspection.json` entry; with a legend also `key` (the file's `size`, `title`, `lines`; `size` outside it stays the picture's) |

Equal inputs give equal bytes on every run (IC2). Across machines the decoded pixels are equal;
the PNG bytes are equal while Python's zlib is the same deflate implementation: zlib-ng (used,
for example, by some Python builds) compresses the same pixels to other bytes.
`tests/test_inspection_render.py` pins golden digests of the decoded pixels, and of the bytes
with the reference zlib.

### 23.1 Pictures that are not inspection files (`inspection_display`)

For pictures for people to look at, in any image a run accepts (the report page, §9.5; not
`inspection/`, whose rules above are unchanged). Same area average, display limits, colours and
encoder, and:

| Rule | Value |
|---|---|
| Size and part | the longest side is the caller's limit, by one whole factor; a picture may show a part of the plane (`box`), reduced as that part alone; read in full-width bands of whole blocks, and the height of a band never changes a value |
| Non-finite pixels | a block holding **at least one** NaN or infinity is drawn `UNDEFINED_COLOUR`, under every mask; they count in no average and no limit; the note gives their exact number in the part shown |
| Flat images | when every finite source value is the same, the note gives it (the averages of an image that is not flat may be equal: then no such note) |
| Compared pictures | one range, from the lowest low to the highest high finite limit of each (`shared_limits`). An average hides texture finer than its block, so compare images of similar size |
| Faint pictures | `ShownChannel.faint(limits)`: the picture's own high limit is at most 10 % of the way up the shared range (`low + 0.1 × (high − low)`). Never for a flat picture, or without a shared range. The report page draws a faint picture with 256 grey levels and says that it is dim |
| Colour | the three channels of a colour image as red, green and blue; two or three `merged` channels added as cyan, magenta and yellow (`MIX`), a pixel over full brightness made darker in all its parts alike; each channel with its own limits |
| Masks | labels are sampled (the first pixel of each block), never averaged: objects outlined, or what is outside a region darkened and tinted; a mask of another size than the picture is refused |
| Grey levels | a whole number from 2 to 256, fewer for a smaller file: each value takes the nearest level, black and white included; magenta stays exact |

## 24. Inspection outputs: the setting, the inventory, the folder (Spec ADR 0015 I1, I1a, I2)

Preprocessing holds the pieces every brick's orchestration shares (it has no entry of its own,
§21, and its own run writes no `inspection/`; `tissue-mask` writes one `inspection/` in the folder
of each mask ID, image by image, §15.3).

**The setting** (`inspection_inventory`). `[common] inspection = "thumbnails" | "none" |
"full"`, the same in every brick: a brick declares `common.inspection` in `entry_settings.json`
exactly as `inspection_inventory.SETTING_DECLARATION` (`type` `string`, `allowed` the three
values in that order, `affects_values` false, `default` `"thumbnails"` with `spec` `"ADR 0015
I2"`; its own `help` and `unit`), or `read_declaration` refuses it (`DeclarationError`). It is a
Spec default (§21.3) and outside the identity: inspection files are auxiliary (ADR 0007 RE7 as
amended), so the files outside `inspection/` and the record's `identity` are the same for every
value. Another value is `ENTRY_SETTING_INVALID`.

**The inventory** (I1a, owner answer 4). The `inspection` key of `entry_settings.json`, read
statically with the declaration (`EntryDeclaration.inspection`), declared together with the
setting (one without the other is refused). One entry per picture, keyed by the brick's name for
it (lower-case letters, digits, `_`):

| Field | Meaning |
|---|---|
| `kind` | `input` (the input as read), `transform` (a transformed image the brick measured), `region` (a mask or derived region, drawn over the input), `classes` (a class image) |
| `settings` | the declared settings it depends on (optional; their values go into `inspection.json`) |
| `when` | the condition under which it is written (optional), as a setting's `required`: `{"setting": k, "equals": v}` or `{"folder": source}` |
| `channels` | one picture per channel (optional): `{"setting": k}` (a string or a list of strings) or `{"from_folder": "channel_ids"}` (the image's own channel IDs) |
| `full` | whether `"full"` also writes it at full resolution (optional, false; never on an `input`) |

**The folder** (`inspection_output.InspectionWriter`). The brick names it (`<staging>/inspection`,
or MorphoFeature's `<run>/inspection/<provider>`). One folder per image key
(`ImageKey(fov, t=None, z=None).path`: the four FOV key parts, then `t<t>` and `z<z>` when the
brick measures planes), holding `<item>[.<channel>].png` (rendered by §23) and, with `"full"`,
`full/<item>[.<channel>].ome.tif`: the measured 2-D array, not cast (a boolean region as `uint8`
0 and 1), as OME-TIFF compressed with deflate at level 6 (`TIFF_DEFLATE_LEVEL`), its OME-XML
UUID a name-based UUID of its path, its OME-XML `Creator` and TIFF `Software` the fixed text
`TIFF_CREATOR` (no library version), no time. As for the PNGs (§23), the decoded pixels are equal
everywhere, but the compressed bytes depend on the deflate build tifffile uses (zlib or zlib-ng).
A name part is unaccented letters, digits, `._+-`, spaces and parentheses (so `Image (1)` is one;
owner decision of 15 December 2026), starting with a letter, a digit or `(`, not ending with a dot
or a space, not a Windows device name (`CON`, `PRN`, `AUX`, `NUL`, `COM1`-`COM9`, `LPT1`-`LPT9`, with
any extension, in any case) and at most 255 UTF-8 bytes; anything else is refused. The setting's
value must be one of the three, or the writer refuses it. A picture not declared, of another
kind, whose `when` does not hold, of a channel not expected, or at full resolution when not
declared `full` is refused when it is given. A file is never overwritten and never written
through a link: each file is created exclusively (`open(..., "xb")`, which also refuses a
dangling link), and the inspection folder, an image key's folders and `full/` must be real
folders, never links. `"none"` renders and writes nothing (no folder). `"full"` on an OME-Zarr run (`image_format="ome-zarr"`) is refused
before any picture: its OME-Zarr writer is not implemented.

**`inspection.json`**, at the folder's root, written by `InspectionWriter.finish(image_keys)`:
canonical JSON (sorted keys, compact, UTF-8) and one final LF. `inspection_version` (1), `brick`,
`inspection` (the value) and `files`: for each file, by its path in the folder, `image_key`
(`fov`, `t`, `z`), `item`, `kind`, `channel` (or null), `source` (the brick's, naming the `image`
or `mask` it shows and its plane), `transform` (`name`, and `settings`: the value of each setting
the item depends on), then the thumbnail's `Thumbnail.record()` (§23) or, for a full-resolution
file, `colour_scale` `"measured"`, `limits` null, `size`, `dtype`, `format` `"ome-tiff"` and
`compression` `"deflate"`.

**The check** (`check_inspection`, ADR 0015 IC1). The folder's files are exactly the expected
inventory for the settings and the measured image keys (`expected_inventory`) plus
`inspection.json`, nothing missing and nothing extra, and its folders are exactly those the files
lie in (an empty or unexpected folder is extra); a link anywhere in it is refused; `inspection.json` names exactly those
files, each with `source`, `transform` and `colour_scale`; every thumbnail is at most 1024 pixels
a side; with the record's `outputs`, each file is listed there under `inspection/`. With
`"none"` the folder must not exist (not even a link). `finish` runs it without the outputs; the
brick then calls `check_inspection(..., outputs=record["outputs"])` once more after
`build_record`, so the record is checked to list every inspection file. Equal inputs and settings write
byte-identical folders (IC2).

**Reuse** (owner answer 3). The identity leaves `inspection` out, so an output written with one
value is reused for a request with another and keeps its inspection; `reuse_note(recorded
settings, requested)` is the sentence a brick prints then.

**Image by image** (`inspection_append`). A producer that publishes image by image (`tissue-mask`)
writes each image's pictures with `InspectionWriter` into a staged folder of their own, and
`put_image(staged, folder, brick, key, held=None)` moves them into the one `inspection/`, merging their
entries into its `inspection.json`: the result is, byte for byte, the folder the writer gives for
all its images at once, in whatever order they came. `read_folder` refuses a folder that is not
exactly what its `inspection.json` (of that `brick`) names; system files (`.DS_Store`), and a
folder they alone are left in, are ignored. The first image's staged folder becomes `inspection/` by one rename; for the next ones
the record names the pictures first, then their folder is renamed into place. An image named with
none of its pictures there is *pending* (a stopped process): it is ignored, and `drop_pending`
removes its entries. One process at a time writes a folder. `put_image` reads the folder first,
unless a batch gives what it holds (`held`, the value the call before returned, while
`HeldFolder.unchanged` says that nobody wrote its `inspection.json` since; §15.3).

## Where each guarantee is enforced

This index maps classes of requirements in this contract to the Spec decisions they come from,
the contract sections that state them, the tests or gates that fail when they are broken, and the
modules that implement them. "Review" means that no test or gate fails on a violation today: the
guarantee, or the part named, holds only through code review. The gates are the shared ADR 0014
gates in `tools/gates/`, run by `tools/check.py` (G3 is the canonical-math register in
`tools/gates_register.toml`, G6 its constants, G10 the routes and refusal rows, G11-G13 the entry
defaults, shared settings and refusal codes); the ownership rule is `tools/gates/code_rules.py`
`RESERVED_NAMES`. The index lists existing checks; it is not a new framework. Test modules are in
`tests/`; modules are in `src/morphobricks_preprocessing/` unless another brick is named.

| Requirement class | Spec | Contract | Enforced by | Modules |
|---|---|---|---|---|
| Description required on every route | ADR 0002 AR10, AR11 (1) | §0 | `test_route_equivalence.py`, `test_python_api.py`, `test_cli_exit_status.py`, `test_run_description.py`, `test_mask_step_description_gone.py`; gates G10/G1 (register refusal row `A_DESCRIPTION_REQUIRED`) | `required_description.py`, `run_inputs.py`, `cli_run.py`, `run/mask_step.py` |
| Folder hierarchy & identities (levels, names, case, links, mounts, positions) | ADR 0001; ADR 0002 AR11 (2) | §1, §16 | `test_discovery.py`, `test_spec_discovery.py`, `test_links.py`, `test_mounts.py`, `test_links_store_unreadable.py`, `test_manifest_position_id.py`, `test_canonical_id_columns.py`; Review: the 84 ms listing figure | `discovery.py`, `image_tree.py`, `folder_rules.py`, `links.py`, `mounts.py`, `image_names.py`, `mask_names.py` |
| Axes & image types (roles, header check, missing axes, Z choice, OME-Zarr, RGB suggestion) | ADR 0001; ADR 0014 (one rule) | §2, §3, §13 | `test_axes.py`, `test_axis_check.py`, `test_x_before_y.py`, `test_absent_axis_sizes.py`, `test_zarr_input.py`, `test_zarr_labels.py`, `test_check_metadata_allow_z.py`, `test_image_type.py`, `test_route_equivalence.py` | `axes.py`, `axis_check.py`, `axis_review.py`, `size_checks.py`, `zarr_input.py`, `image_type.py` |
| Channel identity & description (semantics, coverage, unit records, section digests) | ADR 0002 AR10, AR11; ADR 0001; ADR 0006 | §0, §9, §9.1 | `test_spec_run_inputs_semantic.py`, `test_run_inputs_semantic.py`, `test_manifest_channel_coverage.py`, `test_manifest_unit_records.py`, `test_manifest_section_digests.py`, `test_description_immutable.py`, `test_channel_counts_per_folder.py`, `test_described_unit_checks.py` | `description_record.py`, `channel_plan.py`, `run_inputs_semantic.py`, `unit_consistency.py`, `run/description_run.py` |
| Volumes: the run record (sizes of every image, pixel size codec, checks, table state) | ADR 0010 VC1-VC5 | §9, §9.1 | `test_volume_record.py`, `test_volume_record_runs.py`, `test_manifest_version.py` | `manifest_volume.py`, `manifest_checks.py`, `manifest_files.py`, `run/outputs.py`, `run_inputs_checks.py`, `run_inputs_semantic.py` |
| The run manifest is closed; the image QC table is complete | ADR 0010 VC3, VC15 | §9 | `test_manifest_closed.py`, `test_manifest_after_update.py`, `test_image_qc_coverage.py` | `manifest_closed.py`, `manifest.py`, `image_qc_table.py`, `run_inputs_checks.py`, `run/outputs.py` |
| Volumes: reads and statistics for other bricks | ADR 0010 VC6, VC8, VC9 | §9.1 | `test_volume_handoff.py` | `run_inputs_statistics.py`, `run_inputs_planes.py`, `run_inputs_mask.py` |
| Histogram semantics, table schema (v6) & digests | ADR 0008; ADR 0003 HV1, HV3 | §4, §5, §6 | `test_histogram_table_v6.py`, `test_histogram_range.py`, `test_histogram_goldens.py`, `test_manifest_version.py`, `test_run_workers_bytes.py`, `test_unreadable_cap.py`, `test_report.py`; normalization's own suite | normalization `parquet_io`, `histogram`; `run/outputs.py`, `run/rows.py`, `run_inputs_checks.py`, `plane_errors.py` |
| Consumer manifest & consumer check (file, discovery, pick, rules, record, pinned re-check) | ADR 0009 | §9, §9.6 | `test_consumer_manifest.py`, `test_consumer_discovery.py`, `test_consumer_inventory.py`, `test_consumer_snapshot.py`, `test_consumer_check.py`, `test_manifest_version.py` | `consumer_manifest.py`, `consumer_discovery.py`, `consumer_metadata.py`, `consumer_snapshot.py`, `consumer_rules.py`, `consumer_record.py`, `consumer_request.py`, `consumer_check.py`, `consumer_describe.py`, `run/consumer_step.py`, `cli_consumer.py` |
| Manifest versions & reading (required keys, no defaults, older versions) | ADR 0002 AR10, AR11 (7); ADR 0007 | §9, §9.1 | `test_manifest_version.py`, `test_manifest.py`, `test_manifest_v2.py`, `test_run_inputs.py`, `test_f10_check_and_named_masks.py`, `test_brick_checks.py` | `manifest.py`, `manifest_versions.py`, `manifest_files.py`, `manifest_fields.py`, `mask_record.py` |
| Validation severities & codes | ADR 0002 AR10 | §8 | Per-code tests (`test_validation.py`, `test_write_target.py`, `test_dataset.py`); Review: the table's completeness against emitted codes and its list of protected names | `validation.py`, `log_target.py`, `write_target.py` |
| Calibration (file, units, containment, pixel sizes) | — | §2, §9.3, §11 | `test_calibration.py`, `test_calibration_docs.py`, `test_calibrate_containment.py`, `test_calibration_root_target.py`, `test_physical_sizes.py`, `test_micrometre_conversion.py`, `test_exact_unit_conversion.py`, `test_imagej_unsupported_unit.py`, `test_tiff_size_read_errors.py`; gate G6 (`physical_sizes.PIXEL_SIZE_TOLERANCE`, registered in `gates_register.toml`); Review: the 0.1 % pixel-size tolerance is not in the register | `calibration.py`, `calibration_io.py`, `run/calibrate.py`, `physical_sizes.py`, `pixel_size_checks.py`, `length_units.py`, `ngff_scale.py` |
| Source fingerprints & content verification | ADR 0007 | §9, §9.4, §21.1 | `test_verify_content.py`, `test_content_hash_default.py`, `test_run_generation_binding.py`, `test_mask_run_binding.py`, `test_mask_scan_binding.py`, `test_manifest_version.py`; Review: the instant between the final check and the replace (documented limit) | `fingerprint.py`, `source_content.py`, `run/preflight.py`, `mask_binding.py`, `run/generation.py` |
| Determinism / byte identity (`written_at`, workers) | ADR 0004 EW9 | §9, §9.4 | `test_run_workers_bytes.py`, `test_run_workers.py`, `test_run_workers_max_ram.py`, `test_default_workers.py`, `test_output_permissions.py` (POSIX); Review: performance figures | `run/outputs.py`, `run/workers.py`, `run/pipeline.py`, `_io.py` |
| Staging, restart & publication | ADR 0007 | §9.4 | `test_resume.py`, `test_publication.py` (POSIX), `test_publication_removes.py`, `test_spec_publication.py`, `test_design_publication.py`; Review: the Windows row | `run/staging.py`, `run/resume.py`, `run/reuse.py`, `run/generation.py`, `run/publish.py` |
| Modes, recorded inputs & lock | — | §9.2 | `test_modes_lock_report.py`, `test_masks_recorded_inputs.py`, `test_stale_lock_calibrate.py`, `test_segmentation_write_lock.py`, `test_mask_conversion_lock.py`, `test_cli_exit_status.py` | `run/modes.py`, `run/recorded.py`, `run/lock.py`, `lock_file.py` |
| RunInputs reading & pinned surface (open, reads, windows, codecs, resolver) | ADR 0002; ADR 0004; ADR 0005 | §9.1 | `test_run_inputs.py`, `test_run_inputs_window.py`, `test_run_inputs_manifest_sha256.py`, `test_codec_memory.py`, `test_codec_bounds.py`, `test_jpeg_no_fallback.py`, `test_window_memory.py`, `test_spec_resolve_request.py`, `test_brick_api_surface.py`; Review: the contract's prose list of the surface | `run_inputs*.py`, `windows.py`, `window_reader.py`, `codec_bounds.py`, `jpeg_piece.py`, `__init__.py` |
| Stopped run | ADR 0007 | §9.1 | `test_run_inputs_stopped.py`, `test_stopped_run_text.py` | `run_inputs_stopped.py` |
| Report page | — | §9.5 | `test_report_page.py` (incl. plotly asset SHA-256), `test_report_page_content.py` | `report_page*.py`, `report_kit*.py`, `run/report_step.py` |
| Folder consistency (balance, channels, sizes) | — | §11 | `test_dataset.py`, `test_run.py`, `test_role_sizes.py`, `test_metadata.py`; gate G6 (`UNBALANCED_IMAGES_LOW/HIGH`); Review: the panel list against `CONSISTENCY_CODES` | `dataset.py`, `size_checks.py`, `metadata.py`, `notebook_folder.py` |
| Derived experiment design (output only, never read back) | ADR 0001 decision 6; ADR 0002 AR10 (2), (9) | §12 | `test_spec_derived_design.py`, `test_design.py`, `test_design_file.py`, `test_design_empty_run.py`; Review: the `describe` row | `design.py`, `design_derive.py`, `cli_describe.py` |
| Intensity checks (thresholds owned by normalization) | ADR 0014 | §14 | `test_intensity.py`, `test_unchecked_channels.py`, `test_settings.py`; ownership rule (`RESERVED_NAMES`); normalization's own suite | normalization `checks.py`; `intensity.py`, `run/pipeline.py` |
| Channel-identity check (offsets, limits, pairs) | — | §9, §14.1 | `test_channel_identity.py`, `test_channel_identity_pairs.py`, `test_channel_identity_run.py`; gates G3, G6 (`OFFSET_FRACTION`, `PAIR_TOLERANCE`); Review: the simulation rates | `channel_identity.py`, `channel_identity_model.py`, `channel_identity_text.py` |
| Masks: discovery, headers, strict binary, scan & relationships | ADR 0005 BM11 | §15, §15.1 | `test_masks.py`, `test_masks_v040.py`, `test_mask_lossy_codec.py`, `test_binary_check_rule.py`, `test_spec_binary_masks.py`, `test_mask_scan.py`, `test_mask_ties.py`, `test_mask_hierarchy_cycles.py`, `test_ignored_masks.py`; gates G3, G6 (`INSIDE_*`, `SAME_OBJECTS_*`, `GROUPED_*`, `CONNECTIVITY`) | `masks/`, `mask_checks.py`, `mask_rules.py`, `mask_scan.py`, `mask_pairs.py`, `mask_pieces.py` |
| Mask conversion helpers & lineage | ADR 0005 BM12 | §15.2, §16 | `test_spec_mask_conversion.py`, `test_spec_class_conversion.py`, `test_lineage_reader_dispatch.py`, `test_cli_convert_mask.py`, `test_notebook_mask_conversion.py` | `mask_conversion.py`, `mask_lineage.py`, `lineage_schema.py`, `dataset_mask_convert.py` |
| H&E tissue mask (run and array routes) | ADR 0005 BM15; ADR 0015 | §15.3, §15.4 | `test_he_tissue_rule.py`, `test_he_tissue_mask.py`, `test_he_tissue_v3.py`, `test_he_tissue_array.py`, `test_he_tissue_core_only.py`, `test_he_tissue_consumer_gate.py`, `test_he_tissue_white.py`, `test_he_tissue_tiles_exact.py`, `test_he_tissue_tiles_pieces.py`, `test_he_tissue_tiles_route.py`, `test_he_tissue_tiles_integrity.py`, `test_he_tissue_registered.py` (ADR 0015 I1-I3: compression, `purpose`, inspection, earlier masks), `test_he_tissue_inspection_folder.py` (the shared `inspection/`), `test_code_identity.py`; gate G6 (`WHITE_PERCENTILE`) | `he_tissue_rule.py`, `he_tissue_compute.py`, `he_tissue_mask.py`, `he_tissue_reuse.py`, `he_tissue_file.py`, `he_tissue_inspection.py`, `he_tissue_tiled.py`, `he_tissue_tiles.py`, `he_tissue_route.py`, `he_tissue_thumbnail.py`, `he_tissue_array.py`, `run_inputs_tissue.py`, `code_identity.py` |
| Segmentation hand-off & Cellpose | ADR 0015 | §15.5 | `test_segmentation_handoff.py`, `test_segmentation_record.py`, `test_segmentation_case_folder.py`, `test_segmentation_cellpose*.py` (stubbed); Review: real-Cellpose behaviour (not run by default) | `segmentation_handoff.py`, `segmentation_record.py`, `segmentation_cellpose*.py` |
| Shared rules for other bricks (owned here, not copied) | ADR 0014; ADR 0005 | §16, §20 | Ownership rule `RESERVED_NAMES` (`tools/check.py --rules`), `test_brick_api_surface.py`, `test_header_axes.py`, `test_check_sources.py`, `test_label_binary.py`; Review: names not in `RESERVED_NAMES` (`label_binary`, `border_labels`, `fit_scaling`, `mask_name_issues`) | `physical_sizes.py`, `masks/labels.py`, `masks/binary.py`, `metadata.py`, `sources.py`, `run_inputs_error.py` |
| Named-axis copies (`convert`, record v4, projection) | — | §17 | `test_convert.py`, `test_convert_integrity.py`, `test_convert_links.py`, `test_convert_partials.py`, `test_conversion_record_v4.py`, `test_ome_zarr_copy.py`, `test_projection_record_strict.py`, `test_run_projection.py`; Review: Windows long paths and non-POSIX liveness | `conversion*.py`, `copy_axes.py`, `ome_zarr_copy.py`, `projection*.py`, `run_inputs_projection.py` |
| Description draft (format, save, resume, publish) | ADR 0001; ADR 0006 | §18 | `test_draft_format.py`, `test_draft_file.py`, `test_draft_answers.py`, `test_draft_spec_commit.py`, `test_draft_pairing.py`, `test_rgb_header_override.py`, `test_notebook_tag_by_repeat_two_notebooks.py` | `draft_format.py`, `draft_answers.py`, `run/draft_file.py`, `run/description_file.py` |
| Image QC metrics (definitions, blanks, blocks, reuse) | — | §9, §19 | `test_image_qc.py`, `test_image_qc_reasons.py`, `test_image_qc_blocks.py`, `test_image_qc_memory.py`, `test_image_qc_reuse.py`, `test_image_qc_run.py`, `test_numpy_floor.py`; gate G6 (`TILE_GRID`, `ENTROPY_BINS`); Review: quoted numeric observations, the no-extra-read performance | `image_qc.py`, `image_qc_sums.py`, `image_qc_table.py`, `image_qc_record.py`, `plane_binning.py` |
| Aperio SVS slides (baseline only, `MPP`, associated images ignored) | — | §1, §2, §17, §20 | `test_svs_slide.py`, `test_check_record.py`, `test_discovery.py` | `svs_slide.py`, `metadata.py`, `physical_sizes.py` |
| Header reading for other tools | — | §20 | `test_check_metadata_allow_z.py`, `test_physical_sizes.py`, `test_absent_axis_sizes.py`, `test_header_axes.py` | `metadata.py`, `physical_sizes.py` |
| Run-folder entry: refusals (`RUN_FOLDER_*`, `ENTRY_*`) | ADR 0007 | §9.1, §21.1, §21.2 | `test_run_folder_errors.py`, `test_stale_reasons.py`, `test_read_time_refusal.py`, `test_rewritten_files.py`, `test_entry_record.py`, `test_entry_identity.py`; gate G13 (code names); Review: MorphoCoverage's copies of the texts | `run_folder_errors.py`, `run_inputs_checks.py`, `entry_errors.py` |
| Run-folder entry: settings & record | ADR 0007; ADR 0011; ADR 0013 | §21.3, §21.4, §21.5, §21.6 | `test_entry_settings.py`, `test_entry_must_give.py`, `test_entry_defaults.py`, `test_entry_record.py`, `test_entry_identity.py`, `test_result_libraries.py`, `test_entry_public_names.py`, `test_testing_spy.py`; gates G11, G12; Review: "only declared defaults" at run time | `entry_settings.py`, `entry_defaults.py`, `entry_result.py`, `entry_declaration.py`, `entry_record.py`, `entry_publish.py`, `testing_folder_states.py` |
| Run-level fits & border rule | ADR 0012 | §22 | `test_scaling_fit.py` (bit-identical references, refusals, border rule equal to CellPatcher's); Review: that every brick calls the border rule | `run_inputs_groups.py`, `scaling_fit.py`, `fit_errors.py`, `border_rule.py` |
| Thin routes & route equivalence | ADR 0014 | §0, §9.2 | `test_route_equivalence.py`, `test_notebook_*.py` (headless); gates G9, G10, G14; Review: notebook text and layout | `workflow.py`, `cli*.py`, `notebook*.py` |
| Documentation links & examples | — | all | `test_doc_links.py`, `tools/gates/doc_links.py`, `tools/gates/documentation.py`; Review: prose correctness, provenance labels and dates | — |
| Inspection thumbnails (geometry, area average, colour, overlays, classes, PNG, windows) | ADR 0015 I1b, I1c, IC2, IC3 | §23 | `test_inspection_render.py`, `test_inspection_classes.py`, `test_brick_api_surface.py` | `inspection_render.py`, `inspection_reduce.py`, `preview_render.py` |
| Inspection outputs (the setting, the inventory, the folder, `inspection.json`, the IC1 check) | ADR 0015 I1, I1a, I2, IC1, IC2, IC4 (the `"full"` part of I2 and IC4 is not met by `tissue-mask`: #714) | §24 | `test_inspection_output.py`, `test_he_tissue_inspection_folder.py` | `inspection_inventory.py`, `inspection_output.py`, `inspection_append.py`, `entry_declaration.py` |
