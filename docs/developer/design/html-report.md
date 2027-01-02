# Preprocessing report as one HTML page, design, 12 December 2026

Status: **approved with corrections** (owner review of 12 December 2026, "HTML report: design
review and implementation instructions"); this version records those corrections and is the
design implemented for issue
[#573](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/573). Line
references were checked at `3e64562f`. Visual reference: MorphoCoverage
`8019a9ca3560b205012bf63bd69a80ba2e32f32d`.

## 1. Goal

Every route (notebook, Python, command line) writes the same self-contained `report.html` into the
output folder. The page answers one question: **what was recorded about my dataset, what was
checked, and what should I inspect before analysis?** It is a reading aid. It adds no check,
changes no value, decides nothing and is not a scientific record: the manifest and the files it
names are.

The page is a **snapshot of one recorded generation**. It names, under "Which files and versions were used?", the
manifest SHA-256 it describes.
Opened in a browser it cannot know whether the folder changed since; `RunInputs.open` remains the
only check that a dataset is current.

## 2. Decisions

| Decision | Choice |
|---|---|
| Paths | Relative only: images and masks relative to their folder; the experiment, masks and output folders by name. No absolute path anywhere in the page, its attributes, embedded data or error messages. The page is not described as anonymised: names, labels and images can identify people or places. |
| Look | MorphoCoverage's, from copied generic components (section 8). No dependency on MorphoCoverage. |
| Plots | Plotly, from the plotly.js 4.1.1 Cartesian bundle MorphoCoverage vendors, copied byte for byte with its licence and version note (`report_assets/`, SHA-256 checked by a test). No Python Plotly package, no network. Python builds deterministic plot specifications from the recorded data (every statistic computed in Python); the page's script only draws and handles interaction, following MorphoCoverage's conventions, colours and controls (owner, 12 December 2026, superseding "SVG"). |
| Masks | One page. The mask step refreshes it through the same renderer, under the output lock. |
| Pictures | Fixed limits (section 7), not a setting. With mask outlines since 15 December 2026 (section 3b). |
| QC metrics | Descriptive only, through a presentation registry (section 6). No new QC check. |
| Manifest | The page is not recorded in the manifest: it is a derived presentation that the mask step may rewrite, and it names the manifest itself. It records the manifest and the other records it used. |
| Rebuild API | None in this version. |

## 3. Reading order and statuses

Since 31 December 2026 the page asks 19 questions, in this order (owner decision; it replaces the
first card, "What was checked?", one card for each finding and "All the details").
`report_page_sections.SECTIONS` is the one table of them: what draws each, which findings are its
warnings and which only notes. The order, the side menu, "What should I look at first?" and "What was
not checked?" are made from it, so nothing is listed twice.

| # | Section (`key`) | On the page | Figure |
|---|---|---|---|
| 1 | What did I image? (`imaged`) | Conditions, repeats, images, channels, films and stacks | Images of each condition and repeat; one image in each channel |
| 2 | What should I look at first? (`first`) | The warnings, the serious first, at most 8, each with a link, where it is and in how many images (`report_page_scope`); what was not assessed, and why | none |
| 3 | Were all my images read, with the right size? (`read`) | Size in pixels and pixel size | none |
| 4 | Are the channels tagged correctly? (`channels`) | What the check of wells or dishes, and that of single images, found | The channel in doubt beside a typical one, else one image in each channel |
| 5 | Are the Z step and time step the same in all imaging units? (`steps`) | The steps | With a warning: the step of each well or dish |
| 6 | Are the repeats of each condition alike? (`alike`) | The repeats that differ | Each repeat divided by the mean of the others of its condition, in seven measures (`report_page_repeat_map`); in the details every image in each of them (`report_page_strips`) |
| 7 | Do the conditions differ within a repeat? (`conditions`) | Settings that differ, linked to the section of their warning (`Section.rests_on`) | Each condition divided by the mean of the others of the same repeat, or by its control there: shown, never judged (mark **To know**) |
| 8 | Is the light even across the image? (`light`) | | The average image with the darkest corner |
| 9 | Is every image in focus? (`focus`) | | The least sharp image beside a typical one, also without a warning |
| 10 | Is the signal too bright or cut off? (`bright`) | | With a warning: the image cut off most, its cut pixels in orange |
| 11 | Which images are unlike the others? (`unlike`) | | With a warning: the images beside a typical one |
| 12 | Is any image there twice? (`twice`) | | With a warning: up to 5 pairs, side by side |
| 13 | Are my films good from start to end? (`films`) | | With a warning: the brightness over time and three time points |
| 14 | Are my Z-stacks complete? (`stacks`) | | none |
| 15 | Do the masks belong to these images? (`masks`) | | The outlines on an image of each condition |
| 16 | Are my objects outlined and whole? (`objects`) | | The outlines of each image, those named by a check in red |
| 17 | Was the tissue found well? (`tissue`) | | The image with the least tissue beside a typical one |
| 18 | What was not checked? (`unchecked`) | Each question not looked at in every image, and why; what no check looks for | none |
| 6 | Are my repeats and conditions imaged alike? (`alike`) | Settings and background that differ | Each repeat against the others of its condition, in seven measures (`report_page_repeat_map`) |
| 7 | Is the light even across the image? (`light`) | | The average image with the darkest corner |
| 8 | Is every image in focus? (`focus`) | | The least sharp image beside a typical one, also without a warning |
| 9 | Is the signal too bright or cut off? (`bright`) | | With a warning: the image cut off most, its cut pixels in orange |
| 10 | Which images are unlike the others? (`unlike`) | | With a warning: the images beside a typical one |
| 11 | Is any image there twice? (`twice`) | | With a warning: up to 5 pairs, side by side |
| 12 | Are my films good from start to end? (`films`) | | With a warning: the brightness over time and three time points |
| 13 | Are my Z-stacks complete? (`stacks`) | | none |
| 14 | Do the masks belong to these images? (`masks`) | | One tab for each mask: its outlines on an image of each condition |
| 15 | Does every object have an outline? (`objects`) | The value that decides and its limit; outlines in the middle image | One tab for each mask: with a finding, the image named beside the one it is compared with (`report_page_outline_pairs`); bright area / outlined area of each image, with its limit; the number of outlines of each image |
| 16 | How do the masks fit together? (`together`) | Relationships, objects without a partner, hierarchy, objects with no parent | The hierarchy; with a finding, the image with most objects without a partner |
| 17 | Was the tissue found well? (`tissue`) | | The image with the least tissue beside a typical one |
| 18 | What was not checked? (`unchecked`) | What no check looks for or can tell; the questions without a section | none |
| 19 | Which files, versions and settings were used? (`files`) | | none |

`report_page_card.section_html` draws every section the same way: the question with its mark, the
answer as a list (`report_kit.answer_html`: one fact for each line, what was not assessed in the last),
at most one figure with its folded legend, what to do (only with a warning, at most 3 lines),
what the answer assumes (always visible), then the details. A run that holds nothing a question is about
(films, stacks, masks, tissue) has no such section; section 18 says so.

**One mark for each section** (`image_checks_model.mark_of`): **Please check** with a warning; else
**Nothing found** only when every image was looked at and nothing was found; else **Partly checked**
or **Not checked**, with the reason. `report_page_coverage` counts what was looked at; of several checks
of one question, what all of them looked at. A note changes no mark. Sections 2, 18 and 19 have none.

**Images a check names** are drawn by one function (`report_page_pair.pair_figure`): the first beside a
typical one of its repeat, then up to 10 others. The pictures of one channel share the grey range of
a typical one. Under a small picture stand the file and what stands out; enlarged, all of it.

### 3a. What the page says first (report audit of 15 December 2026, step 1)

A microscopist's and a biologist's reading of ten real reports found the numbers right and some
sentences wrong or missing. `report_page_design` words, from recorded facts only:

| Topic | Rule |
|---|---|
| Biological repeats | The declared repeat groups (as `discovery_report.repeats_text`, issue #456), never condition × repeat folder. Without declared groups: "not described". Technical repeats too, as `experiment_design.csv`. When every image is in the one repeat called `single` and a condition has two images or more, nobody counted: the page asks "Are they from separate patients, animals or cultures?" and gives no number of repeats. |
| Can conditions be compared? | Not answered since 31 December 2026. Section 1 gives the number of repeats, section 6 how far they differ, and section 2 says how many findings can look like a difference between conditions (`Action.compare`). Section 7 shows how the conditions differ within each repeat; no test is made. |
| Missing pixel size | *Please check*, with what it prevents and how to state it. |
| Notes | `NOTE_CODES` (hard links, near-square pixels, planes read in blocks, SVS baseline only) are listed as notes and do not count as warnings. The run's own report is unchanged. An error is never a note. |
| Masks | *Fit not checked*, never green: the representation is checked, not whether the mask fits its image. *Please check* beside it when the outlines of an image may not match. |
| Objects without a partner | "Cells with no Nuclei inside: 660 of 1,632 (40 %)", from the relationships' own counts, with the nuclei that cross the border of a cell and so count in none; no share is judged. |
| Z projection | Said in "What was read from the files?" when the manifest records one; else that the run did not project and does not know whether it was done before. |

The plane size in pixels is recorded since manifest version 7 (`shape`) and shown by the card on the
size of the images (section 3b) when images differ.

**Words.** One word for one thing on the page, in the documentation and in the printed messages:

| On the page | Technical name, in the files and the messages of the normalization package |
|---|---|
| median intensity | median (`median`) of all pixels of an image |
| brightest pixels | 99.8th percentile (`p_high`) |
| flagged | named by a warning |
| outline | one label of a mask file |
| well or dish | imaging unit: condition, biological repeat, technical repeat |
| are the stains in the right order? | channel identity |

### 3c. The first facts (readers' audit of 22 December 2026)

`report_page_front` and `report_page_imaging` use only what the run and the mask step recorded.

- **No false all-clear.** `quality_gap` says at the top which images had no check of quality, in
  grey, what was not checked in them, and for kept Z-stacks to read the page of their maximum
  projection first; "What was read from the files?" is then "Partly checked", never green. "Before you compare" never says
  that nothing has to be solved: it says that the checks made found nothing, and lists what none of
  them looked at (`not_looked_at`).
- **Nothing described.** `PageInputs.condition` and `repeat` show the placeholder `single` as "all
  images" and "not described", also in the recorded messages (`scrub`). The files keep `single`.
- **Movies.** Time points and slices are in the first section. `named_series` finds recordings saved
  as one file per time point by their names; their outliers become one "Know this" card, without
  pairs of pictures, and are not in "images flagged". The recorded warnings do not change.
- **Films** (`report_page_films`). A card shows the first, the middle and the last time point of up
  to 6 films (one of each condition first, up to 12 conditions, then one of each biological and
  technical repeat, the conditions taking turns; recordings with a time point that the "Know this"
  card lists before the others; films with an odd time point before all, up to 12, at that time point and
  the ones before and after it in place of the first, middle and last), names the films not shown, and gives them in small pictures with one grey
  range per film, and the median intensity and the brightest pixels of every time point. For files
  per time point these are the recorded image summaries; for an image with several time points the
  same summary (normalization's `image_summaries`) of the histogram rows of each time point, the
  same from the run and from the mask step. A line under each graph gives the brightest pixels at the
  first and the last time point, their ratio where it says something, and the lowest and highest
  value. The card says what to look for and what a slow change can be, never that it is usual. Kept
  Z-stacks have no histogram rows and are left out.
- **Checked over time** (`report_page_film_checks`; owner decision of 24 December 2026, provisional).
  "Please check" cards, for every film and not only those shown, from the brightest pixels (99.8th
  percentile) of each time point. *Odd time point*: below 85 % (`dark_time_point_limit`) of both neighbours, and a drop
  of at least 5 (`dark_time_point_steps`) usual steps. The usual step is the median distance of a time point
  from the geometric mean of its neighbours, as a logarithm: images taken far apart in time differ
  much from one to the next, and are not named for it. From 9 time points (`LEAST_ODD`): in a shorter
  film the fault itself sets the usual step. The limits come from the films at hand, which held one
  fault only. The card never clears the other time points: for projections it asks to go through the
  slices of the original stacks. When more than half of the odd time points (two films or more) have one
  number, it says so, with the repeat they share: that points to something done to all of them (the microscope, or adding a drug). *Steady change*: the middle of the last three time points over that of the first three,
  2-fold (`film_change_fold_limit`) or more either way, with a rank correlation with time of 0.85 (`film_trend_limit`) or
  more. The size alone would name a recording that only goes up and down; the cause is never named.
- **Movement and copies** (`report_page_moves`, `slices_and_time`): `image_moves` lays the 64 x 64 small
  copy of each time point on that of the first one (of a Z-stack: of the sum of its slices). Named from 8 % of the
  side (`film_move_limit`) in the channel that moves least: a sample that changes its shape can
  come close to it. A time point under 0.5 alike to the last good one has no distance, and a film with more than half
  of these is "not measured". A time point is a copy of an earlier one when its histograms (planes) or
  the SHA-256 of all its slices (Z-stacks) are equal.
- **The sum of the slices** (`stack_sum`): in a run of kept Z-stacks only, all with the same number of slices, light, brightness of the repeats and
  conditions, images unlike the others and the same field twice are read from the sum of the slices, by the code and
  the limits for plane images. Tried on made Z-stacks with and without faults and on real ones: the sums found every made
  fault, and named fewer healthy images than the same check names when these are flat. Not used for the focus: blurs of 1.5 to 6 pixels were not found. Pixels at the highest value
  are counted in the slices. A mixed run has no sums, as a sum cannot be compared with a plane.
- **Order of imaging** (`report_page_order`): the brightest pixels of the last fifth of a repeat's images over the
  first, 1.5-fold (`imaging_order_fold_limit`) with a rank correlation of 0.4, from 40 images: with 30 the
  usual differences between wells name 5 % of ordinary repeats, with 40 3 %. It finds large changes only.
- **A camera's limit** (`camera_limit`; same decision, provisional). A plane whose highest value is
  exactly 1,023, 4,095 or 16,383, with 5 (`LEAST_PIXELS`) pixels or more at it and more than 3 (`PILE`)
  times the mean number at each of the 16 (`BELOW`) values below, in an image without any higher value,
  has a "Please check" card (`report_page_saturation.camera_card`). From the histogram rows, in memory
  only: whole-number pixels whose every value has its own bin. The same at 65,472, 65,520 and 65,532
  where every value of the plane is a multiple of 64, 16 or 4: the values of such a camera multiplied
  to fill 16 bits. The section on the signal says it, and gives the highest value of each channel otherwise
  (`CameraLimits.highest`, from the same rows); its details have the table.
- **The glass.** Colour images: the details of the section on the signal give the level of the empty glass the tissue check
  recorded (`glass_line`), as the pictures are stretched for display.
- **Names.** `PageInputs.condition` shows a condition by its described name in every graph, table,
  card and caption, unless another condition has the same name; the first table gives the folder too.
- **Z-stacks.** The table of the section on Z-stacks gives the height, the width, the size
  of a pixel and the distance between slices, where the manifest has them.
- **Masks.** Outlines cut by the border (of all, not of the middle image), images or time points
  without an outline are in the details of the section on outlines; objects without a partner in the
  section on how the masks fit together.
- **Imaging by condition.** A setting is named when two conditions share no value of it: this needs
  no limit. Image size, slices and time points count only when each condition has two images or more
  and one value: slides, cores and crops each have a size of their own. The background (the recorded low percentile) of a channel is named when all images of
  one condition are above all those of another and the middle ones differ `background_fold_limit` or more, in
  conditions of `min_images` images or more. The lower value must not be below 0, and the difference
  over 1 % (`NEGLIGIBLE`) of the bright range. The brightest pixels are given beside it. The same
  rule gives a "Please check" card (`background_card`) with the values, the limit and what to do. The
  brightness alone is only listed: it differs for biological reasons too. For kept Z-stacks the card
  says that brightness and background were not compared (`unmeasured`).
- **In short.** The first line of the page: what the number of repeats allows, and how many things
  there are to look at. Replaced by section 2.
- **Legends** (`legend_html`): under each figure one panel with how to read it, what it assumes, and
  a text for a figure legend, in the style of a paper: a title in bold (`**...**` in the text bank), full
  sentences on what one dot, square or line is and what the marks mean, the numbers in brackets
  ("n = 9 fields of view per repeat, three biological repeats"), and in square brackets what the program
  cannot know. The pieces are in `report_page_legends`; that no test was made is under "How to read
  this" (`plot_legend`).
- **Links to save** (`report_kit_save`): PDF, PNG, SVG, Data (CSV) and Enlarge under a plot, PDF and
  PNG under a picture, Data (CSV) under a table. The pictures of one figure block
  (`report_page_gallery.pictures_figure`) are saved and enlarged as one figure, each under its title, at
  most four in a row. An enlarged picture or plot takes about 95 % of the width or 90 % of the
  height of the window. The files are made in the browser from the page, in
  its light colours. The PDF holds a picture of the figure; the SVG is the drawing.
- **Names of objects.** A text says the names given to the masks (Cells, Lanes), or "object".
- **What can look like a difference.** Section 2 says how many findings to solve before
  conditions are compared, without
  those on something alike in all images (`Action.compare`): unnamed axes, extra mask files, a pixel
  size or Z step that every image lacks.
- **One cause, several cards** (`report_page_causes`). A card that may come from another one is after
  it, names it with a link and says for which images or masks. All cards stay. `CAUSES` is the only
  list of such pairs; each holds only where both cards name the same thing:

  | May come from | Card | Both name |
  |---|---|---|
  | The same image twice | Outlines may not match | The image |
  | The same image twice, in several repeats or conditions | Images that stand out | The image |
  | Much less tissue | Images that stand out | The image |
  | Images that stand out | Outlines may not match; few whole outlines | The image |
  | Outlines may not match | Outlines without a partner | The image and the mask |
  | Outlines may be missing | Outlines without a partner | The inner mask and the condition |
  | Dark time points | No outline at some time points | The image and the time point |

- **Folds.** The camera's offset and the background are in every fold: said where a fold stands.
- **Checks of single images** (`report_page_image_checks`; limits in `image_check_limits`, all
  provisional, owner decision of 24 December 2026). Only recorded values are read: the pixels at 0 from the histograms (`zero_cut`), copies from the manifest's
  `content_sha256`. Each finding is a warning of its section, whose mark says whether every image was looked at. No table, warning code or exit code depends on them.
  - *Cut off at 0*: 1 % of the pixels at 0, and the next value held by at least 1 % as many. It names
    the public tubhiswt film (49 % at 0) and seven second-harmonic tissue cores (11 to 81 %), where
    part of the zeros is the empty space around the tissue; no other public set has more than 0.01 %.
  - *The same image twice* is the first "Please check" card; copies in several conditions, then in
    several repeats, come first and are in its title.
  - *The checks of `image_checks`*: images less sharp than the others, unlike them, with exchanged channels,
    there twice, or with an unusual number or share of cut outlines. Each gives an `image_checks_model.CheckResult`;
    `image_checks.finding` words it, `report_page_image_checks` makes the table and the scores under the pictures.
    An image less sharp in one channel of several, or that stands out in one or two questions, is only in the details.
- **Uneven light and fixed shadows.** A finding of `run/light_step.py` is a "Please check" card
  of the section on the light, whose mark says what could be assessed. The
  darker corners are named from the recorded picture (`picture_corners`), those under 0.80 of the centre;
  a channel without a picture has "at least one corner". It speaks of the sample, not of cells.
- **Small differences between images** (owner decisions of 22 and 26 December 2026). The page and the
  notebook list an image that stands out when it is at least 2-fold (the setting
  `image_fold_limit`) brighter or dimmer than the others of its repeat, and an image without a
  ratio because a value is 0 or below. One line says how many differ less, or only between values
  close to zero, and names `discovery_report.txt`, which has all of them. The check, its limit,
  the run's files and the exit code do not change, and every other check is listed whatever its
  size.
- **Unpaired design.** Repeats that are each in one condition only are "Know this".

### 3b. Action first (owner decision of 15 December 2026)

The owner asked for "actionable items and plots" in place of long tables, saw a prototype on two
real runs and approved it. The page now has each finding in the section of its question (section 3). The findings are made by `report_page_actions`:

| Action | From | Shown with |
|---|---|---|
| The outlines of a mask may not match some images ("Look here first") | The mask follows no channel there although it does in others: section 7. An observation of the page, not a finding of the run | The means inside and outside, here and in the other images; the outlines. The image's other masks are in doubt too, shown here and never as examples, except one that itself follows its channel there (`FOLLOWS`): a knock-out can empty one mask and leave the nuclei right |
| Many cells may have no outline (`report_page_outlines.missing_outlines`) | For a mask of separate objects and the channel it follows: the bright part of the image (`foreground_fraction` of `image_qc.csv`) divided by the outlined part, in the middle image of each condition with `min_images` images or more. A condition is named at `outlined_area_fold_limit` (1.5) or more, if it is also that many times the lowest condition and the lowest is under it: there the outlines do cover the stain. Not for colour images, movies, stacks, a mask that does not follow the channel in that image, or an image whose `otsu_separation` is not above 0.65 (`clear_stain_limit`): noise alone gives 0.64, and its threshold splits the noise; a very full field gives about as little. With fewer images left, the details say that the condition was not compared. Where not every image of a condition could be used, the table and the first card say how many | The ratio of every condition and mask compared, the images it is from, and "please check", "no warning" or "not checked", with the limit under the table; the column "outlines" of the first table says the same, and is about the outlines only |
| Few whole outlines (`objects_card`) | The typical image has 10 (`FEW`) whole outlines or more, and an image fewer | The counts; where an image has 10 outlines or more with the cut ones, the image border is named as the likely cause |
| The background of a channel differs between conditions (`background_card`) | Section 3c | The darkest and brightest pixels of each condition, the limit, what to look up |
| An image or slide scan that could not be read (`report_page_unread`) | A file of the warning `non_tiff_file` with the ending of an image | Its name, and how to convert it |
| No control is marked (`control_card`) | None of the conditions is compared with another in the description, and the name of one or more holds a whole word such as DMSO, control, ctrl, vehicle, untreated, mock or WT (also siCtrl or DMSO1) that not all of them hold | Is this condition the control? |
| Uneven light and fixed shadows | Section 3c | What it does to an intensity per cell, what to do, a link to the pictures |
| Outlines without a partner, such as cells without a nucleus (`alone_card`) | From 20 % (`unmatched_outlines_limit`) of the outlines of a condition, for a pair whose outlines hold one partner more often than several; else only the line under "Masks" | The share by condition; the first image with both outlines; the 10 images with the largest share |
| No outline at some time points (`empty_times_card`) | Movies, for a mask with outlines at other time points | The time points of each movie |
| One repeat has a lower or higher intensity than the others in every condition compared | Normalization's comparisons, all named; the repeat furthest, as a ratio, from the middle of the *other* repeats is the same one, on the same side, in two or more conditions (`report_page_repeats.always_apart`). With two repeats, neither is named. One finding for all channels of the repeat. Channel-identity warnings of the same channel and repeat are counted here, not listed again. | One condition in each repeat with one grey range |
| Images unlike the others | `image_groups.unlike_others`: those that stand out in three questions or more, and the image outlier warnings of 2-fold or more (section 3c), ranked by the number of questions, then by how many times the image is brighter or dimmer than the median of the others of its repeat, in a measurement the warning names (a value of 0 among images above 0 comes first, without a ratio; two whole-number values below 10 grey levels give no ratio and are only counted) | The first beside a typical image, then up to 10; all in a table, with the number of outlines in each |
| Repeats differ in a channel | The other named comparisons | One line per channel and measurement |
| Channels look exchanged; a channel looks unlike itself elsewhere (two findings) | The remaining channel-identity findings (a possible swap is never counted under a repeat with a lower intensity) | Their messages |
| The images do not show the same area, or the same area with other pixels; the pixel size is missing (one card, `report_page_size`) | Each image's height and width in pixels and its pixel size, from the manifest. "Please check" from 1.25 times the smallest area, else a note (owner decision D53). Without every pixel size, the card asks for it and speaks of pixels | One row per size: area, pixels, size of a pixel, images, conditions |
| Few whole outlines (one card, `report_page_objects`; owner decision D51) | Images with fewer than 10 objects that the border does not cut, only for a mask whose typical image has 10 or more. "Know this": few objects can be an effect of the condition (part of the card above when many cells may have no outline). It names the conditions when all its images are in half of them or fewer. Otherwise one line per mask in "Masks" gives the middle number of each condition, or says that they are not counted yet. No size limit for an object: the page says that specks count | The images, with whole and all outlines of each such mask |
| A channel not in every repeat; masks refused or changed | The recorded facts of sections 2 and 7 | The steps |
| Do the masks follow the image? | Any image mask | One to three images per condition with outlines, each mask on its own channel (section 7) |
| Channels named only by a number (`ch0`, `C1`) | The channel IDs, when the description gives no display name | How to name them |
| Anything else recorded as a warning or error | Its own message, images and suggested action, one card per code | Every message; each with its own action when they differ |

Rules:

- **What "many cells may have no outline" misses.** Up to about 30 % of the cells missed; cells
  missed in every condition alike (from 1.5 times on, one plain line under "Masks" says that the
  bright area is larger than the outlines everywhere, `uncovered_line`: no warning, as it can be
  normal, owner decision of 26 December 2026); and, with a few very bright objects such as debris, the
  threshold lies above the cells. The card says "may", and no card does not say that all is well.
- **Nothing is dropped.** Every recorded warning or error is in a card; a section with a finding
  that no card answers for gets a card pointing to it (tested). "What was read from the files?" needs none: its
  findings are the warnings themselves.
- **Z-stacks.** "Objects" is the number of different labels in the whole stack
  (`whole_objects.VolumeLabels`). The other numbers count an object in each plane, then sum: every
  such number says so (`per_plane` of the text bank).
- **Importance.** Files that are not images and empty folders are "Know this"; a file left out whose
  ending is that of an image format is "Please check".
- **Outlines, not objects.** A mask's labels are "outlines": what the segmentation missed is in no
  number. When no outline of any image touches the border, the page says that cells at the border
  may have been removed before, not that the border cuts none.
- **Facts, then steps.** A title says what is measured ("2021_04_26 is dimmer than the other repeats in Mito, in
  every condition"): the repeat furthest from the others, and none where there are only two. No card names a cause. Steps are
  conditional ("if that differed ..."), and no image is excluded and no setting changed by the
  page.
- **The ranking orders reading, it judges nothing.** The check's own limit decides what is named.
- **Cells are individuals.** They can be compared, as an exploration; only "reproducible" needs at
  least 3 biological repeats. The plots show images, repeats and conditions only.
- **One meaning of "flagged".** The map frames the images the first table counts, each in the
  channels it is flagged in, or in all when a check of the whole image named it (lost tissue). Each
  channel is drawn with the measure that raised its largest flag, else the median intensity.
  Images whose values are under 10 grey levels, like the middle one, have no colour.
- The four plots are SVG drawn in Python and readable without JavaScript; the name and value of
  each mark on hover need it. Printing opens every folded part. At most 1,500 points per strip and 4,000 squares in all the image maps; what
  is left out is said. Colour is never the only sign: ratios are written, and a named image has an
  outline.

Coverage of the intensity checks is counted from the summaries and the recorded settings:

- image outliers: groups (condition, biological repeat, channel) with fewer than `min_images`
  images having the channel are not compared, without a note (normalization N53); the page
  counts them;
- biological repeats: conditions with fewer than `MIN_REPEATS_JUDGED` (2) repeats, from
  `IntensityReport.conditions_with_few_repeats` and the `repeat_shift_not_assessable` notes;
- saturation: `saturation_not_assessable` notes; one card for `saturated_image` and `saturated_signal`,
  with both shares (contract §14.2);
- channels without finite pixels: not checked, named.

The group-size count restates normalization's documented rule for display; a test ties it to
normalization's behaviour (no finding is possible below `min_images`).

"Biological repeats" shows normalization's own comparisons (`compare_repeats`; owner decision of
15 December 2026), never a ratio computed here: one sentence per channel and measurement with a
named difference ("Dapi, brightest pixels: 2.45 to 3.16-fold in 9 of 9 conditions compared;
Biological_repeat_2 is dimmer than the others"), the table of every comparison, and one point per
image for the median, and for the high percentile where a difference is named in it. A difference
with the same repeat apart in every condition is said to point to what those images share; a
cause is never stated.

## 4. Source of truth: one verified generation (B1)

The page is built from **one** generation and never mixes generations.

**During a completed run** the page is rendered inside the staged generation
(`staged_generation`, `run/pipeline.py`), after `discovery_report.*` is staged and before the
final source check (`before_commit`). Its inputs are the ones the run publishes, from memory: the
staged manifest (read back from the publication folder, small), the published description, the
discovery report with its manifest SHA-256, the sorted records, the intensity and channel
identity reports computed for the manifest, the image QC rows, and the mask records (section 5).
No table is materialised twice.

**When the mask step refreshes the page** there is no run in memory. The renderer then reads the
current generation with the existing verification:

- `RunInputs._read` (manifest, histogram table SHA-256 and content digest, design, calibration,
  description and its section digests, channel coverage, conversion, masks folder);
- `image_qc.csv`: its SHA-256 against `manifest.image_qc`, read by `read_image_qc`, and its
  `(plane_id, channel)` rows equal to those of the histogram records;
- `discovery_report.json`: used only when its status is `written` and its `manifest_sha256` is
  the manifest's. A `check` (`run/check_step.py`) or a stopped run (`_stop`) overwrites it with a
  report of another step; the page then shows **"The run's report is no longer in the folder"**
  in place of the run's warnings, and does not reconstruct them.
- intensity and channel identity findings are recomputed with `check_intensities` and
  `check_channel_identity` from the verified records and the **recorded** settings, only when the
  preprocessing and normalization versions in use are the recorded ones. Otherwise those sections
  say they cannot be shown as the run's and are not recomputed.

A record that is missing, of another version or not the recorded one stops the refresh: the page
is replaced by a short page naming the problem (section 9), never by a page built from another
record. `check` and stopped runs never write `report.html`: the page left in the folder stays the
snapshot of the last completed generation, which is still the current one.

The page distinguishes *recorded* information (manifest, records) from *recomputed* findings
(labelled "recomputed from the recorded table with the recorded settings").

## 5. Masks (B3)

The mask step writes `mask_relationships.json` and `mask_representation.json`, then (new) the
page, last, under the same lock. The three writes are not one transaction. The order makes an
interruption safe in one direction only: the page may *under*-report validation (it is older than
the records), never claim validation the records do not hold. The page names the SHA-256 of the
`mask_representation.json` it reflects; the next mask step or run brings it up to date.

Per declared mask and file, the page states one of:

| State | From |
|---|---|
| Recorded by preprocessing | `manifest.masks.files` |
| Not yet checked | `file_status` = `not yet checked` with no record for the file |
| Representation checked | `file_status` = `checked` (fingerprint, representation, source type and value rule still the recorded ones) |
| Refused | the mask step's refusals in memory (`R_MASK_CONTRADICTS_REPRESENTATION`, ...), with their message; only on a page written by that mask step |
| Validation no longer applies | a record for the file with another fingerprint, representation, source type or value rule; or a mask read from a masks folder whose fingerprint on disk is no longer the recorded one when the page is written |
| Suggested relationships | the mask step's `MaskReport`, only when the step's inventory (folder and every file's path and fingerprint) is the manifest's |

Refusals are not in any record (the relationship report omits refused files), so a page written by
a run says that refusals of an earlier mask step are not recorded and the step should be run again
to see them. Relationships from another inventory, or read from a `mask_relationships.json` whose
inventory cannot be established (any page written by a run), are not shown as the dataset's: the
page says why. Mask validation is a representation and structure check, not segmentation
accuracy.

When the mask step runs before any completed run there is no generation: no page is written.

A mask file is checked against its recorded fingerprint with the same function `RunInputs`
uses (`run_inputs.mask_unchanged`): a label embedded in an OME-Zarr image, or a suffix mask, with
its own fingerprint, so a label changed inside an unchanged image is shown as no longer checked.

## 6. Image QC presentation registry

`report_page_qc.QC_METRICS` holds, per recorded metric: identifier, name, definition, unit or
range, limitations, presentation (`strip` per condition and repeat) and how missing values are
shown. The image QC implementation and `image_qc.csv` remain authoritative. One renderer draws
every metric. A recorded metric without an entry is still shown, with its identifier and "no
description yet", and a test fails for every metric of `image_qc.METRICS` without an entry.

Missing values are shown with their recorded `blank_reasons`, never as zero. Block-wise reads
(`read_in_blocks`) are drawn as squares and counted per repeat in each figure's table (until QC version 2 their focus measures differed; contract §19). No
outlier rule, threshold or ranking is applied.

## 7. Pictures (B4; replaced the vignettes on 15 December 2026)

`report_page_shots.plan` decides, purely, which pictures the page wants; `report_page_pictures`
reads them with the package's own readers (`windows.read_window`,
`masks.window.open_mask_windows`), the recorded per-file axis mapping and an explicit plane (Z, T)
named under the picture.

- **Selection**, deterministic, in this order, so that the images a card names are the last left
  out: for up to 6 images that stand out, the image and the one nearest the middle value of its
  repeat, with one grey range; likewise for up to 6 colour images with much less tissue; the masks
  that match nothing (below); one picture of the masks per condition; for up to 3 shared differences between repeats, the condition where it
  is largest, in up to 4 repeats (the image nearest the repeat's median); three time
  points of up to 6 films (section 3c); one image in each of its channels, up to 8; the other
  pictures of the masks (below) or, without masks, one field for up to 12 conditions
  (the representative one, below).
- **The representative image** (`report_page_example`): of all images of a condition, over its repeats, the
  one whose quality measures (`image_qc.csv`), in all its channels, lie nearest to the median: the mean over
  channels and measures of the share of the images that are nearer. Images that a check of
  single images names (`report_page_single`) come last, equal ones in the order of their paths; without measures the first by path is called an example. The same
  choice serves sections 1 and 4, the image of each condition and the first Z-stacks.
- **Pictures of the masks** (`report_page_mask_shots`): up to 4 of masks that follow no channel and of the other masks of these images;
  every mask in the most representative image of each condition, up to 12 conditions for a mask and 24
  pictures in all, each at 512 px for up to 6 conditions, 384 px for up to 12 and 256 px beyond; the section
  names the conditions without a picture; for each mask the image it follows least; then second and third
  images per condition, each round whole or not at all, up to 8 pictures more (4 in colour, whose files
  are about four times larger, and one closer view).
  One mask per picture. Images of which a mask matches nothing are only in that card. The closer view of a region is taken at an edge of it (`edge_window`: the part nearest half inside).
- **Channel of a mask:** no channel name is known to the page. A channel the description says the
  mask was made from comes first; else the one with the strongest contrast between inside and
  outside the outlines over the run (`mask_follow`). The page says which and why, and never calls
  it a verdict. A colour image is shown in colour. **Channel of a field without a mask:** the one
  with the largest measured foreground.
- **Outlines that follow no channel** (`mask_follow`; displayed only). For each image, mask and
  channel: of 100 random pairs of one pixel inside the outlines and one outside, in how many the
  inside one is brighter (the rank-biserial correlation, so gain, offset and bit depth do not
  matter). An image is named when no channel reaches 62 of 100 (or falls to 38) while the mask
  reaches 80 (or 20) in at least half of its other images. A mask that covers nearly the whole
  image, or is weak in every image, is therefore never judged. Read as the pictures are: reduced
  pixels, the first time point, at most 4,096 px around the middle, up to 2,000 images (an even
  sample beyond; 24 on the page of a run, before the mask step). In 24 images, evenly chosen, every
  channel is compared; the others are read in the channels their masks follow in those 24 only, and
  in every channel where a mask does not follow its own. Compared at 256 px on the long side, at
  512 when a mask has fewer than 50 pixels there (nucleoli). The masks are read first, for both
  sizes at once, so the image is opened once; only an image that is read in every channel after all
  is opened once more, for the other channels. Measured on the public sets
  (22 December 2026; 226 images): it names two masks of one set, which do belong to another
  image, and one of 216 JUMP images, where most cells have no outline; no other. With each JUMP
  mask replaced by that of another image, it finds 82 % (nuclei, nucleoli, mitochondria; 1,941
  replacements) and 66 % (cells); H&E tissue 62 % (21). The rest match by chance: no observation
  is no proof of a fit.
- **Masks:** objects are outlined on the middle of the plane (at most 1,080 px, up to 512 shown),
  where single outlines can be followed; a region (a binary mask) is shown on the whole plane with
  a blue tint outside it, green on colour images, whose stains can be blue. Labels are sampled,
  never averaged. Outlines are magenta, those of a second mask in the same picture yellow (`report_page_mask_shots.OUTLINES`), each 1/200 of the long side of the picture wide (at most a quarter of the thickness of the objects, 2 pixels at least), outside the object and, from 3 pixels, with a dark edge. Where a typical object is under 10 pixels wide, the middle of the image is shown. A refused mask, or one that is no
  longer the file the run recorded, is never drawn. One whose check on record is only older than
  the run is drawn, and its card asks for the mask step alone.
- **Scale bar** on each picture whose image has a pixel size (1, 2 or 5 times a power of ten, in µm);
  without one, the caption says so. The channel names are laid over the picture too, on one line with
  a dark band (cut with "..." when too long, whole on hover), with the colour of each in a merged
  picture (cyan, magenta and yellow, never red beside green; two channels: cyan and magenta), and the caption gives the intensity display range, also of a Z-stack's (#718). They are part of the
  page, not of the picture: sharp at any size and readable by a screen reader. The links PDF and PNG
  draw them into the file they save.
- **Fixed limits:** 160 reads (channels, masks, and 2 per image under `verify_content`); at most
  1,080 px on the long side for a whole image, 512 px for a part, a time point or a mask, by a whole
  reduction; WebP of quality 90 (`report_page_room.stored`; PNG without that codec), and exact in 31 grey levels where outlines or colours lie over it
  (256 for a dim picture, whose few greys cost no more); 320 kB per picture, read again at the
  next whole reduction that fits when over, and its caption gives its size; 8 MB in all, and a
  picture that cannot fit what is left of it is not read again.
- **Page limit** (`report_page_room`): 8 MiB for the file. The pictures are planned in turn: the first
  picture (or pair) of every figure, then the second of each, so that no section loses all of its own.
  A page whose text alone leaves less than 1 MB for them (about 2,000 images of 5 channels) is made
  shorter first: 50 rows in a table (not in those of the images a check names), with the number of rows and the file that holds all of them, and each repeat of a
  plot with over 300 points as its summary. Over the limit, the last pictures are stored smaller first: as WebP of quality 80 at the same pixels, then
  of quality 60 at 300 pixels at most (about the size a page shows). Only then are pictures left out,
  the last first, but for the first of each figure; the section says how many, with their names folded,
  and never shows empty places. Then the plots go, then all pictures, then the sections.
- **In the notebook:** 5 MB. A larger page is embedded as a copy with all its pictures stored smaller by
  the same two steps, which says so; the file keeps them. A page that is too large also then is linked by
  its path.
- **Captions** say what can mislead: magenta blocks, a smaller size, a picture dim on the range it
  shares (its brightest averages in the darkest tenth), and, with masks and a reduction by 8 or
  more, that small objects can be missing. The text for screen readers says the same and names the
  masks drawn.
- **Drawing:** the shared rendering code ([contract §23.1](../../advanced/contract.md#231-pictures-that-are-not-inspection-files-inspection_display)):
  each pixel is the average of a block of the image, read in bands of at most 64 MiB; a block with
  a pixel that has no number is magenta and the caption counts them; pictures that are compared
  share one grey range. A page that cannot be split is read whole, within the memory limit.
- **Integrity:** the image's fingerprint is compared with the recorded one before and after the
  read; under `verify_content` the content digest too (through a `ContentMemo`, so an unchanged
  file is hashed once). Each mask's fingerprint is compared with the one in the run's manifest,
  before and after. Every read uses the run's recorded `memory_limit`. In the run itself the
  content check is the run's own last step before its commit (`_final_content_check`), which
  hashes every image after the page is staged. A changed, unreadable or unverifiable image or mask
  is not shown, and the reason is.
- **Wording:** a picture is an example chosen by a rule, never evidence of the cause.
- A refused picture is not a validation error and does not stop the run.

## 7a. Z-stacks (Z-stack plan, step Z4)

A page whose manifest holds a volume has a section *Can every slice of the Z-stacks be read?* after *What was read from the files?*, and a card with
pictures before the overview plots (`report_page_volumes`, `report_page_volume_pictures`). A run
of plane images has none of it.

- **Section:** per Z-stack the Z planes, the Z step in the recorded unit and its source, the time
  points, channels and planes read; "not computed" for histograms, normalization and quality
  measures; the read check (every plane was read; never a claim that the recording is complete),
  with the stored parts of an OME-Zarr image; the next tool's check, or that none was named; a run
  with both kinds of image (`manifest_checks.mixed_issue`).
- **Sections made from the tables** (channel identity, repeats, images to check, image QC): *Not
  checked* when every image is a Z-stack. With plane images too, they say how many Z-stacks they
  leave out and are never green; so do the map of the images, the map of the repeats and the
  plot of *Conditions*.
- **Pictures:** the run's own (`volume_pictures`: one plane, the nearest the middle with a mask,
  and the maximum over Z, at t = 0, per channel) with their own labels; none is read for this section.
  One Z-stack per condition first, then by path, all of a stack's pictures or none, within section
  7's limits (320 kB each; 2.4 MB with the page's other pictures). The room is shared: the more
  pictures, the smaller each (at least 20 kB, and 6 kB for the first stack of each condition),
  reduced again when over. A stack
  without pictures gives the reason. They are the first left out over the page limit.
- **Z-stacks a check names** (unlike the others, there twice, cut off) are shown in the section of that
  check by the figure of plane images, each as its maximum projection at the time point the sum is of (cut
  off: the one with most such pixels). These are read for the page (`report_page_whole`), slice by slice,
  each Z-stack once for all its pictures, whole slices within the memory limit; one that cannot be read says why,
  beside its name.
- **After the mask step** the pictures of this section are taken from the page being replaced: they are in no
  other output file, and making them again would read every plane. Only a page naming the same
  manifest is used, and only a PNG with the SHA-256 that page lists. A picture drawn with a mask
  file since refused or changed is dropped, with the reason. Without such a page, the page says
  to run preprocessing again.
- **Cards:** a missing Z step (it answers for `W_AXIS_UNCALIBRATED` along Z, and
  for `missing_pixel_size` when every X and Y size is known), both kinds of
  image in one run (`W_MIXED_PLANES_AND_VOLUMES`), and the masks to look at.
- **Copied slices** (`report_page_depth.copies_card`, `plane_copies`): neighbouring slices of one
  channel and time point whose every pixel is equal, from a SHA-256 of each plane taken while the read
  check has it. A slice of one single value (empty, or filling up a stack) is never counted, wherever
  it is. "Please check" from the first one; neighbouring time points, and stacks that were projected,
  are not compared. The counts are in the staged read check and, for the mask step, in the page's
  picture list; a page without them says "not known".
- **Objects cut at the ends** (`ends_card`): the labels of a mask on the first or the last slice of its
  Z-stack, each counted once. Every mask has its count and share in "Masks"; the card comes where they
  are 10 % (`cut_objects_limit`) of the objects of a condition or more. Stacks are often cut on
  purpose, so the text says so. The mask step's own records hold the counts
  (`ImageSums`, version 2: older ones are read again once); `mask_relationships.json` does not.
- **The signal of each slice** (`report_page_slices`): `plane_series` takes at most 125,000 pixels of each slice
  while the read check has it (99.8th percentile minus median, and the shares at the highest value and at 0).
  *Suddenly dark*: under 0.4 (`dark_slice_limit`) of the lower of the two neighbours in time, or in depth without
  time. Slices made 3 times dimmer are found in 85 to 100 %.
  *Cut ends*: 0.5 (`stack_end_limit`) of the brightest slice. *Depth*: the rule of the films, along Z
  (`depth_change_fold_limit`).

## 8. Visual kit, security and size

Generic pieces are copied from MorphoCoverage `8019a9c` (`_html_style.py`, `_html_page.py`,
`_html_cards.py`, `_html_render.py`, `_html_tabs.py`, `_html_script.py`, `_html_data.py`) into
`report_kit*.py`, keeping class names (`layout`, `toc`, `card`, `glance-row`, `chip ok|caution|
problem|na`, `help`, `tabs`, `picker`, `sortable`) and behaviour (sorting,
tabs, searchable picker, theme switch, enlarged figures). The theme key is `mb-theme`.
Plotly is copied as described in section 2, with MorphoCoverage's figure script conventions (`_html_plotly_script.py`: theme colours from the CSS variables, escaped hover text, the condition palette `_palette.COLOURS`, enlarge button). Not copied: the glossary drawer, the pairwise matrices, the lasso, the overflow-to-folder budget.

- No CDN, external script, font or network request. CSS, the scripts (plotly.js included) and pictures (PNG, WebP) are inline.
- Every label, file name and message is escaped; JSON islands use `json_island`'s escaping.
- No raw manifest or record is embedded.
- Bounds: plotted points per figure (at most 4,000) and per page (60,000), never exceeded: past the budget each repeat is drawn as a summary (a line from the lowest to the highest value, a bar for the middle half, a line at the middle value) with only the points a warning names, and the caption says how many of these it had to leave out (they stay in the tables), so no plot is ever empty; a curve keeps at least 16 points, and past the budget whole curves are left out, shifted repeats kept first, the plotly.js bundle once (1.5 MB), table rows (long tables show 20 rows and a button, and are capped at
  2,000 rows with the count of rows not shown and the file holding them), picture bytes, page
  size. Where a cap applies, the page says so.
- Without JavaScript every section is readable: tabs and pickers fall back to all panels shown, and each figure has its numbers in a table beside it; only the figures need JavaScript.

## 9. Publication and failure (B2)

- `report.html` is written into the publication folder, flushed, named in `publication.json` and
  moved with the generation: it joins `MOVED_IN_ORDER`, `replaced_files`, the protected output
  names and the log-target guard. Permissions follow `give_output_mode`.
- It is rendered before `before_commit`; a source changed after it stops the run as before.
- **Rendering failure** during a run does not stop the publication: the generation's science is
  unaffected. The page is replaced by a minimal page naming the manifest SHA-256 and the kind of
  error, and a warning is logged. No old page from another generation is ever left.
- **Mask step:** before it writes any mask record, the step marks the published page as possibly
  outdated (`report_kit.PENDING_MARK`, an alert card at the top); the page it writes afterwards
  has no mark. An interrupted or failed step therefore leaves a page that says it may be
  outdated, never one that still presents an earlier validation as current. The step's three
  outputs (representation record, relationships, page) are not one transaction; the mark is what
  tells a reader so. A refresh failure is logged.
- **Interrupted publication:** the existing protocol finishes or discards the page with the rest.

## 10. Determinism (B5)

The page holds no current time (only the manifest's `written_at`), no workers, durations, memory
figures, absolute paths or route-specific details. Collections are sorted, identifiers derived
from sorted positions, numbers formatted with fixed precision, plot specifications rounded and built without randomness, the plotly.js bundle embedded byte for byte. Worker
byte identity (`tests/worker_bytes.py`) and route equivalence G10 cover the page as they cover
every output file. A test checks that the page's manifest SHA-256 is the manifest's, before any
mask step, and that the raw page holds no absolute path before G10's masking.

## 11. Scientific interpretation

| Information | Wording on the page |
|---|---|
| Channel check | Likeness in intensity and texture between repeats, not proof of molecular identity; an exchange made in every repeat is not seen. |
| No warning | No warning among the comparisons actually made. |
| Repeat shifts | Differences to inspect, from acquisition, preparation or biology. |
| Focus measures | Descriptive, affected by structure, background, acquisition and block-wise reading. |
| `foreground_fraction` | Share above the Otsu threshold, not cell coverage. |
| `otsu_separation` | Histogram separability, not evidence of cells. |
| `local_focus_p10` | Sensitive to content coverage, especially in sparse fields; not a direct measure of blur. |
| `tile_mean_cv` | Uneven content or illumination, not illumination alone. |
| Mask validation | Representation and structure checks, not segmentation accuracy. |
| Mask relationships | Suggestions from geometric evidence, not biological relationships. |
| Condition overview | Descriptive; the unit is named (one value per image, or per repeat as the mean of its images' medians); no test. |
| Pictures | Examples chosen by a rule. "Representative" means nearest to the median in the quality measures, not to the eye; not the cause of a warning. |
| A repeat dimmer or brighter in every condition | A fact to look up (staining, exposure); it may also be the samples. With two repeats, nothing says which is the unusual one. |
| Mask outlines | A few examples to look at; no measure of segmentation accuracy. |
| Outlines that may not match | An observation to look at: no warning code, exit code, table or exclusion depends on it. Its absence says nothing about the fit of the masks. |

No significance test, exclusion or recommendation to change a scientific setting. Images that
stand out are ranked for reading only (section 3b).

## 12. Scope

In: one renderer used by all routes; the MorphoCoverage look and its vendored plotly.js; navigation; sections 1–10; channel
and metric selectors; mask states; bounded verified pictures, with mask outlines; actions and
overview plots (section 3b); limits and provenance; the tests of
section 13.

Deferred: a measure of how well masks fit (section 7 finds only outlines that stand out from no channel); channel-swap diagrams; new QC warnings; configurable budgets;
figure exports; a public rebuild API and data formats; a shared cross-repository kit (a later,
versioned, vendored MorphoBricks report kit, like the gates); any change to MorphoCoverage.

## 13. Tests and benchmark

- Routes: notebook, Python and CLI write equivalent pages under G10, also after the mask step.
- Workers 1, 2, 4 and `auto`: identical bytes under a fixed clock (existing `worker_bytes`).
- Manifest reference; no absolute path in the raw page.
- Altered table, QC file or discovery report: the refresh refuses, never shows other findings.
- A `check` or stopped run after a completed run leaves the page; a later refresh shows the
  unavailable run report.
- Masks: changed, refused, full rerun and interrupted refresh never show stale validation as
  current.
- Images and masks changed before or during a picture's read are refused with a reason.
- Missing QC values, too few repeats and unassessed comparisons are shown as such.
- Escaping of names with markup, quotes, Unicode and `</script>`.
- Budgets on a large synthetic experiment, with omissions stated.
- Offline, readable without JavaScript; existing scientific outputs unchanged.
- Benchmark: extra time and peak memory on small, typical and large synthetic runs, measured.

Measured on 12 December 2026 (one container, Python 3.13, two-channel `uint16` OME-TIFFs of
random pixels, 65,536 bins, 2 conditions × 1 repeat × 2 images, 3 × 4 × 6 and 4 × 6 × 25;
times from `time.perf_counter`, memory from `tracemalloc`; rounded):

| Run | Run time | Page in the run (time, peak Python memory) | Page by the mask step (verify + recompute + vignettes; assembly; peak) | Page size |
|---|---|---|---|---|
| small: 4 images, 64 px | 0.4 s | 0.05 s, 12 MiB | 0.06 s; 0.02 s; 17 MiB | 1.5 MB |
| typical: 72 images, 1024 px | 4.5 s | 0.42 s, 15 MiB | 0.81 s; 0.12 s; 292 MiB | 2.2 MB |
| large: 600 images, 256 px | 17.4 s | 0.97 s, 25 MiB | 3.2 s; 0.38 s; 2.4 GiB | 2.9 MB |

In the run the page reuses the findings already in memory. The mask step's page reads the
histogram table as `RunInputs` does (680 MiB for the large run) and recomputes the intensity
summaries with `check_intensities`, which needs the same memory as the run's own checks (about
1.7 GiB more for the large run). That is the main cost the page adds to the mask step; streaming
the table would lower it and is left for later. Random pixels do not compress: every vignette of
the typical and large runs needed the half-size encoding.

## 14. Answers to the questions of the first draft

1. *Render from files or memory?* Both, one renderer: memory during the run (no double read),
   verified files for the mask step, with an equality test between them.
2. *Record the page in the manifest?* No (section 2); the page records the manifest.
3. *Picture caps?* Fixed in this version (section 7); a setting later if needed.
4. *Separate mask page?* No: one page, refreshed by the mask step.
5. *SVG or Plotly?* Plotly, from MorphoCoverage's vendored bundle (owner, 12 December 2026).
6. *A first QC outlier check?* No; descriptive only.
7. *Unsupported conclusions?* Section 11 fixes the wording; the "What can this page not tell?" section
   repeats it.

## 15. Audit

| Risk | Handling |
|---|---|
| A `check` or stopped run leaves a discovery report of another step | Used only when it names the manifest; else an unavailable section. |
| Recomputed findings under another version | Not shown as the run's. |
| Mask inventory of the mask step differs from the run's | The step's scanned masks are compared with the manifest's by identity (image, type, path, source, axes) and by the fingerprint taken when each header was read (`MaskFile.bound`), not the file's current state; any difference, or a mask without a bound fingerprint, and the relationships are not shown as the dataset's. When shown, the page names `mask_relationships.json` with its SHA-256. |
| An OME-Zarr label changed inside its image | Checked with the label's own fingerprint (`run_inputs.mask_unchanged`, shared with `RunInputs`); a change gives "no longer checked". |
| QC rows of another histogram table | Matched on the full row identity (`QcRow.identity_of`, as the reuse of earlier rows checks it), not plane ID and channel only. |
| Interrupted mask refresh | The page was marked as possibly outdated before any mask record was written; the mark stays until the step writes the page again. |
| Rendering bug blocks science | Failure page; publication goes on. |
| Absolute paths leaked by messages | Messages pass through a path scrubber: the recorded roots become their names, then any other absolute path (POSIX of two or more parts, Windows drive, UNC) becomes `<path>`; tests cover each form and a failure page naming another folder, and a test scans the raw page. A path containing a space outside the known roots is hidden only up to the space. |
| Large datasets | Caps stated on the page; benchmark measured. |
| zlib differences across machines | PNG bytes are compared on one machine, as the existing gates do. |
| Coupling to normalization's group-size rule | Restated for counts only; tied by a test. |
| A user's own file in the output folder | The page's file list names only files this package writes; tested. |
| A relative folder name matched inside ordinary text | The scrubber replaces absolute roots only, on path boundaries; tested. |
| Mask files of a type no declared mask uses | Listed as "not checked", never dropped from the masks section. |
| Very large tables | Every table is capped at 2,000 rows with a note naming the file that holds the rest; with no room left for pictures, tables have 50 rows and plots are summaries; past 8 MiB pictures are stored smaller, then left out, then the figures, then the details (section 7, page limit). |

### Known limits left after the code review

- A mask refusal (`ValidationIssue`) names files, not mask types, so a refusal other than a
  contradiction of the binary representation applies to every declared mask reading that file.
- The notebook link embeds the page (as a `data:` URL, once, used by both its "Open" and
  "Download" links): over 5 MB a copy with smaller pictures, or its path only; the saved `.ipynb`
  shows the output folder's absolute path beside the link. The page itself stays free of
  absolute paths.
- Untrusted Jupyter notebooks and some hosts strip scripts from saved outputs: the "Open" link is
  then hidden, while the download link and the path stay. The "Open" link was
  clicked with a page of 3.95 MB in JupyterLab 4.5.9 and 4.6.7 and Notebook 7.6.6, in Chrome
  (#730); Colab, LabConstrictor and VS Code have not been checked. When the browser blocks the
  new tab, a line under the link says so. Once the kernel has ended, a reopened notebook shows
  neither link, as none of its widgets. The notebook keeps its mask tables and shows a short
  warning summary beside the link.
- The mask step's page recomputes the intensity checks from the histogram table, with the same
  peak memory as the run's own check (about 1.8 GiB for the large benchmark run, 0.7 GiB more to
  read the table); the pooled repeat curves add about 4 MiB. Streaming the table is left for
  later.
