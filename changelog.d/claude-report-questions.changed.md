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
- A brightness difference between repeats names both, the dimmest and the brightest, with their values.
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
