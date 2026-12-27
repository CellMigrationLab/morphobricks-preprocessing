# Common dataset problems and how to fix them

Use this page if [organising your data](../organise-your-data.md) or
[registering your dataset](../usage.md) does not go as expected. Find your symptom or
search for its message code. Each table gives the likely cause, the fix and the step
to repeat.

Start with the message shown in the notebook or terminal, or open
`discovery_report.txt` in the output folder if a run has written it. Errors stop the
affected operation. Warnings ask you to review the data; notes indicate checks that
could not be performed. Do not change a declaration just to make a warning disappear.
Never guess channel identities, axes, calibration or biological pairing.

Find your problem:

- [Folders and file names](#folders-and-file-names)
- [Experimental design and channels](#experimental-design-and-channels)
- [Image formats, axes and calibration](#image-formats-axes-and-calibration)
- [Masks and segmentation](#masks-and-segmentation)
- [Image quality warnings and checks not performed](#image-quality-warnings-and-checks-not-performed)
- [Reruns and using the dataset in another tool](#reruns-and-using-the-dataset-in-another-tool)

## Folders and file names

| What you see | Why it happens | How to fix it | Repeat |
|---|---|---|---|
| My folder or images are not found (`experiment_not_found`, `no_images`) | The wrong folder is selected, or no supported images remain. | Select the experiment root and check the files and exclusions. See [supported images](user_guide.md#reference-c-supported-images). | Discover |
| My folder structure is rejected (`folder_too_deep`, `tiff_outside_leaf`) | More than three folder levels, or images beside subfolders. | Use the [experiment hierarchy](../organise-your-data.md#understand-the-experiment-hierarchy); keep images in the last folder of each branch. | Discover, then review the proposed description |
| A name is refused (`invalid_name`, `reserved_folder_name`, `case_conflict`) | Names have leading/trailing spaces, are missing-value markers such as NA or null, conflict by case, or misuse the reserved name `single`. | Use meaningful, consistently spelled names. Use `single` only in lower case and when it is the only member at that level. See [the full folder rules](user_guide.md#reference-a-the-experiment-folder-and-the-masks-folder). | Discover and describe |
| Two images have the same position (`duplicate_position_id`, `linked_twice`) | Two paths represent the same image, or two names differ only by extension or case in one folder. | Keep one path per image; give distinct positions distinct names. Do not count the same image twice. | Discover and describe |
| A folder cannot be read (`unreadable_folder`); a warning about an external link (`link_outside_folder`: followed and recorded since PP2) | Permissions, disconnected storage or data outside the selected root. | Check storage and permissions; select or arrange a self-contained experiment folder. See [folder rules](user_guide.md#reference-a-the-experiment-folder-and-the-masks-folder). | Discover |
| The output folder is refused (`output_inside_experiment`) | Results would be written inside the source images. | Choose an output folder outside the experiment. The default is next to it. | Repeat the refused step |

If an experiment already has a published description, review the recorded identities and
confirm changes rather than starting over blindly. See
[Changing a published description](python.md#changing-a-published-description).

## Experimental design and channels

| What you see | Why it happens | How to fix it | Repeat |
|---|---|---|---|
| Repeats are incorrectly paired | Folder names do not reflect the true biological preparations. | Correct the names before a first registration, or use [explicit pairing](describe-your-experiment.md#explicit-pairing). Never pair independent preparations. | Discover and describe |
| A description will not publish (blockers, open questions, `A_DESCRIPTION_REQUIRED` on check or run) | Required scientific declarations are missing, or no description has been published. | Review the unanswered questions, complete the declarations and publish only when ready. | Describe and publish, then validate |
| Different channel numbers or orders (`R_FAST_LAYOUT_CONTRADICTION`, `different_channel_counts`, `R_CHANNEL_COUNT_MISMATCH`, `R_HEADER_CONTRADICTION`) | The standard single channel list contradicts an acquisition or the files within an acquisition differ. | Verify the actual stored channels and their order. Use [per-acquisition descriptions](describe-your-experiment.md#different-channel-layouts-strict-answers); if images within one acquisition differ, organise them into appropriate separate acquisitions without inventing independent repeats. | Describe, publish and validate |
| RGB images and fluorescence images are rejected together (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`) | This version requires one image type per experiment. | Process them as separate experiments. If a scanner stores RGB without declaring it, verify the samples and follow the [RGB header guidance](user_guide.md#reference-g-every-message-code). | Describe and publish the corrected inputs |
| The notebook and CLI disagree about unsaved answers (`R_DRAFT_EXISTS`, `R_DRAFT_CHANGED`) | A draft exists or was edited by another session. | Reload the notebook's saved answers and publish there; archive an unwanted draft only if you intend to discard it. See [message codes](user_guide.md#reference-g-every-message-code). | Describe and publish |
| Preparation or acquisition differs between repeats | Comparability is a scientific declaration, not a result of a successful run. | Review [Comparability](describe-your-experiment.md#comparability) and use the supported per-repeat declarations where needed. | Describe and publish |

## Image formats, axes and calibration

| What you see | Why it happens | How to fix it | Repeat |
|---|---|---|---|
| An image will not open (`unreadable_tiff`, `unreadable_ome_zarr`, `unreadable_planes`) | A file is corrupt, incomplete or in an unsupported encoding. | `check` and `run` leave a damaged image out by themselves and name it (`damaged_images_left_out`). Copy or export it again and run again. When no image of a described acquisition folder can be read, the run stops (`R_UNIT_NOT_FOUND`). One of these errors still stops the run when no image can be read, or when the computer is the cause (memory, disk, permission). | Discover, validate and run |
| Multiple positions in a file (`multiple_series`) | One file contains several fields, scenes or series. A whole-slide file renamed `.tif`, or a scanner format other than Aperio SVS, is refused this way too. | Export each field of view separately. Keep Aperio slides named `.svs`: their baseline image is read (`svs_baseline_only`). | Discover and describe the exported data |
| Parts of one image (`same_image_listed_twice`) | Some programs store one image over several files, for example Micro-Manager above 4 GB. Each part opens as the whole image and would be counted as an image. | In Fiji, open one part with **File > Import > Bio-Formats** and save it with **File > Save As > OME-TIFF**. Use the new file instead of the parts. | Discover and describe the new files |
| Different or unsupported pixel types (`mixed_dtypes`, `unsupported_dtype`) | Pixel types differ or are unsupported. | Process separate experiments or make appropriate copies, preserving the quantitative meaning of intensities. | Discover and describe |
| Axes are unknown or contradictory (`axes_not_named`, `axes_contradict_header`, `missing_axes`, `plain_stack_not_confirmed`) | File metadata do not identify the dimensions, disagree with the stated roles, or do not cover new images. | Confirm roles from the acquisition and preview, or [write named-axis copies](calibration-and-conversion.md#named-axis-copies-of-images-that-do-not-name-their-axes). The CLI may need named-axis copies before publication. Do not guess or silently transpose images. | Describe and validate; register copies as new inputs |
| Z-stacks stop the check or the run (`z_stacks_not_chosen`) | What to do with multiple depth slices is your choice; there is no default. | [Keep them or project them](calibration-and-conversion.md#z-stacks-keep-them-or-project-them), depending on the tool you use next. | Kept: validate and run. Projected: discover and describe the copies |
| Pixel size is missing, invalid or differs (`missing_pixel_size`, `invalid_physical_calibration`, `different_pixel_sizes`, `calibration_differs_from_header`) | Metadata or calibration statements differ or cannot be used. | Check the microscope settings and [state verified pixel sizes](calibration-and-conversion.md#stating-pixel-sizes) where needed. Correct inaccurate statements. No pixel size is guessed. | Validate and rerun |
| A large image cannot be read (`plane_over_memory_limit`, `compression_not_bounded`) | Its layout or compression cannot be processed within the memory limit. | Review [the message-code reference](user_guide.md#reference-g-every-message-code); use the `convert` command the message prints (in the notebook, the button it names): it writes OME-Zarr copies that fit the default limit. Or adjust the memory setting where appropriate, or re-export supported tiled TIFF copies. | Run, or register the copies |

## Masks and segmentation

| What you see | Why it happens | How to fix it | Repeat |
|---|---|---|---|
| Masks are not found (`mask_missing`, `mask_without_image`, `mask_outside_type_folder`, `mask_in_inspection_folder`) | Paths or names do not match the images, or some masks are absent. | Check the [mask organisation](../organise-your-data.md#organise-your-masks) and [existing masks workflow](masks.md#existing-masks). Restore missing masks if the analysis needs them. | Declare, record and validate masks |
| A mask has the wrong size or number of planes (`mask_size_mismatch`, `mask_planes_mismatch`) | It does not match the full-resolution image or its time points. | Use the mask generated for that image at the same dimensions, with one plane per time point for a time-lapse. | Record and validate masks |
| A mask representation is rejected (`R_MASK_CONTRADICTS_REPRESENTATION`, `mask_pixel_type`, `mask_lossy_codec`) | Label values, storage or declared representation are incompatible. | Check whether the image really contains binary, instance or grouped labels. Export integer or boolean labels as appropriate using lossless storage; [convert or declare them](masks.md) according to their real meaning. | Declare, record and validate masks |
| A downstream tool reports `A_MASK_UNCHECKED` | The required mask has not passed mask validation. | If the masks folder was moved without the experiment, first run preprocessing again with `--masks` naming the new folder. Then, or if nothing was moved, run the masks step on this output folder: `morphobricks-preprocessing masks --output FOLDER`. Follow the [mask workflow](masks.md#existing-masks), including its final validation step. | Validate masks, then retry the analysis |
| Cellpose refuses a GPU | The requested device is unavailable. | Choose an available device explicitly; there is no silent fallback. See [Cellpose](masks.md#cellpose). | Segmentation |

## Image quality warnings and checks not performed

These are prompts to review your data, not automatic exclusion or correction rules.

| What you see | Why it happens | How to respond |
|---|---|---|
| Some images or repeats are unusually bright or dark (`image_intensity_outlier`, `repeat_intensity_shift`) | Intensity distributions differ from the comparison group. | Inspect the images, staining, acquisition, focus and possible artefacts. A real biological difference can also cause a warning. |
| Images are saturated or a channel is blank (`saturated_image`, `saturated_signal`, `no_intensity_spread`) | Pixels reach the type's maximum or lack intensity variation. | Check exposure, gain and signal. Saturated intensity cannot be recovered by normalisation. |
| A channel may be swapped (`channel_unlike_others`, `possible_channel_swap`, `ambiguous_channel_swap`) | A channel's intensity distribution is unusual relative to other images. | Check original images and acquisition records; correct the description only if the channel identity is actually wrong. |
| A check was not assessable (`repeat_shift_not_assessable`, `image_outlier_not_assessable`, `saturation_not_assessable`) | Insufficient data or values that do not allow that comparison. Groups below the minimum image count may also be skipped without a note. | Review the limitation; inspect the original data. Acquire more independent repeats if that comparison is required. |

The [quality-control page](outputs-and-quality-control.md#quality-warnings) explains the
checks and their limits. If you change source files, descriptions, exclusions or settings
after review, validate and rerun the affected dataset. Do not raise a threshold merely to hide
an unexplained difference.

## Reruns and using the dataset in another tool

| What you see | Why it happens | How to fix it | Repeat |
|---|---|---|---|
| The output is locked (`output_locked`) | A run is active or an interrupted run left its lock. | Wait for the active run to finish. Remove a stale lock only after confirming that no process is using the output folder; see [blocking errors](outputs-and-quality-control.md#blocking-errors). | Run |
| A run, `check`, `masks` or `calibrate` stops with `PublicationIncompleteError` | An earlier run switched to its new results but could not move every file into place, or the record in the output folder's hidden `.publish` folder (or `run_manifest.json`) was damaged or changed since, so it is not certain whether those results were published. Nothing is discarded. | Close programs that hold the output files open and run again. If the message says the record cannot be read, look at `.publish/publication.json` and restore it if you have a copy; otherwise move the files `run_manifest.json` names from `.publish` into the output folder, or delete `.publish` and rerun. See [every output file in detail](outputs-and-quality-control.md#every-output-file-in-detail). | Run |
| Files changed during the run (`source_changed_during_run`, `mask_changed_during_run`) | Acquisition, copying or segmentation changed inputs during preprocessing. | Finish all writes to the input folders before rerunning. | Run |
| A tool stops with `RUN_FOLDER_STALE` | A file that the run recorded has changed or is gone. | First find out why. Running preprocessing again accepts the files as they are now and replaces the run that shows what was there before. If the change was not intended, put the original files back. If it was, run preprocessing again (and the masks step when a mask changed). | Run |
| I added images or masks (`UnrecordedFilesError` on opening), or changed recorded files (integrity refusal) | The registered dataset no longer describes the current inputs. | Review and [update the published description](python.md#changing-a-published-description) as needed, rerun and revalidate changed masks. | Describe as needed, validate and run |
| Every histogram is recomputed | Inputs, histogram settings or axes changed, or a full run was requested. | This may be expected. See [settings and reruns](settings.md) before changing settings. Keep the experiment in a stable location. | Run, if needed |
| A later tool cannot open my dataset | The original experiment folder was selected, the recorded inputs changed, or the registered folder is incomplete. | Select the registered output folder. Review the error and [handoff requirements](outputs-and-quality-control.md#handing-the-dataset-to-a-later-tool); rerun if stale or incomplete. | Open again, or validate and run |
| A later tool reports `A_SCOPE_INCOMPLETE` or refuses an input type | Some images lack the required channel, or the analysis has more restrictive input requirements. | Select an explicit supported scope with the required channel or consult the downstream tool's supported inputs. For Z-stacks, see [which tools take them](calibration-and-conversion.md#z-stacks-keep-them-or-project-them). Do not invent missing channels. | Retry the analysis on a compatible scope |

For a problem not covered here, search the full [message-code reference](user_guide.md#reference-g-every-message-code).
The [advanced documentation index](README.md) lists the detailed procedures, settings and contracts.
