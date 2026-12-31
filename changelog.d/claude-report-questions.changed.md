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
- The section on light shows and names the strongest shadow, or else the darkest corner.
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
- An image, or a repeat, is less sharp when it has under half of the usual fine detail (images: 60 % before).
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
