# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What did I image?

- 35 images: 2 conditions, 3 biological repeats in each.

- 3 channels: DNA, Actin, Tubulin.

- No control is marked. Is DMSO the control?

- 1 more image cannot be read and was left out: see the section on the files.

condition | day1 | day2 | day3 | all images

DMSO | 6 | 6 | 6 | 18

drug | 5 | 6 | 6 | 17

cyan: DNA · magenta: Actin · yellow: Tubulin50 µm

Merged image field_12.ome.tif · intensity display range set for each channel

DNA50 µm

DNA field_12.ome.tif · intensity display range 199 to 3,432

Actin50 µm

Actin field_12.ome.tif · intensity display range 200 to 1,251

Tubulin50 µm

Tubulin field_12.ome.tif · intensity display range 414 to 778

**Legend: Representative image of the DMSO condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat day1. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the DMSO condition. [Sample, staining] was imaged using [microscope, objective]. The merged image (DNA, cyan; Actin, magenta; Tubulin, yellow) and the individual channels (DNA, Actin and Tubulin) are displayed. The intensity display range was adjusted for each channel. Scale bar: 50 µm. Image selected from 18 fields of view, three biological repeats.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

### Also noted

### No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 5, Design, “Compared against”), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

condition | compared with | biological repeats | wells or dishes | images

DMSO | none | 3 | not described | 18

drug | none | 3 | not described | 17

### Images per technical repeat

condition | biological repeat | technical repeat | images

DMSO | day1 | not described | 6

DMSO | day2 | not described | 6

DMSO | day3 | not described | 6

drug | day1 | not described | 5

drug | day2 | not described | 6

drug | day3 | not described | 6

Data (CSV)

### Not the declared number of images

condition | biological repeat | declared | found

drug | day1 | 6 | 5

The folders were confirmed as biological repeats on 2026-01-01.

## What should I look at first?

- 11 things to check, the most serious first.

- 1 damaged image left out: field_12.ome.tif

- Two channels look exchanged in 1 image (drug; day3; DNA, Tubulin; 1 of 35 images)

- 1 pair of images holds the same pixels (DMSO; day1; 2 of 35 images)

- 1 pair of images may show the same field (DMSO; day1; DNA; 2 of 35 images)

- The outlines of Cells, Nuclei may not match the image in field_09.ome.tif (DMSO; day1; 1 of 35 images)

- Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm

- Repeats differ in Actin, up to 11-fold (drug, DMSO) (day2, day3; 12 of 35 images)

- 1 image looks less sharp than the others (DMSO; day2; Actin, Tubulin, DNA; 1 of 35 images)

3 more in the Details.

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 8 of 35 images are named by a check of single images or masks.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; many objects without a partner, and masks that each lie inside one another

- Not assessed:

- Is the light even across the image? fixed shadows (that needs 30 images in a repeat).

- Is any image there twice? 12 of 35 images (too few bright spots in the channel compared, so only a field at about the same place would be found (1 image); another pixel size than the rest, or none known, so not compared with the rest (11 images)).

**Details**

what was found | section | images | can look like a difference between conditions

1 | 1 damaged image left out: field_12.ome.tif | Were all my images read, with the right size? | - | yes

2 | Two channels look exchanged in 1 image | Are the channels tagged correctly? | 1 | yes

3 | 1 pair of images holds the same pixels | Is any image there twice? | 2 | yes

4 | 1 pair of images may show the same field | Is any image there twice? | 2 | yes

5 | The outlines of Cells, Nuclei may not match the image in field_09.ome.tif | Do the masks belong to these images? | 1 | yes

6 | Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm | Were all my images read, with the right size? | - | yes

7 | Repeats differ in Actin, up to 11-fold (drug, DMSO) | Are the repeats of each condition alike? | 12 | yes

8 | 1 image looks less sharp than the others | Is every image in focus? | 1 | yes

9 | Saturated signal in 1 image (26,835 pixels) | Is the signal too bright or cut off? | 1 | yes

10 | No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif | Does every object have an outline? | 1 | yes

11 | 3 images are unlike the others of their repeat | Which images are unlike the others? | 3 | yes

12 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

13 | Tubulin: a repeat differs from the others only by drug/day3/field_05.ome.tif (note) | Are the repeats of each condition alike? | 1 | no

14 | Mask of excluded image (note) | Do the masks belong to these images? | - | yes

15 | 1 image has an unusual share of cut outlines (note) | Does every object have an outline? | 1 | yes

16 | Few whole outlines: Cells in 1 of 35 images, Nuclei in 1 of 35 images (note) | Does every object have an outline? | 2 | yes

The findings marked “note” are facts to know, not faults.

## Were all my images read, with the right size? ⚠️ Please check

- 1 damaged image left out: field_12.ome.tif.

- Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm.

- Every image has 400 × 400 pixels (height × width). The area they show differs or may differ: see the finding on their size.

### What to do

- 1 damaged image left out: field_12.ome.tif. Copy or export the damaged images again, then run again: the next run reads them.

- Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm. Check the pixel sizes in the table. If one is wrong, state the right one on the notebook's pixel size card or with the calibrate command, and run preprocessing again.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

### 1 damaged image left out: field_12.ome.tif

- 1 image cannot be read and was left out: drug/day1/field_12.ome.tif: the file is incomplete: it opens as one plane, but its header says more follow and the end of the file is missing (an interrupted copy or download, or a full disk). Copy or save it again. The file may be damaged or incomplete. Such an image is missing from every result. It is never counted as a field without objects.

### Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm

Every image has 400 × 400 pixels (height × width), but the size of a pixel goes from 0.5 µm to 0.8 µm. By these sizes, the largest image shows 2.6 times the area of the smallest (40,000 to 102,400 µm²). A larger area can hold more objects. The same object does not cover the same number of pixels in every image. The image measures on this page (such as focus and the correlation of neighbouring pixels) are computed on pixels, so they are not directly comparable between images with different pixel sizes.

What to do next

- If the pixel sizes are right, compare numbers and totals per area, not per image.

- Measure lengths and areas in µm, not in pixels. Small objects and fine texture can look different where a pixel is larger.

area (µm²) | height × width (µm) | size of a pixel | height × width (pixels) | images | conditions | which images

40,000 | 200 × 200 | 0.5 µm | 400 × 400 | 23 | DMSO, drug | DMSO/day1/field_00.ome.tif, DMSO/day1/field_03.ome.tif, DMSO/day1/field_06.ome.tif, DMSO/day1/field_09.ome.tif, DMSO/day1/field_12.ome.tif, DMSO/day1/field_15.ome.tif and 17 more

102,400 | 320 × 320 | 0.8 µm | 400 × 400 | 12 | DMSO, drug | DMSO/day3/field_02.ome.tif, DMSO/day3/field_05.ome.tif, DMSO/day3/field_08.ome.tif, DMSO/day3/field_11.ome.tif, DMSO/day3/field_14.ome.tif, DMSO/day3/field_17.ome.tif and 6 more

“Please check” from 1.25 times the smallest area.

height × width (pixels) | pixel size X | from | pixel size Y | from | images

400 × 400 | 0.5 µm | header | 0.5 µm | header | 23

400 × 400 | 0.8 µm | header | 0.8 µm | header | 12

### Files left out of every result

file | why

drug/day1/field_12.ome.tif | the file is incomplete: it opens as one plane, but its header says more follow and the end of the file is missing (an interrupted copy or download, or a full disk). Copy or save it again

## Are the channels tagged correctly? ⚠️ Please check

- Each channel image is compared with the images of all channels in the other biological repeats, using its intensity and texture measures.

- Two channels look exchanged in 1 image.

- Not assessed: one stain leaking into another channel, and an exchange made in the same way in every repeat.

**Legend: Similarity of each channel to itself in the other biological repeats**

How to read this

For each image of a channel, the 10 most similar images are found among all channels in the other biological repeats, by intensity and texture (equally many in each repeat; fewer when there are few images). The number is how many of them carry the same channel name: 100 %, the channel looks like itself there; 0 %, it looks like other channels. Each row is one well or dish. "Like" names the channel it looks like, where the check names it. Point at a square to see all the shares. No statistical test was performed.

For a figure legend

Similarity of each channel to itself in the other biological repeats. Each channel image was compared with the images of all channels in the other biological repeats, using intensity and texture measures, each divided by its standard deviation within a channel. The percentage of the 10 most similar images that carry the same channel name is displayed (mean of the images; darker squares indicate higher values). Each row is one well or dish (n = 11-12 fields of view per repeat, three biological repeats).

DNA50 µm

Look at this one first field_05.ome.tif · DNA: 100% of the most similar images elsewhere are Tubulin · intensity display range 198 to 3,435

DNA50 µm

A typical one of the same repeat (number 1) field_02.ome.tif · drug, day3 · intensity display range 198 to 3,435

Tubulin50 µm

Number 2 field_05.ome.tif · Tubulin: 100% of the most similar images elsewhere are DNA · intensity display range 420 to 764

Tubulin50 µm

A typical one of the same repeat (number 2) field_02.ome.tif · drug, day3 · intensity display range 420 to 764

**Legend: Channels that look different from the same channel elsewhere**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each box holds images and the typical image they are compared with. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Channels that look different from the same channel elsewhere. The DNA and Tubulin channels are displayed. Images are displayed in this order: drug, day3, drug/day3/field_05.ome.tif (DNA); drug, day3, drug/day3/field_02.ome.tif, for comparison (DNA); drug, day3, drug/day3/field_05.ome.tif (Tubulin); drug, day3, drug/day3/field_02.ome.tif, for comparison (Tubulin). All images of a channel have the same intensity display range (DNA, 198 to 3,435; Tubulin, 420 to 764). Scale bar: 50 µm.

### What to do

- Compare the channels of this image with those of another image of its repeat.

- If they are exchanged, correct the order of the channels, then run preprocessing again.

This assumes: most images of the other repeats have the right channel names. With two repeats that disagree, both can be named: this check cannot tell which one is right. Two stains that look alike, such as those of the endoplasmic reticulum and of RNA, can be exchanged without being named.

**Details**

### Two channels look exchanged in 1 image

Most of the images elsewhere that are most like each of these channels carry the name of the other one.

where | channel or mask | what was found

drug/day3/field_05.ome.tif | DNA | 100% of the most similar images elsewhere are Tubulin

drug/day3/field_05.ome.tif | Tubulin | 100% of the most similar images elsewhere are DNA

**Dig into the numbers: the share of every channel among the most similar images, for each well or dish**

condition | biological repeat | well or dish | channel | DNA | Actin | Tubulin

DMSO | day1 | not described | Actin | 0% | 100% | 0%

DMSO | day1 | not described | DNA | 97% | 0% | 3%

DMSO | day1 | not described | Tubulin | 7% | 0% | 93%

DMSO | day2 | not described | Actin | 0% | 100% | 0%

DMSO | day2 | not described | DNA | 82% | 17% | 2%

DMSO | day2 | not described | Tubulin | 5% | 0% | 95%

DMSO | day3 | not described | Actin | 0% | 100% | 0%

DMSO | day3 | not described | DNA | 100% | 0% | 0%

DMSO | day3 | not described | Tubulin | 0% | 0% | 100%

drug | day1 | not described | Actin | 0% | 100% | 0%

drug | day1 | not described | DNA | 96% | 0% | 4%

drug | day1 | not described | Tubulin | 4% | 0% | 96%

drug | day2 | not described | Actin | 0% | 100% | 0%

drug | day2 | not described | DNA | 95% | 0% | 5%

drug | day2 | not described | Tubulin | 5% | 0% | 95%

drug | day3 | not described | Actin | 0% | 100% | 0%

drug | day3 | not described | DNA | 83% | 0% | 17%

drug | day3 | not described | Tubulin | 17% | 0% | 83%

Limits: the 10 nearest images; an exchange from 60% of them with the other's name, for both channels; unlike itself up to 10% with its own name.

channel ID | declared name | names in the image headers

Actin | none | none in the headers

DNA | none | none in the headers

Tubulin | none | none in the headers

### Channels of the files, in stored order

condition | biological repeat | technical repeat | channel IDs | header names | images

DMSO | day1 | not described | DNA, Actin, Tubulin | none | 6

DMSO | day2 | not described | DNA, Actin, Tubulin | none | 6

DMSO | day3 | not described | DNA, Actin, Tubulin | none | 6

drug | day1 | not described | DNA, Actin, Tubulin | none | 5

drug | day2 | not described | DNA, Actin, Tubulin | none | 6

drug | day3 | not described | DNA, Actin, Tubulin | none | 6

## Are the repeats of each condition alike? ⚠️ Please check

- Each biological repeat is compared with the other repeats of the same condition.

- Repeats differ in Actin, up to 11-fold (drug, DMSO).

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

DNA

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the DNA channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the DNA channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Actin ⚠

compared with the other repeats: alike 2.6× or more, up or down

Median intensity: drug, day1 (0.17×), drug, day3 (0.18×). Not named: the repeat furthest from the others is, or both ends when none stands apart.

Brightest pixels: drug, day1 (0.18×), drug, day3 (0.36×). Not named: the repeat furthest from the others is, or both ends when none stands apart.

Background: drug, day1 (0.17×), drug, day2 (11×), drug, day3 (0.17×). Not judged: this column has no limit and is shown to compare.

**Legend: Differences between the biological repeats of each condition in the Actin channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the Actin channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Tubulin

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the Tubulin channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the Tubulin channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

### What to do

- See the map of the repeats: which channel, which condition? The repeats are named in the Details.

- Look at the images of those repeats: less in the image, a different focus or a different staining?

- If all images of a repeat are faulty, you can leave the repeat out. Repeats also differ when nothing is wrong.

At the microscope: use the same exposure, light and gain for all repeats, and stain them alike.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal intensity does not prove it. Only then does a difference come from the staining or the biology.

**Details**

### Repeats differ in Actin, up to 11-fold (drug, DMSO)

3 differences of 1.5-fold or more between the repeats of the same condition. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. The median intensity is that of whole images, so a repeat with more stained material per image has a higher one even when all is stained the same.

- Actin, median intensity: 11-fold in drug (day2 higher)

- Actin, brightest pixels: 1.85 to 9.41-fold in DMSO (day3 higher), drug (day2 higher)

### Also noted

### Tubulin: a repeat differs from the others only by drug/day3/field_05.ome.tif

Without drug/day3/field_05.ome.tif, which is named by another check, the repeats differ less than 1.5-fold in Tubulin (drug). The value of a repeat is the mean of its images, so one image can change it.

- Decide about this image. The other images of its repeat are not in question.

This may come from another finding. Look there first: 3 images are unlike the others of their repeat

Without drug/day3/field_05.ome.tif, which is named by another check, the repeats differ less than 1.5-fold in Tubulin (drug).

DNA

**Legend: Measures of the DNA channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: day1, day2, day3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Dark outline: an image flagged by a check of the intensity in this channel. No statistical test was performed.

For a figure legend

Measures of the DNA channel in each biological repeat. Each dot represents one field of view (n = 5-6 fields of view per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the mean of each repeat. Fields of view with a dark outline were flagged by a check of the intensity.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 6 | 960000 | 189 | 210 | 3580

DMSO | day2 | 6 | 960000 | 190 | 215 | 3543

DMSO | day3 | 6 | 960000 | 191 | 216 | 3584

drug | day1 | 5 | 800000 | 188 | 213 | 3555

drug | day2 | 6 | 960000 | 190 | 215 | 3554

drug | day3 | 6 | 960000 | 197 | 222 | 3604

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the DNA channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the DNA channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line.

Actin ⚠

⚠ a repeat named by a check, in this measurethe other repeats

**Legend: Measures of the Actin channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: day1, day2, day3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Orange with ⚠: a repeat named by a check, in the measure in which it is named. Dark outline: an image flagged by a check of the intensity in this channel. No statistical test was performed.

For a figure legend

Measures of the Actin channel in each biological repeat. Each dot represents one field of view (n = 5-6 fields of view per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the mean of each repeat. Repeats in orange, with ⚠, were flagged by a check. Fields of view with a dark outline were flagged by a check of the intensity.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 6 | 960000 | 190 | 228 | 1282

DMSO | day2 | 6 | 960000 | 192 | 276 | 1275

DMSO | day3 | 6 | 960000 | 193 | 248 | 2383

drug | day1 | 5 | 800000 | 190 | 236 | 1273

drug | day2 | 6 | 960000 | 192 | 495 | 65535

drug | day3 | 6 | 960000 | 193 | 247 | 2361

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the Actin channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the Actin channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line. Dashed lines indicate the repeats that differ from the others of their condition.

Tubulin

**Legend: Measures of the Tubulin channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: day1, day2, day3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Dark outline: an image flagged by a check of the intensity in this channel. No statistical test was performed.

For a figure legend

Measures of the Tubulin channel in each biological repeat. Each dot represents one field of view (n = 5-6 fields of view per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the mean of each repeat. Fields of view with a dark outline were flagged by a check of the intensity.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 6 | 960000 | 390 | 441 | 785

DMSO | day2 | 6 | 960000 | 393 | 461 | 787

DMSO | day3 | 6 | 960000 | 393 | 455 | 796

drug | day1 | 5 | 800000 | 390 | 456 | 801

drug | day2 | 6 | 960000 | 393 | 455 | 805

drug | day3 | 6 | 960000 | 191 | 448 | 3303

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the Tubulin channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the Tubulin channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line.

Each repeat's value is the mean of its images' values, for the median intensity and for the brightest pixels (for a stain that covers less than half of an image). Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

**Dig into the numbers: every comparison of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats of each condition, in each channel**

How to read this

Each square is one condition and channel: the repeat with the highest intensity divided by the one with the lowest, in the median intensity or the brightest pixels, whichever differs more. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition, in each channel. The highest mean of a biological repeat was divided by the lowest; the mean of a repeat is that of its images (median of the pixel intensities or 99.8th percentile of the pixel intensities, whichever differs more). The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold (three biological repeats per condition). Ratios in bold were flagged by a check (from 1.5-fold).

**Every comparison**

condition | channel | measurement | fold | lowest | highest | flagged

drug | Actin | median intensity | 11 | day1 (227) | day2 (2,502) | yes

drug | Actin | brightest pixels | 9.41 | day1 (1,274) | day2 (11,998) | yes

DMSO | Actin | brightest pixels | 1.85 | day2 (1,271) | day3 (2,356) | yes

drug | Tubulin | brightest pixels | 1.59 | day1 (779) | day3 (1,241) | no: under the limit without the images named elsewhere

DMSO | Actin | median intensity | 1.18 | day1 (223) | day2 (264) | no

drug | DNA | median intensity | 1.18 | day1 (212) | day3 (250) | no

drug | DNA | brightest pixels | 1.12 | day3 (3,157) | day2 (3,551) | no

drug | Tubulin | median intensity | 1.08 | day3 (404) | day2 (437) | no

DMSO | Tubulin | median intensity | 1.05 | day1 (426) | day2 (447) | no

DMSO | DNA | brightest pixels | 1.05 | day2 (3,429) | day3 (3,590) | no

DMSO | DNA | median intensity | 1.03 | day1 (209) | day2 (215) | no

DMSO | Tubulin | brightest pixels | 1.02 | day1 (772) | day3 (784) | no

## Do the conditions differ within a repeat? To know

- DMSO is divided by drug in each biological repeat.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions (35 of 35 images).

- The largest difference in intensity is 0.11× (Actin, median intensity: DMSO ÷ drug in day2). It is shown, not judged.

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

DNA

DMSO ÷ drug: alike 2.6× or more, up or down

**Legend: Difference between DMSO and drug within each biological repeat in the DNA channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of drug in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and drug within each biological repeat in the DNA channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of drug in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Actin

DMSO ÷ drug: alike 2.6× or more, up or down

**Legend: Difference between DMSO and drug within each biological repeat in the Actin channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of drug in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and drug within each biological repeat in the Actin channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of drug in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Tubulin

DMSO ÷ drug: alike 2.6× or more, up or down

**Legend: Difference between DMSO and drug within each biological repeat in the Tubulin channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of drug in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and drug within each biological repeat in the Tubulin channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of drug in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: the conditions of a repeat were stained and imaged alike, which this page cannot see. Only then does a difference between them come from the condition.

**Details**

### How each condition was imaged, and its intensity

condition | pixel size | Actin: median intensity | Actin: brightest pixels | DNA: median intensity | DNA: brightest pixels | Tubulin: median intensity | Tubulin: brightest pixels

DMSO | 0.5 x 0.5 µm, 0.8 x 0.8 µm | 234 | 1,290 | 212 | 3,558 | 432 | 772

drug | 0.5 x 0.5 µm, 0.8 x 0.8 µm | 238 | 1,308 | 215 | 3,552 | 439 | 790

The settings in the table are those that differ between images. The intensity is the median of the images of the condition. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

**Dig into the numbers: the intensity of each repeat, by condition**

DNA

**Legend: Intensity of the DNA channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: day1, day2, day3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the DNA channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 18 | 210 | 216

drug | 3 | 17 | 213 | 222

Actin

**Legend: Intensity of the Actin channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: day1, day2, day3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the Actin channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 18 | 228 | 276

drug | 3 | 17 | 236 | 495

Tubulin

**Legend: Intensity of the Tubulin channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: day1, day2, day3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the Tubulin channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 18 | 441 | 461

drug | 3 | 17 | 448 | 456

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

## Is the light even across the image? ➖ Partly checked

- Looked for and not found: dark corners (35 of 35 images).

- The darkest corner has 93 % of the brightness of the centre (Actin, repeat day2).

- With under 30 images in a repeat, only a corner more than 30 % darker than the centre is named.

- Not assessed: fixed shadows (that needs 30 images in a repeat); whether the sample was tilted, which can look the same as uneven light.

DNA

0.3× 1.2× the intensity at the centre, in all the pictures

100 %100 %100 %100 %

day1 · 11 images

100 %100 %100 %100 %

day2 · 12 images

100 %100 %100 %100 %

day3 · 12 images

**Legend: Illumination profile of the DNA channel**

How to read this

Each picture is the usual brightness at each place of the image, over all the images of one biological repeat. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample. The number in a corner is its brightness as a share of the centre; orange: darker than the limit. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the DNA channel. The median of all fields of view is displayed for day1, day2 and day3, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 11-12 fields of view per profile).

Actin

0.3× 1.2× the intensity at the centre, in all the pictures

106 %100 %115 %112 %

day1 · 11 images

100 %101 %97 %93 %

day2 · 12 images

97 %121 %108 %116 %

day3 · 12 images

**Legend: Illumination profile of the Actin channel**

How to read this

Each picture is the usual brightness at each place of the image, over all the images of one biological repeat. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample. The number in a corner is its brightness as a share of the centre; orange: darker than the limit. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the Actin channel. The median of all fields of view is displayed for day1, day2 and day3, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 11-12 fields of view per profile).

Tubulin

0.3× 1.2× the intensity at the centre, in all the pictures

103 %101 %105 %105 %

day1 · 11 images

101 %101 %100 %98 %

day2 · 12 images

101 %107 %102 %104 %

day3 · 12 images

**Legend: Illumination profile of the Tubulin channel**

How to read this

Each picture is the usual brightness at each place of the image, over all the images of one biological repeat. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample. The number in a corner is its brightness as a share of the centre; orange: darker than the limit. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the Tubulin channel. The median of all fields of view is displayed for day1, day2 and day3, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 11-12 fields of view per profile).

### Darkest corner of each repeat and channel

**Legend: Intensity of the darkest corner relative to the centre**

How to read this

Each number is the intensity of the darkest corner as a share of the centre. 100 %: as bright as the centre. Stronger blue: darker corner. Framed: darker than the limit. The limit is 80 % from 30 images of a repeat, 70 % with fewer. No statistical test was performed.

For a figure legend

Intensity of the darkest corner relative to the centre. Each square is one channel in one biological repeat: the median of its fields of view, each divided by its own median intensity. Shades of blue, darker corners; framed, darker than the limit of the check.

This assumes: the sample lies at another place in each image, so that what stays at one place is the light.

**Details**

- Nothing found in what was assessed.

- With 10 to 29 images in a repeat, only strong uneven light is looked for: a corner more than 30 % darker than the centre (provisional limit). Fixed shadows are not looked for, because a sample that lies in one place looks the same.

- Pixel values are used as stored: a camera offset (the value of an image without light) is not taken off. With an offset, shadows and dark corners look weaker than they are, and can be missed altogether.

- A shadow in only some images of a repeat looks weaker, or is missed.

repeat | channel | images | darkest corner / centre | shadow: darker by | shadow: share of the image

day1 | DNA | 11 | 1.00 | not judged | -

day1 | Actin | 11 | 1.00 | not judged | -

day1 | Tubulin | 11 | 1.01 | not judged | -

day2 | DNA | 12 | 1.00 | not judged | -

day2 | Actin | 12 | 0.93 | not judged | -

day2 | Tubulin | 12 | 0.98 | not judged | -

day3 | DNA | 12 | 1.00 | not judged | -

day3 | Actin | 12 | 0.97 | not judged | -

day3 | Tubulin | 12 | 1.01 | not judged | -

## Is every image in focus? ⚠️ Please check

- 1 image looks less sharp than the others.

- An image is named below 60 % of the usual sharpness. With several channels, two of them or more must be below it: in one alone, few cells or bright debris are the usual reason. These are listed in Details.

- Not assessed: blur in a part of an image.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Sharpness of each image relative to its biological repeat**

How to read this

Each dot is one image. 100 % is the usual sharpness of its condition, biological repeat and channel. With several channels, the value is that of the second least sharp channel: an image is named when two channels are below the line. No statistical test was performed.

For a figure legend

Sharpness of each image relative to its biological repeat. Each dot represents one field of view (fine detail relative to the median image of the same condition, biological repeat and channel). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Red circles indicate fields of view named by this check. The dashed line indicates the limit of the check (limit: 60 %). The channel is written beside the values furthest beyond the limit.

Actin ⚠

Actin50 µm

The least sharp image field_04.ome.tif · Actin: 48 % of the usual sharpness · intensity display range 200 to 1,258

Actin50 µm

A typical one of the same repeat field_07.ome.tif · DMSO, day2 · intensity display range 200 to 1,258

**Legend: The least sharp image**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The least sharp image. The Actin channel is displayed. Images are displayed in this order: DMSO, day2, DMSO/day2/field_04.ome.tif, Actin: 48 % of the usual sharpness; DMSO, day2, DMSO/day2/field_07.ome.tif, for comparison. The intensity display range is 200 to 1,258 for all images. Scale bar: 50 µm.

DNA ⚠

DNA50 µm

The least sharp image field_04.ome.tif · DNA: 51 % of the usual sharpness · intensity display range 192 to 3,410

DNA50 µm

A typical one of the same repeat field_01.ome.tif · DMSO, day2 · intensity display range 192 to 3,410

**Legend: The least sharp image**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The least sharp image. The DNA channel is displayed. Images are displayed in this order: DMSO, day2, DMSO/day2/field_04.ome.tif, DNA: 51 % of the usual sharpness; DMSO, day2, DMSO/day2/field_01.ome.tif, for comparison. The intensity display range is 192 to 3,410 for all images. Scale bar: 50 µm.

Tubulin ⚠

Tubulin50 µm

The least sharp image field_04.ome.tif · Tubulin: 48 % of the usual sharpness · intensity display range 386 to 750

Tubulin50 µm

A typical one of the same repeat field_10.ome.tif · DMSO, day2 · intensity display range 386 to 750

**Legend: The least sharp image**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The least sharp image. The Tubulin channel is displayed. Images are displayed in this order: DMSO, day2, DMSO/day2/field_04.ome.tif, Tubulin: 48 % of the usual sharpness; DMSO, day2, DMSO/day2/field_10.ome.tif, for comparison. The intensity display range is 386 to 750 for all images. Scale bar: 50 µm.

### What to do

- Look at the image at full size: is it blurred?

- If it is blurred, decide whether you can use it for what you want to measure. If it is sharp, keep it.

- To leave it out, list it under “Exclude images” in the notebook, or add --exclude IMAGE on the command line, then run preprocessing again.

At the microscope: check the autofocus and its offset, and take the image again.

This assumes: most images of a repeat are sharp: each is compared with them only. A blur of about 1 pixel, or one that all images share, is mostly missed.

**Details**

### 1 image looks less sharp than the others

Less than 60% of the fine detail of the typical image of the same condition, repeat and channel. A blurred image gives this. Few cells or bright debris can give the same.

where | channel or mask | what was found

DMSO/day2/field_04.ome.tif | Actin | 48 % of the usual sharpness

DMSO/day2/field_04.ome.tif | Tubulin | 48 % of the usual sharpness

DMSO/day2/field_04.ome.tif | DNA | 51 % of the usual sharpness

**Dig into the numbers: sharpness of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

**Show the table: 27 rows, with measure, channel, planes, lowest, median, highest**

measure | channel | planes | lowest | median | highest

Normalised variance | Actin | 35 | 0.344135 | 0.5721 | 0.87725

Normalised variance | DNA | 35 | 0.0702959 | 2.59176 | 2.77375

Normalised variance | Tubulin | 35 | 0.0373523 | 0.0644419 | 2.74642

Tenengrad (central differences) | Actin | 35 | 0.00778791 | 0.0287524 | 0.0439342

Tenengrad (central differences) | DNA | 35 | 0.00363998 | 0.212312 | 0.226837

Tenengrad (central differences) | Tubulin | 35 | 0.000941185 | 0.00334041 | 0.223912

Variance of the Laplacian | Actin | 35 | 0.00263441 | 0.0125175 | 0.0161459

Variance of the Laplacian | DNA | 35 | 0.00398148 | 0.0784486 | 0.0840506

Variance of the Laplacian | Tubulin | 35 | 0.00227647 | 0.00359161 | 0.0826839

Neighbour correlation at 1 px | Actin | 35 | 0.985518 | 0.986567 | 0.994038

Neighbour correlation at 1 px | DNA | 35 | 0.977985 | 0.978343 | 0.989855

Neighbour correlation at 1 px | Tubulin | 35 | 0.978291 | 0.984784 | 0.991402

Neighbour correlation at 4 px | Actin | 35 | 0.828792 | 0.837339 | 0.913961

Neighbour correlation at 4 px | DNA | 35 | 0.731414 | 0.735911 | 0.849573

Neighbour correlation at 4 px | Tubulin | 35 | 0.73491 | 0.835494 | 0.911676

Neighbour correlation at 16 px | Actin | 35 | 0.10073 | 0.114806 | 0.164034

Neighbour correlation at 16 px | DNA | 35 | -0.100632 | -0.0980545 | 0.105263

Neighbour correlation at 16 px | Tubulin | 35 | -0.0990327 | 0.115681 | 0.165975

Local variance, median tile | Actin | 35 | 0.328611 | 0.558045 | 0.841454

Local variance, median tile | DNA | 35 | 0.0666622 | 2.48133 | 2.84709

Local variance, median tile | Tubulin | 35 | 0.0337615 | 0.0615702 | 2.59603

Local variance, 10th percentile tile | Actin | 35 | 0.250223 | 0.435335 | 0.658571

Local variance, 10th percentile tile | DNA | 35 | 0.0524902 | 1.42736 | 1.76827

Local variance, 10th percentile tile | Tubulin | 35 | 0.0285733 | 0.0501875 | 1.4914

Unevenness of tile means | Actin | 35 | 0.126431 | 0.174318 | 0.223188

Unevenness of tile means | DNA | 35 | 0.0612364 | 0.203339 | 0.245702

Unevenness of tile means | Tubulin | 35 | 0.042736 | 0.0555688 | 0.191578

**What each measure is**

measure | column of image_qc.csv | what it is | range | what else changes it

Normalised variance | normalized_variance | Variance over the squared mean (the squared coefficient of variation). | 0 or more | Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tenengrad (central differences) | tenengrad | Mean squared central difference in X and Y over the squared mean. | 0 or more | Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone; not the Sobel Tenengrad. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Variance of the Laplacian | laplacian_variance | Variance of the 4-neighbour Laplacian over the squared mean. | 0 or more | Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Neighbour correlation at 1 px | correlation_1 | Pearson correlation of each pixel with the pixel 1 to the right and 1 below (the mean of the two directions). | -1 to 1 | Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Neighbour correlation at 4 px | correlation_4 | Pearson correlation of each pixel with the pixel 4 to the right and 4 below (the mean of the two directions). | -1 to 1 | Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Neighbour correlation at 16 px | correlation_16 | Pearson correlation of each pixel with the pixel 16 to the right and 16 below (the mean of the two directions). | -1 to 1 | Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Local variance, median tile | local_focus_median | Median over a grid of 8 x 8 tiles of each tile's variance over the squared mean. | 0 or more | Descriptive, best read on dense fields. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Local variance, 10th percentile tile | local_focus_p10 | 10th percentile over the 64 tiles of each tile's variance over the squared mean. | 0 or more | Sensitive to content coverage, especially in sparse fields: it falls with the share of empty tiles as well as with blur, so it is not a direct measure of blur. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Unevenness of tile means | tile_mean_cv | Standard deviation of the 64 tile means over their mean. | 0 or more | Uneven content or illumination, not illumination alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

## Is the signal too bright or cut off? ⚠️ Please check

- Saturated signal in 1 image (26,835 pixels).

- The most saturated: 45 % of the signal of an image (drug/day2/field_07.ome.tif, Actin: 26,835 pixels). Those spots are brighter than measured. An image is named from 5 % of its signal or 1 % of all its pixels, so a few pixels are enough where the signal is small.

- Not assessed: whether the signal is too weak.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Saturated part of the signal of each image**

How to read this

Each dot is one image, in its most saturated channel: the share of its signal (the pixels above the image's own threshold) that is at the highest value the files can hold. No statistical test was performed.

For a figure legend

Saturated part of the signal of each image. Each dot represents one field of view (pixels at the highest value as a share of the pixels above the Otsu threshold, in the channel with the largest share). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Red circles indicate fields of view named by this check. The dashed line indicates the limit of the check (limit: 5 %). The channel is written beside the values furthest beyond the limit.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Saturated pixels of each image**

How to read this

Each dot is one image, in its most saturated channel: the share of all its pixels, the background included, that is at the highest value the files can hold. No statistical test was performed.

For a figure legend

Saturated pixels of each image. Each dot represents one field of view (pixels at the highest value as a share of all pixels, in the channel with the largest share). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Red circles indicate fields of view named by this check. The dashed line indicates the limit of the check (limit: 1 %). The channel is written beside the values furthest beyond the limit.

Actin50 µm

Look at this one first field_07.ome.tif · saturated, in blue: 45 % of the signal · intensity display range 193 to 1,254

Actin50 µm

A typical one of the same repeat field_16.ome.tif · drug, day2 · intensity display range 193 to 1,254

**Legend: Images with a signal that is cut off**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pixels that are cut off are blue. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images with a signal that is cut off. The Actin channel is displayed. Images are displayed in this order: drug, day2, drug/day2/field_07.ome.tif, saturated, in blue: 45 % of the signal; drug, day2, drug/day2/field_16.ome.tif, for comparison. Pixels at the highest value (65,535) are shown in blue. The intensity display range is 193 to 1,254 for all images. Scale bar: 50 µm.

### Intensity range used in each channel

As a share of 65,535, the highest value the files can hold. Usual image: the median of all images, each by its 99.8th percentile. Shown only: no limit, no warning.

channel | usual image | highest pixel | highest value | pixels at it | image

Actin | 1.99 % | 100 % | 65,535 | 26,835 | drug/day2/field_07.ome.tif

DNA | 5.42 % | 6.26 % | 4,100 | 1 | drug/day2/field_04.ome.tif

Tubulin | 1.19 % | 5.83 % | 3,821 | 1 | drug/day3/field_05.ome.tif

### What to do

- In these images the true brightness of this channel is higher than measured, so comparisons of brightness are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

At the microscope: lower the exposure, the laser power or the detector gain until the cells are below the highest value. Single bright specks at it do not matter.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

### Saturated signal in 1 image (26,835 pixels)

Many of the brightest pixels are at the highest value the files can hold, so their true brightness is lost. The signal is what is brighter than the image's own threshold; the empty background is left out.

- drug/day2/field_07.ome.tif, Actin: 45 % of the signal, 17 % of the whole image

- Pixels at 0: none found.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

drug/day2/field_07.ome.tif | Actin | 17 % | 45 % | 37 %

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger: the share of the signal, the pixels above the image's own threshold (Otsu). It is not judged where less than 0.1 % of the image is signal. The other 104 of 105 image channels have none. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

## Which images are unlike the others? ⚠️ Please check

- 3 images are unlike the others of their repeat.

- Each image is compared with the other images of its condition and biological repeat, in ten measures of each channel.

- An image is named above 2.5 times the usual distance from the others: 3 of the 35 images compared.

- The most unusual image: drug/day2/field_07.ome.tif, in Actin (39.8 times the usual distance).

- Not assessed: a fault no larger than the differences within a small, varied group of images.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distance of each image from the other images of its biological repeat**

How to read this

Each dot is one image, in its most unusual channel. Ten measures of the image are compared with the other images of its condition and biological repeat and give one distance. 1 is the usual image of the experiment. The axis is logarithmic: equal steps are equal ratios. No statistical test was performed.

For a figure legend

Distance of each image from the other images of its biological repeat. Each dot represents one field of view (distance from the other images of the same condition and biological repeat, relative to the median image of the experiment). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Red circles indicate fields of view named by this check. Values are displayed on a logarithmic scale. The dashed line indicates the limit of the check (limit: 2.5). The channel is written beside the values furthest beyond the limit.

Actin50 µm

Look at this one first field_07.ome.tif · 39.8 times the usual distance from the others, most in Actin · intensity display range 193 to 1,254

Actin50 µm

A typical one of the same repeat (number 1) field_16.ome.tif · drug, day2 · intensity display range 193 to 1,254

Tubulin50 µm

Number 2 field_05.ome.tif · 28.6 times the usual distance from the others, most in Tubulin · intensity display range 420 to 764

Tubulin50 µm

A typical one of the same repeat (number 2) field_02.ome.tif · drug, day3 · intensity display range 420 to 764

DNA50 µm

Number 3 field_04.ome.tif · 8.0 times the usual distance from the others, most in DNA · intensity display range 206 to 3,372

DNA50 µm

A typical one of the same repeat (number 3) field_07.ome.tif · DMSO, day2 · intensity display range 206 to 3,372

**Legend: Images unlike the others of their biological repeat**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each box holds images and the typical image they are compared with. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images unlike the others of their biological repeat. The Actin, Tubulin and DNA channels are displayed. Images are displayed in this order: drug, day2, drug/day2/field_07.ome.tif, 39.8 times the usual distance from the others, most in Actin; drug, day2, drug/day2/field_16.ome.tif, for comparison (Actin); drug, day3, drug/day3/field_05.ome.tif, 28.6 times the usual distance from the others, most in Tubulin; drug, day3, drug/day3/field_02.ome.tif, for comparison (Tubulin); DMSO, day2, DMSO/day2/field_04.ome.tif, 8.0 times the usual distance from the others, most in DNA; DMSO, day2, DMSO/day2/field_07.ome.tif, for comparison (DNA). All images of a channel have the same intensity display range (Actin, 193 to 1,254; Tubulin, 420 to 764; DNA, 206 to 3,372). Scale bar: 50 µm.

lower than the others higher than the others

Above the limit, named

Next most unusual, not named

**Legend: Measures of the most unusual fields of view**

How to read this

One row is one image in its most unusual channel, with its distance from the others. A number says by how many spreads a measure is above (+) or below (−) the other images of the same condition and repeat; one spread is the usual difference between such images. –: not compared. Unevenness: how much the intensity differs across the image. Amount of stain: the share of pixels above the stain threshold. Stain threshold: the intensity that best splits the image in two, stain and background (Otsu). Stain apart from background: how well that threshold splits them (Otsu separation). Contrast: the variance divided by the squared mean. Texture, and coarse texture: how alike pixels 4 and 16 apart are (correlation). Intensity variety: how evenly the pixels are spread over the intensities (entropy). Brightest pixels: the 99.8th percentile. No statistical test was performed.

For a figure legend

Measures of the most unusual fields of view. Each row is one field of view, in its most unusual channel, with its distance from the other fields of view of the same condition and biological repeat. Numbers indicate the difference of each measure from the median of the other fields of view, in robust standard deviations. Blue, lower; red, higher; the shade changes at 1.5, 3 and 6.

### What to do

This may come from another finding. Look there first: Two channels look exchanged in 1 image; 1 image looks less sharp than the others; Saturated signal in 1 image (26,835 pixels)

- Look at the image at full size: debris, a bubble, a hole, another focus, or another part of the sample?

- If the image is faulty, leave it out and note why. If the cells differ, keep it.

- To leave it out, list it under “Exclude images” in the notebook, or add --exclude IMAGE on the command line, then run preprocessing again.

This assumes: most images of a repeat are good. An image is only compared with the others of its condition and repeat.

**Details**

### 3 images are unlike the others of their repeat

More than 2.5 times as far from the other images of the same condition and repeat as the usual image of the experiment is from its own, in brightness, unevenness, amount of stain, contrast and texture together.

image | how far from the others | outlines

drug/day2/field_07.ome.tif | 39.8 times the usual distance from the others, most in Actin | Outlines in this image: Cells: 80 (the others: 80), Nuclei: 80 (the others: 80)

drug/day3/field_05.ome.tif | 28.6 times the usual distance from the others, most in Tubulin | Outlines in this image: Cells: 80 (the others: 80), Nuclei: 80 (the others: 80)

DMSO/day2/field_04.ome.tif | 8.0 times the usual distance from the others, most in DNA | Outlines in this image: Cells: 80 (the others: 80), Nuclei: 80 (the others: 80)

**Dig into the numbers: other measures of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

measure | channel | planes | lowest | median | highest

Otsu threshold | Actin | 35 | 636 | 659 | 38040

Otsu threshold | DNA | 35 | 546 | 1515 | 1554

Otsu threshold | Tubulin | 35 | 543 | 572 | 1505

Otsu separation | Actin | 35 | 0.827736 | 0.936457 | 0.943078

Otsu separation | DNA | 35 | 0.807103 | 0.914969 | 0.934666

Otsu separation | Tubulin | 35 | 0.824703 | 0.93554 | 0.938326

Share above the Otsu threshold | Actin | 35 | 0.362219 | 0.370325 | 0.381062

Share above the Otsu threshold | DNA | 35 | 0.0763187 | 0.0787062 | 0.367606

Share above the Otsu threshold | Tubulin | 35 | 0.0785562 | 0.370275 | 0.38105

Entropy | Actin | 35 | 3.74422 | 4.04237 | 5.32158

Entropy | DNA | 35 | 1.41106 | 1.45159 | 4.5555

Entropy | Tubulin | 35 | 1.44049 | 4.55923 | 5.40919

**What each measure is**

measure | column of image_qc.csv | what it is | range | what else changes it

Otsu threshold | otsu_threshold | The two-class Otsu threshold of the plane's histogram. | in the image's intensity units | Two-class Otsu always splits, also a histogram with one mode.

Otsu separation | otsu_separation | Between-class variance at the Otsu threshold over the total variance. | 0 to 1 | How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Share above the Otsu threshold | foreground_fraction | Share of the finite pixels above the Otsu threshold. | 0 to 1 | Not the area the objects cover: on unimodal noise it is about 0.5.

Entropy | entropy | Shannon entropy of the histogram regrouped into 64 bins over the plane's own range. | 0 to 6 bits | Relative to the plane's own minimum and maximum, so one bright pixel changes it.

## Is any image there twice? ⚠️ Please check

- 1 pair of images holds the same pixels.

- 1 pair of images may show the same field.

- 297 pairs of images compared.

- Not assessed: 12 of 35 images (too few bright spots in the channel compared, so only a field at about the same place would be found (1 image); another pixel size than the rest, or none known, so not compared with the rest (11 images)).

Actin50 µm

DMSO, day1 field_06.ome.tif · the same pixels, mirrored · intensity display range 193 to 1,258

Actin50 µm

DMSO, day1 field_09.ome.tif · intensity display range 193 to 1,258

Actin50 µm

DMSO, day1 field_00.ome.tif · 60 of 84 bright spots meet; about 84% of the field is in both · intensity display range 186 to 1,303

Actin50 µm

DMSO, day1 field_03.ome.tif · intensity display range 186 to 1,303

**Legend: Pairs of images that may show the same field, side by side, compared in DNA**

How to read this

The two pictures of a row are a pair. The first line says where each is from; the first picture also says how the two are alike. Yellow line: the edge of the other image. What lies inside it is in both. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Pairs of images that may show the same field, side by side, compared in DNA. The Actin channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_06.ome.tif; DMSO, day1, DMSO/day1/field_09.ome.tif; DMSO, day1, DMSO/day1/field_00.ome.tif; DMSO, day1, DMSO/day1/field_03.ome.tif. The intensity display range was adjusted for each image (193 to 1,258; 193 to 1,258; 186 to 1,303; 186 to 1,303). Scale bar: 50 µm.

### What to do

- 1 pair of images holds the same pixels. Find out which of the two names is right, and whether another image was lost during copying.

- 1 pair of images may show the same field. Look at the two images side by side: are they the same cells? If you took overlapping images on purpose (a mosaic), there is nothing to do.

This assumes: the bright spots of two different fields never lie in the same pattern.

**Details**

### 1 pair of images holds the same pixels

The files differ, but the images are the same: saved again, turned or mirrored. The same objects are then counted twice. In two conditions or repeats, one of the two is in the wrong place.

What to do next

- Put the missing image back, or leave the extra copy out. Then run preprocessing again.

where | channel or mask | what was found

DMSO/day1/field_06.ome.tif = DMSO/day1/field_09.ome.tif | - | the same pixels, mirrored

### 1 pair of images may show the same field

The two images of a pair look alike, also when one is moved, turned or dimmer. Two images of one field, or of a part of it, show the same cells, which are then counted twice.

What to do next

- In one repeat, keep one of the two images: you decide which.

- In two conditions or repeats, find out which place is right.

where | channel or mask | what was found

DMSO/day1/field_00.ome.tif = DMSO/day1/field_03.ome.tif | DNA | 60 of 84 bright spots meet; about 84% of the field is in both

How the same field is looked for: images of one pixel size are compared by their bright spots, also moved, turned, or with only a part of the field in common. The share given for a pair is that of the larger image. Not found: a field imaged again mirrored or at another magnification, with its channels saved in another order, or with the channel that was compared exchanged for another; and most fields with less than about a third in common. A pair can also be missed when the image has few cells or spots. Images that were not compared with all the others are counted, with the reason. A repetitive staining or pattern (such as micropatterns) can make different fields look alike and trigger this flag, or hide a real pair: look at the two pictures.

## Do the masks belong to these images? ⚠️ Please check

- The outlines of Cells, Nuclei may not match the image in field_09.ome.tif.

- Each mask is drawn on the channel in which it stands out most: Cells on Tubulin, Nuclei on DNA. The description does not say from which channel they were made.

- Not assessed: whether the outlines are right: look at them yourself.

Cells ⚠

Shown on Tubulin, where inside and outside the outlines differ most; magenta lines.

Tubulin20 µm

DMSO field_09.ome.tif · Cells on Tubulin · no channel clearly differs inside these outlines · intensity display range 399 to 767

Tubulin20 µm

DMSO field_12.ome.tif · Cells on Tubulin · intensity display range 414 to 782

Tubulin20 µm

drug field_16.ome.tif · Cells on Tubulin · intensity display range 400 to 765

**Legend: Segmentation of Cells in the images a check names, then in one image of each condition**

How to read this

Look for Cells that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Segmentation of Cells in the images a check names, then in one image of each condition. The Tubulin channel is displayed. Images are displayed in this order: DMSO, DMSO, drug. The magenta lines highlight the outlines of Cells. The intensity display range was adjusted for each image (399 to 767; 414 to 782; 400 to 765). Scale bar: 20 µm.

Nuclei ⚠

Shown on DNA, where inside and outside the outlines differ most; magenta lines.

DNA20 µm

DMSO field_09.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · intensity display range 191 to 3,406

DNA20 µm

DMSO field_12.ome.tif · Nuclei on DNA · intensity display range 199 to 3,450

DNA20 µm

drug field_16.ome.tif · Nuclei on DNA · intensity display range 192 to 3,424

**Legend: Segmentation of Nuclei in the images a check names, then in one image of each condition**

How to read this

Look for Nuclei that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Segmentation of Nuclei in the images a check names, then in one image of each condition. The DNA channel is displayed. Images are displayed in this order: DMSO, DMSO, drug. The magenta lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (191 to 3,406; 199 to 3,450; 192 to 3,424). Scale bar: 20 µm.

### What to do

- Open the image with its mask: do the outlines lie on the objects, and do most have one? An image without signal, or a copy of another image (see the other findings), comes first: then the mask can be right.

- If the outlines do not fit, find the right mask file or segment the image again, then run preprocessing and the mask step again. Measurements made with a wrong mask are wrong.

- If they lie on the objects but many objects have none, correct the segmentation before you count or measure.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

### The outlines of Cells, Nuclei may not match the image in field_09.ome.tif

In this image, no channel is clearly brighter or dimmer inside the outlines than outside. In at least half of the other images one is. This is expected where the stain is weak or absent, such as in a negative control or a knock-out. Otherwise the mask file may belong to another image, or be shifted or turned; or most objects may have no outline.

What to do next

- If the outlines are right, for example where the stain is absent or failed, keep the mask.

- DMSO/day1/field_09.ome.tif: Cells. In Tubulin the average brightness (of a reduced picture) is 527 inside the outlines and 524 outside. In the other 18 images: 701 inside and 433 outside.

- DMSO/day1/field_09.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 507 inside the outlines and 426 outside. In the other 33 images: 2,747 inside and 253 outside.

Seen by comparing the pixels inside and outside the outlines in every channel. It is not a warning of the run and excludes nothing. It needs most masks of a kind to be right: if most were wrong, this page could not see it.

### Also noted

### Mask of excluded image

- Nothing to do; analyse the images again to use their masks.

- 2 masks belong to excluded images (or could belong only to excluded images) and are not used. (Cells/drug/day1/field_12.ome.tif; Nuclei/drug/day1/field_12.ome.tif)

### The image these outlines follow least, and more images

Tubulin50 µm

drug field_05.ome.tif · Cells on Tubulin · the image these outlines follow least · intensity display range 185 to 3,419

DNA50 µm

drug field_05.ome.tif · Nuclei on DNA · the image these outlines follow least · intensity display range 386 to 748

Tubulin50 µm

DMSO field_08.ome.tif · Cells on Tubulin · intensity display range 428 to 796

DNA50 µm

DMSO field_08.ome.tif · Nuclei on DNA · intensity display range 205 to 3,467

Tubulin20 µm

drug field_06.ome.tif · Cells on Tubulin · intensity display range 400 to 758

DNA20 µm

drug field_06.ome.tif · Nuclei on DNA · intensity display range 191 to 3,431

**Legend: The image these outlines follow least, and more images**

How to read this

The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

The image these outlines follow least, and more images. The Tubulin and DNA channels are displayed. Images are displayed in this order: drug (Tubulin, Cells), drug (DNA, Nuclei), DMSO (Tubulin, Cells), DMSO (DNA, Nuclei), drug (Tubulin, Cells), drug (DNA, Nuclei). The magenta lines highlight the outlines of Cells. The magenta lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (185 to 3,419; 386 to 748; 428 to 796; 205 to 3,467; 400 to 758; 191 to 3,431). Scale bars: 50 µm, 20 µm.

**Dig into the numbers: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Cells | Tubulin | 100 | 697 | 440 | 19

Cells | Actin | 100 | 1,055 | 265 | 35

Cells | DNA | 75 | 838 | 214 | 35

Nuclei | DNA | 100 | 2,743 | 253 | 34

Nuclei | Tubulin | 89 | 718 | 511 | 19

Nuclei | Actin | 89 | 1,120 | 509 | 34

Medians over 35 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

mask | source type | representation | images with a file

Cells | Cells | instances | 35 of 35

Nuclei | Nuclei | instances | 35 of 35

### Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 35 | 2,724 | 1

Nuclei | instances | one object per label | 35 | 2,719 | 1

Every mask file and its state:

Every mask file (mask_representation.json)

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Does every object have an outline? ⚠️ Please check

- No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif.

- drug/day2/field_04.ome.tif, Cells: 28 % of the outlines cut by the border; 15 % in a typical image.

- Not assessed: merged and split objects.

Cells

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Bright area divided by outlined area, Cells on Tubulin**

How to read this

Each dot is one image. About 1: the outlines cover the stain. Higher: the stain covers more of the image than the outlines do. The black line is the median of a condition. A condition is named when its black line is at the dashed line (1.5) or above. No statistical test was performed.

For a figure legend

Bright area divided by outlined area, Cells on Tubulin. Each dot represents one field of view (area of the Tubulin channel above its own threshold, divided by the area inside the outlines). Colours indicate the conditions (n = 2-3 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the median of each condition. The dashed line indicates the limit of the check (limit: 1.5).

19 of the 35 images have no dot: they were not judged.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each dot is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one field of view (number of outlines of Cells). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

Nuclei ⚠

DNA50 µm

An image without outlines field_09.ome.tif · drug, day1 · Nuclei on DNA · 0 outlines · intensity display range 184 to 3,419

DNA50 µm

A typical image field_00.ome.tif · drug, day1 · Nuclei on DNA · 80 outlines · intensity display range 184 to 3,419

**Legend: Segmentation of Nuclei**

How to read this

The image a check names is beside a typical image of the same repeat, or of another one when the repeat has none. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Segmentation of Nuclei. The DNA channel is displayed. The magenta lines highlight the outlines of Nuclei. The intensity display range is 184 to 3,419 for all images. Scale bar: 50 µm.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Bright area divided by outlined area, Nuclei on DNA**

How to read this

Each dot is one image. About 1: the outlines cover the stain. Higher: the stain covers more of the image than the outlines do. The black line is the median of a condition. A condition is named when its black line is at the dashed line (1.5) or above. No statistical test was performed.

For a figure legend

Bright area divided by outlined area, Nuclei on DNA. Each dot represents one field of view (area of the DNA channel above its own threshold, divided by the area inside the outlines). Colours indicate the conditions (n = 4-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the median of each condition. The dashed line indicates the limit of the check (limit: 1.5).

2 of the 35 images have no dot: they were not judged.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Nuclei in each image**

How to read this

Each dot is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Nuclei in each image. Each dot represents one field of view (number of outlines of Nuclei). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

### What to do

- Is the image really empty? Open it with its mask.

- If it holds objects, segment it again, then run preprocessing and the mask step again.

- If it is empty, keep the mask.

This assumes: each outline is one object, and a stain covers about as much beyond its outlines in every condition.

**Details**

### No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif

Other images have outlines in this mask.

- Nuclei: drug/day1/field_09.ome.tif

### Also noted

### 1 image has an unusual share of cut outlines

The share of outlines cut by the border of the image is more than 3 times the usual spread above or below that of the other images of the same condition and repeat. Larger outlines, or a mask that does not fit its image, can give this.

- Look at the image with its outlines: do they follow the cells up to the border?

- If they do not, correct the mask, then run preprocessing again.

where | channel or mask | what was found

drug/day2/field_04.ome.tif | Cells | 28 % of the outlines cut by the border; 15 % in a typical image

### Few whole outlines: Cells in 1 of 35 images, Nuclei in 1 of 35 images

Median number of whole outlines per image: Cells: DMSO about 66, drug 66; Nuclei: 77. The images in the table have fewer than 10. With so few, one unusual outline can change an image's value, so that value is uncertain. These are outlines in the mask files: the segmentation may have missed some Cells, Nuclei. An image without any whole outline has no such value at all. All of them are in drug.

- Open some of these images with their mask, in each condition: are there Cells, Nuclei without an outline?

- If Cells, Nuclei were missed, correct the segmentation before you count or measure.

- If there really are few Cells, Nuclei, keep the image: it can be an effect of the condition.

- You can compare Cells, Nuclei with each other (exploratory). An image with few of them then adds little to the result. To say that a difference is reproducible, compare at least 3 biological repeats.

image | condition | biological repeat | Cells: whole | Cells: all | Nuclei: whole | Nuclei: all

drug/day1/field_09.ome.tif | drug | day1 | 70 | 80 | 0 | 0

drug/day2/field_10.ome.tif | drug | day2 | 5 | 5 | 76 | 80

- Outlines of Cells per image, median (lowest to highest): DMSO 80 (79 to 80); drug 80 (5 to 80); the border cuts 18 % of them.

- Outlines of Nuclei per image, median (lowest to highest): DMSO 80 (79 to 80); drug 80 (0 to 80); the border cuts 4 % of them.

**Dig into the numbers: outlines in each condition**

condition | Cells per image | Nuclei per image | outlines

DMSO | 80 (79 to 80) | 80 (79 to 80) | the outlines of Cells, Nuclei may be wrong in 1 image

drug | 80 (5 to 80) | 80 (0 to 80) | no warning, but Cells judged in 7 of 17 images, Nuclei judged in 16 of 17 images

Per image: the median; in brackets, the lowest and the highest.

“No warning” in the table is about the outlines only: a condition can have another finding, such as its background.

**How the outlines are counted**

- Cells: median number of whole outlines per image: DMSO about 66, drug 66 (single images: 5 to 72); the border cuts 18 % of them (median of the images)

- Nuclei: median number of whole outlines per image: 77 (single images: 0 to 80); the border cuts 4 % of them (median of the images)

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

- Cells: the image border cuts 476 of 2,724 outlines (17 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 87 of 2,719 outlines (3 %).

- Nuclei: no outline in 1 of 35 images.

## How do the masks fit together? ✅ Nothing found

- Looked for and not found: many objects without a partner, and masks that each lie inside one another (35 of 35 images).

- Not assessed: whether two overlapping objects belong together in the sample.

### Relationships

- Nuclei: inside Cells (2,644 of 2,719)

### Objects without a partner

- Cells with no Nuclei inside: 80 of 2,724 (3 %)

- Nuclei outside every Cells: 75 of 2,719 (3 %)

Some can be real; many can mean that one of the two segmentations missed objects or found false ones.

### Hierarchy

Cells Nuclei

Each mask is written under the one that its objects lie in.

This assumes: an object belongs to the one that holds most of its pixels.

**Details**

**Dig into the numbers: every pair of masks**

Mask | Relationship (suggested) | Other mask | Objects inside | Other mask's objects with 0/1/2/3+ | Outside the other mask | Less than half inside any one of its objects | Equally in two or more of its objects (no parent)

Nuclei | inside | Cells | 2,644 of 2,719 | 80/2,644/0/0 | 75 | 0 | 0

Thresholds: the defaults.

From mask_relationships.json, SHA-256 CHECKSUM.

## What was not checked?

- Not in this run: Z step and time step: no file of this run holds several slices or time points. Films: this run has none. Z-stacks: this run keeps none in 3-D. Tissue: this run has no colour images.

### No check looks for:

- debris

- seams and empty tiles of stitched images

- where on the plate the images were taken

- in which order the images were taken: the files hold no time

### No check can tell:

- More than was looked for: no warning means that the checks that were made found nothing.

- Whether a stain is what its label says. Two channels exchanged in the same way everywhere are not seen.

- Why a repeat or an image differs: it can be the microscope, the preparation or the biology.

- Whether most images of a repeat share a fault. An image is compared with the others of its condition and repeat only, so when about half of them are wrong in the same way, none is named.

- What an image measure means: a bright area is not always an object, a low local variance is not always blur, and uneven tiles can be the sample or the light.

- Whether the conditions differ: they are counted and described, never tested. Whether they can be compared as biology is for you to judge.

- Whether a representative image looks like the others to your eye: it is chosen by its quality measures only.

- Whether the files changed since: the page shows the run it names at the top.
