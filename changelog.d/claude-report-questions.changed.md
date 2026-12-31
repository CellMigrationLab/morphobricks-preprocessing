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
