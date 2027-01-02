# Changelog

All notable changes to `morphobricks-preprocessing`. Numbers are pull requests (PR) and
issues of [CellMigrationLab/morphobricks-preprocessing](https://github.com/CellMigrationLab/morphobricks-preprocessing).
The design is [`docs/design-v0.4.md`](docs/developer/design-v0.4.md), imported unchanged from MorphoFeature's archive branch `claude/restart-doc` (MorphoBricks-Spec#73). The decisions
are in [docs/plan.md](docs/developer/plan.md) §12. (The v0.3 to v0.4 migration guide was removed in
v0.5.1: no run before v0.5.1 is read.)

## v0.13.0a2 (2027-01-02)

An alpha, for testing with the other bricks. The report page is repaired, the biological repeat can be the first folder, OME-Zarr copies are compressed, and you can work on an image bank. No histogram, normalization or image quality value changes, and no dependency pin.

### In short

- **Report page**: no empty reasons, every sentence names a table or section that is on the page, and
  the warning marks agree with the findings (#1002).
- **Folders**: repeat / condition is read as well as condition / repeat. You state the order; nothing
  is moved or renamed (#999).
- **OME-Zarr copies**: one form is written, OME-NGFF 0.5, compressed without loss. Writing it needs
  the `zarr` extra with zarr 3. The older form 0.4 is still read (#1001).
- **Image bank** (optional, off unless you ask for it): one folder with a compressed copy of your
  images and the outlines of your objects. The results are the same as on the original files (#1003).
- **Guides**: repaired after two readers tried them, with a new page of every output column (#1004).

### What to run again

- Every earlier run on OME-Zarr images.
- An earlier run whose report page you want in the repaired form.
- An experiment with the repeat first that was described before: its repeats were read as conditions.
  Describe it into a new output folder with the order `repeat_first`.

### Known gaps

- Cell pictures in MorphoCoverage, and full-size pictures in some other bricks, do not read runs on
  OME-Zarr images yet, so not on an image bank either. Use the original files when you need them.
- The image bank was not tried by hand in napari, Fiji or Google Colab, nor on a network drive.
- `convert-mask` does not read masks in an image bank yet.
- Not run for this alpha: the notebooks by hand in Google Colab, in JupyterLab and with Cellpose on a
  graphics card.

### Added

- Image bank: one folder beside your experiment with a compressed copy of all images, and the outlines of your objects. Make it before the run (`convert --store ome-zarr`, or **Work on an image bank** in the notebook), then describe and run it as your experiment. The run copies the masks of your masks folder into it, and then reads only the image bank. The results are the same as on the original files. Runs with other settings share one image bank, and a mask that changed is copied again. `convert` says how much space it takes at most.
- Folders can have the biological repeat first: repeat / condition / technical repeat (optional), as
  well as condition / repeat. State it when you describe the experiment: **Order of the folders** in
  the notebook, `describe --folder-order repeat_first`, or `scan_dataset(..., folder_order="repeat_first")`.
  It is kept in `folder_order.toml` in the output folder, and nothing is moved or renamed. When the
  names look like the other order, the check says so and shows both readings
  (`folder_order_unsure`); it never changes the order.

### Changed

- The notebook writes the image bank beside the experiment (`<experiment>_image_bank`), no longer into the folder `ome_zarr` of the output folder.
- OME-Zarr images can be copied or moved by any means: the time of their folder no longer counts, and a folder of copies is checked by its content only. Earlier runs on OME-Zarr images must be run again.
- The documentation was repaired after a check by two readers: a page of every column of the output
  tables ([Output tables](docs/output-tables.md)), a start for people who do not program, how to
  export microscope formats, a shorter guide to the report page with the names the page uses, and
  one row of intensities per image in Python.
- OME-Zarr copies (`convert --store ome-zarr`, the notebook's box) are now written as OME-NGFF 0.5, compressed without loss: they take about the space of losslessly compressed TIFF files (images stored as JPEG grow several times), and an image is one file of pixels. The pixel values are the same. Writing them now needs the `zarr` extra with zarr 3 and a recent numcodecs; without them the command says so and writes nothing. OME-NGFF 0.4 images are still read. Copies made by an earlier version stay usable; convert into a new folder to make new ones.
- OME-Zarr copies have their axes in the order OME-Zarr requires: time, channel, then space. The copy of a `ZCYX` stack is now `CZYX`; the commands that `convert` prints give the roles.

### Fixed

- The report page no longer gives an empty reason ("The reason: ."), and a sentence that sends you to
  a table or a section names one that is on the page. Films of Z-stacks saved as one file per time
  point say that they are not followed over time.
- A repeat that differs only because of images that are already named is no longer bold, marked with
  a warning sign or listed as "flagged: yes". The warning sign of a mask tab comes only from the
  findings of that section, and the map of all images opens on the channel in which the first image
  named is shown.
- The saturation table starts with the image its sentence names. A check that was not made shows no
  "flagged: 0 images".
- The page says where the brightness is a sum of slices and that the objects of a film are added up
  over its time points. Lengths are in µm, an axis without a name is shown as `?`, and the
  codes of warnings are out of the explanations.
- Every graph of values starts at 0, the measures such as the Otsu threshold too (not a log scale).
- A check that found nothing always reads **Nothing found** (before, sometimes "Nothing to check").

## v0.13.0a1 (2027-01-01)

An alpha, for testing with the other bricks. The report page asks 18 questions about your images and flags what to check. `report_findings.json` has version 2: programs that read it need their update to this version. No histogram, normalization or image quality value changes, and no dependency pin. Not run for this alpha: the notebooks by hand in Google Colab, in JupyterLab and with Cellpose on a graphics card.

### Added

- `prepare_open_image(planes, masks, pixel_size, name, output)` saves the image open in a viewer, with
  its masks, as a run folder of one image that states no condition or repeat, and
  `prepare_folder(images, masks, answers, output, check)` checks a folder of images without writing
  anything, then makes its run folder. Both are for programs with a small window; what cannot be
  used is refused with a sentence to show (`workflow.NotPrepared`), and nothing is written over.
- `declare-masks --change-type` (`change_type=True` in Python) corrects a mask type that was declared
  with the wrong representation, for example `binary` for masks with one number per object. Without
  it such a declaration is still refused, and the refusal prints the command. The earlier run and
  mask check are not used until `run` and `masks` ran again.
- A `FieldSession` (experimental) opened with a `fields_folder` tells at once what is wrong with each
  new image: saturated, blank, far brighter or dimmer than the images of its condition and repeat so
  far, channels that look swapped, few whole outlines, many outlines without a partner. The checks and
  limits are those of a normal run. No image is dropped for a message, and a session opened again
  gives the same messages.
- Settings section `[live]`: limits of your own that leave out poor images automatically during an
  acquisition. All are off unless you set them, and each image left out is recorded with the value
  measured and the limit.
- A `FieldSession` says at its start when your `[live]` settings name channels but set no limit, so that
  nothing is left out, and when the experiment has Z-stacks, which the limits never leave out.
- `field_session.FieldSession` (experimental) registers the images of an experiment one after another
  while they are acquired. The runs and refusals are those of `register_field`; the description and
  each image are read once, so it is faster. The source of each mask is said at the start: your
  masks folder, or Cellpose. A field taken again under the same name is refused while the mask that
  Cellpose made of the earlier image is there (`mask_already_there`).
- `pass_findings_on(inputs, folder, brick)` writes the list of problems to solve first (`report_findings.json`) of an
  opened run into a program's own output folder, for the programs that read this output. A run without a readable
  list gives one warning and no file.
- The report page: every picture and plot has one panel "Legend": how to read it, what it assumes, and
  a text for a figure legend (what a point is, n, colours, display range, scale bar, no test made).
- The report page: the same small links everywhere. PDF and PNG for a picture (now with its scale bar,
  channel and numbers), also SVG and Data (CSV) for a plot, Data (CSV) under every table. Plots can be
  enlarged.
- New checks of single images: the same pixels in another file (saved again, turned or mirrored),
  the same field imaged twice (also moved, turned, or with only a part in common; images of one
  pixel size are compared by the bright spots of one stain, chosen from images spread over the run;
  a run that adds images compares them with the earlier ones, by the spots the report keeps), images
  and repeats less sharp than the others, images unlike the others in several questions, two
  channels exchanged in one image, and an unusual number or share of cut outlines. An image with
  several channels is named as less sharp when two channels or more are; one less sharp in a single
  channel is listed in Details. Each check says how many images it looked at and why others were
  left out of it. The run's report has a new field, `images_twice`. Images are compared by a spread
  that is never smaller than the usual one of the run's groups, as that of a few images is badly
  known. In the only group of a run, with fewer than 10 images, what stands out is listed and is no
  finding.
- **The report page checks the slices of kept Z-stacks**: slices that are suddenly dark, a first or last slice that still
  has much signal, signal that grows or fades with depth, and slices with pixels cut off at the highest value or at
  0. A figure shows the signal through the slices, or every slice at every time point.
- **The report page checks how films move**: films whose picture slides away from its first time point, and time
  points that are exact copies of an earlier one, for films of planes and of Z-stacks.
- **Brightness in the order of imaging**: when the files hold the time they were taken, repeats whose brightness
  follows the order are named. The times are in `discovery_report.json` (`acquisition_times`).
- Five limits for these checks, in the settings file, on the command line and in the notebook: `dark_slice_limit`,
  `stack_end_limit`, `depth_change_fold_limit`, `film_move_limit` and `imaging_order_fold_limit`.
- **Z-stacks are checked like plane images where their sum allows it**: in a run of kept Z-stacks only, all with the same number of slices, the light, the
  brightness of repeats and conditions, images unlike the others and the same field imaged twice are checked on the
  sum of the slices. The focus is not: a sum hides a blur. The Z-stacks named are shown beside a typical one, as
  maximum projections.

### Changed

- The registration guide says which programs come after preprocessing, and that someone who registers a dataset for another person asks them for the facts and the control.
- The report says that the cells may be missing too where many nuclei have no outline (and the same for
  any two masks that belong together), also when the cells have no warning of their own.
- Documentation shortened and merged: the user guide is now a reference (routes, folder rules, supported
  images, Cellpose, message codes), the plan is a decision ledger, and finished plans were removed.
- Every section of the report page is a question with a short answer, its figure or table, and a
  fold with how to read it and what it assumes. The page warns and explains, and no longer says
  "do not compare". It uses one word for one thing: "film" and "slice".
- The run's warnings on single images and channels are listed once, in the section on them.
- Tables: a column is wide only for long texts and an empty cell says "none". A table of more than
  20 rows is folded; the line to click names its columns and the number of rows.
- The channel check, its warnings and its limits say "well or dish" instead of "unit".
- The words of the warnings are in the text bank (`report_text/warnings.toml`), one source for the
  report, the command line and the notebook. Codes and what triggers them are unchanged; a few
  texts are softer, such as the one on a saturated stain.
- The report page has small download links: "PNG" under a picture, "PNG" and "SVG" under a plot,
  and "Data (CSV)" where the run wrote the table (`image_qc.csv`, `experiment_design.csv`).
- The report page: the first card is shorter; what was found and the masks in numbers are in a fold.
  Plots of intensity start at 0, name the conditions of their curves and say what their axis shows;
  the patterns of the light stand side by side.
- The report page lists the things to look at once, under "Before you analyse", now with numbers. The
  end of that list says which of them can look like a difference between conditions. "What was
  checked?" keeps what was checked and links to the list.
- One problem can give several cards on the report page, such as a copied image whose mask then does
  not fit. A card that may come from another one now stands after it, with a link and the images or
  masks concerned. Every card stays.
- **The report page asks 18 questions, in the order you would check an experiment.** Each has a mark
  (nothing found, please check, checked in part, or not checked), a short answer, at most one figure, what
  to do when something was found, and what the answer assumes. Everything else is in its Details. The side
  menu, "What should I look at first?" and "What was not checked?" come from the same table of questions.
- An image that a check names is shown beside a typical one of its repeat, the same way in every section.
- The parts "What was checked?" and "Can conditions be compared?" are gone: each finding is in the section
  of its question. A run in which no control is marked now has a note in the first section.
- "Are my repeats and conditions imaged alike?" shows a map: each repeat against the others of its condition,
  in brightness, background, focus, unevenness, amount of stain and texture, for each channel.
- With no uneven light found, the page still shows the average image with the darkest corner; the run's report
  (`discovery_report.json`, `illumination`) then holds that one picture.
- A mask without any outline in some of the images, while others have outlines, is a warning with these images.
- A brightness difference between repeats names the repeat that stands apart: the one furthest, as a ratio, from the
  middle of the other repeats, brighter or dimmer. With two repeats, or when conditions disagree, none is named. The
  same repeat apart in several channels is one finding.
- The details of a section are at most about three screens in the largest test run: long tables scroll in a
  box, values of every image and measures for image analysts are in folds, and masks and channels are in tabs.
- The tab with the first warning is open, and tabs with a warning are marked.
- Images a check names share the grey range of a typical image of their channel, so one very bright image no
  longer makes the others dark; under small pictures only the file and what stands out are written.
- The average image of the light has the brightness of each corner written on it.
- An image unlike the others is listed after the findings on light, focus, channels, repeats and masks, and
  the page says that a gap or few cells is the most frequent reason. The ratio is that of the channel named.
- Outlines that cover almost the whole image are a note, no longer a warning that the mask may not match.
- A channel that was not compared is never "as expected", and one that differs in a whole repeat is
  explained by that repeat also when it is the brightest one.
- The section on light shows and names the darkest finding, a shadow or a corner.
- Two images that share only a part of a field have the edge of the other drawn on them.
- Red circles mark only the images that a check names. Saved files each have a name of their own.
- Every tick says what was looked for and not found, in how many images, and what was not looked for. Each such
  sentence is built from the checks that ran: nothing is ticked where nothing was compared, as with one image.
- "What should I look at first?" starts with what no repair changes: one image or one repeat per condition, and a
  channel that some repeats lack. It says how many images no check names.
- Images saved as one file per time point are called time points of a film in the first section, also when the
  name has `frame`.
- When more than half of the images of a repeat would be named, none is, and a note says so. A typical image is
  never one that a check names.
- When wells of one repeat may have exchanged channels, the other wells of that repeat are listed to look at.
- A repeat that differs only by one image that is named already is a note with a link to that image.
- A line "At the microscope" says what to change where the cause can be there.
- The number of repeated slices is in the title of the finding, which is one of the serious ones.
- Questions that cannot be asked of the images (channels of one-channel images, light and focus of colour
  images) have one line in the last list instead of a section.
- Legends say which sample is shown and how many images; the map of the repeats says why a strong colour is not
  named. Values for image analysts are at the end of the details.
- File names that say "projection", "zProject" or "MAX" are read as such: "no saturated pixels" is then said to
  hold for the projection only.
- Films and Z-stacks of different length are named with their numbers ("3 or 5 time points"), also in the table
  of the steps. When every condition has the same mix, the page no longer says that it can look like a difference
  between conditions.
- The text on images that are there twice says that a repetitive staining can also hide a real pair.
- Large experiments keep their pictures: `report.html` may be up to 8 MB, every section shows its first pictures
  before any shows more, and pictures are stored smaller (WebP) before one is left out. Pictures left out are one
  line with their names, never empty places. The notebook shows a copy with smaller pictures of a page over
  5 MB, and says that the file has them at full size.
- `report_findings.json` has version 2: with `others`, it holds every finding the page shows, also those that cannot
  look like a difference between conditions, and the notes. `RunInputs.report_findings()` returns them as `others`.
- A channel that looks different in more than half of the wells or dishes is said not to be judged: its usual look is
  not known.
- A film whose brightness changes 2-fold or more, but not steadily, has a note. The section says how large the largest
  change is, and at which time points. Up to three named films have a number at their line, and the axis says the time
  step.
- Plots with too many images to draw show each repeat as a summary (lowest to highest value, the middle half, the
  middle value) with the images that a check names, instead of a few points or none.
- The advice of findings that may come from another one starts with a link to it. The same reason is written once, with
  the conditions where it holds.
- Legends can be used in a manuscript as they are: what is shown, sample, channel, slice, scale bar, grey range and
  number.
- PDFs of plots keep letters of 6 pt or more, and say their width. The scale bar has a dark outline, on the page and in
  saved pictures.
- Words: "exchanged" for channels, "biological repeat", and the title of a finding instead of its code.
- What was looked for and not found is said verb first and in plain words ("Looked for and not found: exchanged
  channels, and a channel unlike itself in other wells or dishes"), the same way in every section.
- An image is less sharp with under 60 % of the usual fine detail, a whole repeat with under half.
- Colour images that are nearly all tissue, or whose empty glass is not found or not sure, are warnings:
  `nearly_all_tissue`, `no_glass_found`, `glass_not_sure`.
- Masks that lie inside one another in a circle, and separate outlines that all have one number, are findings of the
  section on objects.
- Details: when the folders were confirmed as repeats, what two repeats cannot tell, and how far each channel is
  from the same one in the other wells or dishes.
- Channels that look exchanged and channels unlike themselves are two findings, each with its number of wells or
  dishes. The other wells of a repeat are in question only when half of its wells or more look exchanged; fewer come
  after the findings on whole repeats.
- Short answers stay short with many conditions: three names at most, and the values of each condition in Details.
- A repeat less sharp than the others is named, with its channels.
- The section on films is now called "Are my films good from start to end?". An interrupted run started with an
  earlier version reads its images again.
- The report page starts with a short answer: what the number of repeats allows and how many things
  there are to look at. What was found follows the counts. Figure legends have a title and say what
  one point is, tables of more than 20 rows are folded under "Details", sections say what they
  assume, and the texts use the names given to the masks (Lanes, Cells) or "object" instead of
  "cell".
- The words of the report page are in TOML files (`report_text/`), one per part of the page, no
  longer in the Python code. The page says the same as before.

### Fixed

- `declare-masks --masks` warns at once when a mask type is declared `binary` but its first mask holds
  several values, with the command that corrects it. `masks` still checks every mask.
- A misspelt mask type is said to be one: `declare-masks --masks` names the folders the masks folder holds.
  The example ID in the refusal is made from the type's own name, never the ID of another mask type.
- After `declare-masks`, the next commands name the images folder also before the first run, when the output
  folder is the default one beside it. Otherwise a line says that `EXPERIMENT` must be replaced first.
- `check`, `run` and `masks` (and their Python functions) say first that the experiment folder does not exist,
  instead of only that it has no description.
- Masks inside the images folder are answered with "move them out and give them with `--masks`", not with
  "move the images up". The folders are recognised by their names, or because they repeat the images' folders.
- An image with another number of channels than described is answered with what to do on the command line:
  export it again, or leave it out with the `--exclude` option, which is printed.
- `check` reports what the headers already show and `run` would stop on: an image with another number of
  channels, and an acquisition whose images are all damaged or excluded. It says that damaged pixels are only
  found when `run` reads them. The refusal of such an acquisition names its images and the way out.
- When the first image is damaged before `describe`, only that image is named. The channel names are then taken
  from the first image that can be read, so the good images are no longer said to contradict the list.
- `describe` warns when a name given with `--channels` is nearly, but not exactly, a channel name in the image
  headers, for example `Mitoo` for `Mito`. Names of your own give no warning.
- `describe` lists its open questions under the command-line options that answer them; the notebook comes second.
- The guide says into which folder to go after `example --output example`, and what to change for that data. The
  guide and the report page say that the control is marked in the notebook or Python, not on the command line.
- The report page said that each point or curve is one biological repeat also where nobody described
  the repeats, and "nothing to look at" also where some checks were not made.
- The report page: circles around flagged images are red, as their legend says (they were purple).
- The report page: a click on the head of a table sorts numbers with a thousands comma, and names that
  begin with a date, in the right order.
- The report page: the image quality plots count slices and time points from 1, as the rest of the page.
- A run no longer stops when the middle number of images per condition and repeat is not a whole number,
  such as 2.5, and the numbers of images differ strongly.
- A run that reads no image again keeps what the earlier run could compare in its search for images that are
  there twice.
- Plots with many repeats or conditions: the names no longer lie over each other. They stand upright where they are
  close, and a plot that is too narrow for them is scrolled sideways. The axis of values has a number at 1, 2 and
  5, or at every digit when the values are close.
- Advice to look at a maximum projection is given only where it holds: not for transmitted light, uneven light or
  the focus of a slice.
- The colours of the corners in the map of the light follow the limit of the check.
- The typical image beside an image that a check names is always of the repeat that its caption says.
- A difference between repeats is linked to a named image only when it is gone without that image, in the same channel.
- The picture of outlines moves to the nearest object when the middle of the image holds none.
- The tables of the report no longer give pixel sizes with 15 digits, or 177 file names in one line.
- The page of a run with about 2,000 images keeps its plots: long tables have fewer rows, and large plots show each
  repeat as a summary, instead of no plot at all. It is also made much faster.
- A channel unlike itself in some wells or dishes is on the page also when the difference between repeats that would
  explain it is made by one named image.
- Colour images: a signal cut off at 0 is no longer given as looked for.
- Pictures of the page are loaded at once, so none is blank while scrolling.
- `report_findings.json`: the sentences on what was not checked end with one full stop and name no part of the page.
- The legend of the images of each repeat named a line for the mean also where no line was drawn.

## v0.12.1 (2026-12-30)

Repairs only: the report page's mask pictures (PR #988) and the memory tests with NumPy 2.6.0 (PR #984). No number, file format or dependency pin changes.

### Fixed

- The report page could show a picture of one mask under the name of another mask, or a picture of
  one condition under the name of another condition, in the card "See whether the masks follow the
  image". This happened when an image differed a little from the others of its repeat, or in a film
  saved as one file per time point with a dark time point. Only pictures and their captions were
  wrong: no number was affected.
- The memory tests pass with NumPy 2.6.0 again. It loads `pytest` wherever that is installed, which these tests took
  for a sign that they did not measure in a fresh process. The package itself is unchanged.

## v0.12.0 (2026-12-27)

### Added

- **Example data.** `morphobricks-preprocessing example --output FOLDER` (Python: `write_example(folder)`) writes 12
  small public Cell Painting images with cell and nucleus masks: 2 conditions, 3 paired biological repeats, 2 wells of
  each. They come with the package (6 MB), so nothing is downloaded. Source and licence (CC0 1.0) are in the example's
  README and on the page `docs/advanced/example-data.md`.
- `refusal_text(refusal)`: a refusal's JSON object as text a person reads, what is wrong and then how to
  fix it. Every program prints it on stderr before the JSON object, which stays the last line (Spec ADR 0007).
- **Z-stacks can be kept as 3-D volumes.** `check` and `run` take `--keep-z-stacks` (Python:
  `RunMode(keep_z_stacks=True)`; also in the notebook) for TIFF, OME-TIFF and OME-Zarr. `RunInputs`
  then gives one plane by `z`, the whole volume and 3-D masks. Stacks and plane images can be in one
  run (warning `W_MIXED_PLANES_AND_VOLUMES`). `convert --project` still makes 2-D copies. There is no
  default: without a choice, `check` and `run` stop with `z_stacks_not_chosen` (before:
  `z_stack_not_supported`). No histogram, normalization or quality measure is computed for a volume,
  and a program that analyses only planes refuses the run
  ([Z-stacks: keep them or project them](docs/advanced/calibration-and-conversion.md#z-stacks-keep-them-or-project-them)).
- **New folders in an experiment.** Give the `describe` command that described the experiment again:
  it adds the wells, conditions or days that joined since and keeps every published answer.
  `--planned control/day2/A01` names folders before their images exist.
- **Experimental, for analysis during acquisition:** `workflow.register_field` registers one new
  image of a described experiment, with its masks if you name them (`masks=["Cells"]`), and
  `field_segment.FieldSegmenter` makes its masks with the recorded Cellpose settings.
- **Axis roles by hand in more places.** `check --axes`, `validate_dataset(axes=...)`,
  `describe --axes` and `FastStatements(axes=...)` take the roles as `run --axes` does;
  `convert --mask-axes TYPE=ROLES` states those of masks; `describe` takes `--missing-as-singleton`.
- **Numbered tissue cores (optional).** `convert-mask --to-cores NEW_ID` gives each separate piece of a
  tissue mask of at least 0.05 mm² (`--smallest-core-mm2`) its own number, in a new mask. Check the
  number of cores: large dirt gets a number too. Not tried on a real tissue microarray.
- **The mask step resumes** after an interruption or when masks were added or changed: only the images
  concerned are read again. The counts are kept in the hidden folder `.mask_scan`.
- **A new report page (`report.html`).** It starts with the experiment (images, channels, repeats,
  outlines per image) and what to solve before you compare, draws each mask on the channel it follows
  best, and says what was not checked. New checks: uneven light and fixed shadows, imaging settings
  that differ between conditions, outlines that match no channel, weak signal cut off at 0, the
  highest value of a 10-, 12- or 14-bit camera, the same image under two names, dark time points and
  films that grow or fade, copied slices and objects cut by the first or last slice of a Z-stack, and
  missing controls. Several limits are provisional. It is made faster, and leaves out pictures to
  stay within the 5 MB a notebook shows.
- `report_findings.json` holds the list of what to solve first as data;
  `RunInputs.report_findings()` reads it.
- **The limits of the report page are settings:** from which size an image stands out
  (`--image-fold-limit`, 2-fold by default) and 14 others, on the command line, in a settings file, in
  Python (`report_limits.ReportLimits`) and in the notebook. They change the report and its list,
  never a measured value.
- **New warnings:** `saturated_signal` (more than 5 % of an image channel's signal is at the highest
  value), `tissue_mostly_lost` (an H&E image with less than half the tissue of the others of its
  repeat), `different_z_steps` (Z steps that differ by more than 1 %), and
  `channel_order_differs_from_header` (the image headers name the listed channels in another order).
- **For programs that read a run in Python:**
  - `edge_distances`, `path_lengths` and `project_stack`: distances to the object's edge, shortest
    paths inside objects, and a Z projection for arrays with the arithmetic of `convert --project`;
  - `image_at_fault(error)`: whether an error is the image's fault or the computer's;
  - `process_memory` and `workers_within_memory`: the memory a process may use, containers and
    cluster jobs included, and how many images fit in it at once;
  - `pixel_shapes.pixel_shape` and `fov_calibration`: one rule for square pixels and one reader of
    pixel sizes; `missing_pixel_size_message`;
  - `RunInputs.fit_scaling` takes the scope `plane`, channels that only some images have and a choice
    of groups; `RunInputs.open(..., progress=...)` tells what is being checked;
    `RunInputs.check_consumer_file(package)` checks a run against the program's own declaration;
    `RunInputs.mask_read_memory` gives the memory a mask needs; `WindowMap.cancel()` stops a
    `map_windows`;
  - settings of a program: a setting can be `required` when a list `contains` a value, or
    `must_give`; `format = "parquet"` and `design = "paired"` can be declared as defaults;
    `EntryResult.defaults_text()` lists the defaults a run used; the names a program needs to refuse a
    setting are exported by the package; `entry_identity` is public;
  - `make_clean_run` also writes `binary` and `parent_labels` masks.

### Changed

- **Run folders of 0.11 and earlier are refused: run preprocessing again** (the run manifest is now
  version 8). `morphobricks.toml` is kept. State the axes, masks, excluded images and changed settings
  again: they are not taken from the old run, and every image is computed again.
- **One damaged image no longer stops a run.** `check` and `run` leave it out and name it
  (`damaged_images_left_out`); the report, the manifest (`damaged_images`) and `RunResult.damaged`
  list it, and `run` ends with exit code 3. It is missing from the results, never counted as an image
  without objects, and tried again in the next run. An error of the computer, an image that changed
  during the run, and an experiment without one readable image still stop. `convert` still refuses a
  damaged image.
- **A new rule for H&E tissue masks, `he_tissue_v3`.** It finds the bare glass of each image and
  keeps everything darker, nuclei, red blood cells and pale stroma included, which the earlier rules
  left out in part. Do not compare tissue areas between the rules: make the masks of a study again,
  under a new mask ID. If you measure fibres between the nuclei, give your own region mask. The
  masks are written faster, and ordinary whole slides fit the default memory limit. What the rule
  cannot do, such as images without bare glass, is in [Masks](docs/advanced/masks.md).
- **H&E images are compared on their tissue, not on the bare glass** (`image_intensity_outlier`,
  `repeat_intensity_shift`), and are no longer named `saturated_image`. Do not compare these warnings
  with those of an earlier version.
- **Masks are checked by content.** A mask rewritten after the run, also with the same size and time,
  is refused with `RUN_FOLDER_STALE`, which first says to find out why the file changed. If the change
  was intended, run preprocessing again, then the masks step. Runs made with content verification off
  are not compared this way.
- **Links and mounted disks are followed.** A link that leads out of the experiment or masks folder
  is now a warning (`link_outside_folder`), and a mounted disk inside it is read like any other
  folder. Both are still refused where masks are written.
- **Settings files may leave out every setting that has a default**, in every program that reads its
  settings through this package. The default is used and recorded as such. A setting without a default
  and a `"<CHOOSE: ...>"` left in the file are still refused, and an unknown name too: the message
  lists the known names.
- By default, small images (fewer than 4 million values) are read one at a time, which was faster.
  Choose with `--workers` or `--max-ram`. The results are the same.
- **Less memory:** 1,000 three-channel 16-bit images took 0.9 GB instead of 6.8 GB; large TIFF and
  OME-Zarr planes are planned near what they use, so more are read whole. In `image_qc.csv` the last
  digits of some 32-bit images can change for that reason, and `otsu_separation` no longer depends on
  the number of processors (last digits, planes with more than 8,192 occupied bins).
- **Faster:** the channel check of plates, opening the run of a large experiment, the mask step with
  several mask types, and repeated work in the notebook. A run hashes each new image once less; an
  image that changes during the run is still refused before anything is published.
- `RunInputs.read_mask`, `read_objects`, `binary_to_instances`, `classes_to_binary` and
  `convert-mask` refuse, before reading, a mask that needs more memory than the limit you give.
  Without a limit nothing changes.
- A projection of images that have 3-D masks is no longer refused: the images are projected, and
  `projection_masks_3d` says that the masks were not.
- X and Y pixel sizes count as square when they differ by at most 0.1 % of the larger one (before: of
  their mean).
- `FolderRename` of a repeat names its condition by the old folder, also when the condition is renamed
  in the same call.
- Cellpose records (`segmentation_record.json`) are version 2 and name the masks' `purpose`. Records of
  0.11 are refused: existing masks can be used, but add new ones under a new mask type.
- PNG previews have the same pixels in other bytes.
- A package file edited by hand after installation is no longer noticed; editable installs and
  packages replaced while Python runs still are.
- Consumer discovery uses Python's own `importlib.metadata`; it no longer looks into zip archives or
  `*.egg` folders.
- Requires morphobricks-normalization 0.13. Python 3.11 to 3.14 is supported.

### Fixed

- Messages that every program shares now say what to do: a mask or channel that no image has is answered
  with the names the images do have; a run without masks says so, with the three commands that add them; a
  mask that was not checked is answered with the command of the check; images that lack dimensions of the
  others bring the hint to move masks out of the experiment folder.
- **A stack that lost its last planes is refused.** A TIFF cut off between two planes could open as a
  complete, shorter stack and be measured. Every incomplete TIFF is now named as damaged, with the
  advice to copy it again; before, some ended in a Python error. Check results made from interrupted
  copies.
- **`check` and `run` give the same answer** in more cases: images whose dimensions are arranged
  differently, axes without a role, masks with another number of time points or slices than their
  image, and images too large for the memory limit. `check` passed them and `run` refused.
- **The commands printed by `describe`, `check` and `convert` work when pasted:** they carry the
  axis roles you named, values that start with a dash, and quotes on Windows.
- `describe --publish`: repeating the same command succeeds; `--exclude IMAGE` publishes when the
  folder holds other images; a path that ends in `/` is accepted.
- A large image refused for its memory now comes with the `convert --store ome-zarr` command that
  helps. `convert` needs less memory, copies 64-bit integers, and keeps the name of an image's single
  channel. A folder of copies made before 0.12.0 is accepted when only that name differs and no
  image was added.
- `masks` after editing masks without running preprocessing again stops and gives the commands to
  run; before, it said that the masks could be used.
- `A_MASK_UNCHECKED` also says what to do when the masks folder was moved without the experiment.
- OME-Zarr masks placed in the masks folder are named as not read there, with what to do.
- An image saved again while the run writes its report is refused (`source_changed_during_run`).
- Regular frame times are no longer called uneven because of rounding, at exactly 1 %.
- Notebook: a folder changed from colour to separate channels must have its channels confirmed; a
  folder whose image type differs from the channel list stops the save instead of being dropped;
  **Yes, remove** answers only the question it was shown; a restart is no longer asked for when only
  the spelling of a version differs.
- Python: `publish_draft` refuses a draft with a folder whose channels nobody confirmed; a condition
  and its repeats can be renamed together.
- `run` says how many images were not compared with others, and why, instead of "no intensity
  warnings".
- Reading an image in blocks stays within the memory limit, also for compressed TIFF and OME-Zarr.
- In a container or cluster job, the disk cache no longer counts as used memory.
- A result file open in another program, a path too long for Windows, and Ctrl+C give one message, not
  a traceback.
- Files are never written through a symbolic link whose target does not exist.
- Cellpose: a finished time-lapse mask waits for another writer instead of being thrown away, and
  unfinished masks left by a killed run are listed.
- `report.html` hides the whole of a private path that contains spaces.
- Consumer discovery: old metadata of the same name can no longer hide the installed package.

### Removed

- **H&E tissue rules `he_tissue_v1` and `he_tissue_v2`.** Masks made with them by 0.11 are still
  read, but new ones need a new mask ID. Lines of `mask_lineage.jsonl` written by 0.10 are refused,
  with how to make the mask again.
- The notebook pages `channels_step`, `masks_step` and `check_save_step`, which no notebook
  showed; `steps()` shows the seven steps as before.
- Python names: `RunManifest.intensity_defaulted`, `RunManifest.to_dict()` for a run older than
  version 8, `FileEntry.same_source`, `AxisMapping.plane_roles`, `DesignTable.missing_conditions`,
  `MountCheck.on_other_device`, `mask_rules.stale_check_message`,
  `mask_representation.predates_value_rule` and `written_by_older_version`,
  `physical_check.layout_groups` and `LayoutGroup`, `zarr_missing.check_missing_chunks` (use
  `chunk_warnings(image_chunks(...))`), `description_read.read_structure` (use
  `read_description_bytes`), `he_tissue_reuse.same_computation` (use `differences`),
  `run.phases.progress_text` and a few unused constants.
- Internal submodules: `consumer_files`, `consumer_finders`,
  `consumer_inventory`, `intensity_defaults`, `jpeg_stream`, `notebook_channels_rows`,
  `notebook_strict_draft`, `report_view`, `segmentation_cellpose_guard` and `strict_draft`.
- The warning `mounted_folder` for folders that are only read, and the removal of `.morphobricks-conversion.partial`, a work folder
  left by a conversion of an old release.

## v0.11.3 (2026-12-21)

Patch release: a run moved or copied together with its masks keeps its mask checks (v0.11.2
had left them `not yet checked`). See the entry below.

### Fixed

- A whole experiment moved or copied together with its masks folder (to another disk, to
  Colab) keeps its mask checks again: a recorded check counts when the masks folder sits,
  relative to the experiment folder read now, where the recorded one sat relative to the
  recorded experiment, and the files' fingerprints match the recorded ones (owner, 21 December
  2026). v0.11.2's strict relocation trust (jf-B1) had left such masks `not yet checked`, so
  CellPatcher refused them with `A_MASK_UNCHECKED`. A masks folder given anywhere else still
  stays `not yet checked`, and changed files and links leading outside the folder are still
  refused (`mask_representation.trusted_folder`).

## v0.11.2 (2026-12-20)

Patch release: hardening fixes from external review of v0.11.1 (notebook check limits, OME frame
times, links in the masks folder, recorded mask checks, consumer discovery metadata, the
inspection folder's clean-up). See the entries below.

### Fixed

- **The notebook never raises when the output folder changes over an out-of-range check limit
  (ChatGPT jh-B1, jk-S1).** The saved limits are shown through `IntensityPanel.use_given`, as the
  settings-file load path does since #771: an out-of-range limit stays shown with its error card.
- **OME frame times: `SizeT` sizes nothing, and a plane without `TheC`, `TheZ` or `TheT` is not
  timed (ChatGPT jj-B1, jj-B2).** A file's `SizeT` of 10^9 no longer builds a billion-item list;
  a missing index (all three are required by the OME schema) is no longer read as 0, which could
  complete a series from malformed metadata and give a wrong frame interval.
- **The conversion helpers' check of an output type's folder refuses links (ChatGPT jf-B2),**
  as the two other listings of `unrecorded.py` do: a link added since the run opened could lead
  conversion out of the masks folder. A link loop in the masks folder now stops a tissue-mask
  step that reuses a mask too.
- **A recorded mask check counts only when its folder, the run's recorded masks folder and the
  folder the masks are read from agree (ChatGPT jf-B1; owner: strict relocation trust).** At the
  four consumer gates (`mask_check_status`, `require_checked`, `resolve_request`, the conversion
  helpers), a masks folder given as `masks_root=` elsewhere leaves its masks `not yet checked`
  (`A_MASK_UNCHECKED`), even for a same-bytes copy: a run whose masks folder moved is opened
  with `masks_root=`, but its masks are read only after preprocessing is run again.
- **Consumer discovery: a malformed `METADATA` header line is "malformed distribution metadata"
  (ChatGPT ji-B3).** A field name that Python's email parser does not read as one (`Bad Key:`,
  non-ASCII, control characters) ends Python's headers, so no `Name` or `Version` after it is
  taken as an identity; a `Name` or `Version` ending in white space (which Python keeps) is
  refused too. Folded identity headers and lines that are not `Key: value` are now this same
  refusal rather than an unknown source.
- **Consumer discovery imports nothing while it reads a ZIP root (ChatGPT ji-B1).** The CP437
  codec, which `zipfile` looks up for member names, is looked up when `consumer_metadata` is
  imported, so a first lookup during a scan no longer calls `sys.meta_path` finders.
- **No user file named `.inspection.json.*.tmp` is deleted (ChatGPT io IO2).** The inspection
  folder's pending-image clean-up removed every file of that name; `write_text_atomic` already
  removes the temporary file it makes, and other such files are kept and ignored as dot-files.

## v0.11.1 (2026-12-20)

Patch release: follow-ups to v0.11.0 from external review (consumer discovery, the repeat check,
mask folder identity, partial OME frame times, a newer run refused under the output folder's lock,
v0.11.0 mask checks that name no folder are checked again), public Z-stack test data (opt-in), OME-
Zarr memory figures stated as estimates, and the pin of morphobricks-normalization v0.12.1. See the
entries below.

### Added

- **Public Z-stack test data, pinned and fetched on demand (Z-stack plan step Z7).**
  `tools/public_volumes.py` (standard library only) fetches IDR idr0062A/6001240, BBBC050 and the
  OME sample tubhiswt-4D (about 315 MB) into a cache folder, each file checked against its pinned
  size and SHA-256; a difference stops the fetch and keeps nothing, and archives are unpacked
  once, refusing members outside their folder. `tests/test_public_volumes.py` runs on them only
  when `MORPHOBRICKS_PUBLIC_VOLUMES` names the cache (Colab or a workstation): it pins what the
  headers give and, with the description gate still closed, that every stack is refused by name.
  BBBC050's Z step is per group (1.75 µm `train`, 2.0 µm `test`; `bbbc050_z_um`). Nothing is
  committed and local CI does not download. See
  [docs/developer/testing/public-volumes.md](docs/developer/testing/public-volumes.md).
- **The time between frames is reported, and differences are flagged without stopping the run
  (#749; owner request of 17 December 2026).** For every image read with a T role, the report
  gives the time between frames as the metadata record it (OME `TimeIncrement`, ImageJ
  `finterval`, the OME-Zarr scale of the t axis), where it comes from, and, for an OME-TIFF with
  `Plane` `DeltaT`, whether the frames are regular (their shortest, mean and longest spacing; the
  mean is the time between frames when no step is stated). An image without a recorded time is
  said plainly, never guessed and never compared; single-frame images have none. `check` and
  `run` warn `different_frame_intervals` when images of one condition (naming the repeat
  folders of each time) or conditions differ by more than 1 % of the larger time (a fixed,
  recorded constant); the run goes on. A time-lapse where only some images record a time is the
  warning `missing_frame_interval`; where none does, only a report line. Frames are regular when
  every step is within 5 % of the mean step (recorded as `regularity_tolerance`); irregular
  frames and a stated step that differs from the mean `DeltaT` by more than 1 % are report lines
  (owner answers of 18 December 2026). `frame_intervals` in `discovery_report.json` (only when some image has a T role), a line
  of `discovery_report.txt` and a table of *The data* in `report.html`.
- **Cellpose segments time-lapses, one time point at a time (#744).** `workflow.segment_dataset`
  and the two Cellpose notebooks refused every image with more than one time point, although the
  run and the mask step accept time-lapses. Each time point is now segmented on its own and
  written as one plane of the image's mask: one `int32` TIFF page per time point, axes named
  `TYX`, so `register_masks`, the rerun and `validate_masks` need no `mask_axes`. The planes are
  segmented and compressed one at a time (one plane in memory, whatever the number of time
  points), into a temporary file finished before the type's write lock is taken; the image is
  recorded once all its planes are written, so a stopped batch starts it again from its first
  time point. Labels are not linked across time points (not tracks); the record's entry says so
  in its `message`, with the number of time points (`record_version` stays 1).
  `segment_dataset` and `run_batch` take `plane_progress(image, done, time points)`; the
  notebooks' progress line names the time point, Preview has a **Time point** field, and *Open
  the run* counts the time-lapses. `write_mask` takes a `(T, Y, X)` array or an iterable of
  planes for a time-lapse. Images with more than one Z plane are still refused, with a message
  that says only Z stacks are unsupported (#438). `segmentation_cellpose` gains
  `z_stack_images` and `time_lapse_images`; the label checks moved to `segmentation_mask_stack`
  (`segmentation_handoff.INT32_MAX` is still there). Contract §15.5.

### Changed

- **morphobricks-normalization is pinned to its release v0.12.1** (commit
  `558731826aa9f887921547f30e0ec6295fafc9e3`, the merge commit the annotated tag v0.12.1 names), in
  the core dependencies and the `he-mask` extra; before, v0.12.0 (`b861476`). v0.12.1 fixes the
  repeat check (equal repeats never warn; the result no longer depends on the order of the files;
  external review fl B1-B3, preprocessing finding fo F6), so saved settings do not reproduce
  v0.12.0's `repeat_intensity_shift` warnings where those changed. The report's table read in
  parts (`histogram_parts`, `histogram_pools`) now uses normalization's public names
  (`content_digest.column_chunk_bytes`, `table_rows.TableCheckState`,
  `table_rows.check_batch_records`, `pooling.merge_counts`) instead of private ones (MorphoBricks
  roadmap GR1), reviewed against v0.12.1 (`REVIEWED_NORMALIZATION`). No output changes.

- **Opening a run of another version says what to do for each case (#751; Spec ADR 0007
  A14a-d).** `RunInputs.open`, `read_manifest` and the histogram table readers give A14's
  `RUN_FOLDER_VERSION` messages, word for word: a newer run manifest, histogram table,
  conversion record or run report says to update first and not to run this preprocessing into
  the folder; an older (or unreadable-version) run manifest or run report says to run again
  into the same folder, the description is kept and everything else must be given again; an
  older histogram table says to run again, the description and settings are kept; an older
  conversion record says to convert the original images again into a new folder. The code,
  `paths`, `reason` and the order of the checks are unchanged; `read_manifest`'s
  `ManifestVersionError` now carries the same text. A corrupt or missing manifest is refused as
  before. Contract §9, §21.1.
- **Breaking (API): `segmentation_cellpose.non_2d_images` is removed (#744).** It listed the
  images with Z or T above 1, which the hand-off no longer refuses together. Use
  `z_stack_images` (still refused) and `time_lapse_images` (segmented one time point at a time).

### Fixed

- **Documentation: the OME-Zarr read plans are estimates, not upper bounds (owner, 19 December
  2026; ChatGPT review fd of #690).** The contract said the plan of an OME-Zarr plane read
  without a histogram (`planes.read_plane`, whole or as a reduced preview) "bounds the read's
  traced peak", and that sharded windows "stay within their plans". The plans are estimates
  that held for the stores measured; they do not yet count a sharded array's whole shard index
  (read in full by zarr, for every inner chunk of the shard), a preview's list of block ranges,
  unmeasured codec pipelines (or ones that turn off partial shard reads) and memory outside
  Python's allocators. The text now says so and names the tracked overshoots (#692, #721, #743)
  and the over-estimate (#693). Planning those terms is later work. No code or value changes.
  Contract §9.1; `window_memory` docstring.
- **Two follow-ups of the independent reviews of #766 and #767.** Loading given settings into the
  notebook no longer raises while a check-limit box holds an out-of-range value: the given limits
  are shown (`IntensityPanel.use_given`) and the error card is shown or cleared for the boxes as
  they are. A mask step on a masks folder other than the run recorded (warning
  `mask_status_not_recorded`) no longer writes `mask_relationships.json` into the run's output
  folder, where the report generation would have kept the other folder's relationships; the
  warning now says so.
- **Partial OME frame times are no longer reported as a regular interval (ip-B2, #753).**
  `plane_steps` subtracted neighbouring `TheT` times that were present, so SizeT=3 with times at
  T=0 and T=2 only gave 20 s "regular" for what is a two-frame span, a repeated `TheT` kept the
  last time, and times that went backwards gave a positive mean. The frame times now count only
  when every one of the `SizeT` frames has exactly one time and the times strictly increase;
  otherwise the image has no `Plane` `DeltaT` interval (the stated `TimeIncrement`, if any, is
  unchanged). Nothing is divided by an index gap or estimated.
- **Consumer discovery closes the gaps of ChatGPT review fc (v0.11.1).** An `.egg` alias of
  an ordinary folder or archive on `sys.path` is searched as Python searches it (its
  `EGG-INFO` is read and refused as an unsupported source), in any order of aliases (B1).
  `METADATA` headers are matched without regard to case, first kept, lines split at `\r`/`\n`
  only; a malformed name or a missing name or version is "malformed distribution metadata"
  (a version's syntax is not checked), never an invented identity, and a
  `*.dist-info` folder whose names disagree makes its folder name ambiguous too (B2). An
  unsupported `sys.path` entry is compared by identity only and a class name that is not text
  is never formatted, and a failed discovery reads its exception only through stored values,
  so none of these runs foreign code; the path list is read once (B3). A
  `RECORD` is one row per line with strict quoting, real digests (43 characters for `sha256`)
  and decimal sizes (leading zeros allowed) (M1). An incomplete search verifies no
  `[snapshot]`; a bundle path the system cannot open is an unreadable bundle, and a failed
  discovery keeps the declared bundles named and unavailable, never "not found" (M2). A
  `display_name` of spaces only is refused by the file, as the record refuses it, and
  `request_from` refuses a mapping of bundles (M3). Deferred, stated in the contract: carrying
  the checked file identity into the read and holding the root open (B5, B6).

- **A run made by a newer preprocessing is refused again under the output folder's lock, on
  every write (ChatGPT ip-B1, Spec ADR 0007 A14).** The newer-run refusal was checked only
  before the lock (`run`, its plan, `prepare_mask_step`), so a mask step prepared before a newer
  run was published, or a newer run published between that check and the lock, could write
  over it. `output_lock` now checks once it holds the lock, before finishing a publication or
  writing anything, and raises `NewerRunRefused` (a `ValueError` carrying the same
  `RUN_FOLDER_VERSION` issue and A14's message). The run, the mask step and the check report
  return that issue as their refusal; publishing a description, saving or publishing a draft,
  `calibration.csv` (`write_calibration`, `update_calibration`), the ignored-mask list and the
  check's header record refuse too. Nothing in the folder changes.

- **The repeat check's limit, provenance, printed ratios and coverage (ChatGPT review fo of
  #699, F1-F4).** F1: the notebook's check settings no longer clamp a limit the command line and
  Python accept: the four limits are plain number boxes checked by normalization's
  `IntensityCheckSettings` (a limit out of its range is refused with its message, never moved
  to a bound), so a recorded or typed fold limit of 150 (or 1.05) is used as it is; each limit
  set from a settings file or an earlier run is kept exactly while its box is unedited, whatever
  the other boxes do (an edited fewest-images box no longer turns a recorded 150 into the
  widget's 100). The "Fewest images" help says it is for the outlier check only.
  (`notebook_plots.REPEAT_FOLD_MIN` is removed; `OUTLIER_LIMIT_MIN`, 0.5, is now the outlier
  box's step, no longer its minimum.) F2: a run whose
  manifest records the intensity limits but not `repeat_fold_limit` (older than the fold
  check) reads it as the default 1.5 as before, but it is no longer taken as the run's recorded
  setting (`RunManifest.intensity_defaulted`, never written), and a report page recomputed for
  such a run says its repeat findings use the current fold-based check, not the original run's.
  F3: a ratio on the report page is rounded so that it never contradicts whether it was named
  (three significant digits or more as needed, never scientific notation; `999.6` with a
  limit of 1000 is no longer printed `1000`), a ratio equal to the limit but for float rounding
  is written `≈` the limit, a ratio past float64 says so, and the limit is shown exactly as
  set (`1.000005`, not `1`). F4: a condition counts as compared only when at least one of its
  channels and measurements has a ratio (two repeats whose channel is blank everywhere, missing
  from one repeat, or not above 0 have none); such a section is "not assessed", never green;
  each measurement without a ratio is listed under *Not assessed* with why; and a named
  difference says in how many conditions it was not assessed. The CLI's own repeat warning
  text and normalization's equal-repeats and near-1-limit edge cases (fo F6, normalization fl
  B1/B2) are normalization's, fixed there and taken by the normalization re-pin.
- **A mask step on another masks folder no longer checks the run's masks (ChatGPT review ix
  B1 of #762).** `mask_representation.json` kept each checked file's path and fingerprint only,
  which a copy of the masks folder keeps: the mask step given that copy wrote its checks into
  the run's output folder, where they counted for the run's own masks (`mask_check_status`, the
  `A_MASK_UNCHECKED` gate of every read and of `resolve_request`, the manifest's and the
  report's mask status), and a file the copy refused could be named against the run's mask of
  the same path. When the step reads another masks folder than the run in the output folder
  recorded, it now leaves `mask_representation.json` as it was, shows none of its refusals on
  the report page (its relationships were already withheld), and returns the new warning
  `mask_status_not_recorded`. Each checked masks-folder file in `mask_representation.json` now
  also names the masks folder it was read from (`folder`, resolved; an additive key, the
  file's `version` stays `"1"`), and counts as checked only when that is the folder the run
  recorded. A status written before v0.11.1 (by v0.11.0) names no folder and is not accepted
  (owner decision, 20 December 2026: no grandfathering): its masks are `not yet checked`, the
  report page says why ("written by an older version"), and the mask step is run once more on
  every existing run. Nothing is raised. Contract §15.2; user guide.
- **Folders that cannot be listed: the follow-ups of #761 (#763).** The conversion helpers'
  check of an output mask type's folder (`convert_mask`, `tissue_mask`'s target) dropped the
  `masks_folder_unreadable` issue, so another tool's masks of that type in a folder it could not
  list were missed; it now raises `MasksFolderUnreadableError` (and `ExperimentFolderUnreadableError`
  for an experiment folder it cannot list). The check of unrecorded files of a later brick
  (`RunInputs.open`) refused only the link issues of the experiment walk, so an experiment
  folder it could not list hid images added after the run; it now raises the new
  `ExperimentFolderUnreadableError` (`code = "unreadable_folder"`, the run's own error). A
  recorded masks folder that is no longer a folder (removed, a file, a link to nothing) was read
  as a folder without masks when the run recorded no masks in it; it now raises
  `MasksFolderNotFoundError` (ChatGPT ix S1). A folder that cannot be listed inside the type
  folder of a mask type `ignored_masks.toml` lists no longer stops `check`, `run` and
  `RunInputs.open`: it can hold only masks the run skips, unless an image folder of the
  experiment has the same name (masks named after the images could be in it), where it is still
  `masks_folder_unreadable`. The folders Windows keeps at a drive's root, `System Volume
  Information` and `$RECYCLE.BIN` (any case), are system folders, skipped like `Thumbs.db`: an
  experiment or masks folder at a drive's root is no longer refused for them. Contract §2, §9.1,
  §15; user guide.
- **The mask step's relationships compare a mask's roles, as its outline does (ChatGPT ix S2).**
  The check that the step's masks are the run's recorded ones compared the recorded header
  letters (`axes`, `IYX` for a plain stack) with the roles the mask is read as (`TYX` when
  stated), so the relationships of a stack with stated axis roles were withheld on a correct
  re-read; both now compare the recorded `roles` (`axes` for a record older than roles),
  through one function (`mask_record.recorded_roles`).
- **An array named `labels` in an OME-Zarr image is malformed label metadata, not "no label
  images" (ChatGPT ix S3).** It was read as an image without labels, so its label images were
  neither checked nor refused; it is now an `NgffError` (`unreadable_mask` at `check`, a refusal
  at `RunInputs.open`). A missing `labels` key is still an image without label images.
- **The report page draws a mask outline only from the masks folder the run recorded (ChatGPT
  review fr F1 of #700).** When the mask step was run on another masks folder, the refreshed page
  refused the mask relationships but could still draw the other folder's mask over the run's
  image, when it had the same relative path and the same fingerprint (size and modification
  time, kept by a copy). A picture's outline is now drawn only when the mask's image, type, path,
  source and roles are the recorded ones and, for a masks-folder mask, its folder is the
  recorded masks folder; otherwise the picture is not shown and the page says "its mask is in
  another masks folder than the one the run recorded". Image previews are unchanged. Contract
  §9.5.

- **A masks folder, or a folder below it, that cannot be listed is an error, never an empty
  folder (ChatGPT review fe B1 of #694; #563).** Listing it (permissions, an I/O error, a
  disconnected drive) used to be logged at debug level only, so its masks were missed without a
  word. `check` and `run` now report the error `masks_folder_unreadable`, naming each such
  folder relative to the masks folder (`.` for the masks folder itself); a 3-D projection
  refuses with `projection_masks_unverified` naming it; and `RunInputs.open` (the check of
  unrecorded masks) raises `MasksFolderUnreadableError` for a folder below the masks folder, as
  it already did for the masks folder given as `masks_root`. Masks in readable folders are still
  found; an empty readable masks folder is still a folder without masks. Contract §9.1, §15,
  §17; user guide.

## v0.11.0 (18 December 2026)

### Added

- **OME-Zarr chunks that are not stored are counted, not read as zeros in silence (#739; owner
  decision of 16 December 2026).** zarr reads such a chunk as the fill value. Writers usually leave
  out empty regions, but a bad copy loses chunks too. `check` and `run` warn `missing_zarr_chunks`,
  naming each image and how many of its chunks are missing; the run goes on. For an image with
  pyramid levels (owner decision of 17 December 2026) the warning counts only the chunks the next
  level stores data for (they may be lost; empty chunks next to data are left out too); the
  others were probably left out as empty and are a line of the report and the run's summary
  (`image_chunks_left_out` in `discovery_report.json`, only then). A level-1 file covering the
  whole array, or the whole level-0 shard, is no sign of data. No chunk data is read. For an OME-Zarr mask
  (label image) the report, `report.html` and the run's summary name the mask and the number
  (`missing_chunks` under `masks` in `discovery_report.json`, only then). Counted from the folder's
  listing only (in a sharded array, whole shard files); remote stores are not counted. A damaged
  chunk is still refused (#735).
- **The shared rendering code can draw any image for people to look at (roadmap A4, owner decision
  5 of 15 December 2026).** `inspection_display` marks pixels without a number in magenta and
  counts them, says when an image is flat, shows a part of a plane, gives compared pictures one
  range and outlines masks without averaging them. The report page is the first to use it.
  Averages of whole-number images are computed faster, with the same result bit for bit. The
  files in `inspection/` are unchanged, byte for byte. Contract §23.1.


- **The report page counts the whole objects of every mask (owner decision D51).** A whole object
  is one the image border does not cut. After the mask step, *Masks* has one line per mask with
  the usual number per image and the share the border cuts; where a typical image has 10 whole
  objects or more, a card ("Know this") names the images with fewer than 10, whose typical value
  is uncertain. It is a count, not a judgement about quality. Binary masks, parent labels and
  masks with depth slices are "not checked". Very small objects count too, and the page says so.
  The counts come from the planes the mask step already reads (`MaskReport.objects`);
  `mask_relationships.json`, the manifest and the tables are unchanged. Contract §9.5, §15.1.
- **The report page has one card about the size of the images, with their areas in µm² (owner
  decision D53 of 15 December 2026).** It replaces up to three cards (`different_sizes`,
  `different_pixel_sizes`, `missing_pixel_size`), which named pixels but not what matters for
  numbers per image: the area shown. The same pixels with another pixel size, the same area with
  other numbers of pixels, and a larger area now read differently. "Please check" when the largest
  area is at least 1.25 times the smallest, else a note. Without every pixel size, the card *Give
  the pixel size* says what is known in pixels, and no area is guessed. The warnings, their codes
  and every file but `report.html` are unchanged; a manifest without image sizes keeps the cards
  it had. Contract §9.5.
- **The tissue-mask pictures now show why pixels are left out (Spec ADR 0015 I1; follow-up of
  #687, owner decision of 15 December 2026).** Beside the six pictures of each image,
  `inspection/` holds the two stain maps the rule was computed from (`stain_hematoxylin.png`,
  `stain_eosin.png`, the rule's limit marked on the scale) and `excluded.png` (nuclei, red blood
  cells and empty space left out of the mask), each with a legend and a caption, in colours that
  colour-blind readers can tell apart. Nine pictures an image, usually 3 to 6 MB. The masks,
  their records and the six earlier pictures are unchanged, byte for byte; `--inspection` and the
  card's **Inspection pictures** switch all nine on or off. Both memory plans count up to 42 MiB
  more with pictures; a tiled plan over the budget now also names more memory, fewer workers and
  `--inspection none`. ADR 0015 I2 and IC4 are not met: `"full"` still writes no full-resolution
  stain map or region (#714). A mask already saved keeps the pictures it has. Contract §15.3, §23.

- **The tissue-mask card has a closed "Advanced" section (#680; owner decision 18 of 15 December
  2026).** **Make an H&E tissue mask** offers the command line's route (`auto` by default),
  memory budget (1 GiB), workers (1) and inspection pictures (`thumbnails`), from the same
  `RouteChoice`, `parse_size` and a now shared `parse_threads`. The budget also reaches the
  preview. A wrong value is refused in the card before anything is read, and a refusal that asks
  for a route or a budget names the card's control, not a flag. Untouched, the call and every
  output file are the same as before (hashes compared on the test images). Contract TM10 note.

- **A default device `cuda` for fiberfeatures in the shared entry (Spec ADR 0002 AR9; owner
  decision of 15 December 2026).** When nobody named a device, `resolve_settings` uses the GPU, or
  `cpu` where the brick's new `cuda_problem` says why it cannot: an `EntryDeviceWarning` and the
  notebook card say so, and the record keeps it (`execution.device_default`). A named device is never replaced. The notebook card offers
  "default (cuda, or cpu without a usable GPU)" and gives no device while it is left there;
  `settings -o` writes that default as a comment. Every other brick's entry is unchanged, and
  fiberfeatures' too until it declares the default. Contract §21.3.
- **`tissue-mask` writes registered masks and their inspection outputs (Spec ADR 0015 I1, I2,
  I3; roadmap B3).** The mask file is compressed (deflate strips of `max(1, 262144 // X)` rows,
  level 6, no predictor; the same pixels), and its
  `mask_lineage.jsonl` line ends with `purpose` `"tissue_region"`; both routes still write the
  same bytes (the tiled route compresses a checked working file, which needs the mask's
  uncompressed size on disk meanwhile). `<mask ID>/inspection/<image key>/` in the masks folder
  holds the input and the mask over it, per channel, with one `inspection.json` for every image of
  the mask ID (`--inspection`, `RouteChoice(..., inspection)`, default `"thumbnails"`; `"none"`
  writes only the mask). Each image's pictures are added when its mask is published
  (`inspection_append`), over any number of runs; a folder that is not exactly `tissue-mask`'s is
  refused before any read. A reused mask keeps its pictures and says so, or says that the pictures
  there are of an earlier mask. Mask discovery skips the folder; a TIFF file put among the
  pictures is the new warning `mask_in_inspection_folder`.
  Contract §15.3.
- **Image names with spaces and parentheses, such as `Image (1).tif`, can have inspection pictures
  (owner decision of 15 December 2026).** The rule for folder and file names in an inspection
  folder allowed only unaccented letters, digits and `._+-`, so `tissue-mask` refused such an image unless
  `--inspection none` was given. Names with accents or other signs are still refused. Contract §24.
- **The report page opens with what to do (owner decision of 15 December 2026).** "Before you
  analyse" lists the things to look at, each with a card: what was found, what to do, and the
  plot or pictures that show it. Warnings with one cause share a card (a repeat dimmest in every
  condition, with the channel-identity warnings it gives); images that stand out are ranked and
  the first six shown beside a typical one; mask outlines are drawn on one field per condition.
  Two new plots show how far the repeats differ and every image on one map. Every section of the
  earlier page is still there, folded under "All the details". Every recorded warning is in the
  list. No check, value or table changes.
- **Biological repeats are compared from two repeats on (owner decision of 15 December 2026).**
  With normalization's new rule, `repeat_intensity_shift` is given when the brightest repeat of a
  condition is 1.5 times the dimmest or more, in the images' medians or 99.8th percentiles; it
  needed 4 repeats before, so most experiments were not checked. The limit is a new setting,
  `repeat_fold_limit` (settings file, `--repeat-fold-limit`, the notebook's **Check settings**),
  recorded with the others; runs recorded without it read as 1.5, so a run made before shows the
  new warnings when its report page is made again. `outlier_limit` now concerns images only. The
  report page's "Biological repeats" says per channel how far repeats differ, in how many
  conditions, and whether the same repeat is the dimmest each time; it lists every comparison and
  draws the 99.8th percentile where a difference is named in it. No pixel value, histogram or
  table changes.
- **A channel missing from whole biological repeats is now a warning**
  (`channel_missing_from_repeats`; owner decision of 15 December 2026). The run names each
  channel that some repeats have and others do not, for example `PHASE: in 1 of 3 biological
  repeats (not in R1, R3)`. The manifest already recorded this (`channel_coverage`), but only a
  repeat with the channel in *some* imaging units gave a warning. Nothing is refused and no value
  changes.
- **The consumer manifest, part 1 (Spec ADR 0009; roadmap C1).** An app that reads a run
  declares in `morphobricks_consumer.toml` the image dimensions it admits; the file is read in
  five phases with the ADR's error codes (`consumer_manifest`). Installed consumers are found
  through the `morphobricks.consumers` entry point and their distribution's `RECORD`, read as
  data, never imported; a bundled manifest is given as `(ID, path)` pairs
  (`consumer_manifests=`, `--consumer-manifest ID=PATH`). The user picks one with
  `run --consumer ID`, `describe --consumer ID` (fast mode), `preprocess_dataset(consumer=)`,
  `register_dataset(consumer=)` or `RunMode(consumer=ConsumerRequest(...))`; `--no-consumer`
  checks none. A pick is checked from the headers before any pixel is read and refused early,
  naming the consumer (`R_CONSUMER_NOT_FOUND`, `R_CONSUMER_MANIFEST_INVALID`,
  `R_CONSUMER_MANIFEST_CONFLICT`, `R_CONSUMER_DIMENSIONS_NOT_ALLOWED`), and re-checked against
  its pin just before the description or the run's generation is written
  (`E_CONSUMER_CHANGED_SINCE_CHECK`). Without a pick nothing is checked or refused. Contract §9.6.
- **The consumer manifest, part 2: discovery hardening (Spec ADR 0009; roadmap C2).** Python's
  metadata is now read by one filesystem-only reader that accounts for every place Python's own
  search looks (`consumer_metadata`): zip archives and concrete `pathlib` entries on `sys.path`
  are read, `*.egg-info`, linked `*.dist-info` and zip entries are read only to see whether they
  declare a consumer or a snapshot member (then `E_CONSUMER_SOURCE_UNSAFE`, "unsupported
  metadata source"), and every `sys.meta_path` finder is classified without being called
  (`consumer_finders`): one that defines `find_spec` only (`_distutils_hack`, setuptools'
  editable installs) is ignored, any other makes every consumer unavailable. A consumer's files
  are read only when their distribution's `RECORD` vouches for them (`consumer_inventory`:
  listed once, unambiguous, owned by no other distribution, `sha256` and size matched), below
  the root component by component with `O_NOFOLLOW` (`consumer_files`). A `[snapshot]` is now
  verified against the installed members of its group (`consumer_snapshot`): a current one makes
  the consumer available, and the record's `snapshot_members_sha256` and the check's
  `state_sha256` bind its members; a stale one is `E_CONSUMER_SNAPSHOT_STALE`, naming every
  added, removed and changed member. `entry_points.txt` is parsed exactly as `importlib.metadata`
  parses it, a `RECORD` size over 16 MiB is refused as too large, and any failure inside
  discovery makes every consumer unavailable instead of failing the run. Without a pick nothing
  changes. Contract §9.6.
- **Inspection outputs for every brick (Spec ADR 0015 I1, I1a, I2; roadmap B2).** The setting
  `[common] inspection = "thumbnails" | "none" | "full"` is declared the same in every brick
  (`inspection_inventory.SETTING_DECLARATION`: a Spec default, outside the identity), and
  `entry_settings.json` gains an `inspection` inventory, read with the declaration
  (`EntryDeclaration.inspection`): each picture the brick shows, its kind, the settings it
  depends on, when it is written, its channels and whether `"full"` writes it at full
  resolution. `inspection_output.InspectionWriter` writes a brick's `inspection/` folder (one
  folder per image key) through `inspection_render`, and `inspection.json` (canonical JSON:
  each file's image key, source, transform with its settings, and colour scale); `"none"`
  writes nothing, `"full"` adds deflate-compressed OME-TIFF (refused on an OME-Zarr run, not
  implemented). `check_inspection` checks a folder against the declared inventory (IC1).
  Contract §24. Preprocessing's own run and outputs are unchanged.
- **Inspection thumbnails for every brick (Spec ADR 0015 I1b, I1c; roadmap B1).** The public,
  pure module `inspection_render` (with `inspection_reduce`) renders what a brick measured: area
  average to a longest side of at most 1024 pixels by one whole factor, from an array or window
  by window through a run's window reader (never a whole plane, ADR 0004); a 3-D array declares
  its axes (`"CYX"` or `"YXC"`); `"measured"` and `"display_only"` colour scales;
  boolean-region overlays in a fixed palette, opacity and order; class images by majority (a
  tie to the class declared first) in a fixed palette extended beyond seven classes; and 8-bit
  PNGs with no metadata chunks, byte-identical across runs. Non-finite values are refused,
  also after the reduction; a NaN marks an undefined pixel only when the brick asks
  (`undefined="nan"`, a fibre map), its empty blocks drawn magenta. The constants are in
  contract §23. Nothing writes `inspection/` or `inspection.json` yet (B2), and no existing
  output changes: `preview_render.png_bytes` names its zlib level `ZLIB_LEVEL` (6, unchanged).
- **The H&E tissue mask of a whole slide, by tiles (Spec ADR 0005 BM15 amendment of 13 December
  2026, TM1-TM11; roadmap B4).** `RunInputs.he_tissue_mask`, `generate_tissue_masks` and
  `tissue-mask` take a route: `"auto"` (the default, `--route auto`) computes the whole plane at
  once when its plan (112 bytes per pixel, plus v2's 6.3 MB histogram) fits the memory budget (1 GiB), else by tiles of
  4096 px read by windows, with each clean-up step's halo taken from the rule record; `"whole_plane"`
  and `"tiled"` choose one. Both routes write the same file, byte for byte, and the same lineage
  line (rule record, `rule_sha256` and keys unchanged), so a mask is reused across routes; a
  route that cannot run is refused naming the other, never switched or approximated. The v2
  white is now taken from an exact integer joint histogram by one function both routes call
  (`he_tissue_rule.white_from_histogram`, NumPy's `linear` percentile and median reproduced on
  counts, checked against NumPy on random planes). `TissueMaskResult.execution` and the
  command's image line name the route; nothing is written beside the mask. `tissue-mask` takes
  `--route`, `--memory-limit` and `--workers` (`generate_tissue_masks(route=RouteChoice(...))`).
  An image computed by tiles has no preview: the notebook card shows the picture of the written
  mask after writing it (`he_tissue_thumbnail.tissue_mask_thumbnail`, in Python). Measured on a
  synthetic 6000 x 6000 H&E plane: whole-plane 13.0 s, peak RSS 3.3 GiB; tiled 13.5 s, peak RSS
  0.6 GiB, the same output digest (`tools/benchmark_tissue_tiles.py`). The mask step reads such
  a mask by row bands (roadmap B5, below).
- **The mask step reads a mask over the memory limit by row bands (roadmap B5; owner answer 7 of
  13 December 2026).** `masks --memory-limit SIZE`, `prepare_mask_step(..., memory_limit=)` and
  the notebook's memory setting (1 GiB by default) bound the mask step's reads and its working
  memory for each plane. Each image's route is chosen from the masks' headers and storage before
  any pixel is read: planes read whole when their plan fits, else full-width bands of rows read
  by window, with every quantity summed exactly over the bands (label sizes, shared pixels, and
  the 8-connected pieces joined across the bands' seams): the same `mask_relationships.json` and
  `mask_representation.json` bytes, and the same issues and messages (the label check on the
  whole plane's extremes; the binary rule BM11 on the same planes' values). The whole-plane plan
  is an upper bound from header and storage facts: per pixel, per label the pixel type can hold,
  per pair of labels that can share a pixel, and what one plane's read decodes (a volumetric
  TIFF read whole, or an OME-Zarr chunk of many planes, counts whole), each above the worst
  measured. So two or three 4096 x 4096 `uint8` masks or one `uint16` mask are read whole at
  1 GiB as before, while two 4096 x 4096 `uint16` masks are windowed and, stored with Zstandard
  or PackBits, now refused at the default limit where they were read before. Masks that cannot
  be read within the limit are refused with `mask_step_memory` (a Zstandard or PackBits TIFF
  over the limit, a band of one row over half of it, or labels whose sums outgrow it), never
  read whole, and nothing is written. The limit does not bound the pieces per label kept across
  planes and images for the summary (8 bytes per label per plane, about three times that while
  the medians are taken). The binary rule keeps only the 11 smallest distinct values of a file
  (all its decision and message need), so its memory no longer grows with the labels. A plane
  taken from a TIFF read whole is copied out, so the rest of the stack is freed. `scan_masks`,
  `binary_refusals` and `check_representation` take the same keyword-only `memory_limit` (None,
  their default, reads whole planes as before). On a synthetic 40,000 x 40,000 binary tissue
  mask (1.5 GiB of pixels, a tiled deflate TIFF): whole-plane 8.8 s with a peak of 4.6 GiB;
  windowed (1 GiB) 20.3 s with a peak of 13 MiB (`tracemalloc`; RSS 101 MiB), the same report
  (`tools/benchmark_mask_step.py`). Mask conversion (`convert-mask`) still reads a plane whole.
- **Aperio SVS slides are read by their baseline image** (#294, owner decision of 12 December
  2026). A `.svs` file that tifffile identifies as Aperio SVS is one RGB image: its
  full-resolution baseline, read by window or block. The thumbnail, label, macro and reduced
  levels are never decoded and are named by the new warning `svs_baseline_only`
  (`TiffMetadata.ignored_series`). The pixel size is the slide's `MPP`; without one the slide
  is uncalibrated. Any other multi-series file, an Aperio file renamed `.tif` included, is still
  `multiple_series`; NDPI is unchanged (not read). `convert --store ome-zarr` copies the
  baseline only.

### Removed

- **The notebook's intensity checks of a chosen histogram table, and their plotting code
  (owner decision of 14 December 2026; roadmap D2).** *Compare groups* (step 4, the pooled
  statistics and the distribution plot per group) stays, and so do the run's **Intensity check
  limits**; what goes is the second, older copy of the checks that step 4 could make for any
  table: `IntensityPanel` shows only the three limits now (the findings and plots of a run are
  on `report.html`), `notebook_plots.intensity_boxes_png`, `repeat_curves_png` and
  `intensity_notes_html` are removed (also from `notebook_ui`), and so is the notebook's
  channel-identity view (`notebook_channel_identity`), which only that panel used. The shipped
  notebook never ran them (its *Compare groups* repeated no checks); the library's checks
  (`check_intensities`, `repeat_boxes`, `repeat_distributions`) and the report page are
  unchanged, and no output file changes.

### Changed

- **morphobricks-normalization is pinned to its release v0.12.0** (commit `b861476f4d4851a3c18ecc5793de9124edbb0ccf`,
  the merge commit the annotated tag v0.12.0 names), in the core dependencies and the `he-mask`
  extra; before, the pin was the commit `eaa3e08` of the v0.11 line. The histogram-parts reader
  (`REVIEWED_NORMALIZATION`) is reviewed for 0.12.0: normalization's private row checks, digest
  serialisers and merge are unchanged since v0.11.0.

- **A run folder made by a newer preprocessing is refused (owner decisions of 16 and 17 December
  2026, Spec ADR 0007 A14, Q-A14).** `run`, its plan and the mask step stop before anything is
  read or written when the folder's run manifest has a later `manifest_version`
  (`RUN_FOLDER_VERSION`, with A14's message: update first, do not run this preprocessing into the
  folder). The preprocessing release a run records is not compared. Same and older runs work as
  before. Contract §9.2.
- **Image QC values no longer depend on the memory limit (owner decision Q4 of 16 December 2026;
  `qc_version` 2).** A plane read in blocks now also counts the pixel pairs and Laplacian
  centres across block edges, and 8- and 16-bit sums are exact, so the same image gives the same
  `image_qc.csv` values whole or in any blocks (float images: last digits only). Planes read
  whole keep their values bit for bit; planes read in blocks change slightly (test kit: up to
  0.3 % for `tenengrad` and `laplacian_variance`, 0.9 % for `correlation_16`, which is no longer
  blank in thin bands). Every QC row is recomputed once. Blocks may be a little smaller. §19.

- **The report page's pictures are larger and drawn by the shared rendering code (roadmap A4,
  owner decision 5 of 15 December 2026).** Up to 512 pixels a side instead of 320, and each pixel
  is now the average of the image pixels it stands for, not one of them, so fine texture is no
  longer grainy. Images are reduced by a whole number, so an image of 1,080 pixels is shown at 360
  pixels, and its middle with mask outlines at 270. The grey range follows these averages, so it
  can differ a little from earlier pages; pictures that are compared still share one range, and
  one that is dim on it says that a weak signal can still look black. A block holding a pixel
  without a number (NaN or infinity) is magenta and the caption counts them. An image without one
  of the masks outlined on the others says so. Whole slides are read in parts, so a slide's
  picture is no longer refused for its mask's size. Limits: 320 kB a picture (was 120), 2.4 MB for
  all (was 1.2); a picture over its limit is made smaller while there is room for it, and gives its size. When a
  large run's page would pass 8 MB, pictures are left out before any plot. The notebook links a
  page of up to 5 MB (was 4). While the pictures are made, the notebook and the command line say
  which one. No measured value or output table changes. Contract §9.5.


- **Reads and statistics for other bricks are ready for Z-stacks (Spec ADR 0010 VC6, VC8, VC9;
  roadmap C3, part 4b).** New in `RunInputs`: `read_mask_volume`, `image_qc`,
  `require_plane_statistics` and `for_image` (one image's rows, for a worker process); `histograms`
  takes `fovs`. Histograms, normalization and QC metrics of a volume are refused
  (`VOLUME_STATISTICS_NOT_COMPUTED`). `read_plane` without `z` and `read_image` without
  `volume=True` refuse a Z-stack, and `read_objects` refuses a plane outside its selection.
  **`RunInputs.records` is now internal:** use `histograms(fovs)`, and `for_image(fov)` instead of
  `dataclasses.replace(inputs, records=...)`. A run still refuses Z-stacks, and nothing changes for
  flat images or in the output files.
- **The memory limit of `read_mask_volume` now holds for a mask whose file keeps several planes
  together (#734).** What opening one plane takes is counted beside the planes, a mask over the
  limit is refused before any pixel is read, with the amount needed, and a limit above 1 GiB
  reaches the plane reader. The file is opened once for all its planes, not once for each, so a
  mask of many planes is read faster. The pixels are the same.
- **Breaking (API): resolver contract version 5 (Spec ADR 0002 AR12, ADR 0010; roadmap C3, part
  5).** A request can name the images it uses (`Request.fov_subset`, by FOV key) and the Z planes it
  reads (`Request.z_indices`), and `Provenance.fov_scope` records both with a `scope_digest`. New
  refusals: `A_FOV_NOT_IN_RUN` and `A_Z_INDEX_NOT_IN_IMAGE`; a Z-stack asked for as planes without
  `z_indices` is `A_VOLUME_NOT_SUPPORTED`. `A_SCOPE_INCOMPLETE` now names `fov_subset` as the fix. A
  brick's entry record holds `fov_scope`, so an output over other images is not reused (the order they
  are named in does not matter), and the refusal says how many images each covers. Version 4 was
  never released. A brick must accept exactly `{5}` when it moves its pin. A run still refuses
  Z-stacks; on flat images a request that names neither selects what it did before.
- **A run stops before any image is read when the installed morphobricks-normalization does not fit**
  (`normalization_does_not_fit`): the run it would write could not be opened. A manifest of a later
  version now says to update first, not to run again over it (so does an image QC table of a later
  QC version), and the refusal of an unreadable manifest says that the description is kept. The
  report page written after a mask step no longer shows QC metrics of another QC version.
- **Two more follow-ups (owner decisions D58 and D59 of 15 December 2026).**
  - `check`, `run`, the mask step and the notebook ignore a mask file whose pairing is ambiguous
    only between images that are all excluded, as `convert --project` already did (#703). The
    file is listed with the masks of excluded images (`mask_of_excluded_image`, a warning, whose
    message now says "or could belong only to excluded images") and is no longer in the error
    `ambiguous_mask`. With one analysed candidate image, or any other mask problem, nothing
    changes. Output that changes: for such a tree `check` and `run` now succeed instead of
    stopping, the run's `masks` record is as for a run without the file, and the discovery
    report no longer counts the file as ambiguous.
  - In the notebook's guided channel step, an answer or rows chosen but not submitted stay when
    the folder is checked again, as the fast tick of #688 does, for the same draft and published
    file. They are dropped, with a line in the card, when the images read again leave no row for
    them, have another number of channels, or lack a label that a row uses. Images that became
    colour while the draft still says separate channels do not drop the answer, and Submit
    accepts it (the image type is the draft's). A submitted answer is no longer kept as
    unsubmitted.

- **Ten unused functions are removed (owner decision 9 of 15 December 2026; Spec #118
  evidence).** Nothing in the package, the tests, the notebooks, the documentation, the entry points or
  the other bricks used them; no behaviour changes: `AxisReview.only_axis_errors`,
  `consumer_discovery.with_reason`, `ChannelPicker.current_plan`,
  `_DescriptionCard._references_answered`, `Plane.histogram_with_check`,
  `XycPlane.histograms_with_checks`, `run_labels.recorded_labels`,
  `run_labels.labels_from_description`, `segmentation_cellpose_model.weights_file` (also
  re-exported by `segmentation_cellpose`) and `ChannelIdentityReport.finding`. The other five
  listed there are kept: `window_map.map_windows`, `RunLabels.order`, `Layout.named`,
  `RunInputs.images_without_header_channel_names` and `RemovalQuestion.answer` are used.

- **Four small follow-ups (owner decisions of 15 December 2026).**
  - A Z projection is no longer stopped by a mask that could only belong to excluded images. A
    mask that could belong to an image in use still stops it (#694).
  - In the per-unit tag grid, ticking fast mode on a published strict description before its first
    unit is tagged is kept when the folder is checked again in the same notebook (#688).
  - Before an app's manifest is trusted, every file listed by every installed package is looked
    at, so a link under another name is found too. This happens only when such an app is
    installed, and takes about half a second for 56,000 files (#689).
  - An import finder is ignored only when its classes come from a real `.py` file. Any other one
    makes the installed apps unavailable, naming it; a run without an app is unaffected (#689).
- **Tissue masks written by an earlier version are not reused (B3).** A mask type holding them
  (uncompressed, a line without `purpose`) is refused before any read, naming the rebuild: write
  the masks under a new ID with `--to`, or remove the old folder and its declaration. Their lines
  are still read. `TileGeometry` holds the tiled route's `workers` (Python
  `he_tissue_route.he_tissue_mask(..., geometry=TileGeometry(workers=N))`); `RunInputs`,
  `RouteChoice` and the command are unchanged apart from the new `inspection`.
- **The report page says what the design allows, and no longer overstates it.** Biological
  repeats are the declared repeat groups (9 conditions of 3 repeats are 3 biological repeats, not
  27). "At a glance" starts with whether conditions can be compared. A missing pixel size asks to
  be checked; hard links, near-square pixels, block reading and the SVS baseline are notes, not
  warnings. Masks read "Format checked", never green, and cells without a nucleus are said in
  words. Z projections are named. Only `report.html` changes.
- **The mask step reads the histogram table in parts (roadmap A3).** Writing the report page
  again, it held every row of `plane_histograms.parquet` as dense histograms at once (about
  3.6 GiB for 600 three-channel 16-bit images, 7.1 GiB for 1,200). It now reads the table in
  parts of at most 64 MiB of histograms (`histogram_parts`), checks each part with the table's
  own rules and the rows before it, digests it column by column, summarises each image when its
  last plane is read and pools each repeat's pixels per channel as the rows come
  (`histogram_pools.PoolBuilder`, equal to normalization's `PooledHistogram` bit for bit,
  merging a repeat's pending values when the next repeat's rows start). The histograms it holds
  then grow with the repeats and channels (each pool's distinct values), not with the images;
  small per-image records (the QC rows, the image summaries) still grow with the images. The mask
  step's peak (`tracemalloc`, `tools/benchmark_histogram_parts.py`) went from 3.6 to 0.20 GiB at
  600 images (8 repeats, 3 channels), and from 3.5 to 0.28 GiB at 576 wide images (32 repeats,
  3 channels, about 40,000 occupied bins per histogram). Every output is byte-identical. A table
  it cannot read so, a renamed or changed normalization internal, or a normalization version
  other than the reviewed one (`histogram_parts.REVIEWED_NORMALIZATION`) is read whole, as
  before, with a warning logged. Contract §9.5.
- **An app can say which pixel sizes it needs, and they are checked early (Spec ADR 0009 and ADR
  0010; roadmap C3, part 3).** `requires_calibration` in a consumer manifest is in effect: the
  run, or the description, is refused before any pixel is read when an image has no size in a
  length unit along an axis the app needs, naming the app, each image and each axis. `z` concerns
  volumes only, which are still refused for everyone. `calibration.csv` is read again just before
  publication: edited since the check, it is refused. New for bricks:
  `RunInputs.check_consumer(...)`, a brick's own guard of what it declares, and
  `capabilities_for(volume_support)`.
- **The run report says which images have no pixel size (`W_AXIS_UNCALIBRATED`).** One warning for
  the run, with the images, what it means (lengths and areas only in pixels) and where to give
  the size; it blocks nothing. The report page keeps its one card
  *Give the pixel size*. A run where every image has a size writes the same report as before.
- **Run manifest version 7 is closed, and its image QC table complete (Spec ADR 0010 VC3, VC15;
  roadmap C3, part 4a).** A key this version does not know is refused wherever it is, naming it
  ("made by a newer version of preprocessing, or the file was changed"), as is a missing key that
  every run writes; contract §9 lists every key, whether it may be null and when it applies. The
  new key `small_copies` is required and null, reserved for the small pictures the report keeps.
  `RunInputs.open` refuses a version 7 run whose `image_qc.csv` is missing, changed or without
  exactly one row per channel of each plane; running preprocessing again rebuilds it. Versions 6
  and 5 are read as before. An
  update of the software never makes a run unreadable: the versions a run records are checked to be
  text, not compared. A key written twice is refused. The refusal of an unreadable manifest says that
  the axes, exclusions, masks folder and settings must be given again. Output files change only by `small_copies` in `run_manifest.json`.
- **Run manifest version 7 also records the size of every image and its calibration (Spec ADR
  0010; roadmap C3, part 1).** Every entry of `files` has `shape`, `z_count`, `t_count`,
  `c_count`, `image_kind`, `plane_statistics` and `statistics_rows`; its `pixel_sizes` say
  `unknown` instead of null where nothing gives a size, with the reason `W_AXIS_UNCALIBRATED`
  for an X or Y without a length. `checks`, `statistics_artifacts` and `z_handling` are new.
  `RunInputs` takes the Z, T and C counts from these fields, never from histogram rows, and
  refuses a run whose fields or table rows disagree. **`RunInputs.pixel_sizes` gives the source
  `"unknown"` where it gave None**: a brick that checks the source against a list must accept it.
  Z-stacks are refused as before. A run without one writes the same files as before, apart from
  `run_manifest.json` and what quotes its SHA-256. A version 7 run made by a development version
  before this one is refused as incomplete: run preprocessing again.
- **Run manifest version 7 (Spec ADR 0009).** Every run writes `consumer_check`: `{"consumer":
  null, "available": [...]}` without a pick, the checked record with one. Versions 7, 6 and 5
  are read; a version 6 run's rows are reused (same table version) and the next run writes
  version 7. A run with no consumer writes the same files as before apart from
  `run_manifest.json`'s version and this key (so its SHA-256 changes once).

- **H&E tissue masks of images over about 9.5 million pixels are computed by tiles.** Under the
  default `--route auto` (1 GiB budget), such an image is now read by windows. One that cannot
  be read by windows (a side of 1 pixel, an NDPI JPEG layout, subsampled colour other than
  JPEG, or another layout the window reader cannot plan) is refused on the tiled route, and the
  whole-plane route is refused over the budget too: give a larger `--memory-limit` (Python:
  `RouteChoice(memory_limit=...)`) to compute it at once, as before.
- **`preview_he_tissue_mask` refuses a plane whose whole-plane plan is over `memory_limit`**
  (1 GiB by default, about 9.5 million pixels) instead of reading it; the notebook's **Preview**
  of a whole slide is refused the same way, and the card shows the written mask's picture after
  writing it instead. `he_tissue_rule.estimate_white` is replaced by `white_from_histogram`
  (same values).

- **ImageJ length units follow the shared case rule** (#554, #658): unit symbols of two letters
  or fewer (`um`, `µm`, `nm`, `mm`, ...) are matched exactly, longer names (`micron`,
  `micrometre`, ...) in any case. A file that writes `UM`, `NM`, `MM`, `Um` or `Mm` is now read as
  uncalibrated on that axis, with the warning `unsupported_pixel_size_unit`, instead of being
  accepted in another case. A rerun on an existing output folder records the new sizes for such
  files.
- **`read_view` refuses coordinates outside the image** (#431, #658): a Z or T coordinate outside
  the image raises `IndexError`, one that is not a whole number `TypeError`, instead of being
  clamped. The notebook viewers catch the `IndexError`; their sliders only give whole numbers inside
  the axis.
- **An OME-Zarr time step in an unknown unit is unknown, as for TIFF** (#555 follow-up, owner
  decision of 13 December 2026). A T scale whose `unit` is not a known time unit (`day`,
  `picosecond`, `seconds`, ...; OME-NGFF allows `day`, but this brick converts no days) was kept
  with its value and that unit, and a run recorded it as the time step. It is now unknown (never
  read as seconds or kept in that unit) and named by `unsupported_pixel_size_unit` with the unit as
  written; its value is still validated (`invalid_physical_calibration`). The UDUNITS-2 names
  `second`, `minute`, ... are read in any case (`Second`). A rerun records such a time step as
  unknown.
- **ImageJ time units `msec`, `µsec`, `minute` and `hr` are read** (owner decision of 13 December
  2026). An ImageJ `finterval` with the `tunit` `msec` (ImageJ's documented spelling), `µsec`
  (written `\u00B5sec`, ImageJ's form of a typed `usec`), `minute` or `hr` was unknown and named
  by `unsupported_pixel_size_unit`; it is now a time step in milliseconds, microseconds, minutes
  or hours. Exact spellings (`minute` and `hr` also in any case, as `sec` and `min`); `usec` is still
  unknown (ImageJ does not write it), and OME `TimeIncrementUnit` does not accept these ImageJ
  spellings. A rerun records the new time steps.

### Fixed

- **On Windows, a full-resolution inspection picture could be written through a dangling link
  out of the inspection folder.** Windows creates the target of such a link where POSIX refuses
  the name; the writer now refuses any name that already exists, a link too, before it writes
  (`full` pictures and `inspection.json`). New in this release; v0.10.1 is not affected.
- **On Windows, a consumer package file that is a folder is refused as "not a regular file".**
  It was refused before too, but as "Permission denied", the error of opening a folder there.
- **A mask file whose header points to no pixels was read as a mask without objects, without a
  warning (#731).** Now it is refused, for one mask and for each depth slice or time point of a
  stack, and the message says to save the mask again. Such a file is rare: it comes from a save
  that failed, or from a program that leaves out empty parts. When only some parts are left out,
  the mask is read as before, with background there. An image plane without stored pixels is still
  read as zeros, because the TIFF format allows it. In releases up to v0.10.1, such an image or
  mask page could instead be read from a wrong place in the file when it was uncompressed (#728).
- **Windows and blocks of an image stored over several TIFF files can be read (#731).** Every read
  of a plane stored in another file than the one opened stopped with an error, also in a run for
  planes over the memory limit, whose message said that the files may be damaged. No wrong pixels
  were read. Uncompressed TIFF files whose header gives 0 rows per strip can now also be read in
  windows and blocks. Compressed ones are refused, as before, now with a message that says why.
- **An OME-TIFF or tifffile image whose pages have 0 rows or columns stopped with a bare
  `ZeroDivisionError` (#731).** It is now refused with a message that says to save it again. In
  an image stored over several files, a file whose pages differ from the first page (0 rows, or
  another size, pixel type or tiling) is refused too, also in windows and blocks, and names the
  image.
- **The mask step stopped with a Python error on a damaged mask that it read band by band (#731).**
  It now names the mask and says what is wrong, as for masks read whole.
- **A damaged OME-Zarr image or mask now gives a clear message (#735).** Before, a damaged chunk
  or unreadable metadata stopped the step with the codec's own error, which named no file. Now
  every read of planes, windows and blocks, and of a mask's header, planes, windows and volume,
  names the image or the mask, says it is damaged or incomplete, and says to copy it again. A
  blosc chunk cut short is refused too: before, it could be read with wrong pixels and no error.
  To find it, each blosc chunk file is opened once more before it is read: about 20 ms more for
  1,000 chunks on a local disk, more on a network share. A chunk with no file is still read as
  zeros (#739). Intact data reads as before.

  **With zarr 2 (Python 3.11), v0.10.1 read an empty gzip chunk file without an error,** in the
  cached reads of windows: its pixels were leftover memory. Now an empty chunk file is refused.
  zarr 3 is not affected. Releases before v0.10.1 were not tried.
- **The memory plan of an OME-Zarr read could be too small (#701).** zarr makes small Python
  objects for every chunk it reads, and reads that follow each other leave some behind until
  Python collects them. The plans did not count them. With many small chunks, a read used up to
  94,509 bytes more than its plan. The plans of a plane, a window and a mask window now add
  768 KiB once, instead of 256 KiB. These plans, and the plan of every channel of a plane, add 3 KiB
  less the chunk's size for each chunk smaller than 3 KiB. For a limit of 1 GiB this is about
  0.05 % more. A run's plan, with a histogram, is unchanged, so its blocks and image QC values do
  not move.

- **An image stored over several TIFF files was counted once per file, without a warning (#733).
  Releases v0.2.0 to v0.10.1 are affected.** Some programs store one image over several files, and
  each of these files opens as the whole image. With all of them in the experiment folder, one
  image became two or more in the results. The number of images looked larger than it was, so
  results looked better supported than they are. `check` and `run` now refuse such files
  (`same_image_listed_twice`), name them, and say how to save the image as one file.

  **Which files?** Micro-Manager starts a new file at 4 GB (`..._MMStack_Pos0.ome.tif` and
  `..._MMStack_Pos0_1.ome.tif` are one image). OME-TIFF files with one channel, time point or part
  of the image each, when their headers name each other: `bfconvert` writes them when the output
  name contains `%c`, `%t` or `%z`. One file per position is not affected.

  **Not found yet,** so each part can still count as an image: OME-TIFF parts described in a
  separate `.companion.ome` file, and parts that no longer have the names they were saved with. For
  example, a Micro-Manager time series in two files that were both renamed, or symbolic links with
  other names.

  **A renamed OME-TIFF file could be read as another position, also without a warning.** Rare: the
  file belongs to a set in which every file describes all positions, its header has no identifier
  (UUID) of its own, and another file of the set is next to it. `bfconvert` and Micro-Manager write
  the identifier. Such a file is now refused (`image_of_another_file`).

  **To check your data,** run `check` with this version on the experiment folder. If it names
  files, save each image as one file as the message says, and run preprocessing and the later
  bricks again. A run folder made earlier from such files still opens in the later bricks, without
  a warning, until you run `check`. Contract §2.
- **Later pages of an uncompressed TIFF stack could be read with wrong pixels, without an error
  (#728). Releases v0.2.0 to v0.10.1 are affected.** (Tried on every final release, with `tifffile`
  2026.3.3 and 2026.12.12.) The file is complete and opens normally. The reader looked at the first
  page only: when its pixels were stored as one block, every other page was read as one block too. A
  later page stored in strips with gaps between them, in another order, or not stored at all was
  then read from the wrong place in the file. Images and masks were both read so, whole and in
  windows. Now each page is read where its own header says; a page that is not stored is read as
  zeros.

  **How likely is it?** Not likely. Files saved by ImageJ/Fiji (**Save As > Tiff**), by
  Micro-Manager, by Fiji's Bio-Formats Exporter or by `bfconvert` are not affected: tried for ImageJ
  and the two Bio-Formats programs, read in the source code for Micro-Manager. One case is known: an
  image of several channels or planes exported from QuPath as OME-TIFF with the compression
  **Uncompressed** (not the default), exactly one tile wide (256 or 512 pixels) and several tiles
  high. Another program that writes or changes a page in parts could also make such a file. For
  NIS-Elements, ZEN and MetaMorph we could not check how they write. Compressed files are not
  affected, nor are files with one page, except those refused below.

  **To check your data,** save these lines as `check_stack.py` and, in the environment of
  MorphoBricks, run `python check_stack.py FOLDER` (a folder, or one or more files). It reads
  headers only, changes nothing and works with every release. Pages are counted from 1. If a file
  could be read wrong, run preprocessing and the mask step again with this version, then the later
  bricks.

  ```python
  import sys
  from pathlib import Path

  import tifffile


  def wrong_pages(tif):
      wrong = []
      for series in tif.series:
          if not series.keyframe.is_contiguous:
              continue
          for page in series.pages:
              if page is None or page.is_virtual:
                  continue
              if page.parent.filehandle.closed:
                  page.parent.filehandle.open()
              own = page.aspage()
              places = own.tags.get(273) or own.tags.get(324)
              sizes = own.tags.get(279) or own.tags.get(325)
              starts = places.value if places.count > 1 else own.dataoffsets
              ends = [a + n for a, n in zip(starts, sizes.value if sizes.count > 1 else [0])]
              if 0 in starts or any(a != b for a, b in zip(starts[1:], ends)):
                  wrong.append(own.index + 1)
      return wrong


  for name in sys.argv[1:]:
      kinds = (".tif", ".tiff", ".stk", ".lsm")
      found = sorted(path for path in Path(name).rglob("*") if path.suffix.lower() in kinds)
      for path in found or [Path(name)]:
          try:
              with tifffile.TiffFile(path) as tif:
                  wrong = wrong_pages(tif)
              print(path, f"- pages {wrong} could be read wrong" if wrong else "- not affected")
          except Exception as error:
              print(path, f"- not checked ({error})")
  ```

  Two kinds of file that were read without an error are now refused, because their header does not
  say where the pixels are: a mask saved as a MetaMorph stack whose first plane is stored in
  separate strips (an image of this kind was already refused), and a page that lists more strips
  than its own rows per strip allow, when they do not follow each other. The script names these
  files too. The message says what to do. Contract §5. The script can also name a MetaMorph file
  that is read right, when its header gives 0 as the size of every strip.
- **"Open the report in a new tab" works in JupyterLab and Jupyter Notebook (#730).** A click did
  nothing: Jupyter replaced the link's address. With two notebooks open in JupyterLab that show
  the same report, the second one had no such link. When the browser blocks the new tab, a line
  under the link now says what to do. **Download report.html** is unchanged. No released version
  has this link.
- **An incomplete mask file could be read as its first slice, without an error. Releases v0.2.0 to
  v0.10.1 are affected (PR #712).** When the end of an uncompressed ImageJ/Fiji or OME-TIFF stack is
  missing (an interrupted copy or download, a full disk), the file still opens, but as one 2-D
  image: its first slice or time point. Complete files were not affected by this defect, nor were
  results without masks. A result could be wrong only if a mask file was incomplete, and:
  - it was already incomplete before the run, and its image is a single 2-D plane: the first slice
    was used as the mask. (With an image of several planes the run stopped: `mask_planes_mismatch`.)
  - it became incomplete between the run and the mask step: `mask_relationships.json` counted the
    first slice only. Measurements were not affected: reading that mask afterwards was refused.
  - your own script called `read_mask_file` without `z` or `t`, or `masks.read_mask` with a mask
    found before the file was cut: it got the first slice, for every slice asked.

  All these cases were tried on releases from v0.5.2 to v0.10.1. For v0.3.2 to v0.5.1 only finding
  and reading a mask was tried, and for v0.2.0 to v0.3.1 only the first case: those releases
  refused a complete stack (`mask_not_2d`) and accepted the cut one. If you used a release before
  v0.5.2, check every mask.

  **To check your data:** open each mask stack in Fiji and compare the number of slices or time
  points with the number expected, or compare the file's size with the original's; or run `check`
  with this version, which refuses such a mask (`unreadable_mask`). If one is incomplete, copy or
  save it again and run preprocessing and the mask step again. `check` cannot find a mask that
  `convert-mask` made from an incomplete one, because the new file is a complete 2-D mask: convert
  again every mask made from it. Then repeat the measurements made with these masks in the other
  bricks.

  **With `tifffile` 2026.11.12 or newer, one more case, in the same releases.** That library now
  fills what is missing from a tiled, LZW or PackBits TIFF with zeros; older versions gave an
  error. So the missing part of an incomplete mask of this kind, 2-D masks included, was read as
  background: objects were lost or cut, without an error, in the mask step and in measurements. It
  had to be incomplete before the run, or become so between the run and the mask step. Finding and
  reading such a mask was tried on every release from v0.2.0 to v0.10.1, and whole runs on v0.5.2,
  v0.6.1, v0.8.0 and v0.10.1. The version used is in `run_manifest.json` (`versions`, `tifffile`).
  `check` reads headers only and does not find these files: run the mask step again with this
  version, which refuses them, or compare the file's size with the original's.

  **Image files that were cut short** are refused from v0.9.0 on. With `tifffile` 2026.11.12 or
  newer, releases v0.2.0 to v0.8.0 read the missing part of LZW images, and of images stored in
  uncompressed tiles, as zeros too, without an error: run preprocessing again with this version.
  (Tried with `tifffile` 2026.12.12; with 2026.3.3 these images gave an error.)

  Now a mask whose header shows that more should follow is refused when it is checked and when it is
  read, and so is a mask that no longer has the axes and shape it had when it was checked, or whose
  pixels are not all in the file; the message names the file and says to copy or save it again, with
  every version of `tifffile`. A complete mask whose header gives a strip or tile more bytes than
  the file holds is now refused as well, as images are since v0.9.0. Not noticed: an ImageJ stack
  with one header for all slices that ends less than one row of pixels after its first slice, and a
  file of full length whose missing part was filled with zeros. Contract §15.
- **One plane of a mask that keeps many planes together no longer reads them all (#71; owner
  decision of 15 December 2026).** A volumetric TIFF page, or the one page of a Fiji stack over 4
  GiB, was decoded whole for each plane by `RunInputs.read_mask`, `read_objects`, `read_mask_file`,
  the mask conversions and the notebook's mask pictures. Now only the strips, tiles or OME-Zarr
  chunks the plane crosses are read, through the image window reader, or the plane alone is read at
  its place in the file; same pixels, same pixel type. A 64 x 1536 x 1536 `uint16` mask: 5 to 10 MiB
  and 0.01 to 0.09 s a plane, 292 to 834 MiB and 0.14 to 0.87 s before. Where the file does not
  allow it (one compressed block of many planes, Zstandard, PackBits) the memory is estimated first
  and the mask refused over the limit of image planes, 1 GiB (the mask step's own limit in the mask
  step), naming the file, its size, the memory needed and how to save it again in Fiji. The mask
  step warns (`mask_over_read_limit`) when a higher limit let it read such a mask, because reading
  it afterwards keeps to 1 GiB. `convert-mask --memory-limit`, `convert_masks`,
  `binary_to_instances` and `classes_to_binary` (`memory_limit=`) and the notebook's conversion card
  (its own memory limit) take a higher one. A damaged page or part is a `ValueError` naming the
  mask; complete slices of a one-page stack that was cut can still be read, and a tile its header
  gives as empty (0 bytes, with an offset) is background instead of shifting the tiles after it. The
  mask step also reads such a Fiji stack over its limit, which it refused. Masks of one page per
  plane, or of one plane, are read as before, with no limit. Contract §9.1, §15.1.
- **A damaged TIFF strip or tile is an error again, not a black or empty area (#723). Every release
  up to v0.10.1 is affected when installed with `tifffile` 2026.11.12 or newer.** From that version
  `tifffile` fills the pixels a strip or tile is missing with zeros and only writes a log line;
  older versions gave an error. An image or a mask with such damage was then read with zeros in
  that place: the run accepted it, and the histograms, masks and measurements used the zeros. It
  needs a damaged file. Damage in the middle of an LZW or PackBits piece does this; so does a piece
  that is complete but too short, in uncompressed files stored in pieces and with deflate,
  Zstandard, LZMA and LERC. Complete files were not affected by this defect. Now the pixels each
  strip or tile holds are counted, with every version of `tifffile`, and a short one stops the read
  with the name of the file.

  **An older defect, with any version of `tifffile`:** in an uncompressed tiled file, a tile shorter
  than it should be was filled with the pixels that follow it in the file, often those of the next
  tile, when the image or mask was read in windows or blocks (`read_window`, the window reader, mask
  windows, planes over the memory limit). It is refused too.

  **To check your data:** look at `versions`, `tifffile` in `run_manifest.json`. If it is 2026.11.12
  or newer, run preprocessing and the mask step again with this version, which names a damaged file.
  **If you stay on an older release,** install an older `tifffile` too:
  `pip install "tifffile<2026.11.12"`. Not noticed, with any version: damage that leaves the right
  number of pixels, which can happen in uncompressed, LZW, PackBits and Zstandard files, and missing
  rows in black-and-white files with fax compression (CCITT), which are read as zeros. Contract §5.

  `RunInputs.read_plane` also plans less memory for compressed images: it now decodes one strip or
  tile at a time in each thread, where `tifffile` also held all compressed pixels of the plane. A
  plane close to the memory limit that was refused can now be read. Runs are unchanged.
- **Reads of sharded OME-Zarr images stay within their memory plan (#691, #692).** With zarr
  3.4, a window over a few rows or columns of small chunks in a large shard also held stored
  chunks it never decodes, up to several times its plan; windows, mask windows and
  `RunInputs.read_plane` now fetch only the chunks they decode. `RunInputs.read_plane` also
  kept the previous channel while it read the next (up to 1.10 times its plan) and now lets it
  go. Pixels, plans, refusals and run outputs are unchanged. A sharded image is now read in
  more, smaller reads (1,284 instead of 16 for one plane measured): no slower on a local disk,
  but on slow or remote storage (7.9 s instead of 1.7 s with a delay of 50 ms per read), so
  copy sharded images to the local disk first.

- **Notebook cell 1 keeps refusing until the kernel restarts (#532).** After pip replaced a
  package the kernel had loaded, cell 1 asked for a restart; run again without one, pip's
  record named the release and the module's path was unchanged, so it printed **Ready** while
  the old code ran. The restart is now kept for the kernel's life, set before pip starts and
  cleared only when pip changed nothing the kernel had loaded (so cell 3, which needs cell 1's
  record, refuses too). Every installed package the kernel has loaded is watched while pip runs,
  by the modules it installs, so one that only the new release requires (scipy, pyarrow) counts
  too. The preprocessing copy cell 1 loaded is bound to its file, commit and files' sizes and
  modification times: replaced in place, or a checkout whose package was edited or moved to
  another commit, a rerun asks for the restart (saving another file of the checkout, such as
  the notebook, does not). A package changed outside cell 1 after the kernel loaded it is
  refused when its loaded and installed versions differ, and normalization also when it was
  loaded from outside the installed copy. Limit: a package replaced outside cell 1 by the same
  version is not seen, nor is a preprocessing loaded before cell 1 first ran and then replaced
  at the same path.

- **Notebook cell 1 checks the installed requirements against the release's pins (#533).** It
  ran pip only when an import name was missing, so an importable ipywidgets 9, a normalization
  of another version or commit, or a package without its metadata was used as it was. Every
  requirement the release declares for the installed extras is now checked (from the installed
  release's metadata, or the checkout's `pyproject.toml`): its version in range, and
  normalization's Git pin installed from the same URL (with or without `.git`) at the same
  commit or tag, as pip recorded it. A mismatch is installed; one pip keeps is refused with the
  command that replaces it alone (`--force-reinstall --no-deps`, so numpy and pyarrow are never
  reinstalled) and where to run it. The next run of cell 1 checks the requirements again;
  preprocessing's cover all that normalization requires (tested). A loaded package pip changes
  needs a restart (#532).

- **The notebook kernel tests exercise cell 1's install without installing (#614).** A kernel
  test runs cell 1 as shipped with the checkout ahead of its pin: `no_pip.kernel_stub` records
  each pip install or uninstall and runs nothing in its place, and the test compares
  `pip freeze` before and after. The other kernel tests keep refusing pip.

- **OME-Zarr plane reads stay within the memory limit they are admitted under (#569; roadmap
  G1).** `planes.read_plane` of an OME-Zarr plane, whole or as a reduced preview read in blocks,
  counted every chunk the read touches once; zarr also holds each chunk's compressed and
  decompressed buffers, and a sharded array fills an output buffer per shard before copying it
  into the result, so on the real stores of #529 the traced peak reached 1.22 times the limit.
  These reads are now planned as a window read is (`window_memory.zarr_read_work`: each chunk
  three times, the result twice and `window_memory.OPEN_BYTES`, 256 KiB, for what any zarr read
  holds whatever its size, without which limits under 1 MiB went up to 5 times over the plan; a
  preview's block also counts the block before it, still held while the block is read). They
  also no longer let zarr 3.4 merge the byte ranges of a shard's chunks across gaps
  (`zarr_input.without_coalescing`: a partial shard read held the stored bytes of chunks it did
  not decode, 1.4 times the plan on zarr 3.4.2); the same chunks are decoded. A
  test measures the traced peak against the plan in a fresh process, on stores laid out like those
  of #529 (one chunk per plane in one shard, an RGB plane in four chunks, small chunks in larger
  shards). A plane is therefore read whole, and a preview's blocks sized, from a larger estimate:
  some planes read whole before are now previewed, or refused without `preview`. The values are
  unchanged (a preview is still `[::step, ::step]` of the plane). A run's plans (with a
  histogram), `RunInputs.read_plane`, windows and every TIFF or SVS read are unchanged.

- **Projection follow-ups (roadmap C4).**
  - *#563:* a projection with a masks folder went ahead when that folder was missing, when a
    mask could belong to two images or sat behind a link that is not followed, or when the header
    of a mask of an image to project could not be read (unreadable, or a lossy codec): a mask not
    looked at was taken for 2-D. Such a scan now refuses the projection before anything is
    written (`projection_masks_unverified`, naming each inventory error). Masks of excluded
    images, missing masks and other mask problems still do not stop it. A masks folder recorded
    by the runs on the originals and since moved now stops `convert --project` too: give
    `--masks` its new place.
  - *#436:* the notebook's Z-stack card offered the slices of the images with the experiment's
    full arrangement only, so an image that leaves out a length-1 axis (`ZYX` beside `ZCYX`,
    channel confirmed as one plane) did not count and slices it lacks were offered, to be refused
    by the conversion. Each image now counts its own Z under its own mapping, as the conversion
    projects it.
  - *#435:* the working memory a projection is checked against (`projection_over_memory_limit`)
    left out the temporary masks of a float sum or mean's NaN and infinity flags (measured peak
    23% over the estimate for `float32`) and NumPy's casting buffer (an integer sum). The flags
    are now set and checked in blocks of at most 32,768 pixels, and the estimate adds 256 KiB
    for the arithmetic's temporaries, so the measured peak stays under it for every type and
    method tested. The projected copies are byte for byte the same; a plane within 256 KiB of
    the limit is now refused.

- **Notebook state (roadmap D3).**
  - *#507:* ticking *same channels in the same order* on a published strict description while
    the first unit's tags were incomplete saved a draft that read back as a published fast file,
    so completing the tags dropped `switch_mode`. The draft now keeps the published mode until the
    list is answered, and records the switch with the list.
  - *#510:* a *Tag this repeat folder* row the user has not edited shows what every unit holds
    now. A choice the user made is kept only for the same units, a label no longer in the list is
    shown and kept as not chosen, the click saves exactly what the row shows, and the row says
    "every unit already holds these tags" only when that is true.
  - *#513:* a confirmation of moved channels or lost header names is for one published file, one
    experiment folder and one output folder. It is forgotten when any of them changes, before any
    publication terms are computed.
  - *#516:* the *Images with fewer axes* card follows every role edit. It lists exactly the
    images the axis check refuses without the answer (`axis_review.lacking_axes`), including
    TIFFs whose dropped dimensions have no role. The answer is reset when the images or the roles
    they lack change.

- **The Spec default `inspection = "thumbnails"` is in the closed list (#664).** ADR 0015 I2 added
  it to ADR 0007's closed list of Spec defaults on 6 December 2026, and the vendored gate file
  `tools/gates/spec_defaults.toml` already held it, but `SPEC_DEFAULTS` did not, so a brick's
  `entry_settings.json` declaring `common.inspection` with its Spec default was refused. A test
  now compares `SPEC_DEFAULTS` with the vendored gate file. Preprocessing itself declares no
  `inspection` setting yet (roadmap B2).

- **The tiled H&E tissue mask: reuse checks the stored file, and the memory plans count what is
  live (review of PR #669).** An existing mask is reused on the tiled route only when its stored
  header is the planned one (one page, `(Y, X)`, `uint8`, uncompressed, in strips): a file one
  row or column larger, of another dtype or compressed was reused when its planned rectangle held
  the same bytes, and is now refused as a different mask on both routes (the whole-plane route
  checks the header too, before reading the file whole), naming the stored file (on both routes
  a refusal no longer says "it differs in:" with nothing after it). The inspection thumbnail
  checks the header too. The whole-plane plan counts v2's joint histogram (about 6.3 MB, whatever
  the plane's size), so `auto` no longer takes the whole-plane route for a small plane on a tight
  budget the histogram alone exceeds. The tiled plan counts both joint histograms and their
  counting buffer, two bands live at once, the output re-read's cache and the bookkeeping that
  grows with the number of windows; a tile keeps copies of its cores, not their contexts. The
  white refuses counts no RGB plane has (negative counts, channels that disagree on the R + G + B
  counts, impossible values, a pixel count of 2**53 or more). `tissue-mask` says "reused; checked
  on the ... route" for a mask it did not compute. `he_tissue_mask` imports again on Python 3.11.

- **A folder named `morphobricks.toml` or `morphobricks.records.jsonl` is named in words** (#673).
  The refusal `description_unreadable` (unchanged code) ended "cannot be read: [Errno 21] Is a
  directory: ..."; it now says the file "is a folder, not a file", names its path and tells the
  user to move or rename that folder or choose another output folder, as
  `run_manifest_not_a_file` does for the manifest.

- **`entry_settings.SOURCES` holds `fitted` and `off`** (#663, Spec ADR 0007 A2 and A5). The
  two sources a brick sets itself in its run record (a fitted value beside the value as given;
  a setting off by default and left out of the settings file, `{"value": null, "source":
  "off"}`) were missing from `SOURCES`; they are now there, with the constants
  `entry_settings.FITTED` and `entry_settings.OFF`. `resolve_settings` never gives them, and
  `check_entry_record` accepts them as before.

- **ImageJ time units are matched in their case** (owner decision of 13 December 2026, the time
  twin of #554). An ImageJ `tunit` was lower-cased before it was matched, so `Ms` (a megasecond)
  was read as `ms` (milliseconds), and `S` (siemens) or `H` (henry) as seconds or hours. A
  symbol or a spelling with an SI prefix (`ns`, `µs`, `us`, `ms`, `s`, `h`, `msec`, `µsec`) is now
  matched exactly; the names no other unit is spelled as in another case (`sec`, `min`, `minute`,
  `hr`) are still read in any case (`SEC`, `HR`). A file that writes `Ms`, `MS`, `Msec`, `MSEC`,
  `S`, `H`, `US`, `NS`, ... has an unknown time step, named by `unsupported_pixel_size_unit` with
  the unit as written, instead of one in another unit. A rerun on an existing output folder
  records the new time steps for such files.

- **`RUN_FOLDER_VERSION` of a manifest names both versions read.** The refusal of a manifest of
  another version said "this one reads 6", although version 5 is read too (owner decision 10); it
  now says "this one reads 6 or 5". `RunInputs.open`'s docstring no longer says a run report of
  another version is `RUN_FOLDER_REPORT_UNREADABLE`: since v0.10.0 it is `RUN_FOLDER_VERSION`.
- **`convert --store` help and the content-verification wording (#667).** The help said "Writing
  and reading OME-Zarr needs the zarr extra"; writing the copies needs no extra package, only
  reading them (and OME-Zarr originals) does. Two pages said a run compares the masks' content
  "with `--verify-content`", which is on by default for `run`; they now say "unless turned off with
  `--no-verify-content`". `masks --verify-content` (default: the earlier run's setting, else off) is
  described consistently in the help, `cli.md` and the contract.
- **`unsupported_pixel_size_unit` names the time units for a time step.** The message listed only
  the length units ("Only pm, angstrom, nm, micrometre ... are converted") also when the axis
  was T; it now names the time units read (nanoseconds to hours) for T, and the length units only
  when a pixel size or z-step is named. The user guide's row no longer says a time step can be
  stated with `calibrate` (it states only X, Y and Z).
- **`--log` is refused in the notebook's copy folders of the output folder.** The registry of
  what the brick writes there (`log_target.PROTECTED_OUTPUTS`) lacked the notebook's OME-Zarr copy
  folder `ome_zarr` and its folders of projected copies (`projected_max`, `projected_mean_z2-5`,
  ...), so a log could be written at or inside them. Both are now refused; the names come from
  `ome_zarr_copy.NOTEBOOK_FOLDER_NAME` and `projection.COPY_FOLDER_PREFIX`, which the notebook
  modules now use too.
- **A folder named `run_manifest.json` is refused, not a crash.** `run`, `masks` and `convert`
  (with or without `--log`) stopped with a raw `IsADirectoryError` when the output folder held a
  folder of that name. `run` (and `run_experiment`, `plan_preprocessing`) now refuses it with the
  new error `run_manifest_not_a_file` before anything is written; the folder is kept. Readers take
  it as an unreadable manifest, as a corrupt one: `masks` and `convert` go on without the earlier
  run, and `read_manifest` and `RunInputs.open` raise `ManifestFormatError`.
- **A TIFF time step in an unknown unit is named, and always validated (#555).** An OME
  `TimeIncrement` or ImageJ `finterval` given in a unit that is not a known time unit (`d`,
  `day`, a blank unit) was dropped without a word, and a `NaN`, negative or infinite value in
  such a unit escaped `invalid_physical_calibration`. The value is now validated whatever its
  unit; a valid step in an unknown unit stays unknown (never read as seconds) and its unit is
  named by `unsupported_pixel_size_unit`. OME-Zarr time steps follow the same rule (Changed,
  above).
- **A draft save checks the answers' base (#401).** `save_draft` replaced the draft with
  answers derived from another published `morphobricks.toml` (the base was checked only on
  resume and publication), so a stale session could overwrite a valid newer draft that then
  could not be resumed. The base is now checked under the same hold of the output folder's
  lock: `PublicationRefused` (`R_PUBLISHED_FILE_CHANGED`) and nothing is written or copied.
- **A link into a mounted folder is refused (#558).** A folder or file link whose target was
  inside a mount point below the experiment or masks folder (not the mount point itself) was
  read, since a same-device bind mount has the folder's device. Such a link is now the error
  `mounted_folder`, as a link onto the mount point was; mounts at or above the selected folder
  are still allowed.
- **Describe the masks names the files it refused and shows the published declarations
  (#551, #550).** A mask file refused on its own (`R_MASK_CONTRADICTS_REPRESENTATION`: declared
  binary but holding several labels) was left out of the report under a green "The masks are
  described" card that named no refusal; the card is now amber, counts the refused files and
  lists each message. The *Mask* and *Declared kind* columns came from the notebook's editable
  answers; they now come from the published description the scan used, which
  `MaskStepResult.description` carries.
- **`--log` never writes over a managed file or into convert's inputs (#536, #537).** The
  log was allowed as the published description, the draft and its unused copies, the records,
  `mask_representation.json`, `ignored_masks.toml` and `morphobricks_entry.json` in the output
  folder, and `convert --log` as a mask (given or recorded) or a file of the originals' output
  folder. `log_target.PROTECTED_OUTPUTS` is now the one registry of those names (with the
  prefix of the unused drafts), and `convert` checks its log against the output and masks
  folders it resolves (`cli_convert.originals_scope`).
- **OME-Zarr images in another arrangement are measured by role** (#452, #388). A store whose
  axes are in another order than the experiment mapping (`ctyx` under `TCYX`) is now included,
  by role, in the axis-length checks and in the notebook's and the report's axis-length and
  plane-count summaries (`axes.file_axis_lengths`). Before, such an image with one plane along
  an axis left without a role was refused as `unassigned_axis`, and the summaries left it out.
  An unassigned axis with several planes is still refused.
- **A conversion whose record cannot be written is rolled back** (#442). When the conversion
  record could not be written (a full drive, no permission), `convert_experiment` raised a raw
  `OSError` and left the new copies in place without a record, so every later conversion refused
  them (`copy_folder_not_empty`). It now removes the copies and folders it made, keeps an earlier
  record and its copies byte for byte, and returns the error `conversion_record_not_written`; the
  next conversion works.
- **A damaged publication record no longer discards a committed generation** (#399). When a run
  had switched to its new results but stopped before moving every file into place, and the
  record in `.publish` was then damaged, the next run took the publication for uncommitted and
  deleted `.publish` with the only copy of the new table. A record that is there but cannot be
  read, with no staged manifest left, is now uncertain: `PublicationIncompleteError` names the
  folder and nothing is moved, removed or discarded. So is a well-formed record whose manifest
  is not the one in place (removed, or re-saved after the switch), which was discarded the same
  way.

### Documentation

- The advanced and developer documentation are consolidated (#658), and the technical contract
  is audited against the code, the tests and the accepted Spec ADRs, with an index of where each
  guarantee is enforced.

## v0.10.1 (10 December 2026)

Patch release: the gaps a new user met before reaching the next brick in the clean-environment
test of the v0.10.0 wave (3 December 2026): reuse of entry outputs in conda environments, the
command line, and the H&E tissue mask; then the owner's follow-ups of 4 December 2026
(`describe --id`, `tissue-mask` creating a masks folder, `declare-masks --ignore`, the
`A_DESCRIPTION_REQUIRED` fix). The histogram table, the description and the manifest version
are unchanged; one optional output-folder file (`ignored_masks.toml`) and one optional manifest
key (`ignored_masks`) are new. A v0.10.0 reader of a run that uses them ignores the key and so
refuses the skipped label images as unrecorded: refused, never silently wrong.

### Fixed

- **Reading a JPEG image stays within its memory estimate on Python 3.13** (#652). glibc keeps
  a freed buffer inside its heap resident, and successive JPEG pieces do not always reuse the
  previous piece's place, so the heap holds the encoded bytes of two pieces and three decoded
  pieces at once. The estimate counted one and two: a whole-plane read of progressive RGB JPEG
  tiles measured up to 5.1 MB against an estimate of 4.9 MB on CI. JPEG reads are now planned
  with the new terms (`JPEG_ENCODED_PIECES`, `JPEG_DECODE_COPIES` 3), so their blocks are
  somewhat smaller. No output value changes; other compressions are unchanged.
- **The notebook keeps each setting you chose, key by key** (review bw, blocker B1). A setting
  you edited or loaded (also one equal to the value shown) is kept when the values shown are
  worked out again: another output folder, one without an earlier run, or a press refused
  because another route published a run in between. Before, choosing another output folder
  replaced edited exclusions, `verify_content` and intensity limits; an empty one left another
  folder's histogram settings when one of them was edited; a refusal restored a whole group for
  one edited key; and a loaded `min_central_bins` was lost. Every key you did not choose shows
  the run now recorded, else the default, as on every route. Ticking "Use the recommended
  settings" sets back the bin count, the histogram settings and the memory limit, and keeps them
  so; it also resets the hidden `min_central_bins` (set only from a settings file) to its
  default, which it did not before.
- **A run is bound to the generation it used** (review bw, blocker B2). `RunResult` has
  `manifest_sha256`, the manifest it published under its lock; the notebook binds its next press
  to that run, so a run another route published after the lock was released is refused
  (`earlier_run_changed`) instead of overwritten with the values shown. `preprocess_dataset`
  refuses a `RunRequest` resolved against another plan (experiment, output folder or earlier run;
  `RunRequest.plan_target`), and a `run_options` mode bound to another earlier run. A
  `RunRequest` built by hand (its `plan_target` None) is now refused too: requests come from
  `resolve_run_request(plan, ...)`, or give `preprocess_dataset` the settings themselves.
- **Another experiment folder with the same output folder shows the run it is bound to** (review
  cb, blocker B2). When another route published in the output folder after the notebook showed
  its settings, choosing another experiment folder (same output folder) bound the next press to
  the new run but kept showing the older run's settings, so the run wrote those values as if
  chosen. Every setting you did not choose now shows the run the press is bound to, as for
  another output folder; the ones you chose are kept.
- **Loading only `min_central_bins` unticks "Use the recommended settings"** (review cb; owner
  decision 79). The box stayed ticked over a value it does not recommend; ticking it sets the
  default back.
- **No printed Windows command names another folder** (review bw, blocker B3). On Windows a word
  holding `%`, `!`, `$`, a backtick, `"` or a typographic quote, which `cmd.exe` or PowerShell
  expand or interpret even in double quotes (PowerShell runs `$( ... )` there), is never put in a
  command: the command says `"<type the path by hand>"`, and the word is printed on a separate
  line that is not a command; the user guide (Reference E) says how to type it. Every command
  refuses a word holding the placeholder before it reads or writes anything
  (`typed_by_hand_placeholder`; review cb, blocker B1): an optional word such as an `--exclude`
  path need not name anything, so the pasted placeholder only warned `excluded_path_not_found`
  and the run analysed the image the user had excluded. The `check` command's note now also
  lists a `--mask-axes` word to type by hand, which its command already replaced.
- **A near-square pixel size is no longer said to be refused.** `non_square_pixels` warned at any
  Y not equal to X and said the bricks measuring lengths "will refuse such an image". MorphoFeature
  (owner decision of 27 November 2026, MorphoFeature #278) and MorphoObjects' own entry read sizes
  within a 1e-3 relative difference as square, at their mean, and record both sizes. Above 1e-3 the
  warning and its refusal text are unchanged; within 1e-3 a new plain note, `near_square_pixels`,
  says so. Wording only: no recorded or measured value changes. The tolerance is the registered
  constant `SQUARE_TOLERANCE`.

### Added

- **`CANONICAL_ID_COLUMNS` and `canonical_ids(fov)`** (owner decision 114 of 9 December 2026;
  `fov_identity.py`, exported from the package root). The names under which every brick writes
  the canonical IDs right after `position_id` in its FOV-level and object-level tables
  (`repeat_group`, `condition_id`, `technical_repeat_id`: experiment-v1 §3.4, Spec ADR 0001
  SQ8), so one brick's table reaches MorphoCoverage, which pairs repeats by `repeat_group`.
  `canonical_ids` gives them for a `Fov` or a `FovSelection`, in that order, as the published
  description gives them, and raises `RunInputsError` naming the image when one is missing (a
  `Fov` built by hand); nothing is taken from a folder label. `RunInputs` already gave the IDs
  (`Fov.repeat_group`, `FovSelection.condition_id`, ...): nothing read changes. Contract
  "RunInputs" section; `tests/test_canonical_id_columns.py` (Spec `v03`, `v33`).
- **The dataset workflow from Python** (plan §12 question 96; `docs/python.md`). The step
  functions `scan_dataset`, `describe_dataset`, `register_dataset` (with `FastStatements`, or
  the strict `DraftAnswers` the notebook saves), `validate_dataset`, `plan_preprocessing` and
  `preprocess_dataset`, exported from the package root; with `register_masks`,
  `validate_masks`, `generate_tissue_masks`, `segment_dataset` and every result, answer and
  refusal type in `morphobricks_preprocessing.workflow`. `describe`, `check`, `run`,
  `declare-masks`, `masks` and `tissue-mask` call them (words and exit codes unchanged, except
  the `check` additions under Fixed). Strict answers are checked with the notebook's own folder
  check and published by the one description writer under one hold of the lock (no draft file
  is written); without `image_type`, `preprocess_dataset` takes the one type the description
  declares, as the notebook does (`image_type.described_image_type`, now shared by both; the
  command line uses the same rule: `--image-type`, the description's type, then the earlier
  run's; the type the headers suggest is shown, never applied).
  Statements and choices of the wrong kind are refused, never coerced: `comparable="False"`,
  an unknown `image_type`, a plain string for a list of channels or images, an empty channel
  ID, or `overwrite="False"` raise `TypeError` or `ValueError`.

- **`histogram_metrics` from the package root (Spec ADR 0014 S8).** The Otsu threshold,
  separation, foreground fraction and entropy of a plane histogram (`image_qc.histogram_metrics`,
  the one implementation CellPatcher imports) is re-exported in `morphobricks_preprocessing`
  and its `__all__`. No behaviour change.

### Changed

- **Normalization 0.11.0: its notes are shown as notes, not intensity warnings** (owner
  decisions 136 to 138 of 10 December 2026). Normalization 0.11.0 says when an intensity check
  could not be made, with `info` notes (`image_outlier_not_assessable`,
  `repeat_shift_not_assessable`, `saturation_not_assessable`). The notebook's intensity panel
  stopped on them with a `KeyError`, and with it the statistics step and the plots; the panel,
  the printed checks and the run report counted them as warnings. `IntensityReport` now has
  `.warnings` and `.notes`; the notes are listed in their own **Notes** section of the notebook
  panel and the printed checks, in plain text, and are not counted as warnings nor written to
  `report.json`. Normalization 0.11.0 judges shifted repeats only in a condition with at least
  4 biological repeats (#134): for a condition with fewer, the notebook says plainly "Shifted
  repeats were not checked: this needs at least 4 biological repeats", with the condition's
  number of repeats. Cells are unique individuals, so only biological repeats show whether a
  result reproduces; the images (fields of view) of one repeat do not count as repeats.
- **Gates from MorphoBricks-Spec `spec-2026-12-08`; the five deferred constants registered (L34, owner
  decision 65 of 8 December 2026).** `tools/gates/` is re-vendored from the Spec tag (G6 literal types, scoped
  `Owner-decision:` trailers). Registered with the literal scan on: `mask_scan.INSIDE_PIXEL_SHARE` (0.5),
  `mask_scan.SAME_OBJECTS_IOU` (0.5), `mask_scan.GROUPED_MEDIAN_PIECES` (2.0), and the unbalanced-images
  warning bounds, renamed from `dataset.LOW`/`dataset.HIGH` to `dataset.UNBALANCED_IMAGES_LOW` (0.5) and
  `dataset.UNBALANCED_IMAGES_HIGH` (2.0); the notebook's outlier-limit widget bound is the new constant
  `notebook_plots.OUTLIER_LIMIT_MIN` (0.5). No value changes. `dataset.LOW`/`HIGH` were not public API.

- **One run-request resolver on every route (owner decision 10 of 7 December 2026).** The
  run's settings are resolved by one function, `run_request.resolve_run_request(plan,
  settings)`, on every route: Python's `preprocess_dataset(plan, settings=...)` (a settings
  file, a mapping of its sections, or a `RunRequest`), the command line's new
  `run --settings FILE`, and the notebook's new **Load settings** / **Save settings** (step 3,
  the same TOML file). Each `[common]` key is taken from the settings when they name it, else
  from the earlier run's recorded value, else from the default; a command-line option wins over
  the file. `[common]` and `[cellpose]` are unchanged (no key moved). **Behaviour change:** a
  partial file changes only what it names. Before, `preprocess_dataset(settings=...)` took
  complete settings (`load_settings` fills every key it does not name with its default), so

  ```toml
  settings_version = 1

  [common]
  outlier_limit = 4.0
  ```

  over an earlier run with a robust histogram range and `min_images = 3` reset the range to
  `minmax` and `min_images` to 5, and so recomputed every row; it now keeps the robust range
  and `min_images = 3` and changes only the outlier limit. Outputs for a given set of values
  are unchanged. `tests/test_route_equivalence.py` runs one partial file on Python, the command
  line and the notebook (identical outputs) and checks that an unnamed key keeps the recorded
  value. `memory_limit` is recorded by the run but, as before, not taken over (given, else the
  default).

- **Images read Auto at once on every route (owner decision 11 of 7 December 2026).** The
  command line's `--workers`, `RunMode.workers`, `preprocess_dataset` and `defaults.toml` now
  default, as the notebook already did, to `"auto"` capped at half the memory available when
  the run starts (rounded down to 0.1 GiB; `run.workers.default_workers`), and to one image at
  a time when that memory cannot be read or is below 0.5 GiB. With that default cap only, a
  dataset whose largest image does not fit is read one image at a time instead of refused
  (`image_over_max_ram` stays the refusal of a cap you give). `--max-ram` alone now caps the
  default Auto (it needed `--workers auto`), `--max-ram 0` / `max_ram = 0` mean no cap, and
  `--max-ram` with a number of workers is still refused. The outputs are byte-identical for
  any number of workers (`tests/test_run_workers_bytes.py`); only the progress lines may come
  in the order the images finish. `RunMode.workers` is `None` by default (the Auto default);
  `RunMode(workers=1)` reads serially as before. **`workers = "auto"` in a settings file (and
  `--workers auto`) without `max_ram` now means the default cap** (half the memory available);
  `max_ram = 0` is Auto without a cap. From Python, `RunMode(workers="auto")` still means Auto
  without a cap (`RunMode()` is the default). On the command line a worker option wins over the
  `--settings` file as one choice (owner decision 10): `--workers N` drops the file's
  `max_ram` (before, refused), and `--max-ram` drops the file's number of workers
  (`run_request.layered_workers`; the notebook's **Load settings** lays a file over its own
  choice the same way). The default is planned by the run itself, under its lock, on the
  images it still has to read (resumed and reused images are not read): the notebook shows a
  preview and gives no workers or cap to the run until you choose them (review br blocker 1;
  before, it gave the cap it computed when it opened, from every image, as a cap you chose).
  An early interruption may leave fewer images to resume, as the number of images read at once
  is larger (owner decision 35).

- **The default's one-image-at-a-time read is reported and recorded (owner decisions 36, 51).**
  When the default cap cannot hold the largest image to read, the run reads one image at a time
  and says so: the warning `default_cap_read_serially` (the images, the cap) in
  `discovery_report.json`/`.txt` and the command line's output, and the line "Read one image at
  a time: ..." in its summary. Each published generation has a new **execution record**,
  `run_execution.json`, beside the manifest: the workers chosen (`"default"` or the number),
  the images read at once, the cap and where it comes from, the memory figure the default is
  taken from (`available`, `physical` on macOS, or `unknown`) and why the default read one image
  at a time (`largest_image_over_default_cap`, `memory_unknown`, `default_cap_below_minimum`). It
  names its generation's `manifest_sha256`; it is not in `run_manifest.json`, changes no
  manifest byte or digest, and no run or brick reads it. `RunResult.serial_reason` gives the
  same reason.

- **Route tests check every manifest digest before masking it (bm B1).** Before
  `manifest_sha256` is masked for the comparison, each route's own `run_manifest.json` is
  hashed and every reference to it (`discovery_report.json`, `discovery_report.txt`, the
  records) must name that digest (`tests/manifest_digests.py`). The refusal test drives the
  notebook's own Run (blocked until the description is saved, nothing written) and records why
  it cannot reach `A_DESCRIPTION_REQUIRED`. New `tests/test_route_equivalence_cellpose.py`:
  the standalone Cellpose notebook and `workflow.segment_dataset` write the same masks and
  `segmentation_record.json` (deterministic stand-in Cellpose) and refuse a missing GPU alike;
  the combined notebook's Cellpose cells are a listed follow-up in the register.

- **CI `gates-pin` job (bm B3).** The vendored gates are checked against the Spec at
  `tools/gates.PIN` (`spec/tools/vendor_gates.py --into . --check`), as in MorphoCoverage; the
  3.11 gate step runs with `shell: bash` on every runner.

- **ADR 0014 gates (MorphoBricks-Spec ADR 0014, accepted 5 December 2026).** The Spec's shared
  gates (S9), vendored into `tools/gates/` and pinned in `tools/gates.PIN`, run G1-G10 in
  `tools/check.py` and CI against `tools/gates_baseline.json` (only shrinks; compared with the
  base branch in CI, with the register), reading the register `tools/gates_register.toml` (G3);
  `tests/test_route_equivalence.py` runs one described experiment through Python, the command
  line and the notebook and requires identical outputs (every file, by the Spec's
  `equivalence.py`) and refusals (G10). The shared `code_rules.py` now comes with the gates
  (`tools/gates/`), its SHA-256 test replaced by the pin test. Fixed on the way: the labelling connectivity and the TIFF memory
  estimates are defined once; six modules were labelled the layer they are; the H&E rule
  defaults to `he_tissue_v2` on every route (Python required it; owner decision).

- **One description service and one folder check for the notebook and Python (L9, Spec ADR
  0014 S3).** The notebook's *Check and save* and `register_dataset`'s strict answers now call
  the same orchestration, `description_service`: the candidate (`build_candidate`), its check
  with the publication's re-confirmations (`review_candidate`, `confirmations_for`) and the one
  writer (`publish_saved_draft`, the notebook's saved draft under the generation it checked;
  `publish_answers`, Python's answers held in memory). The notebook's *Check folder*,
  `validate_dataset` (`check`) and strict answers start from one folder check,
  `dataset_check.check_folder`. The route test now drives the notebook's own cards and buttons
  from the raw folder (it no longer publishes the notebook's description with the command
  line) and compares strict answers between Python and the notebook. No output, refusal or
  default changes: every file each route writes is compared.

- **One core, thin interfaces (owner request of 5 December 2026).** Every workflow rule now
  lives once in the Python core; the command line and the notebooks only read options or
  widgets and render results.
  - `run` prints `plan_preprocessing` and runs `preprocess_dataset`; its own copies of the
    earlier run's inputs, `--missing-as-singleton`, the settings over the recorded ones and the
    image type are gone (`dataset_check.taken_over` is now the run's own
    `run.recorded.resolve_inputs`, so `check` and `run` also take the earlier run's mask axes).
  - **Image type, one rule (owner decision):** given, else the one type the description
    declares for every acquisition, else the earlier run's (`image_type.run_image_type`); the
    headers' suggestion is shown, never applied. `run` prints where the type comes from.
  - The notebook's mask step calls `check_mask_step` (`MaskValidation.failure` names why no
    report was written); `convert-mask` and the notebook's conversion card call the new
    `workflow.convert_masks` (a declared mask with no recorded file is refused, #481, also on
    the command line); the notebook's H&E card calls `generate_tissue_masks` (it still
    requires a run with a masks folder, and names the rule used); the suitability of an RGB
    position is one rule (`run_inputs_tissue.tissue_problem`).
  - The notebook's run is `plan_preprocessing` (given step 1's folder check, so no header is
    read again) then `preprocess_dataset`; its folder check writes `check`'s own report
    (`dataset_check.check_findings`: with a published description it now includes the
    description's refusals, as `check` does); *Check and save* and Python's strict
    description take their re-confirmations from one function (`channel_moves.
    publication_terms`).
  - A reopened description is one rule (`published_answers.reopen`): Python's
    `scan_dataset(...).published_answers` now takes back the date of a repeat whose layout
    changed, as the notebook does, and a strict description is refused while such a date is
    kept (`stale_confirmations`) or a comparison is unanswered (`description_candidate.
    unanswered_references`, `refused_names`, shared with the notebook's *Check and save*).

- **Command-line wording (independent review of v0.10.1, owner answers of 4 December 2026).**
  Every subcommand has a description and examples in `--help`; option help is rewritten in plain
  language. Success lines say what was saved and where, then print the next commands with the
  user's own options, shell-quoted (`describe --publish`, `check`, `run`, `convert`,
  `calibrate`, `declare-masks`, `tissue-mask`, `masks`). Refusals say what was refused, why and
  what to do, with commands on their own lines (`A_DESCRIPTION_REQUIRED`, ID reasons in
  `describe --id`, undeclared mask types with each representation's meaning, an unreadable
  `ignored_masks.toml`, projection, conversion and tissue-mask refusals); the `zarr` install line
  names the installed release. Issue codes, severities and paths are unchanged. README and user
  guide follow (complete workflow, both masks-folder layouts, `plane_histograms.parquet`).
  `cli_run_options` and `cli_describe_options` hold option definitions moved out of `cli_run`
  and `cli_describe` (line limit); `parse_size` and `add_describe_parser` are re-exported.

### Fixed

- **Run settings keep the user's intent (review br blockers 2 and 3).** The settings file is
  read once: the values checked are the values applied. The effective settings (given over the
  earlier run's over the defaults) are checked as a whole. The run request is bound to the
  earlier run it was resolved against (`PreprocessingPlan.recorded_sha256`,
  `RunMode.recorded_manifest`): a run whose output folder holds another run by the time it
  takes the lock is refused with `earlier_run_changed` before anything is read; plan again.
  A plan therefore serves one run: running `preprocess_dataset(plan)` again after it published
  is refused with `earlier_run_changed` (plan again). The notebook's press is bound to the
  earlier run whose values it shows: one another route published in between is refused, and the
  notebook then shows the run now recorded, keeping every value you edited.
  `RunRequest.sources` says `recorded` only for a value the run takes over (not for intensity
  limits an earlier run did not record, nor for a bin count recorded for another pixel type).
  In the notebook, a bin count you chose (edited or loaded) is kept when the folder is checked
  again; one the new pixel type cannot take stops the run until you choose again. **Save
  settings** writes the bin count also when it is the pixel type's default but you chose it or
  it resets another count the earlier run recorded (before, it was left out, so the file kept the
  earlier count). Without overwriting, a settings file is created exclusively (never over a file
  another program created in between), whole (a folder without hard links gets the checked file
  renamed over an exclusive claim, never written in place). A bin count you chose is kept when
  you change the output folder (owner decision 58). A file's `workers` or `max_ram` replacing
  the other is said: the command line prints one line, the notebook's "Settings loaded" names
  the value replaced (owner decision 55). A stale `run_execution.json` (of another generation
  than the manifest's) is not read (owner decision 57).

- **Cellpose on a CUDA build of PyTorch is no longer refused as "PyTorch was replaced on disk".**
  The loaded `torch.__version__` (`2.15.0+cu132`) was compared with the installed metadata's
  version (`2.15.0`) as exact strings; a local tag on the loaded side alone is now the same
  release. Two different releases, or two different local tags, are still refused.

- **`check` accepts a described experiment whose acquisitions list different channels, as
  `run` does**: for a described experiment it leaves out the experiment-wide comparisons the
  run replaces by the description's own (`channel_names_differ`, `mixed_dtypes`,
  `inconsistent_dimensions`) and adds the checks `run` makes of the description before any
  pixel is read: its layout checks, the declared image types against each unit
  (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` and the image-type issues), and a published
  `morphobricks.toml` that cannot be read (`E_TOML_SYNTAX` and the reader's other codes; `check`
  said nothing about it before). These are printed after the folder check, whose `Checks:` line
  counts only its own issues. A different channel count inside one folder is still refused.
- **`check` checks what the next `run` reads**: without `--exclude` and `--masks`, it takes the
  earlier run's exclusions and masks folder, as `run` does, and says so. A check of an output
  folder whose run used `--masks` checked no masks before.
- **Without `--comparable`, `describe` says where to answer for repeats that are not comparable**:
  the notebook's *Check and save* card (step 1); the command line has no answer for them.
- **`tissue-mask` checks the rule, the `he-mask` extra and every image before it creates a masks
  folder**: a refusal (scikit-image missing, an image not declared rgb or not 8-bit RGB) used to
  come after the folder was created and recorded in the run manifest.
- **`declare-masks --type ... --ignore ...` either applies both or neither**: the `--ignore`
  values (names, a type also declared, a missing output folder, an unreadable
  `ignored_masks.toml`) are checked before any type is declared (`mask_declare.check_ignore`).
- **`describe` refuses the fast-mode options (`--channels`, `--image-type`, `--accept-ids`,
  `--comparable`, `--confirmed-on`) for an output folder whose description is published**: they
  were ignored, so a changed channel list looked accepted. Nothing is written; the message names
  the options, the notebook and another output folder.
- **`describe --publish` exits with status 1 when the image headers contradict the published
  description** (it printed "Nothing to publish" and exited 0, so a script read it as a success).
- **`convert` refuses axis roles that put an RGB image's colours on rows or columns**
  (`rgb_axes_contradict_header`, independent review of v0.10.1). `--axes CYX` on an RGB TIFF
  (stored `YXS`) was written as channels of mixed colours and rows; the conversion now stops
  before anything is written and names `--axes YXC`.
- **OME-Zarr copies are written in spatial chunks, so a later brick can read them in windows.**
  `convert --store ome-zarr`, the notebook's OME-Zarr copy and `convert_experiment(...,
  store="ome-zarr")` wrote each plane as one chunk (the whole Y and X). A windowed route
  (fiberfeatures' `run.execution_route = "patch_window"`, through `RunInputs.window_reader`)
  decodes a chunk whole for any window, so it refused the first patch of a large converted slide
  (`WindowMemoryError`) after `check` had passed. Copies are now written in chunks of one plane by
  at most 1024 x 1024 pixels (`1 x ... x min(Y, 1024) x min(X, 1024)`, bioformats2raw's default;
  `ome_zarr_copy.CHUNK_SIDE`, `chunk_shape`), still uncompressed Zarr version 2 (OME-NGFF 0.4),
  one level (no pyramid: the bricks read level 0 only). Each plane is written as it is read,
  block by block within the memory limit, each block's part of each chunk written in place
  (edge chunks at full size, zeros outside the image, as Zarr 2 stores them); a plane read in
  blocks is never held whole. **Byte identity:** the pixels, the `.zattrs` and the conversion
  record's other fields are unchanged, but a copy of an image larger than 1024 pixels along Y
  or X is new bytes: its `0/.zarray` `chunks` and its chunk files (`0/<plane indices>/<row>/<col>`,
  instead of one `0/<plane indices>/0/0` per plane), so its `copy_sha256` differs. Copies of planes of at
  most 1024 x 1024 pixels are byte for byte as before. A conversion into a folder that already
  holds a copy written before keeps that copy (its plan and content are unchanged): convert
  into a new folder to get the chunked copies.
- **`check` and `run` warn about an OME-Zarr image no window reader can serve**
  (`chunks_too_large_for_windows`, new module `window_chunks`): from the header, the least a
  window reader needs for a window of one pixel, through a cache of one chunk
  (`window_chunks.window_chunk_need`, `windows.smallest_window_memory`), against the memory
  limit; the warning names the images and says to convert the originals again into a new folder
  (for a copy written before v0.10.1) or to save the image with chunks of at most 1024 x 1024
  pixels. `check` uses the default limit (1 GiB); `run` its `--memory-limit`. The same store is
  refused when `WindowReader` / `RunInputs.window_reader` is opened on it with a cache that
  leaves no room for one window (`WindowMemoryError`, naming the chunks and the fix), instead of
  on its first window; a window refused for its memory names the chunks too.
  `tests/test_ome_zarr_chunks.py`.
- **An entry output is reusable in a conda environment** (Spec ADR 0007 RE10). Conda installs
  `setuptools` as an `.egg-info` with no `RECORD`, and `brick_identity` followed every
  requirement of the brick, every extra included, down to it: every record written there was
  `uncertain`, so every rerun and `check` of the output was refused with
  `ENTRY_IDENTITY_UNCERTAIN: ... (setuptools: RECORD missing)`. The installers `pip`,
  `setuptools` and `wheel` are now neither listed nor followed in the identity's closure
  (`entry_identity.INSTALL_TOOLS`): no brick computes a value with them. Any other library
  without a `RECORD`, or editable, still makes the identity uncertain (ADR 0007 (b)); a name a
  brick passes in `libraries` is identified whatever it is. An output whose v0.10.0 record lists
  one of them is another identity for v0.10.1 (`ENTRY_OUTPUT_EXISTS` naming it); upgrading
  preprocessing changes every brick's identity anyway, preprocessing being one of its libraries
  (plan §12 question 93).
- **A first run under an uncertain identity says so.** `write_entry_record` writes the record and
  warns with `EntryIdentityWarning` (text from the new `identity_warning`, both re-exported) that
  the output will never be reused, naming the reason and the fix, instead of only the next run
  failing.
- **The refusal's fix names the actual cause.** When the brick is a released install and a
  library is what is uncertain, the fix of `ENTRY_IDENTITY_UNCERTAIN` names that library (no
  `RECORD`: reinstall it with `pip install --force-reinstall --no-deps "<name>==<version>"`; or
  an editable install) and says the brick needs no change, instead of "Install a released
  `<brick>`" (`entry_errors.uncertain_code_fix`, `entry_identity.uncertain_library`).
- **Fast `describe` with images fewer than three folder levels deep** no longer crashes
  (`IndexError` in `cli_describe._unit_of`): images directly in condition folders
  (`exp/condition_x/img.tif`, a documented layout) and an image in the experiment folder itself
  (one OME-Zarr mosaic) take their unit from the discovered leaf folder (`single` for the missing
  levels), as the draft does.
- **`check` reports an undeclared mask type** (an OME-Zarr label image, for example) as `run`
  refuses it, `R_MASK_TYPE_NOT_DECLARED` with the same message and fix
  (`physical_check.undeclared_mask_types`, shared); it exits with status 1, and the report it
  writes records the error too. The message no
  longer says "the masks folder" for label images, and its fix names the type found
  (`--type cells=REPRESENTATION`, shell-quoted), never a guessed representation.
- **`declare-masks` names the right next commands:** without `--masks` it no longer prints
  `run --masks MASKS`; OME-Zarr label images and masks beside the images need no masks folder,
  and the experiment folder is named (`EXPERIMENT`) only when no run of the output folder
  records it.
- **Fast `describe` prints "N open questions (answered by you, in the notebook)" only when
  questions remain:** with `--accept-ids`, `--comparable` and `--confirmed-on` it says the
  options answer them; otherwise it lists only the questions left, its heading naming only the
  options that can answer them (owner, 4 December 2026): an ID with no proposal is answered by
  `--id FOLDER=ID` alone, never offered `--accept-ids`. Counts use `plural`.
- **`tissue-mask` on a run without a masks folder** (owner, 4 December 2026) no longer stops
  with "the run has no masks folder ... Run preprocessing with a masks folder first": it
  creates `<experiment>_masks` beside the experiment (or the new, empty folder `--masks FOLDER`
  names), records it by running preprocessing again with it, as `run --masks` records one
  (unchanged images are not read; `tissue_masks_folder.create_masks_folder`), and says so in one
  line. A non-empty existing folder is never adopted. Its messages: a refusal names the image
  once (it was repeated, "a.tif: no tissue mask written. a.tif is not an image of this run");
  the next steps print the `declare-masks --type ID=binary`, `run` and `masks` commands with
  the folders, no longer `source_channels` (which `declare-masks` cannot set), and name the
  region as a brick's settings do, `region_mask = "<ID>"`, not `MaskRequest(<ID>, 'region')`
  (the notebook card's next steps too).
- **`A_DESCRIPTION_REQUIRED` names both routes** (owner, 4 December 2026): the notebook's
  describe steps, and `describe ... --publish` with its fast-mode options; it named only the
  notebook.
- **`R_MASK_TYPE_NOT_DECLARED`'s fix names `--ignore TYPE`** beside `--type TYPE=REPRESENTATION`.
- **The image-type suggestion of `check` and `run` follows the published description** when it
  declares every acquisition `rgb` and RGB is possible (`image_type.declared_image_type`,
  `review_image_type(..., declared=)`). An OME-Zarr copy written by
  `convert_experiment(..., store="ome-zarr")` from RGB TIFFs cannot itself say it is RGB:
  OME-NGFF 0.4 has no colour field (its `omero` colours are display only) and the conversion
  record does not record it, so the suggestion cannot follow the converter; before, `run`
  recorded such a run as `fluorescence` unless given `--image-type rgb`.
- **The H&E tissue mask kept nothing on scans whose glass is not white.** On the Zenodo 4550300
  H&E TMA cores (glass near (127, 135, 145), photometric tag MINISBLACK read with
  `rgb_header_override = true`), `tissue-mask` printed "kept 0.0 % (nothing kept: an empty
  region)" for every core, so fiberfeatures measured `roi_area_px = 0` and NaN features. The
  channel order, the override and the mask's polarity were correct: rule `he_tissue_v1` fixes the
  white at 255, so against it every pixel of these scans has an optical density of at least 0.22,
  the background never fires, `H >= 0.05` holds everywhere and the whole plane was "nuclei".
  New rule **`he_tissue_v2`** (provisional), the default of `RunInputs.he_tissue_mask`,
  `RunInputs.preview_he_tissue_mask`, `he_tissue_mask_array`, `tissue-mask --rule` and the
  notebook card: v1 on the plane rescaled to its own white, estimated per channel as the median
  of the brightest 0.1 % of pixels (by R + G + B) and applied with normalization's
  `rescale_to_white`. v1's thresholds and sizes are unchanged; v1 itself is unchanged and still
  offered (`rule="he_tissue_v1"`). Kept share on cores 1B_D9 and 2B_A6: 0.0 % -> 46.8 % and
  44.4 %; on white-glass slides (CMU-1) v2 is within 0.4 points of v1, and identical when the
  brightest pixels are 255; blank slides keep nothing. A mask written under v1 is not reused under
  v2 (another rule record): use a new output mask ID. `TissueMaskPreview.white` gives the white
  used (`None` under v1). Regression fixture: a 320 x 320 crop of core 1B_D9
  (`tests/data/he_core_1B_D9_crop.npz`, CC-BY-4.0, with its generator). Design:
  `docs/design/he-tissue-mask.md` ("`he_tissue_v2`").
- **The two plane memory figures are named apart** (the owner's run of the formin OME-Zarr
  mosaic, 30720 x 36864, 3 channels, `uint16`, chunks 1 x 1024 x 1024, 4 December 2026). `run`
  warned that its planes "would need up to 38.0 GiB" while `xyc_plane_memory`, the bound
  `RunInputs.read_plane` enforces and the next bricks check, gave about 14.8 GiB for the same
  plane. Both figures are right and measure different things: the run's
  (`PlaneLayout.memory_estimate`) is **one channel** read whole *and measured*: the chunks it
  touches (2.1 GiB), the plane (2.1 GiB) and the histogram's working arrays (33.8 GiB: the
  normalization brick's upper estimate of 32 bytes per pixel for an integer plane) with the
  image QC sums; `xyc_plane_memory` is the pixels of **all three channels** in one
  `(C, Y, X)` array with no histogram (4 planes and 3 copies of the chunks). No number
  changes; the texts now say which is which: `planes_read_in_blocks` (and the notebook's run
  plan) says "too large to measure whole ...: one channel and its histogram would need up to ..."
  and that reading all channels without a histogram needs another amount; `read_plane`'s `PlaneMemoryError` says "the pixels
  only: no histogram is computed". Tested on a lazily written OME-Zarr store of the mosaic's
  size (metadata only, `tests/zarr_tree.Unwritten`).
- **`link_outside_folder` says why and what to do.** A link in the experiment (or masks) folder
  to an image or OME-Zarr store kept elsewhere (`exp/ctrl/rep1/formin_mosaic.zarr ->
  /data/formin_mosaic.zarr`) stays refused: the "contain" rule is the owner's decision of 2
  November 2026 (#81, plan §12 question 64; a run reads, fingerprints and records only what is
  inside the selected folder). The message now says that the images behind the links are not
  found and why, and the fix says to move (not copy) the data into the folder, instant on the
  same drive, or to put the experiment's folders on the drive that holds the data, instead of
  "Copy or move the files". Whether to offer an opt-in that follows such links is asked in plan
  §12 question 95 (proposed, not decided).

### Added

- **`describe --rgb-header-override [FOLDER]`** (fast mode, with `--image-type rgb`): records
  `rgb_header_override = true` on every acquisition, or on the acquisition folders named
  (repeatable), exactly as the notebook's Image type card does, for colour scanner TIFFs whose
  header says *minisblack* (for example the Zenodo 4550300 cores). Refused with a channel list,
  an unknown folder, a published description or `--strict`. Both forms
  together are refused, and so is the option without `--channels` (the message says what is
  missing). The fast-mode refusal of such images (`R_FAST_LAYOUT_CONTRADICTION`) names the RGB
  header override once in its action (from a flag set when the issue is built, never a search
  of the text), and `describe` adds a line naming the option; the shared texts that `run` also
  prints name only the notebook, since a published description is changed there.
- **`describe --id FOLDER=ID`** (fast mode, repeatable; owner, 4 December 2026) names the ID of
  any condition, biological-repeat or technical-repeat folder, so a folder whose name cannot be
  an ID (`control`, `files`: `E_FORBIDDEN_FIELD`) is no dead end on the command line. The ID is
  adopted exactly as typed and checked with the notebook's rules (`Draft.confirm_id`:
  forbidden names, case collisions, an ID used twice, `single`); a refusal names the option to
  give again (`--id control=<ID>`) and nothing is written. A label used at two levels takes
  `condition:`, `repeat:` or `technical:`. Without `--channels` it shows the draft with the IDs.
  Refused for a published description or `--strict`. New modules `describe_ids` and
  `describe_questions` (the question texts, moved from `cli_describe`).
- **`declare-masks --ignore TYPE`** (repeatable; owner, 4 December 2026) lets the runs skip an
  OME-Zarr label image or mask type they do not use, instead of refusing it as undeclared. The
  list is `ignored_masks.toml` beside `morphobricks.toml` (version 1, keys `version` and
  `ignore`, read strictly; the description has no field for it), written under the output
  folder's lock. `check` and `run` leave those types out of mask discovery
  (`find_masks(..., ignore=)`); the run records the list and the file's SHA-256 in the manifest
  (`ignored_masks`, optional), so `RunInputs.open` does not count them as unrecorded masks and
  refuses a list changed, added or removed since the run (`RUN_FOLDER_STALE`). A declared type
  cannot be ignored; declaring a type takes it off the list. An unreadable file is the error
  `ignored_masks_invalid`. `--type` is no longer required (`--type` or `--ignore`). New module
  `ignored_masks`.
- **`convert --store ome-zarr`** writes every image that is read as an OME-Zarr copy (OME-NGFF
  0.4, `<image>.ome.zarr`), as `convert_experiment(..., store="ome-zarr")` and the notebook do;
  RGB TIFFs included. Default `ome-tiff`, as before. The user guide (§5) shows the H&E route:
  `convert --store ome-zarr`, `describe --image-type rgb`, `run`.

## v0.10.0 (3 December 2026)

Minor release with a **breaking change of file format**: the histogram table is
`plane_histograms.parquet`, schema version 6 (MorphoBricks-Spec ADR 0008), with run manifest
version 6. Pins normalization at its v0.10.0 tag (`1bdeb81`, the merge of CellMigrationLab/morphobricks-normalization#125; while the wave was built, its branch commit `62eb84e`).
Histograms and every number computed from them are unchanged; only the storage and the
manifest's table digests change.

### Changed (Spec ADR 0008)

- **`plane_histograms.parquet` replaces `plane_histograms.csv`**, written and read with
  normalization's writer and reader (`pyarrow>=18`, now a stated dependency). Every
  `OUTPUT_FILENAME` user follows: publication (`MOVED_IN_ORDER`), the result's table path, reuse,
  the log-target guard and the notebook pages. A run over an earlier version 5 folder recomputes
  every row, publishes `plane_histograms.parquet` and **removes the old `plane_histograms.csv`**
  (reported as removed; the publication may remove that one file besides
  `mask_relationships.json`).
- **Run manifest version 6.** It records **`histogram_table_sha256`** (the file's bytes:
  integrity, compared by `RunInputs`, reuse and publication) and
  **`histogram_table_content_sha256`** (the content digest, PQ6: identity, the same across
  `pyarrow` versions and platforms), both mandatory, with **no `csv_sha256` alias**: a version 6
  manifest missing either, or holding `csv_sha256`, is refused as a manifest of another version.
  `versions` also records `pyarrow`. `RunManifest.csv_sha256` is now
  `RunManifest.histogram_table_sha256`, with `RunManifest.histogram_table_content_sha256`.
- **Version 5 manifests stay readable** (owner decision 10 of 1 December 2026): such a run
  folder's manifest reads, but `RunInputs.open` refuses its version 5 table with
  `RUN_FOLDER_VERSION` ("histogram table version 5; this one reads 6. Run preprocessing ...
  again into the same output folder; nothing is converted."), and the next run recomputes it.
  Only version 6 is written.
- **`RunInputs`** reads the table through every check of normalization's reader and refuses one
  whose content digest is not the recorded one.
- **Provenance records the content digest:** the ADR 0007 entry's
  `run_folder.plane_histograms.content_sha256` is the table's content digest (its `file_sha256`
  the file's), and the scaling fit's `record()["plane_histograms"]` holds `content_sha256` and
  `file_sha256` instead of `sha256`.
- **Staging keeps one small Parquet table per source file** (owner decision of
  1 December 2026, after measuring on JUMP Target2, 216 fields, and a 2,000-file tree; draft
  PR #612): `.staging/<id>.parquet`, written and read with normalization's own writer and
  reader, **staging version 3**. A staging version 2 record (CSV rows) is discarded and its image
  read again.
- Serial, 2, 4 and `auto` workers and resumed runs write the same bytes and the same content
  digest in one environment (tests compare both; across environments only the content digest is
  compared).

### Added

- **A run-folder refusal raised while reading ends "The file(s) named were not read."
  (Spec ADR 0007, "A refusal at read time"; CellMigrationLab/MorphoBricks-Spec#84, PR 85).** A file
  found changed after `RunInputs.open` returned, when it is read (`read_image`, `read_plane`, the
  window and mask readers, `description()`, the run-level scaling fit), is still `RUN_FOLDER_STALE`
  with the same code, paths and reasons, but its text no longer claims "Nothing was read or
  written.": other files may have been read by then. New keyword `run_folder_stale(...,
  at_read=False)`; `check_description(..., at_read=False)`. Refusals of the open are unchanged.
- **`RUN_FOLDER_STALE` tells a touched image from a changed one; `RunInputs.open(...,
  verify_content=...)` (owner, 1 December 2026; CellMigrationLab/MorphoFeature#315,
  CellMigrationLab/MorphoBricks-Spec#84).** When the open verifies content, an image whose
  fingerprint differs is hashed (it alone, never the whole run) and its `reason` is `touched`
  (the content is the recorded one: still refused), `content` (it changed) or `fingerprint`
  (gone, or no SHA-256 recorded). Without content verification, and for masks, the reason stays
  `fingerprint`. New `RunFolderError.reasons` (`{path: reason}`); with several reasons,
  `reason` is the strongest (`content`, `fingerprint`, `touched`). The text is the ADR's,
  unchanged. `RunInputs.open(..., verify_content=None)`: None (default, unchanged) follows the
  run; `False` checks fingerprints only and reads nothing whole; `True` asks for the content
  check and is refused for a run that recorded no SHA-256 with the new code
  `RUN_FOLDER_CONTENT_NOT_RECORDED` (`run_folder_content_not_recorded`, in `RUN_FOLDER_CODES`;
  `paths` is the run folder; ahead of Spec ADR 0007, pending MorphoBricks-Spec issue 84). A brick no longer needs to wrap
  `run_inputs.content_changed`. **Changed for a caller that matched `reason == "fingerprint"`**
  on an image of a content-verified run: it is now `touched` or `content`.

- **The run-level fits and the border rule move to preprocessing (MorphoBricks-Spec ADR 0012,
  accepted 30 November 2026; folds in CellMigrationLab/MorphoFeature#299).** One source for each
  piece every brick computed on its own:
  - `RunInputs.repeat_groups() -> RepeatGroups` (FP1): the repeat group of every condition and
    biological-repeat folder from the published description, `record()` with MorphoFeature's
    keys, refused with `missing_repeat_group` or `repeat_group_conflict` (codes unchanged).
  - `fit_scaling(inputs, settings, channels, *, fovs=None, source="plane_histograms") ->
    ScalingFit` (FP2): normalization's `scope_groups` and `fit` per group, from the run's plane
    histograms (fingerprints and content checked again, binning checked when used) or from the
    images (`source="images"`); `ScalingFit.record()`, `by_repeat_name(clip)` and
    `by_fov(clip)` (the `scaling` parameter providers read).
  - `border_labels(labels, name)` and its label check `checked_labels` (FP9), moved from
    CellPatcher, unchanged.
  - The `FIT_*` refusals (FP7, `fit_errors`): `FitError` with `code`, `message`, `fix`, `subjects`
    and `paths`; `FIT_HISTOGRAM_BINNING`, `FIT_HISTOGRAM_MISSING`, `FIT_GROUP_UNDEFINED`,
    `FIT_REPEAT_NAME_AMBIGUOUS`, `FIT_NO_OBJECT` (for CellPatcher) and the two repeat-group codes.
  - Byte identity (ADR 0012 T1-T3, T8; `tests/test_scaling_fit.py`): on runs built from the Spec
    fixtures `v01`, `v03`, `v13` and `v30`, the repeat groups, every fitted scaling (4 methods x 2
    scopes, from the table and from the images) and the border labels equal MorphoFeature
    `863f62e`'s on preprocessing v0.9.1, CellPatcher v0.9.1 and normalization v0.8.0, bit for bit
    (`tests/data/fit_references.json`, written once by `tests/data/make_fit_references.py`).

- **The shared pieces of every brick's entry on a run folder (MorphoBricks-Spec ADR 0007, step
  J2-0, accepted with its revision of 30 November 2026).** Nothing here runs a brick; each brick's
  own `run_folder` and `run`/`check` commands build on these, so the wave's bricks pin one
  implementation:
  - `ENTRY_*` constructors (`entry_errors`, ADR 0007 question 11: they live here):
    `entry_setting_missing`, `entry_setting_invalid` (the renamed choice codes, question 13),
    `entry_output_place`, `entry_output_exists`, `entry_output_incomplete`,
    `entry_identity_uncertain`, each returning an `EntryError` with `code`, `message`, `fix` and
    `subjects` (`as_json()` is the one JSON object a command line writes on stderr).
  - The entry settings reader (`entry_settings`, `entry_declaration`; question 10: one file, ADR
    0011's settings file): `read_declaration(brick, defaults.toml, entry_settings.json)`,
    `resolve_settings(...)` (values from the file through ADR 0011's `set_values`, an earlier
    output, the Spec's closed list `SPEC_DEFAULTS` with `keep_border_objects = false`
    (question 12), the notebook's device, or one allowed value; every missing required setting in
    one `ENTRY_SETTING_MISSING`, `defaults.toml` notwithstanding; declared keys only),
    `folder_values` (`channel_ids`, `mask_ids`, `time_points`, `rgb_units`, `fov_keys`, no pixel)
    and `settings_template` (the file to fill, `"<CHOOSE: ...>"` placeholders).
  - The run record `morphobricks_entry.json` (`entry_record`, `entry_identity`, `entry_publish`):
    `brick_identity` (every installed file of the brick hashed against its `RECORD`; libraries by
    name, version, commit and `RECORD` SHA-256; Python, machine, threads), `build_record`,
    `write_entry_record`, `check_entry_record`, `EntryResult`, the reuse-or-refuse rule
    `reuse_or_refuse` (RE10), `default_output` (`<run folder>__<brick_id>`),
    `check_output_place`, `staging_folder` and the exclusive `publish` (`renameat2` with
    `RENAME_NOREPLACE` on Linux, an exclusive `mkdir` elsewhere).
  - The notebook card "Run on a validated folder" (`notebook_entry_card.EntryCard`), built from a
    brick's declaration only.
  - Test helpers for the bricks' conformance suites: `testing_spy.decoder_spy` (every call that
    decodes pixels, by route) and `testing_folder_states` (the folder states of row E2).

- **`declare-masks`: declare masks added after preprocessing without the notebook (#587).** Masks
  segmented after a run (Cellpose on the output, for example) could be declared only in the
  notebook; a headless user, a LabConstrictor tool or an agent had to edit `morphobricks.toml` by
  hand before `run --masks` accepted them. `morphobricks-preprocessing declare-masks --output OUT
  --type Cells=instances [--type Nuclei=instances] [--masks MASKS]` and the public function
  `mask_declare.declare_masks` add the `[masks.*]` tables. The representation is stated, never
  defaulted. The ID is the folder name or the one given (`TYPE=REPRESENTATION:ID`); an invalid
  one is refused, not repaired. The file is published by `publish_description` (lock, base
  SHA-256, the reader's checks). A retry with the same answers writes nothing, and a mask type
  declared otherwise is refused. The `R_MASK_TYPE_NOT_DECLARED` refusal now names the command.
  `tests/test_declare_masks.py` runs `run --masks` (refused), `declare-masks`, `run --masks` and
  `masks` from the command line.

### Changed

- **Every run-folder refusal of `RunInputs.open` has its Spec ADR 0007 code (#598, in part).**
  One constructor per code in the new `run_folder_errors` module, each returning a
  `RunFolderError` (a `RunInputsError`) with the ADR's text, `paths` and, for a stale folder,
  `reason` (`fingerprint`, `content` or `added`): `RUN_FOLDER_NOT_A_RUN` (no folder, or no
  manifest and no stopped run's report), `RUN_FOLDER_VERSION` (a run manifest, histogram table,
  conversion record or, by the owner's answer to ADR 0007 question 8, **a run report** of
  another version: no longer `RUN_FOLDER_REPORT_UNREADABLE`), `RUN_FOLDER_STALE` (a recorded image,
  mask, table, design, calibration, description or conversion record changed or gone, a
  `calibration.csv` added), `RUN_FOLDER_MOVED` (every recorded image, or mask, missing where the
  run read it), `RUN_FOLDER_UNRECORDED` (`UnrecordedFilesError` is now a `RunFolderError`),
  `RUN_FOLDER_BUSY` and `RUN_FOLDER_LAYOUT` (the folder rules, and a link refused by the link
  rules). **Breaking for a caller that matched the old texts** (MorphoFeature's match of the
  "N images changed" text, its `run_verification.py`): match the code instead. OME-Zarr images
  without the `zarr` extra are `ZarrNotInstalledError` (`zarr_not_installed`, the run's own code),
  their message unchanged. The other refusals of `RunInputs` (a manifest that contradicts its
  description, a mask recorded without axes, a caller's path that is no image of the run, ...)
  keep their own text and code, as ADR 0007 keeps them.

- **Settings: load, modify, save, run (MorphoBricks-Spec ADR 0011).** The run's settings and the
  Cellpose settings are declared once, with their default, unit and help, in the package data
  `defaults.toml`: section `common` (the run: `mode`, `verify_content`, `workers`, `max_ram`,
  `memory_limit`, `bin_count`, `histogram_range`, `robust_quantiles`, `min_central_bins`,
  `outlier_limit`, `saturation_limit`, `min_images`) and section `cellpose` (`model`, `device`,
  `diameter`, `flow_threshold`, `cellprob_threshold`, `normalize`, `batch_size`).
  `morphobricks_preprocessing.settings` exposes the five functions every brick shares,
  `default_settings(section=None)`, `load_settings(path_or_mapping=None)`,
  `update_settings(settings, changes)`, `save_settings(settings, path)` and
  `request_parameters(settings, section=None)`, plus `run_arguments(settings)` (the keyword
  arguments of `run_experiment`) and `cellpose_settings(settings)` (the Cellpose `Settings`).
  A settings file is TOML (JSON by suffix) and may keep only what it changes; every value is
  checked by the classes the run and Cellpose use when settings are loaded, updated or saved.
  `_brick_settings.py` and `_brick_settings.PIN` are the Spec's module vendored byte for byte
  from MorphoBricks-Spec `ce7c0c7` (`tests/test_brick_settings_pin.py`); `tests/test_settings.py`
  holds the defaults file equal to `run_experiment`, `RunMode`, `HistogramSettings`,
  `IntensityCheckSettings`, the Cellpose `Settings`, the command line's defaults and the
  notebook's widgets. No run option is added (the `settings` command below writes a settings
  file). Not settings: the experiment description, the run manifest and the records.

- **`settings`: write the effective settings from the command line (MorphoBricks-Spec ADR 0011;
  owner, 30 November 2026).** `morphobricks-preprocessing settings [-o FILE] [--from FILE]
  [--section NAME ...] [--overwrite]` writes the defaults, or `--from FILE` merged onto them by
  `load_settings`, every value checked: TOML, or JSON for a `.json` name, to `-o FILE`, or TOML to
  the standard output without `-o`. `--section` keeps `common` and the sections named. An
  existing file is replaced only with `--overwrite`. An unknown section or key, or a value the
  run or Cellpose would refuse, is refused with the settings module's message (exit status 1),
  and nothing is written. The command reads no experiment and writes nothing else. New helpers
  in `morphobricks_preprocessing.settings`: `limit_sections`, `settings_text` and
  `write_settings` (exactly the sections held; an existing file refused unless `overwrite`).
  `tests/test_cli_settings.py`.

- **Requires morphobricks-normalization v0.9.0** *(superseded: this release pins normalization v0.10.0, see above)* (ADR 0011 settings, the shared scope words
  `biological_repeat | fov | plane | patch`). The core dependency and the `he-mask` extra use the
  identical URL at `@v0.9.0` (normalization `a58ced4`). Preprocessing's outputs are unchanged:
  it never relied on normalization's default scope and never passes `image` (its tests name the
  scope `biological_repeat` explicitly).
- **The notebooks' starting values are read from `defaults.toml`:** the Cellpose forms' model,
  device, thresholds and batch size; the run step's mode, memory limit, histogram range and robust
  quantiles; the intensity checks' limits. The values are those of v0.9.1.

### Breaking

- **Through the dependency: normalization's default scope is now `biological_repeat`** (it was
  `image`, now named `fov`). Code that builds `NormalizationSettings()` from the normalization
  installed with this package and relied on the default gets parameters pooled over the
  biological repeat. Migration: pass `NormalizationSettings(scope="fov")` for the former
  behaviour, and replace `scope="image"` with `scope="fov"` (`image` is still read as `fov`, with
  a `DeprecationWarning`). Nothing in preprocessing changes.
- **`RunInputs.open`'s run-folder refusals have new texts and codes** (Spec ADR 0007; see
  Changed): a caller that matched a message ("changed or missing since the run", "holds no
  run_manifest.json", "histogram table", ...) matches the `RUN_FOLDER_*` code instead. A run
  report of another version is `RUN_FOLDER_VERSION` (a `RunFolderError`), no longer a
  `RunReportUnreadableError`. MorphoFeature and CellPatcher add `RUN_FOLDER_VERSION` in the same
  wave (ADR 0007 R3).

### Fixed

- **One allowed value fixes only a setting that would be asked (Spec ADR 0007, "is not asked: it is
  recorded with source `fixed`").** `resolve_settings` gave the source `fixed` to every string or
  integer setting the folder allows one value for, optional ones included: on a run with one
  mask (Spec fixture v28), an optional mask setting was switched on unasked. Now a `required =
  "always"` setting is fixed as before; one required `when` another value holds is fixed only once
  it is required; an optional (`never`) one is never fixed. `settings_template` writes the one
  value only for an `always` setting. Found by fiberfeatures (CellMigrationLab/fiberfeatures#241).

- **An entry on a feature output records an empty histogram part.** `check_entry_record` accepts `run_folder.plane_histograms` as `{}` (ADR 0007 E8: MorphoCoverage reads no histogram table). The key stays required. A test now pins this.

- **The thread setting is recorded, not identity (Spec ADR 0007 RE7 and E6, as amended by
  owner decision 3 of 1 December 2026; ADR 0004 EW9).** An entry record keeps `brick.threads`,
  but the record's `identity` digest no longer includes it, so two runs that differ only in
  `OMP_NUM_THREADS` (or another thread variable) reuse instead of refusing with
  `ENTRY_OUTPUT_EXISTS`. Found by CellMigrationLab/fiberfeatures#241.
- **`"all"` for a channel list setting is accepted (Spec ADR 0007 R2).** `resolve_settings`
  checked a value's type before the `channel_ids` `"all"` rule, so `"all"` for a `list[string]`
  channel setting was refused as "not of type list[string]", although `settings_template` offers
  it and the ADR makes it an allowed value. `"all"` is now accepted for a setting whose allowed
  values come from the folder's channel IDs, with or without the opened run. Found by
  CellMigrationLab/MorphoRelate#277.
- **`binary_to_instances` on a mask whose Y and X are not its last two axes (#384).** A `YTX` (or
  `YXT`) mask was read plane by plane, stacked as (T, Y, X) and then *reshaped* to its stored shape,
  which moves pixels instead of transposing them, and the labelling took the last two axes as its
  planes: the objects written were wrong, and the lineage's source digest hashed the moved pixels
  under the stated axes. The planes are now stacked and *transposed* to the stored order
  (`ConversionInputs._read_source`), each Y-X plane is labelled wherever the axes put Y and X
  (`_per_plane`), and the output keeps the source's axis order. `TYX` masks give the same bytes as
  before. `tests/test_mask_conversion_axis_order.py` compares `TYX`, `YTX` and `YXT` with an
  independent 8-connected labelling of each Y-X plane and checks both lineage digests.
- **The notebook tests no longer pip-install into the environment that runs them (#619, #614).**
  Cell 1 of the Preprocessing notebooks pip-installs the pinned release when it does not find the
  code it pins. The kernel tests ran it, and whenever the checkout was not found (the notebook's
  `current_version` behind the checkout's, with no editable install) it replaced the package
  under test with preprocessing 0.9.1 and normalization 0.8.0 mid-suite. The copy of cell 1 run in
  a kernel now names this checkout's version (`test_notebook_file.for_this_checkout`, used by
  both notebook files), so it loads this checkout or refuses it as shipped and never reaches pip;
  `tests/no_pip.py` refuses pip install and uninstall as the kernel's first cell and, through
  `conftest.py`, in pytest's process, and the session fails when the installed distributions
  changed (`tests/test_no_pip.py`). Tests only; `src` is unchanged.

## v0.9.1 (27 November 2026)

**Cellpose and Register fixes from the owner's Colab test of v0.9.0 (#574, #579, #580), with the fixes of the external review of the v0.9.1 batch (#584).** A patch release (semantic versioning before 1.0, `docs/development.md`). It holds the v0.9.1 batch #582 (#577: the weights on first use; #578: cell 5's question and wait; #581: #580; and #576, the Preview fix that was already in the v0.9.0 tag through its release branch but never merged into `main`, listed under v0.9.0), the review fixes of #584, and the tifffile 2026.11.26 test fix (#585). No format changes: the manifest, the CSV schema and the description are unchanged; normalization stays at v0.8.0. The block below is the one description of v0.9.1's behaviour: where an entry after it says otherwise (written for #582 before the review), the block is current and the entry is marked *superseded* or *completed*.

**Current behaviour of v0.9.1** (after the external review of #582, bc, 27 November 2026, merged as #584):

- **Consent.** Choosing a model and pressing **Preview**, **Segment** or **Load the model** is the consent to download *that model's* weights file only, pinned and checked. Nothing else is fetched: Cellpose's own fallback and download functions (`cellpose.models.cache_model_path`, `cellpose.utils.download_url_to_file`) are replaced by a refusal while a model is built, under a lock, and put back afterwards (`segmentation_cellpose_guard.no_cellpose_downloads`; any call is a refusal, even one Cellpose catches; a Cellpose without them is refused). Cellpose loads a private, read-only copy of the weights hashed as it is made (`private_copy`): the hash recorded is the hash of the bytes loaded, for built-in weights it must be the pin, and a model file of one's own is hashed before it is loaded. The file identity compared before and after now includes the status-change time. **The DINOv3 code installs with Install Cellpose (owner, 27 November 2026), never from Preview or Run** in the combined notebook: with Cellpose installed but no DINOv3, cell 4 offers the ticked installation of the DINOv3 code only (the SAM models work meanwhile), and a `cpdino` load without DINOv3 is refused, naming that button (`DINOV3_MISSING`; `load_model(install_dinov3=False)` by default). The standalone Cellpose notebook keeps its documented rule (it installs DINOv3 on a `cpdino` model's first load, `install_dinov3=True`). A Cellpose, PyTorch or DINOv3 replaced on disk while the runtime has it loaded asks for a restart (`segmentation_cellpose_runtime`; the installation checks Cellpose and torch too, and a DINOv3 installed after Cellpose was imported); an unchanged runtime is never asked. Both DINOv3 constructors are checked, and the one the model needs.
- **Reads on a folder edit.** Typing or pasting a folder starts no scan, check, restore or run opening; it reads only the earlier run's manifest (the prefill), and the output folder's published description for **Convert a mask** (unchanged). The tissue-mask card no longer opens the run on an edit: the run is opened (every image checked, in a strict run hashed) after **Run** wrote it, or on the card's own **Open the run**. A scan is forgotten, not only hidden, when the boxes change (typing back the scanned folder needs a new scan); a scan or folder check that fails leaves no earlier one usable; one whose folders were edited while it read them is discarded; the earlier check is not current while a new check runs. The time goes on while the one image of a scan is opened.
- **Register the masks.** One press when nothing changed since cell 3's check: that is checked *always* (also when cell 3 already paired the masks) and once more right before the save. The run the press makes is bound to the generation cell 4 segmented (`RunMode(expected=)`, `run.expected.ExpectedSources`): the same experiment and images, each image's fingerprint and, where that generation recorded them, content SHA-256s (so content verification cannot be turned off for it); anything else is `source_not_segmented` and nothing is published. The press is complete only when **Describe the masks** described the run just published; otherwise cell 5 says the masks are not registered yet, why, and that pressing again finishes it (`DESCRIBE_FAILED`). A storage error while the masks' headers are read is a failed folder check (`CHECK_FAILED`), and the "Reading mask headers" line does not stay. One press reads each image whole twice (memo on), and the run folder is the same with the memo on and off (normalized digests of every file, `tests/test_register_memo_parity_bc.py`). A press never runs inside another (`PressInUseError`).
- **Run step.** A press refused for its settings clears the earlier result too (#517).
- Not covered (known runtime limits): the real Cellpose 4.2.1.1 / DINOv3 pairing, Colab and ipywidgets 7.7 frontends are not tested here (headless, with stand-ins); a weights generation recorded without content SHA-256s is bound by fingerprint only.

- **A non-finite ImageJ size is refused by this brick whatever tifffile parses (#585).** tifffile 2026.11.26 returns an ImageJ `spacing=inf` or `finterval=nan` as the text `'inf'` or `'nan'` (earlier releases: the float), so the message now quotes it (`Z: the size 'inf' is not a positive finite number`) and `test_an_imagej_size_that_is_not_positive_finite_is_invalid[inf]` and `[nan]` failed on the exact text. The refusal was already this brick's own (`tiff_size_values._header_size`: a size that does not read as a positive finite float is None, with the reason in `PhysicalSizes.invalid`); the size is unknown with either tifffile. The test now accepts either form of the value, and `test_an_imagej_size_is_refused_by_this_brick_whatever_tifffile_parses` gives the reader each value both as a float and as text (`inf`, `-inf`, `nan`, `Infinity`, `1e999`, zero, negative, not a number), with a positive control (`2.5` and `'2.5'` read as 2.5). tifffile is not pinned. Tests only; `src` is unchanged.

- **cpdino without a runtime restart.** *(Superseded in part: see Current behaviour above; with Cellpose already installed the DINOv3 code is offered by the same button, and a load never installs it in the combined notebook.)* The combined notebook's **Install Cellpose** installs the pinned DINOv3 code (`--no-deps`, no weights) *before* Cellpose when no DINOv3 is installed, so a `cpdino` model loaded after a `cpsam` one needs no restart (Cellpose 4.2.1.1 imports DINOv3 only once, when `cellpose.vit` is first imported). A DINOv3 already installed, at any commit, is left as it is; a failed DINOv3 installation installs no Cellpose and says so. `ensure_dinov3` clears the import caches after installing. The restart check asks for a restart only when it helps: when `cellpose.vit` has no DINOv3 but `dinov3.hub.backbones` imports now (installed after Cellpose was imported); a DINOv3 that does not import at all is refused with its import error (`dinov3_import_problem`), since a restart would not fix it. `tests/test_segmentation_cellpose_dino.py`, `tests/test_notebook_preprocessing_cellpose_install.py`.
- **Register the masks in one press.** *(Completed by the Current behaviour above: the unchanged check is made even when the masks are already paired, and the run is bound to the segmented images.)* Before, the first press always made cell 3's folder check again only to pair the masks folder, that check cleared the confirmed axes, and the press stopped for them; nothing was written until a second press. Now, when the folders and image headers are unchanged since cell 3's check (`register_checks.changes_since_check`: cell 3's check is of the run's experiment, its axes are confirmed, it checked exactly the run's images, and each image's fingerprint is the one its header was read at), cell 5 pairs the masks with the app's own **Check the masks again** (only the masks' headers are read), keeps the confirmed axes and goes straight on to save, run and describe. Anything else makes the folder check again, and the axes stop says what changed ("1 image changed since cell 3 checked the folder (ctrl/rep1/a.tif)"). What is checked, declared and written is unchanged; the run itself checks every header again, as always. `tests/test_register_checks.py`, `tests/test_notebook_preprocessing_cellpose.py`.
- **One press reads each image whole twice, not four times (#578, owner TODO 2).** Within one press, a content SHA-256 already taken is reused while the file's identity is unchanged: device, inode, size, modification time and status-change time, captured when it was hashed and compared at reuse (`content_memo.ContentMemo`, created at the start of the press and passed explicitly: `open_run(memo=)`, `RunInputs` `open_checked(memo=)`, `RunMode(memo=)` for the run's content pass, and the tissue-mask card's opening after the run). A file whose identity moved while it was hashed, and an OME-Zarr folder, are never remembered. Checks across presses, and the run's check before it publishes, never use it. What the rule cannot see is a rewrite that keeps all five values (a file system without a status-change time); the check before publishing still refuses it (tested). The masks are read as before (the mask step's before-and-after fingerprints bracket its pixel read). The viewer redraws of *Check and save* are unchanged (they read one plane for the picture, not a check). `tests/test_content_memo.py`, `tests/test_mask_register_progress.py`.
- **Cell 5 is shown first, then checks the run with its wait (#578, owner TODO 3).** As cell 4 since #575: `register_step` displays the widget in a notebook, then opens the run with `notebook_open_progress.opening` (the phase, "n of N" with the image read, the elapsed time); the cell's own `display(registration)` adds nothing (`notebook_shown_first.ShownFirst`, shared with cell 4). The cell text is unchanged. A refusal found then replaces the question.
- **A binary answer for a Cellpose mask is a coded refusal (#578, owner TODO 1)**: `cellpose_mask_not_binary`, saying why (Cellpose gives each object its own number); a binary mask from elsewhere stays declarable in cell 3, step **Masks**.
- **Folders are read on a button press only** *(completed by the Current behaviour above: the tissue-mask card's opening on an edit, and stale scans)* **(#579, owner decision of 26 November 2026).** Typing or pasting a folder path (experiment or output) never starts a scan, a check or a restore: editing a box only clears what came from the old folders and says to press **Scan the folders** (stepper) or **Check folder** (pages). The restore of earlier work (#547, #566) runs on that press (`_scan_pressed`, `_check_pressed`). The folder check and the quick scan run inside `Wait.ticking()`, so the elapsed time goes on; the results of an earlier check are hidden before each check; a new quick scan ends the earlier check (#520: the rescan of a checked folder could caption one image and draw another); and the comparison phase reports its parts as n of N (`run.preflight.ACQUISITION_PARTS`, "Comparing the images · 2 of 3"). The earlier run's inputs (`_prefill_from_output`, a read of the output folder's manifest only) still follow an edit. `tests/test_folder_press.py`, `tests/test_notebook_restore.py`.
- **The Run step never shows another folder's or an earlier attempt's result (#517).** A new attempt clears the result first, and another output folder clears a result written elsewhere, so the step's chip cannot say done for a run that is not the current one. `tests/test_folder_press.py`.
- **Another experiment folder with the same output folder never inherits the earlier run's confirmations (#519).** The earlier run's inputs are resolved again for the new experiment root (the inputs shown are kept). `tests/test_notebook_prefill.py`.
- **A mask-only recheck pairs the projection warning again (#560).** `run.preflight.remasked` kept the conversion review of the check before, so the `masks_on_projected_images` warning stayed absent or stale after the masks changed; it now recomputes the projection's paired masks and that warning from the same validated record (`projection_run.with_masks`), reading nothing again. Register the masks now takes this path. `tests/test_run_projection.py`.
- **Cellpose: which model runs on which image (#574 item 4).** During **Preview**, "Running cpsam_v2 on ctrl/rep1/a.tif…" with a ticking time, one model after the other for Both (it was "Running … on the preview image" with no time); the batch's progress line names the model ("Running cpsam_v2 · 3 of 10 · <image>"). Tests in `tests/test_notebook_cellpose_preview.py` and `tests/test_notebook_cellpose_preview_stale.py`.

- **Register the masks (cell 5) says in its own cell when its folder check fails, and never crashes on the next press (owner's Colab test of v0.9.0).** When the app's folder check that **Register the masks** makes with the masks folder failed (an `OSError` such as a Google Drive that stopped answering, or a coded refusal), cell 5 said to confirm the axes again in cell 3 (there was no check to confirm), the reason was drawn only in cell 3, and the check had cleared the app's run: every later press and cell 5 run again raised `AttributeError` (`app.preflight` is None in `_app_run`) out of the click handler, with the axes line left on screen. Cell 5 now shows `CHECK_FAILED` with cell 3's reason, whatever the press (nothing is declared, saved or run, as before), and continues once cell 3's check is made again. An unexpected error during a press is shown in cell 5 (`STOPPED`) and still raised. What is checked, declared and written is unchanged. Tests: `tests/test_notebook_preprocessing_cellpose.py`.
- **Cellpose step Folders: the run is opened once, on screen, with its wait (#574, item 2; owner's Colab test of 26 November 2026).** "Step 1 of 4 · Folders" showed nothing for about 4 minutes on ~200 images of 10-50 MB on Google Drive. Cell 4 opened the app's run twice before its widget was shown: once for the notice's refusal (`_refusal`) and once by **Open the run**, and each opening of a `verify_content` run reads every image whole for its content SHA-256 (`RunInputs._check_files` → `content_changed`): 2 whole reads per image, plus the viewer's first image. Cell 4 is unchanged (the pinned release's `segmentation = segmentation_step(notebook)` / `display(segmentation)`): in a notebook `segmentation_step` now displays its widget first itself (`show=` overrides it, None outside a kernel) and the cell's `display(segmentation)` then adds nothing (`SegmentationStep._ipython_display_`, once; it draws the widget with ipywidgets 7's `Widget._ipython_display_` when there is one, as on Colab, else with ipywidgets 8's `_repr_mimebundle_`). Then `SegmentationStep.check()` opens the run once (by **Open the run** when Cellpose is installed and the masks folder known, else for the refusal only): 1 whole read per image. The checks are unchanged: `run_inputs.open_checked(..., checking=)` is `RunInputs.open` (now a call of it, signature kept) telling a callback each phase of `open_checks.OPEN_PHASES` (manifest, image fingerprints, content SHA-256, mask fingerprints, the folders listed for unrecorded files), the `(phase, done, total, path)` of `RunMode(checking=)` (#567); same files, same order, same result and refusals (tests compare both). `notebook_open_progress.opening` shows it with `notebook_progress.Wait` and its ticking thread: the phase, "n of N" with the image read, the elapsed time, then "Opened and checked in m:ss". `segmentation_app(open_now=False)` leaves the opening to the caller. An error that is not a refusal while cell 4 opens the run still leaves the cell, as before (`StepForm.submit(reraise=True)`; a button's stays under it); after an error or an interrupt the line says "Stopped after m:ss." `tests/test_cellpose_folders_open.py` counts the whole reads per image (1, was 2), that the widget is shown before any read, the wait's lines and the identical result and refusal.
- **Cellpose installation: what pip does now, then what it installed (#574, item 1).** Measured in a fresh Python 3.12 venv with real pip (no cache): the shared cell 1 installs preprocessing, normalization (both cloned and built from Git), imagecodecs (27.7 MB), ipywidgets and matplotlib (with numpy and scipy when missing): 42 s the first time, 1.6 s the second (nothing installed); it does not install Cellpose. Cell 4's own **Install Cellpose** step installs `cellpose==4.2.1.1`: 3.2 GB of downloads without PyTorch (torch 2.15 with its CUDA libraries, 3 GB of it), 5-8 s with PyTorch already installed, as on Colab (cellpose, opencv-python-headless 63.7 MB and five small packages). Its `pip` printed to the kernel's output, which a button callback does not show: `cellpose_install.install_cellpose(ticked, output=)` now streams pip's lines (`subprocess.Popen`), and the card shows "Installing Cellpose 4.2.1.1 (with PyTorch): finding/downloading/installing …" with the ticking elapsed time (`notebook_cellpose_install.PipProgress`), then a green card above the component: how long it took and every package pip installed or changed (`installed_distributions`, `install_changes`); a failed install shows pip's last 20 lines. As with `subprocess.run`, pip is killed and waited for when anything stops the reading (an interrupt included), and output that is not UTF-8 is replaced rather than stopping it. The tick, the pinned release, the restart rule and the shared cells 1 to 3 are unchanged.
- **Cellpose: no download ticks; the chosen model's weights download on first use, pinned and checked (v0.9.1, #574 item 3; owner decision of 26 November 2026).** *(Superseded in part: see Current behaviour above; Cellpose loads a private hashed copy of the weights, not the cached path, the file identity also holds the status-change time, Cellpose's own download functions are refused while a model is built, and `load_model` also takes `install_dinov3=False`.)* Choosing the model and pressing **Preview** or **Segment** (or **Load the model** in the Cellpose notebook) is now the consent to download its weights: the "Allow the weights download from Hugging Face" and "Install DINOv3 now" ticks are removed from the model form (both notebooks share it). Cellpose no longer downloads anything itself: the new `segmentation_cellpose_weights.fetch_weights` downloads only the chosen model's file from `mouseland/cellpose-sam` at the pinned commit `WEIGHTS_REVISION` (`7c61431b5fbb`, not Cellpose's moving `main`, and with TLS verification, which Cellpose's own download turns off), through a temporary file kept only with the pinned size and SHA-256 (`PINNED_WEIGHTS`, as Hugging Face lists them at that commit), then hands Cellpose the absolute path. A copy already in Cellpose's model folder is hashed and must match the pin; one that differs is refused, not used and not replaced. The file's identity (device, inode, size, modification time) taken when it is hashed must be unchanged right before Cellpose opens it and after Cellpose loaded it (also for a model file of one's own), else the load is refused: a file gone in between would make Cellpose fetch a model from its moving branch with TLS off while the record carried the pinned hash (review of #577). The download is fsynced before the rename; a local write error (a full disk) is refused as a write error naming the folder, not as a network problem, and a failed rename names the target. A failed or blocked download, or bytes that do not match, is a refusal naming the model and the URL; nothing partial is kept and no other model is used. The notebook shows a "Downloading <model> weights…" line with the megabytes received, a bar and the elapsed time (`notebook_cellpose_download.DownloadLine`), then how long it took; Cellpose's `tqdm` bar is no longer patched (`BAR_LABEL` and `notebook_bar` are removed). *(Superseded: see Current behaviour above.)* DINOv3, the code of the `cpdino` networks (their weights are all in the Cellpose file), is installed at its pinned commit on a `cpdino` model's first load when no DINOv3 is installed (`ensure_dinov3`, before Cellpose is imported); a DINOv3 of another commit is refused, not replaced. The check that Cellpose imported DINOv3 now looks at `cellpose.vit` (Cellpose 4.2.1.1 defines `CPDINO` whether or not DINOv3 imports, so the former `hasattr(models, "CPDINO")` check could not fail). The record's `parameters` add `weights_repository`, `weights_revision`, `dinov3_source` and `dinov3_installed`; `weights_source` is the pinned URL. **API change:** `load_model(model, device, *, progress=None)` (no `allow_download`), `CellposeWorkflow.load` and `load_nuclei` take `(model, custom_model_file, device)`, `LoadedModel` gains `repository`, `revision` and `dinov3_installed`. `normalization`, `eval_arguments` and `inference_parameters` moved, unchanged apart from the new fields, to `segmentation_cellpose_eval` (re-exported by `segmentation_cellpose`) to keep the file under the 600-line rule. `tests/test_segmentation_cellpose_weights.py`; nothing is downloaded in the tests.
- **Cellpose: torch's "Sparse invariant checks are implicitly disabled" warning is hidden while Cellpose runs (v0.9.1, #574 item 5).** Cellpose's `dynamics.py` builds a sparse tensor and torch warns each session. `segmentation_cellpose.evaluate` now runs `model.eval` inside `segmentation_cellpose_model.sparse_warning_hidden()`, which filters only that `UserWarning`, by its message's start (`SPARSE_WARNING`), from the `torch` or `cellpose` modules, inside `warnings.catch_warnings()` (no global filter; every other warning is shown). The checks it is about only validate sparse tensors and do not change results, so nothing is recorded. `tests/test_segmentation_cellpose_weights.py`.
- **The run's masks counter ends at N of N (follow-up of #567).** The mask header check reported "done of N" before each mask and nothing after the last, so the run's wait stopped at "N-1 of N" (preflight's closing `("masks", 1, 1, "")` is a placeholder the wait ignores unless the total is 1). The check now also reports `(total, total, "")` after the last mask; what is read and recorded is unchanged. A stray docstring in `notebook_progress` (the one of `PREPARING` sat after `COUNTED_PHASES`) is back under `PREPARING`. Tests: `tests/test_run_checking_progress.py`, `tests/test_notebook_progress.py`.
- **Cellpose cell 5, Register the masks: a clear question, and every step shown as it goes (#574, items 6 and 7; owner's Colab test of 26 November 2026).** Item 6: the tick box "Declare Cells as separate objects" under a TOML preview was awkward. Each mask type is now asked what it is, with no answer chosen: "Each object has its own number (label image: every cell/nucleus is a separate object)" or "Foreground / background only (binary mask)", with one sentence on why: "We ask because the two are measured differently, and we never guess which one a file is." The TOML is shown only folded (`<details>`) under the question. What is recorded is unchanged (`representation = "instances"` through the app's *Masks* question), and so is the refusal while a mask type is unanswered (the button stays disabled, saying "choose what Cells is", and pressing does nothing). Cellpose gives each object its own number, so the binary answer is refused beside the button, saying so; nothing records it (`BINARY_REFUSED`). Item 7: after **Register the masks** something ran for a long time with nothing in cell 5. *(Superseded: one press now reads each image whole twice, see Current behaviour above and the entry "One press reads each image whole twice".)* Measured with a patched opener (`builtins.open`, bytes read per file) on main: per image of a `verify_content` run (the notebook's default), the press reads every image whole 4 times, each for its content SHA-256 (cell 5's own checks of the segmented run, the app's run, its check before it publishes, and the app's tissue-mask step that opens the run after it), and every mask whole 5 times (the run and its check before publishing, the mask step's fingerprints before and after reading, and its pixels for the piece counts, 1 per mask); a press that stops for the axes reads every image whole once, and showing cell 5 once more. The app drew its own waits in cell 3. Every one of these reads is a check or the data itself, so none was removed: what is read, and the run folder, are unchanged (normalized digests of every file of the run folder, and the reads per file, equal before and after). Cell 5 now shows the press with the waits of #567 (`notebook_progress.Wait` and its ticking thread, `notebook_register_progress.RegisterWait`): "Step k of 5 · <step>" with the elapsed time, and under it the step's own line: the run's checks counted ("Reading each image whole for its content SHA-256 · 2 of 200 · ctrl/rep1/a.tif"), through `segmentation_cellpose_run.open_run(checking=)` (`run_inputs.open_checked` and `open_checks`, the same code as #575, unchanged checks), and the app's own wait lines of its folder check, run and mask step, copied as the app draws them; then "Took m:ss." (or "Stopped after m:ss."). The button is disabled while it goes. Cell 5's text is unchanged. `tests/test_mask_register_progress.py`.
- **`piece_counts` counts the pieces of masks of objects by runs (#69).** It sorted every pixel (`np.unique(..., return_inverse=True)`, most of its time) and labelled each label again in its bounding box, so labels spread over the plane read it once each. Each row is now cut into runs of one label and runs of one label in neighbouring rows that touch (8-connected, from `masks.binary.STRUCTURE`) are joined with `scipy.sparse.csgraph.connected_components` (new pure module `mask_pieces`; `mask_scan.piece_counts` is the same function, imported). On pixel-scale masks (noise, checkerboards) runs are almost pixels and that graph needs several times the memory of the sort, so above `RUNS_PER_PIXEL_LIMIT` = 0.25 runs per pixel the former route is taken, unchanged. The results are byte-identical either way (labels in the mask's pixel type, counts `int64`): a property test compares both routes, forced and as chosen, with the former function, kept in the test as the reference, on random masks of every label pixel type (touching labels, holes, single pixels, edges, corners, no background, empty) and on the benchmark masks; every digest of `tools/benchmark_kernels.py --group masks` is unchanged, including its new pixel-scale cases (`benchmark_inputs.pixel_mask`). On the benchmark machine `piece_counts` of the 4096 px cells mask went from 2.1 to 2.3 s to 0.07 to 0.10 s and one position's scan from 4.9 to 5.1 s to 0.9 to 1.0 s; the pixel-scale masks take the time and memory they took before (`docs/benchmarks.md`). Outside the former results: a mask with a side of length 0 now has no labels, where the former function failed inside SciPy; a mask that is not 2D is refused with a `ValueError` saying so (it was a SciPy `RuntimeError`, or no labels when it was all background). **The mask scan refuses a mask plane of no pixels** (`mask_without_pixels`, naming the mask): before, SciPy's failure in `piece_counts` was its only guard, and with no labels such a plane would have counted as an image and as a plane of at most one label in its mask type's kind. `pair_counts` and the repeated pair work of #69 are not changed. `tests/test_mask_pieces.py`, `tests/test_mask_scan.py`.

## v0.9.0 (26 November 2026)

Tag `v0.9.0` = `669a1f9` (its notebooks pin `338629c`). The entries below are the tag's own `CHANGELOG.md` section; the release PR #509 was not merged into `main`, so they were moved here from `[Unreleased]` in v0.9.1. The tag's own file heads them "v0.9.0 (24 November 2026)", the day the release was first prepared; the tag and the GitHub release are of 26 November 2026, the date used here and in every other record.

**Stable 1: two notebooks, normalization v0.8.0, and the integrity fixes.** A minor release
(semantic versioning before 1.0, `docs/development.md`): the user-facing notebooks are now two,
`MorphoBricks_Preprocessing.ipynb` (images to a run ready for MorphoFeature) and
`MorphoBricks_Preprocessing_Cellpose.ipynb` (the same three cells, then Cellpose segmentation and
mask registration, #441); `MorphoBricks_Cellpose.ipynb` stays until the combined notebook has
passed the owner's Colab test. Normalization is pinned at v0.8.0 (#471, additive). The Spec pin
moves from `bf68d30` to `232fb38` (fast mode, Spec ADR 0006), so drafts written under the old pin
are refused (`spec_commit_mismatch`) and the draft file is version 4. The run manifest stays
version 5; a run's integrity is now checked when it is read and opened (the description's
section digests, unit records and channel coverage, #489, #490, #491), mask headers must be bound
to a fingerprint (#480), and conversion and publication no longer write through links, remove
files they did not write or leave a new description with an old design (#400, #447, #448, #467,
#482, #488, #497). Tagging channels by repeat can override a listed unit with a per-unit
review (#376): a unit whose headers disagree with its row counts only once that unit is
confirmed, fast mode never tags it, and the refusals and confirmations are kept in the draft
(`tag_review`). A whole biological repeat or condition can be removed, its IDs staying listed in
`used_ids` (#283). NumPy 2.0 or later is required. CI runs minimal gates on pull requests and the
full matrix at release; the notebooks' `RELEASE_REF` moves only in the release PR.

- **Follow-ups of #535 and #534 (#543, refs #542).** A spelling of a listed ID that is removed in the same save (remove `rep2`, add `REP2`) is no longer proposed, and `confirm_id` refuses it on the candidate with `E_ID_CASE_COLLISION`; the listed spelling itself stays allowed, so a folder that keeps its ID is unaffected. `draft_from_discovery` now documents that a caller who publishes after a removal must pass `listed_ids=description.used_ids` (otherwise `R_USED_ID_DROPPED`, which fails safe). `read_manifest` refuses a duplicated or unsorted `projection.images` (every tag from v0.5.0 to v0.8.0 sorts the entries by `relative_path`, so valid manifests read as before). The user guide names the removed folders in the per-condition question. `tests/test_draft_answers.py`, `tests/test_notebook_whole_removal.py`, `tests/test_run_projection.py`.
- **Kernel benchmarks and a strict-description-reader benchmark (#544, refs #106 and #505).** Measuring only; no file under `src/` changes. `tools/benchmark_harness.py`, `tools/benchmark_inputs.py`, `tools/benchmark_kernels.py` (histogram, reads, masks, channel identity), `tools/benchmark_reads.py` and `tools/benchmark_description_read.py` record time, traced memory and a SHA-256 of every output on seeded inputs; the baselines and their machine are in `docs/benchmarks.md` and `docs/benchmark_results/2026-11-25-*.json` (not performance claims). The reader benchmark found `description_semantics._repeat_membership` quadratic in the repeats, which #545 fixes. `tests/test_benchmark_kernels.py` runs both tools in `--quick` mode.
- **Cellpose Preview shows only its own result (owner's Colab test of v0.9.0, 26 November 2026).** Some nuclei results of the first Preview stayed on screen after later ones. The result (the card and the figures) was displayed into the step's output area, and its clearing was left to the frontend; a Preview that failed (Cellpose, or the model's load) also kept the earlier result in `previewed` and the Segment step's line still compared with it. The result is now held by one box of widgets (`CellposeWorkflow.preview_box`, the figures as PNG pictures), emptied when Preview is pressed (before the model is loaded); when the output or a mask type changes; when a channel dropdown, a channel number or By tag/number changes (Preview and Segment re-read them; Segment's line then says "not previewed yet"); when a field of the model step changes (model, device, diameter, thresholds, batch size, the nuclei's own model; Segment's line still names what changed since the last Preview); when a model is loaded; and when a Preview fails. The example image dropdown does not clear it: the result names its image. While Cellpose runs, the box says "Running <model> on the preview image…". Nothing is written or recorded by a Preview, as before. `tests/test_notebook_cellpose_preview_stale.py`.
- **The run shows its own folder and header check, and that check is no longer quadratic (owner Colab test of v0.9.0, 25 November 2026).** On a large mixed-layout experiment, *Run* showed "Preparing: checking the folders and the image headers again · 0:00 elapsed" for 10-15 minutes before the first image: the run checks every header again (bound to its fingerprint) with no progress reported, and the elapsed time was redrawn only on a progress report. The run now reports that check through `RunMode(checking=...)` (preflight's `(phase, done, total, path)`, operational only like `workers`; `run_experiment`'s parameters are unchanged), and the notebook shows each phase and each header of how many ("Preparing: reading the image headers again · 120 of 24,000"), with the elapsed time redrawn every second by `Wait.ticking()` while the run works. While it goes, the notebook says that a cell run meanwhile waits for it, and how to interrupt it. Two steps of the check were O(n²): each image's staging key took `MetadataReport.dtype` (a pass over every header) and the mask-name screen compared each image's name with every other one (`mask_names._mask_owner` now looks up the prefixes of the name). The outputs are byte for byte the same (`plane_histograms.csv`, `experiment_design.csv`, `image_qc.csv` of a 4,800-image three- and two-channel tree); the check before the first image took 30.0 s → 10.3 s for 12,000 images and 72-75 s → 24-27 s for 24,000 on local disk (`tests/test_run_checking_progress.py`). In a `verify_content` run (the notebook's default, and any run on a fresh output folder) the run then reads every image whole for its content SHA-256 before the first pixel is read: on Google Drive that pass, not the header check, is what took minutes (owner: about 200 images, 10-15 minutes). It is now reported too, as the phase `contents` (`run.phases.CONTENTS`, "Preparing: reading each image whole for its content SHA-256 · 12 of 200"); what is read and verified is unchanged.
- **Earlier work that does not record its experiment folder no longer leaves the stepper at a dead end (owner's Colab test of v0.9.0 at ca3b3c6).** An output folder holding only saved answers (here an older version's `morphobricks.draft.json`) showed *"The experiment folder it is of is not recorded … Enter the experiment folder and click Check folder"*: the stepper has no *Check folder* button (its check, *Looks right: read all image headers*, stays disabled until **Scan the folders**), and entering the folder showed the same message again, with no scan and no picture. Now the experiment folder entered is scanned at once on the stepper (folder walk and one picture; nothing is written), the message names the stepper's own buttons, and the check, on the user's click, reads the saved answers as always. Saved answers written by another version of the software (`DraftFileError` `unknown_version`, `unknown_key` or `spec_commit_mismatch`; the owner's file is format 3, `unknown_version`) are not earlier work (`EarlierWork.old_answers`): one line says they are not used and the file is left as it is, and the experiment folder entered is scanned and shown as above (an early **Scan the folders** click, before the typed folder reached the kernel, is made good when it arrives). The same scan follows a record and a run that name different folders. Each message names the buttons of the layout shown (the stacked pages say **Check folder**). Tests: `tests/test_notebook_restore.py`.
- **A saved repeat order is never replaced by an abandoned *Yes* (review of #546 at e40f1ad).** On a reopened per-repeat draft, picking *Yes*, filling its row with rep1's order and going back to *No, per repeat folder* showed rep1's order in every repeat row, under "Pre-answered from your saved tags", and one Submit published it for every unit. A row's own saved tags now rank above a broader choice of the session (`channel_scope.seed`: the row's choice, its saved tags, a broader choice, the header names), and the "Pre-answered" note goes at the first change of the answer or of a row. Tests: `tests/test_notebook_channel_guide_reopen.py`, `tests/test_channel_scope.py`.
- **A reopened strict channel draft is never turned into fast mode (review of #546, F1).** The guided step's fast-mode tick is hidden and only Submit sets it, so an unpublished draft does not hold it: reopened, a per-repeat, per-unit or one-list-per-count draft was ticked by default and opening Channels wrote `channel_layout` = the first unit's order with every unit `channels_from = "experiment"`, and *Check and save* published every unit in that order. Opening the guided step now writes nothing, an unpublished draft with saved per-unit tags and no `channel_layout` reopens unticked (`TagMatrix.tick_for_draft`), and the question is answered as the draft is (`channel_scope.scope_of_draft`: fast mode *Yes*; a strict draft the broadest answer whose rows reproduce every saved tag, "Pre-answered from your saved tags"; else "Saved per-unit tags are kept"). Every folder colour still states R, G, B, now right after the image-type answer instead of on opening. The per-unit grid of the Python-interface pages keeps its behaviour (its fast mode tags from headers on opening by design; see the PR). Also: a unit whose images disagree records no other row's tags in its refusal; *Same order within each biological repeat folder*; a row filled from a broader choice says so; per unit, a blank row keeps that unit as it is; the image type's button reads *Validated ✓* after a save. Tests: `tests/test_notebook_channel_guide_reopen.py`, and the #281, #279, mode-switch alias and #257 flows through the guided step in `tests/test_notebook_channel_guide_flows.py`.
- **The channel step is a question, a few rows and one Submit (owner design of 25 November 2026).** The owner's Colab test of the v0.9.0 candidate found the tagging widget buggy: every dropdown change saved the draft and redrew the page (lag), there was one row per unit even when every image had the same channels, and values jumped after being picked. The shipped notebook (the stepper) now asks **Is the channel order the same for the whole dataset?** (with the channel counts when they differ). *Yes* opens one row of dropdowns per channel count; *No* asks **Same order within each biological repeat** (one row per repeat folder and count) or **Tag every imaging unit** (one row per unit). Dropdowns change only the form (no draft write, no redraw; choices are kept across redraws and answer switches, and a narrower row starts from the broader choice). **Submit** checks every row and the image headers with the #376 rules (`repeat_tags.repeat_fill`, the same refusal snapshot) and saves the tags, their aliases, the tag review and the statement in ONE draft write through `TagGrid.commit(..., then)` (`R_DRAFT_CHANGED` and every other save refusal apply). A unit whose header contradicts its row is listed and released only by an action on it (the override, a one-click confirmation, or a row of its own that fits its header). Recording: *Yes* with one count is fast mode (`channel_layout`, Spec ADR 0006); several counts, per repeat and per unit are strict per-unit files, each unit holding its row's list (no Spec change). Header names are evidence only and no longer tag a unit with no click in this step. New modules `channel_scope` (pure), `notebook_channels_guide`, `notebook_channels_submit`, `notebook_channels_summary` (split from the grid). The pages of the Python interface (`channels_step()`) keep the per-unit grid; the override editor now updates its highlights in place instead of redrawing the page. Tests: `tests/test_notebook_channel_step_acceptance.py` (eight scenarios clicked through the stepper, each published file checked by the Spec reference validator), `tests/test_notebook_channel_guide.py`, `tests/test_channel_scope.py`; the stepper tests of the per-unit grid pin it with the `legacy_grid` fixture. Human script: `docs/colab-release-check.md` step 10.
- **The image type is answered once for all folders, whatever their channel or image counts (owner, 25 November 2026).** **Use for all folders** stays the one answer when the headers differ (nothing pre-filled; the line now says to choose one type for all folders, and **Set per folder…** opens only when the answers differ). After the answer, every folder whose header does not fit it is listed under the line with its next step (a colour header answered separate channels: `R_IMAGE_TYPE_CONTRADICTS_HEADER`; three interleaved samples under a non-colour header answered colour: the RGB header override, Spec RH1) instead of the whole answer being blocked; the rules themselves are unchanged. *Colour (RGB)* for all is recorded only when every folder has three channels, and its refusal names every folder that cannot be colour. In the shipped notebook the image type is a form like the channel step: the box, each folder's radio buttons and the RGB header override box only change the form (no draft write, no redraw; each folder's note says *Not validated yet*), and **Validate** (the former *Use for all folders* button) checks that every folder has a type and saves every folder's type and the override in ONE draft write, then the channel step opens (asking first when it replaces saved answers). The pages of the Python interface keep saving each choice. Acceptance scenarios 9a-9c and 10 in `tests/test_notebook_channel_step_acceptance.py`.
- **The notebook restores an output folder's earlier work as soon as the folder is set (v0.9.0, owner decisions of 25 November 2026).** When the output folder is typed or chosen (or follows a new experiment folder) and no check is on screen, `notebook_restore` looks at what it holds (`earlier_work.earlier_work`) and restores it through the existing paths: (1) the folder check runs as **Check folder** runs it, but each image whose fingerprint equals the one recorded in the new `check_headers.json` (written by every notebook check, `check_record`) keeps its recorded header and is not opened (`preflight(..., recorded=...)`, `Preflight.headers_reused`); a record of another experiment folder, of other software versions (this package, normalization, NumPy, tifffile, Python, zarr), of other header fields, or that cannot be read reuses nothing, and the message says why; (2) the saved draft, the saved description and the earlier run's settings are read as Check folder reads them, and the steps open on the first step still to do (nothing is confirmed for the user); (3) a run whose manifest is of this experiment and of the saved description as it is, with exactly the images analysed now, each unchanged, and that opens as a brick opens it (`RunInputs.open`: manifest version, table, design, `calibration.csv`, conversion record, images and masks; its refusal is shown otherwise; `earlier_work.run_mismatch`), is shown on **Run** with its report, intensity checks and next steps, and the combined notebook's cell 4 takes it (`notebook_cellpose_app.app_folders` falls back to `restored_run`; `RunInputs` checks it again). A message says what was restored, from when, and what was read again; **Start fresh** forgets the restore without changing or deleting any file; another output folder clears what was restored from the first; an error while restoring clears it and says so. The experiment folder, when empty, is taken from the record or the manifest; when the two name different folders nothing is restored and the message says they disagree. The folder boxes are read once typed (`continuous_update=False`: Enter, Browse or leaving the box), so a folder passed through while typing is never restored or written to. Once the user answers, confirms, saves or runs after a restore, the state is theirs: another output folder then behaves as after a manual Check folder (#98). An embedding brick without the output folder restores nothing. User guide §4 and §6. `tests/test_notebook_restore.py`, `tests/test_check_record.py`.
- **Cellpose: a compact four-step widget (owner, 25 November 2026).** `segmentation_app` (the combined notebook's cell 4) now shows the segmentation with the Preprocessing app's stepper (`notebook_stepper.Stepper`: a strip of chips, Back and Next, one step on screen, answers kept): **Folders**, **Output and channels**, **Model and preview**, **Segment**. Step 1 checks the masks folder at once with the guard every write uses (`segmentation_handoff.check_masks_folder`, formerly `_check_folders`: not the run's output folder or the experiment, nor inside or around either) and shows the run's images with the preprocessing image viewer (`notebook_cellpose_view`, read with the axes, channel IDs and fingerprint the run recorded). Step 3 has no load button: **Preview** loads the model the first time and reuses it for other images, other settings and Segment; it loads again only when the model, its file, the device or the nuclei's own model changed (`CellposeNotebook.load_on_preview`). The output choice lists what each output writes and reads beside it, the nuclei's own model and settings sit in a visible box shown for Both, and each Cellpose setting has a one-line help saying which way to move it (Cellpose 4.2.1.1's docstrings and GUI tooltips). A weights download shows as one `tqdm.auto` bar and Cellpose's INFO log lines are dropped, its warnings shown in a card (`notebook_cellpose_download.quiet_cellpose`); what is loaded is unchanged. The *What to do next* form and cell are removed. The Segment step shows one line of exactly what it will use (model, device, every setting, and the nuclei's own model and settings for Both), amber with what differs when that is not what the last Preview used (not blocked; `notebook_cellpose_summary`). A model file overwritten at the same path is loaded again (its size and modification time are part of `model_choice`), and the model step's chip is not done while the form shows another model than the one loaded. Cellpose's import-time advice to install DINOv3 unpinned is replaced by a note naming the notebook's pinned *Install DINOv3 now* tick. Records and outputs are unchanged.
- **`segmentation_cellpose.next_steps_lines` is replaced by `next_step_line` (API change).** `next_steps_lines` (several numbered lines, re-exported from `segmentation_cellpose`) is removed; `next_step_line(mask_types, masks_root, *, register_with=None)` returns the one line shown after a batch. Callers of `next_steps_lines` must switch to it. `tests/test_notebook_cellpose_stepper.py`; human test script `docs/testing/cellpose-stepper-human-test.md`.
- **Quick fixes B (24 November 2026): channel QC, previews, notebook cards and state, results lifecycle.**
  - **Mutual channel swaps are chosen by strength, never by channel name (#395).** A third channel swapped with one of a mutual pair overwrote its partner, so one channel was in two "look swapped" warnings. Candidate mutual pairs are now ranked by strength, the larger of the pair's two cross distances (smaller is stronger), and taken greedily from the strongest, each channel in one pair at most; a channel not in a chosen pair keeps its plain "does not look like X but like Y" warning. When pairs sharing a channel are within `pair_tolerance` (0.5 by default, a recorded limit since the entry below) of each other, none is named: a new warning `ambiguous_channel_swap` names every channel of the group, each with its distances, and says to check them all (`ChannelFinding.alternatives`; notebook row "Swap, pair unclear", its plot label lists every alternative). Channel names and image order no longer decide (with A at 1000/125/5000, B at 4000/500/20000 and C at 800/100/4000, a unit whose B shows C's reference and whose A and C show B's now gives "B and C look swapped", not "A and B"). Warning-only, as before. Contract §14.1, user guide. `tests/test_channel_identity_pairs.py`, `tests/test_notebook_channel_identity.py`.
  - **Ambiguous-swap wording (#395 re-review).** The warning now says that the pairs are within `PAIR_TOLERANCE` robust deviations of each other in the larger of their two cross distances, and, for a channel with several alternatives, that those alternatives look alike in the other units, which is why no pair can be chosen. A three-cycle (A shows B, B shows C, C shows A) stays three plain look-alikes (documented, tested). `PAIR_TOLERANCE` and its computation are unchanged. Tests only otherwise.
  - **The swap tolerance is a recorded limit (owner decision of 24 November 2026).** The constant `PAIR_TOLERANCE` that decides between a clean `possible_channel_swap` and an `ambiguous_channel_swap` is now `ChannelIdentitySettings.pair_tolerance` (default 0.5, `PAIR_TOLERANCE` is that default): a finite number of at least 0 (a negative, NaN, infinite, boolean or non-number value is refused; at 0 only exact ties are ambiguous), written to the run manifest's `channel_identity` with the seven other limits and read back from it, so a verdict can be reproduced from the manifest. The ambiguous warning and the printed limits name the tolerance used. Limits recorded without `pair_tolerance` (written by this branch before this change) are read with 0.5, explicitly: earlier code used 0.5 as a constant, and no released version recorded these limits or gave `ambiguous_channel_swap` (the check is not in v0.8.0, whose manifests have no `channel_identity` and still read as None), so an absent key only means that no ambiguity rule was recorded. Every other key stays required. Like the other channel-check limits it has no command-line option or notebook field (the settings API only). The manifest version does not change. Contract §9 and §14.1, user guide. `tests/test_channel_identity.py`, `tests/test_channel_identity_pairs.py` (the near-tie cases with tolerances 0.3, 0.5 and 0.8), `tests/test_channel_identity_run.py`.
  - **Cached preview planes are keyed by the confirmed roles (#428).** `PreviewCache` keys held the path, fingerprint and coordinates but not the roles, so one file read as `ZCYX` and then `CZYX` showed the first reading's pixels. The key now holds the mapping's axes, roles and singleton roles (also for the discard after a rewrite). `tests/test_preview.py`.
  - **A view of fewer than one channel is refused before any read (#433).** `ViewRequest(shown=...)` and `header_channels(..., shown)` raise a `ValueError` naming the value when it is not a whole number of at least 1, instead of an `IndexError`, `AttributeError` or `ZeroDivisionError` after reading. Any whole number (`numbers.Integral`, so NumPy integers too) is accepted and kept as an `int`; `bool` is refused (`header_preview.checked_shown`). `tests/test_image_viewer.py`.
  - **A plane that cannot be read is the H&E tissue-mask card's and command's refusal (#469).** The preview and the write of the card, and `tissue-mask`, now catch `PlaneReadError` (`PlaneMemoryError`, `CompressionNotBoundedError`) and `OSError`: the card replaces "Computing the preview…" with the message and hides an earlier preview; the command prints the image's refusal and exits 1, without a traceback. `tests/test_notebook_tissue_mask.py`, `tests/test_cli_tissue_mask.py`.
  - **Converting a declared mask the run recorded no file of is refused (#481).** The *Convert a mask* card said "The mask is converted." with nothing written; it now shows a red card naming the mask ID and its source type, and writes nothing. The run's manifest is read at the click (the card refreshes on the description only), so no stale state disables the button. `tests/test_notebook_mask_conversion.py`.
  - **An empty row fold drops its earlier rows (#514).** `RowFold.arrange` kept the last fold's rows (and their images and callbacks) in its hidden box when nothing folded; it now empties the box and its line. `tests/test_notebook_row_fold.py`.
  - **The quick-scan role row follows the image's shape (#521).** An image with the same axis letters but other lengths kept the earlier image's lengths in the labels; the row is now rebuilt for another shape, and the roles chosen for those letters are kept. `tests/test_notebook_scan_axes.py`.
  - **The technical-details log keeps only the lines it shows (#523).** `_LogCapture.lines` is a `deque` of the latest 500 lines instead of every record of the session. `tests/test_notebook_log_capture.py`.
  - **A run that writes its table forgets the earlier statistics and answer, even at the same path (#524).** The statistics, tiles, plot, table checks and the partial-presence answer were cleared only when the table's path changed; a rerun to the same path kept them for a new table. `_forget_comparison()` now clears them on a path change and after every run that wrote its table. `tests/test_notebook_extra_stain.py`.
  - **Refused percentiles hide the earlier statistics (#527).** Percentiles out of 0 to 100 (or NaN, inf) left the previous table, tiles and plot on screen; they are now hidden with the refusal (also for a missing table). The table's checks and the partial-presence answer stay: the table did not change. `tests/test_notebook_statistics_refused.py`.
- **The strict description reader is linear in the repeats (#505).** Phase 5's `E_REPEAT_ID_SHADOWS_SOURCE` check (`description_semantics._repeat_membership`) compared every repeat ID with every member's source repeat and normalised both (NFC, case fold) for each pair: 36 million normalisations at 3,000 repeats. Each key is now computed once and the members are grouped by key in their listed order, so the issues (codes, paths, values, order) are the same; nothing accepted or refused changes. Median read (benchmark of #544, one 4-CPU Xeon 2.10 GHz container, same inputs and output digests before and after): 26/594/6,132/64,437 ms before, 18/194/621/2,444 ms after, for 100/1,000/3,000/10,000 repeats; growth exponent 1.95 before, 1.14 after from 3,000 to 10,000 (what remains is mostly the TOML decoding). `tests/test_description_semantics_shadows.py` checks the whole reader against the pair-by-pair scan on every vendored Spec fixture, and case, NFC and case-fold collisions.
- **A calibration target of only slashes is refused, never the whole experiment (#390, owner decision of 24 November 2026).** `calibration_entry` trimmed trailing separators before it checked for an absolute path, so `/`, `//`, `\` (and `.\`, `./.`, `.//`, `././`) became `.`: a line `/,X,0.5,um` in `calibration.csv`, `calibrate --size / XY 0.5 um` or the notebook's calibration card silently stated the size for every image. Such a target is now refused with `CalibrationTargetRootError` (a `ValueError`, reason `calibration_target_root`), naming the target and saying to give `.` for the whole experiment: `calibrate` and the notebook change nothing. Only `.` and `./` are the whole experiment: **`.\` and `./.`, accepted before as the whole experiment, are no longer accepted**, and **a hand-edited `calibration.csv` line whose target is `/` (or another of these), read before as the whole experiment, now stops the run with `calibration_unreadable`** naming the line, the file kept (`calibrate` and the notebook always write `.`, so only a hand edit has such a line). Other targets are unchanged. User guide §5 and §8. `tests/test_calibration_root_target.py`.
- **A failed Check folder clears the earlier check and says what to do (#101).** `check_folder` restored the button but had no `except`: a storage error during a recheck (an `OSError` from a Google Drive that stopped answering) ended in a raw traceback, and the earlier check, its labels, roles and confirmations stayed shown as valid. It now clears them (as a changed folder does; nothing can be run), shows a red message with the error, the folder and what to do (check that Google Drive is mounted, then check again), puts the traceback in Technical details, and the button works again. The clearing also covers what the shipped `steps()` notebook shows of a check (a clearing hook, `_clear_check_views`, that the stepper overrides): the Images page's axes and image-type lines and copies note, the Axes page's *Confirm these axes* offer (hidden and disabled), its axis status, the projection and OME-Zarr cards and the viewers over the checked images; and the recommended bin count (`Recommended: … bins`) of the earlier pixel type. It covers an error while the new check is shown (the results, the settings, the axis and run steps), a storage error while a changed folder's output hint and earlier run are read, and an interrupt (`KeyboardInterrupt`: cleared, then raised); the changed-folder path clears through the same hook. Storage errors (`OSError`) and the package's coded refusals are reported. *Decided (24 November 2026, review of #528):* any other exception, `RuntimeError` included, is a programming error and is raised after the state is cleared (the red message names it), rather than shown as a readable card as the issue first asked: a card would hide a defect to report. `tests/test_check_folder_errors.py`, `tests/test_check_folder_errors_steps.py`.
- **A whole biological repeat or condition can be removed (#283).** Removing every folder of a repeat (`ctrl/rep2` and `drug/rep2`), every folder of a condition, or renaming a condition folder on disk (`drug` to `drugB`, the new folder keeping its own ID), then answering **Yes, remove**, was refused at save with `R_USED_ID_DROPPED at used_ids.repeats` (or `.conditions`), so there was no way forward. The notebook's draft knew only the IDs the lineage had already retired, so the ID of a repeat or condition removed now fell out of `used_ids`. The draft now carries the published file's whole registry (`Draft.listed_ids`, set by `draft_from_discovery(..., listed_ids=...)` when a saved description is reopened) and every description built from it keeps it (experiment-v1 §4.9: `used_ids` is append-only; removing an entity keeps its ID listed). The removal publishes only on **Yes, remove**, as before, with its `removed` records (§4.6, §10); the removed ID stays retired, is never proposed again and is refused if typed (`R_USED_ID_REUSED`). `tests/test_notebook_whole_removal.py` checks the published file and records with the Spec's `refval.py` and `refrecords.py`.
- **`binary_refusals` refuses unbound mask headers for the whole inventory before any read (#490, from the #502 review of #480).** It refused a file found without `bind=True` only when that file's turn came (`scan_fingerprints`), so the bound `binary` files before it were read first, the `MaskUnboundError` named one file, and an unbound file of a mask that is not `binary` passed. It now calls `refuse_unbound` on every file of the inventory first: every unbound file is named (`mask_header_unbound`) and nothing is read. Its docstring lists `MaskUnboundError` under Raises. The mask step's own inventories are found bound, so its behaviour is unchanged. `tests/test_binary_refusals_unbound.py`.
- **The section-digest check is tested on runs of other shapes (#490).** #501's tests built runs from `v08` (with masks) only. `tests/test_manifest_section_digests.py` now also opens runs of `v01` (no masks), `v41` (fast mode) and `v43` (fast mode, RGB units with the header override), checks `section_digests()` against the published description's and that a wrong digest of each section is refused. Tests only; these runs already opened correctly.
- **The manifest's channel coverage is checked against the published description at open (#490).** `experiment_description.channel_coverage` was checked only to be an object, so a manifest edited after the run (a status, a count or a lacking unit changed, a repeat or channel dropped or added) still opened. `RunInputs.open` now recomputes `channel_coverage(description)` from the published description whose SHA-256 it checked and refuses any other record with `ChannelCoverageMismatchError` (a `RunInputsError`, `manifest_channel_coverage_mismatch`), naming the field and each biological repeat that differs; the manifest is never repaired. Partial and unavailable channels recorded as the run wrote them open as before. No current `RunInputs` or resolver code reads the coverage; writer output and manifest version (5) unchanged. `tests/test_manifest_channel_coverage.py`.
- **The published description model is immutable all the way down (#489).** `read_published_description` parses the same bytes once and gives every reader in the process the same `Description`; the dataclasses were frozen, but their tables (`conditions`, `channels`, `repeats`, `used_ids`, `masks`, a repeat's `members`, a member's `technical_repeats`) were plain dicts, so one consumer's `description.conditions.pop("CTRL")` changed what a later `RunInputs.open`, `description()` or section-digest check saw while the file and its SHA-256 still matched. Every table is now a read-only `MappingProxyType` over a copy the model alone holds, made by the constructor (`__post_init__` of `Description`, `Repeat` and `Member`), and `used_ids` values are tuples; a change raises `TypeError` (`AttributeError` for `pop`, `clear`, `update`). The field types stay `Mapping` and the constructors' signatures are unchanged; reading, iterating, `dict(...)`, `==` and `dataclasses.replace()` behave as before. A model pickles and `copy.deepcopy`s through plain dicts and is rebuilt read-only (a `mappingproxy` itself does not pickle); `dataclasses.asdict()` of a model, and `json.dumps` of one of its tables, now raise (`dict(...)` first). Cost: building the model from a parsed document takes 0.44/5.4/19 ms instead of 0.32/3.9/14 ms for 100/1000/3000 repeats (under 1% of the strict reader's parse of the same bytes, which runs only on a cache miss); a cached read copies nothing. `tests/test_description_immutable.py`.
- **The description's unit records are checked when the manifest is read and when a run is opened (#491).** `RunInputs` took the unit identities from `experiment_description.units` as recorded: a record without `repeat`, `condition` or `technical_repeat` raised a bare `KeyError`, one naming a unit the published description does not declare was used as if it did. Reading the manifest now refuses a record that is not an object holding `repeat`, `condition`, `technical_repeat`, `channels` and `image_type_header_verified` of their types (each identity field must be non-empty text), or that holds a field the run does not write, with `ManifestUnitRecordError` (`manifest_unit_record_malformed`); `RunInputs.open` refuses a well-formed record that is not a unit of the published description (unknown identity, a unit recorded twice or not at all, other `channels`, other `channels_from`, a declared `rgb_header_override` the description does not declare) with `UnitRecordMismatchError` (`manifest_unit_record_mismatch`). Nothing is filled in or repaired. **Compatibility.** No run that opens today is refused: a manifest without `units[i].channels` is one written before v0.5.2, and the manifest version gate already refuses those. v0.5.0 wrote manifest version "2" and v0.5.1 version "4"; only version "5" is read (`manifest_versions.py`), so a v0.5.0 or v0.5.1 run is refused with `UnsupportedVersionError` before its unit records are looked at (version 5 first appeared in v0.5.2, so the changelog note above that no run before v0.5.1 is read understates it: v0.5.1 runs are refused too). Those runs must be run again: `channels` is a unit's confirmed channel list, which the old manifest does not hold, and it is never guessed or filled in from the current description. Every v0.5.2 and later run records `channels`. An older reader also refuses a unit field that a newer writer added (a field it does not know is `manifest_unit_record_malformed`): deliberate, as a reader must not use a record it cannot check.
- **The manifest's description section digests are checked before a consumer sees them (#490).** `RunInputs.section_digests()` and `resolve_request()`'s provenance gave later bricks, for their cache keys, whatever `experiment_description.section_digests` the manifest held, checked only to be an object: a manifest edited after the run could give `{"channels": "0" * 64}` and still open, since the description's own SHA-256 was unchanged. Reading the manifest now refuses a record that does not hold exactly `conditions`, `channels`, `repeats` and `masks`, each 64 lowercase hexadecimal digits (`ManifestSectionDigestsError`, a `ManifestFormatError`, `manifest_section_digests_malformed`), and `RunInputs.open` recomputes the digests of the published description whose SHA-256 it checked and refuses every section recorded otherwise, including swapped sections (`SectionDigestMismatchError`, a `RunInputsError`, `manifest_section_digest_mismatch`). Each message starts with its code and names the field; the recorded digests are never filled in, repaired or overwritten. A manifest from the writer is unchanged and opens as before; the manifest version stays 5. `ManifestFormatError` gains `code` (None unless set). `channel_coverage` is not checked here.
- **The mask scan refuses masks whose headers are not bound to a fingerprint (#480).** `scan_masks` accepted an inventory found without `bind=True` (`find_masks`, or `preflight` without `bind_headers=True`): its masks had no fingerprint to check, so a mask replaced after its header was read was scanned with the old header's planes. A `TYX` mask rewritten as a `ZYX` stack of the same shape was read three times at its first depth slice, and a report was returned. `scan_masks` now refuses any mask without a bound header before any mask is read and before progress is reported (`MaskUnboundError`, a `ValueError`; the new error `mask_header_unbound`, naming the masks and saying to find them with `bind=True`); `mask_binding.scan_fingerprints` refuses them too, so `binary_refusals` never reads one either. A header is never rebound or trusted without its fingerprint. The `masks` command and the notebook (`prepare_mask_step`, which binds) are unchanged; the tests that called `scan_masks` on unbound inventories now bind them.
- **Cellpose: a mask type differing only in case from an existing masks folder is refused (#459).** With `cells/` in the masks folder, the mask type `Cells` made a second folder `Cells/` beside it on Linux and wrote into the same folder on Windows and macOS (masks and records of two "different" types mixed). The existing pairing check (`mask_names_differ_in_case`) saw only a `cells/` that held masks; an empty `cells/`, or one holding only `segmentation_record.json`, was missed. `segmentation_record.check_mask_type_folder` now refuses a mask type whose name equals an entry of the masks folder ignoring case (NFC, casefold) but is spelled otherwise, on every file system, naming both and saying to type the existing folder's exact name or choose another mask type (`mask_type_differs_in_case`); the exact name stays allowed (resume and skip), and nothing is renamed or merged. It is checked by `images_to_segment` (so the Cellpose notebook's and the combined notebook's cell 4 channel step, for each mask type of Both, and `run_batch` before any image), `write_mask` (before anything is made) and `write_record`, and by cell 5 of the combined notebook before it declares anything. Preprocessing's own mask scan is unchanged.
- **A manifest refusal keeps its old position with CR LF line ends; tests for CR LF, bad UTF-8 and a byte order mark (#497).** Since `parse_manifest` decodes the bytes itself (review ar, B2), the `JSONDecodeError` position in a refusal counted a CR LF as two characters where `read_text` had read it as one. `parse_manifest` still parses the bytes as they are (what is accepted, and the SHA-256, are unchanged); only when it refuses does it take the position from the same text with CR LF and CR read as LF, so the message is the one it was before. Documented in its docstring; tested for invalid CR LF and lone CR, a valid CR LF manifest, malformed UTF-8 and a UTF-8 byte order mark (refused).
- **`RunInputs.manifest_sha256` is tested through equality, `replace()` and pickle (#497).** `tests/test_run_inputs_manifest_sha256.py`: the digest is not part of equality, a `RunInputs` has no hash (with or without it), `dataclasses.replace()` and a pickle round trip carry it, and one without it, such as a pickle made before the field existed, reads None and is refused by `SegmentationJob` as `UNPINNED`, also when a digest is given. No code changed.
- **A temporary file that cannot be removed no longer skips the put-back of a failed publication (#497).** After a failed rename, `_publish_files` unlinked the temporary files first, so an `unlink` that raised (anything but file-not-found) skipped the put-back of the files already renamed. The put-back now runs first, and an unlink that fails is a note on the original error (which is still the one raised), like a put-back that fails.
- **`_append_records` is removed (#497).** Only tests used it; a publication writes the records file through `_candidate_records` and the one atomic rename of `_publish_files`. The tests use `_candidate_records`. The test of a failed write was renamed (`test_a_failed_write_of_the_records_leaves_the_published_file_as_before`, it failed the write, not an append) and a new one puts an existing records file back after the design's rename, which comes after the records' own, fails.
- **An empty design at run time is reported once, with an action that fits (#497).** When every image is excluded the design has no folder and `design_issues` reported `invalid_experiment_design` beside the discovery's `no_images`, telling the user to save the experiment description again, which does not help. `header_checks` leaves the design's error out when a discovery or exclusion error already explains it, and the action now also names the exclusion list. Tested through `run_experiment`.
- **A non-text ID key is phase 3 on purpose (#497).** `check_types` checks ID keys before phases 2 and 3 but refuses them as phase 3, the structure phase whose tables they are; the docstring now says so and a test pins it. No behaviour change.
- **The masks-folder change no longer asks again for axes stated in the same call (#497).** When the masks folder was switched and the mask axes of a type were stated in the same call, the `masks_folder` change still said that the axes stated for the earlier folder "are not reused: state them again". The text was true but read as if something was outstanding; the change now names only the types that were not stated again, and says nothing about them when all were.
- **`MorphoBricks_Preprocessing_Cellpose.ipynb` (#441).** One notebook from images to a run ready for MorphoFeature: cells 1 to 3 are the Preprocessing notebook's install, Drive and app cells, the same text (a test compares them; only the `notebook_name` and `RELEASE_REF` lines of cell 1 differ: this notebook pins a commit holding its segmentation code, checked by the pin-scope check). Cell 4, **Segment with Cellpose** (`notebook_preprocessing_cellpose.segmentation_step`), mounts `segmentation_app` on the app's finished run with the masks folder by the app's own rule, refuses naming cell 3 without one, and installs Cellpose 4.2.1.1 with PyTorch only on the user's tick (`cellpose_install`, the Cellpose install cell's pin and restart rule). Cell 5, **Register the masks** (`notebook_mask_register.register_step`), offers one prefilled declaration per mask type written and, once each is ticked, uses the app's own folder check, *Masks* question, *Check and save*, run (histograms reused) and *Describe the masks*; it refuses a mask type colliding with a declaration, a masks folder inside the experiment, another run or masks folder, and images changed since the run. The Preprocessing notebook never imports or installs Cellpose or torch. `notebook_cellpose_app.app_folders` now takes the masks folder by the app's rule (`_runs_masks_folder`), not its masks box. The pin check (`tests/notebook_pin.py`) gains `checkout=True` for the shared install cell, and follows a cell function's `*args` to pip. `MorphoBricks_Cellpose.ipynb` stays until the combined notebook has passed a Colab smoke test.
  Review fixes (24 November 2026): cell 5 registers masks written into the run's own masks folder (an unrecorded-files refusal is accepted only for masks under `<masks folder>/<a mask type cell 4 wrote>/`, and the folder check is made again when it did not find a written mask type); after the axes stop it refuses another experiment or axes other than those the segmented run's manifest records, before anything is declared; running cell 5 again after that stop continues (the run is kept on cell 4's step, `rechecked_run`). Cell 4 opens the app's run when it mounts, so changed images are refused even without a masks folder. The segmentation component names its steps (*Press Load the model first*, the *Load the model step*), never a cell number, and its form titles are unnumbered; `next_steps_lines`/`segmentation_app` take `register_with`, which the combined notebook sets to its cell 5. The pin check's `checkout` is now the number of shared leading cells (3), outside which nothing is relaxed; an f-string holding `git+` or `@` must be the pinned one; `git` words must be literal; `notebook_name` is set at most once, to a plain name (`[A-Za-z0-9_]+`). Its code half moved to `tests/notebook_pin_code.py`.
  Review of the #458 merge (24 November 2026): cell 5 refuses a run published again since cell 4 opened it (cell 3 run again, perhaps on changed images or other axes): the run's manifest must be the one cell 4 pinned (`run_manifest_sha256`) or the one cell 5's own run published registering the masks (`SegmentationStep.registered_manifest`); before, masks made on the old images were offered and registered in the new run.
- **A failed design write no longer leaves a new description with the old design (#400).** Publication (`publish_draft`, the notebook's *Check and save*, `describe --publish`) wrote `morphobricks.toml` and its records, and only then, outside their roll-back, the derived `experiment_design.csv`: when that write failed (disk full, permissions) or the writer refused the design, the new description stayed published beside the previous description's design, and the kept draft was refused as stale, so the publication could not be retried. The design is now published with the description (`run.description_file.publish_description(..., write_design=True)`, also `publish_locked`). It is derived and checked by the design writer first (`design.experiment_design_text`, `design_derive.derived_design_bytes`), so a design the writer refuses writes nothing. Then the description, the whole new records file and the design are written to synced temporary files, and only once all three are on disk renamed into place: a full disk or any failed write raises before any published file changes and leaves no temporary file (a put-back after the fact would itself need space). If a rename fails, the files already renamed are put back byte for byte (never decoded: a hand-edited design that is not UTF-8 comes back as it was) and the error is raised; the draft stays and can be published again. With `write_design`, a symbolic-link `experiment_design.csv` is refused (`R_FILE_SYMLINK`) before anything is written. A process killed between two renames, or a put-back that itself fails (named in a note on the error), can still leave them unmatched. Successful publications write the same bytes as before.
- **Cellpose: a `SegmentationJob` records the manifest its run was read from, never the file's now (review ar, B2).** A job made without `run_manifest_sha256` hashed `run_manifest.json` as it was on disk when the job was made, so a job made after the run was published again at the same path (manifest B, same description and images) pinned and recorded B for work planned on a `RunInputs` snapshot of A, and every later check passed. `RunInputs.open` now keeps the SHA-256 of the exact manifest bytes it parsed (`RunInputs.manifest_sha256`, new and additive; read once with the manifest; not part of equality). A job takes that SHA-256 (`segmentation_cellpose_run.pinned_manifest`), refuses one given that is not the snapshot's (`NOT_THE_SNAPSHOT`) and refuses inputs without one, built by hand (`UNPINNED`); it never hashes the file itself. A job made after a republication then refuses at `run_batch` (`REPUBLISHED`) before any mask or record. `open_pinned` returns the snapshot's SHA-256 and still refuses a run published before it returns. `manifest.read_manifest` now parses with `parse_manifest(bytes, path)`; its results and refusals are unchanged.
- **Cellpose: a `SegmentationJob` made directly fixes its masks folder (review ar, B1).** The notebook fixed the masks folder when the run was opened (review aq, B1), but a job made directly kept `masks_root` as given, so a relative folder such as `masks` followed a later `os.chdir`: `run_batch` wrote the masks and `segmentation_record.json` under the new working directory. `SegmentationJob` now resolves `masks_root` (`expanduser().resolve()`) when it is made, and every batch, record write, rollback and `on_masks_written` uses that absolute folder; an absolute folder is unchanged.
- **Cellpose notebook text: Both, channel numbers and separate results (review aq, FILE 3).** Sections 4 and 7 of `MorphoBricks_Cellpose.ipynb` now explain the output **Both** (two mask types, both channels required, nothing paired by label), **By number** (counted from 1, only when every image has the same channels in the same order) and that each mask type of Both is its own batch whose results, skips and failures are independent.
- **Cellpose: `channel_by_number` refuses 0 and negative numbers (review aq, FILE 2).** The helper checked only numbers beyond the channels, so `0` returned the last channel (`ids[-1]`). The form's text check already refused it; the helper now refuses any number below 1 itself.
- **Cellpose notebook: an interrupted nuclei model load drops both models (review aq, FILE 1).** **Load the model** caught only `Exception` around the separate nuclei model, so a `KeyboardInterrupt` (the stop button) left the cells' model just loaded. Any interruption now drops both models before it is raised again; Preview and Segment stay disabled and a press says the nuclei model did not load.
- **Cellpose notebook: a record never names a run manifest other than the one opened (review aq, B2).** `RunInputs.open` reads a snapshot of the manifest, but each record hashed `run_manifest.json` as it was on disk when the record was written, so a run published again at the same path (same description and images) was recorded as the new manifest for work resolved against the old one. **Open the run** now pins the manifest's SHA-256, hashed before and after the run is read (`segmentation_cellpose_run.open_pinned`; a run published meanwhile is refused). Preview, the start of every batch and every record write under the type's write lock check the manifest against it (`check_manifest`) and refuse a republished run: "The run was published again since it was opened ...: press Open the run again" (`REPUBLISHED`). A refusal between two images rolls that mask back and stops the batch; the record keeps the pinned SHA-256 (`SegmentationJob.run_manifest_sha256`; since review ar B2 the run snapshot's, `RunInputs.manifest_sha256`), never the file's at record time. `_after_commit` moved to `segmentation_cellpose_commit.after_commit` to keep `segmentation_cellpose.py` within 600 lines.
- **Cellpose notebook: a relative masks folder never follows a changed working directory (review aq, B1).** The masks folder was kept as typed, so a relative path such as `masks` passed the stale-folder check after `os.chdir`/`%cd` in the kernel and the masks and the record were written under the new directory. **Open the run** now fixes the folder resolved (`expanduser().resolve()`), and that absolute folder is used for every batch, the preview's first image without a mask, the record and `on_masks_written`; Preview and Segment compare the folder cell 3 shows, resolved now, with it and refuse a mismatch (`RUN_CHANGED`), so nothing is written anywhere. The run folder was already compared resolved.
- **Cellpose notebook: channels by number (#440).** Beside the default tags (channel IDs), the channel step has **By number**: a channel's C position, 1-based. It is allowed only when every image of the run has the same channel IDs at the same C positions (`segmentation_cellpose_run.channel_layouts`); the number is translated once to that ID (`channel_by_number`) and resolved by ID like a tag (`resolve_segmentation`, unchanged). The record's `channel_roles` keeps the ID with `channel_number`, the number typed. When the layouts differ (3 channels in some repeats and 4 in others) the number is refused with each layout and its images named; a number is never resolved image by image. *Open the run* shows the channel numbers when they are the same in every image. `check_channel_count`, `MAX_CHANNELS` and `non_2d_images` moved to `segmentation_cellpose_run` (re-exported).
- **Cellpose notebook: output Both (#440).** The output **Both** segments each image twice, as two mask types (`Cells` and `Nuclei` by default, editable, refused when equal): the cells from the cell channel and the nuclear channel stacked as (cell, nuclear), the nuclei from the nuclear channel alone (`segmentation_cellpose.output_inputs`; both channels required, `BOTH_NEEDS`). Each mask type is its own batch with its own `segmentation_record.json` entry, skip, overwrite and per-mask rollback; a batch that stops does not stop the other, and the first error is raised once both have run. One model and settings serve both by default; *Advanced Cellpose settings* has an opt-in model and settings for the nuclei (`CellposeWorkflow.load_nuclei`, `set_nuclei_settings`). The preview shows both results, and *Next steps* lists both mask types to declare (`next_steps_lines` takes several). Nothing pairs a cell with a nucleus by label number. `CellposeWorkflow.run` now returns the results by mask type (`results`; `result` is the first) and hands each batch to `on_masks_written`. The channel picker moved to `notebook_cellpose_channels` and the form fields to `notebook_cellpose_fields` (both re-exported where they were).
- **Cellpose notebook: no stale run or masks folder (review of #446, 23 November 2026).** **Open the run** drops the run, channels and model opened before it, so a refused open leaves Preview and Segment disabled with nothing to run. Preview and Segment refuse when cell 3's run or masks folder differs from the one opened (`RUN_CHANGED`: press Open the run again). Running cell 3 again (a new `CellposeNotebook`) retires the previous one in the kernel: its forms and buttons are disabled and each says it was replaced (`REPLACED`) (`notebook_cellpose_guard`). With the output Both (#440) these cover both mask types and the separate nuclei model: Open the run drops the nuclei model too, both mask-type boxes are taken once typed, and a nuclei model that does not load drops the cells' model loaded with it (Preview and Segment disabled; a press says the nuclei model did not load).
- **Another masks folder no longer inherits the mask axes stated for the old one (#484).** A run given a masks folder that differs from the one the earlier run recorded reused the recorded `--mask-axes` statements of the old folder's plain stacks for every mask type of the same name: a new folder's unnamed `IYX` stacks of `Cells`, whose third axis may be depth slices, were read as the time points stated (`Cells=TYX`) for the old folder, with no question, by `run`, `masks` and the notebook (whose mask-axis choice was preset from the old statement). A statement is about the files of the folder it was made for: a masks folder replaced by another now drops the statements recorded for its masks, as `--no-masks` does (`run.recorded.resolve_inputs`), so each plain stack of the new folder is `mask_not_2d` until its axes are stated again, and the `masks_folder` change names the statements dropped ("the mask axes stated for the earlier masks folder (Cells) are not reused: state them again for the new folder's masks"). The same masks folder, given or not, keeps its statements; those of OME-Zarr label images, which are the experiment's, are kept; a statement given with the new folder is used, recorded and named as a `mask_axes` change from none (it is the new folder's own, not the old one's).
- **Review follow-ups to #486 and #487 (PR #495).** `RunInputs.open(out, masks_root=Path(""))` was accepted and resolved to the working directory, while `masks_root=""` was refused; an empty `masks_root` given as `Path("")`, `""`, `"."` or `Path(".")` (the same path: a bare dot cannot be told from an empty path) is now refused with `masks_folder_not_found`, and the message says to give the folder's path. `calibrate --output X` with no experiment argument and no run manifest in `X` cannot check that `X` is outside the experiment; it is still not refused (no change for existing command lines), but the command now prints one line to stderr saying it was not checked ("Note: no experiment was given and none is recorded in X, ... give the experiment folder to check it"); documented in the user guide and contract. Tests: the empty/dot forms, the note and its absence, and an output folder `exp2/out` next to `exp` (a shared name prefix is not containment) allowed.
- **`calibrate` never writes inside the experiment folder (#486).** `calibrate EXP --output EXP/ctrl/rep1/analysis --size ...` took `--output` as given and checked it only against the masks folder, so it created that folder in the experiment and wrote `calibration.csv` there (`--output EXP` wrote `EXP/calibration.csv`, replacing a file of that name). `calibrate`, `write_calibration` and `update_calibration` now check the output folder against the experiment given (the command's `experiment` argument; the writers' new keyword `experiment_root`), else the one the run in the output folder recorded, before the folder is created, locked or read: the experiment folder or a folder inside it (links followed) is refused with `output_inside_experiment`, the command's error as `check` and `run` print it (exit status 1, also when only showing the statements), the writers' `OutputInsideExperimentError` (a `ValueError`, `code = "output_inside_experiment"`). With only `--output` and no run in it, no experiment is known and the folder is used as before. Output folders next to the experiment, the masks-folder rule, the lock and the file's bytes are unchanged.
- **A masks folder given to `RunInputs.open` must be one (#487).** `masks_root` was checked only against the folder rules, and the check of unrecorded masks read a folder that does not exist (or a file, or one it cannot list) as a folder without masks, so on a run that recorded no masks folder a mistyped `masks_root` opened as though no masks folder had been given, and an empty `masks_root` fell back to the recorded folder. A `masks_root` given is now used as given and refused, before any image or mask is checked, with `MasksFolderNotFoundError` (`code = "masks_folder_not_found"`: missing, a file, or an empty path) or `MasksFolderUnreadableError` (`code = "masks_folder_unreadable"`: cannot be listed), both `RunInputsError`s whose message starts with the code and names the path. An existing empty folder, no `masks_root`, and a moved recorded masks folder (still refused as "changed or missing" when not given) are unchanged.
- **`design_issues` refuses an empty design, as the writer does (#470).** `design_issues(DesignTable(()))` returned `[]` while `write_experiment_design` refused the table ("lists no folder"). It now reports `invalid_experiment_design`.
- **A non-text ID key is a `DescriptionTypeError`, not a bare `TypeError` (#470).** A model with `conditions={1: ...}` raised a `TypeError` from `key_path`, so Check and save did not turn it into an issue. The writer now refuses it as `E_TYPE`, naming the key and its type.
- **A wrong type in the design has its own action (#470).** `design_issues` told a caller who gave a `control` or count of the wrong type to name repeat groups and dates. The action is now "Give <column> as <expected type>" for each wrong column; the repeat-group/date text stays for the other problems.
- **Type refusals name a numpy type with its module (#470).** `DescriptionTypeError`, `reader_issue` and the design writer said "of type bool" for a numpy bool (`np.bool_.__name__`); they now say `numpy.bool`, `numpy.int64`. Builtins stay short (`str`, `int`). One helper, `type_names.type_name`.
- **An owner file of NUL bytes is named as possibly left by a power loss (#488).** A power loss after `owner.json` got its length but before its data reached the disk can leave it full of NUL bytes; the work folder is still refused as `conversion_work_folder_unowned` and nothing is removed, but the message now says the owner file holds only NUL bytes, possibly left by a power loss.
- **A leftover work folder that cannot be removed is a refusal, not a crash (#488).** `remove_leftover` let an `OSError` from `shutil.rmtree` or `rmdir` (on Windows, a file held open by an antivirus or OneDrive, or a change meanwhile) escape `convert_experiment` as a traceback. It is now the error `conversion_work_folder_not_removed`, naming the work folder, and nothing is written. An owned leftover is removed `files/` first and its owner file last, so one is still owned while its files are being removed and is removed by the next conversion (once the owner file is gone ownership cannot be proven: a failed `rmdir` then leaves the folder unowned, refused, for the user to remove).
- **The conversion preview plans the store and the projection (#488).** `preview_conversion` passed neither `store` nor `projection` to `plan_conversion`, so it always planned OME-TIFF copies without a projection: OME-Zarr copies were named and sized as OME-TIFF ones, and their longer paths were not checked against Windows' limits, though the conversion refuses them. It now takes the conversion's `masks_folder`, `projection` and `store` keywords (`PlanOptions`; any other keyword is a `TypeError`, an unknown store a `ValueError`) and lists projected images in the new `ConversionPreview.projected`.
- **A copy folder path too long for Windows is refused when planned (#488).** Windows makes no folder whose path is longer than 247 characters without long paths, so a deep OME-Zarr chunk folder of 248 to 257 characters passed the 259-character file check and failed at `mkdir` as `conversion_failed`. Each copy's deepest folder in the work folder is now checked against 247 too (`copy_path_too_long`, which names the file or folder limit exceeded). When Windows' long paths are enabled (`LongPathsEnabled` is 1 in the registry), neither limit applies; the setting is read only on Windows, and one that cannot be read counts as disabled.
- **The conversion work folder's liveness check is described as it is (#488).** The docstrings, the user guide entry for `conversion_work_folder_in_use` and the contract said a live holder of a leftover work folder on this computer is refused. Only POSIX can tell whether a process runs, and only on this computer: on Windows, and for a holder on another computer, the holder counts as gone and its work folder is removed. They now say so, and that the copy tree's lock is the real guard: removing a lock (`--remove-stale-lock`) means the user confirms that no conversion is running into that folder on any computer. No behaviour changes.
- **An ID changed together with a folder change of the same entity is refused before Save (#475).** The transition checks pair an old and a new ID only through unchanged folders, so an ID edit made in the same save as a folder change of that entity was never paired: a member folder rename `experiment_23 -> experiment_23b` with the repeat ID `Day1 -> DayX` left nothing open, Save looked ready and publication raised a bare `ValueError` ("a unit is removed and no removal confirms it"); a condition ID changed with its folder (`ctrl -> ctlX`, `control -> ctl`) was refused only through "lost a saved position" lines; in the notebook, a renamed condition folder whose new ID was typed as the removed one, with **Yes, remove**, enabled Save and failed at publication ("a removal names a unit the candidate does not remove"). No pairing is guessed: `run.description_records.folder_id_changes` names each such entity (its published ID, the folders kept under a new ID, dropped or removed while the ID went elsewhere) and *Check and save* refuses it first, `folder_and_id_changed` ("This changes both the folder and the ID of repeat Day1 ... Undo the ID edit: put Day1 back"; a saved ID cannot be changed from the notebook, only the publication API takes a `Reconfirmation` with a new ID), or `removal_mismatch` for a dropped folder no removal confirms (confirm the removal or undo the change) or a removal of a folder still held (withdraw the removal or check the folder again). `check_candidate` takes the removals publication will be given; publication refuses the same with `FolderIdRefused` (a coded `ValueError`) before any record, so `removal_records` keeps its checks only as internal assertions. The `R_CONFIRMED_ID_CHANGED` line of an ID replaced by another now names `old -> new` and says only to undo the ID edit ("Undo the ID edit: put DNA back."). Pure folder renames and pure ID edits are unchanged (the records goldens pass byte for byte).
- **Shorter conversion work folder, and copy paths too long for Windows refused when planned (#482).** The work folder `.morphobricks-conversion.partial/files/` added 38 characters to every copy's path while it was written, which could push a copy past Windows' 259-character limit. It is now `.mbconv/files/` (14). On Windows, a copy whose file would have a longer path in the work folder (an OME-Zarr copy's deepest chunk counted) is refused when the conversion is planned, and in the preview, with the new error `copy_path_too_long`, naming the copies. A work folder left under the old name is still recognised: removed or refused by the same rules.
- **A killed conversion's work folder no longer counts against the space (#482).** The space check (`not_enough_space`) ran before the work folder a killed conversion left was removed, so a conversion killed because it filled the drive blocked the next one. The leftover is now removed first (`conversion_write.remove_leftover`), then the space is checked.
- **A conversion killed while moving its copies is named as such (#482).** The copies a conversion had already moved into place when it was killed stay there without a record, and the next conversion refused them as `copy_folder_not_empty`, as files of unknown origin. When the folder also holds the work folder of a stopped conversion, the message now says these files may be copies from an interrupted move and to remove them before converting again. The user guide no longer says that the next conversion recovers from any kill.
- **An empty conversion work folder no longer blocks the folder for the copies (#482).** A conversion killed between making its work folder and writing its owner file left the folder empty, or with an empty or cut-short `owner.json`, and every later conversion refused it as `conversion_work_folder_unowned`, saying it was not made by a conversion. Such a folder is now removed safely, by unlinking that one file and an `rmdir`, which removes only an empty folder. A file there that does not begin as a conversion's owner file, or anything else beside it, is still refused and kept.
- **A conversion's work folder is removed only with proof it is a conversion's, and no longer used (#482).** Only the owner file's `kind` was checked, so a folder named `.morphobricks-conversion.partial` holding a forged or copied `owner.json` (`{"kind": ...}`) was removed with its contents. The owner file must now hold exactly `kind` and a well-formed lock `holder` (host, process ID, start time, a 32-hex-digit token), and the folder nothing else but that file and `files/`; anything else is refused (`conversion_work_folder_unowned`) and kept. A holder that is a process still running on this computer (the lock's own liveness check, now `run.lock.holder_running`) is refused with the new error `conversion_work_folder_in_use`, and nothing is removed. A conversion removes its own work folder, on success or failure, only while the owner file still holds its own token: after a lock removed by mistake, a work folder another conversion took over is left.
- **Changed: requires morphobricks-normalization v0.8.0 (adds `time_series`; additive).** The core dependency and the `he-mask` extra use the identical URL at `@v0.8.0` (normalization #115, `26112a5`). No existing output, API, message, column or `schema_version` changes; the Profiler can pin preprocessing and normalization together.
- **CI: minimal gates on pull requests, the full matrix and the notebook pins at release (owner, 24 November 2026).** A pull request and a push to `main` run `lint`, `wheel-identity` and one test job (Ubuntu, Python 3.13) instead of 8 jobs. The full matrix (Ubuntu, Windows, macOS × Python 3.11, 3.13) runs in a release run: a manual run of the workflow, a push of a `v*` tag, or a pull request labelled `release`, with `MORPHOBRICKS_RELEASE_RUN=1`. The Cellpose notebook's freshness check (its `RELEASE_REF` holds the code it runs, #421) is now its own test, `test_release_only_the_preprocessing_pin_is_a_commit_with_this_code`, which skips outside a release run ("release-only: the notebooks are pinned in the release PR") and in a release run fails for a missing history; the release CI also fails if it did not pass. The structural pin checks stay in every run (`test_the_pins_are_cellpose_4_2_1_1_and_one_preprocessing_commit`). Pull requests no longer re-pin the notebooks: `RELEASE_REF` moves only in the release PR, with the two-commit pattern. `python tools/check.py` matches the pull request gate; `python tools/check.py --release` is a release run. A new push to a pull request or a branch (`main` included) cancels the older CI run of the same ref, so stale runs no longer queue ahead of real work; a release run is never cancelled (its own concurrency group per run, `cancel-in-progress` off).
- **The description and design writers refuse a value of the wrong type (#405, #410).** The canonical writer (`description_write.canonical_bytes`, `section_digests`) skipped any mapping it met in a field as if it were a child table, so a condition's `reference`, `target` or `display_name`, a channel's `header_names` (or a required `source_folder`) holding a mapping vanished and the strict re-read of the bytes accepted the file; a text `header_names` was written as the array of its characters. It now runs the strict reader's own phase-2 and phase-3 checks on the values it would write and refuses every `E_TYPE` before any byte with `DescriptionTypeError` (a `DescriptionError` and a `TypeError`) naming the table path and the type found; *Check and save* shows it as a reader refusal, and publication writes no file or record. `write_experiment_design` wrote `control` and `confirmed` by truthiness (`control="false"` became `true`) and wrote counts and rows its own parser refuses. A row's values must now have their exact type (`bool`; an `int`, not a `bool`, of at least 0; text), else `DesignFormatError` naming the folder, column and type (also `invalid_experiment_design` in `design_issues`), and the bytes must parse back with `parse_design_bytes` as the same table (a folder twice, one condition both a control and not are refused) before the file is replaced. Valid models and designs are written byte for byte as before.
- **A link that appears during a conversion is refused before a copy goes through it (#467).** The copy tree was checked for links once, before writing, so a link made while the copies were written was followed by the move into place, and the clean-up after a failure removed a moved copy through it, which could be an original. Right before each copy is written and moved into place the folders on its way are checked again (one `lstat` per level): a link or mount point there is `copy_folder_has_links` and everything written is removed; a file found where a copy goes is never overwritten (`conversion_failed`); the clean-up removes nothing through a link or mount point. A link swapped in between that check and the write or move itself is still not caught (no no-follow writes on Windows or in the OME-Zarr writer).
- **A conversion never removes a `.partial` it did not write (#448).** Every copy was written as `<name>.partial` beside its place, and a `.partial` already at that name was taken for one left by an interrupted conversion and removed, `shutil.rmtree` for a folder, whoever had put it there. A conversion now writes its copies in its own work folder, `.morphobricks-conversion.partial` in the folder for the copies, which it makes itself and marks with an owner file (`owner.json`, with the lock holder) before writing any copy. The work folder of a killed conversion is removed by the next one only when that owner file is there; a folder of that name without it is refused (`conversion_work_folder_unowned`), and nothing is removed. A `<name>.partial` beside a copy is now the user's: without a conversion record it is refused as any other file (`copy_folder_not_empty`), with one it is left alone. The copies and the record are unchanged.
- **A folder for the copies that cannot be read is refused and named (#467).** The check for links (#447) listed every folder below the folder for the copies with `os.scandir`, so a folder that could not be read, or disappeared during the check, stopped `convert` with a traceback. It is now refused as `copy_folder_unreadable`, naming each such folder; nothing is written.
- **A conversion never finishes a run's publication in its copy tree (#467).** The copy tree's lock was the run's `output_lock`, which first finishes or discards a `.publish` folder left by a run. In a copy tree such a folder is not a run's: a link `copies/.publish -> exp/ctrl` lost `exp/ctrl/publication.json` and the conversion stopped with a bare `OSError`, and a real `.publish` folder of the user was deleted. A conversion now holds the same lock file without that step (`run.lock.folder_lock`), so the link is refused (`copy_folder_has_links`) and the folder as any other file (`copy_folder_not_empty`), and nothing is removed.
- **Conversion never writes through a link in the folder for the copies (#447).** A symbolic link (a directory junction on Windows) or a mount point below the folder for the copies sent the `.partial` files and their move into place wherever it led: a link `copies/ctrl -> exp/ctrl` overwrote the original images, and a recorded copy replaced by a link to the same bytes was reused. `convert` now refuses, under the lock and before anything is read or written, a copy tree holding any link or mount point, naming each `link -> target` (`copy_folder_has_links`). Links and mount points are told by the rules of the experiment's walk (`links.is_link`, `mounts.MountCheck`).
- **A projection mean is divided once, however often it is asked for (#434).** `PlaneAccumulator.result()` for a float32/float64 mean divided its float64 running sum in place, so a second call divided again (2 and 6 gave 4, then 2) and the plane returned first changed with it. The plane is now made once and every call returns that same plane, equal to `numpy.mean(stack, axis=0, dtype=float64)`. The copies and previews call `result()` once per plane, so no written copy, record or preview was affected; bytes, types, rounding and refusals are unchanged.
- **The run report counts the declared repeat groups as the biological repeats (#456).** `discovery_report.txt` said "N biological repeats" from the distinct condition and repeat-folder labels, so 3 conditions × 2 declared repeat groups whose folder names cross the groups were reported as 6 (or 4) biological repeats. It now says "2 biological repeats (repeat groups)", from the design derived from the published description (`DesignTable.groups`; also `repeat_groups` in `discovery_report.json`), and "biological repeats not counted: no repeat groups declared" without one (as for `check`). The notebook's folder scan no longer counts repeat folders as biological repeats either.
- **Cellpose notebook: no stale run or masks folder (review of #446, 23 November 2026).** **Open the run** drops the run, channels and model opened before it, so a refused open leaves Preview and Segment disabled with nothing to run. Preview and Segment refuse when cell 3's run or masks folder differs from the one opened (`RUN_CHANGED`: press Open the run again). Running cell 3 again (a new `CellposeNotebook`) retires the previous one in the kernel: its forms and buttons are disabled and each says it was replaced (`REPLACED`) (`notebook_cellpose_guard`).
- **Cellpose segmentation as one reusable widget (owner, 23 November 2026).** `notebook_cellpose_app.segmentation_app(run_folder=None, masks_folder=None, *, app=None, on_masks_written=None)` returns every step (run, output and channels, model and settings, example result, segment the whole experiment, next) as one widget for a plain cell, built from the same `CellposeNotebook` forms (`*_form()`) the Cellpose notebook's cells mount one per cell (`*_step()`). The run is a folder or an opened `RunInputs`, or is taken from a Preprocessing app's finished run and masks box (`app_folders`); `on_masks_written` gets each batch's result. Not wired into the Preprocessing app yet (#441).
- **Cellpose notebook: example result and run as in ZeroCostDL4Mic (owner, 23 November 2026).** Cell 6 (*Preview one example result*) has a dropdown of every image of the run, in the run's order, on the first without a mask, and **Preview**: the image is segmented with the loaded model and cell 5's settings as they are now (no reload; a changed model, model file or device is refused until **Load the model** again) and drawn as one display panel per channel (ID and role) and Cellpose 4.2.1.1's own `plot.show_segmentation` (input, outlines, masks, flows), with the number of objects and the diameter. Nothing is written. Cell 7 is **Segment the whole experiment**. Both buttons are active only once a model is loaded. `segmentation_cellpose.evaluate` returns the labels and Cellpose's flows; `notebook_cellpose_preview.MaskResult` takes a second mask for #440.
- **Cellpose: output and channels (owner spec, 23 November 2026).** The channel step asks for an output, **Cell mask** or **Nuclei mask** (*Both* comes with #440 and is left out), and, by channel ID, a cell channel and a nuclear channel, both optional but at least one (`NO_CHANNEL`). A cell mask reads the cell channel, then the nuclear one if chosen, and needs a cell channel; a nuclei mask reads the nuclear channel only and needs one (`input_channels`). Both channels start blank: nothing is chosen for the user. The mask type follows the output (`Cells` / `Nuclei`) and stays editable; changing either after choosing drops the choice and the loaded model. The batch's parameters hold `channel_roles` and `output`. `open_run`, `channel_coverage` and `next_steps_lines` moved to `segmentation_cellpose_run` (re-exported).
- **Cellpose notebook: Advanced Cellpose settings.** The diameter, the flow and cell probability thresholds and the batch size are in a collapsed *Advanced Cellpose settings* section of the model form, with the same defaults (blank, 0.4, 0, 8).
- **Cellpose notebook: Versions and citation.** A closing Markdown section gives the Cellpose version, where `segmentation_record.json` stores the versions (`tool_version`, `cellpose_version`, model SHA-256, `dinov3_commit`), and the citations Cellpose 4.2.1.1's README asks for (Cellpose-SAM 2025, Cellpose 2021, Cellpose 2.0 2022). The `cpdino` models' citation is left as a TODO: Cellpose's README and model documentation name none.
- **Cellpose notebook: the device status before loading.** The model form shows whether PyTorch finds a GPU here (`cuda` with its name, or `mps`) or none, as soon as it appears (`device_status`). It chooses nothing: the device stays the user's and an unavailable GPU is still refused.
- **Cellpose notebook: `CellStop` defined once** (`notebook_stop`, re-exported by `notebook_cellpose`). Cells 2 to 8 import it instead of each defining a copy; cell 1 (install) keeps its own, as it runs before the package is installed. A cell run before cell 1 now stops with an `ImportError` naming cell 1.
- **Cellpose: normalisation is always on (owner, 23 November 2026).** The `normalize` on/off choice is removed from the notebook; `Settings(normalize=...)` other than True is refused (`NORMALIZE_REFUSAL`), and `normalization()` refuses again before anything reaches Cellpose. Images are never sent to Cellpose unnormalised; the full normalisation is still recorded.
- **Cellpose notebook: ipywidgets instead of Colab form fields.** Every setting of `MorphoBricks_Cellpose.ipynb` (folders, mask type, model, model file, device, download and DINOv3 ticks, diameter and the other settings, preview image, overwrite) is now a widget in a form per step (`notebook_cellpose_form.CellposeNotebook`, built from `notebook_style`'s helpers), so the notebook works without editing code in JupyterLab and LabConstrictor as in Colab. Defaults, refusals and their messages are unchanged; a refusal is shown in a red card under the step's button. No notebook may hold a `# @param` or `# @markdown` line (regression test).
- Cellpose batch recovery after a failed record write also requires the batch's whole image list to be the one written (a reused batch ID that leaves out earlier images is refused and the mask restored; ChatGPT al FILE 1).

**One header-name rule (#368).** Whether a raw header name is a confirmed name of a channel is now
decided by one function, `description_identity.header_name_matches` (equal after NFC, never trimmed,
never case-folded), used by the notebook's channel matrix, the fast layout, the physical check and
reconciliation. Before, the notebook compared saved aliases literally, so an alias saved in one Unicode
spelling and found in the other (composed vs decomposed) was accepted on publication but not recognised
by the notebook. The three local `nfc` helpers are gone (one `nfc`, in `description_identity`).

**Fast mode (Spec ADR 0006, owner decisions FC1-FC4), reader and image checks.** The Spec pin
moves from `bf68d30` to `232fb38` (MorphoBricks-Spec `main`: the ADR 0006 amendment of
experiment-v1, accepted by the owner on 20 November 2026, Spec #53). No format version changes: experiment-v1 stays version 1 (an amendment, like
PL1 and RH1), the run manifest stays version 5 (additive unit keys). Drafts written under the
old pin are refused with `spec_commit_mismatch`, as at every re-pin.

**Quick fixes A: readers, masks, publication, records, run inputs, parsers.**

- **A compressed TIFF piece shorter than its byte count is refused (#377).** A strip or tile whose byte count points past the end of the file was read short and, as zlib and other streams end themselves, decoded as if complete. Window, block and channel-plane reads now refuse it with `PlaneReadError` ("Part N of a page of FILE is truncated: K of M bytes"). Review fix: the header is checked on every read path, whole pages included (`planes.read_plane`, `read_xyc_plane`, `RunInputs.read_plane`, the whole-plane histogram pass): each strip or tile of the page must end within the file before any piece is read. `tests/test_tiff_short_piece.py`.
- **Masks stored with a lossy codec are refused (refs #360; owner decision of 24 November 2026).** A TIFF mask compressed with JPEG (codes 6, 7, 33007, 34892), JPEG 2000, WebP, JPEG XL or JPEG XR was read like any other, its labels possibly changed by the codec. The mask inventory (`check`, `run`, `preflight`, the mask step) now refuses it from the header with the error `mask_lossy_codec`, naming each mask and its codec, and `read_mask`, `read_mask_file` and the mask windows refuse it with `MaskLossyCodecError` (a `ValueError`). Masks stored uncompressed or with a lossless codec read as before. The image-read part of #360 (codes 6, 33007, 34892 on whole-plane reads) is not changed here. `tests/test_mask_lossy_codec.py`.
- **The OME-Zarr plane plan checks the request as the read does (#379).** `xyc_plane_memory` returned an estimate for an OME-Zarr request that `read_xyc_plane` refuses (0 channels, more channels than the image, a depth slice or time point outside it or for an axis it lacks). It now checks the channel count and every coordinate as the read and the TIFF plan do, and raises the same `IndexError`. `tests/test_plane_channels_zarr_plan.py`.
- **`LazyImage.__array__` refuses `copy=False` and fills one array (#453).** It ignored `copy`, so `numpy.asarray(image, copy=False)` silently made a copy, and it stacked the planes twice (and cast once more for another `dtype`), holding about two results at its peak. It now refuses `copy=False` with `ValueError` (the planes are read from the files: the array is always new), allocates the result once in the requested type and fills it plane by plane (cast as `astype` casts), and refuses a plane that is not the image's `(C, Y, X)` rather than broadcasting or stacking it into another shape. Values are unchanged. `tests/test_lazy_image_array.py`.
- **The direct mask reads refuse a depth slice or time point that is not a whole number (#477).** `read_mask`, `read_mask_file`, `read_mask_plane` and `read_mask_window` compared `z` and `t` with the mask's length only, so `t=True` read the plane at T=1 and `t=1.5` failed inside tifffile. They now refuse a `bool`, a float, text or any non-integer with a `ValueError` naming the mask and the coordinate, before anything is read; NumPy integers are accepted as before. (`RunInputs.read_mask` already refused them.) `tests/test_mask_read_coordinates.py`.
- **The direct mask reads refuse a mask whose axes are not confirmed (#478).** A mask of an inventory's `mask_not_2d` (a plain `IYX` stack with no axes stated) kept empty `axes`; `read_mask` and `read_mask_window` took it for a one-plane mask and failed with a raw `RuntimeError` (`StopIteration` in the axes statement). They now refuse it first with a `ValueError` naming the mask and its header axes and saying to state them (`--mask-axes Cells=TYX`); nothing is read and no plane is assumed. `tests/test_mask_read_unconfirmed.py`.
- **A nesting implied by a path of any length is no longer marked direct (#381).** The hierarchy's reduction left a parent out only when a path of exactly two links led to it, so with A in B in C in D and A in D, A's parent D was still shown as direct beside B. A link between two sets of mask types is now direct only when its parent cannot be reached from its child without it (any length); links inside a cycle stay direct as before. Relations and evidence are unchanged; only `direct`, the hierarchy and its text follow. `tests/test_mask_hierarchy_long_paths.py`.
- **A mask conversion takes the mask type's write lock, as the Cellpose writer does (#382; owner decision of 24 November 2026).** `binary_to_instances` and `classes_to_binary` read the type's `mask_lineage.jsonl`, added their line and rewrote it with no lock, so two conversions into one mask type at once could each keep only their own line. The publication (the collision check, the pending-line rollback, the lineage line and the output) now holds `<masks>/<output type>/.segmentation_write.lock` for every output type, the Cellpose writer's lock: another writer holding it is refused at once (`SegmentationError`, naming the lock), and nothing is written. A type folder made only for the lock is removed again when nothing was published in it. `WRITE_LOCK_FILENAME` moved to `segmentation_record` (still importable from `segmentation_handoff`); the output-ID checks moved to `mask_conversion_ids` to keep `mask_conversion.py` within 600 lines. `tests/test_mask_conversion_lock.py`.
- **The mask step reads no mask and writes no report when its description is gone (#418).** `describe_masks` read the published description again under the output folder's lock and, when it had been removed or could no longer be read since the step was prepared, still scanned every mask and replaced `mask_relationships.json`, only skipping the representation check. It now returns at once with the description's issue (`A_DESCRIPTION_REQUIRED`, or the reader's error), no report and no path: no mask is read and the earlier `mask_relationships.json` and `mask_representation.json` are left as they were. The `masks` command prints the issue and exits 1; the notebook's **Describe the masks** shows a red card with it. `tests/test_mask_step_description_gone.py`.
- **A committed publication removes only the mask report (#398).** Finishing a publication an earlier run left (`finish_publication`, run by everything that takes the output folder's lock) unlinked every name of its record's `removes` list, so a damaged or edited `.publish/publication.json` could remove any output (`plane_histograms.csv`, the manifest) or a file outside the output folder (`../outside.txt`, an absolute path). A run removes only `mask_relationships.json` (`generation.REMOVABLE`); a record naming anything else, or an entry that is not text, is now refused with `PublicationIncompleteError` naming the record and the entries, before anything is moved or removed, and the publication folder is kept for the user to look at. The writer refuses such a list too. A publication left by an unchanged writer finishes as before. `tests/test_publication_removes.py`.
- **The conversion check reads its image paths once (#386).** `conversion_problem` passed `paths` to `changed_copies`, which consumed them, and then listed them again for the projection check: given a generator, it compared the record's projection with no images and refused a valid run on projected copies. It now lists `paths` once at the start. (`RunInputs` passes a list and was not affected.) `tests/test_conversion_check_iterables.py`.
- **A conversion record listing one image twice is refused (#387).** `ConversionRecord` accepted two entries with the same `relative_path` and every check used the first, so a second, contradictory entry (another fingerprint, SHA-256 or projection) was never looked at. The record now refuses it when built or read (`ConversionRecordError`, naming each path listed more than once), so `read_record`, `review_conversion` and `RunInputs.open` refuse the copy tree before any copy is read; nothing is de-duplicated or chosen. The record's value checks moved to `record_values` to keep `conversion_record.py` within 600 lines. `tests/test_conversion_record_duplicates.py`.
- **A projection entry's dtype rule and source SHA-256 are checked (#443).** `ProjectionEntry` compared the output type and rounding with the dtype table but took any `dtype_rule` text (`"sum uint16->float64"` for a max of `uint16` slices) and any text as `source_content_sha256` (`"abc"`). It now refuses a rule other than the table's for its source type, method and slices, and a source SHA-256 that is not 64 lowercase hexadecimal digits (None stays allowed for a plan, before the copy is written); `with_content` and reading the record refuse them too (`ConversionRecordError` when read). The writer always wrote the table's rule and a real SHA-256, so records it wrote read as before. Three fixtures of `tests/test_projection_record.py` that built entries with a rule other than the table's now give the table's; the reuse-key case of an edited rule is gone (such an entry cannot be built). Review fix: the source Z axis `{letter, index}` is checked against the copy entry's `source_axes` and `roles` (the header's letter at that index, read as Z; `("Q", -4)` was accepted); the writers of v0.6.0 to v0.8.0 took it from them, so their records read as before. The fixture's Z axis is now its header's (`("Q", 0)` of `QYX`), and the reuse-key case of a moved Z axis moves the header and roles with it. `tests/test_projection_record_strict.py`.
- **The manifest's projection slice range is checked when read (#445).** `read_manifest` took any two values as `projection.z_range` (`[0.5, 2]`, `[true, 2]`, `[3, 1]`, `[-1, 2]`) and did not compare it with the slices each image used. It now refuses (`ManifestFormatError`) a range that is not null or two whole numbers `0 <= start < stop`, and one that is not each listed image's own range (with null, each image's whole stack), as the conversion record requires. A manifest edited that way was already refused by `RunInputs.open`; one test of `tests/test_run_projection.py` now accepts the earlier `ManifestFormatError` for its edited image range. Review fix: each image's `source_dtype`, `output_dtype`, `rounding` and `dtype_rule` must be the dtype table's for the method and the slices it used, and `significant_bits_dropped` the table's reason or null (a mean recorded as `uint16` with rounding `none` was read); the rule text is unchanged since v0.6.0, so written manifests read as before. `tests/test_run_projection_range.py`.
- **Recorded pixel sizes are positive finite numbers, one per role (#389).** Reading a manifest or a conversion record took any number as a size (`NaN`, infinity, 0, -1, the text `"1.0"`, `true`), a size with no unit, and any list of sizes: a second X silently replaced the first in `RunInputs.pixel_sizes`, and a missing T disappeared. `RecordedSize.from_dict` now refuses a header or stated value that is not a positive, finite JSON number with a unit, and `sizes_from_data` a list that does not hold exactly one size for each of X, Y, Z and T (a conversion record's plain copy, which records no sizes, keeps its empty list). `read_manifest` refuses them (`ManifestFormatError`), the conversion record too (`ConversionRecordError`), and the manifest writer refuses to write them, so a written manifest always reads back. Nothing is converted or resolved. `tests/test_manifest.py`'s entry fixture now records one (unknown) size per role. Review fix: the empty list is accepted for a plain copy (`copied`) only; a converted or projected entry with none is refused (the writers of v0.6.0 to v0.8.0 recorded the four roles for them), and `tests/test_projection_record.py`'s projected fixture now records one (unknown) size per role. `tests/test_recorded_sizes_strict.py`.
- **`channel_index` resolves a FOV through the run, never through the FOV's own channel IDs (#394).** Given a `Fov`, `RunInputs.channel_index` returned the position of the channel in the FOV's own `channel_ids`, without checking that the FOV is this run's: a FOV of another run that lists the same image's channels in another order gave another index than the image's path. It now always takes the image's channel IDs from this run (its manifest entry and published description), refuses a FOV of an image the run does not have, and refuses a FOV whose channel IDs differ from the run's (`RunInputsError`, "a FOV of another run"). A FOV and its path give the same index. `tests/test_channel_index_foreign_fov.py`.
- **`check_sources` refuses caller axes that name a letter twice (#485).** A dimension the run gave no role (length 1) fits any letter, so `image_axes="YYX"` passed for an image whose roles are `(None, Y, X)`. Axes naming a letter more than once (case ignored) are now refused before any image is checked, with the same `ValueError` as a missing entry, naming the image and the letters. **Contract change for brick authors:** one image's repeated letters raise `ValueError` for the whole `check_sources` call (no issue list is returned for the other images), where before such axes could pass or be reported as one `axis_mapping_mismatch` issue; a brick that builds `image_axes` from user input catches `ValueError` or checks its axes first (contract §"Sources of a run"). `tests/test_check_sources.py`.
- **A folder inside an OME-Zarr store that cannot be listed is an error (#392).** The link and mount-point check of a store (`LinkGuard.check_store`) logged a folder it could not list and went on, so the store passed as checked although its links were not known. Such a folder is now the error `store_unreadable`, naming it, so discovery is not `ok`, and `RunInputs` and `convert` refuse it with the link errors (`LINK_CODES`). Contract §1 and user guide rows added. `tests/test_links_store_unreadable.py` (its permission variant skips when run as root, which ignores file modes; the other forces the listing error).
- **A stopped-run report holding a number too long to read is refused as unreadable (#455).** Python refuses to read an integer of more than 4,300 digits with a plain `ValueError`, which the stopped-run report reader did not catch, so `RunInputs.open` on a folder whose `discovery_report.json` held one raised it raw. It is now `RunReportUnreadableError` (`RUN_FOLDER_REPORT_UNREADABLE`, "it holds a number too long to read"), naming the report; the duplicate-key and non-JSON-number refusals are unchanged. Two cases added to `tests/test_run_inputs_stopped.py`.
- **The manifest's unnamed-channel list is checked against the unit's channels (#506).** `images_without_header_channel_names` was checked for its shape only: a position beyond the unit's channels (C 999 of 2), `none` listing only some positions and `partial` listing all of them were read. `read_manifest` now refuses (`ManifestFormatError`) a position that is not one of the unit's recorded `channels`, `none` unless every position is listed and `partial` when every one is, as the writer tells them apart. Runs written by the writer read as before. Two existing tests that forge a unit's `channels` now forge a list that fits its unnamed positions, so they still reach the open-time check they test. Cases added to `tests/test_unnamed_header_images.py`.
- **The description reader's table paths escape a quoted key (#406).** `key_path` put a key that is not bare between quotes as it was, so a condition ID holding a quote, a backslash or a newline gave a path that is not the key (`conditions."A"B".reference`, or a path broken over two lines). It now escapes the key as the canonical writer does (`conditions."A\"B".reference`); the one `toml_string` moved from `description_write` to `description_report`, where both use it. Bare keys are unchanged. `tests/test_description_key_path.py`.
- **Lab-tool links refuse bidi controls (#416).** The text of the links (`repository_url`, `experiment_path`, each repeat code and its repeat ID) refused control characters (Unicode `Cc`) but took bidi controls: an override such as U+202E could show a repeat-code mapping other than the one confirmed and recorded. The bidi controls U+061C, U+200E, U+200F, U+202A–U+202E and U+2066–U+2069 are now refused too (`lab_links_invalid`, the value shown escaped). Review fix: only those; other format characters (`Cf`) that names use, such as ZWNJ and ZWJ (U+200C, U+200D), the soft hyphen (U+00AD) and U+FEFF, are accepted as before, so a manifest the reader took before still reads. Ordinary non-ASCII letters are accepted, and nothing is trimmed or normalised. `tests/test_lab_links.py`.

### Added

- **Tag by repeat: another output folder is another draft** (owner requirement): pointing only the
  output folder at another draft of the same experiment reopens the channel grid on that draft
  (the draft is part of its reopening key), so its refused units stay listed and untagged; the
  header trust restores the draft's own record first when the memory is another draft's
  (`MatrixView.trust_headers`), and the save stays refused until it is.
- **Tag by repeat: override a listed unit** (owner requirement): from the list of units whose
  headers disagree with their repeat's row, **Override this unit (start from the row's tags)**
  opens the unit's tags prefilled with the row's, header names shown and disagreements
  highlighted. The unit counts as tagged only after **Confirm these tags**; the confirmation
  holds while the unit's own tags and header names are unchanged (`repeat_tags.Override`,
  `override_holds`; `notebook_channels_override`). A refused unit is counted only when the user
  confirms that unit: aliases saved by confirming or tagging another unit never clear its
  refusal, never tag it in fast mode (`RepeatRows.standing`) and never change its highlights
  (the refusal keeps the aliases of its time, `Refusal.channels`; `repeat_fill(frozen=...)`). A
  listed unit with the same header names, at every C index, as a confirmed one shows "same
  headers as <unit>, which you confirmed as <tags>" with **Confirm the same tags**, and
  **Confirm all N like it** when several are listed: one click each through the same
  validation and save as the editor (all or none), never automatic.
  A deliberate hand-tag of a listed unit on the grid (or a strict-mode block click on it) that
  leaves its tags complete and fitting its header is recorded as its confirmation, in the same
  draft write as its tags (`RepeatRows.hand_tagged`), so it counts and can be the source of
  **Confirm the same tags** like any confirmation.
  - A label renamed or removed after a refusal no longer breaks the editor: that cell opens blank
    (the unit stays unconfirmed until it is tagged), and a label gone is never offered by a
    one-click button. Before, the dropdown raised and every later redraw raised too.
  - Refusals and confirmations are kept in the draft file (optional `tag_review`, draft version
    still 4, `repeat_review.py`; written only while not empty; read strictly) and restored on
    opening, before headers are trusted: after a kernel restart a refused unit is still listed,
    untagged and unsaved until that unit is confirmed, and the one-click offer is still made.
  - Fast mode decides which refusals stand against the row's current reference unit, as the
    list does, and **Confirm all N like it** buttons keep a stable order.
  - The review belongs to the draft it was made in (experiment folder and draft file): a notebook
    pointed at another folder or output forgets the refusals, confirmations and editor state of
    the first and restores the new draft's own (empty without one), before headers are trusted;
    one draft's record is never written into another, and switching back restores the first
    from its file. A failed save of the review shows a line on the tagging grid and is retried
    at the next change.
  - A refused unit the user has not confirmed is never tagged by fast mode's header trust,
    whatever its row's reference is now (`RepeatRows.standing` is the refused units without a
    holding confirmation, kept in the draft's `tag_review`): removing the units before it in its
    row no longer lets it be tagged from aliases and cleared.
  - **Confirm these tags**, **Confirm the same tags** and **Confirm all N like it** save the
    tags and the draft's tag review with the new confirmations in ONE draft write
    (`TagGrid.commit(..., then)`): a refused write saves neither and confirms nothing. The save
    button stays disabled while the tag review is not saved in the draft, and any later saved
    tag change retries it. A confirmation made while an earlier review write is unsaved is that
    retry: its own write holds the whole review and is the only write (before, the retry ran
    inside the confirmation's save, before the confirmation was in memory, and wrote the review
    without it over the one just saved; the session counted the unit while the draft did not).
  - A refused unit whose channel count changed (a re-check) no longer breaks the override
    editor: it stays listed ("its channel count changed (N at the refusal, M now): choose every
    channel again", `repeat_tags.recount`) and the editor opens with one blank dropdown per
    channel it has now; the old tags are never cut, padded or applied, and a draft of another
    length is refused. A refused unit fast mode no longer offers (now inside the layout) stays
    refused.
  - A confirmed unit whose own header changes is listed again ("its header changed since you
    confirmed it: confirm it again", `repeat_tags.relapsed`), also when its new
    header fits its row and its tags are complete; a re-check no longer drops the refusal of a
    unit whose confirmation still holds, so it stays the source of **Confirm the same tags**.
  - A refusal is never dropped while its unit is still in the folder: a refused unit set to
    colour (RGB) or unusable keeps its refusal (and confirmation) through a re-check, and is
    listed again once it is back in a row; only a unit removed from the folder drops it
    (`RepeatRows.reconcile`). Before, the re-check dropped it, and set back to channels fast
    mode tagged it from another unit's aliases with no listing or confirmation. While the unit
    is colour (channels R, G and B) or unusable it is not listed and does not hold the save:
    there are no channel tags to confirm (`RepeatRows.listed` reads the same rows as
    `repeat_tags.repeat_groups`).
  - The save button's line says "the tag review is another draft's" only when a review of
    another draft was read; before Channels was opened it names the missing answers first, then
    "this draft's tag review is not read yet".
  - One authority releases a refusal: the unit's persisted confirmation (`tag_review`), read by
    `RepeatRows.listed`, `RepeatRows.standing` and so the save (`RepeatRows._released`). Before,
    a refused unit with complete saved tags left the list, and the save opened, when another
    unit's confirmation saved aliases matching its header. A header or aliases that fit later
    never release a refusal, and a re-check keeps every refusal of a unit still in the folder
    (it says "refused by its repeat folder's row and not confirmed since" when nothing else is
    left to say).
  - A unit refused because its own images disagreed keeps its refusal once they agree: it takes
    its row's reference and is listed ("its images agree again since the refusal ... confirm
    them") with its editor; its tags are never read from the new header, also in fast mode
    after a restart. Before, the re-check dropped it and fast mode could tag it from its header.
  - *Check and save* is refreshed right after a confirmation: the save button opens at the last
    confirmation (`RepeatRows.adopt`, called by `TagGrid.commit` before it refreshes).
  - A row click that fills some units and refuses others saves their tags, aliases and the
    resulting tag review (the new refusals, the refusals of the filled units dropped) in ONE
    draft write (`RepeatRows.apply` passes the review as `TagGrid.commit`'s `then`; one
    review-only write when it fills nothing), and memory takes the new refusals only once that
    write succeeded (`RepeatRows.adopt`). Before, the tags were written first and the refusals
    in a second write: a failure or an interruption between the two left a draft with the
    filled units' tags and no refusal of the others, which fast mode's header trust could tag
    after a restart. A refused write now leaves the draft and the session as before the click.
  - A strict-mode block whose click would confirm refused units names them under its dropdowns,
    outside the folded folder list ("A tag chosen here also confirms the refused unit(s) ...";
    `OverrideEditor.scope`, shown exactly when `RepeatRows.hand_tagged` would record one). The
    shipped stepper folds a block of more than three folders, so before a refused unit in it
    could be confirmed by a shared click without its name on screen. A fast-mode block of
    several units, a template edit, **Tag like the saved group** and a header pre-tag still
    record no confirmation.
- **`check_metadata(files, *, allow_z=False)` and `inspect_images(..., allow_z=False)`: header
  checks of Z-stacks for other tools (related: #438).** With `allow_z=True`,
  `z_stack_not_supported` is not reported; every other header check runs unchanged. The default
  keeps preprocessing's own refusal of Z. `inspect_experiment` (the experiment checks) takes no
  such keyword. `docs/contract.md` §20 names the stable entry points for header reading.

- **Cellpose notebook, a reused batch ID is not recovered as the old batch's (external audit B1,
  22 November 2026).** When the record write failed, the recovery check compared only the latest
  entry's batch ID and mask SHA-256, so a reused ID with another model or settings and identical
  mask bytes (refused by `write_record`) was reported `written` under the earlier batch's
  provenance. The check now needs the record's batch of that ID to have the expected batch's
  provenance (`SegmentationBatch.same_provenance`) and the image's latest entry to be exactly the
  expected one; otherwise the error propagates and `write_mask` rolls back. The earlier-mask note
  still comes from a `stray_backups` diff read under the lock (`on_published` is not told whether
  its writer made a backup; changing its signature is outside this fix).
- **Cellpose notebook, provenance under the write lock (external audit of PR #375, 22 November
  2026).** Each mask's SHA-256 and its record append now run in `write_mask`'s `on_published`,
  under the type's write lock (then the record's lock; never the reverse), so two overlapping
  batches can no longer leave a latest record entry naming one batch while the bytes on disk are
  the other's. A hash, newest-entry or record failure (an interrupt too) makes `write_mask` roll
  back under that lock (#397): an overwritten mask is restored byte for byte, a new one removed.
  `_withdraw`, its identity stamp and its own (wrong-folder) lock are gone. An existing mask not
  shown to be its latest recorded one is `needs_attention` in the table and counts, not
  `skipped`. The fail-safe tests compare on-disk SHA-256 with the latest record entry.
- **Cellpose notebook, review fixes (PR #375)**: the per-image hash/record step now catches
  `BaseException`, so a `KeyboardInterrupt` (stop button) between `write_mask` and the image's record
  write withdraws the mask (identity-checked) and then re-raises; the identity stamp and SHA-256 are
  taken under `write_mask`'s write lock (`on_published`, PR #367); a retry compares a recorded mask's
  SHA-256 with its latest record entry and reports "exists, but differs from its recorded provenance".
- **Cellpose notebook, failure-safe record (external audit C6).** A published mask is never left
  without its record entry: each mask is hashed and recorded right after publication, before the
  next image; if that fails the mask is removed (only if still the file written; otherwise a
  `WITHOUT provenance` warning names it), the image is `failed`, the remaining images are
  `failed` as not started and the batch stops. A retry reports a mask without a record entry
  as `exists without provenance` instead of a plain skip. A diameter giving fewer than one flow
  iteration is refused instead of clamped to 1; the docs and notebook say the verified device is
  the network's placement, not Cellpose's CPU post-processing. `Settings` moved to
  `segmentation_cellpose_settings` (re-exported).
- **Cellpose notebook** (`notebooks/MorphoBricks_Cellpose.ipynb`, step 2 of the segmentation
  hand-off; owner request of 21 November 2026): opens a described run, chooses the mask type and
  the channels **by channel ID** (dropdowns; a channel only some images have is refused with
  the resolver's `A_SCOPE_INCOMPLETE` message, shown unchanged), loads **Cellpose 4.2.1.1**
  (`cpsam_v2` by default, `cpsam`, `cpdino`, `cpdino-vitb`, or a model file), previews one image,
  segments every image without a mask and ends with a table of every image as written, skipped
  or failed with its error, then says how to declare the new mask type and rerun preprocessing.
  Cellpose is not a dependency: `segmentation_cellpose`, `segmentation_cellpose_model` and
  `notebook_cellpose` import `cellpose`, `torch` and `dinov3` only inside functions. What
  Cellpose 4.2.1.1 does silently is refused: a model name or file it cannot find becomes
  `cpsam_v2` (the model is validated before loading and the loaded weights file must be the one
  asked for), a missing GPU becomes the CPU (the device is stated, an unavailable one is refused,
  and the model must sit on it), uncached weights are downloaded (only with the download box
  ticked, after the notebook says they come from Hugging Face), channels beyond the first three
  are dropped by position (more than three are refused), and no diameter means the model's native
  scale, not an estimate (a blank diameter is recorded as the native scale, 0 is refused). The
  SHA-256 and file name of the weights, every effective setting and the DINOv3 commit
  (`cpdino` models, installed only when ticked, `--no-deps`, at a pinned commit that is not
  verified against `cpdino`) go into the `SegmentationBatch`, with the full normalisation, the
  flow iterations, whether the weights were downloaded and from where, and a note that Cellpose may
  run its flow-threshold step on the CPU (and the masks on the CPU on `mps`). The model's device is
  verified on every parameter and buffer of the network. The batch ID is `new_batch_id()`. 2D
  images only.
- **Segmentation hand-off** (owner request of 21 November 2026, step 1 of the Cellpose notebook
  plan): `segmentation_handoff` and `segmentation_record` (numpy and tifffile only; no
  segmentation tool is imported). `images_to_segment` lists the run's images that have no mask
  of a type yet, `segmentation_input` reads channels **by canonical ID** through
  `resolve_request` as `(C, Y, X)` stored values (the resolver's refusals unchanged, 2D only),
  `write_mask` writes a checked label image as a zlib-compressed `int32` `YX` TIFF at
  `<masks>/<type>/<image's folders>/<position ID>.tif`, atomically and never over an existing
  mask unless asked (a masks folder inside the experiment or the output folder is refused), and
  `SegmentationRecord`, `SegmentationBatch`, `write_record` and `read_record` keep one versioned,
  append-only `segmentation_record.json` per mask type (a batch per run of the tool, each
  written mask with its SHA-256, so a second model never erases the first's provenance); a mask
  type is checked like any discovered one (`NA`, whitespace, NFC); duplicate and ambiguous masks
  and a type spelled two ways are refused before writing; a mask is claimed with an exclusive create and
  then moved into place, so it is never silently replaced and needs no hard links (Google Drive). The masks step skips that file silently instead of
  warning `mask_without_image` (only directly in a type folder). "Has a mask" is decided by the run's own pairing (either layout, any case), `write_mask` refuses a twin elsewhere and never replaces a mask another writer made in between, and `resolve_segmentation` / `SegmentationPlan` resolve the channels once for a batch. The pairing also counts the label images inside OME-Zarr images and applies the run's own `_name_issues` and `_duplicate_issues` (no second copy of the rules), so an OME-Zarr image that has a `labels/Cells` mask is not listed and is refused by `write_mask`. `write_record` holds an exclusive lock file (`.segmentation_record.lock`, refused at once when held, removed only while it still names this writer) while it rewrites the record; it is the run's own lock, now in `lock_file.py` (`exclusive_lock`, `LockHolder`, `read_holder`) and shared with `run/lock.py`, and `new_batch_id()` makes a batch ID unique even within one second. The exclusive create and the lock protect writers on one computer only, not two Colab sessions on one Drive folder. Contract §15.5.
- **Segmentation hand-off, audit fixes (PR #367)**: the helper now applies the run's own
  `_description_name_issues` to every discovered mask type (an unrelated type `NA` or a decomposed
  name is refused by `images_to_segment` and `write_mask` as the next described run refuses it,
  `R_MASK_TYPE_NAME_INVALID`); `write_mask` holds one exclusive per-type write lock
  (`<masks>/<type>/.segmentation_write.lock`, refused at once, never waited on) from the twin check
  to the published mask in both modes, so a default writer can no longer replace the finished mask
  of a concurrent `overwrite=True` writer (contract §15.5 also documents the transient zero-byte
  placeholder and that preprocessing must not run on the masks folder during a batch). `LockHolder`
  gains a random `token`, written in the lock file and compared on removal (a lock without one,
  from an older run, still reads, token `""`). `write_mask(..., on_published=callable)` calls it with the
  published path while the write lock is still held (not when refused; its error propagates, the mask
  stays), so a caller can hash or stamp the file before another writer can replace it.
- **`write_mask` rolls back when `on_published` fails** (external audit of #375, 22 November 2026).
  The caller's provenance step now runs in the callback under the type's write lock; if it raises
  (any exception, `KeyboardInterrupt` too), `write_mask` restores an overwritten mask byte for byte
  from a hidden copy kept beside it (`.<name>.previous.<random>`, skipped by the masks step, removed
  on success) or removes a new mask, still under the lock, then re-raises. A rollback that cannot
  restore or remove raises `SegmentationError` naming both files and keeps the copy. Before, a
  failed overwrite left the new mask published and the earlier valid mask was lost. The record's
  duplicate-image check is linear (a seen-set instead of `list.count` per entry).
- **Docs: `on_published` rollback and record durability** (external audit, 22 November 2026): the
  `write_mask` docstring and contract §15.5 say that the rollback happens on every callback exception
  even after the callback committed (it must reconcile its own post-commit failures), and that the
  record is replaced atomically but not fsynced (not a power-loss guarantee). Behaviour unchanged.
- **`write_mask` decides its rollback from the file system** (review of #397): an interrupt right
  after the move but before `write_mask` returned used to delete the copy of the earlier mask, so the
  new mask stayed and the earlier one was lost; now the target's inode says whether the move happened
  and the earlier mask is restored (a new mask removed). New `stray_backups(masks_root, mask_type)`
  lists `.<name>.previous.<random>` copies left by killed processes; they are reported, never deleted.
- **Cellpose batch: the mask and its record stay together when `write_record` fails after saving**
  (review of #375). If the record file was saved and then the call raised (`OSError` releasing the
  lock, `KeyboardInterrupt` after the replace, or an interrupt before the entry was noted), the
  callback re-reads the record; when the image's latest entry is this batch with this SHA-256 the mask
  is kept (not rolled back), an error stops the batch and an interrupt is raised again with the image
  in the final record. An interrupt after a successful commit is no longer swallowed. Whether an
  earlier mask was replaced (the table's "restored" or "removed" note) is read under the write lock.
  The notebook's batch summary lists stray `.previous` copies (`stray_backups`), never deleting them.
  New `segmentation_cellpose_commit` module (`check_newest` moved there).
- **Channel-identity check after the run** (contract §14.1, design
  `channel-identity-check-2026-11-21` in MorphoFeature's `claude/restart-doc`): from the image
  summaries the intensity checks already make (no pixel read), every imaging unit's channel is
  compared with the same channel of the other units of its condition (signature: a scale-free
  log of the median, the high percentile and the high minus low percentile, with an offset of
  0.3 % of the channel's own median high percentile (at least one count for integer types), so
  16-bit and 0-1 float images give the same verdicts (while the integer floor is not in
  effect) and bright channels do not hide dim ones; a unit's channel is measured against another
  channel's reference on that channel's scale; known limit: float images converted from integer
  data with medians near zero can give false `channel_unlike_others` warnings; median/MAD reference without the unit itself, across the experiment with fewer than 3
  units in the condition, and said so). New warnings
  `channel_unlike_others` (with the nearest channel, or a channel the unit does not have) and
  `possible_channel_swap` (a mutual pair is one warning, or a clear look-alike of another
  channel of the unit), never blocking, in the run report and `RunResult.channel_identity`,
  printed by `run` and shown in the notebook under **Do the channels look like themselves?**
  with a plot of brightness against contrast (flagged units circled and labelled, swaps drawn
  with an arrow from the reference used). Units of different pixel types are not compared;
  channels with too few reference units are listed as not checked; a swap made in every unit
  of a condition is not found. The limits (`ChannelIdentitySettings`: `outlier_limit` 3.5,
  `min_reference` 3, `mad_floor` 0.2, `min_log_difference` 0.6, `swap_limit` 1.0,
  `swap_ratio` 3.0, `partner_ratio` 2.0, chosen with a false-positive simulation) are recorded
  in the manifest's new optional key `channel_identity`, beside `intensity_checks` (manifest
  version unchanged).

- **Image QC metrics per plane and channel, computed in the histogram pass** (MorphoFeature
  design `image-qc-metrics-2026-11-21`, metrics 1-8): a new run-folder table `image_qc.csv`, one
  row per plane and channel, with `foreground_fraction` (Otsu, with `otsu_threshold` and
  `otsu_separation`), `entropy`, `normalized_variance`, `tenengrad`, `laplacian_variance`,
  `correlation_1/4/16`, `local_focus_median/p10` and `tile_mean_cv`, scale-free and measured
  from the blocks the histogram already reads (no extra read; `image_qc`, `image_qc_sums`,
  `image_qc_moments`, `image_qc_table`, `image_qc_record`). The manifest gains the optional key
  `image_qc` (file, SHA-256, `qc_version` and settings; manifest version stays 5). The table
  follows the histogram step's reuse and resume rules: staging version 2 stages it with the
  rows (a version 1 staged record is discarded and read again), and a run whose earlier
  manifest has no `image_qc` entry recomputes every row once. `tools/benchmark_image_qc.py`
  times the histogram step with and without the metrics on identical outputs. The
  power-spectrum slope (PLLS) is not included (cost). Contract §19, user guide §6. Each blank
  metric has a reason in the `blank_reasons` column (`constant_plane`, `no_pairs`,
  `no_variance`, `non_positive_mean`, `plane_too_small`, `non_finite_pixels`,
  `no_finite_pixels`), and the reader and writer refuse inconsistent status, metric and reason
  combinations. The contract states what the metrics are not: scale-free only under pure
  multiplication (an offset changes the ratio metrics), `otsu_separation` of noise is 2/pi (use
  `correlation_1` for emptiness), `local_focus_p10` is content coverage, central-difference
  Tenengrad (not Sobel), Pearson lag correlations (not Haralick), and the block tolerances are
  observations, not guarantees.

- **Tag this repeat folder (all conditions)** on *Tag channels* (owner request of 20 November
  2026): one row of tags per biological-repeat **folder name** and channel count; set once, it
  is saved for every condition's imaging units in that folder (technical repeats included),
  each unit keeping its own list (`repeat_tags`, `notebook_channels_repeat`). Each unit's
  header is checked against the row: a contradiction is listed (always the current state) and
  the unit is not filled, and the description is not saved while any is listed; a unit with
  another channel count is in another row. Rows are keyed by folder name (*Tag channels* comes
  before the pairing): when a saved pairing puts one folder name of different conditions into
  different biological repeats, the row is flagged with each condition's repeat and fills
  nothing. In fast mode a row offers only the units outside the layout, and those it fills
  are tagged on their own (`channels_from = "unit"`) once saved, the way to describe repeats
  with an extra channel; unticked, a row for every repeat folder. On a reopen a row shows the
  tags all its units already hold (a convenience; the description format does not change).

- **The description's fast mode** (experiment-v1 4.3a, 4.4): the optional top-level table
  `channel_layout` (`channels`, `image_type`, `confirmed_on`) and the unit key `channels_from`
  (`experiment` or `unit`) are read, validated (`E_FAST_LAYOUT_MISMATCH`,
  `E_FAST_MARKER_WITHOUT_LAYOUT`, and `E_MISSING_FIELD`, `E_ENUM`, `E_UNKNOWN_CHANNEL`,
  `E_DUPLICATE_CHANNEL_IN_UNIT`, `E_ID_NOT_NFC`, the RGB codes for the list itself) and written
  in the canonical order (`channel_layout` after `channels`, `channels_from` after a unit's
  `channels`). A file without the table is strict per-unit; no reader supplies it.
  `channels_from` is in no section digest; a changed `channel_layout.confirmed_on` with an
  unchanged list is `R_CONFIRMED_ON_CHANGED` (`t18`).
- **`R_FAST_LAYOUT_CONTRADICTION`** (experiment-v1 section 8, "Fast-mode checks"): every image
  of a unit with `channels_from = "experiment"` is compared with `channel_layout` from its header
  only, before any pixel is read. One refusal lists every contradicting image (FOV key, path)
  with every contradiction found in it (`image_type`, `channel_count`, `header_order`,
  `header_names`, with C indices, expected and found) and names the fix: tag those units on
  their own (`channels_from = "unit"`), then run again. In such units it replaces
  `R_CHANNEL_COUNT_MISMATCH`, `R_HEADER_CONTRADICTION`, `R_IMAGE_TYPE_CONTRADICTS_HEADER` and the
  channel parts of `R_UNIT_NOT_HOMOGENEOUS` (which stays for the other axes);
  `R_RGB_OVERRIDE_NOT_THREE_SAMPLES` keeps its priority. `PhysicalReport` carries each image's
  structured contradictions (`PhysicalIssue.contradictions`). Units tagged `unit` keep the
  strict codes. Experiments with extra channels in some images are refused, never converted.
- **Run manifest:** each unit record of a fast-mode description has `channels_from`; a unit
  following the list has `fast_layout_images` (per image: `path`, `fov_key`, `header_verified`,
  and per channel the name as read and its evidence, `header` or `statement`).

- **FC1, the writer default.** The notebook publishes a new description in fast mode while
  *Every imaging unit has the same channels in the same order* is ticked (the default): the list
  is the tagged unit's row of tags, its date the day of the user's action, and each unit is
  marked `experiment`, or `unit` only by the user's action (switched to its own, or its cells
  clicked to other tags); a unit tagged from its header names with no click stays
  `experiment` and is refused at the check when it contradicts the list. Unticked, the file
  is strict. The command line's one-command path:
  `describe EXPERIMENT --channels A,B --image-type channels --accept-ids --comparable
  --confirmed-on YYYY-MM-DD --publish` (every answer stated in the command; the tagged unit is
  the first in folder order and its header names are confirmed; every image is checked against
  the list before anything is written: an image whose header cannot be read, or whose channel
  count it does not state, refuses publication and is listed); `--strict` keeps the per-unit
  mode.
- **The mode is kept (experiment-v1 section 10).** A published file reopens in its own mode:
  the draft carries `channel_layout` and every `channels_from`, and the notebook's tick follows
  it. Switching is the user's tick only, recorded in the draft (`switch_mode`); publication
  refuses a candidate of another mode without it (`mode_switch_unconfirmed`), and a recorded
  switch that changes nothing.
- **New units under a fast-mode file** (P15, P38) are drafted with `channels_from =
  "experiment"` and the list materialised; a contradicting one is refused at the run
  (`R_FAST_LAYOUT_CONTRADICTION`), never switched to `unit` by the draft.

- **Publishing fast mode needs every image checked (owner decision of 20 November 2026,
  plan §12 item 84).** In fast mode the notebook always saves the draft, but *Check and save*
  refuses to publish while any image contradicts the channel list
  (`R_FAST_LAYOUT_CONTRADICTION`) or is not checked against it, listing every reason
  (`CandidateCheck.fast_refusals`, `can_publish`). Strict mode is unchanged (10 November
  2026: it saves, and says the run will stop).
- **Only the user's action marks a unit `unit`:** a tag, an image type or the RGB header
  override the user answers for that unit (`notebook_channels_view.note_user_units`); a
  no-click tag from header names never does.

### Fixed

- **Tag by repeat: a row click's refusals are taken into memory before any further write**
  (external re-check ao, 24 November). In fast mode the click's statement save ran before
  memory adopted the refusals the first write had saved; an interruption there left a unit
  refused in the draft but not in the session, whose save gate reads memory. `TagGrid.commit`
  now adopts right after the save, and *Check and save* stays disabled while the session's tag
  review differs from the draft's (`RepeatRows.saved`).
- **Tag by repeat: memory behind the draft never overwrites its saved tag review** (external
  re-check as, 24 November). After a write that set the tag review succeeded (a row click's
  tags and refusals, an editor's or a hand-tag's tags and confirmation), an interruption before
  memory took it left this session's refusals and confirmations behind the draft's; reopening
  *Tag channels* in the same session then reconciled and persisted that stale memory over the
  saved review, erasing a refusal (the unit no longer listed, and the save possible) or a
  confirmation. A preexisting refusal in memory also kept `restore` from reading the draft.
  Memory now remembers the review it last took or wrote (`RepeatRows.seen`, in the new
  `notebook_channels_memory.ReviewMemory`) and takes the draft's again whenever it holds
  another (`sync`), before anything lists, holds out, reconciles or writes; a review is written
  only over the one memory saw. A save of the answers stopped by an interruption no longer
  leaves memory holding answers the draft file never got: `_save_answers` keeps them only when
  the file holds exactly their bytes (`run.draft_file.draft_holds`), else goes back to the
  answers before, and fast mode's strict page's draft follows a save the file took
  (unticking no longer writes back a draft without it). Uninterrupted saves are unchanged.
- **Tag by repeat: a click that fills no unit keeps its refusals after an interruption**
  (external re-check av, 24 November, blocker 1). A repeat folder's row that refuses every unit
  it offers writes only the tag review (`RepeatRows._save_review`). That write marked the
  review as seen (`ReviewMemory.seen`) before memory took the refusals (`adopt`); stopped in
  between, memory stayed behind a draft `sync` took for the one it saw, and the same session's
  reconcile and persist erased the refusals from the draft. A row click's write is now marked
  seen only by `adopt`, which takes the refusals first.
- **Two notebooks on one output folder: a stale one never writes over the other's draft**
  (external re-check av, 24 November, blocker 2). Each notebook holds the whole draft as it
  read it; the output folder's lock made their writes one at a time but not current, so the
  second wrote its stale answers over the first's saved refusal, confirmation or tags. The
  notebook now pins the draft file's generation (SHA-256 of `morphobricks.draft.json`) when it
  reads the draft and after each save of its own; `run.draft_file.save_draft(expected=...)`
  and `publish_draft(expected=...)` compare it with the file under the same hold of the lock
  as the write and otherwise refuse with `R_DRAFT_CHANGED` (`DraftChanged`), writing nothing.
  Every save of the notebook (every card, the tag review, *Check and save*) and its
  publication pass it; a folder this notebook never read is written only while it has no
  draft file. A save stopped by an interruption keeps the new answers only when the file holds
  them; when it holds neither them nor the draft before (another writer in between), every
  later save is refused until the folder is checked again. `draft_holds` is replaced by
  `draft_generation` and `answers_generation`. The command line writes no draft.
- **`describe --publish` never publishes over the notebook's saved draft** (external re-check
  ay, 24 November, blocker). The command built a new fast-mode description from its flags and
  published it with `run.description_file.publish_description` without reading
  `morphobricks.draft.json`: a strict-mode tag review's refused units (or a draft another
  notebook held stale) were published without the action on each unit that alone releases
  them. `publish_description` now refuses, under the output folder's lock, while a draft file
  exists (a symbolic link too), with `R_DRAFT_EXISTS` (`DraftExists`, a `ValueError`) naming
  the draft and saying to finish and publish it in the notebook, or to remove or archive it
  deliberately; nothing is written. `publish_draft`, which publishes that draft itself
  (generation-checked), still calls `publish_locked` directly and is unchanged; the command is
  the only other caller. An output folder with no draft is published as before.
- **An unusable draft is copied aside only by a save that passes its generation check**
  (external re-check ay, file item). The notebook copied it to
  `morphobricks.draft.unused-N.json` before the locked check of `save_draft(expected=...)`, so
  a stale save that was then refused had copied another notebook's newer draft. The copy is now
  made by `save_draft(..., keep_previous=True)` after the check, under the same hold of the
  lock, never over an existing copy; a copy that cannot be written (`UnusedDraftNotKept`)
  replaces nothing. `UNUSED_PREFIX` moved to `run.draft_file`.

- **Notebook installer: the installed commit, not only the version (#371).** Cell 1 of the
  Preprocessing notebook reused any installed package reporting version 0.8.0, so a 0.8.0 built
  from another commit (a development install from `main`) was taken for the release. It now
  reuses an installed package only when pip's PEP 610 `direct_url.json` names the repository at
  `RELEASE_REF`, installs `RELEASE_REF` otherwise (missing or unreadable record, another URL or
  commit) and stops if the install still records another commit. An editable install is treated
  as a local checkout: used when it is the clean `RELEASE_REF` commit, refused otherwise. The
  banner shows the commit. The Cellpose notebook shares the same two functions, now also
  checking the URL and tolerating an unreadable record, and shows the installed commit.
  pip keeps an installed package of the same version as "already satisfied" whatever commit it
  came from (pip 24.1.2 and 26.3), so both cells first replace another commit with
  `pip install --force-reinstall --no-deps` of the pinned requirement (the package alone, never
  numpy or another package a running kernel has loaded), then install what is missing.
  When pip replaced a preprocessing the kernel had already imported, both cells stop and ask for
  a restart: the version is the same, so only the loaded module shows it. If pip still keeps
  another commit after that, the stop gives the exact force-reinstall command instead of asking
  for a restart that would not help. Outside a local checkout, both cells stop when the imported
  package is not inside the folder pip installed it in (a checkout's `src` as the working
  folder), so the banner never shows the pinned commit for other code.
- **Tag this repeat folder: refusals after a folder re-check** (#372): when the tag grid opens
  on new layouts, `RepeatRows.reconcile()` drops the refused units that are no longer in an
  offered row (removed, now colour or unusable) and recomputes the others against their row's
  current reference (`repeat_lead`, `repeat_apart`, `differences`); a surviving contradiction
  is kept, with its text worded against the reference as read now, and a unit that no longer
  contradicts is dropped. A removed unit no longer blocks publishing. The row now says "N units
  eligible for this row" (it fills only those whose tags pass the header check). The
  reference is the whole row's in fast mode too, and a unit with incomplete own tags stays
  listed. Tests: a parameterised `balance_table` pairing regression (missing pairing,
  case-distinct labels, unused pairing keys); the `test_372_*` notebook tests in
  `tests/test_notebook_tag_by_repeat_recheck.py` (removed unit, changed reference, unchanged
  recheck, fast-mode reopen, incomplete own tags).

- **Tag this repeat folder (all conditions)** (#366, after #363):
  - A row never fills an acquisition whose images disagree (other header names or colour, or
    another channel count within the unit: `uniform` or `counts_agree` false); it lists the
    unit and says its images must be corrected or separated, and the description is not saved
    while it is listed (`repeat_tags.repeat_apart`, reusing `channel_matrix.eligible` and `apart_reason`).
  - A pairing collision is decided from the whole membership of the repeat folder name, before
    the units are grouped by channel count and before fast mode filters them, and is
    re-checked on the button: every row of the folder is flagged and fills nothing
    (`repeat_tags.repeat_members`, `dataset.canonical_repeat`, now also used by `published_answers` and `notebook_design`).
  - A refusal is dropped only after the save that fitted the unit succeeded; a failed save no
    longer clears the contradiction, so the unit stays listed and *Check and save* still
    refuses.
  - The row's reference unit is the first one whose images agree, never a unit that is
    listed as disagreeing (`repeat_tags.repeat_lead`); the row says before any click which
    units it will not fill.

### Changed

- **Tag by repeat, fast mode: a refused unit whose header is fixed stays refused until
  confirmed** (behaviour change, owner decision of 22 November). A unit a repeat folder's row
  refused, and that the user has not confirmed, is left out of fast mode's header trust
  (`RepeatRows.standing`). So when its image header is corrected to fit its row, a re-check no
  longer tags it from its header and releases it, as before this release: it stays refused,
  untagged and listed, with "its own tags are incomplete: a refused unit is never tagged from
  its header, even one that fits now; confirm its tags", until the user confirms it (**Override
  this unit**, **Confirm the same tags**), tags it by hand, or fills it with its row.
  Nor is it tagged by any fast-mode click that is no action on it alone (external re-check ao,
  24 November): a layout template edit, **Tag the N new unit(s) like the first tagged unit**, a
  dropdown shared by several units, **Tag like the saved group** or a header pre-tag leave its
  tags unchanged (`TagGrid.held_out`); before, a blank template edited through its shared
  dropdown wrote the new tags to it when another unit's confirmation had saved its header
  names as aliases.

- **The Cellpose notebook's pin check covers the code it runs, not all of `src/` (#421).** A change
  under `src/` no longer needs a new `RELEASE_REF` in `notebooks/MorphoBricks_Cellpose.ipynb` unless
  the notebook runs it. What it runs is derived from its cells (`tests/notebook_pin.py`): the package
  modules they import, then every module those import (at any depth, inside functions too, parent
  `__init__.py` included), taken at `RELEASE_REF` and at `HEAD`. The check still fails for any
  difference in those files, in a non-Python file of the package, in `hatch.toml` or `.gitignore`,
  and in `pyproject.toml` except the `[tool]` tables no build reads (Ruff, pytest, the code rules;
  `[project]`, `[build-system]` and `[tool.hatch]` stay strict). A cell that reaches code another
  way (a module loaded by name, `exec`, a command other than `python -m pip`) is refused, never
  assumed unchanged; so are a command reached by an alias, a `from` import or `get_ipython`, a
  second install not at `@{RELEASE_REF}` and an IPython `!`/`%` line. Package code that runs a
  file or text (`exec`, `runpy`, `spec_from_file_location`) is refused, a package module it names
  in a string (`python -m morphobricks_preprocessing.x`) is followed, and the build must ship only
  `src/morphobricks_preprocessing` with known `[tool.hatch]` settings and no `hatch.toml`. CI's
  test job checks out the full history so this check runs there; a missing pin fails in CI
  instead of skipping. The Preprocessing notebook's tests read their cells and pins through the
  same helpers (`code_sources`, `install_setting`).

- **Another memory limit recomputes the rows when planes are read in blocks**: the image QC
  neighbour metrics of a plane read in blocks depend on its blocks, so rows measured under
  another limit were silently reused (and resumed). With the earlier run or this one reading any
  plane in blocks, a changed `memory_limit` recomputes every row (reason in the report), and
  staged rows of an image read in blocks are resumed only under their limit (`RowKey.block_limit`);
  whole planes on both sides still keep their rows. The QC rows reused must also match the
  histogram rows' full identity, not only plane ID and channel. The working memory of the QC sums
  (`image_qc.qc_memory`) is part of the plane and block estimates (`plane_binning.Binning`), so
  blocks are a little smaller; a float plane's sums are centred on its mean, not a rounded one.
- **NumPy 2.0 or later** (the image QC sums use `numpy.vecdot`), with the dependency floors
  raised to releases that import with NumPy 2: SciPy 1.13, Matplotlib 3.8.4 (`notebook`) and
  scikit-image 0.24 (`he-mask`). Checked on Python 3.11 with the lowest versions of every
  dependency and on 3.13 with the newest.
- **Draft file version 4** (`morphobricks.draft.json`): the keys `channel_layout` and
  `switch_mode`, and a unit's `channels_from`. A version 3 draft is refused (`unknown_version`;
  it was written under the old Spec pin anyway, `spec_commit_mismatch`).

## v0.8.0 (19 November 2026)

**Lazy windows, measured codecs, and `imagecodecs` as a required dependency.** A minor release
(semantic versioning before 1.0, `docs/development.md`: the minor version moves for a breaking
change, here the *Breaking* entries below: `imagecodecs` is required and codecs without a
measured memory bound are refused; owner decision of 19 November 2026, first prepared as
v0.7.1), with no format change: run manifest version 5, `plane_histograms.csv` schema
version 5, resolver contract version 3, `mask_relationships.json` report version 4,
`mask_representation.json` version 1, conversion record version 4 and discovery report version 1
are those of v0.7.0, whose runs are read as they are. It brings exact window reads of large
tiled images for every consumer (#339, `docs/design/lazy-windows.md`) and `map_windows` (#346),
`he_tissue_mask_array` (#343), the `max_ram` worker planner (#341), window memory estimates that
hold as upper bounds (#349, #353, #355) and the review follow-ups (#347). Its last blocker (#356,
merged as #357) sizes windows from the decoded pages and reads only codecs with a measured memory
bound: LZW and JPEG are now read, decoded by imagecodecs alone (JPEG by libjpeg, with no LJPEG
fallback), and any other codec is refused from its header with `compression_not_bounded`.
`imagecodecs` moves from the `dev` extra to the core dependencies, so installing the package
now installs it. Normalization stays pinned at v0.7.1 and the Spec pin stays at `bf68d30`.

### Breaking

- **imagecodecs is a required dependency, and the only decoder of compressed TIFFs in the
  bounded readers** (#356, review B2; owner decision of 18 November 2026). `imagecodecs>=
  2024.12.30` moves from the `dev` extra to the core dependencies. With it installed, tifffile
  decodes deflate (codes 8 and 32946) with `imagecodecs.deflate_decode` and LZMA with
  `imagecodecs.lzma_decode` instead of the standard library's `zlib` and `lzma`, and LZW (which
  tifffile cannot decode without it) with `lzw_decode`; a JPEG piece is decoded by imagecodecs'
  libjpeg decoder called directly, never through tifffile (see *Fixed*, F1): one measured
  decoder path. The bounded readers (windows, every channel of a plane, blocks) check it at run
  time, from the header and before any pixel is read (`codec_bounds.decoder_unmeasured`):
  imagecodecs missing, older than 2024.12.30, built on a libjpeg other than libjpeg-turbo 3 (for
  JPEG), a libjpeg decoder that is not compiled (a Python wrapper, where a fallback could live),
  or a decoder other than imagecodecs' in tifffile's table, is refused with
  `CompressionNotBoundedError` (`compression_not_bounded`) naming what was found and "install or
  upgrade imagecodecs"; nothing falls back to another decoder. Values are unchanged (the same
  deflate and LZMA streams decode to the same bytes). The deflate and LZMA bounds were measured
  with `tracemalloc` (#339, #351); their RSS on the standard library's path went over the
  estimate in 2 of 5 runs in the review of this PR (a deflate window, 1.06), and stays at 0.50
  with imagecodecs; the block reader's deflate and LZMA estimate is still #342's (item 3).
- **Only codecs with a measured memory bound are read by the bounded readers** (#356, P2,
  external audit of `6a3446b`; owner decision of 18 November 2026: refuse untested codecs). The
  readers that plan their working memory before any pixel is read decode only the TIFF codecs
  listed, with their measured evidence, in `codec_bounds.TIFF_BOUNDED`: uncompressed, deflate
  (codes 8 and 32946, without a predictor or with the horizontal predictor), LZMA (no
  predictor), LZW (code 5, without a predictor or with the horizontal predictor) and JPEG (code
  7) in the measured form: 8-bit greyscale, RGB or YCbCr (subsampled at most 2 × 2), interleaved,
  without an NDPI header (owner decision of 18 November 2026: measure JPEG, the usual H&E and
  brightfield whole-slide export, and LZW, then read them; see *Added*). At v0.7.0 any other
  codec was estimated with deflate's state, a bound never measured (and its native allocations
  unseen by `tracemalloc`). Now a TIFF stored with any other compression or predictor, or a JPEG
  page in another form, is refused from its header, before any pixel is read, with the
  compression and the fix named (save it again as an uncompressed, deflate, LZW or LZMA TIFF,
  tiled for a large image, or as OME-Zarr): the new `CompressionNotBoundedError` (a `PlaneReadError`,
  `code = "compression_not_bounded"`, exported by the package) and, for windows,
  `windows.WindowCompressionError` (also a `WindowLayoutError`). No bound is invented. **Newly
  refused**, for TIFFs stored with old-style JPEG, PackBits, Zstandard, WebP, JPEG 2000, JPEG XL,
  PNG, LERC or the floating-point predictor (or the horizontal predictor with LZMA or with no
  compression), or with JPEG of 12-bit samples, separate colour planes, other colour spaces or
  samples, YCbCr subsampled more than 2 × 2 or an NDPI header, whatever their size:
  - every window read and plan: `read_window`, `window_plan`, `WindowReader` and
    `RunInputs.window_reader` (`read_window`, `window_plan`), `cache_plan` /
    `RunInputs.window_cache_plan`, `window_map.map_plan` (and so `map_windows` /
    `iter_windows`), and the mask windows `read_mask_window` / `mask_window_plan` of such a mask;
  - `RunInputs.read_plane` (every channel of a plane, `plane_channels.read_xyc_plane` and
    `xyc_plane_memory`), and with it `RunInputs.read_image` and its `LazyImage`, and the H&E
    tissue mask of a run's image (`RunInputs.he_tissue_mask`, `preview_he_tissue_mask`, which
    read through `read_plane`);
  - and, only for images whose planes are **over the memory limit** (read in blocks at v0.7.0,
    with the warning `planes_read_in_blocks`): `check` and `run` (`check_planes` now reports the
    error `compression_not_bounded`, so the run stops before any pixel is read), `convert`'s
    checks, `iter_planes` / `iter_xyc_planes`, `planes.read_plane` and its reduced preview
    (`preview=True`, `read_sample_plane`: the notebook's axis preview of such an image).
  Unchanged: planes within the memory limit read whole (`planes.read_plane`, the run's
  histograms, the conversion): their estimate is not stated as an upper bound for any codec, so
  the rule does not reach them and they read every codec tifffile decodes, as before (contract
  §9.1 *Codecs*, `docs/design/lazy-windows.md`). Raising the memory limit so that such planes
  are read whole is the other way out for a run. OME-Zarr reads are not refused by codec; the
  OME-Zarr codecs the measurements cover are recorded in `codec_bounds.ZARR_MEASURED` (Blosc
  LZ4 for zarr format 2, Zstandard for zarr format 3). The allowed codecs read bitwise as
  before. New tests write each refused codec when its encoder is available (only that codec's
  test is skipped otherwise) and rewrite the compression tag of an uncompressed file to each
  refused code (never skipped): every bounded reader refuses with the exact message and no pixel
  read.

### Added

- **LZW and JPEG TIFFs are read by the bounded readers, with measured memory bounds** (#356,
  owner decision of 18 November 2026). JPEG-compressed TIFFs (the usual H&E and brightfield
  whole-slide export: YCbCr 4:2:0 as tifffile and scanners write it, RGB-encoded as Aperio SVS,
  greyscale; the JPEG tables in the TIFF header) and LZW (with or without the horizontal
  predictor) are read in windows (`read_window`, `WindowReader`, `map_windows`, mask windows),
  by `RunInputs.read_plane` (and `read_image`, the H&E tissue mask) and in blocks, bitwise as
  tifffile reads them. They are decoded by imagecodecs in C, so their estimates
  (`window_memory`) count what `tracemalloc` cannot see: LZW's code table (40 KiB with
  imagecodecs 2026.11, about 150 KiB with 2026.3, the last for Python 3.11; counted at 192 KiB)
  and libjpeg's state (about 22–30 KiB; counted at 64 KiB); two decoded JPEG pieces; libjpeg's
  rows (44 rows of the piece's width, at libjpeg's largest vertical sampling factor) and a
  progressive piece's coefficients (2 bytes per sample, padded to 32-pixel MCUs; counted for
  every JPEG piece, as the header cannot tell), for the piece and the previous one, whose buffers
  the C allocator may still hold. One definition (`window_memory.tiff_piece_work` with the piece's
  `PieceDecode`) is used by windows, every channel of a plane and blocks; blocks of the other
  codecs keep their estimate (#342). `tests/test_codec_memory.py` measures in a fresh process,
  over JPEG tiles of 256 and 512 and strips, YCbCr 4:2:0 and 4:2:2, RGB-encoded and greyscale,
  baseline and progressive, compressible and noisy, and LZW `uint8` and `uint16`, windows
  (inside a piece, across pieces, the whole plane; uncached and cached), every channel of a
  plane with 1 and 4 tifffile threads and blocks, on Python 3.13 (imagecodecs 2026.11.11) and
  3.11 (2026.3.6): peak RSS at most 0.90 of the estimate, traced
  peak at most 0.97 of its Python part, and, for one piece, the C library's memory (C heap
  sampled through glibc's `mallinfo2`) at most 0.98 of its terms. Lowering the codecs' states,
  the JPEG decode copies, coefficients or rows to zero (and the copies to 1) fails a test;
  `JPEG_NATIVE_PIECES` (the previous piece's libjpeg buffers, counted for what glibc may still
  hold) is **not mutation-covered**: lowered from 2 to 1, no test fails reliably (the review of
  this PR saw 1 failure in 4 runs on Python 3.11's stack, at 1.001; never on 3.13's). It stays
  on that evidence, which is not deterministic. A YCbCr-subsampled JPEG is now read in windows and blocks (the decoder upsamples
  a piece whole; at v0.7.0 it was refused as "subsampled colour"), and a JPEG piece whose stream
  declares more pixels than its piece is refused before it is decoded (`PlaneReadError`), by
  every read of a JPEG TIFF (windows, blocks, every channel of a plane, a whole plane): the new
  `jpeg_stream` walks a piece's markers as libjpeg walks them and refuses any stream libjpeg
  could read otherwise, and a JPEG page is decoded piece by piece, each checked first
  (`tiff_pieces.read_jpeg_page`). imagecodecs is a required dependency (*Breaking*), so CI
  runs these measurements on the decoders a default install uses.
- **`window_map`: a function mapped over windows in threads, results in window order**
  (`docs/design/lazy-windows.md` §5.2 (b), with (a) as its special case; owner decision of 17
  November 2026). `map_plan(reader, windows, *, channels, workers, t, z, max_in_flight)` works
  out from the headers what the map holds at most (`MapPlan`: `max_in_flight` windows, default
  `2 × workers`, the one the consumer holds while the next is read, and the reader's cache,
  once); `map_windows(plan, fn, *, memory_budget)`
  refuses a plan over the consumer's budget before any pixel is read, then calls `fn(bounds,
  window)` in `workers` threads and yields the results in window order, so they are identical
  for any number of workers; `iter_windows(plan, *, memory_budget)` yields `(bounds, window)`
  with later windows read ahead. The first error in window order is re-raised with a note naming
  the window; an error or an early stop cancels the windows not started and leaves no thread
  and the reader open (the caller's). `summary()` records the workers (`MapSummary`); they never
  change a result. Processing-agnostic: no features, patches or providers. On the synthetic
  8192² RGB grid (256 windows of 512 px, 67-px margins, a NumPy reduction per window, cache 36
  MiB, 4-core shared machine) 1, 2 and 4 workers took 7.23/7.28, 4.05/4.15 and 3.30/3.42 s, with
  identical results (`tools/benchmark_window_map.py`).

- **Lazy windows, one layer for every consumer** (`docs/design/lazy-windows.md`): a design note
  on where lazy, windowed reading of large images lives (here, processing-agnostic), its API,
  how MorphoFeature, CellPatcher, a brick run directly and a LabConstrictor/QuPath tool use it
  (window geometry stays CellPatcher's, Spec ADR 0004 EW5), what exists and what is missing
  (among it imagecodecs, without which JPEG whole-slide images cannot be decoded; a required
  dependency since #356), and its concurrency: TIFF deflate decoding releases the GIL (the standard library's
  `zlib`, measured: 154, 254 and 282 MiB/s with 1, 2 and 4 threads), imagecodecs' and
  numcodecs' codecs are documented to release it too but OME-Zarr decoding was not measured; the
  cache is single-flight; the ways to hand parallelism to a consumer, and the rules (order,
  memory, close, no fallback).
- **Deterministic close of a window reader:** `WindowReader` and `RunWindowReader` gain
  `close()`, `closed` and the context manager; closing drops the cache of decoded pieces at once
  (`BlockCache.close`), a later window is refused with the new
  `window_reader.WindowReaderClosedError`, and a window being read meanwhile finishes, bitwise,
  keeping nothing. Every window read is unchanged.
- **Single-flight covers pieces the cache does not keep** (performance review F4): threads that
  wait for a piece being decoded now get that decode even when the piece is not kept (larger
  than the bound, or dropped at once), so requests that overlap in time never decode a piece
  twice; at v0.7.0 each waiting thread decoded such a piece again. A failed decode is still
  not shared.
- **Cached pieces are immutable** (F5): a kept piece is copied once into an immutable buffer,
  so neither it nor its storage can be made writable again (v0.7.0 only marked it read only,
  which NumPy lets an owner undo). A piece shared with waiting threads but not kept (too large,
  or dropped by a close) is frozen too. The copy is made outside the cache's lock, so other
  threads keep reading held pieces meanwhile. Every window is unchanged, bitwise.
- **A window's memory estimate is an upper bound of its peak** (review of #339, finding 1; the
  estimate was below the peak: a one-tile zlib window estimated at 262 KB peaked at 625 KB).
  `window_plan` (and a reader's) now also counts the decode's buffers, the codec's state, the
  parsed header and, through a cache, the frozen copy of a kept piece (`window_memory`); the
  cache never holds more than its bound, not even while a piece is added. Measured peaks never
  exceed it over the matrix of `tests/test_window_memory.py` (TIFF uncompressed, deflate with and
  without a predictor and LZMA; OME-Zarr 0.4 and 0.5; uncached and cached). Codecs only
  imagecodecs decodes, the plane block reader and `objects_read_plan` are not covered (#342).
  Estimates are larger: `window_plan`, a reader's `window_plan` and `RunInputs.mask_window_plan`
  (a mask window goes through the same estimate: it now also counts the parsed header, 256 KiB
  plus 2 KiB a page and 80 B a piece, and for a compressed mask the decode's buffers and the
  codec's state), so a window or a mask window very close to its memory limit may now be refused
  before any pixel is read, where v0.7.0 read it. `RunInputs.objects_read_plan` is unchanged (it
  is computed from the mask's shape and stored type, not through the window estimate; its tests
  pin the same figures). The windows and masks read are unchanged, bitwise.
- **`window_reader.cache_plan` and `RunInputs.window_cache_plan`** (review of #339, finding 2):
  the cache a grid of windows read row by row with margins needs to decode each piece once,
  from the header: `ceil((window + 2 × margin) / piece) + 1` rows of pieces across the whole
  plane, for each group of channels stored apart (`CachePlan`), for the consumer to cap with its
  own budget. On the synthetic 8192² RGB grid (512-px windows, 67-px margins) it gives 36 MiB, the
  measured threshold of one decode per tile (35 MiB: 624 decodes for 256 tiles). The design
  note's "about two rows" is corrected: a window and its margins span three rows of tiles.
  `RunInputs` gains the method (the API surface test and contract §9.1 list it).
- **`RunWindowReader.window_plan(*, t, z, bounds, channels, level=0)`:** the plan of a window of
  a run's image by channel IDs (as `WindowReader.window_plan`), its memory estimate counting the
  reader's cache, for consumers that plan memory before reading.
- **`he_tissue_mask_array(rgb, *, rule="he_tissue_v1")`: the H&E tissue mask of an array, with
  no run** (roadmap K3; owner decision of 17 November 2026; contract §15.4). It computes the
  **provisional** rule `he_tissue_v1` on one `uint8` `(Y, X, 3)` R, G, B array through the run
  route's own computation (`he_tissue_mask.rule_on_plane`, now shared by
  `RunInputs.he_tissue_mask` and the preview; no copy), so its boolean mask is bitwise equal to
  the file the run route writes for the same pixels. It returns `TissueMaskArray` (`mask`,
  `record`); the frozen `TissueMaskArrayRecord` carries the rule ID, version and status, the
  canonical rule record and its `rule_sha256`, BM15's code identities as found
  (`code_verified`), the library versions, the `fractions`, `helper` and `helper_version`, with
  `to_dict()` for a caller's provenance. It writes nothing and makes no lineage line: it is not
  a BM15 run artifact, and for MorphoBricks runs `tissue-mask` / `RunInputs.he_tissue_mask`
  (with lineage) remains the route. Refused before any computation: an input that is not a
  plain `numpy.ndarray` (`TypeError`), another pixel type or a shape other than `(Y, X, 3)`
  (`ValueError`; nothing converted, no axis guessed), an unknown rule, and a missing
  scikit-image (`ImportError` naming the `he-mask` extra). Importing the package stays inert.
  CI's `wheel-identity` job also runs its tests from a wheel.

### Fixed

- **A JPEG piece is decoded by libjpeg alone, never by LJPEG as a fallback** (#356; second
  review of #357, finding F1). When libjpeg refuses a stream ("Bogus Huffman table definition",
  "SOF type", "Unsupported JPEG data precision", "Unsupported color conversion"), tifffile
  2026.11 (`TiffPage.decode`) and, before imagecodecs 2026.11, imagecodecs' own `jpeg_decode`
  retry it with `imagecodecs.ljpeg_decode` (liblj92), which walks the markers otherwise (it reads
  a fill byte `FF FF` as a marker with a length). A crafted tile showed `check_jpeg_piece` a
  256² baseline frame while liblj92 decoded a hidden 8192² lossless frame (128 MiB of `uint16`
  from an 8.4 MB tile): peak RSS 136.8 MiB against a window plan of 8.8 MiB (15.5×), 137.4
  against 36.0 for every channel of a plane (3.8×) and 136.9 against 10.6 for blocks (12.9×), on
  Python 3.13 (tifffile 2026.11.16, imagecodecs 2026.11.11) and 3.11 (imagecodecs 2026.3.6) alike;
  the read failed only after the peak. The `decoder_unmeasured` gate checked
  `TIFF.DECOMPRESSORS[7]`, which tifffile's JPEG path does not use. Every read of a JPEG TIFF
  (windows, cached windows, every channel of a plane, blocks, a reduced preview, a whole plane)
  now decodes a piece through the new `jpeg_piece`: imagecodecs' compiled libjpeg decoder
  called directly (`jpeg_decode` from imagecodecs 2026.11, which has no fallback; `jpeg8_decode`
  before, as `jpeg_decode` was then a Python wrapper with the fallback), with tifffile's
  arguments (`JPEGTables`, the colour spaces of RGB and YCbCr pages, the piece's shape) and
  tifffile's reshape. A stream libjpeg refuses is refused (`PlaneReadError`, "libjpeg cannot
  decode it (...)"); nothing else is tried. `codec_bounds.decoder_unmeasured` refuses, before
  any pixel is read, an imagecodecs whose libjpeg decoder is a Python function. The same tile
  now peaks at 8.5 MiB (window, plan 8.8), 9.2 (plane, 36.0) and 8.8 (blocks, 10.6). Values of
  valid JPEG TIFFs are unchanged: 21 files (greyscale, RGB and YCbCr 4:2:0 and 4:2:2 with
  `JPEGTables`, baseline and progressive, tiles and strips with partial edges, JFIF and Aperio
  RGB, OpenSlide's CMU-1-Small-Region.svs and its strip pages) read byte for byte as before
  through windows, every channel of a plane, blocks and whole planes, and as `tifffile.imread`,
  on Python 3.13 and on 3.11 with imagecodecs 2026.3.6 and 2024.12.30.
  `tests/test_jpeg_no_fallback.py` writes the bypass tile (a 2048² hidden frame in a 256² tile)
  and spies on `ljpeg_decode`: at `a6bc438` every path called it.

- **A window's plan sizes the pieces of the pages its read decodes** (#356, P1, external audit
  of `6a3446b`). `window_plan` charged every compressed TIFF window the first page's (the
  keyframe's) largest encoded strip or tile, while the read decodes the asked channel, T and Z's
  own page, so a later page that compresses less was under-planned. The plan now takes the
  largest encoded piece among exactly the pieces the read decodes, from their pages' headers;
  the plan and the read name the same pages and pieces (`tiff_pieces._box_pieces`, shared by
  both). `windows.window_plan` and `WindowReader.window_plan` gain `z` and `t` (the plane
  `read_window` reads with them); with neither, the plan holds for a window of any plane, sized
  from the series' largest piece. `RunWindowReader.window_plan` and `window_map.map_plan` plan
  the plane they read (they passed no plane before). A mask window's plan (`mask_window_plan`,
  no plane) is sized from the mask's largest piece. Planes over the memory limit read in blocks
  (one layout for every plane) are sized from the series' largest piece too. A test writes a
  tiled deflate `TCYX` image with a blank t=0 and a noisy t=1: the t=1 plan is higher by
  exactly the difference of the pages' largest tiles, its fresh-process peak stays under it
  (uncached and cached), and a limit one byte below it is refused before any piece is decoded,
  uncached and through a cache. Only plans of files whose pages compress differently change.

- **An OME-Zarr window's memory estimate holds when the CPU is busy** (#354). zarr 3 reads and
  decodes chunks in worker threads shared by every read, and a worker keeps the last call it ran
  (a chunk's compressed and decoded bytes) until its next one. When the scheduler held a worker
  there, a read that had returned still held a chunk while the next decoded: with 1 MiB chunks
  (`float32` 3×1024², chunks (1, 512, 512)) the measured peak went over the estimate in 13 of 32
  runs with 4 test processes on 4 cores, up to 1.10×. Every OME-Zarr read
  (`zarr_input.read_selection`) now runs zarr's read coroutine on a private event loop in the
  calling thread with a private pool the size of zarr's, whose threads are joined before it
  returns, so no buffer of a read outlives it. Values are unchanged (same coroutine, chunks and
  codecs); the estimate and zarr's `async.concurrency` are unchanged; zarr 2 is unchanged. New
  `tests/test_zarr_window_threads.py` measures the #354 case in a fresh process, as it is and
  with every worker thread held 20 ms after each call (`tests/window_peaks_late.py`): 0 of 64
  runs over under the same load (worst 0.89×); with the old read the held case is over every
  time.

- **`he_tissue_mask_array` follow-ups from the #343 review** (#345). `record.rule_text` is now
  the rule record's canonical JSON (keys sorted, no spaces, `lineage_schema.canonical_rule_text`),
  the exact text `rule_sha256` is the digest of, so `sha256(rule_text) == rule_sha256`; it was
  the record in its own key order, called canonical, which did not hash to `rule_sha256`
  (`record.rule` is the same dict, its keys now sorted). The equality tests gain a 100 x 220
  (not square) image whose parts sit on every threshold of `he_tissue_v1`: for each pixel
  comparison the 8-bit colours nearest it on both sides (an exhaustive search of all 2^24
  colours), nucleus and red-cell pieces of 14 and 15 px, background pieces of 999 and 1000 px;
  its mask is checked against the mask its parts specify. Moving any threshold past the nearest
  8-bit colour (0.08 to 0.0803 or 0.0781, 0.05 to 0.0500001 ...) or any size or radius by one
  (1000 to 999 or 1001, 15 to 14 or 16, the opening radius 2 to 3, a dilation radius) now fails
  that test. No 8-bit colour has a maximum OD between 0.07816 and 0.08020, so 0.08 to 0.0801
  changes no mask of any 8-bit image; the rule-record test now pins every threshold and size,
  so it fails instead. An `ndarray` subclass is refused with a message suggesting
  `np.asarray(rgb)`, and a rule that is not one `str` ID (`rule=["he_tissue_v1"]`) is a
  `TypeError` naming it, in the array route and the run route (`RunInputs.he_tissue_mask`,
  `preview_he_tissue_mask`), where it was a bare unhashable-type error.
- **`RunInputs.read_plane` checks the memory of reading every channel, and decodes a page
  holding several channels once** (#344). At v0.7.0 it called `planes.read_plane` once per
  channel and stacked the results: each call checked only its own channel's estimate, while
  the channels already read and their stacked copy were held next to it (about 1.45 times the
  estimate measured for RGB; about 9.3 GiB against an estimate of 6.5 GiB extrapolated for a
  CMU-1-sized RGB plane), and an interleaved RGB or planar page was decoded once per channel.
  It now reads through `plane_channels.read_xyc_plane`: one `(C, Y, X)` array allocated once
  and filled straight from each decoded page, one decode for a page holding several channels
  (three to one for RGB), one page held at a time. Before any pixel is read it refuses
  (`PlaneMemoryError`) when the bound of that whole read, `plane_channels.xyc_plane_memory`, is
  over `memory_limit`: the result, the decoded page, tifffile's decode buffers (the encoded
  bytes twice; per decoding thread one encoded and five decoded strips or tiles and the
  codec's state), sized from the byte counts of the pages actually read (not the first
  page's: pages of one file can compress very differently), and the parsed header; for OME-Zarr the result, the chunks the plane touches
  three times and zarr's returned plane. New tests check the bound against the tracemalloc
  peak (interleaved RGB deflate tiles, poorly compressible tiles, planar strips with a
  predictor, uncompressed, LZMA, OME-Zarr) and the peak RSS (interleaved and planar, Linux),
  bitwise equality with the per-channel reads over eight layouts and OME-Zarr, the decode
  counts, a refusal with no pixel read at one byte under the bound, and a file whose blank
  first time point compresses to almost nothing while the next is noise (its bound, peak and
  refusal at the first page's bound). The largest plane
  `read_plane` accepts at a given limit changes both ways. For **compressed** pages it is
  smaller, because the bound now counts what was left out (the other channels, tifffile's
  decode buffers): about two thirds for an RGB `uint8` plane of deflate tiles. For
  **uncompressed pages stored in one run of bytes** it is larger, because such a page is read
  straight into its array (the old estimate also counted its encoded bytes, a second copy):
  per channel of `P` bytes the old check needed `7 P` for RGB and `3 P` for one channel, the
  new bound `6 P` and `2 P` plus about 2 MiB of header, so at the default 1 GiB limit the
  largest RGB `uint8` plane goes from about 146 to 170 MiB per channel and a one-channel plane
  from about 341 to 511 MiB, and planes the old check refused are now read. Everything that reads through
  `read_plane` gets the new check and the single decode at the default 1 GiB limit:
  `RunInputs.read_image` (which reads the first plane to learn the shape), every plane a
  `LazyImage` reads when indexed, and `RunInputs.he_tissue_mask` and
  `preview_he_tissue_mask`. The estimate of a single `planes.read_plane` call (histogram reads, block
  plans) is unchanged; its decode-buffer gap is #342.
- **The worker planner refuses an explicit worker count with `max_ram`** (internal guard;
  public behaviour unchanged). At v0.7.0 `run.workers.plan_workers` returned a whole number
  of workers as given even with `max_ram`, so that budget would not have been kept.
  `RunMode` and `run --max-ram` already refuse `max_ram` without `workers="auto"` (plan §12
  item 82, kept), so no run reached it; the planner now raises the same `ValueError`
  ("max_ram is used only with workers='auto'", `run.modes.MAX_RAM_ONLY_WITH_AUTO`). New
  tests also count the pixel reads of `"auto"` with `max_ram` just below, at and above one
  image's estimate: the run's per-image read and both of tifffile's routes to pixels (a
  page's `TiffPage.asarray` and a contiguous series' `FileHandle.read_array`, which
  `tifffile.imread` takes); none before a refusal, and a read with `tifffile.imread` before
  the refusal is counted (the test images are TIFFs: no OME-Zarr read is possible).

### Changed

- **`tools/benchmark_run_workers.py` follows a stated protocol** (review items F1 to F3 of
  draft PR #340; its docstring and `docs/development.md` *Benchmarks*). The configurations of
  each round run in a counterbalanced, seeded order (`--order balanced`, the default: every
  configuration once in every position per block of rounds; `shuffled`, `fixed`), recorded
  per round with the seed. An acceptance run has at least 10 rounds (fewer is refused; by
  default the smallest multiple of the configurations from 10, 12 for `1 2 4 auto`, so the
  counterbalancing blocks are complete) and `--quick` is the smoke mode (3 rounds), named in the report. Every run's peak
  RSS is the child process's own (Linux `VmHWM`, Windows `PeakWorkingSetSize`; elsewhere
  `ru_maxrss` in the platform's unit, its source named in the report as possibly including the
  parent's peak), and the dataset is written in a separate process: `ru_maxrss` on Linux had
  every run report the driver's high-water mark (421.3 MiB for 1 and 2 workers alike; their
  own peaks are about 306 and 335 MiB). Each configuration reports the distribution (min,
  median, max, every value) and the report the largest of all. Each run's output digests are printed as it finishes
  and kept in the report, and the speed-up is paired with the serial run of the same round.
  `--cpus LIST` pins the runs with `taskset -c` where it exists, and the load average is
  recorded before and after every run. `--phases` (from #340) times the calling thread's
  steps of a run.
- **Byte parity on every valid Spec fixture** (test infrastructure from #340): every valid
  fixture's tree, with all its masks, run with 1, 2, 4 and `auto` workers under the fixed
  clock gives the same bytes in every file, and the table is the normalization writer's bytes.

## v0.7.0 (17 November 2026)

A minor release (semantic versioning before 1.0, `docs/development.md`): new public API and a
new report field, so the minor version moves (0.6.1 to 0.7.0). It brings the opt-in H&E tissue
mask (Spec ADR 0005 BM15, rule `he_tissue_v1` **provisional**; extra `he-mask`), the bricks'
refusal of a stopped run (`RunStoppedError`, #322), `RunInputs.objects_read_plan` (#316), the
notebook's fast mode for *Tag channels* (#319, #320, #325, #328) and its **Images read at once**
(#317, #320), `unreadable_planes` naming every failed plane and channel with the full list in
the run report (`discovery_report.json` gains `unreadable_planes`, #325, #332, #335), the run's
single refusal for units of different image types (Spec `v29`, #332, #335) and clearer refusal
wording (#326, #329, #321, #336). Three behaviours are stricter: the lineage reader refuses a
key repeated in one JSON object and an operation of neither schema; a run of Spec `v29` reports
`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` alone; `unreadable_planes` messages are capped at 20 planes
per image (the report keeps them all).

No format change: run manifest version 5, `plane_histograms.csv` schema version 5, resolver
contract version 3, `mask_relationships.json` report version 4, `mask_representation.json`
version 1, conversion record version 4 and discovery report version 1 (the new
`unreadable_planes` field is additive) are those of v0.6.1, whose runs are read as they are.
Normalization moves to v0.7.1 (below); the Spec pin stays at `bf68d30`.

### Added

- **The opt-in H&E tissue mask** (I1; Spec ADR 0005 BM15; design
  `docs/design/he-tissue-mask.md`). `RunInputs.he_tissue_mask(fov, *, output_mask_id)` writes one
  `uint8` region mask of an image of a unit declared `rgb` (nuclei, red blood cells and empty
  space left out) with its `mask_lineage.jsonl` line; `RunInputs.preview_he_tissue_mask(fov)`
  computes it in memory. The command `tissue-mask` and the notebook card **Make an H&E tissue
  mask** (beside **Convert a mask**) call them. The rule `he_tissue_v1` is **provisional**: fixed
  numbers on normalization's `he_eosin` maps and optical density (stable API, normalization
  contract §3.6), SciPy clean-up in pixels. The position is resolved from the run; every refusal
  comes before any pixel is read. The line records the rule record and its SHA-256, the verified
  code identities of preprocessing and normalization (`RECORD` digest; commit as provenance),
  the NumPy, scikit-image and SciPy versions and the per-image RGB override record; BM15's own
  comparator makes a retry a no-op only for two reusable equal lines, and an unverified identity
  writes a mask that is never reused. New extra `he-mask` (`morphobricks-normalization[histology]`
  at v0.7.1); a core install imports none of it. PI-1..PI-4 evaluation:
  `docs/design/he-tissue-mask-eval-pi.md`.

- **The lineage reader selects the schema by `operation`** (BM12's two operations, or
  `he_tissue_mask`) and now refuses a key repeated in one JSON object and an operation of
  neither schema; every other BM12 refusal is unchanged.

- **A stopped run's refusal for the bricks** (#322). `RunInputs.open` on an output folder that
  holds no `run_manifest.json` because preprocessing stopped the run (for example Spec fixture
  `v29`, `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`) raises `RunStoppedError`, a `RunInputsError` with
  `code = "RUN_FOLDER_STOPPED"` (named after the `RUN_FOLDER_*` family proposed in Spec ADR 0007),
  before any image or mask is read. Its `issues` are the stopped run's error issues, in the
  report's order, with code, message, paths and suggested action byte-equal to
  `discovery_report.json`'s, so a brick passes them on unchanged and no longer reads the report
  (`run_inputs_stopped`, the one reader of the report for the bricks). A report that cannot be
  read, is not of the shape report version 1 writes, is of another version or records no error
  for a stopped run is `RunReportUnreadableError` (`RUN_FOLDER_REPORT_UNREADABLE`, naming the
  file): nothing is guessed. Every other refusal is unchanged: a folder with no report, a `check`
  report, a provisional report (a killed run) or a `written` one is still "holds no
  run_manifest.json", and a folder with a manifest is opened as before whatever its report says
  (a stopped run keeps the last good generation). Both errors are exported at the top level
  (contract §9.1).

- **Notebook: fast mode for *Tag channels*** (owner decisions of 16 November 2026). **Every
  imaging unit has the same channels in the same order** is ticked by default, the user's
  declared assumption. Headers are trusted: an untagged unit whose header names every channel
  with a confirmed label, exactly (NFC, the `proposal_for` rule) or as a saved alias, is tagged
  from it when the page opens, with no click. The row *Tags of every imaging unit* (the first
  unit in folder order is the first tagged unit) is tagged once and fills every unit without
  header names, rows grouped by condition / biological repeat / technical repeat; any cell of
  any unit can then be tuned (that unit is *edited*, the others *same as the first tagged
  unit*). A contradiction is refused, never prefilled: a unit with another channel count, or
  whose header names are in another order or other names, is not filled, the step stops and
  lists every such unit with the fix (**Tag this unit on its own**, or all at once); nothing is
  reordered or guessed. **Add another layout** tags several units of one other count with a row
  of their own; colour (RGB) units keep their own path; on a reopen, a new unit without header
  names is saved only by **Tag the new units like the first tagged unit**. Each unit is saved
  exactly as tagging it by hand saves it (same draft bytes; tested). The draft and the
  description record no field for the statement yet (the Spec amendment will add one).
  Unticked, the page is the strict per-unit path of PR 17b, unchanged, and the draft is the one
  the strict page holds after the same user actions, byte for byte: the units tagged from their
  headers with no click are untagged again (a header is then a proposal to confirm, as before), a
  unit the user clicked on since keeps the tags of that click (a hand tag is never taken back),
  and the aliases are those the strict page's saves leave (see *Changed*: the strict page's
  draft). Ticking again trusts only the aliases saved when the page opened and still saved
  (`channel_matrix`, `notebook_channels_matrix`).
- **`RunInputs.objects_read_plan(selection, mask_id)`** (#316): the memory of one
  `read_objects` plane, from the mask's header only, as an `ObjectsReadPlan` (also
  `morphobricks_preprocessing.ObjectsReadPlan`). `read_objects` returns `int32` whatever the
  stored type, while `mask_window_plan` and a header-based size count the stored type, so a
  `uint8` object set was estimated at a quarter of its result. `memory_estimate` is the read's
  peak: the stored plane it holds (`stored_bytes`), the `int32` result (`result_bytes`, 4 bytes
  per pixel: 4 times the stored size of a `uint8` mask) and, for a `binary` mask converted by
  `connected_components`, `masks.binary.labelling_bytes` (`conversion_bytes`): an upper bound, for
  every plane of that shape and type, of what `label_binary` allocates beside its input and
  result (the larger of its value check and its labelling: the foreground, SciPy's label table
  for at most one provisional label per 2 × 2 block, its line buffers). A `uint8` `instances`
  mask is therefore estimated at 5 times its stored size, an `int32` one at 8 bytes per pixel
  (owner decision on #317: the estimate is the real peak, beyond the issue's "4 times"). It
  counts the decoded plane: a compressed file's encoded pieces, held while they are decoded (up
  to the plane's compressed size: small for a label mask, up to `stored_bytes` for one that does
  not compress), are not counted. The
  selection and the mask are refused as
  `read_objects` refuses them. The region-read estimate (`mask_window_plan`) is unchanged, and
  no output changes.
- **Notebook: images read at once.** Step 3's Settings card offers the worker threads of
  `RunMode` (#107), which the notebook did not expose (its runs were serial): **Images read at
  once**, **Auto by default** (owner decision of 16 November 2026), or 1, 2, 4 or 8, with a
  **Memory cap (GiB)** shown and passed (`max_ram`) with Auto only (0: no cap). `"auto"`
  alone bounds the workers by the CPUs only, so the cap starts at half of the memory available
  when the notebook starts (`run.workers.available_memory`, standard library only: Linux
  `MemAvailable` lowered to the remaining limit of the process's control group, read from
  `/proc/self/cgroup`, and of every group above it (a batch job's or a systemd slice's limit
  counts without a cgroup namespace), Windows
  `GlobalMemoryStatusEx`, elsewhere the physical memory), rounded down to 0.1 GiB, and a line
  says the figure. When it cannot be read, or half of it is below 0.5 GiB, the notebook starts
  with 1. The command line's `--workers` stays 1. A help line says the outputs are
  byte-identical whatever the number and the speed-up is modest (the histogram work holds the
  GIL). The run's result shows `RunResult.workers` (the thread pool the images were read
  with). The notebook file and its call are unchanged.
- **Notebook: one image at a time when the default cap cannot hold the largest image** (D4b).
  On a low-memory computer the default cap can be below one image's estimate, and Auto then
  stopped the run with `image_over_max_ram` where one image at a time completes. Once the axis
  roles are confirmed, while the user has changed neither **Images read at once** nor the cap,
  the notebook starts at 1 when the default cap is below what the largest analysed image needs
  (`run.workers.max_ram_needed`: its header estimate plus the 256 MiB the run keeps, exactly
  `plan_workers`' refusal) and says so beside the choice: "Images read at once: 1, because the
  default memory cap (X GiB) is smaller than the largest image (Y GiB); outputs are identical
  for any number." Values the user set are kept, and so is their refusal. Where the figure is
  the physical memory (macOS, `run.workers.memory_is_physical`), the cap's line says "physical
  memory" instead of "available". The outputs do not depend on the number of workers.

### Changed

- **Normalization pinned at v0.7.1** (`fcfaeac`; core dependency and the `he-mask` extra).
  v0.7.1 writes a signed zero as `0.0` in every written float (normalization #105, #110), does
  the per-bin work of integer planes in NumPy int64 with the same bytes, and documents
  `check_white`, `optical_density` and `rgb_yxc` as stable API. No preprocessing golden changes:
  the histogram goldens (`tests/data/golden_*.csv`, compared as text) and the Spec record and
  design goldens pass unchanged, and none of them holds a `-0.0`. The modules `he_tissue_v1`
  uses are byte-identical to v0.7.0's, so the rule's output and the PI-1..PI-4 evaluation are
  unchanged; the recorded normalization code identity changes with the version.

- **CI job `wheel-identity`**: installs the package with the `he-mask` extra from a wheel (not
  editable) and runs the code-identity, tissue-mask and lineage-reader tests there, so BM15's
  verified code identity is checked for the installed preprocessing and normalization; any
  skipped test fails the job. New test: the installed preprocessing is identified for real.

- **`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` is the run's only refusal** (#321; owner decision of 17
  November 2026). A run whose published description declares units of different image types
  (Spec fixture `v29`) now stops on that refusal before any header check. It is decided from the
  description once preflight has read every header and bound it to its image's fingerprint
  (`bind_headers=True`), so headers are read, but before any header check and before any pixel
  is read (#334: Spec PR #49's "before any image is read" for P04(b) holds for pixels only). It
  is then the run's only issue, error or warning (#334): nothing else the run finds once it
  holds the output folder is reported beside it. Not the header checks' errors (an
  `inconsistent_mapping` of the axis review, `axes_not_confirmed`, a unit's own `mixed_dtypes`),
  nor the advice "listed first" that #245 gave them, and also none of what preflight finds:
  discovery (an unreadable image, `unreadable_tiff`), the masks (a masks folder that does not
  exist, `masks_folder_not_found`, and every other mask issue), the exclusions (an `--exclude`
  of a path that does not exist, the warning `excluded_path_not_found`), the record of
  named-axis copies (conversion) and the lab-tool links' repeat codes. They are reported once
  the description declares one image type. What stops a run before it holds the output folder
  (no published description, an output folder inside the experiment or the masks, a locked
  output folder) still stops it first. The run still stops and writes only its report
  (`tests/test_heterogeneous_refusal_first.py` pins the one issue with an unreadable `.tif`, a
  missing masks folder and a missing excluded path); a description of one image type is checked
  as before. The notebook's *Check and save* screen is unchanged.

- **The coverage warning and `A_SCOPE_INCOMPLETE` name what they count** (#321, point 1). Both
  said "acquisitions", meaning imaging units in the run's warning `partial_channel_coverage`
  ("PHASE in 1 of 2 acquisitions") and images in the bricks' refusal `A_SCOPE_INCOMPLETE`
  ("present in 3 of 6 acquisitions"). The warning now says imaging units (`rep1: PHASE in 1 of
  2 imaging units`, "only some of their imaging units", "the imaging units that have it") and
  the refusal images (`The channel 'PHASE' is present in 2 of 4 images; the images without
  it: ...`, also for a mask). Message text only: the codes, the counts, `paths`, the manifest's
  `channel_coverage` and the refusal's `files` are unchanged. The Spec's experiment-v1 §8 still
  words the refusal "present in k of n acquisitions".

- **`unreadable_planes` names at most 20 failed planes per image** (owner decision of 17
  November 2026; Spec ADR 0003 HV3, #325). The message names each image's first 20 failed
  planes in the same order as before (images sorted, planes in reading order), then `and N more
  in <image>` for that image, and says that the run report lists every failed plane; each image
  is capped on its own. The run report keeps the whole list: `discovery_report.json` gains
  `unreadable_planes` (image: every failed plane), and `discovery_report.txt` lists them, the
  same bytes for any number of workers. The notebook's report view shows that list too (#334):
  a part *Unreadable planes* before *Checks* says how many failed planes in how many images,
  then one closed fold per image, in the report's order, with every failed plane. The whole
  table still fails; the code, `paths`, what is staged and published are unchanged.

- **Notebook: *Tag channels* fast mode keeps the strict page's draft** (the shadow model the
  review of #325 recommended). Unticking now restores the strict page by construction, no
  longer by the tracked differences of five earlier fixes: `given`, `before`, `units` and
  `added` are gone, with `channel_matrix.untrusted`, `with_aliases` and `without_aliases`. The
  notebook keeps the strict page's draft (`strict_draft.StrictShadow`) while it differs from
  the draft. A save with no click (the trusted headers) goes to the draft only. Every user save
  applies the same change to both, settled as that save settles it (the "same way?" asked
  again): a click or the row of tags (`channel_answers.tagged`, which sets the units' whole
  tags, so a unit tagged with no click becomes the user's on the strict page's draft too), the
  label list, an image type, *Use for all folders*, the RGB header override, and any other
  answer as the same edit, field by field (`strict_draft.patched`). Unticking saves the strict
  page's draft back; a new check of the folders carries it over with the saved draft. Two gaps
  of the old model are closed (their regression tests fail on `b2bbd08`): *Use for all folders*
  that changes no unit (every folder already has that type) still resyncs the strict page's
  aliases, and units tagged with no click before a new check are untagged by an untick after
  it. A click on the row of tags that tags no cell (every follower refused, untagged as
  before) now saves nothing instead of resyncing the aliases, since the strict page has no such
  click. The strict page's draft lives for the session: a reopened notebook starts from the
  saved draft, as before. A property test (`tests/test_notebook_tag_shadow.py`) runs 250 seeded
  random sequences of 14 actions (tick, untick, cell clicks, label list saves, a label added or
  removed, image types, *Use for all folders*, re-checks, reopens with stale aliases, the row
  of tags) and checks the draft byte-equal to the strict page's at every untick. The page and
  the user guide are unchanged.

- **`R_UNIT_NOT_HOMOGENEOUS` names the C index and the image** (#326, Spec conformance P01). A
  header name that differs inside one acquisition is reported "at C0: header name 'ACTIN', the
  unit has 'DAPI'", not without its C index, and every physical `R_*` message about one image
  (`R_UNIT_NOT_HOMOGENEOUS`, `R_CHANNEL_COUNT_MISMATCH`, `R_HEADER_CONTRADICTION`,
  `R_IMAGE_TYPE_CONTRADICTS_HEADER`, `R_RGB_OVERRIDE_NOT_THREE_SAMPLES`) now also names that
  image by its relative path after the acquisition. The codes, the `paths` and the order of the
  issues do not change.
- **One wording for C indexes in physical refusals** (#329). `R_HEADER_CONTRADICTION` names
  the channel position as the Spec does, C*i* from 0, like `R_UNIT_NOT_HOMOGENEOUS` since #326:
  "header name 'Hoechst' at C0 (the image's header names: ...)", not "at channel position 0".
  Only the message text changes: the codes, the `paths`, the C index of the issue and the order
  of the issues do not.
- **`unreadable_planes` names the plane and the channel** (Spec ADR 0003 HV3). A channel that
  cannot be measured still fails the whole `plane_histograms.csv`, as before; the error, and so
  the run report, now names every failed plane, `<image>, plane t=1, c=1 (channel GFP):
  <cause>` (T, Z and C index, the channel ID from the description, the cause with the image's
  relative path), not only the image. The image's other planes are measured still so that each
  failed one is named. An image that cannot be read plane by plane, or hashed, is named with
  its cause. The page cache of the TIFF reader keeps no page after a failed decode. Nothing
  else changes: the codes, `paths`, what is staged and published, and the outputs of any
  number of workers.

### Corrections to the v0.6.1 notes

- **The volatile-field rule is about run outputs.** The v0.6.1 notes say `written_at` is "the
  only field of any output excluded from byte identity". It is the only such field of a
  **run's** outputs (contract §9, which already says two runs): the conversion record
  `.morphobricks-conversion.json` that `convert` writes has its own `written_at` and records
  the copies' fingerprints with their `mtime_ns`, so two conversions of the same originals
  differ there. Nothing changed in the code; AGENTS.md and the user guide now say "a run's
  outputs".
- **H1: when the RGB header override box is enabled.** The v0.6.1 notes say the box is
  "enabled once those folders are answered colour (RGB)". It is enabled once **at least one of
  them** is (`RgbOverrideOffer.refresh`: disabled only while none is), and a tick records the key
  for each of them answered colour. The user guide said the same and is corrected.

### Corrections to the v0.6.0 notes

- **`image_over_max_ram` stops the run before any pixel is read** (#336). The v0.6.0 notes say
  an image over the `max_ram` budget "stops the run before any image is read". The headers are
  read before the refusal (the estimate comes from them); no pixel is. Nothing changed in the
  code; the `run.workers` docstring, the notebook's help, the `--max-ram` help, the user guide
  and the contract's Workers row now say "before any pixel is read".

### Corrections to the contract

- **`different_channel_counts` is found before any pixel is read.** The contract's Channel
  counts row said "found before any image is read". It is found from the headers (the folder
  check, and the axis review with the confirmed roles), which are read; no pixel is. Nothing
  changed in the code; the row now says "found from the headers before any pixel is read".

## v0.6.1 (16 November 2026)

A patch release: the fixes of an external audit of v0.6.0 (#314) and the notebook's RGB header
override checkbox (#313). No format change: run manifest version 5, `plane_histograms.csv`
schema version 5, resolver contract version 3, `mask_relationships.json` report version 4,
`mask_representation.json` version 1 (with `"value_rule": "BM11"`) and conversion record version
4 are those of v0.6.0, whose runs are read as they are. Normalization stays at v0.7.0 and the
Spec at `bf68d30`.

**The volatile-field rule** (owner decision of 16 November 2026): `written_at` stays in
`run_manifest.json` and is the only field of any output excluded from byte identity. Two runs of
the same inputs and settings, with any number of workers, write the same bytes in every file
except that time (and the manifest SHA-256 the report names, which follows from it); a rerun that
changes nothing still keeps the earlier `written_at` (contract §9, user guide).

**Run the mask step again** if a mask file may have been replaced while a v0.6.0 mask step ran
(P1 below): a status recorded by v0.6.1 can no longer certify a file the step did not read.

### Batch P1 (#313)

- **Tests (G2):** the `v05` channel case of gate G3 (Spec ADR 0001 GS2): a PHASE request finds `rep1` partial and no repeat unavailable, recorded in `channel_coverage`, refused as `A_SCOPE_INCOMPLETE`, fitted only with `partial_channels = "planes_with_channel"`.
- **Notebook (H1):** the Channels step's Image type card offers the RGB header override (Spec RH1) for folders whose images have three interleaved samples under a header that does not say colour: one checkbox, never pre-ticked, enabled once those folders are answered colour (RGB), recording `rgb_header_override = true` exactly as a hand-written file does (`channel_answers.with_override`, `UnitLayout.three_samples`). When only some of those colour folders have the key, the box stays unticked and the card names them (review of #313).

### Audit of v0.6.0 (#314)

- **Fixed (P1):** the mask step recorded each checked file in `mask_representation.json` with a second fingerprint taken after it had verified the file against the one bound to its checked header, so a file replaced in between was recorded as checked (by BM11, for a `binary` mask) with the replacement's fingerprint, and once a run recorded the replacement the resolver read it as `checked`. The record is now exactly the fingerprint verified (`mask_representation._verified`), which is the one `binary_refusals` read the values between; a replacement is `not yet checked` (`A_MASK_UNCHECKED`) until the mask step reads it. A mask inventory found without bound headers is refused (`ValueError`) rather than recorded.
- **Docs and tests (P2): `written_at` is the only field excluded from byte identity** (owner decision of 16 November 2026). It stays in `run_manifest.json`; two runs of the same inputs and settings write the same bytes in every file except that time (and the manifest SHA-256 the report names, which follows from it), whatever their number of workers (contract §9 `written_at` and "Workers", user guide). The worker parity tests compared the parsed manifest with `written_at` deleted; they now compare the raw bytes of every file the run leaves, the reports and the manifest included, under a fixed clock, for workers 1, 2, 4 and `auto` on the Spec fixtures `v05` (units with different channels) and `v09` (masks) as well as the TYX tree, and a moved clock changes the manifest in `written_at` only.
- **Docs (F1):** the publication of a conversion helper's output and its `mask_lineage.jsonl` line (`mask_lineage.publish_output`) is described as reader-consistent with rollback, not atomic, in its docstrings, contract §15.2 and AGENTS.md: three steps, a failure raised in any of them leaves nothing published, and a process that dies between the lineage replacement and the rename leaves a pending line that readers ignore and the next publication removes (v0.6.0's notes said "published with the file as a pair"). Behaviour unchanged; the crash and pending-line tests are kept.
- **Docs and tests (F2):** `RunResult.workers` is documented as what it is, the size of the thread pool the images were read with, `min(workers planned, images to read)`: the most images read at once and the most distinct threads that read them, not a count of the threads used (a pool starts a thread only when no idle one is waiting); 1 when the images were read in the calling thread or none was read (`RunResult`, `run.resume`, `run.steps`, contract §9 "Workers"; it said "the number of worker threads that read images"). A test checks the pool is made with that size and, with reads held together in groups of that size, that exactly that many threads read and at most that many at once. No behaviour change.

## v0.6.0 (16 November 2026)

MorphoBricks-Spec ADR 0005 steps 2 and 2b ("one policy for binary masks"), the owner's "one
release per ADR 0005 step": resolver contract version 3 and `RunInputs.read_objects` (#307), the
mask conversion helpers (#308), the refusal of a `binary` check recorded before BM11 (#311), the
window-read speed-ups merged since v0.5.6 (#305, #306) and images read in parallel by worker
threads (#309). It is **breaking**, so the minor version moves (0.5.6 to 0.6.0, semantic
versioning before 1.0, `docs/development.md`): a `binary` mask is strict at the mask step, a
`binary` check recorded by an older mask step is refused until the mask step runs again, the
resolver contract is version 3 (consumers that accept exactly version 2 refuse it), and the
bricks read an `objects` use with `read_objects` instead of labelling it themselves. Run manifest
version 5, `plane_histograms.csv` schema version 5, `mask_relationships.json` report version 4
and conversion record version 4 are those of v0.5.6: the table and the manifest of a valid run
are unchanged, and a v0.5.6 run is read as it is, except that a run with a `binary` mask must
have the mask step run again (#311). Normalization is pinned at v0.7.0 and the Spec at
`bf68d30`.

### Breaking: one policy for binary masks (Spec ADR 0005, step 2; #307)

Step 2 of MorphoBricks-Spec [ADR 0005](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/main/docs/adr/0005-binary-masks.md)
("one policy for binary masks", accepted 15 November 2026, Spec merge `bf68d30`; ADR 0002
"Resolver contract version 3"; experiment-v1 §4.5, §4.5b and §8 as amended there). The
conversion helpers of step 2b (`binary_to_instances`, `classes_to_binary`) are under Added.
Every output of a valid input is unchanged: the run's table and manifest, a checked mask's
status, `mask_relationships.json` (the piece counter's structure is the same 3 × 3 ones) and
every resolver selection of a request that names each mask once.

- **Resolver contract version 3** (`RESOLVER_VERSION = 3`). `Provenance.mask_conversions`: one
  `MaskConversion(mask_id, conversion, connectivity, labeller)` per mask ID whose selection has
  a conversion, in request order; `as_record()` gives the record
  `{"mask_id", "conversion", "connectivity", "labeller"}` that every consumer copies as is
  (`connected_components`: `8` and `morphobricks_preprocessing.RunInputs.read_objects`;
  `parent_labels_as_area`: both null). A refused request records none. A `MaskRequest` is
  identified by `(mask_id, role)`: a mask ID may appear in several entries (one per use);
  entries of one `(mask_id, role)` collapse into one `MaskSelection`; the same mask ID as
  `objects` with two different conversions is a `ValueError` (`'TumorRegion' is requested as
  objects with two different conversions ('connected_components' and None); one run converts a
  mask at most one way`). Coverage, `A_SCOPE_INCOMPLETE` and `A_MASK_UNCHECKED` are computed
  once per mask ID. A `binary_mask_policy` on a position with more than one Z plane is
  `A_VOLUME_NOT_SUPPORTED` (`volume_refusals`, replacing `volume_refusal`), with or without
  `volume_support`. The mask-use rules and `MaskConversion` live in the new pure module
  `mask_requests` (re-exported by `run_inputs_request` and the package).
- **`RunInputs.read_objects(selection, mask_id, t, z)`**: the one helper that reads an
  `objects` use, applying its recorded conversion; whole planes, `int32`. An `instances` mask
  gives its stored labels (checked, never relabelled); a converted `binary` mask its
  8-connected components through **`masks.binary.label_binary`** (also
  `morphobricks_preprocessing.label_binary`; `CONNECTIVITY = 8`, `STRUCTURE`), numbered 1 to n
  in row-major order of first pixels, which checks the plane itself first (the read guard) and
  refuses more components than the int32 limit rather than wrapping.
- **`mask_rules`**: the one constructor of each shared refusal: `refuse_not_instances`
  (`A_MASK_NOT_INSTANCES`; the resolver's two messages are unchanged) and `refuse_binary_values`
  (`R_MASK_CONTRADICTS_REPRESENTATION`), called only by the shared validator
  `check_binary_values` (the dtype first, then {0, v}). New
  `MaskContradictsRepresentationError` (a `ValueError` with `code`). **`masks.check_object_set`**
  (also `check_object_set`) refuses an in-memory object set that is not a plain integer
  `numpy.ndarray` with the shared `A_MASK_NOT_INSTANCES` message.
- **Strict binary at the mask step (BM11).** Every file of a mask declared `binary` must be
  integers or booleans (never floats, even with whole values) holding, over **all its planes
  together**, values in {0, v} for one v > 0; all-zero and all-foreground files are accepted. A
  refused file is `R_MASK_CONTRADICTS_REPRESENTATION` with the constructor's message and no
  action (it replaces "holds {n} different values. A binary mask has at most two"), stays `not
  yet checked` and is left out of the scan and `mask_relationships.json`; the step goes on with
  the other masks. A negative value in a `binary` file was an error that stopped the whole step
  (the label check); a float `binary` file was the header error `mask_pixel_type`, which the
  mask step no longer raises for a file declared `binary` (`check` and `run` still do).
- `mask_pairs.PIECE_STRUCTURE` is `masks.binary.STRUCTURE`, imported, not restated; the piece
  counter uses it. `masks.read.read_mask_plane` reads a mask plane as stored, without the label
  check (`read_mask` is that read plus `check_labels`).

### Breaking: a `binary` check recorded before BM11 is refused until the mask step runs again (#311)

**Run the mask step again on every run with a `binary` mask.** Owner decision of 16 November 2026 (Spec ADR 0005 BM11 is applied by the mask step only; Spec
ADR 0002 AR10: an old form is refused with its fix named, never read leniently). A `binary` mask
file checked by the mask step of v0.5.6 or earlier, whose rule was "at most two distinct values
over the file", kept its `checked` status, so a file holding {3} at one time point and {7} at
another (which `label_binary`, one plane at a time, also passes) was read as checked.

- The mask step writes `"value_rule": "BM11"` in the record of every mask declared `binary` in
  `mask_representation.json` (between `representation` and `files`;
  `mask_representation.VALUE_RULE`, `BINARY_VALUE_RULE`). This is the only change to any
  output: the status file keeps `version` `"1"`; `instances` and `parent_labels` records, the
  status file of a run without `binary` masks, `plane_histograms.csv`, `experiment_design.csv`,
  `run_manifest.json`, `mask_relationships.json` and the discovery report are byte-identical.
- A `binary` record without that rule (or naming another) counts as checked for none of its
  files (`mask_representation.predates_value_rule`, applied in `file_status`): the resolver,
  `read_mask`, `read_mask_window`, `read_objects` and the conversion helpers refuse it with the
  existing code `A_MASK_UNCHECKED`, before any read, with a message that names the cause and the
  fix (`... its check for k of n files was recorded by a masks step older than the binary value
  rule (Spec ADR 0005 BM11: one positive value over all the planes of a file), so it is not
  checked. Run the masks step again on this output folder (A_MASK_UNCHECKED).`, built only by
  `mask_rules.stale_check_message`); `mask_check_status` and the manifest's mask status
  say `not yet checked`. Running the mask step again applies BM11 (refusing such a file with
  `R_MASK_CONTRADICTS_REPRESENTATION`) and writes the rule. A status file written by an
  unreleased build after v0.5.6 that predates #311 is refused the same way.

### Added

#### The mask conversion helpers (Spec ADR 0005, step 2b; #308)

Step 2b of MorphoBricks-Spec [ADR 0005](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/main/docs/adr/0005-binary-masks.md)
(BM12, Spec `bf68d30`): masks are converted only on purpose, into **new** mask files the user
then declares, checks and reads like any mask. Nothing else changes for a run that does not
call them.

- `RunInputs.binary_to_instances(fov, mask_id, *, output_mask_id)` writes one `int32`
  `instances` mask: each plane of a `binary` mask labelled by `label_binary` (8-connected, equal
  to `read_objects` plane for plane). `RunInputs.classes_to_binary(fov, mask_id, *,
  output_prefix)` writes one `uint8` `binary` mask `<prefix>_class<value>` per class value of a
  2-D class image declared `parent_labels` or `instances` (class 0 none; "no class present" for
  an all-zero image). Module `mask_conversion` (with `check_class_image(pixels, *, mask_id,
  path)`, `MaskConversionResult`, `ConvertedMask`, both re-exported) and `mask_lineage`.
- Refused before any pixel is read and anything written, with fixed messages: an undeclared
  mask ID (naming the declared ones), a label image inside an OME-Zarr, a representation the
  helper does not convert, a file `not yet checked` or changed since its check
  (`A_MASK_UNCHECKED`, the resolver's message), a binary file with several Z planes, a class
  image that is not one 2-D integer plane of classes 0 to 2,147,483,647; an output mask ID that
  breaks the mask ID rules, is declared, differs only in case from a declared mask ID or source
  type (`E_ID_CASE_COLLISION`: it could never be declared), or names a mask type holding files the
  conversion did not write, and an existing output file, unless it is the same conversion already published
  (same source in every key, output, operation and helper version, file unchanged): a no-op.
- Outputs go to `<output mask ID>/<image folders>/<position ID>.tif` in the run's masks folder,
  whatever the source's layout. Each has one line of `mask_lineage.jsonl` in its type folder
  (keys `source`, `output`, `operation`, `connectivity`, `class_value`, `helper`,
  `helper_version`; `root: "masks"`, paths relative to the masks folder; `content_sha256` of a
  canonical header and the pixel bytes), published with the file as a pair: temporary file,
  lineage replaced, rename, rollback on failure; a line whose file is missing is pending and
  ignored. Mask discovery skips `mask_lineage.jsonl` and the temporary files.
  `_io.write_text_atomic` gains `sync=`.
- `RunInputs.open` does not count an output of these helpers as an unrecorded mask while the run
  has not recorded its mask type (its published lineage line names it; no description of the
  run can declare it), so a retry opens the run again; every other new mask still refuses it.
- Command line: `convert-mask --output FOLDER --mask ID (--to-instances NEW_ID | --to-classes
  PREFIX) [--image PATH]` converts every image with a file of the mask and prints the outputs
  and the next steps (declare them, run preprocessing and the masks step again).
- Notebook: the optional card **Convert a mask** under **Describe the masks** (Masks and Run
  steps) offers the declared masks each helper converts, takes the new mask ID or prefix, and
  converts every image with one click, showing the files and the next steps.

#### Images read in parallel, one per worker thread (#309)

- **Images read in parallel, one per worker thread** (#107, opt-in): `run_experiment(...,
  mode=RunMode(workers=4))`, or `RunMode(workers="auto", max_ram=8 * 2**30)`; CLI
  `run --workers N|auto` and `--max-ram SIZE` (with `auto` only). Each worker reads one whole
  image (every plane and channel) through the existing reader and checks its fingerprint (and,
  with content verification, its SHA-256) after the read; the calling thread alone resumes,
  stages each image's rows as soon as its worker returns, aggregates in the sorted order of the
  images, checks, publishes and calls `progress`. `workers=1` (the default) is the serial run
  as before. `"auto"` reads at most as many images at once as the CPUs this process may use
  and, with `max_ram`, as `(max_ram - 256 MiB) // largest` allows, `largest` being the largest
  image's working-memory estimate from its header (`plane_layout`: one plane, or one block when
  the memory limit has it read in blocks, plus its rows; never its size on disk); an image over
  that budget stops the run before any image is read (`image_over_max_ram`). The outputs are
  byte for byte those of the serial run with any value (tested with 1, 2, 8 and `auto`, TIFF
  and OME-Zarr, whole and in blocks, workers finishing out of order); the failure rules are the
  serial ones (an unreadable image is `unreadable_planes`, an image changed while it is read is
  never staged, an unexpected exception in a worker is raised by `run_experiment` after the
  images not yet started are cancelled, with a note naming the image (also without workers),
  and the images already staged are resumed by the next run). The number of workers is in no row key, staging key, manifest or table; it is
  `RunResult.workers` (the threads that read images: at most the images read, 1 when none
  was read or the run was refused for `max_ram`), and the CLI summary says "Read with N
  workers". It is a `RunMode`
  field, not a `run_experiment` parameter, as `lab_links` (the code rules allow no new
  parameter there). `tools/benchmark_run_workers.py` times a whole run serially and with
  workers on a fixed synthetic dataset and refuses to report unless every output digest is
  the serial one (#106).

#### A decoded-block cache for window grids (#306)

- **A decoded-block cache for window grids** (#304, opt-in): `RunInputs.window_reader(fov, *,
  cache_bytes, memory_limit=...)` opens a `RunWindowReader` whose `read_window(*, t, z, bounds,
  channels, level=0)` gives bitwise the windows of `RunInputs.read_window` while keeping the
  decoded compressed TIFF strips or tiles and OME-Zarr chunks in a bounded least-recently-used
  cache (`block_cache.BlockCache`) shared by every window it reads, safe under threads, so that
  neighbouring windows no longer decode the tiles under their margins again
  (`window_reader.WindowReader` for a file outside a run). The cache holds at most
  `cache_bytes`, counts in each window's memory estimate, is keyed by the image's path, its
  recorded fingerprint, the level and the page and piece or chunk, and an image changed since the
  reader was opened, or during a read, is refused (`WindowSourceChangedError`) and the cache
  emptied. `read_window` and every other read are unchanged and keep no cache.
  `tools/benchmark_window_reads.py` measures decodes and wall time of a grid of windows on a
  synthetic tiled RGB TIFF.

### Changed

- **One decode per stored piece for all the channels of a window** (#294, item "one decode per
  segment for all samples"; seen on CMU-1 in #304): `read_window` (and so
  `RunInputs.read_window`) reads channels that share stored pieces together. A TIFF strip or
  tile with interleaved samples (contiguous RGB) is decoded once per window, not once per
  sample, and an OME-Zarr chunk longer than 1 along C once for every channel in it. Channels
  stored apart (a page per channel, planar samples) are still read each from its own pieces.
  Every window is bitwise unchanged. The pieces are written straight into the result, so the
  TIFF memory estimate no longer counts a separate copy of one channel; the OME-Zarr estimate
  counts zarr's copy of every channel read together. `WindowPlan.reads` gives the pieces read
  in all. The TIFF block reader moved from `planes` to `tiff_pieces`, and `PlaneReadError`
  and `PlaneMemoryError` to `plane_errors` (still exported by `planes` and the package).
- Spec re-pinned to `bf68d30` (ADR 0005 merged; only `docs/experiment-v1.md` changed among the
  vendored files): notebook drafts saved under `b635b7d` are not carried over.
- **Normalization pinned at v0.7.0** (`@v0.7.0`, tag on `c6a9f9d`; was `@v0.6.1`, `b8aa65b`):
  the release of ADR 0005 step 1 (`regions.check_region`, `RegionEstimate`,
  `contracts.refuse_resolver_version`). Preprocessing calls none of it; the pin moves so that the
  consumers, which pin both preprocessing and normalization v0.7.0, resolve one normalization.
  The histogram, table, pooling and normalization code preprocessing uses is unchanged in
  v0.7.0, so every output is unchanged.

### Fixed

- **A negative value in one `binary` mask file no longer stops the whole mask step** (part of
  #307, BM11). It was the label check's error, which stopped the step for every mask; it is now
  `R_MASK_CONTRADICTS_REPRESENTATION` for that file only, which stays `not yet checked`, and the
  step goes on with the other masks. A float `binary` file is refused the same way, instead of
  the mask step's header error `mask_pixel_type`.

### Migration from v0.5.6

**Users.** Open the v0.6.0 notebook (or install `@v0.6.0`) and use the same output folder: the
run, its experiment description and its histograms are reused (manifest version 5). Notebook
answers not yet saved under the earlier Spec pin (`b635b7d`) are not carried over: answer those
steps again. **Run the mask step again** (*Describe the masks*, or `masks` on the command line)
on every run with a mask declared `binary`: the stricter rule is applied only by the mask step,
so a file checked by v0.5.6 is `not yet checked` until then and every analysis that reads it is
refused with `A_MASK_UNCHECKED` (#311). A `binary` file that holds two
positive values (`{3, 7}`, or planes `{0, 3}` and `{0, 7}`) or floats is then refused with
`R_MASK_CONTRADICTS_REPRESENTATION`: redeclare the mask `instances` (objects) or `parent_labels`
(grouped labels), or save the file as integers with only 0 and one other value, and run the
mask step again. To turn a binary mask into an objects mask, or a class image into one binary
mask per class, use **Convert a mask** (`convert-mask`), then declare the new mask, run and
describe the masks again. A Z-stack whose binary mask was used as objects is refused
(`A_VOLUME_NOT_SUPPORTED`): there is no Z-stack conversion.

**Python callers of preprocessing** (every brick that calls `RunInputs.resolve_request`):

| Before | Now |
|---|---|
| `RESOLVER_VERSION == 2`; `Provenance` without a record | `3`; consumers accept exactly `{3}` (`SUPPORTED_RESOLVER_VERSIONS`, never `>= 3`), checked with normalization's `contracts.refuse_resolver_version`, and copy `[c.as_record() for c in provenance.mask_conversions]` under `mask_conversions` in their run record, unchanged |
| A mask ID twice in a request: `ValueError("a mask ID is requested twice")` | Accepted: send one `MaskRequest` per use and do not merge them; read `FovSelection.masks` by `(mask_id, role)`. Only two conversions of one mask's `objects` use are a `ValueError` |
| Each route labelled a converted mask with CellPatcher's labeller | Read it with `RunInputs.read_objects(selection, mask_id, t, z)`; connectivity 8, fixed |
| A conversion on a Z-stack was selected per plane | `A_VOLUME_NOT_SUPPORTED`; there is no Z-stack conversion |
| `volume_refusal(request)` | `volume_refusals(request, z_counts)` |
| A `binary` file with {3, 7}, or planes {0, 3} and {0, 7}, passed the mask step | Refused (`R_MASK_CONTRADICTS_REPRESENTATION`, new message): redeclare the mask `instances` or `parent_labels`, or fix the file, and run the mask step again |
| A float `binary` file was `mask_pixel_type` at the mask step; a negative one stopped the step | `R_MASK_CONTRADICTS_REPRESENTATION` for that file only (save it as integers); `check` and `run` still refuse float masks with `mask_pixel_type` |
| A `binary` file checked by the v0.5.6 mask step stayed `checked` | `not yet checked` until the mask step runs again: the resolver, `read_mask`, `read_mask_window`, `read_objects` and the conversion helpers refuse it with `A_MASK_UNCHECKED` (message from `mask_rules.stale_check_message`); the step then writes `"value_rule": "BM11"` in each `binary` record of `mask_representation.json` (#311) |
| `description_run_text.representation_issue`, `mask_representation.MAX_BINARY_VALUES` | Removed (`mask_rules.check_binary_values`; `mask_representation.binary_refusals`) |

**Bricks** (Spec ADR 0005, "Breaking changes and migration notes" and "Implementation order",
steps 3 to 8; each brick is unaffected until its preprocessing pin moves to v0.6.0, and each
then pins `morphobricks-preprocessing @ v0.6.0` and `morphobricks-normalization @ v0.7.0`). Every
brick that calls `resolve_request` holds `SUPPORTED_RESOLVER_VERSIONS = frozenset({3})`, checks
`resolved.provenance.resolver_version` right after `resolve_request` returns and before any
pixel read, output, record or cache lookup, refuses any other version with normalization's
`contracts.refuse_resolver_version(found, supported)` (code and message verbatim; never
`>= 3`), and copies `[c.as_record() for c in provenance.mask_conversions]` unchanged under
`mask_conversions` in its run record. Every brick that takes a region calls normalization's
`regions.check_region`, and every brick that refuses a boolean object set uses the shared
`A_MASK_NOT_INSTANCES` message (`mask_rules.refuse_not_instances`, through
`masks.check_object_set`).

| Brick (ADR step) | What it must change |
|---|---|
| CellPatcher (3) | Remove `label_objects`, `BINARY_MASK_POLICIES`, `CONNECTIVITIES`, `BINARY_MASK_CONNECTIVITY`, `cell.binary_mask_connectivity`, the notebook checkbox "The mask is binary: label its connected components", the in-memory use of `cell.binary_mask_policy`, `_RESOLVED`/`resolved_masks()` and `check_region_mask` (now normalization's `check_region`). File runs read objects with `RunInputs.read_objects` and regions with `check_region`; `cell.binary_mask_policy` stays only as the file-run request field passed to the resolver. In memory a boolean cell mask is `A_MASK_NOT_INSTANCES`; float fraction, random and windowed masks are `MASK_REGION_INVALID` (threshold probability maps first); a Z-stack conversion is refused. `run_config.json`: `mask_conversions` replaces `cell.binary_mask_connectivity` and `preprocessing.mask_conversions`; a config with `binary_mask_connectivity` is refused (delete the key). The resolver-version check; declare and pin normalization. The notebook shows a file run's recorded conversion read-only (BM13) |
| fiberfeatures (7) | Read objects with `read_objects`; copy the record. A `region` mask is no longer handed to CellPatcher cell mode as cells (cell mode needs an `objects` mask, with the policy for a binary one); an empty analysis region gives undefined rows with `empty_region` instead of stopping; regions use `!= 0`, not `> 0`; the run record keys `binary_mask_policy`/`binary_mask_connectivity` become `mask_conversions`; `labeller_connectivity()` removed; the notebooks' `BINARY_MASK_POLICY` parameter stays the request field. The resolver-version check; declare and pin normalization |
| MorphoFeature (8, last) | Send one `MaskRequest` per use and aggregate `mask_uses` by `(mask_id, use)` only after resolution; manifest `masks` entries one per `(mask_id, role)`; `mask_conversions` replaces `masks[].conversion/labeller/connectivity` (`connectivity` 2 becomes 8). Read objects with `read_objects`; remove its own policy-conflict and region-policy refusals and pass the resolver's messages on verbatim (no "the run file's masks cannot be resolved" or "the preprocessing run refuses ..." prefix; match codes, not prefixes). `FovInput` accepts boolean regions (`check_region`) and refuses boolean object sets with the shared message; `sampling_mask_empty` becomes the non-refusing ledger reason `empty_region`; `MASK_WINDOW_CONVERTED` only for objects uses, from one preflight. The resolver-version check; cached results whose identity carries the old record or another resolver version are not reused. Declare and pin normalization |
| MorphoObjects (4) | The boolean object-set message becomes the shared `A_MASK_NOT_INSTANCES` (from `check_object_set`); `restrict_to` uses normalization's `check_region`, so MorphoObjects declares and pins `morphobricks-normalization` itself. Nothing changes for valid inputs |
| MorphoEmbed (5) | The boolean object-mask refusal becomes `A_MASK_NOT_INSTANCES` (was a dtype-kind message); `BINARY_MASK_POLICY = None` and its explicit argument removed; the stale `ROADMAP.md` lines fixed; declare and pin normalization for `check_region`. Nothing changes for valid inputs |
| MorphoRelate (6) | A `binary` structure without `binary_mask_policy` gives no `structures.csv` rows (it is a region; its region columns and component-count features stay); rows need the recorded conversion and are then of kind `instance` (add `:connected_components` to the structure's `--mask`, or `binary_mask_policy` in the config, to keep per-component rows; readers of `structure_label_kind = component` read `instance`). Remove its own `BINARY_MASK_POLICIES` copy, labelling call site and structure splitting of binary masks; read objects with `read_objects`; `run_config.json` `masks[].conversion/labeller/connectivity` replaced by `mask_conversions` (`connectivity` 2 becomes 8); in memory a boolean object set is `A_MASK_NOT_INSTANCES`; `restrict_to` and the region columns use `check_region`. Grouping inside `parent_labels` is unchanged (BM14). The resolver-version check; declare and pin normalization |

## v0.5.6 (15 November 2026)

A patch release for lazy loading, additive only (owner decision of 15 November 2026: patch
releases so that MorphoFeature can pin the window reads). No format changes: run manifest
version 5, `plane_histograms.csv` schema version 5, resolver contract version 2 and conversion
record version 4 are those of v0.5.5, whose runs are read as they are. Normalization stays at
v0.6.1. Nothing that existed changes behaviour.

### Added

- **Window reads** (issue #179, owner decisions of 14 November 2026):
  `RunInputs.read_window(fov, *, t, z, bounds, channels, level=0)` and
  `windows.read_window`/`window_plan` read an exact `(y0, y1, x0, x1)` window of one plane,
  for the channels asked by ID, decoding only the TIFF strips or tiles and OME-Zarr chunks it
  intersects; bitwise the slice of `read_plane`. Only level 0 is read; bounds outside the
  plane, empty or not whole numbers, other levels and pages that cannot be split are refused
  with named errors. `read_plane` and its callers are unchanged, and so is every output,
  format and version. (`run_inputs_window` also takes over the coordinate checks of
  `run_inputs`, unchanged.)
- **Mask window reads** (one-route design §5): `RunInputs.read_mask_window(fov, mask_type, *,
  t, z, bounds, level=0, memory_limit=...)` and `masks.window.read_mask_window` read an exact
  `(h, w)` window of one mask plane in its stored integer (or boolean) type, labels unchanged,
  bitwise the slice of `read_mask`, decoding only the TIFF strips or tiles and OME-Zarr chunks it
  intersects. Bounds, levels and memory are refused as `read_window` refuses them; a mask is
  refused as `read_mask` refuses it (`A_MASK_UNCHECKED`, changed, stored otherwise than
  recorded). `RunInputs.mask_window_plan` and `masks.window.mask_window_plan` give the window's
  shape, stored dtype, pieces and memory estimate from the header only. The streamed mask scan is
  not part of this.
- **`RunInputs.plane_shape(fov)`**: a position's `(height, width)` from the header and the
  recorded axes, without reading pixels or computing a digest.

### Changed

- `RunInputs.mask_types` and `read_mask` moved to `run_inputs_mask` (`MaskInputs`, mixed into
  `RunInputs`), unchanged. Reading without a histogram (`read_plane`, windows) no longer asks the
  histogram code for a memory estimate, so a boolean mask's layout can be worked out; every
  estimate of a run with histograms is unchanged.

## v0.5.5 (14 November 2026)

A pin release: normalization is pinned at v0.6.1, so that every core package (and CellPatcher,
fiberfeatures and MorphoFeature downstream) pins the same normalization URL. Nothing in
preprocessing changes because of it, and no format changes: those of v0.5.4, whose runs are read
as they are.

### Changed

- **Normalization pinned at v0.6.1** (`@v0.6.1`, tag on `b8aa65b`; was `@v0.6.0`, `95e1d6d`).
  Normalization v0.6.1 only adds `stain.check_options` (a pixel-free check of a stain conversion
  request) and records a provenance's `axes` as a plain `str`; preprocessing uses neither. Every
  output of v0.6.0 is unchanged, and it still imports with NumPy only.

## v0.5.4 (14 November 2026)

RGB scanner input: the RGB header override of Spec amendment RH1, and mask-only requests on RGB
units (Fixed, below). The normalization pin stays at v0.6.0. Run manifest version 5,
`plane_histograms.csv` schema version 5, resolver contract version 2 and conversion record
version 4 are those of v0.5.3; the manifest's new unit keys are additive (only units declared
`rgb` carry them), and a v0.5.3 run is read as it is. The Spec pin moves to `b635b7d` (Changed).

### Added

- **RGB header override** (MorphoBricks-Spec amendment RH1, Spec PR #37, merged as
  b635b7d, vendored). Scanner files that store colour as three interleaved samples
  under a header that does not say RGB (TIFF photometric `minisblack`, `SamplesPerPixel` 3,
  contiguous) were refused for a unit declared `rgb` (`R_IMAGE_TYPE_CONTRADICTS_HEADER`).
  A unit may now declare `rgb_header_override = true` beside `image_type = "rgb"`: the
  contradiction is accepted only when every image has exactly three interleaved samples
  (samples 0, 1, 2 are `R`, `G`, `B`), else `R_RGB_OVERRIDE_NOT_THREE_SAMPLES`; the key
  without `image_type = "rgb"` is `E_RGB_OVERRIDE_WITHOUT_RGB`, a value that is not a boolean
  `E_TYPE`. The manifest's unit record of an overridden unit adds
  `image_type_header_overridden: true` and `header_photometric` (it is not header-verified);
  other units' records are unchanged. Without the key the refusal stays and its message now
  names `rgb_header_override` when the images have three interleaved samples. The image
  headers record the photometric interpretation and the interleaved samples
  (`TiffMetadata.photometric`, `interleaved_samples`). Pixels are never examined. The notebook
  has no control for the key yet; its draft keeps the key of a published file when it saves.
- **RGB header override, owner answers of 14 November 2026** (Spec PR #37, merged as b635b7d;
  P36 (d)-(h), transitions t14 and t15, vendored). Homogeneity compares the effective
  image type: after a valid override every image of the unit is `rgb`, so images that differ
  only in colour interpretation (some `minisblack` with three interleaved samples, some
  photometric RGB) are one layout (they were `R_UNIT_NOT_HOMOGENEOUS`); the reconciliation
  agrees. The three-sample requirement applies to the images whose header the override lifts,
  and `R_RGB_OVERRIDE_NOT_THREE_SAMPLES` stays reported before `R_UNIT_NOT_HOMOGENEOUS`. The
  key is part of the confirmed layout: adding, removing or changing it (or `image_type`) reopens
  the N35 confirmation, at publication and in the notebook's draft. Declared and effective are
  recorded separately: every unit declared `rgb` records `rgb_header_override` (`true` or
  `false`), and a unit declaring it `true` records `rgb_header_override_images`, each image
  `used` (with its header's colour interpretation) or `unused` (`header_already_rgb`, or
  `no_colour_interpretation` for OME-Zarr). The keys are additive and checked when read; the
  manifest version stays 5. Non-RGB units and every other refusal are unchanged.

### Changed

- **Spec re-pinned to `b635b7d`** (Spec PR #37, RH1 merged; `v40`, `i140`, `i141`, `t14`,
  `t15` now vendored): notebook drafts saved under `69a58b3` are not carried over.

### Fixed

- **A mask-only request on an RGB unit was refused** (`A_RGB_NOT_SUPPORTED`) unless the consumer
  declared `rgb_support`, so a brick's mask-only features (MorphoObjects shapes, MorphoRelate
  relations and skeletons) could not run on an RGB slide (#298). Spec `experiment-v1.md` section 8
  refuses only a request that includes the channels of an RGB unit; the resolver now counts only
  the RGB images whose channels the request names. Naming one of `R`, `G`, `B` without
  `rgb_support` is still refused. Owner decision of 14 November 2026: no new capability value.

## v0.5.3 (13 November 2026)

A pin release: normalization is pinned at v0.6.0, so that every core package (and CellPatcher,
fiberfeatures and MorphoFeature downstream) pins the same normalization URL. Nothing in
preprocessing changes because of it, and no format changes: run manifest version 5,
`plane_histograms.csv` schema version 5, resolver contract version 2 and conversion record
version 4 are those of v0.5.2, and a v0.5.2 run is read as it is. The release also carries the
faster *Looks right: confirm the design* click of #293, merged after v0.5.2 (Fixed, below).

### Changed

- **Normalization pinned at v0.6.0** (`@v0.6.0`, tag on `95e1d6d`; was `@v0.5.0`, `1291b09`).
  Normalization v0.6.0 only adds: a new module `morphobricks_normalization.stain` (RGB-to-scalar
  presets: `to_scalar`, `rgb_to_scalar`, `PRESETS`) and an optional extra `histology`
  (scikit-image), which preprocessing neither uses nor installs. Its legacy API,
  `NormalizationParameters`, `rgb.py`, the `plane_histograms.csv` schema version 5 and every
  output of v0.5.0 are unchanged, and it still imports with NumPy only.

### Fixed

- **Looks right: confirm the design** seemed to do nothing, or was very slow (owner, v0.5.2
  Colab test). The click saved the answers twice and refreshed every page three times, each
  time rebuilding one image-type row per folder and every replicate box of *Check and save*,
  so it grew with the number of folders (headless: 1.0 s for 36 images, 5.3 s for 384, 7.7 s
  for 900; about 2,400 to 14,500 widgets sent to the page). It now saves one answer, refreshes
  once, and rebuilds the image-type rows and the replicate boxes only when what they show
  changed (0.14 s, 0.29 s and 0.46 s; about 250 to 450 widgets). The button is disabled and
  says *Confirming the design…* with a working line before any work, and the click ends with
  the result, or with the reason it was not confirmed; an unexpected failure is said there,
  the full report in Technical details. Nothing recorded changed.

## v0.5.2 (12 November 2026)

Acquisitions may now have different channels (Stage 3 S3.3, owner decision of 11 November
2026): every table and check names a channel by its canonical ID, never by its position.
Parent-label (grouped) masks are described and handed to the bricks (resolver contract
version 2). The notebook has one image viewer, proposes the axes at the quick scan, confirms
them with a visible *Working…* and progress bar, asks the image type on Channels, saves
Z-stacks as recorded projections and can save an OME-Zarr copy. Normalization is pinned at
v0.5.0. As in v0.5.1 there is no backward compatibility before the first pipeline release
(MorphoBricks-Spec ADR 0002 AR10): a v0.5.1 run and a v0.5.1 folder of copies (conversion
record version 3) are refused, never converted.

### Breaking

- **Run manifest version 5; version 4 (every v0.5.1 run) is refused.** `read_manifest` and
  `RunInputs.open` raise `ManifestFormatError` ("Manifest version '4' is not supported … Run
  preprocessing again …"); the fix is to run preprocessing again into the same output folder,
  which replaces the refused manifest and reads every image again (nothing is reused). Each
  file entry records its `channel_ids` (part of the row key), a narrow-range entry names its
  channel by ID, and `experiment_description` records each unit's `channels` and the
  `channel_coverage` of every biological repeat (`full`, `partial`, `unavailable`).
- **`plane_histograms.csv` schema version 5** (normalization v0.5.0, Spec ADR 0003): one row
  per plane, the presence column `channels`, the per-channel columns named by channel ID
  (`Histogram_Count_DNA_00042`) for every declared channel, an absent channel blank (never
  zero), centred tail moments. A version 4 table is refused (`RunInputsError`) and recomputed by
  the next run. The histogram numbers of present channels are unchanged.
- **Resolver contract version 2** (`RESOLVER_VERSION = 2`, Spec ADR 0002):
  `Capabilities.parent_labels_support` (False by default; a value that is not a bool is a
  `ValueError`). A `parent_labels` mask requested as a region comes back to a consumer without
  the capability with `MaskSelection.conversion = "parent_labels_as_area"`
  (`PARENT_LABELS_AS_AREA`); as objects it is `A_MASK_NOT_INSTANCES` with or without the
  capability, and a `binary_mask_policy` on it is a `ValueError`. `instances` and `binary`
  selections are unchanged.
- **Conversion record version 4; version 3 (every folder of copies written by v0.5.1) is
  refused** (#291, owner decision of 12 November 2026). `convert`, the run's
  `review_conversion`, `RunInputs` and the notebook refuse a version 3 record with
  `conversion_record_unreadable` ("it is a record of version 3, and this version of
  preprocessing reads version 4 only …; convert the originals again into a new folder").
  Nothing is converted: convert the originals again into a new folder (in the notebook,
  another output folder), then run on the new copies. The notebook no longer offers projected
  copies written by v0.5.1 and says so in one line. Why: the OME-Zarr copy's entry key
  `source_relative_path` is new, and v0.5.1, which ignores it, would look for each source at
  the copy's path (a false `conversion_source_changed`); it now refuses a version 4 record.
- **Mask step: pieces counted 8-connected; `mask_relationships.json` report version 4.** A
  label whose pieces touch only at a corner now counts one piece, so `median_pieces_per_label`
  and the suggested kind can change for such masks. Nothing reads the report back.
- **Channels by ID in the Python API:** `IntensityReport.channel_ids` (was `channel_count`),
  `flagged_images`, `shifted_repeats`, `repeat_boxes` and the group statistics take a channel
  ID (`"DNA"`), not an index; `group_summaries` refuses a channel only some planes of a group
  have (`ChannelScopeIncompleteError`, `A_SCOPE_INCOMPLETE`) unless
  `partial_channels="planes_with_channel"`; `RunLabels.channel` takes an ID and
  `RunLabels.channels` is removed.
- **Spec re-pinned to `69a58b3`:** notebook answer drafts saved under the v0.5.1 pin
  (`cc9820f`) are not carried over (`spec_commit_mismatch`); a published `morphobricks.toml`
  is unaffected.

### Added

- **Different channel lists per acquisition.** `different_channel_counts` compares the images
  of one folder only; the run checks each image against its own unit (`R_CHANNEL_COUNT_MISMATCH`,
  `R_UNIT_NOT_HOMOGENEOUS`); new warning `partial_channel_coverage`. Units of different image
  types (RGB beside channel units, Spec `v29`) stay refused
  (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`).
- **`representation = "parent_labels"`** (Spec ADR 0001 PL1): the notebook's *Your masks*
  offers *grouped labels (one value per parent, e.g. mitochondria by cell)*, never pre-selected.
- **Z-stacks saved as recorded projections from the Axes step** (#176): maximum, mean or sum
  (no default) and the slices, written with `convert_experiment(projection=...)`. The original
  stacks are only read and stay recorded for 3-D tools (`RunInputs.projection`).
- **OME-Zarr copy:** `convert_experiment(store="ome-zarr")` (OME-NGFF 0.4, uncompressed, the
  same bytes for the same source) and the notebook option **Also save a copy as OME-Zarr (in
  the output folder)**. The conversion record's entry of such a copy gains
  `source_relative_path`, required there and refused on any other entry (record version 4;
  records without OME-Zarr copies differ from v0.5.1's only in `record_version`). New refusal
  `copy_names_collide`.
- **Compare groups** asks before pooling a partly present stain (*Summarise only the planes
  that have it?*; No by default).

### Changed

- **Normalization pinned at v0.5.0** (`@v0.5.0`, tag on `1291b09`).
- **Notebook (owner's test of v0.5.1):** one image viewer for every step (dropdowns that narrow
  each other, **t** and **z** sliders, every channel side by side); the axes are proposed at
  the quick scan (**Axes of this image**) and confirmed for the whole experiment on Axes;
  differing pixel sizes in one line with two explicit choices; pixel size as **X** and **Y**
  inputs with **same for X and Y**; the check's and the run's report formatted; run messages as
  short cards; on Colab, cell 3 calls `google.colab.output.no_vertical_scroll()`.
- **Notebook (owner's test of the v0.5.2 candidate, #292):** **Confirm these axes**, **Confirm
  axis roles** and **Change axis roles** show *Working…* at once and a progress bar of the
  5 parts of the confirmation, and say an unexpected failure in red instead of nothing; the
  confirmation no longer reads the pictures of the folded per-folder image-type rows (28
  folders of 3 × 2048²: 93 plane reads to 9). The image type is proposed at the quick scan
  (display only) and confirmed first on Channels, no longer on Axes; its rules and the
  published files are unchanged.
- `plan_conversion` takes `projection`, `masks_folder` and `store` as keywords only.

### Fixed

- A channel whose saved header name was lost is confirmed with one click on Channels
  (**Yes, this header name changed**) instead of a refusal with no way forward (#281, #282).
- A removal or rename answer confirms only the change it answers (#279, #280).
- A unit re-tagged in another channel order is confirmed with **Yes, these are the new
  positions** (#258, #278); CLI `describe` no longer asks to confirm a repeat again for a
  header-only change.
- The axes step's "Another image, or other planes" could not be used in Google Colab (#284).
- Notebook cleanups (#252): the strict reader's warnings are listed on *Check and save*, and
  more.

### Migration from v0.5.1

**Users.** Open the v0.5.2 notebook and run again into the same output folder: the saved
experiment description is reused, every image is read again and the v0.5.1 output (manifest
version 4, table version 4) is replaced. Answers not yet saved under v0.5.1 are not carried
over: answer the steps again. On the command line, `run` with the same folders does the same.
A folder of copies written by v0.5.1 (named-axis, projected or OME-Zarr; conversion record
version 3) is refused: convert the originals again into a new folder (in the notebook, choose
another output folder) and run on the new copies.

**Bricks** (each is unaffected until its pin moves to v0.5.2):

| v0.5.1 | v0.5.2 |
|---|---|
| `manifest_version` `"4"` | `"5"`: refuse `"4"` (and any other) with the fix "run preprocessing again"; never convert. `RunInputs.open` already refuses it |
| `plane_histograms.csv` schema 4, columns by C index | Schema 5 through normalization v0.5.0 (`read_plane_histogram_table`): columns by channel ID, the presence column `channels`, an absent channel blank; a version 4 table is refused |
| A run's channels were one list for the experiment | Read each file entry's `channel_ids` (and the unit's `channels`, the repeat's `channel_coverage`); never map a channel by its position; a channel absent from a plane is absent, never zero |
| `RESOLVER_VERSION == 1`, `Capabilities(rgb_support, volume_support)` | `2`, with `parent_labels_support`: declare it only when the consumer measures grouped labels itself |
| A region mask was `instances` or `binary` | Also `parent_labels`: on `MaskSelection.conversion == "parent_labels_as_area"` (`PARENT_LABELS_AS_AREA`) measure every non-zero pixel as inside, record the marker with the mask ID in the run's provenance and show it; never split or relabel. As objects it is `A_MASK_NOT_INSTANCES` |
| `IntensityReport.channel_count`; `flagged_images(0)`, `shifted_repeats(0)`, `repeat_boxes(report, 0)` | `IntensityReport.channel_ids`; the same calls with `"DNA"` |
| `group_summaries(...)` pooled whatever planes had a channel | Refuses a partly present channel (`ChannelScopeIncompleteError`) unless `partial_channels="planes_with_channel"` |
| `RunLabels.channels`, `RunLabels.channel(index)` | Removed; `RunLabels.channel("DNA")` (the table names the channels) |
| `plan_conversion(root, ..., projection, masks_folder)` positional | Keywords: `projection=`, `masks_folder=`, `store=` |
| Conversion record (`.morphobricks-conversion.json`) `record_version` `"3"` | `"4"`: refuse `"3"` (and any other) with the fix "convert the originals again into a new folder"; never convert. `RunInputs.open` already refuses it. An OME-Zarr copy's entry names its source in `source_relative_path` (required there, refused elsewhere); a projected entry's `projection.source_relative_path` is that same source |
| `mask_relationships.json` report version 3, 4-connected pieces | Report version 4, 8-connected (CellPatcher's `BINARY_MASK_CONNECTIVITY = 2`) |

### Release v0.5.2: the shipped notebook

- `RELEASE_TAG` `v0.5.2`, `current_version` `0.5.2`, and `RELEASE_REF` the v0.5.2 preparation
  commit (commit A of the release PR); cell 3 still calls `PreprocessingNotebook()`
  (`test_notebook_file.RELEASE_CALLS` records the pair).
- `docs/colab-release-check.md` walks the redesigned seven steps, the viewer, the projection and
  the OME-Zarr copy.

### Parent-label (grouped) masks (#289)

MorphoBricks-Spec PR #28, merge `69a58b3`: ADR 0001 PL1, experiment-v1 §4.5, §4.5a-§4.5c, §7,
§8; ADR 0002 resolver contract version 2.

- **Spec re-pinned to `69a58b3`** with the Spec's `tools/vendor.py` (`--check` identical):
  `v38`, `v39` (`parent_labels`) accepted; `i136`, `i137` (`E_ENUM`), `i138`, `i139`
  (`E_UNKNOWN_FIELD`) refused; `i111` retired (it became `v38`). `SPEC_COMMIT` follows, so a
  draft written under `cc9820f` is not carried over (`spec_commit_mismatch`, as at every pin).
- **`representation = "parent_labels"`**: each non-zero value is one group, its pixels in any
  number of pieces; 0 is background. The notebook's *Your masks* offers *grouped labels (one
  value per parent, e.g. mitochondria by cell)*, never pre-selected (the mask step's `grouped`
  kind stays evidence), and draws each group in its own colour. The mask step records such a file
  `checked` once read.
- **Breaking (API): resolver contract version 2** (`RESOLVER_VERSION = 2`).
  `Capabilities.parent_labels_support` (False by default). A `parent_labels` mask as objects is
  `A_MASK_NOT_INSTANCES` with or without it, and its message no longer suggests a
  `binary_mask_policy`; a policy on it is a `ValueError` saying it is never converted. As a
  region it comes back with the groups for a consumer that declares the capability, else with
  `MaskSelection.conversion = "parent_labels_as_area"` (`PARENT_LABELS_AS_AREA`), which the
  consumer records and shows. `instances` and `binary` selections are unchanged.
- **Mask step: pieces counted 8-connected** (owner decision "8-connected everywhere"), the
  connectivity of CellPatcher's `BINARY_MASK_CONNECTIVITY = 2` (same `scipy.ndimage` structure;
  CellPatcher is not imported). `mask_relationships.json` is **report version 4**: a label whose
  pieces touch only at a corner now counts one piece, so `median_pieces_per_label`, and so the
  suggested kind, can change for such masks. Nothing reads the report back.
- `R_MASK_CONTRADICTS_REPRESENTATION`'s action names `parent_labels` beside `instances`.

### Stage 3 S3.3: different channels per acquisition; `plane_histograms.csv` schema version 5 (#288)

Owner decision of 11 November 2026; Spec roadmap S3.3, ADR 0003.

- **Breaking: normalization v0.5.0** (`@v0.5.0`). The histogram table is schema version 5: one
  row per plane, the presence column `channels`, the per-channel columns of every declared
  channel ID (`Histogram_Count_DNA_00042`), an absent channel blank, never zero; centred tail
  moments. A version 4 table is refused and recomputed by the next run. **Run manifest version
  5**: each file entry records its `channel_ids` (part of the row key), narrow-range entries
  name a channel by ID, and `experiment_description` records each unit's `channels` and the
  `channel_coverage` of every biological repeat (`full`, `partial`, `unavailable`). Manifests of
  version 4 are refused (run again).
- **Different channel lists are accepted.** `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` now refuses only
  units of different image types (RGB beside channel units, Spec `v29`). `different_channel_counts`
  compares the images of one folder only; the run checks each image against its own unit
  (`R_CHANNEL_COUNT_MISMATCH`, `R_UNIT_NOT_HOMOGENEOUS`). New warning `partial_channel_coverage`
  for a repeat with a stain in only some acquisitions.
- **Everything by channel ID:** the intensity checks (`IntensityReport.channel_ids`,
  `repeat_boxes(report, "DNA")`), the group statistics (`group_summaries` sorted by ID; a channel
  only some planes of a group have raises `ChannelScopeIncompleteError`, `A_SCOPE_INCOMPLETE`,
  unless `partial_channels="planes_with_channel"`, shown in the table), the plots, and
  `RunInputs` (reads the version 5 table and refuses rows whose channels are not the recorded
  ones). `RunLabels` no longer maps channel positions (the table names the channels).
- **Notebook:** the axes step accepts folders with different channel counts, the Channels step
  tags each folder's list, and *Compare groups* asks before pooling a partly present stain.
- Histogram numbers of present channels are unchanged (counts, extrema, binning limits, pixel
  counts and tail moments identical on `v13`, `v01` and simulated uint8/uint16/float32 trees).

### Axes confirmation and the image type on Channels (#292; owner's v0.5.2 Colab test, 12 November 2026)

- **Axes: the confirmation is seen at once.** The instant **Confirm these axes** or
  **Confirm axis roles** (or **Change axis roles**) is clicked, the button is greyed out and
  says *Working…*, and the progress line of the folder check appears under it before any of
  the work: *Working…*, then the 5 parts of the confirmation with a bar (n of 5, what it does
  now). Both clear when it is done.
  If something fails part-way, the button is given back and the error is said in red where
  it is seen (under **Confirm axis roles** once the one-click card has gone), with the full
  report in *Technical details*; nothing stays on *Working…*.
- **Axes: the confirmation is faster.** It read every channel of every folder's first image for
  the per-folder image-type rows, which are folded under *Set per folder…* (28 folders of
  3 × 2048² images: 93 plane reads, 84 of them for those rows), and rebuilt the pairing editor
  of Design for pictures the stepper never shows. The rows now read their pictures only once
  opened, and the editor is not rebuilt there: 9 plane reads instead of 93 (about 72 MiB read
  instead of 744 MiB) and 1,037 widgets built instead of 1,439 on the same data. Nothing
  validated changed.
- **The image type moved from Axes to Channels.** It is proposed at the quick scan, display
  only, from the headers (the shown image's before the folder check, every header after it;
  nothing is recorded there), and confirmed on Channels, first on the page, since it decides
  whether the channels are R, G and B or the stains. The rules are unchanged: recorded only by
  a click, pre-filled only when every header agrees, per folder when they differ, **Use for all
  folders**, and folders of different types refused (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`). The
  Axes step is done once the roles are confirmed; the Channels step needs the image type. The
  published files are unchanged for the same answers.

### Conversion record version 4 (#291; owner decision of 12 November 2026, before v0.5.2)

- **Breaking: `RECORD_VERSION` is `"4"`.** The OME-Zarr copy (#287) added the entry key
  `source_relative_path` under version 3, which v0.5.1 reads while ignoring the key: it looked
  for each source at the copy's path and warned `conversion_source_changed`. Version 4 is the
  only version written and read; a record of version 3 (v0.5.1), like 1 and 2, is refused by
  `convert`, the run's `review_conversion`, `RunInputs` and the notebook's earlier projections
  with `conversion_record_unreadable`, naming its version and the fix: convert the originals
  again into a new folder. Nothing is converted (Spec ADR 0002 AR10).
- **`source_relative_path` is required exactly where it is written**: on an entry `converted`
  or `projected` into an OME-Zarr copy (`relative_path` ending `.ome.zarr`), as text other
  than the copy's path; any other entry with the key is refused. It stays absent from OME-TIFF
  and byte-for-byte entries, which keep their source's path, so those entries are written as
  before; such records differ from v0.5.1's only in `record_version`.
- **A projected entry names one source.** Its projection's `source_relative_path` must be the
  entry's source (its `source_relative_path` on an OME-Zarr copy, else `relative_path`), so a
  run never checks one source and records another as projected; a record that differs is
  refused (`conversion_record_unreadable`).
- **Notebook:** projected copies written earlier whose record cannot be used (version 3) are
  not offered, and the Axes step says so in one line naming the folder, the reason and the fix
  (another output folder), instead of skipping them silently.

### Notebook redesign iteration 3 (#284-#287; owner's test of v0.5.1; no result or published file changes)

- **One image viewer for every step.** *Images*, *Axes*, *Channels* and *Check and save* show
  images through one component (`notebook_viewer.ImageViewer`) and one reader
  (`image_view.read_view`): four dropdowns that narrow each other (condition, biological
  repeat, technical repeat, image; `image_tree`) instead of a list of pictures per folder, a
  time slider and a depth slider when the image has those axes, and every channel of the plane
  side by side (at most six, then "6 of N channels shown"; a colour folder is one colour
  picture). Each step says which roles an image is read with: the header's (not confirmed),
  the ones being edited, or the confirmed ones; an image is read only as the folder check (or
  the quick scan) fingerprinted it. The folder check no longer draws a picture per folder, the
  tag grid and the replicate boxes hold no pictures, and a block of more than three folders
  folds its folder rows. The stacked pages other bricks embed are unchanged.
- **Fixed: the axes step's "Another image, or other planes" could not be used in Google
  Colab.** The image, time point and slice are chosen in the viewer's own row of the page; no
  control of it is inside a folded panel.
- **The check's and the run's report are formatted**: a summary table, then one heading per
  part (folders, axes and pixel sizes, design, masks, what the run did, checks) with tables,
  long lists and each message folded, and the plain text last (`report_view.report_html`,
  from `discovery_report.json`; the files are unchanged).
- **Pixel size: two labelled inputs, X and Y**, with **same for X and Y** (ticked: Y follows
  X), instead of "One pixel is …". What is stated is unchanged (`calibration.csv`, X and Y for
  `.`).
- **New axes flow.** The quick scan proposes the axes of the image it shows from that image's
  header (**Axes of this image**: one list per dimension); a role changed there redraws the
  pictures at once, and a header that names no axes gets its picture once the user says what
  its dimensions are. The roles left there are the proposal the Axes step starts from: the
  folder check reads every header, the proposal is checked against every image
  (`review_axes`, unchanged) and one line on Images says whether it fits them all; the Axes
  step confirms for the whole experiment, as before (one click when every header agrees, else
  the tick and **Confirm axis roles**), and says that the axes can be changed. Nothing is
  confirmed at the scan; a new scan forgets the roles of the one before.
- **Pixel sizes that differ are one line.** With three or more different sizes in one unit:
  *Pixel sizes differ slightly: 0.10047–0.10054 µm (spread 0.07 %) across 138 images, 25
  combinations* (`pixel_size_summary.spread_line`), the sizes in a folded table (size, images,
  folders, source) and the two explicit choices: one size for all images (shown before it
  replaces anything, recorded as stated) or sizes per imaging unit. The per-unit tables no
  longer open by themselves. Nothing is chosen silently: until a choice, each image is
  recorded with its own header's size, as before.
- **Run messages are short cards**: a message whose first sentence lists every image shows
  its first 200 characters, with the whole message, the files and what to do one click away.
- **Z-stacks: the projection path in the notebook (#176).** When the roles on Axes give
  Z-stacks (still refused, `z_stack_not_supported`), the step offers **Z-stacks: save the
  dataset as projections**: the method (maximum, mean or sum; no default), the slices, a look
  at the projection of the example's image, and one click that writes the projected copies
  with `convert_experiment(projection=...)` (the copies, record version 4 and every refusal
  of `convert --project`) into `<output>/projected_<method>[_z<start>-<stop>]` and opens them
  as the experiment (scanned and checked again; nothing is confirmed for the user). The
  viewer has the **z** and **t** sliders on every step; a time-lapse needs nothing new.
  The method and the slices are asked again after every folder check: a choice made for one
  folder is never carried to another (review of #286).
- **3-D kept compatible.** The original stacks are only read and stay recorded: the
  conversion record names their folder and, per image, the path, fingerprint, content SHA-256,
  depth axis and slices used, and a run on the copies records that record
  (`RunInputs.projection`). **Keep the 3-D stacks for 3-D-capable tools (fiberfeatures)** is
  shown greyed out with "3-D analysis is not enabled yet"; `Capabilities.volume_support` and
  `A_VOLUME_NOT_SUPPORTED` are unchanged. Copies written earlier are offered when the stacks
  are opened again.
- **Also save a copy as OME-Zarr.** An option on the first screen (unticked; it writes
  nothing). Once the axis roles are confirmed, the Axes step offers **Write the OME-Zarr copy
  and continue with it**: `convert_experiment(store="ome-zarr")` writes every image that is
  read as `<position>.ome.zarr` (OME-NGFF 0.4, written directly: uncompressed, one chunk per
  plane, the same bytes for the same source; each `omero` channel has the `color` and
  `window` OME-NGFF 0.4 requires, white and the pixel type's whole range) into `<output>/ome_zarr`, with the conversion
  record, and the copies are opened as the experiment. With Z-stacks the projected copies are
  written as OME-Zarr. The record's entry of such a copy has the copy's path as
  `relative_path` and the new key `source_relative_path` (record version 4, above). New refusal:
  `copy_names_collide`.
  `plan_conversion` takes `projection`, `masks_folder` and `store` as keywords.
- **Notebook file, cell 3:** on Google Colab it calls
  `google.colab.output.no_vertical_scroll()`, so the app is not shown in an output frame that
  scrolls on its own. Nothing changes elsewhere.

### Fixed: channel re-confirmations and small cleanups (#278, #280, #282)

- **Notebook: a lost header name is confirmed with one click on Channels (#281).** A saved
  channel that loses a header name (the images now give another name or none, or the folder
  that gave it is gone) was refused with `R_CONFIRMED_ID_CHANGED` and no way forward: after a
  removal saved without a re-tag, any later re-tag of that channel was refused for good. The
  Channels step now lists each such channel with its header names saved and now (*DNA: header
  names “DAPI”, “Hoechst” → “DAPI”*) and asks once (**Yes, this header name changed**); only
  that click gives publication one `reconfirmation` per channel (`new_id` null, the date of
  the click; experiment-v1 §4.6), as for a move. A change after the click is asked again, and
  the line beside the disabled Save names each change still waiting, also while another answer
  is still missing; a change made after reopening a saved experiment unfolds Check and save, so
  that line is never hidden behind the folded *Saved on …, nothing changed* bar. A **Yes,
  remove** or a folder rename no longer accepts a lost header name, even one only the removed
  folder gave:
  the published file keeps no names per folder, so a switch to another saved name ("Hoechst"
  to "DAPI") with a removal no longer publishes unseen. Folders whose headers never stated
  names are no longer told they "lost a saved header name"; the line says what changed in the
  saved description. A channel that moved and lost a name is asked both questions; publication
  gets one record per ID.
- **Notebook: a removal or rename answer confirms only the change it answers (#279).** A
  re-confirmation names a channel ID, not a folder (experiment-v1 §4.6), so **Yes, remove** of
  one folder accepted any change of its channel IDs, including a saved header name lost in
  another folder that is still there. Such an ID now stays refused (`R_CONFIRMED_ID_CHANGED`) and
  the line beside Save names the channel and the folder (undo that tag on Channels; since #281,
  a lost header name is confirmed on Channels instead), and a moved position still needs its own
  click (#258). A header that now states no channel names at all counts as a lost name
  too, and a folder rename answer does not accept channels re-ordered inside the renamed folder.
- **Notebook: a channel re-confirmation after re-ordering a unit's channels (#258).** A saved
  unit re-tagged in another order (its images re-exported with the channels re-ordered) was
  refused with `R_CONFIRMED_ID_CHANGED` with no way forward. The Channels step now lists each
  saved channel that moved (folder, position saved and now) and asks once (**Yes, these are the
  new positions**); only that click gives publication one `reconfirmation` record per channel
  (`new_id` null, the date of the click; experiment-v1 §4.6). A move changed after the click is
  asked again. A **Yes, remove** or a folder rename that touches the same channel ID elsewhere
  does not confirm the move: it is still listed, and Save waits for its own click (one record
  per ID). The reopened replicate takes the date of its *same way?* answer; every other
  replicate keeps its date byte for byte.
- **CLI `describe`: a header-only change no longer asks to confirm the repeat again (#258)**,
  as in the notebook since #257 (experiment-v1 §10). It says that the run stops until the
  headers fit, and `--publish` exits with status 0 (nothing to publish) instead of refusing.
- **Notebook small cleanups (#252).** *Check and save* lists the strict reader's warnings of
  the description (`W_UNUSED_CHANNEL`, `W_REPEAT_MISSING_CONDITIONS`, `W_REFERENCE_UNPAIRED`:
  valid, never blocking, experiment-v1 §4.3) and closes an **Enlarge** view once its replicate
  boxes show other folders or pictures; a preview that cannot be read names the image relative
  to the experiment folder, not by its absolute path; a panel says "1 non-finite pixel" (the
  plural helper); the `PIXEL_CAP` docstring says that at least one plane of each colour or
  channel is read. No result or published file changes.

## v0.5.1 (10 November 2026)

The first release in which every run is described, with the shared request resolver for the
other bricks and the seven-step notebook. There is no backward compatibility before the first
pipeline release (MorphoBricks-Spec ADR 0002 AR10): older run folders, records and drafts are
refused, never converted. Normalization is pinned at v0.4.0.

**Breaking**

- **Every run needs a published experiment description** (`morphobricks.toml`, saved by the
  notebook's *Check and save*). The run, the mask step, `check`/`run`/`masks` and
  `RunInputs.open` refuse an output folder without one with `A_DESCRIPTION_REQUIRED`, before
  anything is read or written.
- **Older files are refused, not converted**: run manifests of versions 1 to 3 (every run of
  v0.5.0 or earlier: run preprocessing again, which reads every image again), conversion
  records other than version 3 (convert the originals again), answer drafts saved under the
  earlier Spec pin (`spec_commit_mismatch`), and hand-edited manifests missing a key.
- **The legacy `experiment_design.csv` migration is gone**: the file is an output only and
  nothing reads it back; the `design` command and `run --design` are removed.
- **Normalization v0.4.0**: `PlaneRecord.position_id` is required, a blank `position_id` in a
  table row is refused, and tables of schema versions 1 to 3 are refused.

**New**

- **`RunInputs.resolve_request`** (resolver contract version 1): one interpreter of a described
  run for every analysis route, channels by canonical ID per position, every refusal at once,
  coverage per biological repeat and the provenance.
- **`Fov.image_type`**: each position's declared image type, `"rgb"` or `"channels"`.
- **Lab-tool links**: `run --lab-links FILE` (and `--confirm-repeat-codes`), recorded in the
  run manifest only.
- **The seven-step notebook**: Images → Axes → Channels → Masks → Design → Check and save →
  Run, with a quick scan and an example picture before the headers are read, progress for every
  wait, one column and no box that scrolls on its own. Three code cells shown as Colab forms;
  a cell that cannot go on stops with one line, without a traceback.

**Fixes**

- The notebook output is no longer flooded with debug messages from ImageJ TIFFs.
- *Is compared against* keeps its dropdown; lists of files draw no empty bullets; every
  disabled action says beside it what it waits for.
- On Python 3.10, cell 1 says "Select a Python 3.11 or newer kernel" instead of failing on
  `import tomllib`.

### Migration from v0.5.0

**Users.** Open the v0.5.1 notebook, describe the experiment (the seven steps) and run again
into the same output folder: the run reads every image again and replaces the v0.5.0 output.
Nothing in an old `experiment_design.csv` is carried over; describe the design in *Design*. On
the command line, `check`, `run` and `masks` need the published description: write it in the
notebook (`describe` shows what is still open). A `.morphobricks-conversion.json` written before
v0.5.1 is refused: run `convert` again into a new folder.

**Bricks** (each is unaffected until its pin moves to v0.5.1):

| v0.5.0 | v0.5.1 |
|---|---|
| A run without a description | Refused (`A_DESCRIPTION_REQUIRED`, `DescriptionRequiredError`); tests use `testing.make_clean_run` (described) or publish a `morphobricks.toml` before `run_experiment` |
| `run_experiment(design=...)`, `run --design`, the `design` command, `edit_design`, `write_check_outputs`/`CheckOutputs` | Removed: the design is derived from the description |
| `read_confirmed_design`, `ConfirmedDesign`, `DesignCheckError`, `RunInputs.design()` | Removed: `Fov.repeat_group` or `RunInputs.resolve_request` |
| `RunInputs.image_type()` | Removed: `Fov.image_type` (or `FovSelection.image_type`) |
| `RunInputs.description()` and its siblings could be None | Never None |
| `preflight`/`remasked`/`masks.find_masks(with_description=...)`, `run.preflight.description_in_use` | Removed: the name refusals always apply |
| `STRICT_MANIFEST_VERSION`, `DESCRIBED_MANIFEST_VERSION`, `LEGACY_MANIFEST_VERSION`, `version_for` | Removed: `MANIFEST_VERSION` is `"4"`, the only version read |
| `source_fingerprint` | Removed: `inventory.source_signature` |
| `GroupSummary.plane_count` | Removed: `xyc_plane_count` or `channel_histogram_count` |
| `discovery.TIFF_SUFFIXES`, `discovery.SYSTEM_NAMES` | Moved to `image_names` (`is_tiff_name` and `is_system_name` still import from `discovery`) |
| The design editor: `design.ExperimentDesign`, `DesignChanges`, `default_design`, `load_design`, `read_experiment_design`; the module `design_edit` (`DesignEdit`, `DesignEditError`, `apply_design_edit`, `parse_repeat_group`); `run.design_file` (`design_for_run`, `write_design`, `write_design_template`); `report.design_summary`, `design_table`; the module `cli_design` | Removed: the design rows are the read-only `DesignTable`, derived from the description |
| `draft.migrate_legacy_design`, `LegacyMigrationRefused`, `MigrationNote`, `Draft.origin`, `Draft.legacy_missing`, `Draft.notes`, `Draft.unresolved_controls` | Removed |
| `PreprocessingNotebook(describe=True)` | `PreprocessingNotebook()`: no `describe` argument; an embedding brick must let the user describe and save before the run |
| `PreprocessingNotebook.design`; the widgets `group_confirmations`, `groups_box`, `controls_box`, `control_checks`, `design_change` | `.pairing`; the widgets are removed |
| `welcome()`: a page with a *What next?* box | A one-line `VBox` (name, version, ready) |
| `results_step()` | After `steps()`, an empty hidden box (*Compare groups* is in the run step); alone, the page it was |
| `check_candidate(..., output)` | No `output` argument |
| `PlaneRecord(...)` (normalization v0.3.4) | `PlaneRecord(..., position_id=...)`, keyword-only and required |

Added for bricks: `Request`, `MaskRequest`, `Capabilities`, `ResolvedRequest`, `FovSelection`,
`MaskSelection`, `PlaneSelection`, `Refusal`, `RepeatCoverage`, `Provenance`,
`RESOLVER_VERSION`, `VolumeNotSupportedError`; `LabLinks`, `LabLinksError`, `read_lab_links`,
`RunMode(lab_links=...)`; `make_described_run(..., mask_images=...)` and
`testing.described_images`; `progress=` callbacks of `discover_experiment`, `masks.find_masks`
and `run.preflight.remasked`. The pinned surface is `tests/test_brick_api_surface.py` (contract
§9.1). The details are in the sections below.

### Release v0.5.1: the shipped notebook

- `RELEASE_TAG` `v0.5.1`, `current_version` `0.5.1`, and `RELEASE_REF` the v0.5.1 preparation
  commit `d023ff9`; cell 3 calls `PreprocessingNotebook()` (`test_notebook_file.RELEASE_CALLS` records
  the pair).
- Each code cell is a Colab form with its code hidden (`"cellView": "form"`, AGENTS.md §7).
- A cell that cannot go on (cell 3 before cell 1, a refused checkout, a failed install or Drive
  mount, Python 3.10) stops with its message on one line and no traceback: it raises the cell's
  own `CellStop`, a `RuntimeError` whose `_render_traceback_` is the message (shown so by
  IPython, so in Colab and JupyterLab; tested in a real kernel). A stop caused by another error
  names it on that line, as in "… its notebook interface could not load (ImportError: …)" or
  "Google Drive could not be connected (ValueError: …)", so the one line never hides what
  failed; any other error keeps its full traceback (tested in a real kernel).
- **Cell 3 on Colab without Drive opens the app** after one line: "Google Drive is not mounted:
  only files on this Colab runtime are visible, and they are deleted when the runtime stops."
  (It stopped and named cell 2 before.)
- Cell 1 checks the Python version before `import tomllib`, so Python 3.10 gets the "Python
  3.11 or newer" line.
- The introduction describes the seven-step app in short.

### The legacy `experiment_design.csv` migration is removed (inventory PP-03)

Spec ADR 0002 AR10 (9) and experiment-v1 §7 (MorphoBricks-Spec PR 25): no backward
compatibility before the first pipeline release. The Spec is re-vendored at `cc9820f`
(`tools/vendor.py`; `--check`: identical).
`draft_format.SPEC_COMMIT` follows the pin, so an answers draft file (`morphobricks.draft.json`)
saved under `1bed024` is refused as before (`spec_commit_mismatch`) and not carried over.

- **Breaking: an old `experiment_design.csv` is no longer migrated.** Preprocessing never reads
  an `experiment_design.csv` from an output folder to propose or prefill a draft or a
  description (Spec §7); `describe` and the notebook build the draft from the folders alone.
  Describe the experiment in the notebook. The derived `experiment_design.csv` stays an output.
- Removed: `draft.migrate_legacy_design`, `LegacyMigrationRefused`, `MigrationNote`,
  `Draft.origin`, `Draft.legacy_missing`, `Draft.notes`, `Draft.unresolved_controls` and the
  open questions `legacy_folder_missing` and `control_unresolved` (nothing else produced them),
  with their texts in `describe` and the notebook. `describe` no longer says "cannot be drafted
  from experiment_design.csv".
- Kept: `design.parse_design_bytes` and `design_issues` (the run's reconcile check and the tests
  of the written file still use them).
- Tests: the Spec scenario P30 follows the amended Spec (`v13` derived twice with a frozen clock
  moved by a day; both files equal the `v13` golden; the clock is never read). The migration
  tests are deleted; `tests/test_orphan_design_csv.py` and `test_cli_describe` check that an
  orphan `experiment_design.csv` in the output folder is ignored by draft creation, `describe`
  and the notebook (open and reopen).
- The valid Spec fixtures give byte-identical `plane_histograms.csv`, `experiment_design.csv`
  and manifest (apart from times) before and after; the refusal codes of the 135 invalid
  fixtures are unchanged.

### Fixed: the notebook output is no longer flooded with debug messages

ImageJ TIFFs have a plain-text description, so reading it as OME-XML failed for every image and
logged a debug message with a traceback; and the notebook's own log capture set the package
logger to DEBUG while records still reached the root logger, which Colab prints. Now only an
OME-XML description is parsed (which images are marked is unchanged; a malformed one logs one
debug line without a traceback), and while the capture is attached the package's DEBUG records
go to the "Technical details" panel only, with WARNING and above still reaching the root handlers.

### Notebook redesign 5: seven steps, what the files hold first

Owner's test of the first redesign (10 November 2026), items (o), (p) and (q). The shipped
notebook has 7 steps instead of 12, in the owner's order: **Images → Axes → Channels → Masks →
Design → Check and save → Run**. For the same answers the published `morphobricks.toml`,
`experiment_design.csv`, `plane_histograms.csv`, `calibration.csv`, the mask files and the
manifest (but for its time and paths) are byte-identical to before; the Spec behaviour is
unchanged.

- **Axes holds the image type** (what the channel dimension holds: separate stains or markers,
  or colour), in the pattern of the pixel size (`notebook_image_type_line.ImageTypeLine`): one
  line for all folders, pre-filled from what the image headers say and **recorded only by the
  click Use for all folders**; **Set per folder…** holds each folder's row as before; when the
  headers differ nothing is pre-filled, the line says how many folders say what, and the
  per-folder part opens. Folders answered differently are said at once with the refusal that
  follows (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`); colour pictures beside separate-channel
  images are still refused at the axes. Replacing answers already given asks first. The step is
  done once the roles are confirmed and every folder's image type is answered.
- **Channels** is *Stains* and *Tag channels* on one page: name the stains, then tag.
- **Masks** holds the masks the check paired (with **Check the masks**, moved from step 1),
  what each mask type is, and **Describe the masks**. The mask step reads the masks a run
  recorded, so it stays greyed out, with its reason, until a run exists; after such a run the
  run step says to come back for it. `A_MASK_UNCHECKED` is unchanged.
- **Design** is *Conditions*, *Replicates* and *Compared against* in one grid
  (`notebook_design_step`): conditions down, biological repeats across, each cell the folder
  of that repeat, and what each condition is compared against in the last column. The names
  are the folder names, folders of the same name are one repeat, and "no comparison" is shown
  for every condition: all proposals. **Looks right: confirm the design** adopts every ID as
  shown (all or none, each refusal listed, as *Yes, use these IDs*) and records "no
  comparison" where nothing else was chosen. A name that cannot be proposed blocks the click
  with its reason and opens **Edit names or pairing…**, which holds the earlier rows.
  *Check and save* waits for the click and says so. The grid is updated in place.
- **Check and save** lists at most eight missing answers at once; the others are one click
  away (`notebook_check_view.TODO_SHOWN`). Every one is still listed.
- Smaller: the tiles of counts are one line of text in the stepper; mask pictures are
  smaller; once the axes are confirmed the tick box and the "roles are valid" line make way
  for the confirmation. Messages name the new steps (*Channels*, *Design*, *Axes*).
- The notebook's Markdown cell and the user guide §4 describe the seven steps (the stale
  card-by-card text of §4 is removed). `RELEASE_REF` and the code cells are unchanged.
- **For bricks that embed the pages:** `welcome`, `folder_step`, `axis_step`, `channels_step`,
  `masks_step`, `check_save_step`, `run_step`, `results_step` and the public methods are
  unchanged (`tests/test_embedding_api.py` is untouched). Texts that changed on the stacked
  pages too: the masks' "Before you run" items end in "(Masks)" instead of "(step 1)" /
  "(step 1, Masks)"; the mask step's hint reads "Available after a run that recorded
  masks: …"; its help paragraph starts with what it is needed for; a mask question without
  labels says "declare them on Channels"; the missing-answer lines end in "(Channels)",
  "(Design)" and "(Axes)".

### Notebook redesign 4: one column, less on screen; Compare groups in the run step

Owner test of v0.5.0 (10 November 2026), items (a) and (b), and the owner's test of the first
redesign the same day, items (m) and (n): "simple and minimalistic"; no box that scrolls inside
the page; always one column. Layout only: no answer, check, refusal, draft, description or run
output changes.

- **One column, and the page scrolls as a whole.** Nothing in a step scrolls on its own (no
  fixed-height step body, no table or file list with its own scroll bar), and no cards, panels
  or columns sit side by side. A step is short because it says less: its explanation is folded
  under **About this step**, a card's help paragraph is one line that opens when pointed at,
  details are collapsed panels, and cards, tiles, tables, buttons and pictures are denser. The
  strip is one row; a step's title and purpose are one line.
- **Images:** one *Folders* card with three labelled rows (images, masks, output); **Scan the
  folders**, what it found, then **Looks right: read all image headers**, one under the other.
  The scan shows the conditions in a short table (every folder under *All N folders*). After
  the check the scan makes way for the result, and the pictures per folder, the check report
  and *Exclude images* are collapsed panels.
- **The quick scan shows every channel of its one image side by side** across the page, each
  with its own contrast and its `c=` index, when that image's header names a channel axis
  (`header_preview.header_channels`): up to six, and with seven or more it shows six and says
  "6 of N channels shown". Display only, read from that one image; a header that names no
  channel axis gets the one picture as before (no channel is guessed from the shape).
- **Axes:** one row per dimension (what the file has, its role, what the role does), then the
  example, then the pixel size, one under the other. A refusal of the roles is one sentence
  with *Files and what to do* on demand (`notebook_render.issues_brief_html`), e.g. "Error ·
  different channel counts: The images have different numbers of channels: 3 channels (10
  images), 4 channels (4 images)."
- **Run:** *Before you run* is shown only while something is missing; *Settings and mode* and
  *What will happen* are collapsed; after a run the intensity checks and plots, **Compare
  groups** and the report are collapsed panels.
- **Compare groups replaces the optional statistics page** in the shipped notebook: the
  grouping, the percentiles, the pooled statistics and the distribution plot of the table this
  run wrote. There is no table to choose and the intensity checks are not repeated.
  `results_step()` after `steps()` returns an empty hidden box, so the shipped notebook's cell
  needs no change; called without `steps()` it is the page it was.
- **`welcome()` is one line** (name, version, "the notebook is ready"); the *What next?* boxes
  are not shown in the stepper.
- The stacked pages other bricks embed (`folder_step`, `axis_step`) get the one-column axes
  layout (roles, example, then the named-axis copies card); nothing else changes for them.

### Notebook redesign 3: the axes step shows the data as the roles read it; pixel size in one line

Owner test of v0.5.0 (10 November 2026), items (e) and (f). The shipped notebook has 12 steps:
*Pixel sizes* is part of *Axes*.

- **An example of one image as the chosen roles read it**, drawn by the folder check itself and
  redrawn whenever a role changes (`axis_example.example_rows`, `notebook_plots.example_png`):
  one tile per channel labelled `c=…` (six evenly spread beyond six), a few time points
  `t=…` or depth slices `z=…`, or the single plane, each with its height and width and its
  true proportions, so a wrong role looks wrong. The image and the other planes are under
  **Another image, or other planes**. **Show preview** is gone (its button is hidden and still
  works for the bricks that click it). The planes are read as before: with the roles being
  edited, only the image as the folder check read it, labelled *not confirmed yet*.
- **The confirmation is unchanged and explicit.** The roles are confirmed by **Yes, the example
  looks right** and **Confirm axis roles**, or by the one-click **Confirm these axes** under the
  same conditions as before (owner decision Q3); nothing is confirmed without the click. The
  role boxes and the example are always shown; the *Look closer, or change the roles* fold and
  the separate *Suggested axes* card are gone.
- **Pixel size in one line, with the axes** (`pixel_size_summary`): "Pixel size: 0.108 × 0.108
  µm (from the headers, same in all 270 images)". When nothing gives a size, one input states
  it for the whole experiment (**Use for all images**: the user's explicit statement, written
  to `calibration.csv` for `.` as the `calibrate` command does, replacing other X and Y
  statements; Z statements are kept). When it would remove or replace a statement, or a size
  the images have from their headers or an earlier statement, it first lists them and writes
  only after **Replace them**; it refuses if `calibration.csv` changed since. When the images do not agree the line says so with the
  counts and folders ("Headers disagree: 0.108 × 0.108 µm in 180 images, 0.216 × 0.216 µm in
  90 (Condition_2/Biological_repeat_2)") and **Set per imaging unit…** opens: the size of each
  folder and the form to state one for a folder or an image. Nothing is chosen silently: each
  image is recorded with its header's size until the user states another, and a stated size
  that differs from a header is still warned about (`calibration_differs_from_header`). The
  rules of `calibration.csv` and what the manifest records per image are unchanged; the
  experiment description holds no pixel size (Spec experiment-v1).
- Texts of the notebook no longer carry step numbers after step 3 ("the run can start", "on
  Image type"), so they stay right when steps merge.

### Notebook redesign 2: progress for every wait, and a quick scan before the headers

Owner test of v0.5.0 (10 November 2026), items (c) and (d).

- **Every wait shows what is done of the total, the item being read, the time elapsed and,
  once it can be measured, the time left** (`notebook_progress.Wait`, `progress_html`,
  `time_left`): the folder walk ("Listing the folders: 14 so far"), the image headers
  ("Reading image headers: 34 of 120, CTRL/rep1/a.tif"), the mask headers, the check report,
  the pictures per folder, **Check the masks**, the run, the mask step, the named-axis copies
  and the statistics (their stage of four). "Checking the folders and image headers…" is gone.
  The time left is said only after one item and one second; uncounted work shows the elapsed
  time alone.
- **Progress callbacks from the readers.** `discover_experiment(..., progress=)` is called with
  each folder before it is listed; `masks.find_masks(..., progress=)` and
  `run.preflight.remasked(..., progress)` before each mask header; `preflight`'s `progress`
  now also reports `("folders", 0, 1, folder)` and `("masks", done, total, mask_path)`. The
  first and last call of each phase, and every result, are unchanged.
- **Quick scan first (the shipped notebook's first step).** **Scan the folders** walks the
  folders only (the folder check's own walk; no image header is read), shows every folder with
  its labels and image count, and opens one image chosen at random, with its path and seed, for
  looking only (drawn from that file's header by the rules of the folder pictures). Nothing of
  the scan is kept. The folder check is then the explicit click **Looks right: read all image
  headers**; it is disabled, with a line saying why, until the folders are scanned as they are
  typed now, so changing a folder, the output or masks folder or the exclusions asks for a new
  scan. `folder_step()` for other bricks is unchanged: **Check folder**, one click.
- `is_tiff_name`, `is_system_name`, `TIFF_SUFFIXES` and `SYSTEM_NAMES` moved from `discovery`
  to `image_names` (the functions are still importable from `discovery`), keeping
  `discovery.py` under the 600-line rule (its baseline entry is gone).

### Notebook redesign 1: fixes from the owner's test of v0.5.0 (10 November 2026)

- **Lists of files in a message draw no empty bullets.** `notebook_style.path_list` returns
  plain lines in a box (scrolling above about ten lines) instead of a nested list, and a status
  card joins a list of paths to the line before it. The same paths are shown, folded behind
  "Show N more" as before.
- **"Is compared against" keeps its dropdown.** Choosing an option rebuilt every dropdown of the
  card (twice), so the control vanished while the answer was saved. The rows are now built once
  per set of conditions and updated in place; the answer, its refusal and the saved draft are
  unchanged. Measured on 28 images of 2048 x 2048: 0.58 s to 0.35 s per choice (the rest is the
  refresh of the other pages).
- **Every disabled action says what blocks it, in a visible line beside it**
  (`notebook_render.blocked_line`): *Confirm axis roles* (the axis error by name, the preview
  not drawn, the preview not ticked), *Yes, the preview looks right*, *Compute histograms*,
  *Yes, save the experiment description*, *Make named-axis copies* and its roles question, and
  the stains confirmation. Nothing about when an action is allowed changed. Roles that are not
  a mapping at all (two X) now also disable *Confirm axis roles* at once.
### Normalization pinned at v0.4.0 (#262)

- **`morphobricks-normalization` moves from v0.3.4 to v0.4.0** (tag `c952263`). It is
  breaking for the table: `PlaneRecord.position_id` is required and keyword-only, a blank
  `position_id` in a CSV row is refused with `CsvFormatError`, and tables of schema versions
  1 to 3 are refused. On valid inputs its output is bit-identical, so `plane_histograms.csv` is
  unchanged byte for byte.
- A table without position identifiers is no longer filled in without reading: the reader
  refuses it and the run rebuilds every row ("the earlier histogram table could not be read").
  The dead fill-in in `run/steps.py` is removed, and `run/rows.py` takes `position: str`.
- Tests build every `PlaneRecord` with `position_id=`; the README example does too. The
  `RELEASE_REF` install still pins v0.3.4 and is unchanged (the v0.5.1 release moves it).

### The notebook has three code cells: install, mount Google Drive, run

Owner request of 10 November 2026, as in the lab's ZeroCostDL4Mic and NucleiSky notebooks. The
single code cell of `notebooks/MorphoBricks_Preprocessing.ipynb` is split into three, each under
a Markdown heading that explains it; what the cells do together is unchanged (`RELEASE_REF`,
the install target and `PreprocessingNotebook(describe=True)` stay as they were).

- **1. Install MorphoBricks preprocessing**: the pinned install with its extras, the version
  report and `SETUP_RECORD`, as before; it no longer mounts Drive. Running it again installs
  nothing that is already there; no restart is requested.
- **2. Mount Google Drive**: mounts Drive on Colab (the same refusal when the mount fails); in
  JupyterLab or LabConstrictor it prints a one-line note and does nothing.
- **3. Run preprocessing**: shows the app. Run before cell 1 it stops with "run cell 1 (Install
  MorphoBricks preprocessing) first", not an `ImportError`; on Colab without Drive at
  `/content/drive/MyDrive` it stops naming cell 2. It never runs an earlier cell.
- Tests: exactly these three cells in order and each one's part (`test_notebook_file.py`), the
  cells out of order and cell 1 run twice (`test_notebook_setup.py`), and the notebook in a
  real kernel with and without a faked `google.colab`, and cell 3 alone.

### PP-C: every run is described; undescribed runs and their compatibility code removed

No backward compatibility before the first pipeline release (owner policy of 10 November 2026,
MorphoBricks-Spec ADR 0002 AR10 and AR11, Stage 2 plan §0.1 and §0.2). **Breaking.**

- **Every run needs a published experiment description.** `run_experiment`,
  `prepare_mask_step`, the command line's `check`, `run` and `masks`, and `RunInputs.open` refuse
  an output folder without `morphobricks.toml` with the one code `A_DESCRIPTION_REQUIRED`
  (owner ruling 1), before anything is read or written, naming the fix: the notebook's describe
  steps (*Check and save*), or the command line's `describe` to see what is open. The refusal
  comes before the recorded run or any image header is read (also for an output folder inside
  the experiment or the masks, which is said beside it) and, on the command line, before
  `--log` is opened or `--remove-stale-lock` applied. New:
  `required_description` (`is_published`, `description_required_issue`, `undescribed_issues`) and
  `DescriptionRequiredError` (a `RunInputsError`, exported). Contract §0.
- **Removed: the undescribed ("v0.4") run.** Its `NO_DESCRIPTION` warning; the
  `with_description` argument of `preflight`, `remasked` and `masks.find_masks` and
  `run.preflight.description_in_use` (the name refusals `R_FOLDER_NOT_NFC` and
  `R_MASK_TYPE_NAME_INVALID` always apply); the `None` answers of `RunInputs.description()`,
  `section_digests()`, `images_without_header_channel_names()`, `references()` and
  `mask_semantics()`; `make_clean_run`'s undescribed run (below).
- **Removed: `experiment_design.csv` as an input to grouping.** `run_experiment(design=...)`,
  `run --design FILE`, the `design` command (`cli_design.py`), `run.design_file`
  (`write_design_template`, `write_design`, `edit_design`, `design_for_run`), `check`'s design
  template (`run.write_check_outputs`, `CheckOutputs`; `write_check_report` stays),
  `recorded.design_change` and `planned_changes(design=...)`, and the notebook's writes and reads
  of the file. The run now derives the design from the published description
  (`design_derive.derive_design`) and writes it with the table (`experiment_design_sha256` in
  the manifest): an output only, for every run. Stays until SWEEP-PP: the lenient reader
  `read_experiment_design` (only the one-way draft migration `migrate_legacy_design` uses it),
  `ExperimentDesign`/`default_design`/`apply_design_edit` behind the notebook's pairing card
  (owner answer 4), and the strict `read_confirmed_design`/`RunInputs.design` until CellPatcher
  and MorphoFeature read `repeat_group` from the description (owner answer 3).
- **Identities.** No identity is taken from a folder name in place of the description: the
  run's grouping comes from the description's repeats. `position_id` stays the image file stem,
  always together with the canonical condition, repeat and technical-repeat IDs (owner ruling 2;
  no change).
- **Run manifest: version `"4"` only** (owner ruling 16). Every run writes version 4 (with
  `experiment_description`; content hashes exactly when `verify_content`), and only version 4
  is read: `"1"`, `"2"`, `"3"` (and any later version) are refused with "Run preprocessing
  again", never converted; the next run reads every image again. Removed:
  `MANIFEST_VERSION = "2"`, `STRICT_MANIFEST_VERSION`, `DESCRIBED_MANIFEST_VERSION`,
  `LEGACY_MANIFEST_VERSION`, `version_for`, the `manifest_before_v040` source issue and the
  version-1 branches of row reuse, recorded inputs and `RunInputs`. The tolerant reading of
  version-1 file fields (`manifest_fields`' `strict=False`) goes in SWEEP-PP.
- **Notebook: always described.** `PreprocessingNotebook` has no `describe` argument and every
  `_describe` branch is gone: the labels toggle and the global *Image type* card are never
  shown (the type comes from the saved description), and the design card no longer reads or
  writes `experiment_design.csv` (its undescribed `_open_design`, `_save_design`,
  `_design_load_note`, `_refresh_design_status`, `_design_pending` and the check's design
  template are removed). The widgets of the retired cards stay until SWEEP-PP. The embedding
  API keeps `folder_step`, `axis_step`, `run_step` and `show_design`; an embedding brick must
  now let the user describe and save before the run (below). **The shipped notebook is
  unchanged** until the v0.5.1 release: it installs `RELEASE_REF` (v0.5.0, `fd7afd3`) and calls
  that code's `PreprocessingNotebook(describe=True)`; the release PR moves `RELEASE_REF` and the
  call to `PreprocessingNotebook()` together (`test_notebook_file.RELEASE_CALLS`, the release
  check list).
- **Refusal texts.** `design_not_confirmed`, `repeat_group_conflict` and
  `repeat_missing_conditions` name the notebook's describe steps / *Replicates* page and
  *Check and save*, not the removed `design` command or an edit of `experiment_design.csv`.
- **`testing.make_clean_run` makes a described run.** Same tree and FOV keys as before
  (`ctrl`/`drug`, `rep1`, `a`/`b`); it publishes `testing.clean_description(...)` (channels
  `ch1`..`chN`, one `instances` mask per mask type, `design=True` makes `drug` reference
  `ctrl`), writes the derived `experiment_design.csv` every time, and runs the mask step when
  there are masks, so every mask is `checked`. New: `testing_described.publish_and_run`.
- **Tests.** The undescribed-run tests now run described trees (`tests/described_tree.py`:
  `run_described`, `main_described`, `describe_tree`, the description the user would confirm
  for a tree the test wrote, every proposal accepted; never part of the package). Deleted as
  undescribed- or legacy-only: `test_parity_v0_4_0.py` and `parity_datasets.py`,
  `test_removed_in_v040.py`, `test_design_command.py`, `test_strict_manifest.py` and
  `test_described_manifest_version.py` (replaced by `test_manifest_version.py`),
  `released_code.py`, `tests/data/rc4_run_manifest.json` and `make_rc4_manifest.py`, and the
  single tests of other files that checked only undescribed or legacy behaviour (listed in the
  pull request). Kept as science goldens and renamed (owner ruling 6):
  `test_schema_v2_equivalence.py` is `test_histogram_goldens.py` (`histogram_goldens.py`,
  `tests/data/golden_*`, `make_histogram_goldens.py`), its version-2 manifest test deleted. CI
  no longer fetches the whole history (`fetch-depth: 0` was only for the old-code runs).

**Downstream** (each brick is unaffected until its pin moves past this change): every brick's
test runs must be described (`make_clean_run` does it; a direct `run_experiment` call needs a
published `morphobricks.toml` first), `run_experiment(design=...)` and the `describe` argument
of `PreprocessingNotebook` are gone, and a run written by v0.5.0 or earlier is refused until it
is run again.

### PP-0: `RunInputs.resolve_request`, the shared request resolver (#256)

Resolver contract version 1 (`RESOLVER_VERSION = 1`; MorphoBricks-Spec ADR 0002 AR1-AR11,
contract §9.1 and §16). **API additions only.**

- **One interpreter of a described run for every analysis route** (a brick's direct run and a
  run through MorphoFeature alike). A `Request` (canonical channel IDs; masks by ID with a role,
  `objects` or `region`, and, for a `binary` mask used as objects, the explicit
  `binary_mask_policy`; `plane` or `volume`; the consumer's `Capabilities`, `rgb_support` and
  `volume_support`, both False by default; the explicit `device`, `cpu` or `cuda`) resolves to
  an immutable, picklable `ResolvedRequest`: one `FovSelection` per position with the C index of
  every requested channel **in that image**, the masks as `MaskSelection`s, the planes to read
  and the canonical IDs beside the unchanged key; every applicable refusal at once
  (`A_SCOPE_INCOMPLETE` "present in k of n acquisitions", `A_MASK_UNCHECKED` "k of n files",
  `A_MASK_NOT_INSTANCES`, `A_RGB_NOT_SUPPORTED`, and the contract's own
  `A_VOLUME_NOT_SUPPORTED`); the coverage of every biological repeat per channel and mask
  (`full`, `partial`, `unavailable`), refused or not; and the `Provenance` (the resolver
  version, the description's SHA-256 and section digests as the manifest recorded them, and the
  request with its device). A refused request selects nothing; `require()` raises the first
  refusal's error class with every refusal in its text.
- **It only classifies.** It reads the manifest, the published description (checked against
  the run's SHA-256) and `mask_representation.json`; it reads no pixel, runs no kernel, writes
  nothing, converts no mask (a recorded policy comes back as `MaskSelection.conversion` for the
  route's shared labeller), checks only the device's spelling (the consumer refuses `cuda`
  without a GPU) and imports no brick, CellPatcher or provider module, directly or through the
  package (tested in a fresh interpreter). A malformed request is a `ValueError`: an ID twice;
  an unknown role, policy, plane kind or device; a policy on a mask that is not `binary` or in a
  `region` role; channels or masks not a tuple (of `str` IDs, of `MaskRequest`), or a capability
  that is not a `bool` (the request is recorded as given, so it must be immutable).
- **Every run it sees is described** (AR10): a run without `morphobricks.toml` is refused by
  `RunInputs.open` with `A_DESCRIPTION_REQUIRED` (PP-C), so the resolver has no undescribed
  branch.
- `FovIdentity` gains the unit's `image_type`; `Fov` is unchanged. New exports:
  `RESOLVER_VERSION`, `Request`, `MaskRequest`, `Capabilities`, `ResolvedRequest`,
  `FovSelection`, `MaskSelection`, `PlaneSelection`, `Refusal`, `RepeatCoverage`, `Provenance`,
  `VolumeNotSupportedError`. Suite: `tests/test_spec_resolve_request.py`, a Spec module
  (`spec_gate.EXPECTED_MODULES`).

### PP-1: `Fov.image_type` per position, the partial-mask test helper, the pinned surface

Stage 2 plan row PP-1 (MorphoBricks-Spec ADR 0002 AR8, contract §9.1 and §16). **Breaking** for a
reader of `RunInputs.image_type()`.

- **`Fov.image_type`: each position's declared type.** `"rgb"` or `"channels"` (a unit that
  declares no `image_type`, experiment-v1 §4.4b), from the published description only, never
  from a header, and never None on a `Fov` of `fovs()`. One source: `FovIdentity.image_type`
  (`fov_identity.declared_image_type`), which `Fov` and the resolver's `FovSelection` both carry,
  so the two always agree; `resolve_request` reads the position's `Fov.image_type` instead of
  looking the unit up again. `FovIdentity.image_type` and `FovSelection.image_type` are now `str`
  (`"channels"` where PP-0 gave None; resolver contract still version 1, unreleased before
  v0.5.1); `run_inputs_request.CHANNELS` and `IMAGE_TYPES` name the two values.
- **Removed: `RunInputs.image_type()`.** It returned the manifest's run-level `image_type` (the
  command line's review, null on every described run), a run-wide value that would hide a
  unit's own type. Read `Fov.image_type` (or `FovSelection.image_type`). The manifest field
  stays as a record. Downstream: CellPatcher reads `inputs.image_type()` today
  (`run_open.py`, `normalization.py`, `notebook_session.py`); its v0.5.1 pin (CP-4) moves to
  `Fov.image_type`.
- **`make_described_run(..., masks=IDS, mask_images=PATHS)`** writes the masks of `IDS` for the
  named images only (relative paths, as the new `testing.described_images(description)` lists
  them), so a run with partial masks, such as Spec `v09` with `Nuclei` on 2 of 6 images, is
  built as a real run; `None` (the default) is every image, as before. Explicit only: nothing
  is chosen at random; a path outside the tree, an empty subset, a single text or a subset
  without masks is a `ValueError` before anything is written. `write_described_tree` takes the
  same `mask_images`.
- **The mask step's status file is parsed once per content.** `read_checked` still reads
  `mask_representation.json` on every call but reuses the parse of the same bytes
  (`lru_cache` keyed by the bytes, as `description_consume` already does for the description),
  so the result is the one an uncached read gives and a rewritten file is parsed again;
  `RunInputs` holds no memo and pickles as before. Measured on a 10,000-position `v09` run with
  `Nuclei` masks (one machine, best of runs): `mask_check_status` for 1,000 positions 6.6 s
  before, 0.85 s after, the same 1,000 answers and the same `resolve_request` result. The
  description itself was already parsed once per content (`description_consume`), so it needed
  no memo. Left as found (a later item): `resolve_request` takes about 3 s on that run and
  `mask_check_status` for all 10,000 positions about 12 s, both from linear scans per file
  (`file_status` over the status file's list, `_mask_entry` over the manifest's), not from
  reading the description.
- **The pinned surface.** `tests/test_brick_api_surface.py` pins the names, fields, types and
  signatures the bricks use (`RunInputs`, `Fov`, the resolver records, `resolve_request`,
  `make_described_run`, `make_clean_run`, `described_images`, `RESOLVER_VERSION`); contract
  §9.1 lists them. New Spec module `tests/test_spec_fov_image_type.py` (`v28` rgb on every
  position; `v13`, `v01` channels; `v29`'s two units through the identity; `v09` on 2 of 6
  through the helper equal to PP-0's hand-built tree), in `spec_gate.EXPECTED_MODULES`; PP-0's
  `v09` test now uses the helper.

### PP-2: lab-tool links, recorded in the run manifest only

Stage 2 plan row PP-2 (owner decision of 9 November 2026; MorphoBricks-Spec experiment-v1 §9.3,
conformance plan §2 "Provenance" row, its lab-tool-links part checked at the Stage 2 gate per
ADR 0001 GS1; contract §9). **API and CLI additions only.**

- **`run --lab-links FILE`**: a UTF-8 JSON object with exactly `repository_url`, `commit` and
  `experiment_path` (non-empty text, nothing trimmed; `commit` a full lowercase SHA of 40 or 64
  hexadecimal characters) and optionally `repeat_codes` (each lab-tool repeat code, such as
  `R001`, to a canonical biological repeat ID). An unknown key, a missing one, a value of
  another type, an empty value, outer whitespace or a control character, or a key given twice
  in one object is refused before anything is read (`lab_links_invalid`). So is a
  `repository_url` holding a credential (`user:password@` in any form, or a user name before
  `@` outside an SSH remote: `https://TOKEN@host/...`), a query string or a fragment; the
  refusal does not repeat the URL, and a credential is never written to the manifest
  (coordinator decision on PR #264; `git@host:lab/db.git` is kept). API:
  `run_experiment(mode=RunMode(lab_links=...))` with `LabLinks` or `read_lab_links` (new
  exports `LabLinks`, `LabLinksError`, `read_lab_links`; `RunMode` gains `lab_links`, because
  `run_experiment` is at its parameter limit).
- **Repeat codes need the user's confirmation** (`--confirm-repeat-codes`;
  `LabLinks(repeat_codes_confirmed=True)`, `read_lab_links(confirmed=True)`), never read from
  the file: equal strings are not evidence (§9.3). The run prints each pair. A confirmed
  mapping must name every biological repeat of the published description exactly once and no
  other ID, compared exactly. Run errors, reported together before any pixel is read:
  `lab_links_repeat_codes_not_confirmed`, `lab_links_repeat_unknown`, `lab_links_repeat_twice`,
  `lab_links_repeat_missing`.
- **Recorded verbatim in `run_manifest.json` under `lab_links` only** (left out without links,
  so such a manifest is byte for byte as before; the manifest version stays 4). Never in
  `morphobricks.toml` (`i99` stays `E_FORBIDDEN_FIELD`), and in no section digest, description
  SHA-256, row or staging key, mask-step check, design, table or report: the manifest's own
  SHA-256 is the only other value that changes (the report records it). Not a recorded input:
  a later run not given links records none.
- **No notebook input**: neither the Spec nor the plan asks for one; the CLI and the API only.
- New Spec module `tests/test_spec_lab_links.py` (`v03`, `v08`, `i99`; in
  `spec_gate.EXPECTED_MODULES`): the same run with, without and with changed links, in
  `restart` and `full` mode, publishes the same files apart from the links block, reuses every
  row, and keeps the four section digests, the description SHA-256, every row key, the
  resolver's provenance and the mask step's check; unconfirmed, unknown, missing and
  wrong-case repeat codes are refused; `i99` is still refused with links given. The input's
  own checks and the CLI: `tests/test_lab_links.py`.

### SWEEP-PP: the remaining compatibility code removed

The obsolete-code sweep of this repository (MorphoFeature `docs/restart/designs/obsolete-code-inventory-2026-11-10.md`
§1 and §12, Stage 2 plan §3.7; owner policy of 10 November 2026, Spec ADR 0002 AR10). What PP-C
already removed is not repeated here. **Breaking** where it says so.

- **Tests: the frozen clock without the `notebook` extra** (#262). `tests/frozen_clock.py`
  skips a module whose import fails only because ipywidgets or matplotlib is missing (any
  other import error is raised), so a plain `pip install -e '.[dev]'` passes the frozen-clock
  tests (`tests/test_frozen_clock_extras.py`).

- **Removed: `GroupSummary.plane_count`** (inventory PP-07), the deprecated alias of
  `channel_histogram_count` from before #104; use `xyc_plane_count` (XYC planes) or
  `channel_histogram_count` (channel histograms pooled). No caller in the nine repositories.

- **Removed: `source_fingerprint`** (inventory PP-08, owner answer 7) from `inventory`, its
  re-export from `manifest` and the package's top level. It was kept "for callers" that compared
  size and modification time only; no source caller in the nine repositories. Use
  `inventory.source_signature` (size, modification time and the OME-Zarr inventory digest).

- **Conversion record: version 3 only** (inventory PP-06). **Breaking.** A
  `.morphobricks-conversion.json` of any other version (2 was still read as a tree without a
  projection; 1 had its own message) is refused by `convert`, the run's `review_conversion` and
  `RunInputs` with `conversion_record_unreadable`, naming its version and the fix: convert the
  originals again into a new folder. The record's and each entry's `projection` key is required
  (version 3 always writes it). Removed: `_READABLE_VERSIONS`, `_OLD_VERSIONS` and the "version 2
  cannot hold a projection" check.

- **Run manifest: nothing read leniently** (inventory PP-05, owner ruling 16). **Breaking** for a
  hand-edited or truncated manifest only (version 4 always writes these keys). Removed: the
  `strict` argument of `manifest_fields.recorded_position_id` (version-1 entries kept any value,
  or None), the `strict` branches of the file-entry reader and writer, and the defaults for
  absent keys: a file entry needs `position_id`, `roles`, `axes_from`, `pixel_sizes`,
  `singleton_roles`, `channel_names`, `significant_bits`, `read_in_blocks` and
  `channel_names_trimmed`, the settings `histogram` and `verify_content`; a manifest without
  one is refused (`ManifestFormatError`). `recorded_sizes.sizes_from_data` refuses an absent
  list (also in a conversion record). `check_sources` no longer has the
  `position_id_not_recorded` issue (an entry without a position is `identity_differs`) and no
  longer resolves roles from the image header for an entry without them (it fits no axes,
  `axis_mapping_mismatch`).

- **Docs: `docs/migration-0.3-to-0.4.md` removed** (inventory PP-10): no run of v0.3 or v0.4 is
  read any more. README, user guide and this file no longer point to it. (The rest of PP-10, the
  v0.4.0 parity tests, `test_removed_in_v040.py`, `released_code.py` and the CI's full-history
  fetch, went in PP-C; `test_schema_v2_equivalence.py` was renamed `test_histogram_goldens.py`
  there.)

- **`experiment_design.csv`: an output only, nothing reads it back; the notebook's pairing card
  rebuilt on the draft** (inventory PP-02, owner answers 3 and 4; Spec ADR 0002 AR11 (3)).
  **Breaking.** Removed: `read_confirmed_design`, `ConfirmedDesign`, `DesignCheckError` (its
  codes `missing_experiment_design`, `unreadable_experiment_design`,
  `changed_experiment_design`), `RunInputs.design()`, the lenient `read_experiment_design`,
  `load_design`, `DesignChanges`, `default_design`, the editor model `ExperimentDesign` (its
  `with_group`, `with_confirmed`, `with_control`, `dated`), `design_edit.py`
  (`DesignEdit`, `DesignEditError`, `apply_design_edit`, `parse_repeat_group`), and the unused
  `report.design_summary`/`design_table`. The derived rows are now a read-only `DesignTable`
  (`design.py`): the run's check against the folders (`reconcile_design`, which returns the
  rows only; `design_issues`), `write_experiment_design`, `DESIGN_COLUMNS`, `design_derive`
  and the manifest's `experiment_design_sha256` stay, and `RunInputs.open` still checks the
  file's SHA-256. `parse_design_bytes` (strict) stays for the draft's experiment-v1 §7
  migration of a legacy file. A brick takes the repeat groups from the description
  (`Fov.repeat_group`, `resolve_request`). *Check and save* compares the candidate's derived
  rows with those of the published description, not with the file in the output folder
  (`check_candidate` lost its `output` argument). **Notebook:** the pairing card shows one row
  per folder of the draft's base, with the repeat it is paired with
  (`PreprocessingNotebook.pairing`, replacing `.design`); a change is a draft answer at once.
  Removed with the retired card parts: the hidden comparability questions
  (`group_confirmations`, `groups_box`), the hidden control boxes (`controls_box`,
  `control_checks`, `_sync_controls`), the *Change the experiment design* button, and the dead
  `_design_pending`/`_design_items`/`_design_confirmed` gates. The shipped notebook file is
  unchanged (it installs its `RELEASE_REF`). **Downstream** (pins hold until moved):
  CellPatcher (`normalization.py`, `config.py`, `setting_checks.py`, `file_runs.py`, CP-1) and
  MorphoFeature (`experiment_design.py`, `fits.py`, MF-4) must read `repeat_group` from the
  description before their pin passes this change.

## 0.5.0 - 2026-11-09

Stage 1 of the experiment description (MorphoBricks-Spec experiment-v1, pinned at `1bed024`):
the reader, the canonical writer, publication, reconciliation, the described run, semantic
`RunInputs` and the notebook that writes `morphobricks.toml`. Runs without a description keep
the v0.4.0 behaviour (with a warning). The release step: the version is 0.5.0, the notebook
installs `v0.5.0` (its `RELEASE_REF` is the release-preparation commit), and the Gate G1 record
of this release candidate is in `docs/conformance.md`. The normalization brick stays pinned at
v0.3.4. It also carries the audit batches 33, 34a and 34b (#254, #255) and their
pre-release follow-ups (#257).

- **Fixed (final review of the release candidate): two confirmations the user did not give.**
  (1) *A header refusal lifted by an answer about another cell.* Tagging any channel of any
  folder recomputed every label's `header_names` from every saved tag, so after images were
  rewritten with other header names (for example two channels swapped) the
  `R_HEADER_CONTRADICTION` of folders the user had not tagged again vanished, *Check and save*
  said the images agree and the run wrote the table. Now a tag confirms the header name of the
  cell tagged, and nothing else: names no tagged cell has any more are dropped, and a name is
  added only for the cells of that answer. The refusal stays until the channel it names is
  tagged again. (2) *A "same way?" kept for other folders or another layout in a draft.* With
  nothing published yet, the answer saved in `morphobricks.draft.json` was kept when a folder
  joined or left the replicate before the next folder check, and when a tag or an image type
  changed after it, and it was published as the user's confirmation. Now it is asked again in
  both cases, as it already was against a published file (experiment-v1 §10); the names card
  says which replicate is asked again, and a replicate tagged back to the layout it was
  answered for keeps its answer.
- **Fixed: `R_FOLDER_NOT_NFC` and `R_MASK_TYPE_NAME_INVALID` on the production paths
  (conformance P21, P29).** They were raised only by `preflight(..., with_description=True)`,
  which no production caller passed, so a run with a published `morphobricks.toml` refused a
  decomposed folder only as `R_UNIT_NOT_DECLARED`, and the mask types `NA`, ` cells` and a
  decomposed name only as `R_MASK_TYPE_NOT_DECLARED`. Now `run_experiment`, the mask step
  (`prepare_mask_step`, the command line's `masks`) and the command line's `check` and `run`
  pass `with_description` whenever the output folder holds a published description
  (`run.preflight.description_in_use`); the notebook's folder check and its re-pairing of the
  masks also pass it while the user describes the experiment, and *Check and save* is blocked
  while either refusal stands; the command line's `describe` refuses a folder label that is not
  NFC instead of drafting it. Nothing is renamed or normalized. A run, mask step or check
  without a published description is unchanged (owner decision Q1).
- **Pre-release follow-ups to #254 and #255.** A replicate's "prepared and imaged the same
  way?" is asked again when the candidate description changes its layout against the published
  one, as experiment-v1 §10 says ("a unit's ordered channel list", a new or removed unit or
  member, the pairing): at the reopen, and as soon as an answer changes a unit's declared
  channel order, image type or grouping. Only that replicate's `confirmed_on` is taken back;
  every other one is kept byte for byte (§4.4a). Image headers that no longer fit the declared
  channels (`channels_changed`) are the run's refusal (`R_HEADER_CONTRADICTION`), shown at once,
  not a reopening: a header rename fixed by tagging the channel again (its new header name joins
  the channel's `header_names`) keeps the date and saves. Ticking "same way?" for a replicate
  whose layout is as published takes the published date back (§10: "the draft copies it from
  the published file, never from the clock"). *Check and save* runs publication's own
  transition checks (`R_CONFIRMED_ON_CHANGED`, `R_CONFIRMED_ID_CHANGED`, `R_USED_ID_*`) with the
  same re-confirmations, so Save is disabled, with the reason, for a candidate that publication
  would refuse. `describe` (command
  line) reads the image headers (no pixel) when it compares a published description and
  reports a header-only change and the replicate to confirm again, as the notebook does. Save
  stays allowed when the run's checks would refuse (owner decision, 2026-11-10); a line beside
  the button says that the run will stop, with each refusal and its code. The step-by-step
  "Yes, the preview looks right" is offered only while a preview of the current roles is shown
  (a preview that fails takes an earlier tick back), as the one-click *Confirm these axes* is.
  The tag pictures (`channel_strip`), their 1:1 crop and the *Images found* picture check the
  bound fingerprint after the read too: a file rewritten during the read is not shown. A unit's
  channel count comes from every image of the unit: images that disagree (or one that cannot be
  read) leave it unknown (`unit_channel_count_unknown`), never the first image's count.
  "The run (step 12) can start" is said only once the run's checks have run and passed; before
  the axis roles are confirmed the screen says to confirm them first. A refusal is not hidden
  behind a missing answer: while answers are missing, *Check and save* says at once that the
  run is blocked by both, the answers and the run's refusal of the saved description (its codes
  and folders), or, before the axis roles are confirmed, the header change the folder check
  found. A plane read across a rewrite is not kept in the preview cache. **API changes:**
  `published_answers.reopened(draft, answers, published)` compares the declared layouts (units
  with their ordered channels and image type); `published_answers.layouts`,
  `published_layouts`, `reasked` and `kept_date`, `run.description_file.transition_refusals`,
  `description_candidate.transition_issue`, and `check_candidate(..., published=,
  confirmations=)` are new; `UnitLayout.counts_agree` and `channel_units.unit_channel_counts`
  are new.

- **Audit batches 33 and 34a: what is published is what was answered, of the image checked.**
  *Yes, these are right* saves exactly the tags a block shows (a hidden proposal is never
  saved), and a unit tagging one label twice is refused before it is saved
  (`E_DUPLICATE_CHANNEL_IN_UNIT`). An unanswered image type is an open question
  (`unit_image_type_unanswered`; "channels" is still published as an absent `image_type`).
  `publish_draft` now requires `channel_counts`, each unit's channel count read through the
  confirmed axis roles: tags saved for another count (`unit_channels_stale`) or a unit without
  a count (`unit_channel_count_unknown`) are refused. The notebook's folder check binds every
  header to its file (`bind_headers=True`); the tag pictures, the Step 1 pictures and the mask
  evidence are drawn only of that revision (masks paired again without a new check are bound
  too, and evidence already read is not shown once its image or mask changed), and the save is
  refused when an image changed since the check. The axis step's preview is not bound yet.
  *Check and save* shows tags saved for another channel count as stale, not as the folder's
  channels. An answer the draft file cannot take (lock, write error) is
  refused and not shown as answered. `make_described_run` refuses a member with no technical
  repeat or fewer images than technical repeats before writing anything. A new record the
  records reader would refuse is never written (`R_RECORDS_FILE_INVALID`), and a run refused
  for its records file reports that code with its `E_RECORDS_*` reasons instead of
  `description_unreadable`. `all_colour` counts a unit only when its tags are exactly R, G, B.
  **API changes:** `publish_draft(..., channel_counts=...)` is a new required keyword;
  `missing_confirmations` and `description_from_draft` take an optional `channel_counts`;
  `header_preview(..., bound=...)` is a new required keyword; `mask_evidence` takes
  `options: StripOptions, bound` in place of `cache, memory_limit`; `Thumbnails` takes the
  check's `header_fingerprints`. A draft saved before this change with no image type reopens
  with the image type asked, never as "channels".
- **Notebook: folder pictures with a 1:1 crop, "Tag like the saved group", colour mask evidence
  (PR 17c).** *Images found* adds a picture of each folder's first image to the labels table,
  from the file header only and display only (`header_preview`, `notebook_folder_previews`):
  drawn only when the header names Y and X ("preview after Axes (step 2)" otherwise), every
  other axis max-projected and named, colour for an RGB header, at most 8 planes and
  4096 x 4096 pixels read per picture (a larger image says so), a read failure written in its
  cell; the check draws the first 12 folders and a button draws the others. A thumbnail
  downscaled more than 2x gets a crop of 128 native pixels where the thumbnail varies most
  (deterministic, topmost then leftmost, with its x/y range; `preview_crop`), in one shared
  tile with **Enlarge** (`notebook_thumb_tile`), also on *Replicates* and *Check and save*.
  On a reopen, a block of new folders with exactly a saved block's header offers
  **Tag like the saved group (…)**: the click writes the same draft bytes as tagging by hand.
  The mask evidence of an RGB folder is drawn on its colour picture.
- **Notebook: unchanged rows fold on reopen (PR 17b-2).** When a saved experiment is reopened, a
  row whose folders are found exactly as saved and whose question is answered folds behind one line
  ("3 unchanged folders, answered as saved") with an **open** toggle: the pairing, the condition,
  replicate and technical-repeat names, the image types, the tag blocks and the replicate blocks of
  *Check and save*. A row with a new folder, a folder whose image count changed, or one whose
  header channels no longer fit the saved channels, stays open and is marked orange ("new since
  saved", "changed since saved"); a row with a warning never folds. Display only
  (`notebook_row_fold`): the answers, the draft, the save and the run are unchanged.
- **Notebook: tags per header block, colour pictures, one-click axes (PR 17b-1).** *Tag channels*
  shows folders whose image headers are identical, exactly (channel count, every raw header name
  present and equal, colour flag), as one block tagged once for all its folders (owner decision Q5),
  with every folder's pictures below for checking; a header lacking a channel name, other names or
  other saved tags keep folders apart, and **Tag this folder on its own** takes one out. A block
  answer writes the same per-folder answers into the draft as tagging one folder at a time (tested on
  the draft bytes). The colour pre-tick is confirmed only on *Image type*; *Tag channels* restates
  it. A colour (RGB) folder is drawn as one colour picture (channel 1 red, 2 green, 3 blue, each with
  its own percentile contrast; display only) on *Tag channels*, *Image type* (which now has a picture
  per folder), the pairing and *Check and save*: `preview_render.colour_composite`,
  `Thumbnails.colour`. The axes step offers complete, unambiguous roles (no axis message, every image
  naming its axes, nothing missing to state) with a preview and one **Confirm these axes** click,
  which records what the two clicks of the role boxes record (owner decision Q3); an unchanged reopen
  offers the earlier run's roles and then opens its next open step. Pixel sizes say *uncalibrated*
  on the chip and in the summary when no physical size is found. Replicate IDs are shown in natural
  order (`rep2` before `rep10`, the folder breaking a tie) in the run plots and legends, the
  replicate blocks, the names rows and the short names: display only. Texts no longer name the old
  steps 1-4 (the results page, the design card, the mask step, the design messages).
- **Described runs with several layouts report `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED` first (#245).**
  The run lists it before the axis review's issues, and the arrangement issues
  (`inconsistent_mapping`, `missing_axes`, `ambiguous_missing_axes`) no longer advise exporting the
  images the same way: they stay errors and say they follow from the layouts. The notebook's axis
  step says that no roles are suggested because the units declare different layouts (fluorescence
  and RGB). A previously blocking input stays blocked; diagnostic codes may change (a described
  run reports the per-type checks and the Spec's codes in place of the global `mixed_dtypes` and
  `inconsistent_dimensions`).
- **Notebook: one step at a time (UX proposal 2026-11-09, PR 17a).** `PreprocessingNotebook.steps()`
  shows the shipped notebook's 13 steps one at a time, with a strip of chips (done green with a tick,
  current blue, to do grey, changed by a reopen orange; a chip opens its step) and Back/Next (Next is
  never blocked: the save and the run still refuse what is missing). The order is the owner's: images
  found, axes, pixel sizes, conditions, replicates (pairing with the replicate and technical-repeat
  names, then the consistency card only when it warns), compared against, image type (its own page;
  the tag grid has no type column there), stains, tag channels, masks, check and save (starting with a
  one-line overview of steps 1-10, each with *change*), run, describe the masks. Pure composition: the
  cards, answers, draft, save and run are unchanged; a reopened experiment opens on its first step
  still to do (the axes, confirmed once per session). The notebook file shows `notebook.steps()` and
  `results_step()`; `folder_step()` and `axis_step()` render as before for embedders. Text: no RGB
  sentence on a described run's axes page, no broken picture before the preview, "same way?" *above*,
  the reader and CSV lines of *Check and save* behind *Details*, "folder" instead of "unit", and the
  steps named by their new numbers. The run page's box plots and curves order the replicates of a
  condition by replicate ID (`rep1` before `rep2`), not by folder name.
- **Re-pin the vendored Spec to 1bed024 (MorphoBricks-Spec PR 16, owner decisions RF1 to RF6);
  `read_records` follows section 4.6.** The Spec now fixes the bytes and values of
  `morphobricks.records.jsonl` and names one refusal, `R_RECORDS_FILE_INVALID`, with the reasons
  `E_RECORDS_ENCODING`, `_NO_FINAL_LF`, `_NOT_JSON_OBJECT`, `_UNKNOWN_TYPE`, `_KEY_SET`, `_KEY_ORDER`,
  `_NON_ASCII_ESCAPED`, `_VALUE` and `_FORM`. `read_records` checked only the key set; it now refuses
  every file the Spec's reference validator refuses (new pure module `records_file`): key order at every
  level, escaped non-ASCII, duplicate keys, impossible dates and counts, upper-case or newline-ended
  SHA-256, an unchanged or empty count record, and any byte that is not the canonical encoding
  (`json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"`, what the writer appends, so every
  file the writer produces is still accepted). `RecordsFileError` now carries `code` and `reasons`.
  The vendored files add `fixtures/records/` (37 goldens) and the reference module `refrecords.py`
  (imported by `refval.py`, also pinned). `tests/test_spec_records_goldens.py` runs every golden
  through `read_records` against the catalogue and the reference validator. A draft saved under the
  previous pin is refused at resume with `spec_commit_mismatch`, as before.
- **Notebook: Step 3 run-page labels (UX proposal 2026-11-09, Q4).** In a described run the intensity
  plots name the channel tabs, titles and tab findings by channel ID (`DNA`, `ACTIN`, `PHASE`) instead
  of `C0`/`C1`/`C2`, and the box-plot axis and curve legends use the replicate ID (`rep2`) instead of
  the folder name (`day2`). The IDs come from the published `morphobricks.toml` only when its SHA-256
  is the one the run's manifest recorded (`run_labels.recorded_labels`); an undescribed run, an edited
  file, or a channel position whose units do not all declare one ID keeps `C<n>` and the folder label.
  The run tile says "no problems found" with a tick, not the warning sign. "What will happen" is hidden
  after a successful run (it planned that run) and returns when a setting changes. *Describe the masks*
  shows the declared kind (objects or regions) beside the suggested kind and has one *Mask* column
  instead of *Mask type* and *Mask ID* holding the same text.
- **Notebook: check and save, reopen, described runs (Stage 1 PR 16b).** `PreprocessingNotebook(describe=True)`
  (the shipped notebook) saves the experiment as `morphobricks.toml` before the run. *Check and save*
  restates it in sentences (what each condition is compared against, "compared against nothing" in
  words), shows each replicate with its folders, image counts, a safe picture and the channel chips
  (a label some acquisitions lack in orange, `A_SCOPE_INCOMPLETE`), and asks "Were these prepared and
  imaged the same way…?" once per replicate (the N35 answer, moved here from Step 1). The short names
  are listed ("never change once saved"); the exact canonical bytes go through the strict reader and
  the run's checks (heterogeneous layouts and the physical `R_*` checks said in words), and the
  derived `experiment_design.csv` change is listed by row. One click adopts every short name,
  publishes under the lock and writes `experiment_design.csv` — only then (`run.draft_file.publish_draft`
  now writes the derived CSV and takes `removals` and `recorded_on`). Run waits for it. Reopening:
  the published file is the answers (`published_answers`, retired IDs only in `used_ids`); nothing
  changed folds every screen behind "Saved on …, nothing changed. [Run] [Change…]"; new, removed and
  recounted folders are listed in orange; a removed folder needs *Yes, remove*; a replicate whose
  folders changed is asked "same way?" again. The draft carries the pairing. In a described run the
  labels toggle, the design card's "comparable" questions, its CSV writes, the check's design template,
  the names card's "Yes, use these IDs" and the global *Image type* card are retired; the pairing card
  shows a picture of each folder once the axis roles are confirmed. Without `describe` the v0.4 cards
  are unchanged.
- **Notebook: your masks (Stage 1 PR 16a).** A *Your masks* screen after *Your channels*, shown only
  when the folder check paired masks: one question per mask type, *separate objects, each with its
  own number* (`instances`) or *regions: inside or outside* (`binary`), with nothing preselected
  (experiment-v1 §4.5), and optional *made from* channels (declared labels only). Beside it: how
  many images have the mask, its pixel type, the number of different values in one image (read with
  the mask step's reader) and the mask on that image (PR 13 safe preview; drawn only as the user
  declared it, the mask alone in grey before an answer). The mask ID is the folder name when it is a
  valid mask ID (Token rule, reserved names, the object-set part `in`); otherwise the user types one.
  A declared mask whose files are gone is listed with *Remove*. Step 3's *Describe the masks* shows
  these IDs in a *Mask ID* column and no longer asks to name the masks. New: `mask_answers`,
  `mask_evidence`, `preview.labels_thumbnail`, `draft_ids` kind `masks`.
- **Notebook: your channels, labels first then tag per unit (Stage 1 PR 15, draft).** After the axis
  roles are confirmed, *Which labels did you image?* lists what was stained (prefilled only from
  header names that are valid IDs as they are and not generic such as `Ch1`, `C0`, `AF488`; near
  spellings are grouped for the user to decide, never merged; a case collision is refused at once),
  and *Tag each channel* shows one row per unit with a safe thumbnail, the quoted header name and a
  dropdown of the labels per channel, plus a per-unit image type with nothing preselected. Labels
  used in only some units say so (`A_SCOPE_INCOMPLETE`). Every answer is saved to the draft, which is
  now version 3 (a unit's `channels` may hold `null` for not tagged, never `""`: every position needs a declared label, e.g. `unused`;
  `image_type` may be `channels`; versions 1 and 2 are refused); contract §18.
- **Contract: the final mask check is as late as practicable, not a lock (#222, docs only).** Source masks are checked right before the manifest replace and ordinary concurrent edits are detected; the files are not locked, so a change between that check and the replace is not detected, and the manifest binds the bytes as they were at the final check (owner decision of 8 November 2026: documented, not snapshotted). `docs/contract.md` §9.4.
- **Notebook Step 1 cards: names, IDs, pairing and references (Stage 1 PR 14, draft).** After the
  labels are confirmed, *Names for your experiment* proposes the folder names as IDs (only where
  valid as they are), takes an optional shown-as name, and adopts the IDs only when the user clicks
  *Yes, use these IDs* (a refused ID is listed with the reader's code and message; nothing is
  confirmed). *What is each condition compared against?* takes the references (a loop is refused at
  once) and marks the referenced conditions as controls in `experiment_design.csv`. Every answer,
  the pairing of differently named folders and the date of each comparable-repeat click are saved to
  `morphobricks.draft.json`, which is resumed on reopening. The draft file is now version 2 with a
  `pairing` table (version 1 is refused); contract §18.
  On reopening, saved answers are kept for what still exists in the folders (a removed folder or
  condition is listed, never silently lost) and an unusable draft is copied to
  `morphobricks.draft.unused-N.json` before it is replaced (`run.draft_file.read_answers`,
  `draft_answers.carry_over`). References have an explicit "no comparison" answer.
- **Re-pin the vendored Spec to c8f6852 (MorphoBricks-Spec PR 15, owner decisions RC1 and SI1).**
  Text only: RC1 adds the optional boolean `rgb_support` key of a brick's provider manifest
  (absent or `false` is unsupported; a non-boolean is a manifest error), and SI1 makes a channel or
  mask that no image has the same `A_SCOPE_INCOMPLETE` refusal as one that some images lack.
  Both are behaviour of the bricks, not of the description reader, so no code here changes
  except `SPEC_COMMIT`. Fixtures and the reference validator are unchanged (the fixtures README
  alone differs). A draft saved under the previous pin is refused at resume with
  `spec_commit_mismatch` (see the draft file contract) and must be started again from the folders.
  Every fixture is exact and the cross-check against the reference validator has 0 differences.
- **The run side of the Z projection (part of #176).** A run on projected copies records a
  `projection` summary in its manifest (method, slices requested, and for every image the
  slices used, types, dtype rule, rounding and the source's content SHA-256, with the
  conversion record it comes from), `RunInputs.projection` returns it (None for an unprojected
  run, whose manifest is byte for byte as before), and the report says "max projections of
  slices 1:4". 2-D masks next to projected images are paired as usual and the run warns
  `masks_on_projected_images` (report and manifest); 3-D masks still stop the run
  (`mask_planes_mismatch`). `RunInputs.open` refuses a manifest whose `projection` is not
  what the conversion record gives, projected copies recorded without it, and a `projection`
  without a record: nothing is read as a plain image.
- **`projection_record_missing` (owner decision, 8 November 2026).** `check` and `run` read the
  OME `Image/Description` header (the first page's description tag, no pixels) of every
  analysed TIFF the conversion record does not list as `projected`. A description that begins
  "MorphoBricks Z projection:" in a tree with no record, or whose record does not list the
  image as projected, is an error naming the images and saying to rerun `convert --project`
  or restore the record. Plain images are unaffected.
- **`A_*` error classes and `RunInputs.section_digests()` (Stage 2 design PR 2, owner answer 2).**
  `ChannelNotFoundError` now has `code = "A_SCOPE_INCOMPLETE"`: one rule and one code for a channel
  no image has and for one some images lack; the message names the image and ends with the code.
  New `MaskNotInstancesError` (`A_MASK_NOT_INSTANCES`) and `RgbNotSupportedError`
  (`A_RGB_NOT_SUPPORTED`), both `RunInputsError` subclasses for the bricks to raise (preprocessing
  checks neither). The five analysis codes' classes (also `DraftRefusedError` and
  `MaskUncheckedError`) are exported at the package top level. `RunInputs.section_digests()` returns
  a copy of the manifest's `section_digests` of the description (None without one), read from the
  manifest only. Contract §9.1 and §16.
- **`make_clean_run(description=...)` builds a described run for the bricks' Stage 2 tests (Stage 2
  design PR 1).** `description` is a published experiment description (bytes, text or a
  `Description`). The helper writes the declared tree (`image_count` images per member, RGB colour
  for an `rgb` unit), writes the declared masks named in `mask_types` (now mask IDs in that case),
  publishes the bytes as `morphobricks.toml`, runs preprocessing and the mask step, and returns a
  `CleanRun` whose new `description` field holds the model (None otherwise).
  `testing.make_described_run(folder, description, masks=..., mask_step=...)` is the same with
  the mask step optional (masks left `not yet checked`). `axes`, `shape`, `pixel_size`, `design`
  and `seed` raise `ValueError` with a description. Tested on the Spec fixtures `v03 v08 v13 v28
  v30 v33 v34`: each builds, opens with `RunInputs`, and `fovs()` gives its condition IDs, repeat
  groups, technical repeat IDs, channel IDs and image count. Without `description`, behaviour is
  unchanged.
- **A described run writes manifest version `"4"` (Stage 2 design question 9, owner answer 9).**
  When the run manifest carries `experiment_description`, `manifest_version` is `"4"`; an
  undescribed run keeps `"2"` or `"3"`, byte for byte (the v0.4.0 parity suite is unchanged).
  A v0.4.0 reader skips keys it does not know, so it opened a described run and silently ignored
  the description (channels by header name, pairing by folder name, no mask checks); it now
  refuses version `"4"` (`ManifestFormatError`, tested with the code of the `v0.4.0` tag).
  `read_manifest` and `RunInputs.open` read version 4. They refuse a version 4 manifest without
  `experiment_description` and a version 1, 2 or 3 manifest with one; the writer applies the
  same rule. Version 4 keeps the content rule of 2 and 3: a `content_sha256` in every entry
  exactly when `settings.verify_content` is true. Contract §9 (`manifest_version`).
- **Images without header channel names are listed in a described run (follow-up of #218, owner
  decision 2026-11-08).** An image whose header names no channel, or not every one, still passes
  the per-unit header checks (§4.3, fixture v12: no evidence needed, the confirmed layout is
  used), with no warning, but is now recorded: the unit's record in the manifest's
  `experiment_description` entry gets `images_without_header_channel_names` (image, `none` or
  `partial`, and the zero-based channel positions without a name; omitted for a unit whose images
  are all named), `read_manifest` reads it strictly, `RunInputs.images_without_header_channel_names()`
  returns it read-only (None without a description), and the report text and JSON list the images.
  A run without a description is unchanged: no new manifest or report key.
- **A draft written under another Spec commit is refused at resume (#223, owner decision of
  2026-11-08).** `load_draft` and `publish_draft` raise `DraftFileError` with the new code
  `spec_commit_mismatch` when the draft's `spec_commit` is not the pinned `SPEC_COMMIT`;
  `save_draft` refuses answers carrying another commit. Before, any valid 40-digit commit was
  accepted and the stored confirmations were published as current. The message names both
  commits, says `morphobricks.toml` is untouched and says to start a fresh draft from the folders.
  The stored commit is never rewritten and the stale draft is neither deleted nor repaired.
- **Re-pin the vendored Spec to 2975e0e (MorphoBricks-Spec PR 13, owner decision RR3).** Text only: the
  `image_count_changed` record is written for every confirmed member whose count changed, also
  beside other changes, and the order of the `removed` lines is stated; fixtures and the reference
  validator are unchanged (the fixtures README alone differs). Every fixture is exact and the
  cross-check against the reference validator has 0 differences.
- **Publication writes the `removed` and `image_count_changed` records (owner decisions RR2 and
  RR1).** `publish_description` takes the user's `removals` (each with its confirmation date) and
  `recorded_on`. Every unit the candidate drops must be named by a removal (else `ValueError`,
  nothing written) and is appended to `morphobricks.records.jsonl` as a `removed` line with all
  six keys; a condition, repeat or technical repeat whose ID the removal leaves held nowhere gets
  its own line first (keys it does not name are `null`). A change of a confirmed member's
  `image_count` writes `image_count_changed` with the old and new counts and `recorded_on`
  (required then, never read from the clock), also when the same publication changes other
  things (RR3). Entity lines come first, each unit line once after them; the date of an entity
  is the first removal answer that touches it; with an ID correction the lines carry the
  published IDs. All lines go in the same single atomic append as
  the re-confirmations, so the publication is whole or absent.
- **`convert --project max|mean|sum [--z-range START:STOP]` (part of #176).** The command line of
  the recorded Z projection: no default method (`--project` alone or an unknown method is a
  parser error naming the three), `--z-range` zero-based and half-open for the whole
  experiment (`4:5` is a single slice; `--z-range` without `--project` is refused), the memory
  limit, `--exclude` and `--masks` as for any conversion (the recorded masks of the output
  folder are scanned for 3-D masks). It prints what was written and the next commands for a
  new output folder, `<--to>_MorphoBricks_Preprocessing` (the projected copies are a
  different source), with `--axes` of the copies. `z_stack_not_supported` now names the
  command ("Make 2-D projected copies first: convert EXPERIMENT --to FOLDER --axes ROLES
  --project max|mean|sum ...") instead of Fiji. `ConversionResult.projection` holds the
  record's method and range.
- **`convert_experiment(projection=Projection(...))` writes recorded 2-D copies of Z-stacks
  (part of #176).** Every image is projected with the method (`max`, `mean` or `sum`; no
  default) over all slices or one slice range for the experiment; the copy's axes are the
  confirmed roles without Z, each (t, c) is projected in ascending z into one running plane,
  the Z size goes to the record's `dropped_sizes`, and the copy's OME-XML says how it was
  made. Refused before anything is written: `nothing_to_project`, `projection_z_range_outside`,
  `projection_cannot_be_exact`, 64-bit integers (`cannot_convert_pixel_type`),
  `projection_over_memory_limit`, OME-Zarr images (`projection_zarr_not_supported`, for now),
  3-D masks (`projection_masks_3d`, `projection_masks_axes_unknown`, from the headers of the
  masks folder); a sum overflowing to infinity is `projection_overflow`. The source's content
  SHA-256 is taken before and after, and recorded. Another method or range into the same
  tree is `copy_differs`, naming both. A copy's OME-XML UUID is derived from its description,
  so one projection is the same bytes twice. `convert_experiment` takes its keyword options as
  a `ConversionOptions` group (same keywords; an unknown one is a `TypeError`) because it would
  have had nine parameters. `PlannedCopy` moved to `planned_copy.py`. No command or notebook
  card yet.
- **Description draft file and draft to description (Stage 1).** New `morphobricks.draft.json`
  in the output folder: a versioned, strictly read JSON file with the user's answers so far
  (IDs, the date of each repeat's confirmation, the channel of every C index of every unit,
  masks, references, display names), `base_sha256` (the published bytes, or `absent`) and the
  pinned Spec commit. `run/draft_file.py`: `save_draft` (atomic, under the output lock, an answer
  the rules refuse is never saved), `load_draft` (`R_PUBLISHED_FILE_CHANGED` when the published
  file is no longer the base; a malformed, unknown-version or extra-key file is refused, never
  repaired), `publish_draft` (builds the description, publishes it and deletes the draft under
  one hold of the lock; any refusal writes nothing). `draft_answers.description_from_draft` is
  pure and refuses with every missing confirmation listed; nothing is confirmed on the user's
  behalf and the clock is never read. `run/description_file.publish_locked` is
  `publish_description` for a caller that holds the lock. Contract §18.

- **`describe` command, docs and a recorded conformance run (Stage 1, PR 17).**
  `morphobricks-preprocessing describe EXPERIMENT [--output FOLDER] [--exclude PATH]
  [--publish]` prints the draft experiment description in plain language: the proposed IDs
  (none, never repaired, for a folder that cannot be an ID), the repeats with their folders and
  image counts, the references and every open question with what the user has to do. The draft
  is the legacy `experiment_design.csv` of the output folder migrated, or the folders alone;
  against a published `morphobricks.toml` it compares the folders (new, gone, image counts,
  repeats to confirm again; no header is read). It reads no image and writes nothing, and
  **confirms nothing**: confirmations are the user's (owner rule). `--publish` publishes only
  a draft with no open question and every decision confirmed, else it lists what is missing and
  exits with status 1; since no answers live outside the notebook yet, it publishes nothing
  from a draft of folders (open question to the owner), and says `Nothing to publish` for a
  published description that matches the folders. Docs: contract §12 and §16, user guide
  "Describe your experiment", plan §12 question 78 (the owner's answers Q1 to Q8),
  `docs/conformance.md` (the recorded run of the suite with no Spec skip).
- **Reader owns its rule vocabulary; five refusals pinned by path (#204).**
  `description_identity` no longer imports `check_identity_text` from `discovery` or `SINGLE`
  from normalization (Spec §2.7): `description_rules` holds `MISSING_TEXT`, `SINGLE` and
  `label_refused`, and `tests/test_description_rules_copy.py` keeps them equal to the shared
  values. Behaviour is unchanged. `tests/test_spec_reader_refusal_paths.py` pins the path and
  value of `E_SOURCE_FOLDER_REUSED`, `E_SOURCE_FOLDER_CONFLICT`, `E_SOURCE_REPEAT_REUSED`,
  `E_MASK_SOURCE_TYPE_REUSED` and `E_REFERENCE_CYCLE`, which the oracle compares by code only.
  The reader's paths were already correct for all five.
- **Per-unit header evidence for a described run (Stage 1, PR 13; conformance P26).** When the
  output folder holds a published `morphobricks.toml`, `run` no longer applies the
  experiment-wide v0.4 checks `channel_names_differ` and `different_channel_counts`: units may
  spell a channel's header differently through the aliases the description confirms. The
  per-unit checks decide instead: a header name must be, after NFC of both sides and with no
  trimming or case folding, a confirmed name of the unit's channel at that C index
  (`R_HEADER_CONTRADICTION`), the count must match the unit's list
  (`R_CHANNEL_COUNT_MISMATCH`), and units with different lists are refused as before
  (`R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`). The refusal names the unit folders, the image, the
  image's header names and the channel's confirmed names. An image without header names needs
  no evidence (experiment-v1 section 4.3). A run without a description is unchanged (the global
  checks still apply). Tests: `tests/test_spec_run_aliases.py`.
- **Conversion record version 3 holds a Z projection (part of #176).** `RECORD_VERSION` is `"3"`:
  a record-level `projection` (null, or `{method, z_range}`), the entry action `projected`
  and a strictly read `projection` object per projected entry (source content SHA-256, Z axis
  and size, slices used, method, types, `dtype_rule`, `rounding`, `nan_policy`,
  `dropped_sizes`, `significant_bits_dropped`; new pure module `projection_record.py`).
  An entry that contradicts itself, the record or the dtype table is refused, and the projection
  is part of the reuse key. Version 2 records are still read; version 1 is still refused. Nothing
  writes a projection yet (plan §12 question 77, contract §17 "Projected copies").
- **Z-projection arithmetic (part of #176).** New pure module `projection.py`: `Projection`
  (method `max`, `mean` or `sum`, no default; optional zero-based half-open slice range),
  `projection_dtype` (the output type from the input type, method and slice count only: max
  keeps the type; integer sums widen to `uint32`/`int32`, or to `float64` holding the exact
  integer for 32-bit inputs; means and float sums are `float64`; 64-bit integers are refused
  as `cannot_convert_pixel_type`; a sum or mean whose worst case could not be exact is refused
  as `projection_cannot_be_exact`, never wrapped or clipped), and `PlaneAccumulator` (slices
  added in ascending z into one running plane; NaN propagates, infinities are kept, a finite
  sum that overflows to infinity is `projection_overflow`, `inf + -inf` is
  `projection_undefined`). No I/O and no command yet: `convert --project` follows in later
  pull requests (design in MorphoFeature `docs/restart/designs/pp176-z-projection-design-2026-11-07.md`).
- **Semantic `RunInputs` (Stage 1, PR 12; stacked on PR 11).** For a run with a published
  description, each `Fov` carries `repeat_group`, `condition_id`, `technical_repeat_id` and
  `channel_ids` beside the unchanged key (owner decision Q8: the key keeps the source folder
  labels); `RunInputs.channel_index(fov, id)` finds a channel by canonical ID and refuses an
  absent one; `references()` gives the condition reference graph, `mask_semantics()` and
  `mask_check_status()` the masks' meaning and check status. `RunInputs.open` and
  `description()` read only the published `morphobricks.toml`, check it is the file the run
  recorded, and refuse a draft or an unconfirmed file with `A_DRAFT_REFUSED`; `read_mask` of a
  file the mask step has not checked is `A_MASK_UNCHECKED`. A run without a description is
  unchanged. New modules `fov_identity`, `description_consume`, `run_inputs_error`,
  `run_inputs_semantic`; `LazyImage` moved to `run_inputs_image` (still exported from
  `run_inputs`). Conformance P14, P25 and the `A_MASK_UNCHECKED` part of P28 in
  `tests/test_spec_run_inputs_semantic.py`.
- **A run with a published experiment description (Stage 1, PR 11).** When the output folder
  holds a published `morphobricks.toml`, `run` reads it with the strict reader (a refusal is
  reported with its Spec code, table path and a plain message), runs the physical checks
  against the folder and headers, and records `experiment_description` in `run_manifest.json`:
  the SHA-256 of the exact bytes read, the section digests, which units' image type was checked
  against a header, the status of every declared mask file (`checked` or `not yet checked`,
  with how many images have one) and the publication records of `morphobricks.records.jsonl`
  copied unchanged. Units that declare more than one channel layout are refused with
  `R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`, naming the layouts and units; nothing is processed. The
  mask step (`masks` command, `describe_masks`) checks each declared mask's representation:
  a `binary` mask holding more than two values is `R_MASK_CONTRADICTS_REPRESENTATION` (the
  command exits 1; the file stays `not yet checked`), and what it checked is written to
  `mask_representation.json`, each file bound to the fingerprint it had when read, so a new
  batch of files is `not yet checked` again. A run without a description is the v0.4 run, byte
  for byte, with no new manifest key, and issues a `UserWarning` (owner decision Q1). New
  modules `description_layouts`, `description_record`, `description_run_text`,
  `mask_representation` and `run/description_run`; `file_sha256` moved to `_io` (re-exported by
  `manifest`). Conformance P04, P05, P11, P28 in `tests/test_spec_run_description.py`.
- **The notebook bootstrap shows and checks the Git identity of a local checkout ([#103](https://github.com/CellMigrationLab/morphobricks-preprocessing/issues/103)).** A nearby checkout was accepted when its `pyproject.toml` version equalled `current_version`, and the header showed only the version and path, so an edited checkout that kept the version number passed the `RELEASE_REF` pin. In local-checkout mode the cell now reads the checkout's commit and whether its tree has changes, prints both (also in the final header) and records them in `SETUP_RECORD`. A checkout whose commit differs from `RELEASE_REF`, whose tree has changes, or whose state cannot be read (not a Git work tree rooted there, or no Git) is refused, unless `DEVELOPMENT_OVERRIDE = True` is set in the cell; the header then says "DEVELOPMENT OVERRIDE". Installed-package and pinned-install modes are unchanged. Tests: `tests/test_notebook_setup.py`, `tests/test_notebook_file.py`.
- **Re-pin the vendored Spec to b197ac1 (MorphoBricks-Spec PR 12, owner decision UR1).** The
  reserved names of section 3.2 now also apply to `used_ids.channels`: an entry whose case-folded
  form is on the list is `E_ID_RESERVED`, as for a declared channel ID (a listed ID reserves it).
  The other three `used_ids` kinds are unchanged. New fixtures `i135` (invalid) and `v37`
  (valid); the reference validator is updated. Every fixture is exact and the cross-check against
  the reference validator has 0 differences. Before this change the reader accepted `i135`.
- **The records append is rolled back with the description (K4 of external review batch 26).**
  `_append_records` appended straight to the live `morphobricks.records.jsonl`; a `write`,
  `flush` or `fsync` that failed after bytes were written left a torn line, or records naming a
  hash of a description that was rolled back, because only the TOML was restored. The new file
  (old bytes plus new lines) is now written in full to a synced temporary file and replaced
  atomically, and a failed publication puts back both the description and the records bytes.
  `read_records` now also refuses any line that is not one of the three Spec record types
  (`reconfirmation`, `image_count_changed`, `removed`) with exactly that type's keys (`{}`
  was accepted before). A record's hashes are history: a reader never compares them with the
  published file.
- **The Spec test gate holds module-level skips and missing modules (#203).** A `test_spec_*.py`
  module skipped while it is collected (`pytest.skip(..., allow_module_level=True)`, a module-level
  `importorskip`) is now a failed collection, and a run over the whole tests folder fails when no
  test was collected from a module of `EXPECTED_MODULES` in `tests/spec_gate.py` (deleted or
  emptied module). Regression tests in `tests/test_spec_gate.py`.
- **A mask changed after the last check is no longer published (#198).** Every run, also one
  with `verify_content` off, fingerprints each mask again in the commit's `before_commit`
  callback, right before the manifest is replaced; a changed mask stops the run with
  `mask_changed_during_run` and the earlier generation is intact. Strict runs do this plus their
  existing SHA-256 check.
- **Derived `experiment_design.csv` and the cross-version parity suite (Stage 1, PR 10).** New
  module `design_derive`: `derive_design(description)` and `write_derived_design(description,
  path)` derive the legacy design file from a published description (Spec section 11): source
  folder labels as `condition` and `biological_repeat`, the repeat ID as `repeat_group`,
  `control` true for a condition another one references, `technical_repeat_count` 0 for the
  single unit, `confirmed` true and the repeat's `confirmed_on`. It writes with today's
  `write_experiment_design`, so the bytes equal the Spec's golden files for `v13`, `v33` and
  `v34` and the reference validator's derivation of every valid fixture; renaming a condition or
  technical-repeat ID never changes the file. `tests/test_parity_v0_4_0.py` runs the same
  confirm-run-rerun script under the `v0.4.0` tag and under this code (`tests/released_code.py`)
  on six legacy homogeneous datasets (one repeat, two conditions by two repeats, technical
  repeats, flat, OME names, RGB): `plane_histograms.csv` and `experiment_design.csv` are
  byte-identical, manifest file entries keep every v0.4.0 key and value (only the optional
  `raw_channel_names` is added), a rerun over a v0.4.0 output folder recomputes no row, and the
  derived design of each dataset's description equals the bytes v0.4.0 wrote. Not used by any
  run, notebook or CLI command yet. Stacked on the Spec re-pin.
- **Re-pin the vendored Spec to 7dbae0c (MorphoBricks-Spec PR 9).** New in the pin: the byte
  rules and golden files of the derived `experiment_design.csv` (section 11; `fixtures/expected/`
  for `v13`, `v33`, `v34`, not yet derived by any code: Stage 1 PR 10), the byte form of one
  section digest (9.3), `t13` (a changed `image_count` alone does not reopen a confirmation) and
  the encoding of `morphobricks.records.jsonl` (4.6). The reader, writer and publication agree
  with every fixture and the reference validator (0 differences, no exception for `image_count`
  any more; the oracle's section digests equal ours on every fixture). Fix: `read_records` split
  the records file with `str.splitlines`, which also cuts at U+2028 and U+0085, so a record
  holding such a character (written unescaped as the Spec requires) was refused as "not JSON";
  lines now end at LF only. Test helper: the catalogue no longer reads the golden-file rows as
  fixtures.
- **Safe display of planes (Stage 1, PR 13; part of #169).** New modules `preview` and
  `preview_render`, not used by the notebook yet. `preview.read_plane(path, mapping, max_side=...)`
  returns at most `max_side` pixels per side (`THUMBNAIL_SIDE` 256, `DETAIL_SIDE` 1024), every
  n-th source pixel, read in blocks under a 64 MiB budget whatever the run's memory limit: a
  20,000 x 20,000 uint16 plane peaks at about 64 MiB where `read_sample_plane` peaked at about
  1 GiB. A plane the file cannot be split for is read whole only within the run's limit, else
  refused (`plane_too_large_to_show`). `channel_strip` shows one panel per channel (middle Z,
  first T, stated) only through the roles the user confirmed (`AxisReview`): no review, a file the
  review does not cover or a file with an axis error is refused (`axis_roles_not_confirmed`), a
  file without a `C` axis is one channel whatever its shape, and a file that changed since its
  fingerprint is refused (`file_changed_while_shown`). `mask_thumbnail` uses the image's step and
  refuses a mask of another size. Rendering follows NucleiSky's order (reduce, float32, percentile
  contrast p0.5-p99.5 of the finite values, per channel): a flat image is mid-grey labelled
  `flat: every finite value is v`, an image without finite values is magenta, non-finite pixels
  are magenta and counted, never zeros. PNGs are written with the standard library (no
  matplotlib); `mask_overlay_png` draws only a representation the caller declares (`instances`
  outlines, `binary` tint) and never infers it. Not done here: `representative_fovs`, the caption
  text with unit and header name (`notebook_render`), and any widget.
- **Physical `R_*` checks of an experiment description (Stage 1, PR 8; stacked on the
  discovery and header additions, which provide the raw header names).** New module
  `physical_check`: `check_physical(description, discovery, metadata, ...)` reports
  `R_UNIT_NOT_FOUND`, `R_UNIT_NOT_DECLARED`, `R_UNIT_NOT_HOMOGENEOUS` (names the FOV, path and C
  index; it replaces the count and header checks of its unit), `R_CHANNEL_COUNT_MISMATCH`,
  `R_HEADER_CONTRADICTION` (raw names, NFC of both sides, no trimming, no case folding),
  `R_IMAGE_TYPE_CONTRADICTS_HEADER` (both directions, header only; OME-Zarr states no colour
  interpretation and is recorded as not header-verified) and `R_MASK_TYPE_NOT_DECLARED`. Pixels
  are never read and no mask representation is defaulted or inferred. Homogeneity compares the
  axes with `T` left out, so time-lapses of different lengths are one layout. An image whose
  channel count the header does not state (a plain stack without confirmed roles) or whose header
  cannot be read is listed in `unchecked`, not passed. `layout_groups` groups units by identical
  layout; only groups whose channels are all header-named are batch-confirmable. Not used by any
  run, notebook or CLI command yet.
- **Reconciliation of the published description with the folder (Stage 1, PR 9; conformance
  P07, P08, P15, P33).** New modules `description_reconcile`, `description_removal` and
  `reconcile_observe`. Each unit is `unchanged`, `new` or `removed`, matched only by its exact
  source folder labels. A unit that is new beside a confirmed member, a removed unit, channel
  evidence that no longer fits the declared list and a folder the user stated was renamed
  (`FolderRename`) reopen the N35 confirmation of that repeat only (`confirmed = false` in the
  draft, `confirmed_on` copied from the published file, a new date only from the user's
  `confirm_repeat`). A change of `image_count` alone reopens nothing (it is reported as
  `CountChange` and the member's count follows the folder). A renamed folder is a removed unit
  plus a new pending one, never paired by name; a new folder is proposed only for an existing
  repeat ID equal to its label. A removal needs the user's confirmation, asked once per
  condition (`removal_questions`: every lost repeat, technical repeat and channel in one
  question); a removed ID stays in `used_ids`, and a `reference` to a removed condition is never
  cleared silently. Fix in the merged transition check: `confirmed_on` may now move with the
  user's new confirmation when a condition ID holds another folder (conformance P33 b); the
  layout it compares (`repeat_layout`) includes the condition's source folder. Not used by any
  run, notebook or CLI command yet. Not done here: the pending new units are not in the draft
  (they need channels and IDs, which are the draft model's), and image-count changes are
  reported but not appended to `morphobricks.records.jsonl` (the file defines only
  re-confirmation records).
- **Discovery and header additions for the experiment description (Stage 1, PR 6).**
  Additive; a run without a description behaves as before. (1) `preflight` and `remasked`
  take `with_description=False`; with it, a condition, repeat or technical-repeat folder that
  is not Unicode NFC is the error `R_FOLDER_NOT_NFC`, a discovered mask type that breaks the
  Label rules (`NA`, ` cells`) is `R_MASK_TYPE_NAME_INVALID` and one that is not NFC is
  `R_FOLDER_NOT_NFC` (new module `name_issues`, also used by `find_masks(with_description=)`);
  nothing is renamed or normalized (owner decision Q1: without a description these names are
  accepted as in v0.4). (2) `TiffMetadata.raw_channel_names` and `FileEntry.raw_channel_names`
  hold the header channel names exactly as read, untrimmed; `channel_names` stays trimmed,
  `same_source` ignores them, and the manifest file entry gains the optional key
  `raw_channel_names`, written only when the header names a channel. The OME header reading
  moved from `metadata` to `ome_header`. (3) `preflight(progress=...)` calls
  `progress(phase, done, total, path)` for the phases `folders`, `headers` (one call per
  image), `masks` and `acquisitions`; `run.phases.progress_text` words them ("2/4 headers
  120/480"). Not used by the notebook or the command line yet. Tests:
  `tests/test_spec_discovery.py` (conformance P21, P26 recorded names, P29) and
  `tests/test_preflight_progress.py`.
- **Content hashing of the sources is on by default (#159; owner decision of 7 November 2026).**
  A run records each image's content SHA-256 and reuses a row only for the same content, so an
  image edited in place with its size and modification time kept is read again (manifest
  version 3). Opt out with `RunMode(verify_content=False)`, `--no-verify-content` or by
  unticking the notebook's box; the manifest then records `settings.verify_content: false`
  (version 2 and 3 manifests now always write the key; one written before has none and reads
  as not verified). An output folder keeps the choice of its earlier run, so an existing one
  is not recomputed. Cost on 60 OME-TIFF images of 25 MB (1.5 GB), cold cache: a fresh run
  15.9 s without and 19.8 s with hashing (+25 %); a rerun that reuses every row 5.4 s without
  and 8.3 s with (+3 s). The standalone `masks` command is unchanged.
- **Experiment-description publication (Stage 1, PR 5).** `description_file.read_description(path)`
  reads and validates a `morphobricks.toml` (a symbolic link is `R_FILE_SYMLINK`, never followed);
  `description_transition` compares a candidate with the published file and reports every `R_*`
  that applies (`R_CONFIRMED_ID_CHANGED`, `R_USED_ID_DROPPED`, `R_USED_ID_REUSED`,
  `R_CONFIRMED_ON_CHANGED`), accepting a changed ID only with the user's recorded
  `Reconfirmation`; `run.description_file.publish_description` does it under the output folder's
  lock: base SHA-256 or `absent` (`R_DRAFT_BASE_MISSING`, `R_PUBLISHED_FILE_CHANGED`), canonical
  bytes re-read by the strict reader, atomic write, and the re-confirmations appended to the
  append-only `morphobricks.records.jsonl` (old ID, new ID, date, SHA-256 before and after).
  All twelve Spec transitions and scenarios P09, P16-P20 and P22 pass. A new `confirmed_on` beside
  a changed image count alone is refused (new FOVs do not reopen a confirmation, section 10); the
  Spec's validator accepts it. Copying the records into the run manifest is a later pull request.
  Not used by any run, notebook or CLI command yet.
- **Draft description, proposed IDs and legacy design migration (Stage 1, PR 7).** New
  modules `draft_ids` and `draft`, and `design.parse_design_bytes` (the
  former private `_parse_strict`, now public: the strict parse, no confirmation required). A folder label is proposed as a condition,
  technical-repeat or biological-repeat ID only when the reader would accept it as written
  (Spec 4.6a; the same rule for repeat IDs): `control`, `files` or `z` get no proposal, nothing is
  repaired, derived or renamed. A raw header name is proposed as a channel ID only when it is a
  valid ID as it stands (never trimmed or repaired; `R`, `G`, `B` never). A draft keeps IDs as
  *proposed* until `confirm_id`, lists its open questions, and offers the added `condition_id`,
  `repeat_group` and `technical_repeat_id` beside the unchanged source labels.
  `migrate_legacy_design` reads `experiment_design.csv` strictly (`yes`/`no`/empty refused),
  carries `repeat_group` as the proposed repeat ID, takes the latest `confirmed_on` of a group
  with several dates and lists the original dates in a note (never the clock), maps 0, 1 or 2+
  marked controls to no reference, one reference per condition or an open question, and refuses a
  design that breaks a Spec rule with the reader's code. A legacy `repeat_group` that is not an
  allowed repeat ID (`z`, `files`) is not refused: it migrates with no proposed ID and an open
  question, so the user names the repeat (Spec 4.6a; owner decision of 7 November 2026). Where the Spec says "another allowed
  ID" for a forbidden folder there is no proposal: no rule for making one was given. Nothing is
  written and no run, notebook or CLI command uses it yet.
- **Experiment-description model, canonical writer and section digests (Stage 1, PR 4).** New
  modules `description` (the `Description` model; `description_from_bytes` reads with the strict
  reader and raises `DescriptionError` with every issue of the first failing phase) and
  `description_write` (`canonical_bytes`, `section_digests`): deterministic bytes of Spec
  experiment-v1 section 9.1, the round trip `parse(write(parse(F))) = parse(F)` on every valid and
  transition fixture, idempotent writing, and the SHA-256 of the `conditions`, `channels`,
  `repeats` and `masks` sections with `display_name`, `target` and `treatment_key` omitted
  (`v18` = `v01`; `v16` and `v21` have the digests of `v01`). Section 9.3 does not define the
  byte form of one section; here it is the section's table blocks as the file writes them. Not
  used by any run, notebook or CLI command yet.
- **Spec pin moved to MorphoBricks-Spec `745259b` (Stage 1, PR A).** The vendored fixtures,
  `experiment-v1.md` and the reference validator are the Spec's at that commit (new fixtures
  `i131`-`i134`; 36 valid, 134 invalid, 12 transition). The reader now applies the condition
  `single` rule (a condition ID is `single` if and only if its `source_folder` is `single`, and
  such a condition is the only one): `E_SINGLE_MISUSE`, phase 4. A key written twice inside an
  inline table was already `E_DUPLICATE_KEY`. Reader and reference validator agree on every
  fixture and mutation. Not used by any run, notebook or CLI command yet.
- **Experiment-description reader, phases 4-5 and warnings (Stage 1, PR 3).** New modules
  `description_identity`, `description_semantics`, `description_warnings` and
  `description_walk`; `description_read.read_description_bytes(data: bytes)` runs all five
  phases and the three warnings of Spec experiment-v1 and reports every error of the first
  failing phase. Every Spec `valid/` fixture passes with its exact warnings and every
  `invalid/` fixture fails with its exact code set; the Spec's reference validator is the test
  oracle. Not used by any run, notebook or CLI command yet.
- **Experiment-description reader, phases 1-3 (Stage 1, PR 2).** New modules
  `description_rules`, `description_report`, `description_read` and `description_structure`:
  `read_structure(data: bytes)` runs the strict phases 1 to 3 of Spec experiment-v1 (bytes and
  encoding, duplicate keys, header and version, structure, forbidden fields) and reports every
  error of the first failing phase with its code, table path and value. Not used by any run,
  notebook or CLI command yet.
- **Spec fixtures vendored (Stage 1, PR 1).** `tests/spec_fixtures/` holds the
  MorphoBricks-Spec conformance fixtures at a pinned commit, with a git tree-hash pin test,
  a gate that makes a skipped `tests/test_spec_*.py` test a failure, and the "no fallback
  rules" scan (conformance plan sections 1 and 2). Tests only: no change to the package,
  the CLI, the notebook or any output.
- **Group statistics per channel (#104).** `group_summaries` and the notebook's step 4 no
  longer pool distinct channels together: each group has one summary per channel, and the
  intensity curves are drawn in one panel per channel. Single-channel tables give the same
  numbers as before.
  - `GroupSummary` gains `channel` (the channel index, or `ALL_CHANNELS`/None for an
    aggregate), `xyc_plane_count` (XYC planes) and `channel_histogram_count` (histograms
    pooled). `plane_count`, which counted each channel of a plane as a plane, remains as a
    deprecated property equal to `channel_histogram_count` and warns
    (`DeprecationWarning`). The positional constructor changed: build summaries by
    keyword, or use `group_summaries`.
  - `group_table` adds the columns `channel`, `XYC planes` and `channel histograms` (in
    place of `planes`).
  - The earlier all-channel aggregate is available on request,
    `group_summaries(..., pool_channels=True)`, and is labelled `all channels (pooled)`.
  - A group whose planes have different numbers of channels is refused (`ValueError`).
  - **Migration:** no file changes. `plane_histograms.csv` (schema 4), the manifest and
    the other outputs are unchanged; step 4 writes no file. Code reading
    `GroupSummary.plane_count` should read `xyc_plane_count` or `channel_histogram_count`
    and select rows by `channel`; to reproduce a pre-#104 table, pass
    `pool_channels=True`. No other MorphoBricks repository uses these names.

- **Cyclic mask hierarchies are named (#105).** When the direct-parent relations of the mask
  step form a cycle (possible because pairs of types may be seen together in different
  images), the hierarchy text no longer prints an empty or truncated tree: it starts with
  the warning `mask_hierarchy_cycle`, naming every type and link of the cycle, and shows
  the group as one `[cycle: …]` entry; every type is listed, and no direction is guessed.
  New `MaskReport.hierarchy_cycles` and `mask_scan.hierarchy_cycles`. Acyclic hierarchies
  print as before; `mask_relationships.json` is unchanged (report version 1).

- **Masks are bound to their fingerprints for the whole run** (#160). Each mask's header is
  read between two fingerprints that must agree (`find_masks(bind=True)`,
  `MaskFile.bound`; else the new error `mask_changed_during_check`), the manifest records
  that fingerprint (before, it was taken when the manifest was written, so a mask rewritten
  during the run was recorded under headers checked on another version), and every mask
  must still have it right before the commit; otherwise the new error
  `mask_changed_during_run` names the mask and what changed, and nothing is published. A
  `verify_content` run also hashes every mask after the header checks and again as the last
  step before the commit. Content hashing stays opt-in (#159).
  - *Records and migration:* no schema change. The manifest (versions 2 and 3) and its mask
    entries keep their keys and values: for masks unchanged during the run the fingerprint
    recorded is the same, so an unchanged rerun keeps the manifest byte for byte. The masks'
    content SHA-256 is compared in memory and not recorded. Earlier manifests read as
    before.
- **No mask relationship report from masks that change while they are scanned** (#165). The
  mask step fingerprints each mask with its header (`prepare_mask_step`) and each image's
  masks before and after their planes are read; a mask that changed or went missing raises
  `MaskChangedError` (a `ValueError`; the new error `mask_changed_during_scan`, which the
  `masks` command and the notebook's **Describe the masks** show with what to do), no report is written and an earlier one is left as it was. With
  `verify_content` (`prepare_mask_step(verify_content=...)`, new `masks --verify-content`;
  by default the recorded run's setting) the masks' content SHA-256 is compared too.
  *Records:* `mask_relationships.json` is unchanged (report version 3) and unchanged masks
  give the same report.

## v0.4.0 (5 November 2026)

The final v0.4.0, with the small changes since v0.4.0rc5 (#147) and the release step: the
version is 0.4.0, the notebook installs `v0.4.0`, and **the normalization brick is pinned at
v0.3.4** (it was v0.3.3 in the release candidates).

- **Normalization v0.3.4** (its README, "Migrating to v0.3.4"). The pooled `mean` and `std`
  and the `zscore` offset and scale change **in their last bits** (normalization#67): they can
  differ from v0.3.3 by a few units in the last place (at most 3.7e-14 relative on its
  reference dump). A run, cached z-score parameters or features computed with v0.3.3 or a
  release candidate are not bitwise reproducible with v0.3.4; recompute them rather than
  mixing the two. Histograms, `plane_histograms.csv`, minimum, maximum, percentiles, median,
  MAD and the other normalization methods are bitwise unchanged. A `PlaneHistogram` of a
  plane with valid pixels but no `pixel_min` or `pixel_max` is now refused (no code of this
  package builds one). No preprocessing test or frozen fixture compares these values with
  v0.3.3 output bit for bit.

- **MorphoBricks v1 is 2-D per plane** (owner decision of 5 November 2026, tracker row 36;
  plan §12 question 76; contract §2, §9, §15). 3-D feature extraction will be a separate
  project.
  - **Z-stacks are refused:** an image with more than one depth slice is the new error
    `z_stack_not_supported`, naming every such image with its number of slices and saying
    to project the stack first (for example a maximum-intensity projection in Fiji) and use
    the projected image. It is found from the Z axis the header names (ImageJ, OME-TIFF,
    shaped TIFF, OME-Zarr; `check_metadata`) and again under the confirmed roles (a plain
    stack given a Z role; `review_axes`, which supersedes it), before any pixel is read, so
    `check`, `run` and `convert` stop before writing anything but the report. A header Z
    confirmed as another role (an ImageJ time-lapse tifffile reads as Z) stays the axis
    error `axes_contradict_header`, so `convert` can still fix it. A Z axis of
    one slice is accepted as it is. Nothing is projected or squeezed; a recorded projection
    step is planned after the release.
  - **The stated shared 2-D mask is removed:** `--mask-axes TYPE=YX` (and YX under the
    notebook's Mask axes), which made one 2-D mask stand for every plane of its image, is
    the new error `shared_mask_not_supported`; the notebook no longer offers it, and a
    `YX` statement recorded by an earlier run is not applied again. A 2-D mask of a
    time-lapse is `mask_planes_mismatch`, whose message now says that the masks must have
    the image's time points (T); `mask_planes_differ` no longer names a statement.
    `MaskFile.shared` and `mask_review.SHARED_CODE(S)` are removed, the manifest no longer
    writes a mask's `shared` key, and `RunInputs.open` refuses a manifest recording
    `shared: true` (`mask_record.shared_mask_text`, replacing `unstated_shared_text`).
    Plain-stack masks with stated axes (`--mask-axes Cells=TYX`) are unchanged.
  - The other bricks are not changed; their own Z-plane policies stay as a second defence.
- **`check --missing-as-singleton`** (matrix finding F10, owner decision of 4 November
  2026; plan §12 question 75): `check` takes `run`'s option (`--missing-as-singleton`,
  `--no-missing-as-singleton`), with the same default (the earlier run's answer in the
  output folder, else no) and the same review of images lacking some axes
  (`run.check_step.suggested_review(pre, missing_as_singleton=)`), so an experiment of 2-D
  images and Z-stacks passes `check` once confirmed (it always exited 1) and `check` and
  `run` report the same errors for the same roles. The suggested option then reads
  `--axes ZCYX --missing-as-singleton` when some image lacks an axis; an answer taken from
  the earlier run is printed by `check` and `run` ("Images lacking some axes: read with one
  plane along them, as confirmed for the earlier run"). The notebook's check report takes the answer step 2
  shows (the earlier run's), which step 2 still asks for before the run.
- **A 2-D mask is shared by a Z-stack or time-lapse only when stated** (superseded by
  the removal above; owner decision of
  4 November 2026, reversing the mask half of F10/#148; plan §12 question 75; contract §9,
  §15): a 2-D mask whose metadata names `YX` (TIFF, OME-TIFF, also OME metadata tifffile
  writes by itself, and OME-Zarr label images) is no longer shared by its image's planes
  without `--mask-axes TYPE=YX` (or YX under the notebook's Mask axes), recorded
  `shared: true`, `axes_from: "stated"`, as in rc5. The header-derived path
  (`MaskFile.named_shared`, `masks.stated.mask_names_its_axes`) is removed. Without the
  statement, `mask_planes_mismatch` and `mask_planes_differ` name it for each mask type with
  2-D masks among them (for example `--mask-axes Nuclei=YX`), and the notebook asks for YX
  in the `mask_planes_differ` case too. `RunInputs.open` refuses a manifest that records a
  mask `shared: true` without `axes_from: "stated"` (only main at #148 wrote it; no tag),
  naming the masks, the statement and "Run preprocessing again".
- **Shared write-target rule** (owner decision of 3 November 2026): `--log`'s rule is
  public as `write_target_refusal(path, *, protected_folders, protected_files={},
  output=None, output_names=())` (`morphobricks_preprocessing.write_target`, exported by
  the package; contract §8), so another brick that writes a file its user names
  (MorphoFeature's `--to-segment`) calls preprocessing's rule rather than a copy of it. It
  returns the reason as a clause, or None. `--log` uses it, with the same messages and
  behaviour (compared with rc5 over 238 cases).
- **Compatible with normalization's next release** (normalization#65, issue #47): the
  schema-version-2 equivalence test passes `pixel_min` and `pixel_max` to `PlaneHistogram`
  from the version-2 columns; it passes with normalization v0.3.3 and with v0.3.4 (the final pin). No package code builds a `PlaneHistogram`.
- **`mounted_folder` on overlayfs** (review of #146): the contract and `mounts` say that on
  an overlay file system whose layers are on different file systems, mounted with
  `xino=off`, files may report another `st_dev` and are then refused.
- **`source_changed_during_run` names a content change** (review of #146): the last
  content check of a strict run says "their content (SHA-256) is no longer the one the
  run checked"; an image read in a strict run "their size, time, files or content
  (SHA-256)"; a default run's message is unchanged.
- **An unknown manifest version is "not supported" again** (review of #146):
  `ManifestFormatError: Manifest version '4' is not supported (this version reads '1',
  '2', '3').`, not "The manifest is incomplete or malformed: ...".
- **A refused identical strict rerun discards its publication** (review of #146): when the
  last content check before the commit failed and the new manifest was byte-identical to
  the published one, the clean-up took the publication for a committed one and logged
  "Finishing the publication an earlier run left". The publication is now discarded as
  soon as the check fails ("Discarding the unfinished publication"); the outputs are the
  same as before.
- **Review of #147:** a refused publication that cannot be removed (a file held open) no
  longer turns the refusal into an `OSError`; its record is removed first, so the next run
  discards the leftover rather than finishing it. `write_target_refusal` refuses a single
  string as `output_names` (`TypeError`), and its docs name what can change between the
  check and the write.
- **A publication is committed only once its manifest has left `.publish`** (external
  audit of #147): when the refused publication's record could not be removed, the
  clean-up found the record beside a byte-identical published manifest and took the
  refused generation for a committed one, so a strict `full` rerun refused by its last
  content check removed `mask_relationships.json`. `finish_publication` now finishes a
  publication only when `.publish/run_manifest.json` is gone and the manifest in place is
  the record's; anything else is discarded, record first (a `.publish` whose record cannot
  be removed is left whole, still uncommitted). The refused run keeps every output.

## 0.4.0rc5 (since v0.4.0rc4)

What changed between v0.4.0rc4 and v0.4.0rc5: PRs #139 (cross-brick test of 3 November
2026), #140 (review of rc4), #142 (round-2 audit), #143 (this release candidate), #145
(normalization v0.3.3) and #146 (release review: strict manifests, the final content check).
Each item is described in full under 0.4.0 below. Decisions: [plan](docs/developer/plan.md) §12
questions 66, 72, 73 and 74.

### Migration notes (from rc4)

- **Mount points are refused** (#140, #146): a mount point below the experiment or masks
  folder, as listed in Linux's `/proc/self/mountinfo`, or a folder, image or mask on
  another device than the selected folder, is the error `mounted_folder` in discovery,
  `check`, `run`, `convert` and `RunInputs`. Not seen: a mount made after the walk started,
  and, without a mount table (macOS, BSD, Windows), a mounted single file or a mount of the
  same device. Copy the files into the experiment, or select the mounted folder itself. A
  file with several hard links is the warning `hard_linked_file`.
- **`position_id` is required in a version 2 manifest** (#142, A-m5), equal to the image's
  name without its extension; anything else is a `ManifestFormatError`. Manifests written
  by rc1 to rc4 open unchanged (rc4's is tested); a hand-edited one may not.
- **Sizes in micrometres may change by up to 1 ULP** (#142, B-m7) when computed from a unit
  other than µm (`9 nm` is now `0.009`, not `0.009000000000000001`). Manifests are
  unchanged; exact comparisons of the same length in two units now agree.
- **`--verify-content`** (#140, I3), opt-in: rows are reused only for the same content
  SHA-256 (`RunMode(verify_content=True)`, the notebook's **Verify each image's content**).
  Turning it on or off recomputes every row; a default run's manifest has the rc4 keys.
- **A strict run's manifest is version 3** (#146, release review): a `--verify-content`
  run writes `manifest_version` `"3"`, which rc4 and earlier refuse (`ManifestFormatError:
  Manifest version '3' is not supported`, tested by running rc4's code on it) instead of
  opening it as a fingerprint-only run; with version 2 they ignored the new keys. Default
  runs still write version 2, byte for byte as before. This version reads 1, 2 and 3; a
  version 2 manifest holding `verify_content` or `content_sha256` (unreleased rc5 builds
  only) is refused as malformed, so the next run recomputes it.
- **A strict run hashes every source again right before its commit** (#146): after the
  generation is staged and right before the manifest's rename, so a rewrite that restores
  size and time after the earlier checks is `source_changed_during_run`; no scientific
  outputs are published and sources are untouched; the discovery report is written, and
  the earlier generation is intact. It costs one more whole read of every image per strict
  run; the default run is unchanged.
- **A child tied between parents has no parent** (#143, plan Q74): a child lying exactly as
  much in two or more parents is no longer given the one with the lower label. When that
  share reaches `inside_pixel_share` (at the default, exactly half in each of two parents)
  it is counted as `ambiguous_parent`, not `inside`; a tie below it stays
  `split_between_parents`, as before. `mask_relationships.json` is report version
  3; `inside` and `parents_with_N_children` may be lower than with rc4 when masks have such
  ties. CellPatcher and MorphoFeature read neither count.

- **The normalization brick is pinned to v0.3.3** (#145). It refuses corrupt or ambiguous
  statistics and parameters instead of using them (its README, "Migrating to v0.3.3"):
  among others a `plane_histograms.csv` with the header but no rows or with two rows of one
  `plane_id`, and `z` or `t` that are not whole numbers 0 or above. Valid inputs give
  bit-identical results, so tables written by rc4 read unchanged; the full test suite
  needed no change for the new refusals. A hand-edited table may now be refused.
- **A new intensity warning, `channel_without_finite_pixels`** (#145, normalization #57):
  an image channel whose pixels are all NaN or infinite has blank summaries, which the four
  intensity checks cannot see. It is now named, after the other intensity warnings, in
  `check_intensities`, `check_table`, `run` (its report and the command line) and the
  notebook (its own tile, **channels not checked**). `INTENSITY_CODES` has five codes;
  code that expects four should list the new one.

### Changed and fixed

- Normalization brick v0.3.3; `channel_without_finite_pixels` from its `unchecked_channels`
  is an intensity warning (#145, normalization #57).
- `pair_counts`: an exact tie between parents gives no parent; the new evidence
  `ambiguous_parent` is shown by `masks`, the notebook's **Describe the masks** card and its
  relationship table; report version 3 (#143, plan Q74).
- An ImageJ TIFF with a unit but neither resolution tag is `invalid_physical_calibration`
  with the reason; before, uncalibrated with no reason. `read_physical_sizes` gives a TIFF
  without pages no sizes with the reason in `invalid`; in `check` and `run` such a file is
  the error `unreadable_tiff`, as before (#143).
- A TIFF calibration that cannot be read is invalid, and defects are raised (#142, A-m6);
  `position_id` required in v2 (#142, A-m5); one length in any unit is one double (#142,
  B-m7).
- Mount points refused, hard links named (#140, B1/I1); the output folder flushed after the
  commit (#140, I2); the identity rule stated and `--verify-content` added (#140, I3).
- Strict manifests are version 3; strict runs hash every source again right before the
  commit; an image or mask file on another device is `mounted_folder` too; refused runs
  are worded as what they do (no scientific output published, the report written) (#146).
- `masks` accepts per-plane masks with a stated shared 2-D mask (F1); `run` needs no
  `--axes` when every image names its axes (F9); a rerun that changes nothing keeps the
  manifest byte-identical (F10); stale locks and resumed runs are worded (F11); `convert
  --output` and the order of copies are explained (F8) (#139, plan Q73).
- Plan Q66 confirmed by the owner; Q73's follow-up (a stated page reshape or reordered
  copies) is not in v0.4 (issue #144).
- Version 0.4.0rc5; the notebook installs `v0.4.0rc5`.

## 0.4.0 (unreleased; release candidates rc1 to rc5)

Preprocessing becomes the one step that discovers, validates, records and serves an
experiment. Every later brick reads the run through `RunInputs`. Nothing is guessed: axes,
calibration, masks and design come from the headers or from the user's recorded answers.

Release candidates: **v0.4.0rc1** (after PP-6, #112), **v0.4.0rc2** (after PP-8d, #118),
**v0.4.0rc3** (#125, after PP-10d), **v0.4.0rc4** (PP-13, for the round-2 data-flow audit
and the bricks' migration) and **v0.4.0rc5** (#143, after the round-2 audit fixes).

### Breaking

- **Manifest version 2** (PP-4, #110). It records per file `roles`, `axes_from` and
  `pixel_sizes` by role with unit and source, and per mask `size`, `mtime_ns`, `roles`,
  `axes_from` and `shared`. A v1 manifest gives no reusable row and no recorded input:
  **every v0.3 run must be run again.** A row is reused only when its `RowKey` matches.
- **The axis check** (PP-1, #64). Roles that swap the header's Y and X, contradict the
  header, or put X before Y in a plain stack are errors (`axes_yx_swapped`,
  `axes_contradict_header`, `axes_x_before_y`). Nothing is read transposed. A plain stack's
  confirmation covers only the files it was given for (`plain_stack_not_confirmed`, PP-4).
- **Modes replace `force_rebuild`** (PP-7, #113): `mode="restart"` (default) and
  `mode="full"`, CLI `--mode`. A later run reuses every recorded input. A value given that
  differs is reported with its effect. `--no-masks` and `--no-exclude` drop the recorded
  masks and exclusions.
- **Lock** (PP-7, #113): an `O_EXCL` lock file in the output folder. A second run is refused
  with `output_locked`. `--remove-stale-lock` / `remove_stale_lock()` removes a stale lock
  only on request.
- **`image_named_as_mask` is an error** (PP-5, #111). Masks are checked as stored and never
  converted. OME-Zarr `labels/` are always used. Plain-stack masks need `--mask-axes` per
  type. A 2-D mask of a multi-plane image needs `--mask-axes TYPE=YX` (shared). A mask whose
  header names X before Y is refused (`mask_layout`, PP-8b, #115).
- **Bricks read runs through `RunInputs`** (PP-6, #112), which refuses v1 manifests,
  changed files and checksums, and files the run did not record (`UnrecordedFilesError`,
  PP-8b, #115).
- **OME-Zarr**: OME-NGFF 0.1 and 0.2 stores, and stores without `axes`, are
  `unreadable_ome_zarr`. Every OME-Zarr image is matched by its declared roles
  (`ome_zarr_axes_mismatch`) (#129; issues #72, #73). An OME-Zarr image's fingerprint
  includes its file inventory: images recorded by v0.4.0rc3 or earlier count as changed, and
  `RunInputs` refuses such runs (PP-12, #132; issue #86).
- **Links** in the experiment and masks folders are followed only inside them
  (`link_outside_folder`, `linked_twice`, `link_loop`) (#128; issue #81).
- **Exit status**: every command exits with 1 when it prints an error. `check` and `design`
  exited with 0 on some errors (#133; issue #93).
- **Experiment design**: every design reader refuses a header with a duplicate or unnamed
  column. `RunInputs.design()` uses the strict reader (#130; issue #83). `load_design`
  returns `(design, changes)` and raises `DesignCheckError` for an unreadable file (#62).
- **Conversion records** are version 2, with each copy's SHA-256. Version 1 records
  (v0.4.0rc3 or earlier) are refused (PP-11c, #126; issue #87).
- `copy_changed_after_conversion` is an error that stops the run (PP-12, #132).
- `--memory-limit` must be a whole number of bytes above 0 (PP-11c, #126; issue #80).

### Added

- The intensity warning `channel_without_finite_pixels`, from the normalization brick's
  `unchecked_channels` (v0.3.3, normalization #57): an image channel without finite pixels,
  which the four intensity checks cannot see (#145).
- `RunInputs.open(output, experiment_root=None, masks_root=None)`, with `fovs()`,
  `pixel_sizes()`, `read_plane()`, `read_image()` (lazy), `mask_types()`, `read_mask()`
  (labels checked), `histograms()`, `design()` and `image_type()`. It is picklable.
  `testing.make_clean_run` writes a clean run for the bricks' tests (PP-6, #112).
  `unrecorded_files()` (PP-8b, #115).
- `discovery_report.json` and `.txt` on every run, also when it stops, with what was
  reused, recomputed, resumed and replaced (PP-7, #113).
- Calibration: `calibration.csv` in the output folder (a size or `pixels` per experiment,
  folder or image), recorded per axis with its source. CLI `calibrate`, `write_calibration`,
  `read_calibration`, `review_calibration` (PP-8, #114). No Z or T size is recorded for an
  image without that axis (`calibration_axis_absent`, PP-8c, #117).
- CLI `design` (`--repeat-group`, `--control`, `--no-control`, `--confirm`,
  `--confirm-all`) and `edit_design` / `DesignEdit`. `check` writes a prefilled design
  template (PP-8c, #117).
- Named-axis copies: CLI `convert EXPERIMENT --to FOLDER --axes ROLES` and
  `convert_experiment`. Images with axis errors are written as OME-TIFF with the confirmed
  roles; other images are copied byte for byte; the conversion record
  `.morphobricks-conversion.json` is written last (PP-11, #124). Copy SHA-256 and a single
  metadata epoch (PP-11c, #126; issues #87, #88, #92, #96). `preview_conversion` (PP-11b,
  #127).
- Staging and resume: each image's rows are staged in `.staging` and reused by the next run
  when their key and fingerprint still match. Crash-consistent publication through
  `.publish`, committed by the manifest's `os.replace` (PP-12, #132). Images that change
  during the run are `source_changed_during_run` (issue #90).
- Notebook: Google Colab and JupyterLab support, pinned to `RELEASE_TAG` (PP-8d, #118). The
  **Pixel sizes** and **Experiment design** cards, the **Mode** choice, the report, and
  **Remove the lock of a stopped run** (PP-10a, #120). The **Masks folder** field with mask
  axes per type (PP-10c, #122). **Describe the masks** (PP-10d, #123). **Make named-axis
  copies** (PP-11b, #127).
- `_cp_masks` and `_masks` mask suffixes (PP-5, #111).
- Code standards (design v0.4 §9) enforced by `tools/check.py --rules` with a shrink-only
  baseline (PP-0, #65). The pinned embedding API for MorphoRelate (PP-9, #119).
- Docs: the [migration guide](docs/migration-0.3-to-0.4.md), this changelog, and the
  [Colab hand check](docs/developer/colab-release-check.md) for the major release (PP-13). The roadmap
  (#116).
- Warnings `partial_pixel_size` (a pixel size along only one of X and Y) and
  `non_square_pixels` (X and Y not exactly equal in micrometres): bricks that measure
  lengths refuse such images (audit m5, plan §12 question 72).

### Fixed

- **A TIFF calibration that cannot be read is invalid, not absent** (round-2 audit, A-m6):
  `read_physical_sizes` caught every exception and logged it at debug level, so a file
  it could not read, or a programming error, read as an uncalibrated image. Now a file that
  cannot be opened as a TIFF (`TIFF_OPEN_ERRORS`: `OSError`, `ValueError` including
  `TiffFileError`, and the `TypeError` and `struct.error` tifffile raises on some damaged
  headers) and metadata whose bytes cannot be read (`METADATA_READ_ERRORS`: `OSError`,
  `struct.error`, `TiffFileError`; module `tiff_size_values`) give no sizes with the reason
  in `PhysicalSizes.invalid`, named by `invalid_physical_calibration`; no metadata is still
  no calibration; any other exception is raised, and a value that is not a path is a
  `TypeError`. An ImageJ resolution tag that tifffile dropped because it could not read it
  (it only logs), next to the other one, is named instead of leaving that axis silently
  uncalibrated. An ImageJ unit with neither resolution tag ("a unit without a resolution")
  is `invalid_physical_calibration` too, no longer uncalibrated with no reason (owner, 3
  November 2026; #143). `read_physical_sizes` gives a TIFF file without pages ("no pages")
  no sizes with the reason in `invalid`; the folder check reports such a file as the error
  `unreadable_tiff`, as before.

- **A child lying equally in two or more parents has no parent** (owner, 3 November 2026;
  plan §12 question 74, #143): `pair_counts` gave it the parent with the lower label index,
  so `inside` and `parents_with_N_children` depended on the label numbering. An exact equal
  largest overlap now gives no parent; when the share would make the child inside it is
  counted as `ambiguous_parent` (new evidence), shown by `masks`, the notebook and the
  relationship table. `mask_relationships.json` is report version 3.

- **A version 2 manifest names every image's position by its name** (round-2 audit, A-m5):
  the reader accepted a file entry without `position_id`, or with null, and `RunInputs`
  then keyed that position by `""`; an edited `position_id` was read as given. Version 2
  now requires it, equal to `position_id(relative_path)` (the image's name without its
  extension, D85), and refuses anything else naming the entry and the identifier its name
  gives (`ManifestFormatError`); the writer refuses the same, so a written manifest always
  opens. Every v0.4.0 writer recorded it this way, rc4 included (a committed rc4 manifest
  is read in the tests). Version 1 manifests are read for reporting as before.

- **One length written in any unit is one double in micrometres** (round-2 audit, B-m7):
  `to_micrometers` multiplied by a binary approximation of the factor, so `9` nm became
  `0.009000000000000001` µm while `0.009` µm stayed `0.009`, and a header in nm next to a
  `calibration.csv` in µm for the same size was not the same number (an exact comparison
  called the pixels non-square). Dividing by the integer factor would still leave about a
  fifth of such decimals 1 ULP apart (`108.37 / 1000` is `0.10837000000000001`). A length is
  now converted from the shortest decimal of its double (`repr`), its point moved by the
  unit's power of ten and rounded once by `float` (no binary factor, no `decimal` context):
  for a value parsed from a decimal of at most 15 significant digits that is the decimal
  written, so the same length in pm, Å, nm, µm, mm, cm or m gives the double `float` gives
  for it written in µm (`108.37` nm is `0.10837`). At 16 or 17 digits two decimals can give
  one double and the one written is not known. The result is still always positive and
  finite, and an overflow or underflow is still refused. **Sizes in micrometres computed
  from a unit other than µm may change by 1 ULP** (the last bit of the double); manifests
  are unchanged, as they record each size in its own unit; the 0.1 % rule
  (`same_pixel_size`) is not affected.

- **The identity rule is stated, and strict reuse is offered** (review of rc4, I3; owner, 3
  November 2026): reuse, resume and `RunInputs` identify a source by its metadata
  fingerprint (size and `mtime_ns`; for OME-Zarr the inventory of paths, sizes and times),
  whose known blind spot is a same-size rewrite with the time set back; the contract, the
  user guide and the docstrings now say so. The opt-in `RunMode(verify_content=True)` (CLI
  `--verify-content`, the notebook's "Verify each image's content" box) records each
  source's content SHA-256 (`files[].content_sha256`, `settings.verify_content`) and
  reuses earlier or staged rows only for the same content; `RunInputs` of such a run checks
  it at `open`, and every source is hashed again right before the commit. Its manifest is
  version 3, which v0.4.0rc4 and earlier refuse (#146). It is a recorded input; turning it
  on or off recomputes every row and is named. The default run is unchanged: its manifest
  is version 2 and has neither key (`verify_content` is written only when true).

- **Mount points below the experiment or masks folder are refused** (owner, 3 November
  2026): a bind mount is an ordinary folder to the walk, so its files from outside were
  read. A folder (or file) listed in Linux's `/proc/self/mountinfo`, or a folder, image or
  mask on another device than the selected folder, is the error `mounted_folder` naming
  it, in discovery, OME-Zarr stores, the masks folder, `check`, `run`, `convert` and
  `RunInputs` (`mounts.MountCheck`). A mount made after the walk started is not seen.
  Where no mount table can be read (macOS, BSD, Windows), only a mount of another device
  is seen: not a mounted single file of the same device, nor a same-device mount. The
  device is read with `os.stat` of the path: `os.DirEntry.stat()` reports `st_dev` 0 on
  Windows, which refused every folder there (review of #140).
- **The commit is flushed to disk** (review of rc4, I2): the output folder is flushed
  (`fsync`, POSIX) right after the manifest's rename, so a power cut after a run returned
  keeps the new generation. A run that finishes an earlier publication flushes it first.
- **Hard-linked images and masks are named** (owner, 3 November 2026): a file whose link
  count is above 1 is the warning `hard_linked_file`; it is read as before.

- Cross-brick test of 3 November 2026 (plan §12 question 73): `masks` accepts per-plane masks
  with a stated shared 2-D mask (`--mask-axes Nuclei=YX`) as `run` does, instead of
  `mask_planes_differ` (F1); `run` needs no `--axes` when every image names its axes (F9);
  a rerun that changes nothing leaves `run_manifest.json` byte-identical, keeping its
  `written_at`, so pinned manifest SHA-256s stay valid (F10); `output_locked` says a lock
  left by a process no longer running on this computer looks stale and how to remove it
  (also `convert`'s, for the folder of the copies; it is never removed on its own), `run`
  without `--axes` names the images' differing arrangements instead of `--axes None`, and a resumed run no longer says all rows were computed (F11); `convert --output` names
  the runs' output folder in the printed next commands, and `inconsistent_dimensions` says
  that named-axis copies keep each image's order (F8).
- Preprocessing audit of 3 November 2026 (plan §12 question 72): `read_plane` and
  `RunInputs.read_plane` no longer count histogram memory, so a 5000² float32 plane is read
  within the 1 GiB limit (I2); a header size in an unsupported unit (OME `pixel`) or without
  a unit is unknown in `pixel_sizes`, never a value without a unit (I3); `RunInputs.read_mask`
  and `read_plane` refuse a `z` or `t` outside the image with `IndexError`, a shared 2-D
  mask included (I5); `to_micrometers` accepts NumPy real scalars (m4); OME-XML in a TIFF
  that cannot be parsed is `invalid_physical_calibration`, no longer read as uncalibrated,
  and other errors reading TIFF sizes are no longer hidden (m6). An ImageJ resolution tag
  of another type is `invalid_physical_calibration`, and an OME-Zarr scale without a unit
  is named by `unsupported_pixel_size_unit` (review of #136).
- Output files get the permissions of a plain `open()` (your umask) instead of `0600`
  (PP-8c, #117).
- A stopped run says what it wrote (PP-8c, #117).
- `read_plane` and `read_mask` raise `TypeError` for a `z` or `t` that is not an integer
  (PP-8c, #117).
- The `masks` command uses the recorded inputs (PP-8c, #117).
- `--no-masks` after a run with stated mask axes was refused (PP-10c, #122).
- Malformed OME-Zarr calibrations, and header sizes that overflow or are not positive
  finite, give unknown sizes with `invalid_physical_calibration` (#129, #133; issues #94,
  #93). Every conversion to micrometres is positive and finite (`to_micrometers`).
- Technical-repeat folders whose images are all excluded are not counted (#130; issue #82).
- Changing the notebook's output folder reloads that folder's design (#130; issue #98).
- `--log` is checked before it is opened, and refused inside the inputs or on a protected
  output (#128; issue #99).
- `same_objects` is a one-to-one maximum matching; `mask_relationships.json` is report
  version 2 (#131; issue #67).
- `different_sizes` and `different_plane_counts` follow the confirmed roles (#131; issue
  #74).
- The conversion checks memory and free space before writing and refuses 64-bit integer
  images (PP-11, #124; issues #75, #76). The run reads the copies themselves (issue #79).
- An experiment or named-axis copies inside the masks folder are refused
  (`experiment_inside_masks`, `copies_inside_masks`), and so is a copy folder overlapping it
  (`copy_folder_overlaps_masks`; `convert --masks`, `masks_folder=`); `RunInputs.open`
  refuses a recorded run that breaks these rules (audit B1, 3 November 2026).
- `check`, `run`, `masks`, `design` and `calibrate` check the output folder against the
  masks folder, given or recorded, before writing anything (audit I1).
- `output_inside_experiment` and `copy_folder_overlaps_experiment` compare folders by
  device and inode too, as the masks-folder rules do, so `Exp/out` is inside `exp/` on a
  file system that ignores case (macOS, Windows), and discovery still skips that output
  folder (#135 review follow-up).
- Masks one pixel high or wide are read as 2-D `YX` masks (#63).
- Step 1 keeps an unreadable `experiment_design.csv` untouched (#61).
- The notebook starts from the inputs the earlier run in the output folder recorded: the
  exclusions, bins, histogram and intensity settings, image type and missing-axes answer,
  from the run's own rule (`run.planned.recorded_inputs`). An untouched notebook kept
  neither a CLI run's `--bins` nor its `--exclude` (audit I4; plan §12 question 71).

### Removed

- `convert_tiffs` and `zarr_export` (OME-Zarr copies in `<output>/ome_zarr`):
  `ConversionSettings`, `ConversionEstimate`, `estimate_conversion`, `OmeZarrWriter`,
  `ome_zarr_relative_path`. Also the CLI `--convert-tiff`, `--chunk-size`, `--compression`,
  `--compression-level` and `--pyramid-levels`, and the notebook's conversion card (PP-2,
  #66).
- The deprecated stand-ins of the code moved to `morphobricks_normalization` (`_moved`,
  `csv_io`, `dtypes`, `histogram`, `normalization`, `pooling`, `records` and their
  top-level names) (PP-2, #66).
- `check_declared_axes` and `declared_axes_transposed` (PP-2, #66).
- `find_masks(ome_zarr_labels=)` (PP-5, #111).
- `run_experiment(force_rebuild=)` and `--force-rebuild` (PP-7, #113).
- `notebook_options.PYRAMID_OPTIONS` (PP-10b, #121).
- The backup-and-restore publication protocol (PP-12, #132).
- Compatibility of `PhysicalSizes` pickles across versions is not guaranteed (owner
  decision, design v0.4 change log).

## 0.3.4 and earlier

See the release notes of the tags and [docs/plan.md](docs/developer/plan.md) §12, questions 33 to 41.
