# The other texts of the bank

Each text that stands on none of the example pages, or only in a plot, filled: 3 and 12% stand for a
number, and [image] for the value of that name.

## actions.toml

The findings: what was found, and what to do.

- `one_thin`: 1 image with much less tissue than the others
- `shift_identity`: 3 warnings of the check of the channels are about this channel too.
- `unbalanced`: Unequal numbers of images: 3 to 3 for each [of], fewest in [names]
- `unbalanced_most`: Unequal numbers of images: 3 to 3 for each [of], most in [names]
- `missing_channel`: [channels] are not in every repeat
- `missing_channel_steps.1`: If it was imaged there, check that the files were exported with all channels.
- `missing_channel_steps.2`: If it was not, use this channel only where it exists.
- `one_condition_each`: Each biological repeat is in one condition only
- `one_condition_each_note`: Nothing is missing when each animal, embryo or patient belongs to one group.
- `not_in_every_condition`: Some biological repeats are not in every condition
- `not_in_every_condition_note`: No action is needed if a repeat was not made for a condition.
- `read_messages`: Each message in the Details says what to do about it.
- `beside_swap`: The other wells of this repeat were probably imaged the same way: look at them before you correct anything ([places]).
- `exchanged.found`: In 3 wells or dishes, each of two channels looks like the other one does elsewhere.
- `exchanged.steps.1`: Open an image of each well or dish listed: does each channel show its stain?
- `exchanged.steps.2`: If two channels are exchanged, correct the channel names in the description and run preprocessing again.
- `exchanged.steps.3`: If they are right, look up whether the stain or the exposure differed there.
- `unlike.found`: In 3 wells or dishes, a channel looks like other channels do elsewhere, and not like itself. Few cells, bright debris or a strong treatment can give this too.
- `unlike.steps.1`: Open an image of each well or dish listed: does the channel show its stain?
- `unlike.steps.2`: If it does, look up whether the stain or the exposure differed there, or whether the condition itself changes the stain.

## alike.toml

The sections on the biological repeats of each condition, and on the conditions within a repeat.

- `with_it`: With the image itself, up to [fold]-fold ([channel], [condition]).
- `background`: The background differs between conditions in [channels]: in every image of one condition it is higher than in every image of another. It is shown, not judged.
- `conditions.lead`: Each condition is compared with the other conditions of the same biological repeat.
- `conditions.lead_control`: Each condition with a marked control is compared with it in the same biological repeat: [pairs].

## card.toml

How a section says its answer, the first list, and what was not checked.

- `elsewhere`: What to do is in the section of this warning:
- `nothing_first.1`: No check found anything to look at.
- `nothing_first.2`: Apart from this, no check found anything to look at.
- `only_checked`: This says nothing about what was not checked.
- `never_of.bright`: how much of the range of the detector the signal uses
- `named_images.all`: Every image is named by a check of single images or masks ([images]).
- `microscope.uneven_light`: clean the camera window and the objective if the shape is a spot or a ring, take an image without a sample with the same settings, and level the dish or slide.
- `microscope.signal_cut_at_zero`: raise the offset of the detector until the empty background is above 0, and collect more light where the signal is weak.
- `microscope.repeat_less_sharp`: check the focus before each repeat.
- `microscope.dark_slice`: check the shutter, the lamp or laser, and that the Z drive had time to settle.
- `microscope.film_moves`: let the stage and the dish settle before the film, and use a drift correction if there is one.

## channels.toml

The section on the channels: which one is missing where, and how much each looks like itself elsewhere.

- `present`: [channel] is present in [where].
- `title`: How much each channel looks like itself elsewhere
- `like`: , like [other]
- `no_value.1`: not imaged
- `more`: The first [most] of 3 rows. All values are in the data of this figure.
- `not_compared_title`: Not compared (3)
- `rows.1`: Each row is one biological repeat, and shows its well or dish that is least like itself
- `map_legend`: **Similarity of each channel to itself in [others].** Each channel image was compared with the images of all channels in [others], using intensity and texture measures, each divided by its standard deviation within a channel. The percentage of the [k] most similar images that carry the same channel name is displayed (mean of the images; darker squares indicate higher values). [row]3.

## common.toml

Words used in more than one part of the page: chips, tables, and small notes.

- `find_one`: Find one of 3 [lower]
- `output_folders_files`: the output folder's files
- `rows_shown_others`: 3 of [total] rows shown; the others are in [where].
- `light_dark`: Light / dark
- `mask_validation_started_after`: <strong>Mask validation was started after this page was written.</strong> Its masks section may no longer apply. The page is written again when the mask step finishes; if this notice stays, the step stopped: run it again.
- `not_yet_checked`: not yet checked
- `no_longer`: validation no longer applies
- `left_out`: left out to keep the page within its size limit
- `no_pooled_values`: No pooled values: the page was built without the histogram rows.
- `single.1`: condition '[single]', biological repeat '[single]'
- `single_repeat.1`: , biological repeat '[single]'
- `points_summary`: The 3 [unit] are too many to draw one by one. For each repeat: a line from the lowest to the highest value, a bar for the interquartile range, a short line at the median; as points only what a check names.
- `points_flagged_left_out`: 3 flagged [unit] are not drawn; the tables list them.
- `needs_newer_browser`: This graph could not be opened: it needs a newer browser (Chrome or Edge 80, Firefox 113, Safari 16.4, or later).
- `partial`: No pooled values for this repeat: the channel is missing in some of its images. A later step asks whether to use only the images that have it.
- `less_1`: less than 1 %
- `shown_smaller`: shown smaller, at [width] × [height] pixels, to keep the page small
- `state_size`: State it on the notebook's pixel size card. On the command line, with your folder and your number: `morphobricks-preprocessing calibrate FOLDER --size . XY NUMBER um`
- `chunks_title`: Parts of OME-Zarr images that are not stored
- `chunks_note`: Programs usually leave out empty regions: a part that is not stored reads as one fixed value (in a mask, the background). An interrupted copy or download also loses parts: if the image was copied, compare its number of files and bytes with the original's.
- `how_to_read.2`: How to read this, and what it assumes
- `stacks_unchecked`: Z-stacks kept in 3-D have no such check
- `brightest_axis`: brightest pixels (grey levels)

## cores.toml

The card on the numbers of tissue cores.

- `cores_legend`: Numbered tissue cores ([mask_id]); each number is that of its core in the mask file
- `cores_columns.3`: cores
- `cores_columns.4`: cut by the image border
- `cores.title`: Please check the number of cores: 3 in 3 images
- `cores.found`: [mask_id] gives a number to each separate piece of tissue of at least [limits] mm². It cannot know what a core is: large dirt gets a number too, cores that touch share one, and a core in several large parts gets several.
- `cores.steps.1`: Compare the number of cores in the table with the slide.
- `cores.steps.2`: If dirt has a number, leave that number out of your results, or number the cores again, as a new mask, with a larger limit.
- `cores.steps.3`: If cores share a number, or one has several, correct the mask by hand, then run preprocessing and the mask step again.

## coverage.toml

Why a question was not looked at in every image, after "Not checked: ".

- `zarr`: (OME-Zarr: make it in another program, such as Fiji)
- `but_sums`: , unless all images are Z-stacks with the same number of slices
- `no_sum`: the slices of a Z-stack could not be added up, most often for want of memory
- `one_condition`: there is only one condition
- `repeats_unknown`: the conditions within a repeat (the biological repeats are not described)
- `none_compared.1`: the conditions within a repeat (no two conditions share a biological repeat, so conditions and repeats cannot be told apart)
- `none_compared.2`: the conditions within a repeat (no control is in a biological repeat of the conditions it is marked for)
- `some_repeats`: [name] in some repeats
- `without.1`: [names] (no other condition in the same biological repeat)
- `without.2`: [names] (no image of the control in the same biological repeat)
- `no_control`: [names] (no control is marked)
- `not_above_zero`: ratios where a mean is 0 or below: [where]
- `no_intensity`: the intensity of the conditions ([why])
- `light`: this run holds no check of the light
- `no_highest`: the values of a channel have no fixed highest value (decimal numbers), or it has no pixels
- `decimal`: decimal numbers have no highest value
- `short_films`: a film needs [least_odd] time points or more with a known intensity
- `slices`: the slices, which this run did not record: run preprocessing again
- `stack_films`: films of Z-stacks are only checked for movement and dark slices
- `stack_series`: Z-stacks saved as one file for each time point are not followed over time
- `mask_step`: run the mask step to check the mask files
- `on_projection`: . For a fluorescent stain, run preprocessing on their maximum projection[zarr]; not for transmitted light
- `no_count`: a mask file could not be counted
- `tissue`: the share of tissue was not measured in every image
- `only_one`: only one image, so there is nothing to compare it with
- `focus_part`: the focus of some repeats (compared for 3 images only)
- `numbers`: an unusual number of outlines in some images (compared in 3 of 3: [why])

## data.toml

The tables of the section "What was read from the files?".

- `in_pixels`: 3 of 3 images are measured in pixels, as you stated; lengths cannot be compared in micrometres.
- `depths_in_pixels`: 3 of 3 Z-stacks have their Z step in pixels, as you stated; depths cannot be compared in micrometres.
- `no_name`: [axes] (?: not named in the file)
- `axes_columns.1`: stored axes
- `axes_columns.2`: roles
- `axes_columns.3`: roles from
- `axes_columns.4`: planes per image
- `not_declared`: not declared

## decided.toml

The plot of the value that decides in each check of single images, with its limit.

- `zeros`: 3 images with a value of 0 cannot be drawn on a logarithmic axis.
- `checks.focus.axis`: Sharpness, % of the usual image
- `checks.signal.axis`: Saturated, % of the signal
- `checks.whole.axis`: Saturated, % of all pixels
- `checks.unlike.axis`: Distance from the others (usual image = 1)

## depth.toml

Z-stacks: copied slices, and objects cut by the first or last slice.

- `copies_not_known`: Whether neighbouring slices hold exactly the same pixels is not known: run preprocessing again to see it.
- `no_z_stack`: no Z-stack

## design.toml

Repeats and conditions, "Can conditions be compared?", the control, projections and the lines under the pictures.

- `not_computed`: Histograms, normalization and image quality measures are not computed for Z-stacks.
- `repeats_not_described`: 3 conditions, biological repeats not described
- `found_not_described`: 3 conditions, biological repeats not described
- `no_condition`: no condition described
- `nobody_described`: Nobody described the biological repeats, so all images of a condition count as one. Are they from separate patients, animals or cultures? Then put the images of each in a folder of its own, or describe them as repeats, and run preprocessing again.
- `only_stacks`: Histograms, normalization and image quality measures are not computed for Z-stacks. Every image of this run is a Z-stack, so nothing is shown here.
- `planes_only`: Plane images only; 3 Z-stacks not included. Histograms, normalization and image quality measures are not computed for Z-stacks.
- `channel_missing`: Channel [channel] was not imaged in [absent], so it cannot be compared between [those] and the other conditions.
- `channel_some_repeats`: Channel [channel] was imaged in only 3 of the 3 biological repeats of each condition.
- `whether_outliers`: whether images are outliers
- `where_so`: [said] So in [where].
- `more_files`: ; and 3 more, all in discovery_report.json
- `channel_not_every_repeat`: Channel [channel] was not imaged in every biological repeat of [where].
- `channel_exploration`: Comparing this channel is then an exploration: with [few], it cannot show that a difference is reproducible.
- `projection_one_plane`: every image had one slice, so none was projected
- `projection`: [method] projections along Z, each made from [used] slices before this run; the stacks themselves were not analysed
- `projection_some_one_plane`: . 3 images had one slice
- `are_projections`: The images are Z projections.
- `some_projections`: [projected] of 3 images are Z projections.
- `pair`: If the same animal, culture or day has another folder name in another condition (similar names do not show that), pair the folders on the notebook's Replicates page and save the description again.
- `first_listed`: The first 3 of 3 are listed.
- `one_image.1`: Only one image: you can describe it, not compare it
- `one_image.2`: Only one image per condition: you can describe the conditions, not compare them
- `one_repeat.1`: Only one biological repeat: you can describe it, not compare it
- `no_repeats.1`: The biological repeats are not described: all images count as one
- `no_repeats.2`: The biological repeats are not described: all images of a condition count as one
- `some_repeats`: Only one biological repeat in [names]: you can describe it, not compare it
- `name_channels.title`: Name the channels: [unnamed] say nothing about the stain
- `name_channels.found`: With names, you and your colleagues can judge each stain on this page and in every later analysis.
- `name_channels.steps.1`: Look up the stain of each channel, or whether it is transmitted light, in the order of the file.
- `name_channels.steps.2`: In the notebook, open this experiment again. On Channels (step 3) click Change the labels, type each stain in its “shown as” box and confirm the list. Then use Check and save (step 6).
- `name_channels.steps.3`: The saved labels ([labels]) stay in the tables. To have the stains there too, describe the experiment again into a new output folder.

## experiment.toml

What each section on the experiment shows: what was imaged, the files, the channels, the steps.

- `channels_differ`: The channels, or their order, differ between images (3 lists).
- `two_repeats`: Where a condition has 2 biological repeats, the report can say that they differ, not which of them stands apart: that can be told from 3 repeats on.
- `example_legend.2`: Example [kind][of]
- `example_how.2`: No quality measures are recorded for these images: the one shown is an example, the first by file name.
- `example_how.3`: The image shown is the only one of its condition.
- `fields.2`: Example image of each condition
- `no_size`: not recorded, or not a plane image
- `by_you`: you left it out
- `chunks_no_warning`: Programs usually leave out empty regions: a part that is not stored reads as one fixed value (in a mask, the background). An interrupted copy or download also loses parts: if the image was copied, compare its number of files and bytes with the original's. This is not a warning: the smaller copy of the image in the same file holds nothing there either.
- `run_notes`: What the run also noted

## figure_legend.toml

The text "For a figure legend" under each plot, as a paper gives it: a title, then full sentences. No advice, no reading of the result. The pictures have theirs in gallery.toml.

- `n_undescribed`: (n = [each] per condition; the biological repeats were not described)
- `words.5`: four
- `words.6`: five
- `words.7`: six
- `words.8`: seven
- `words.10`: nine
- `points.1`: **[title].** Each dot represents one [one][value]. Colours indicate the conditions3.[apart]
- `points.2`: **[title].** The [ones] of each group are summarised[value]: the line indicates the range, the bar the interquartile range and the short line the median. Dots represent the [ones] named by a check. Colours indicate the conditions3.[apart]
- `strips`: **Measures of the [channel] channel in each biological repeat.** Each dot represents one [one]3. [letters]. Biological repeats are displayed next to each other[order]. The black lines indicate the mean of each repeat.
- `folds`: **Differences between the biological repeats of each condition, in each channel.** The highest mean of a biological repeat was divided by the lowest; the mean of a repeat is that of its images ([values]). The ratios are displayed as numbers and as shades of blue, the strongest from 3-fold3. Ratios in bold were flagged by a check (from [limit]-fold).
- `ratio_map_most`: Only the [most] rows with the largest differences are displayed.
- `folds_blank`: Dashes indicate repeats that were not compared.
- `curves`: **Distribution of the pixel intensities of the [channel] channel.** Each line represents [one]: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions3. At most [points] intensities are drawn for each line.
- `medians`: **Intensity of the [channel] channel in each condition.** Each dot represents [one]: the [value], its images taken together3.
- `one_unit.2`: all images of one condition
- `film`: **[channel] intensity over time in [name].** The [high] (orange) and the [middle] (grey) of the whole image are plotted for each time point (n = 1 film, 3 time points).
- `n_none`: (the biological repeats were not described)
- `marks.flagged`: Red circles indicate [ones] named by any check of this channel.
- `marks.marked`: ⚠ indicates repeats that differ from the others of their condition.
- `ratio_map.repeat`: **Differences between the biological repeats of each condition in the [channel] channel.** For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition.
- `ratio_map.condition`: **Differences between the conditions within each biological repeat in the [channel] channel.** For each measure, the mean of the images of a condition was divided by the mean of the other conditions of the same biological repeat.
- `ratio_map.control`: **Differences between each condition and its control within each biological repeat in the [channel] channel.** For each measure, the mean of the images of a condition was divided by the mean of the images of its control ([other]) in the same biological repeat.
- `ratio_map.pair`: **Difference between [one] and [other] within each biological repeat in the [channel] channel.** For each measure, the mean of the images of [one] was divided by the mean of the images of [other] in the same biological repeat.

## film_checks.toml

The findings on films: dark time points, and signal that changes slowly.

- `brightness_title`: Does the intensity stay the same?
- `together`: [of] are time point [label][where]. The same time point in several films points to something done to all of them (the microscope, or adding a drug), not to one sample.
- `projections`: The images are Z projections, which hide slices lost at other time points: go through the slices of the original stacks before you use the rest of these films.
- `from_limit`: A film is named from 3-fold.
- `not_steady`: It is not one steady change, so it is a note and no warning: look at the curve.
- `others`: Not so in [names]: look at these films too.
- `varies.title`: The intensity of a film changes 3-fold or more, but not steadily
- `varies.found`: [text] It can be the biology, the light or a dye: only you can tell.
- `varies.steps.1`: Look at the curve: at which time point does it change, and was something done then?

## films.toml

The card with the pictures and graphs of the films.

- `no_graph`: No intensity over time: not recorded.
- `films_left_out`: 3 of 3 films are shown, from as many conditions and repeats as there is room for; the others are named below.
- `stacks_not_shown`: Films of Z-stacks are not shown here; their dark slices are in the section on Z-stacks.
- `not_shown`: Not shown: 3 films
- `only_stacks`: Films of Z-stacks are not shown here; their dark slices are in the section on Z-stacks.

## front.toml

Films and Z-stacks, also by the names of the files.

- `keep`: Do not leave a time point out only because it is listed: a sample changes with time.
- `the_image_is`: The image is
- `lost_slices`: slices lost in the stacks before they were projected: go through the slices of some stacks
- `slices_by_name`: By their names, 3 images look like slices of 3 Z-stacks. Each counts as an image of its own: to keep a stack together, save it as one file.
- `see_films`: Look at the intensity of each film over time, in the graphs of this section
- `open_films`: Open these films yourself: films of Z-stacks have no graph here
- `no_room`: (not shown there: [unseen]; open these films yourself)
- `one_unlike`: . One time point unlike those before and after it can be a fault; a slow change can be the sample, the dye or bleaching.
- `time_points.title`: 3 time points are unlike the other time points
- `time_points.found`: 3 of 3 images. By their names these images are time points of films. A sample changes with time (cells divide, tissue grows), so they are not listed as images that may be faulty.
- `one_file_per_time_point.title`: [which] look like time points of 3 films, not like separate images
- `one_file_per_time_point.found`: Their names differ only in a running number after t, time or frame. Each counts as an image of its own, so the numbers of images on this page are higher than the number of films or fields.
- `one_file_per_time_point.steps.1`: To keep a film together, save it as one file with a time axis, then run preprocessing again.
- `one_file_per_time_point.steps.2`: If they are different fields, nothing needs to change.
- `one_file_per_slice.title`: [which] look like slices of 3 Z-stacks
- `one_file_per_slice.found`: Their names differ only in the slice. Each counts as an image of its own, so the numbers of images on this page are higher than the number of Z-stacks.
- `one_file_per_slice.steps.1`: To keep a Z-stack together, save it as one file with a Z axis, then run preprocessing again.
- `one_file_per_slice.steps.2`: If they are different fields, nothing needs to change.

## gallery.toml

The pictures: the words over and under each, and the text for their figure legend.

- `more_left_out`: 3 more pictures were left out to keep the page small
- `not_shown`: Not shown: [reason].
- `tinted_outside`: tinted outside
- `tints.2`: Green
- `cut_at_zero`: Pixels at 0 are shown in blue.
- `columns.4`: intensity shown black
- `columns.5`: intensity shown white

## identity.toml

The words of the channel check: its warnings by code, its limits and what was not checked. The command line prints them too, so they are plain ASCII. "Well or dish": one technical repeat.

- `actions.possible_channel_swap`: Check the channel names of this well or dish (its channel order) against how its images were acquired. If they are exchanged, correct its channels in the experiment description and run again. Nothing was changed or blocked.
- `actions.channel_unlike_others`: Look at the images of this well or dish in this channel: check its channel name and how the images were exported, and whether the stain, exposure or acquisition differed from the other wells or dishes. Nothing was changed or blocked.
- `unchanged`: Nothing was changed or blocked.
- `titles.possible_channel_swap`: Channels that look exchanged with another channel of their well or dish
- `titles.channel_unlike_others`: Channels unlike the same channel elsewhere
- `single_images`: Single images in which two channels look exchanged
- `messages.possible_channel_swap`: In the well or dish [place], channels [channel] and [near] look exchanged: in [others], 12% of the images most like its [channel] are [near], and 12% of those most like its [near] are [channel].
- `messages.channel_unlike_others`: In the well or dish [place], channel [channel] does not look like [channel] in [others]: 12% of the images most like it are [channel], and 12% are [near].
- `none_checked`: no channel could be checked.
- `none_checked_listed`: no channel could be checked (see the list of what was not checked).
- `compared`: 3 channels of single wells or dishes compared with [others]:
- `all_alike`: each looks like itself there.
- `one_channel`: there is no other channel to compare it with
- `nowhere_else`: there is no image of this channel elsewhere to compare it with
- `few`: only 3 images of this channel elsewhere (at least [least] are needed)
- `negative`: its intensities are negative
- `no_signal`: every pixel has the same value, or none has one
- `no_texture`: the texture could not be measured (a very small image, or pixels without a value)

## illumination.toml

The section on uneven light and fixed shadows.

- `deepest`: The strongest shadow is [share] darker than its surroundings ([channel], [where]).
- `uneven_light_fixed_shadows`: Uneven light and fixed shadows
- `no_room`: The picture was left out to keep the page within its size limit.
- `uneven_light.2`: a fixed shadow
- `uneven`: [uneven] darker than the centre [repeats]: down to 3 times the centre ([channel]).
- `shadow`: One or more areas are always darker [repeats]: up to 3 % darker than their surroundings ([channel]).
- `title`: [capitalize]: the sample looks dimmer at some places of the image
- `figure_legend`: **Illumination profile of the [channel] channel.** The median of all [ones] is displayed for [each], after division of each image by its own median intensity. The display range is 3 to 3 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = [numbers] per profile).
- `no_picture`: 3 repeats have no picture: an earlier version did not record it. To have it, run preprocessing again with all images read: in a new output folder, or with `--mode full`.
- `corner_figure`: **Intensity of the darkest corner relative to the centre.** Each square is one channel in one biological repeat: the median of its [ones], each divided by its own median intensity. Shades of blue, darker corners; framed, darker than the limit of the check.

## image_checks.toml

The findings on signal cut off at 0, and what the checks of single images found in each image.

- `blurred_repeat`: [names] look less sharp than the other repeats in [channels]
- `z_stacks_in_3d`: Z-stacks kept in 3-D
- `zeros_columns.3`: pixels at 0
- `zeros_note`: Named from [zero_share] of the pixels. This limit is provisional. A film counts as one image.
- `zeros_no_histograms`: not looked for: there are no histograms to read it from.
- `zeros_look`: 3 images to look at.
- `zeros_decimal`: Not looked for in [those].
- `decimal`: decimal numbers
- `alike`: , likeness 3 of 1
- `noted`: Images that stand out, without a warning
- `noted_note`: With under 10 images of one repeat, and no other repeat, the usual spread is badly known. Look at these images, but they can be as good as the others.
- `zeros.title`: Weak signal may be cut off at 0 in [images] ([channels])
- `zeros.found`: Many pixels are exactly 0, and many just above it. What was weaker than that may be lost, and the background may not be measurable.
- `zeros.steps.1`: Zeros are normal when the detector counts single photons, and where a part of the image is empty, masked, stitched or turned, or a tissue core was cut out. Is one of these the case? Zeros inside the sample are weak signal that is lost.
- `zeros.steps.2`: If there is no such reason, weak signals in this channel are not reliable, and a background cannot be subtracted correctly. Bright structures can still be measured.

## image_findings.toml

The checks of single images (image_checks.py): what each finding says, and why an image was not checked.

- `about_masks.1`: outline_number_unlike_others
- `about_masks.2`: cut_outlines_unlike_others
- `turned_by`: ; turned by 3 degrees
- `channels_differ`: ; alike in [alike], not in [differ] (another stain, or an empty channel?)
- `beside.less_sharp_in_one_channel`: These images are less sharp than the others in one channel only. Few cells or bright debris often give this. Look at the channel named, at full size: is the stain blurred?
- `reasons.few_images_alone`: under 10 images of one repeat and channel, and no other repeat to learn the usual spread from, so what stands out there is no finding
- `reasons.no_standard`: more than half of the images of their condition and repeat differ from the rest, so it is not known which are the usual ones
- `reasons.few_outlines`: too few outlines to give a share
- `reasons.not_available`: the measures were not recorded
- `reasons.one_channel`: only one channel
- `reasons.no_images_elsewhere`: too few images of its channels elsewhere to compare with
- `reasons.no_content`: the run did not record what the file holds
- `reasons.images_not_read`: read in an earlier run and not again in this one, so not compared with the new images
- `reasons.other_image_size`: too small, too large or too few bright spots to compare with the images of another size
- `reasons.spots_in_place`: bright spots at the very same place as in another image, and too little else to tell one field from bright pixels of the camera
- `reasons.small_images`: images under 128 pixels wide or high
- `how.same_values`: the same number of pixels of each intensity; the pixels were not compared
- `how.turned_90`: the same pixels, turned by 90 degrees
- `how.turned_180`: the same pixels, turned by 180 degrees
- `how.turned_270`: the same pixels, turned by 270 degrees
- `how.mirrored_90`: the same pixels, mirrored and turned by 90 degrees
- `how.mirrored_180`: the same pixels, mirrored and turned by 180 degrees
- `how.mirrored_270`: the same pixels, mirrored and turned by 270 degrees
- `findings.repeat_less_sharp.title`: A biological repeat looks less sharp than the others
- `findings.repeat_less_sharp.found`: The median of its images has less than 12% of the fine detail of the other repeats of the condition, in one channel or more. Another focus, objective or cell density can give this.
- `findings.repeat_less_sharp.steps.1`: Compare an image of this repeat with one of another repeat, at full size.
- `findings.repeat_less_sharp.steps.2`: If the repeat is blurred, do not measure fine structures in it.
- `findings.outline_number_unlike_others.found`: More than 3 times the usual spread above or below the other images of the same condition and repeat. More or fewer cells give this, and so do outlines that are missing, split or joined.
- `findings.outline_number_unlike_others.steps.1`: Look at the image with its outlines: does each cell have one?
- `findings.outline_number_unlike_others.steps.2`: If outlines are missing or wrong, correct the mask and run preprocessing again. If not, keep it.

## images.toml

What each section on single images shows.

- `of_projection`: The images are projections: this holds for the projection only. A mean or a sum hides pixels that were cut off in the Z-stack.
- `both_ends`: Pixels are cut off at both ends: the contrast may have been stretched when the files were saved. Look for the original files.
- `most_saturated`: The most saturated image
- `twice_some`: [shown] of 3 pairs shown; the names of the others
- `one_channel`: Less sharp in one channel only

## imaging.toml

How each condition was imaged, and its intensity.

- `image_size`: Image size
- `pixel_size`: Pixel size
- `extents.1`: Image size
- `extents.2`: Slices
- `lengths_differ`: Films of different length: [numbers] time points
- `slices_differ`: Z-stacks of different depth: [numbers] slices
- `settings_differ`: These settings differ between conditions, which can look like an effect of the condition: [settings].
- `unmeasured`: the intensity and the background of 3 of 3 images (they are Z-stacks)
- `background_note`: Listed when every image of one condition has a higher background than every image of another, and the median at least 3 times higher. Not listed: a difference of 3 % or less of the range of intensity, or of a few grey levels. Conditions with fewer than 3 images are not compared.
- `background_found`: The darkest pixels of an image are taken as its background. Where the sample fills the image, they are sample. The medians of the conditions:
- `background_why`: Another exposure, laser or lamp power, gain or camera offset does this, and so can haze, unbound stain or a sample that fills the image. Such a difference is in every intensity you measure, and can look like an effect of the condition.
- `pictures_title`: The median of each condition
- `background_card.title`: The background of [channel] differs between conditions
- `background_card.steps.1`: Look up the exposure, the laser or lamp power, the gain and the camera settings of each condition, and the day it was imaged.
- `background_card.steps.2`: If they differ, the intensity of this channel is not comparable between these conditions. Before you compare shape or position, look whether the outlines fit equally well in each condition.
- `background_card.steps.3`: If they are the same, open an image of each condition with one display range: is it haze or unbound stain, or a sample that fills the image? A background can be subtracted only where a part of the image has no sample.
- `codes.Image size`: different_sizes
- `codes.Pixel size`: different_pixel_sizes
- `codes.Z step`: different_z_steps
- `codes.Slices`: different_plane_counts
- `codes.Time points`: different_plane_counts

## intensity.toml

The limits of the intensity checks, for the page and the command line.

- `limits`: images more than 3 times as far from the others of their repeat as the usual image, more than 3 % saturated pixels, biological repeats 3-fold apart or more

## light.toml

Uneven light and fixed shadows, for the page and for discovery_report.txt.

- `nothing`: Nothing found: no fixed shadow, and no corner more than 3 % darker than the centre, in what was assessed.
- `meaning.1`: If this is the light, what lies at a dark place looks dimmer than it is, so part of a difference in intensity is the place in the image. If it is the sample, the pattern is real.
- `meaning.2`: In a thick sample, think of tilt and depth first. Uneven lighting gives dark corners, and dirt in the light path a shadow. When only one side is dark, the light may be tilted, or the sample, which then leaves the focus or the Z-stack there. A sample with a structure of its own (fibres, tissue), one that always lies at the same place (a pattern, a spheroid, a round well), or a border added to the images can look the same.
- `one_repeat`: The images are grouped by biological repeat, so this shadow and the repeat cannot be told apart: a difference between repeats can come from the light.
- `every_repeat`: Every repeat has a shadow. Where the pictures show the same one, it changes the repeats alike; where they differ, a difference between repeats can come from the light.
- `look`: Look at the picture[where], then at a few images: is it the light or the sample? A blank image (no sample) taken with the same settings shows the light alone.
- `align`: If it is the light, not your sample: before the next acquisition, have the alignment of the lamp or laser and the field stop checked. Dark corners do not go away by cleaning; a dark spot or ring can. Four corners that are about equally dark are common on many microscopes: a flat-field correction helps, aligning may not. If only one side is dark, think of a tilted dish or of the sample first, and level it next time.
- `clean`: If the shadow is dirt, not your sample: clean the light path before the next acquisition. The same shadow in all channels is on a part they share (camera window, objective); in one channel, on its filter.
- `correct`: If it is the light, correct it before you measure intensity: use a flat-field correction for this repeat and channel, made from blank images if you have them (for example in BaSiC or CellProfiler). One made from the images themselves can also remove a pattern of the sample. If it is the sample, do not correct it. Preprocessing corrects nothing.
- `until_then`: Until you know, a difference in intensity between a dark area and the rest of the image can come from the light, also inside one repeat.
- `every`: all images (repeats not described)
- `at_least_one_corner`: At least one corner is
- `corners`: The corners are
- `towards_corner`: The image towards the [corner] corner is
- `named_corners`: The [dark] corners are
- `shadow_found`: One or more dark areas are at the same place in [every], in [entry]: up to [worst] darker than their surroundings (in [worst_channel]), and up to [area] of the image in all.
- `uneven_found`: The images are darker at some places in [entry]: the darkest corner has [span] times the intensity of the centre.
- `shadow_title`: A fixed shadow in the images
- `uneven_title`: Uneven light
- `weak`: The images differ much from each other in [named]: shadows under about [limit] are missed there, and stronger ones can be. More images make the check finer.
- `assessed`: Light (fixed shadows, uneven light): [assessed] of 3 groups assessed
- `to_do`: To do: [step]
- `report_html`: in report.html
- `repeat_images`: the images of repeat [group]
- `why.colour_images`: colour (RGB) images are not checked
- `why.z_stacks`: images kept as Z-stacks are not checked
- `why.small_images`: the images are under [min_side] pixels wide or high
- `why.images_not_read`: images were taken over from an earlier run without reading them again. To check them, run again and recompute everything (command line: --mode full)
- `why.same_scene`: every image is bright at the same place, so the light cannot be told from the sample. This happens with one position imaged many times, a reflection, or a sample always in the middle. A shadow may be there: look at a few images
- `why.no_light`: the usual image has nearly the same value everywhere, as with few labelled objects on an even background, in images already corrected or in saturated images, so a shadow would not show
- `why.mostly_zero_images`: too few images can be used: in the others at least half of the image is zero, or a pixel is not a number
- `why.zero_area`: the same part of the images is zero, as with a black border, dead columns of the camera or a background cut to zero, so the light cannot be measured there

## mask_files.toml

The mask files, in the details of the section on masks, and objects without a partner.

- `files_mask_step_refused`: Files the mask step refused are not recorded anywhere: run the mask step again to see its refusals on this page.
- `problem_files`: Mask files with a problem
- `some_images_no_file`: Some images have no file of a declared mask: a later analysis that needs that mask cannot use those images.
- `cross_border_counted_none`: ; [child] that cross the border of [parent], counted in none: 3
- `none_declared`: The experiment description declares no mask.
- `over_time`: In a film, the objects of every time point are added up: an object seen at 10 time points counts 10 times.
- `circle.found`: This cannot be: an object cannot hold the one that holds it.
- `circle.steps.1`: Open a mask of each kind: is it in the folder with its own name?
- `circle.steps.2`: Put each file in the right folder, then run preprocessing and the mask step again.
- `one_number.title`: All outlines of [names] have the same number
- `one_number.found`: Each image has several separate outlines, which count as one object.
- `one_number.steps.1`: If each outline is an object, give each its own number.
- `one_number.steps.2`: If they mark an area, describe the experiment again and say that it is an area.

## mask_text.toml

What the masks look like and how they relate: the tables of the page and of the notebook, and the command line's text. Everything here is suggested from the masks' pixels.

- `kinds.grouped`: each label in several pieces (for example organelles grouped by cell)
- `kinds.empty`: no objects
- `relations.grouped_by`: grouped by the labels of
- `relations.same_objects`: the same objects as
- `through`: (through another mask)
- `not_described`: not described yet
- `no_parent`: [child] in [parent]: 3 of 3 [child] labels overlap two or more [parent] labels equally; no parent was assigned
- `cycle`: Warning (mask_hierarchy_cycle): [names] each lie inside one another ([links]), which cannot be: check that the right files are in each mask folder. They are shown together below.
- `others_default`: [changed]; the others the defaults.

## masks.toml

The section on the masks, and the findings on masks to correct.

- `doubt_another_mask_image`: look: another mask of this image does not match it
- `astray_doubt`: Look also at [sorted] [where]: they do not clearly match their channel either.
- `uncut`: [uncut]: no outline touches the image border in any image with a checked mask. Objects at the border may have been removed before this run.
- `shown_made_from`: Shown on [channel], the channel this mask was made from (as described); [how].
- `shown_first`: Shown on [channel], the first channel: no channel could be compared; [how].
- `not_shown`: No picture of [lacking]: none of the masks can be shown there.
- `conditions_left_out`: Pictures of 3 of [masked] conditions with masks are shown.
- `look_cores`: In [cores], look for dirt with a number, two cores with one number, and one core with two numbers.
- `compared`: 3 of 3 images were compared with their outlines
- `compared_all`: ; the mask step compares them all.
- `empty.title`: No outline in any image: [empty]
- `empty.found`: The mask files can be read, but every pixel in them is 0 (background).
- `empty.steps.1`: Open one of the mask files: does it hold outlines?
- `empty.steps.2`: If the segmentation or the export failed, make the masks again, then run preprocessing and the mask step again.
- `crowded.title`: Outlines cover almost the whole of 3 images
- `crowded.found`: No channel is clearly brighter or dimmer inside the outlines than outside. With so little of the image outside, this says nothing about the mask.
- `crowded.steps.1`: Look at the image with its outlines: do they follow the cells?
- `mask_refused.title`: 3 mask files refused
- `mask_refused.steps.1`: Read the reason below and correct the mask files.
- `mask_refused.steps.2`: Run the mask step again.
- `mask_to_check_again.title`: 3 mask files to check again
- `mask_to_check_again.steps.1`: Run the mask step again: the files are the ones this run recorded.
- `mask_changed.title`: 3 mask files no longer as recorded
- `mask_changed.steps.1`: If the change is right, run preprocessing again, then the mask step.
- `mask_changed.steps.2`: If it is not, put the earlier files back.

## measures.toml

The image measures (image_qc.csv), in the details of two sections.

- `blank`: Blank values, with the recorded reasons: [each].
- `no_measure`: No measure of single images was recorded: Z-stacks kept in 3-D have none.

## more.toml

What no check can tell, and the files, versions and settings of the run.

- `where`: The results are beside this page: [files].
- `run_version`: The run was made with morphobricks-preprocessing [version].
- `page_version`: This page was made with morphobricks-preprocessing [version], by [by].
- `snapshot`: This page describes one run. It is not recorded in the manifest, and the folder may have changed since.
- `written_runs_time`: Written at (the run's time)
- `run_manifest_sha_256`: Run manifest SHA-256
- `records_used`: Fingerprints (SHA-256) of the files this page was made from
- `versions_recorded`: Versions of the run
- `images_recorded`: How the images are stored
- `file_columns.2`: what it holds
- `bin_count`: bin count
- `memory_limit_bytes`: memory limit (bytes)
- `verify_content`: verify content
- `settings_recorded`: Settings recorded
- `output_files`: Output files
- `holds.plane_histograms_parquet`: One row per image plane, with a histogram of each channel and the plane's labels.
- `holds.run_manifest_json`: What was read and with which settings: images and checksums, axes, image type, pixel sizes, check limits, versions.
- `holds.morphobricks_toml`: The published experiment description.
- `holds.mask_representation_json`: Every mask file, with what it holds and its image.
- `holds.mask_relationships_json`: The number of objects of each mask, and which mask lies inside which.
- `holds.experiment_design_csv`: The design derived from the description, for people to read.
- `holds.image_qc_csv`: Image quality measures, one row per plane and channel.
- `holds.discovery_report_json`: Every check and message of the last run, for programs.
- `holds.discovery_report_txt`: Every check and message of the last run, for people to read.
- `holds.report_findings_json`: Every finding of the report page as data, for later tools: what to solve before conditions are compared, the others, and what was not checked.
- `holds.report_html`: The report page: what the run recorded and checked, for people to read in a browser.
- `holds.run_execution_json`: How the images were read (images at once, memory cap), and the limits of the report page.
- `holds.folder_order_toml`: The order of your folders, when you stated it.
- `holds.calibration_csv`: Your calibration statements.
- `holds.ignored_masks_toml`: The mask types you chose to skip.

## moves.toml

Films that move, and time points that are there twice.

- `unmade`: the movement in 3 of 3 films (the time points look too different from each other, the image is smaller than 128 pixels, or this run did not read the whole film again)
- `film_moves.title`: The picture moves in 3 of 3 films
- `film_moves.found`: The whole picture lies elsewhere than at the first time point. The stage or the sample may have drifted. Cells that all go one way, or a sample that grows, look the same here.
- `film_moves.steps.1`: Play the film: does everything move together, also what should stay still?
- `film_moves.steps.2`: If it drifts, align the film before you measure speed or follow objects.
- `film_moves.steps.3`: Look whether objects leave the image at one side.
- `film_moves.columns.3`: largest distance
- `film_moves.note`: Distance from the first time point in % of the side of the image, in the channel that moves least; of a Z-stack, the sum of its slices. Named from 3 %. This limit is provisional: a sample that changes its shape can come close to it without a drift. Movement up and down is not measured.
- `time_point_twice.title`: 3 time points repeat an earlier one, in 3 films
- `time_point_twice.found`: They hold exactly the same values as an earlier time point. Two images differ at least by the noise of the camera, so one is a copy of the other: the film was joined or saved wrongly, or a missing time point was filled in.
- `time_point_twice.steps.1`: Open the film at these time points and look in the original file whether they differ.
- `time_point_twice.steps.2`: If they are copies, leave them out: nothing moves there, so speeds are too low.
- `time_point_twice.note`: All channels, and all slices of a Z-stack, are the same. Empty time points are not counted.

## objects.toml

The number of outlines per image, and images with few of them.

- `not_yet`: the outlines are not counted yet: run the mask step
- `other_masks`: the mask step read masks that are not the ones the run recorded: run preprocessing again, then the mask step
- `more_conditions`: and [left] more conditions
- `expected_more`: (if you expected more, check that each object has its own label)
- `without_checked_mask`: . 3 images without a checked mask not counted
- `not_counted`: [name]: outlines not counted, [why]
- `few_border_share`: (it cuts [cut_share] of them, median of the images)
- `few_cut`: [name]: in 3 of these images, the border cuts so many outlines that fewer than [limit] are whole[also]. There the border is the likely cause, not missed [name].
- `few_sizes`: The images differ in size, and a smaller image can hold fewer [names].
- `few_border`: Where the image border cuts most outlines, larger or stitched images would show more whole ones. A cut outline still gives intensity; its size and shape are those of a part only.
- `how_counted_times`: In a film, each time point is counted; the median is used.

## order.toml

Intensity in the order the images were taken.

- `aria`: Brightest pixels of each image in the order of imaging
- `how`: Each point is one image, the first taken at the left. A cloud that climbs or falls follows the order.
- `order_legend`: **Intensity of the [channel] channel of [repeat] in the order of imaging.** The 99.8th percentile of the pixel intensities is plotted for each image, from the first to the last acquired (n = [each]).
- `card.title`: The intensity follows the order of imaging: [channels], in [repeats]
- `card.found`: The images taken last have a higher or lower intensity than those taken first. The lamp or laser may have changed, the stain may fade, or the sample dried. If the conditions were imaged one after the other, it can also be the difference between them: the two cannot be told apart.
- `card.steps.1`: Look which conditions were imaged first and last: a difference between them can come from the order alone.
- `card.steps.2`: Compare the controls taken early with those taken late: they should be alike.
- `card.steps.3`: Next time, image the conditions in a mixed order, and let the lamp or laser warm up.
- `card.columns.4`: first fifth
- `card.columns.5`: last fifth
- `card.columns.6`: the last are
- `card.note`: The median of the brightest pixels in the first and in the last fifth of the images. Named from 3-fold with a rank correlation of 3 or more, in repeats of [fewest] images or more. These limits are provisional. The time is the one in the file; a program that saved the file again may have changed it.

## outline_checks.toml

Why the outlines of a mask are not counted, for the report and for the messages during acquisition.

- `depth`: the masks have depth slices
- `binary`: a binary mask has no separate objects
- `grouped`: its labels say which object each part belongs to
- `no_mask_read`: no mask of it was read

## outlined.toml

What the sections on the objects and on the tissue show.

- `few`: few or no whole outlines
- `pictures_middle`: The middle of each image is shown, enlarged.
- `number`: An unusual number of outlines
- `tissue_range.2`: Tissue covers [low] of the image.
- `never_checked`: Missing outlines cannot be checked in any condition for [never].
- `usual_many`: Median number of outlines of [name] per image of a condition: [low] to [high]
- `number_plot.named`: Red circles: images whose number of outlines is unlike the others. Point at one to see it.
- `ratio_plot.axis`: bright area / outlined area, [mask] on [channel]
- `ratio_plot.no_limit`: No limit is drawn: in no condition do the outlines cover the stain, so none can be compared with it.

## outlines.toml

Objects without an outline, outlines without a partner, time points without one.

- `could_checked`: that could be checked
- `everywhere`: In [where], the bright area is much larger (at least 3 times) than the outlines of [mask]. This can be normal (a stain larger than the outline), or objects are missed everywhere: a few images show which.
- `not_checked_why`: missing outlines were not looked for in [where]: fewer than [least] images can be used there.
- `missed_title_more`: , and many [masks] in [where]
- `missed_too`: Where [masks] have no outline, [others] may have none either, also without a warning: they belong to the same objects.
- `not_in_table`: Not in the table, as their outlines cover the stain in no condition:
- `not_compared`: not compared ([c])
- `no_warning_not_checked`: no warning; [unknown] not checked
- `alone_legend`: Outlines without a partner
- `alone_first`: The image with the largest share
- `alone_images`: The images with the largest share
- `alone_note`: Shown from 3 % of the outlines of a condition.
- `empty_times_listed`: [name], [path]: time points [t]
- `can_used`: [mask] ([condition] can be used)
- `short_not_checked`: missing outlines not checked: [named]
- `alone.title`: 3 of 3 [outer] have no [inner] inside ([share])
- `alone.found`: By condition: [each]. Such outlines can be small pieces left by the segmentation, or objects whose [inner] outline was missed or crosses their border. They are counted in the [outer] per image, and measured like the others.
- `alone.steps.1`: Open the first images of the table with both masks: small pieces, or real objects? In a stitched image, look at the seams and the dark tiles first.
- `alone.steps.2`: If they are small pieces, remove them or segment again, then run preprocessing and the mask step again.
- `alone.steps.3`: If they are real, correct the [inner] masks, or keep them if nothing is wrong (for example when the other outline lies outside the slice or outside the image).
- `empty.title`: No outline at some time points: [titles]
- `empty.found`: Nothing can be counted or measured at these time points. The number of outlines per image at the top is the median over all time points, so it does not show them.
- `empty.steps.1`: Open the film with its mask at these time points: are there objects?
- `empty.steps.2`: If there are, segment again, then run preprocessing and the mask step again. Look at the outlines of the other time points too.
- `empty.steps.3`: If there are none, keep the masks.

## page.toml

The frame of the page: title, the notes on size and the failure page.

- `smaller_in_notebook`: The pictures are smaller in this copy, to keep the notebook light. The file report.html has them at full size.
- `pictures_left_out`: 3 pictures of 3 were left out to keep this page within its size limit. Each section says which.
- `figures_left_out`: Figures left out
- `details_left_out`: Details left out
- `failure_run`: It belongs to the run whose run manifest SHA-256 is [manifest_sha256].
- `failure_no_run`: No completed run could be verified.
- `failure_what_holds`: [reference] The scientific outputs are the manifest and the files it names; this page is only a reading aid. Run preprocessing or the mask step again to write the full page.
- `failure_title`: The report could not be written
- `failure_chip.1`: The full report is not available.
- `figures_left_out_why`: The figures were left out: with them the page would pass [max_page_bytes] MB. Their values are in the output files.
- `details_left_out_why`: Only the summary is shown: the sections would pass [max_page_bytes] MB. Every value is in the output files.

## pair.toml

The figure "typical beside worst" of every check of single images.

- `some_shown`: [shown] of 3 shown; the names of the others
- `titles.tissue`: Images with much less tissue than the others
- `titles.focus`: Images less sharp than the others
- `typical.condition`: One of another repeat, to compare
- `typical.other`: One of another condition, to compare
- `beside.condition`: On the left the image that differs most, on the right, for comparison, an image of the same condition from another repeat.
- `beside.other`: On the left the image that differs most, on the right, for comparison, an image of another condition.

## pictures.toml

The notes on a picture that is missing or was reduced.

- `changed`: changed since the run read it
- `changed_while_read`: changed while it was read
- `small_objects`: small objects can be missing in this reduced picture
- `too_large`: its maximum projection needs about [needed] of memory, more than the memory limit
- `over_size`: its picture is over the size limit
- `not_readable`: not readable
- `not_drawn`: not drawn

## pooled.toml

All pixels of each repeat together: the curves and the medians.

- `one_unit.2`: all images of one condition (the repeats are not described)
- `curves_left_out`: [drawn] of 3 curves drawn (the page's point limits).

## qc.toml

The section on image measures: what each measure is, and what changes it. One table for each measure of image_qc.csv, in the order of image_qc.METRICS.

- `no_entry.definition`: No description yet.
- `no_entry.limits`: Not described yet.

## repeat_map.toml

The maps of the biological repeats and of the conditions. A table with repeat, condition and control holds the words of each map: the third is that of the conditions where a control is marked. A pair is two conditions without a marked control: one row for each repeat.

- `rest`: The other rows
- `tiny`: under 0.01×
- `title.repeat`: Each biological repeat against the others of its condition
- `title.condition`: Each condition against the others of the same biological repeat
- `title.control`: Each condition against its control in the same biological repeat
- `ratio.condition`: divided by the mean of the other conditions of the repeat
- `ratio.control`: divided by the mean of the control of the repeat
- `value.repeat`: mean of its images [mean], 3× the other repeats
- `value.condition`: mean of its images [mean], 3× the other conditions of this repeat
- `value.control`: mean of its images [mean], 3× the control of this repeat ([other])
- `more.repeat`: The first [most] of 3 repeats. The others are in the table below.
- `more.condition`: The [most] rows with the largest differences, of 3. The others are in the table below.
- `more.control`: The [most] rows with the largest differences, of 3. The others are in the table below.
- `more.pair`: The [most] rows with the largest differences, of 3. The others are in the table below.
- `how.condition`: Each square is one condition in one repeat: the mean of its images divided by the mean of the other conditions of the same repeat.
- `how.control`: Each square is one condition in one repeat: the mean of its images divided by the mean of the images of its control ([other]) in the same repeat.
- `key.repeat`: compared with the other repeats: <i class="swatch q0"></i>alike
- `key.condition`: compared with the other conditions of the repeat: <i class="swatch q0"></i>alike
- `key.control`: compared with the control of the repeat ([other]): <i class="swatch q0"></i>alike
- `key.pair`: [one] ÷ [other]: <i class="swatch q0"></i>alike
- `unnamed.focus`: Below 1× is less sharp, above 1× is sharper: other structures, or noise. Only a repeat with less than 12% of the usual sharpness is named.
- `unnamed.by_image`: Not named: without the images that are already named, the difference is under the limit.

## repeats.toml

The comparison of the biological repeats.

- `too_large`: past float64 (more than 1.8e308)

## saturation.toml

Saturated pixels: the values, their table, and the finding on the limit of a camera.

- `not_z_stacks`: (not in the Z-stacks)
- `piled`: Pixels pile up at [values], the highest value of a camera with fewer bits, in 3 images ([sorted]): see the finding on it.
- `glass_not_known`: ; not known in 3 images
- `none_where`: No pixel is at the highest value in the 3 of 3 image channels where this can be told.
- `times_together`: ; its [times] time points together, one alone can have more
- `every_channel`: Every image channel measured has some.
- `cannot_tell`: In 3 it cannot be told (decimal numbers, or no pixel value).
- `more_in_table`: and [more] more, in the table below
- `camera_note_limits`: Named when the highest value of a plane is one of these, with [least_pixels] pixels or more at it and more than [pile] times the mean number at each of the [below] values below. These limits are provisional. Images kept as Z-stacks are not looked at.
- `glass_grey`: The empty glass is grey here (3 to 3 of 255), which makes pale tissue hard to tell from it: look at the edge of the tissue.
- `camera.title`: Brightness may be cut off at [named] in [images]
- `camera.found`: The highest value there is exactly [named], the highest a 10-, 12- or 14-bit camera or detector gives, and pixels pile up at it. Their true intensity is then lost, although the files could hold higher values.
- `camera.steps.1`: Look up how many bits the camera or detector had: 1,023 is 10 bits, 4,095 is 12, 16,383 is 14 (65,472, 65,520 and 65,532 where the values were multiplied to fill 16 bits).
- `camera.steps.2`: If it is its limit, comparisons of the intensity of this channel in these images are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

## sections.toml

The questions of the report page, by the key of report_page_sections.SECTIONS: the title, what the answer assumes (by check where they differ), what each check looks for (`checks`: only those that were made are named), and what the question asks beyond that (`gap`), and what section 17 says when the run holds nothing the question is about.

- `no_reason`: the run recorded no reason
- `left.main`: the main check ([why])
- `left.some`: a part of the checks ([why])
- `left.where`: the other channels ([why])
- `groups.experiment`: Experiment and imaging units
- `groups.images`: Problems with individual images
- `groups.end`: End
- `channels.checks.wells`: a channel unlike itself elsewhere
- `steps.checks.z`: a difference in Z step or number of slices
- `steps.checks.t`: a difference in time step or number of time points
- `alike.checks.focus`: a repeat less sharp than the others
- `alike.checks.order`: an intensity that follows the order of imaging
- `light.checks.shadows`: a fixed shadow
- `unlike.checks.unlike`: an image unlike the others of its repeat
- `films.checks.time`: a film with a dark time point or a steady change of intensity
- `films.checks.moves`: a picture that moves
- `films.checks.twice`: a time point that repeats an earlier one
- `stacks.checks.copies`: a slice that copies the one before
- `stacks.checks.dark`: a slice suddenly dark
- `stacks.checks.ends`: much signal in the first or last slice
- `stacks.checks.depth`: a signal that changes with depth
- `files.title`: Which files, versions and settings were used?

## shots.toml

The score written under the picture of an image a check names.

- `at_zero`: [share] of the pixels at 0, in blue
- `in_a_slice.high`: [share] of the pixels of one slice at the highest value, in blue
- `in_a_slice.zero`: [share] of the pixels of one slice at 0; a maximum projection does not show them

## size.toml

The card on the size of the images and of their pixels.

- `binned`: If some images were binned or resized, check their pixel size in the table: a binned image has larger pixels. If one is wrong, state the right one on the notebook's pixel size card or with the calibrate command, and run preprocessing again.
- `it_shows`: it shows
- `area_differs_stacks`: The area they show differs or may differ: the table “Can every slice of the Z-stacks be read?”, in the section on Z-stacks, lists each.
- `z_step_not_known`: [text] The Z step is not known.
- `title_differs`: The images do not show the same area
- `title_may_differ`: The images may not show the same area
- `title_slightly`: The images [show] slightly different areas
- `numbers_pixels`: numbers of pixels
- `title_same_area`: The images show about the same area, with different [how]
- `title_same_area_shape`: The images show about the same area, but differ in height or width
- `same_pixel_size`: the recorded size of a pixel is the same in all of them ([size])
- `about_the_same`: By these sizes, every image shows about the same area ([area] µm²).
- `step_see_table`: See in the table which images show a larger area, and in which conditions.
- `step_usually_nothing`: If the pixel sizes are right, usually nothing to do. To be exact, compare per area, not per image.
- `step_nothing`: Nothing to do for numbers per image: the areas are about the same.
- `missing_only`: Give the pixel size: the image has none
- `missing_and_differ`: , and the images differ in size
- `missing_times`: : the largest has [times] times as many pixels as the smallest
- `show_larger`: images show a larger area than others
- `others_not_known`: The area of the other images is not known.
- `others_differ`: , and the others do not show the same area
- `known_from_to`: The 3 images with a pixel size show from [low] to [high] µm².
- `known_range`: Where it is known, [pixel_sizes]. The image measures on this page (such as focus and the correlation of neighbouring pixels) are computed on pixels, so they are not directly comparable between images with different pixel sizes.
- `one_image_has`: The image has
- `pixels_range`: The images are [high] pixels high and [wide] pixels wide
- `colour_rgb`: colour (RGB)
- `separate_channels`: separate channels
- `one_channel_per_image`: one channel per image
- `pixel_type`: Pixel type
- `image_type`: Image type
- `z_projection`: Z projection
- `projection_not_known`: not known: this run did not project the images, and does not record whether that was done before
- `projection_named`: the names of 3 of 3 files say that they are projections; how they were made is not recorded
- `stored_axes`: Stored axes
- `channels`: Channels, in the order of the file
- `pixel_size_recorded.1`: Pixel size of X and Y recorded
- `calibration_file`: Calibration file

## slices.toml

The slices of the Z-stacks: suddenly dark, cut ends, signal with depth, cut-off pixels.

- `all_at`: , all at time point [t]
- `map`: Signal of each slice at each time point
- `map_how`: Each square is one slice at one time point; its blue says how much signal it has (scale above). A framed square is a slice suddenly dark. A frame that fills a column is a whole time point that is dark.
- `map_legend`: **Signal of each slice of the [channel] channel over time in [name].** Each square represents one slice at one time point. Colours indicate the difference between the 99.8th percentile and the median of the pixel intensities of the slice. Frames indicate slices that are suddenly dark (n = 3 slices). The Z-stack with the most dark slices is displayed.
- `square_dark`: [share] of its neighbours
- `dark_slice.title`: 3 slices are suddenly dark[when], in 3 of 3 Z-stacks
- `dark_slice.found`: These slices have far less signal than the same slice at the time points before and after, or, in a Z-stack without time, than the slices above and below. The light or the shutter may have failed, or the slice was not saved. It can also be real, such as cells that flash or a gap between two layers: look before you decide.
- `dark_slice.steps.1`: Open the Z-stack at these slices: are they dark or empty, while those beside them are not?
- `dark_slice.steps.2`: If they are faulty, leave these time points out of what you measure over time: volume, movement and intensity are wrong there. A maximum projection hides the fault.
- `dark_slice.steps.3`: If many Z-stacks have dark slices at the same time point, something was done to all of them then.
- `dark_slice.columns.5`: signal against its neighbours
- `dark_slice.note`: Named under 3 % of the signal of both neighbours (the lower one); the first and the last time point have only one neighbour. This limit is provisional. Not found: a slice that is dark at two time points in a row, and in a Z-stack without time two dark slices in a row, the first and the last one.
- `slice_cut_off.title`: Slices with pixels cut off at the highest value or at 0, in 3 of 3 Z-stacks
- `slice_cut_off.found`: A pixel at the highest value was brighter than the file can say; one at 0 was darker. Both hold no measurement.
- `slice_cut_off.steps.1`: Do not compare intensity in these slices.
- `slice_cut_off.steps.2`: If many pixels are at 0, look whether a program took the background off: then the weak signal is gone too.
- `slice_cut_off.steps.3`: Next time, use less light where pixels are at the highest value, and a higher detector offset where they are at 0.
- `slice_cut_off.columns.5`: which slices
- `slice_cut_off.columns.6`: most pixels in one slice
- `slice_cut_off.note`: Named from 3 % of the pixels of a slice at the highest value, or 3 % at 0 with other dark pixels just above it. At most 125,000 pixels of each slice are counted, evenly spread.

## source.toml

Why something the page would show is missing.

- `run_note`: The run's own report is no longer in the output folder (a later folder check or a stopped run replaced it), so its warnings cannot be shown here; run preprocessing again to see them.
- `relationships_at_run`: A page written by a run cannot tell which masks mask_relationships.json was computed from, so no relationship is shown as this dataset's: run the mask step to see them.
- `this_runs_own`: this run's own, written with this page
- `no_such_mask`: no mask of the published description has this source type
- `file_changed`: the file changed, or is missing, since the run recorded it
- `check_of_earlier`: the check on record is of an earlier file or declaration
- `limits_not_recorded`: Not shown: the run manifest does not record the limits of the checks.
- `other_versions`: Not shown: the run was made with [versions], so findings computed now would not be the run's. Run preprocessing again to see them.

## steps.toml

The time between frames and the Z step of the images (frame_intervals.py, z_steps.py, step_groups.py): the tables of the report page, the lines of discovery_report.txt and the groups that a warning names.

- `single_frame`: single frame
- `stated_time_differs`: [source]; the stated step differs from the mean DeltaT, [mean]
- `single_frames`: ; 3 single-frame images
- `frames_not_regular`: [image]: frames not regular ([source])
- `image_times_differ`: [image]: the stated time step ([stated]) and the mean DeltaT ([mean]) differ by more than 12%
- `z_step_differs`: [planes]; the Z step differs from the mean distance, [mean]
- `planes_of_image`: [image]: planes [planes]
- `images_of_folder`: between the images of the experiment folder
- `frame_times.regular`: [source]; frame times (OME DeltaT) regular, [times] apart
- `frame_times.irregular`: [source]; frame times (OME DeltaT) not regular, [times] apart
- `planes_apart.even`: evenly spaced, [distances] apart
- `planes_apart.uneven`: not evenly spaced, [distances] apart
- `planes_no_unit.even`: evenly spaced, 3 to 3 times the mean distance
- `planes_no_unit.uneven`: not evenly spaced, 3 to 3 times the mean distance

## strips.toml

The images of each biological repeat, in every measure of the map.

- `aria`: [channel]: every image in each measure, by condition and biological repeat
- `chosen`: 3 of 3 conditions are drawn: those with the largest differences between their repeats in this channel. [held]
- `starts.2`: starts at 0, or below it where a value is negative
- `thinned`: 3 of 3 points are drawn, chosen evenly; the lines are of all images.
- `pooled_median`: pooled median
- `aria_medians`: [channel]: pooled median of each biological repeat, by condition
- `held.all`: All are in the data of this figure.
- `held.drawn`: To keep the page small, only these are in the data of this figure.
- `held.in_file`: The values of every image are in image_qc.csv: the median intensity (intensity_median), the brightest pixels (intensity_p99_8), the background (intensity_p1), the unevenness (tile_mean_cv), the amount of stain (foreground_fraction), the texture (correlation_4) and the values the focus is computed from.

## svg.toml

The words in and under the plots: images, films, repeats and the map.

- `fewer_2_biological_repeats`: fewer than 2 biological repeats
- `not_above_0`: not above 0
- `fewer_2_repeats_value`: fewer than 2 repeats with a value
- `value_repeat_0_below`: the value of a repeat is 0 or below
- `values_too_large`: the values are too large
- `no_ratio_value_0`: no ratio: a value is 0 or below
- `grey`: grey levels
- `over_time`: <strong>[channel] over time</strong>
- `brightness_time_point`: [channel]: intensity at each time point
- `folds_blank`: –: not compared; point at the square to see why.
- `no_repeat_value`: no repeat has a value
- `not_compared`: not compared: [why]
- `folds_aria`: How far biological repeats differ, by channel and condition
- `time_step`: (every [step])
- `films.aria`: [channel]: intensity of each film over time
- `films.legend`: **Intensity of the [channel] channel over time.** Each line represents one film: the 99.8th percentile of the pixel intensities is plotted for each time point. Orange lines indicate films named by a check; grey lines indicate the others (n = 3 films[drawn]).
- `stacks.aria`: [channel]: signal of each slice of each Z-stack
- `stacks.axis`: signal (grey levels)
- `stacks.legend`: **Signal of each slice of the [channel] channel.** Each line represents one Z-stack: the difference between the 99.8th percentile and the median of the pixel intensities is plotted for each slice, as the median of all time points. Orange lines indicate Z-stacks named by a check; grey lines indicate the others (n = 3 Z-stacks[drawn]).
- `moves.aria`: How far each film moves from its first time point
- `moves.axis`: distance from the first time point (% of the image)
- `moves.columns.3`: distance in % of the side of the image
- `moves.legend`: **Displacement of the image in each film.** Each line represents one film: the distance from the first time point is plotted for each time point, in % of the side of the image, in the channel that moves least. Orange lines indicate films named by a check; grey lines indicate the others (n = 3 films[drawn]).

## together.toml

The section on how the masks relate; the words of the relations are in mask_text.toml.

- `same`: [first] and [second]: two segmentations of the same objects
- `no_parent`: Objects with no parent

## unlike.toml

The map of the most unusual images against the ten measures they were compared by.

- `more`: The [shown] most unusual of 3 named images are shown; the CSV file has every image.
- `figure`: **Measures of the most unusual [ones].** Each row is one [one], in its most unusual channel, with its distance from the other [ones] of the same condition and biological repeat. Numbers indicate the difference of each measure from the median of the other [ones], in robust standard deviations. Blue, lower; red, higher; the shade changes at 3, 3 and 3.
- `measures.otsu_separation`: stain apart from background
- `measures.entropy`: intensity variety

## unread.toml

The card on files that could not be read.

- `others_left_out`: 3 other files left out are no image.
- `files_do_not_name`: The files do not name their axes
- `images_different_sizes`: The images have different sizes
- `time_step_differs`: The time between time points differs
- `extra_files_masks_folder`: Extra files in the masks folder were left out
- `folders_without_images_left`: Folders without images were left out
- `files_not_images_left`: Files that are not images were left out

## volume_pictures.toml

The notes on the pictures of Z-stacks.

- `gone`: The pictures of the Z-stacks were made during the run, and the page that held them is not in the output folder any more. Run preprocessing again to see them.
- `mask_changed`: it was drawn with a mask file that was refused, or changed since the run
- `too_many_masks`: Outlines left out: 3 masks, more than the [colours] outline colours.
- `failed`: The pictures could not be made: [error]
- `first_time_point`: , first time point
- `at_first_time_point`: at the first time point
- `not_shown`: not shown
- `others_read`: 3 of 3; the 3 others read as [fill]
- `not_kept`: it was not kept
- `shown_slice.nearest`: Slice [slice] of [slices], first time point, channel [channel]: the slice nearest the middle (slice [middle]) with a mask.
- `about_masks.no_mask`: No mask was given for this stack.
- `about_masks.mask_unreadable`: A mask could not be read ([detail]); outlines left out.

## volumes.toml

The section, the pictures and the findings of images kept as Z-stacks.

- `parts_title`: Stored parts of the OME-Zarr images
- `parts_columns.2`: stored parts
- `parts_note`: A part that is not stored reads as one fixed value. Writers usually leave out empty regions this way, but a part lost in a copy looks the same.
- `not_shown`: not shown
- `next_tool_checked`: Checked for [record] before any pixel was read: it takes the images of this run, Z-stacks included.
- `more_z_stacks`: 3 more Z-stacks
- `without_pictures`: 3 Z-stacks of 3 without pictures here; the reason is in the table “Can every slice of the Z-stacks be read?”, in the Details.
- `first_time_point`: , at its first time point
- `both_kinds`: This run holds both Z-stacks and plane images

## warnings.toml

The warnings of the checks, by their code: ``message`` says what was found, ``action`` what the user can do about it. The run's report, the command line, the notebook and the report page all read them from here (``validation.told``). A warning informs and guides: it never decides for the user. The codes and what triggers a warning are in Python.

- `compare_files`: compare its number of files and bytes with the original's, and copy it again if they differ.
- `read_whole`: Nothing needs to be done. To read the planes whole, which is faster, raise the memory limit to [largest] or more if this computer has enough memory.
- `correct_channels`: before the description is published, describe again with it; after that, correct the channels in the notebook, or describe into a new output folder.
- `order_from_header`: If the header is right, use its order[fix]: before the description is published, describe again with it; after that, correct the channels in the notebook, or describe into a new output folder.
- `order_unknown`: The header cannot give the right order, because it repeats a name: look it up where the images were acquired. If your list is wrong, use the right order: before the description is published, describe again with it; after that, correct the channels in the notebook, or describe into a new output folder.
- `not_an_image`: 3 excluded paths do not match any analysed image of the experiment.
- `chunks_not_stored`: The OME-Zarr image [path]: 3 of 3 parts are not stored ([share])
- `chunks_read_as`: they read as [value], and the run counts those pixels so in the histograms and in image_qc.csv.
- `unsure_glass`: Its bare glass is not clear, so pale tissue may have been counted as glass: the image shows whether this is true.
- `sizes_drift`: Where the sizes change by small steps, each image has the size of another one, so no image stands out and none is listed for that size.
- `sizes_from.2`: , from the image metadata and calibration.csv,
- `sizes_check.2`: , or the sizes stated in calibration.csv.
- `sizes_in_pixels`: 3 of these images are measured in pixels, as calibration.csv states.
- `unit_xyz`: Only pm, angstrom, nm, micrometre (um, micron), mm, cm and m are converted.
- `unit_t`: A time step is read only in nanoseconds, microseconds, milliseconds, seconds, minutes or hours.
- `unit_state`: , or state it in calibration.csv (the 'calibrate' command).
- `unit_time`: . The time step (T) cannot be stated in calibration.csv ('calibrate' fixes only the spatial axes): correct the T metadata and export the images again.
- `stained_pixels`: Measured on the stained pixels, without the bare glass.
- `both_kinds_in`: Both kinds are in the same [places].
- `unbalanced_images.message`: The number of images differs strongly between conditions and biological repeats: the median is 3 images, but [described]. Groups with more images weigh more when their pixels are pooled.
- `unbalanced_images.action`: No action needed if this is expected. Otherwise check whether images are missing, misplaced or duplicated in these folders.
- `repeat_missing_conditions.message`: 3 biological repeats are not found in every condition: [described]. They are still used, with the conditions that have them.
- `repeat_missing_conditions.action`: No action needed if a repeat was not acquired for every condition. If the same repeat has a different folder name in another condition, pair the folders on the notebook's Replicates page and save the experiment description again (Check and save).
- `folder_order_unsure.message`: The first folders ([repeats]) look like biological repeats, and the folders in them ([conditions]) like conditions. They are read now as [first] (condition) / [second] (biological repeat). With the repeat first they are read as [first] (biological repeat) / [second] (condition).
- `folder_order_unsure.action`: If [first] is a biological repeat, describe the experiment with the repeat first: --folder-order repeat_first on the command line, folder_order="repeat_first" in Python, or Order of the folders in the notebook. If it is already described, use a new output folder. If [first] is a condition, nothing needs to be done.
- `folder_order_unsure_repeat_first.message`: The first folders ([conditions]) look like conditions, and the folders in them ([repeats]) like biological repeats. They are read now as [first] (biological repeat) / [second] (condition). With the condition first they are read as [first] (condition) / [second] (biological repeat).
- `folder_order_unsure_repeat_first.action`: If [first] is a condition, describe the experiment with the condition first: --folder-order condition_first on the command line, folder_order="condition_first" in Python, or Order of the folders in the notebook. If it is already described, use a new output folder. If [first] is a biological repeat, nothing needs to be done.
- `non_tiff_file.message`: 3 files are not in a format that is read (TIFF, Aperio SVS or OME-Zarr) and will not be analysed.
- `non_tiff_file.action`: No action needed if these are not images. Convert images in other formats to TIFF or OME-Zarr to include them.
- `empty_folder.message`: 3 folders contain no images and no subfolders and will not be analysed.
- `empty_folder.action`: No action needed if this is expected. Otherwise add the missing images or remove the folders.
- `missing_zarr_chunks.message`: The OME-Zarr image [path]: 3 of [total] parts are not stored ([share]); they read as [value], and the run counts those pixels so in the histograms and in image_qc.csv. Usually these are empty regions; an interrupted copy or download gives the same, and the files do not tell which.
- `missing_zarr_chunks.action`: Nothing to do if its writer left out empty regions (most writers do). If the image was copied or downloaded, compare its number of files and bytes with the original's, and copy it again if they differ.
- `missing_zarr_chunks_with_data.message`: The OME-Zarr image [path]: 3 of [total] parts are not stored ([share]) where the smaller copy of the image in the same file holds data; they read as [value], and the run counts those pixels so in the histograms and in image_qc.csv. These parts may be lost: an interrupted copy or download gives this.
- `missing_zarr_chunks_with_data.action`: If the image was copied or downloaded, compare its number of files and bytes with the original's, and copy it again if they differ.
- `different_sizes.message`: The images have different widths or heights (height x width in pixels): [summary]. They can still be processed together.
- `different_sizes.action`: No action needed if the sizes are expected, for example images cropped differently. Otherwise check that these images were acquired with the same camera settings.
- `different_plane_counts.message`: The films or Z-stacks differ in length ([described]). Every slice and time point is still analysed, but longer ones weigh more in the values of a whole repeat.
- `different_plane_counts.action`: No action needed if this is expected, for example time series of different lengths. Otherwise check that these images were acquired with the same time points.
- `missing_frame_interval.message`: The time between frames is recorded for [known] of 3 time series but not for 3 others, so these cannot be compared with the rest.
- `missing_frame_interval.action`: If you know the time between frames, export these images again with their metadata (OME TimeIncrement or ImageJ finterval). If not, there is nothing to do: rates in time units can be compared between the images whose time is known.
- `different_frame_intervals.message`: The time between frames differs [between]: [parts] (times within 12% of each other count as the same). Anything measured per frame, such as a speed or a rate, then means something different in these images.
- `different_frame_intervals.action`: No action needed if the images were acquired at different rates on purpose. With a longer interval fast events are missed and speeds look lower, so compare films of the same interval. Otherwise check the acquisition settings or the metadata of these images.
- `axes_not_named.message`: 3 images do not name their axes in their metadata ([details]). [confirmed]
- `axes_not_named.action`: Check the roles with the preview. Before segmenting these images in other tools, consider saving named-axis copies (OME-TIFF) with the convert command, so every tool reads the same axes.
- `link_outside_folder.message`: 3 links in the [what] lead outside it (link -> resolved target). Followed: the files behind them are read, fingerprinted and recorded as any other, but they could be changed or moved through their other path; a changed file is refused when the run is opened.
- `link_outside_folder.action`: Nothing to do if the targets stay where they are. To keep the data with the run, move (do not copy) it into the [what] and remove the links.
- `hard_linked_file.message`: 3 files in the [what] have other names (hard links), perhaps outside it: the file can change through a name the run does not see. It is read and checked as any other file.
- `hard_linked_file.action`: Replace the hard link with a copy if the file may change through its other names.
- `mask_folder_in_experiment.message`: 3 folders inside the experiment are named like a masks folder and hold files named as masks of the images ([listed]). They are analysed as images, with the folder as a condition or repeat.
- `mask_folder_in_experiment.action`: If they are masks, move the folder out of the experiment folder and give it as the masks folder. If they are images, rename the folder.
- `projection_masks_3d.message`: Masks of type [types] for 3 masks have depth slices (Z). Masks are never projected (a projected label image merges different objects): the images were projected, these masks were not carried to the copies.
- `projection_masks_3d.action`: Create new 2-D masks from the projected images and give them to the run on the copies. Keep the 3-D masks with the original images: a run that pairs them with the projected copies refuses them.
- `planes_read_in_blocks.message`: The planes of 3 images are too large to read whole within the limit of [limit]: one plane would need up to [largest], so blocks are read (exactly the same pixels).
- `planes_measured_in_blocks.message`: The planes of 3 images are too large to measure whole within the limit of [limit]: one channel and its histogram would need up to [largest], so blocks are read (exactly the same histograms). Reading all channels without a histogram needs another amount.
- `masks_on_projected_images.message`: 3 masks are paired with images that are [method] projections of Z-stacks. Masks are never projected: they are used as they are, and nothing says they were drawn on the [method] projection. A label image has no meaningful maximum, mean or sum, so a mask made on the stack would not describe these images.
- `masks_on_projected_images.action`: Check that the masks were made on, or for, the [method] projections. The run records this warning and the method in the manifest.
- `RUN_FOLDER_VERSION.message`: This output folder holds a run of another version of the program ([manifest], version [found]; this one reads [reads]). Its axes, excluded images, masks folder and settings are not used: an image it left out is analysed unless you exclude it again.
- `mask_status_not_recorded.message`: The masks were read from [folder], not from the masks folder the run in this output folder recorded, so their checks are not recorded as the run's: [status_file] and any earlier mask_relationships.json are left as they were, no mask_relationships.json is written for these masks, and the report shows no relationships for them.
- `mask_status_not_recorded.action`: To check the run's masks, run the mask step on the masks folder the run recorded; to use these masks, run preprocessing with this masks folder, then the mask step.
- `mask_over_read_limit.message`: Some masks keep all their depth slices or time points together, so opening one of them needs more than [limit] of memory. This step could read them with the higher memory limit you gave, but the next steps will refuse them, whatever the limit.
- `mask_over_read_limit.action`: [fixes]. Then run preprocessing and this step again.
- `mask_in_inspection_folder.message`: 3 TIFF files in the folder of tissue-mask's pictures are not one of its pictures and will not be used: nothing in that folder is read as a mask.
- `mask_in_inspection_folder.action`: Move the masks to their mask type's folders: <type>/<condition>/.../<image>.tif.
- `mask_outside_type_folder.message`: 3 files in the masks folder are not masks and will not be used.
- `mask_outside_type_folder.action`: Keep only masks there: Nuclei/<condition>/.../<image>.tif, or <condition>/.../<image>_Nuclei.tif.
- `mask_without_image.message`: 3 files in the masks folder match no image of the experiment (same folders and image name) and will not be used.
- `mask_without_image.action`: Check the folder names and file names against the experiment.
- `mask_without_image_stores.message`: 3 OME-Zarr masks in the masks folder will not be used: OME-Zarr masks are not read from the masks folder.
- `mask_without_image_stores.action`: Save these masks as TIFF files, or as label images inside the OME-Zarr images.
- `mask_missing.message`: 3 images have no [mask_type] mask; their [mask_type] objects cannot be measured.
- `mask_missing.action`: Add the [mask_type] masks of these images, or exclude the images.
- `default_cap_read_serially.message`: 3 images need more working memory to read than the default memory cap allows: up to [largest], with [reserve] of the [cap] cap (half the memory available when the run started) kept for the run itself. The run read one image at a time instead of stopping; the outputs are the same with any number of images read at once. It is recorded in run_execution.json.
- `default_cap_read_serially.action`: Nothing to do. To read several at once, give a larger memory cap (max_ram, --max-ram) if this computer has the memory; a cap you give stops the run instead.
- `channel_name_not_in_header.message`: [channels] are not among the channel names in the image headers ([listed]).
- `channel_name_not_in_header.action`: If it is a typing error, use the right name: before the description is published, describe again with it; after that, correct the channels in the notebook, or describe into a new output folder. If it is your own name for the channel, nothing needs to be done.
- `channel_order_differs_from_header.message`: The channels may be swapped. Your channel list is [channels], but the headers of 3 images name [how]: [listed]. Your list is used, so if it is in the wrong order, the values of each of these channels are another channel's.
- `channel_order_differs_from_header.action`: [order] If your list is right, nothing needs to be done.
- `chunks_too_large_for_windows.message`: 3 OME-Zarr images cannot be read in parts within the memory limit of [limit]: they are stored in pieces so large that reading one pixel needs up to [largest]. Preprocessing reads them, but a later step that reads images in parts will refuse them.
- `non_finite_pixels.message`: 3 images contain 3 pixels that are not numbers or infinite (NaN, ±infinity). They are left out of the histograms and counted separately.
- `non_finite_pixels.action`: No action needed if these values mark missing data.
- `no_finite_pixels.message`: 3 planes have no finite pixel values in at least one channel. These channels are kept in the table with zero counts and left out of group statistics.
- `no_finite_pixels.action`: No action needed if these planes are expected to be empty.
- `excluded_images.message`: 3 images are excluded as requested and will not be analysed. Their rows from earlier runs are removed.
- `excluded_images.action`: Remove them from the exclusion list to analyse them again.
- `excluded_path_not_found.action`: Check the spelling of the paths; they are relative to the experiment folder.
- `excluded_folder.action`: Give the path of each image to leave out, relative to the experiment folder: only single images can be excluded, and a folder excludes nothing.
- `calibration_axis_absent.message`: calibration.csv states a [axes] size for 3 images that have no such axis: [listed]. No size is recorded for an axis an image does not have.
- `calibration_axis_absent.action`: No action needed if the statement is meant for other images (for example a statement for the whole experiment). Otherwise give it a narrower target, or remove it.
- `calibration_differs_from_header.message`: calibration.csv states pixel sizes that differ from the image metadata of 3 images: [listed]. The stated sizes are used.
- `calibration_differs_from_header.action`: No action needed if the image metadata are wrong. Otherwise correct or remove the statements in calibration.csv.
- `invalid_physical_calibration.message`: 3 images give a calibration in their metadata that cannot be used ([details]). The sizes it gives are not used: these images are uncalibrated on those axes, and no size is substituted.
- `invalid_physical_calibration.action`: Correct the calibration in these images' metadata (for OME-Zarr images, the coordinateTransformations), or state their pixel sizes in calibration.csv (the 'calibrate' command).
- `partial_pixel_size.message`: 3 images have a pixel size along only one of X and Y ([listed]). Lengths cannot be measured in such an image until both sizes are given: nothing is guessed.
- `partial_pixel_size.action`: State both sizes in calibration.csv (the 'calibrate' command), or state both as pixels to measure in pixels.
- `non_square_pixels.message`: 3 images have pixels that are not square: the Y and X sizes differ by more than 0.1 % of the larger ([listed]). Lengths (perimeter, longest diameter) cannot be measured in such an image; nothing is approximated.
- `non_square_pixels.action`: If the pixels are square, state both sizes, equal, in calibration.csv (the 'calibrate' command). No action needed if no lengths are measured.
- `near_square_pixels.message`: 3 images have Y and X sizes that differ by 0.1 % or less ([listed]). They are square (0.1 % of the larger size): lengths are measured with both exact sizes, never with their mean.
- `near_square_pixels.action`: No action needed.
- `different_pixel_sizes.message`: The physical pixel sizes[where] differ ([described]; sizes within 12% of each other count as the same). Objects then look larger or smaller in some images than in others.[drift]
- `different_pixel_sizes.action`: No action needed if the images were acquired with different objectives on purpose. Otherwise check the microscope settings or the metadata of these images[stated].
- `unsupported_pixel_size_unit.message`: 3 images give a pixel size, z-step or time step in a unit that is not supported, or without a unit: [details]. [supported]These sizes are not converted: the images are treated as uncalibrated on those axes.
- `unsupported_pixel_size_unit.action`: No action needed if the physical size does not matter. Otherwise export these images again with the pixel size in a supported unit[other]
- `W_AXIS_UNCALIBRATED.message`: 3 images have no pixel size in a length unit such as micrometres along [axes] ([each]). Intensities are not affected, but lengths and areas in these images can only be given in pixels.
- `W_AXIS_UNCALIBRATED.action`: If you know the size, state it on the notebook's pixel size card, with the calibrate command or in calibration.csv, then run preprocessing again. If pixels are enough, there is nothing to do.
- `W_MIXED_PLANES_AND_VOLUMES.message`: The run holds both 3 volumes (Z-stacks) and 3 plane images.[where] Volumes have no histograms or QC metrics. Tools that need one kind per run, such as MorphoFeature, refuse this run as it stands.
- `W_MIXED_PLANES_AND_VOLUMES.action`: Split it into two experiments, or project the stacks (convert --project). If your next tool takes both kinds, there is nothing to do.
- `conversion_source_changed.message`: 3 source images changed or went missing in [source] after these named-axis copies were made. The copies hold the images as they were converted.
- `conversion_source_changed.action`: If the originals were corrected or replaced, convert them again into a new folder and run preprocessing on that one.
- `svs_baseline_only.message`: Only the full-resolution baseline image of 3 Aperio SVS slides is analysed: the reduced resolution levels and the associated images ([names]) are not read.
- `svs_baseline_only.action`: No action needed if the baseline is the image to analyse.
- `saturated_signal.message`: Image [image], channel [channel]: 3 % of its signal is at the highest value the files can hold, above the limit of 3 %. The signal is the pixels above the image's own threshold, 3 % of the image; of all its pixels, 3 % are saturated.
- `saturated_signal.action`: Saturated pixels have lost their true intensity, so this stain is brighter in this image than the values say: keep that in mind when you compare it with others. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge. Next time, a lower exposure or laser power avoids it.
- `image_unlike_others.message`: Image [image]: 3 times as far from the other images of condition '[condition]', biological repeat '[repeat]' as the usual image is from its own, above the limit of 3. It differs most in channel [channel].
- `image_unlike_others.action`: Open the image: focus, exposure, an empty field or debris can be the reason, or the sample itself.
- `tissue_mostly_lost.message`: Image [image]: tissue covers 3 % of it, less than [part] the 3 % in the middle one of the other 3 images of condition '[condition]', biological repeat '[repeat]'.[unsure]
- `tissue_mostly_lost.action`: Open the image: was the tissue torn off, folded or out of the field? If so, you can leave the image out, or say that only what is left was measured. If the sample is small, or this field has little tissue, it is as good as the others.
- `nearly_all_tissue.message`: Image [image]: 3 % of it is taken as tissue. That is right only if it shows almost no empty glass. A white border, strong glare or uneven light can make the glass count as tissue.
- `nearly_all_tissue.action`: Open the image: is it tissue nearly everywhere? If not, look at its tissue mask before you use it.
- `no_glass_found.message`: Image [image]: no clear area of empty glass was found, so its palest tissue may be left out as if it were glass.
- `no_glass_found.action`: Look at the tissue mask of this image: is pale tissue missing? Next time, image an area that includes some empty glass.
- `glass_not_sure.message`: Image [image]: much of it is pure white, and a darker, even area was taken as the empty glass. That is right if the white is filling or a border. If the white is the glass, pale tissue is missing.
- `glass_not_sure.action`: Look at the tissue mask of this image: is pale tissue missing? If so, draw the mask yourself or use your own.
- `partial_channel_coverage.message`: Some biological repeats have a channel in only some of their wells or dishes (partial presence). Their images are measured as acquired: the missing channel is blank in the histogram table, never zero.
- `partial_channel_coverage.action`: No action needed for this run. A later step that needs a value of the whole repeat asks whether to use only the wells or dishes that have the channel; that choice is recorded.
- `channel_missing_from_repeats.message`: Some channels were not imaged in every biological repeat. The images are measured as acquired: the missing channel is blank in the histogram table, never zero.
- `channel_missing_from_repeats.action`: Check that the channels of each folder are declared correctly. If they are, no action is needed for this run: a result about such a channel rests only on the biological repeats that have it.
- `W_UNUSED_CHANNEL.message`: The label [key] is declared, but no folder's channels use it.
- `W_REPEAT_MISSING_CONDITIONS.message`: Biological repeat [key] has no folder of [value].
- `W_REFERENCE_UNPAIRED.message`: [key] and [value], the condition it is compared against, have no biological repeat in common.
- `bank_outlines_not_copied.message`: 3 masks were not copied into the image bank: [reason] They are read from the masks folder.
- `bank_outlines_not_copied.action`: Nothing is lost: the run uses these masks. To have all in one place, correct this and run again.
- `bank_outlines_replaced.message`: 3 mask files changed, so their copies in the image bank were replaced.
- `bank_outlines_replaced.action`: Earlier runs on this image bank must be run again before they can be opened.
- `outlines_only_in_bank.message`: 3 masks of the image bank have no file in the masks folder [folder]. They are used from the image bank.
- `outlines_only_in_bank.action`: Nothing to do if this is right. If not, check the masks folder. To leave a type of mask out, use declare-masks --ignore.
