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

DNA field_12.ome.tif · grey range 199 to 3,432

Actin50 µm

Actin field_12.ome.tif · grey range 200 to 1,251

Tubulin50 µm

Tubulin field_12.ome.tif · grey range 414 to 778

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

- Two channels look exchanged in 1 image

- 1 pair of images holds the same pixels

- 1 pair of images may show the same field

- The outlines of Cells, Nuclei may not match the image in field_09.ome.tif

- Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm

- Repeats differ in Actin, up to 11-fold (drug, DMSO)

- 1 image looks less sharp than the others

3 more in the Details.

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 8 of 35 images are named by a check of single images or masks. The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; an image without outlines, a condition with missing outlines, objects without a partner, and an unusual number of outlines

- Not checked, or only in part: Is the light even across the image?

**Details**

what was found | section | images | can look like a difference between conditions

1 | 1 damaged image left out: field_12.ome.tif | Were all my images read, with the right size? | - | yes

2 | Two channels look exchanged in 1 image | Are the channels tagged correctly? | 1 | yes

3 | 1 pair of images holds the same pixels | Is any image there twice? | 2 | yes

4 | 1 pair of images may show the same field | Is any image there twice? | 2 | yes

5 | The outlines of Cells, Nuclei may not match the image in field_09.ome.tif | Do the masks belong to these images? | 1 | yes

6 | Same number of pixels, but not the same area: 200 × 200 to 320 × 320 µm | Were all my images read, with the right size? | - | yes

7 | Repeats differ in Actin, up to 11-fold (drug, DMSO) | Are the repeats of each condition alike? | - | yes

8 | 1 image looks less sharp than the others | Is every image in focus? | 1 | yes

9 | Saturated signal in 1 image (26,835 pixels) | Is the signal too bright or cut off? | 1 | yes

10 | No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif | Do the masks belong to these images? | 1 | yes

11 | 3 images are unlike the others of their repeat | Which images are unlike the others? | 3 | yes

12 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

13 | Tubulin: a repeat differs from the others only by drug/day3/field_05.ome.tif (note) | Are the repeats of each condition alike? | 1 | no

14 | Mask of excluded image (note) | Do the masks belong to these images? | - | yes

15 | 1 image has an unusual share of cut outlines (note) | Are my objects outlined and whole? | 1 | yes

16 | Few whole outlines: Cells in 1 of 35 images, Nuclei in 1 of 35 images (note) | Are my objects outlined and whole? | 2 | yes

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

recorded

Pixel type | uint16

Image type | separate channels

Z projection | not known: this run did not project the images, and does not record whether that was done before

Stored axes | CYX

Channels, in the order of the file | DNA, Actin, Tubulin

Size of the images | Every image has 400 × 400 pixels (height × width). The area they show differs or may differ: see the finding on their size.

Pixel size of X and Y recorded | 35 of 35 images

Calibration file | none

Experiment folder | images

### Pixel sizes

X | X from | Y | Y from | images

0.5 µm | header | 0.5 µm | header | 23

0.8 µm | header | 0.8 µm | header | 12

### Dimensions

stored axes | roles | roles from | planes per image | images

CYX | CYX | header | 1 | 35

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

Look at this one first field_05.ome.tif · DNA: 100% of the most similar images elsewhere are Tubulin · grey range 205 to 3,509

DNA50 µm

A typical one of the same repeat field_08.ome.tif · drug, day3 · grey range 205 to 3,509

Tubulin50 µm

Number 2 field_05.ome.tif · Tubulin: 100% of the most similar images elsewhere are DNA · grey range 435 to 789

Tubulin50 µm

A typical one of the same repeat field_08.ome.tif · drug, day3 · grey range 435 to 789

**Legend: Channels that look different from the same channel elsewhere**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Channels that look different from the same channel elsewhere. The DNA and Tubulin channels are displayed. Images are displayed in this order: drug, day3, drug/day3/field_05.ome.tif (DNA); drug, day3, drug/day3/field_08.ome.tif, for comparison (DNA); drug, day3, drug/day3/field_05.ome.tif (Tubulin); drug, day3, drug/day3/field_08.ome.tif, for comparison (Tubulin). All images of a channel have the same intensity display range (DNA, 205 to 3,509; Tubulin, 435 to 789). Scale bar: 50 µm.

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

This may come from another finding. Look there first: 3 images are unlike the others of their repeat (drug/day3/field_05.ome.tif)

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

100 %101 %97 %93 %

Repeat day2, Actin: usual brightness at each place. Black is 0.3 and white 1.2 times the centre.

**Legend: Illumination profile of the Actin channel**

How to read this

The usual brightness at each place of the image, over all the images of one biological repeat and channel. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample: look at the corners and at large areas. The number in each corner is its brightness as a share of the centre; orange: darker than the limit of the check. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the Actin channel. The median of all fields of view is displayed for repeat day2, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 12 fields of view per repeat, one biological repeat).

This assumes: the sample lies at another place in each image, so that what stays at one place is the light.

**Details**

Nothing found in what was assessed.

With 10 to 29 images in a repeat, only strong uneven light is looked for: a corner more than 30 % darker than the centre (provisional limit). Fixed shadows are not looked for, because a sample that lies in one place looks the same.

Pixel values are used as stored: a camera offset (the value of an image without light) is not taken off. With an offset, shadows and dark corners look weaker than they are, and can be missed altogether.

A shadow in only some images of a repeat looks weaker, or is missed.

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

Actin50 µm

Look at this one first field_04.ome.tif · Actin: 48 % of the usual sharpness · grey range 193 to 1,232

Actin50 µm

A typical one of the same repeat field_01.ome.tif · DMSO, day2 · grey range 193 to 1,232

**Legend: Images less sharp than the others**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images less sharp than the others. The Actin channel is displayed. Images are displayed in this order: DMSO, day2, DMSO/day2/field_04.ome.tif, Actin: 48 % of the usual sharpness; DMSO, day2, DMSO/day2/field_01.ome.tif, for comparison. The intensity display range is 193 to 1,232 for all images. Scale bar: 50 µm.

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

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Normalised variance

Normalised variance (normalized_variance, 0 or more): Variance over the squared mean (the squared coefficient of variation).

Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.568979 | 0.546214 | 0.58636

DMSO | day2 | 6 | 0 | 0.545352 | 0.344135 | 0.579339

DMSO | day3 | 6 | 0 | 0.842045 | 0.819297 | 0.87612

drug | day1 | 5 | 0 | 0.555867 | 0.512253 | 0.592141

drug | day2 | 6 | 0 | 0.540989 | 0.522981 | 0.5721

drug | day3 | 6 | 0 | 0.843383 | 0.828291 | 0.87725

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 2.65706 | 2.51928 | 2.7482

DMSO | day2 | 6 | 0 | 2.59509 | 1.19363 | 2.74636

DMSO | day3 | 6 | 0 | 2.5933 | 2.42285 | 2.75337

drug | day1 | 5 | 0 | 2.643 | 2.38343 | 2.77085

drug | day2 | 6 | 0 | 2.59177 | 2.46128 | 2.77375

drug | day3 | 6 | 0 | 2.55292 | 0.0702959 | 2.66214

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.0680647 | 0.0600212 | 0.0703902

DMSO | day2 | 6 | 0 | 0.0646796 | 0.0373523 | 0.0710552

DMSO | day3 | 6 | 0 | 0.0637428 | 0.0559681 | 0.0683474

drug | day1 | 5 | 0 | 0.0656157 | 0.0581828 | 0.0710475

drug | day2 | 6 | 0 | 0.0651079 | 0.0570771 | 0.0705228

drug | day3 | 6 | 0 | 0.0619054 | 0.0559442 | 2.74642

Data of all the measures (CSV)

Tenengrad (central differences)

Tenengrad (central differences) (tenengrad, 0 or more): Mean squared central difference in X and Y over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone; not the Sobel Tenengrad. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.0282162 | 0.0271331 | 0.0294744

DMSO | day2 | 6 | 0 | 0.0272096 | 0.00778791 | 0.0287524

DMSO | day3 | 6 | 0 | 0.0416659 | 0.0405956 | 0.0436989

drug | day1 | 5 | 0 | 0.0280444 | 0.0257977 | 0.0292404

drug | day2 | 6 | 0 | 0.0277185 | 0.0259358 | 0.0289489

drug | day3 | 6 | 0 | 0.0418387 | 0.0404657 | 0.0439342

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.219623 | 0.206982 | 0.22416

DMSO | day2 | 6 | 0 | 0.208984 | 0.0474836 | 0.222484

DMSO | day3 | 6 | 0 | 0.213204 | 0.198667 | 0.223637

drug | day1 | 5 | 0 | 0.212838 | 0.196729 | 0.226837

drug | day2 | 6 | 0 | 0.211254 | 0.196968 | 0.22252

drug | day3 | 6 | 0 | 0.207165 | 0.00363998 | 0.213579

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.00347902 | 0.00313643 | 0.00367733

DMSO | day2 | 6 | 0 | 0.00333497 | 0.000941185 | 0.00363307

DMSO | day3 | 6 | 0 | 0.00328766 | 0.00288543 | 0.00353883

drug | day1 | 5 | 0 | 0.00341518 | 0.00302526 | 0.00362611

drug | day2 | 6 | 0 | 0.00339118 | 0.00288728 | 0.00367973

drug | day3 | 6 | 0 | 0.00319332 | 0.00286054 | 0.223912

Data of all the measures (CSV)

Variance of the Laplacian

Variance of the Laplacian (laplacian_variance, 0 or more): Variance of the 4-neighbour Laplacian over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.0122075 | 0.0117591 | 0.0126991

DMSO | day2 | 6 | 0 | 0.0117437 | 0.00263441 | 0.0125175

DMSO | day3 | 6 | 0 | 0.0153183 | 0.0149424 | 0.015989

drug | day1 | 5 | 0 | 0.0121131 | 0.0112106 | 0.0126405

drug | day2 | 6 | 0 | 0.0121128 | 0.0112155 | 0.0130874

drug | day3 | 6 | 0 | 0.0153623 | 0.0148943 | 0.0161459

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.081472 | 0.0765111 | 0.0829636

DMSO | day2 | 6 | 0 | 0.0773832 | 0.00645057 | 0.0827109

DMSO | day3 | 6 | 0 | 0.078803 | 0.0733722 | 0.0825372

drug | day1 | 5 | 0 | 0.0784486 | 0.0729736 | 0.0840506

drug | day2 | 6 | 0 | 0.0783816 | 0.0728349 | 0.0823335

drug | day3 | 6 | 0 | 0.0765574 | 0.00398148 | 0.0787335

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.00378115 | 0.00341598 | 0.00400017

DMSO | day2 | 6 | 0 | 0.0036596 | 0.00227647 | 0.00396208

DMSO | day3 | 6 | 0 | 0.00355765 | 0.00320411 | 0.00395552

drug | day1 | 5 | 0 | 0.0037705 | 0.00323156 | 0.00399417

drug | day2 | 6 | 0 | 0.00367129 | 0.00321625 | 0.00396984

drug | day3 | 6 | 0 | 0.00354787 | 0.00319555 | 0.0826839

Data of all the measures (CSV)

Neighbour correlation at 1 px

Neighbour correlation at 1 px (correlation_1, -1 to 1): Pearson correlation of each pixel with the pixel 1 to the right and 1 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.98649 | 0.98634 | 0.986579

DMSO | day2 | 6 | 0 | 0.986542 | 0.986378 | 0.994038

DMSO | day3 | 6 | 0 | 0.986714 | 0.986614 | 0.987012

drug | day1 | 5 | 0 | 0.98647 | 0.986355 | 0.986618

drug | day2 | 6 | 0 | 0.986416 | 0.985518 | 0.986802

drug | day3 | 6 | 0 | 0.986667 | 0.986548 | 0.986872

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.978143 | 0.977985 | 0.978309

DMSO | day2 | 6 | 0 | 0.978492 | 0.978323 | 0.989855

DMSO | day3 | 6 | 0 | 0.978215 | 0.97804 | 0.978396

drug | day1 | 5 | 0 | 0.978349 | 0.978009 | 0.978555

drug | day2 | 6 | 0 | 0.978379 | 0.978135 | 0.978626

drug | day3 | 6 | 0 | 0.978387 | 0.978202 | 0.984698

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.984721 | 0.984613 | 0.984903

DMSO | day2 | 6 | 0 | 0.984863 | 0.984671 | 0.991402

DMSO | day3 | 6 | 0 | 0.984793 | 0.984673 | 0.985112

drug | day1 | 5 | 0 | 0.984748 | 0.984617 | 0.984893

drug | day2 | 6 | 0 | 0.984708 | 0.984646 | 0.985018

drug | day3 | 6 | 0 | 0.984795 | 0.978291 | 0.984834

Data of all the measures (CSV)

Neighbour correlation at 4 px

Neighbour correlation at 4 px (correlation_4, -1 to 1): Pearson correlation of each pixel with the pixel 4 to the right and 4 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.836431 | 0.83432 | 0.837865

DMSO | day2 | 6 | 0 | 0.838036 | 0.835179 | 0.913961

DMSO | day3 | 6 | 0 | 0.837749 | 0.835973 | 0.841188

drug | day1 | 5 | 0 | 0.836367 | 0.835174 | 0.838447

drug | day2 | 6 | 0 | 0.836307 | 0.828792 | 0.840607

drug | day3 | 6 | 0 | 0.837383 | 0.83598 | 0.840088

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.733411 | 0.731414 | 0.734527

DMSO | day2 | 6 | 0 | 0.737526 | 0.736928 | 0.849573

DMSO | day3 | 6 | 0 | 0.734757 | 0.731502 | 0.735972

drug | day1 | 5 | 0 | 0.735841 | 0.731962 | 0.7382

drug | day2 | 6 | 0 | 0.736348 | 0.733044 | 0.740052

drug | day3 | 6 | 0 | 0.736634 | 0.73433 | 0.834785

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.834827 | 0.832888 | 0.836783

DMSO | day2 | 6 | 0 | 0.836874 | 0.83371 | 0.911676

DMSO | day3 | 6 | 0 | 0.835654 | 0.834253 | 0.839173

drug | day1 | 5 | 0 | 0.83466 | 0.833704 | 0.837049

drug | day2 | 6 | 0 | 0.834503 | 0.832784 | 0.838655

drug | day3 | 6 | 0 | 0.835383 | 0.73491 | 0.837159

Data of all the measures (CSV)

Neighbour correlation at 16 px

Neighbour correlation at 16 px (correlation_16, -1 to 1): Pearson correlation of each pixel with the pixel 16 to the right and 16 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.113765 | 0.10209 | 0.114806

DMSO | day2 | 6 | 0 | 0.116216 | 0.110108 | 0.164034

DMSO | day3 | 6 | 0 | 0.118583 | 0.10073 | 0.139413

drug | day1 | 5 | 0 | 0.114788 | 0.10418 | 0.121475

drug | day2 | 6 | 0 | 0.11264 | 0.10487 | 0.126866

drug | day3 | 6 | 0 | 0.119136 | 0.102885 | 0.124203

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | -0.0971012 | -0.0997182 | -0.0949777

DMSO | day2 | 6 | 0 | -0.0981735 | -0.100632 | -0.0762194

DMSO | day3 | 6 | 0 | -0.0968612 | -0.0985394 | -0.0950335

drug | day1 | 5 | 0 | -0.0969915 | -0.0993377 | -0.0960539

drug | day2 | 6 | 0 | -0.0985063 | -0.0995683 | -0.0968274

drug | day3 | 6 | 0 | -0.0979203 | -0.0989319 | 0.105263

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.111588 | 0.100138 | 0.115681

DMSO | day2 | 6 | 0 | 0.116297 | 0.108234 | 0.165975

DMSO | day3 | 6 | 0 | 0.117424 | 0.100755 | 0.137275

drug | day1 | 5 | 0 | 0.116674 | 0.104493 | 0.119884

drug | day2 | 6 | 0 | 0.111139 | 0.105891 | 0.125631

drug | day3 | 6 | 0 | 0.115868 | -0.0990327 | 0.121296

Data of all the measures (CSV)

Local variance, median tile

Local variance, median tile (local_focus_median, 0 or more): Median over a grid of 8 x 8 tiles of each tile's variance over the squared mean.

Descriptive, best read on dense fields. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.555286 | 0.516443 | 0.566238

DMSO | day2 | 6 | 0 | 0.520163 | 0.328611 | 0.560309

DMSO | day3 | 6 | 0 | 0.81298 | 0.788854 | 0.840593

drug | day1 | 5 | 0 | 0.551953 | 0.500284 | 0.591187

drug | day2 | 6 | 0 | 0.523498 | 0.508483 | 0.561251

drug | day3 | 6 | 0 | 0.823848 | 0.768639 | 0.841454

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 2.52621 | 2.37878 | 2.68001

DMSO | day2 | 6 | 0 | 2.44945 | 1.21074 | 2.54607

DMSO | day3 | 6 | 0 | 2.47374 | 2.29688 | 2.49596

drug | day1 | 5 | 0 | 2.4053 | 2.09155 | 2.65899

drug | day2 | 6 | 0 | 2.49626 | 2.40244 | 2.84709

drug | day3 | 6 | 0 | 2.45797 | 0.0666622 | 2.54715

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.0653631 | 0.0581404 | 0.0680551

DMSO | day2 | 6 | 0 | 0.0609166 | 0.0337615 | 0.0698918

DMSO | day3 | 6 | 0 | 0.0607048 | 0.054891 | 0.0649058

drug | day1 | 5 | 0 | 0.0634481 | 0.0558534 | 0.0688478

drug | day2 | 6 | 0 | 0.0628557 | 0.0546729 | 0.069532

drug | day3 | 6 | 0 | 0.0609591 | 0.053686 | 2.59603

Data of all the measures (CSV)

Local variance, 10th percentile tile

Local variance, 10th percentile tile (local_focus_p10, 0 or more): 10th percentile over the 64 tiles of each tile's variance over the squared mean.

Sensitive to content coverage, especially in sparse fields: it falls with the share of empty tiles as well as with blur, so it is not a direct measure of blur. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.427338 | 0.351584 | 0.440285

DMSO | day2 | 6 | 0 | 0.408922 | 0.250223 | 0.444189

DMSO | day3 | 6 | 0 | 0.616799 | 0.583475 | 0.657243

drug | day1 | 5 | 0 | 0.407149 | 0.380185 | 0.450517

drug | day2 | 6 | 0 | 0.417853 | 0.38478 | 0.46566

drug | day3 | 6 | 0 | 0.639302 | 0.592965 | 0.658571

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 1.36375 | 1.2864 | 1.63176

DMSO | day2 | 6 | 0 | 1.39949 | 0.67046 | 1.58235

DMSO | day3 | 6 | 0 | 1.40279 | 1.09996 | 1.76827

drug | day1 | 5 | 0 | 1.38604 | 1.30848 | 1.54034

drug | day2 | 6 | 0 | 1.48661 | 1.29477 | 1.64034

drug | day3 | 6 | 0 | 1.45034 | 0.0524902 | 1.5119

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.051641 | 0.0414406 | 0.0547409

DMSO | day2 | 6 | 0 | 0.0477438 | 0.0285733 | 0.0527301

DMSO | day3 | 6 | 0 | 0.0477147 | 0.0393082 | 0.0545875

drug | day1 | 5 | 0 | 0.0509553 | 0.045567 | 0.0556269

drug | day2 | 6 | 0 | 0.0509277 | 0.0424094 | 0.0536446

drug | day3 | 6 | 0 | 0.0494843 | 0.0416679 | 1.4914

Data of all the measures (CSV)

Unevenness of tile means

Unevenness of tile means (tile_mean_cv, 0 or more): Standard deviation of the 64 tile means over their mean.

Uneven content or illumination, not illumination alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.170717 | 0.15724 | 0.179331

DMSO | day2 | 6 | 0 | 0.175493 | 0.142947 | 0.202089

DMSO | day3 | 6 | 0 | 0.209099 | 0.188618 | 0.223188

drug | day1 | 5 | 0 | 0.158703 | 0.156422 | 0.178117

drug | day2 | 6 | 0 | 0.161827 | 0.126431 | 0.174318

drug | day3 | 6 | 0 | 0.211017 | 0.168579 | 0.215129

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.210711 | 0.195882 | 0.2238

DMSO | day2 | 6 | 0 | 0.196638 | 0.178251 | 0.245702

DMSO | day3 | 6 | 0 | 0.192223 | 0.175664 | 0.231799

drug | day1 | 5 | 0 | 0.20593 | 0.192788 | 0.214607

drug | day2 | 6 | 0 | 0.201272 | 0.167144 | 0.226483

drug | day3 | 6 | 0 | 0.192629 | 0.0612364 | 0.216281

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.0580836 | 0.0528571 | 0.0612426

DMSO | day2 | 6 | 0 | 0.0588654 | 0.049769 | 0.0679097

DMSO | day3 | 6 | 0 | 0.0560374 | 0.0530326 | 0.0625073

drug | day1 | 5 | 0 | 0.0524347 | 0.0497387 | 0.0611912

drug | day2 | 6 | 0 | 0.0546095 | 0.0449004 | 0.0603159

drug | day3 | 6 | 0 | 0.055954 | 0.042736 | 0.191578

Data of all the measures (CSV)

## Is the signal too bright or cut off? ⚠️ Please check

- Saturated signal in 1 image (26,835 pixels).

- The most saturated: 45 % of the signal of an image (drug/day2/field_07.ome.tif, Actin: 26,835 pixels). Those spots are brighter than measured. An image is named from 5 % of its signal or 1 % of all its pixels, so a few pixels are enough where the signal is small.

- Not assessed: whether the signal is too weak.

Actin50 µm

Look at this one first field_07.ome.tif · saturated, in red: 45 % of the signal · grey range 193 to 1,254

Actin50 µm

A typical one of the same repeat field_16.ome.tif · drug, day2 · grey range 193 to 1,254

**Legend: Images with a signal that is cut off**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pixels that are cut off are red. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images with a signal that is cut off. The Actin channel is displayed. Images are displayed in this order: drug, day2, drug/day2/field_07.ome.tif, saturated, in red: 45 % of the signal; drug, day2, drug/day2/field_16.ome.tif, for comparison. Pixels at the highest value (65,535) are shown in red. The intensity display range is 193 to 1,254 for all images. Scale bar: 50 µm.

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

channel | highest value | image | pixels at it

Actin | 65,535 | drug/day2/field_07.ome.tif | 26,835

DNA | 4,100 | drug/day2/field_04.ome.tif | 1

Tubulin | 3,821 | drug/day3/field_05.ome.tif | 1

## Which images are unlike the others? ⚠️ Please check

- 3 images are unlike the others of their repeat.

- More or fewer cells in the image can give this, and so can a fault.

DNA50 µm

Look at this one first field_05.ome.tif · DNA brightest pixels 0.21×; stands out in unevenness, amount of stain, contrast, texture, brightness · grey range 205 to 3,509

DNA50 µm

A typical one of the same repeat field_08.ome.tif · drug, day3 · grey range 205 to 3,509

Actin50 µm

Number 2 field_07.ome.tif · Actin median intensity 61×; stands out in unevenness, contrast, texture, brightness · grey range 200 to 1,215

Actin50 µm

A typical one of the same repeat field_01.ome.tif · drug, day2 · grey range 200 to 1,215

DNA50 µm

Number 3 field_04.ome.tif · stands out in amount of stain, contrast, texture, brightness, most in DNA · grey range 213 to 3,462

DNA50 µm

A typical one of the same repeat field_13.ome.tif · DMSO, day2 · grey range 213 to 3,462

**Legend: Images unlike the others of their biological repeat**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Images unlike the others of their biological repeat. The DNA and Actin channels are displayed. Images are displayed in this order: drug, day3, drug/day3/field_05.ome.tif (DNA); drug, day3, drug/day3/field_08.ome.tif, for comparison (DNA); drug, day2, drug/day2/field_07.ome.tif (Actin); drug, day2, drug/day2/field_01.ome.tif, for comparison (Actin); DMSO, day2, DMSO/day2/field_04.ome.tif (DNA); DMSO, day2, DMSO/day2/field_13.ome.tif, for comparison (DNA). The intensity display range was adjusted for each image (205 to 3,509; 205 to 3,509; 200 to 1,215; 200 to 1,215; 213 to 3,462; 213 to 3,462). Scale bar: 50 µm.

### What to do

This may come from another finding. Look there first: Two channels look exchanged in 1 image (drug/day3/field_05.ome.tif); 1 image looks less sharp than the others (DMSO/day2/field_04.ome.tif); Saturated signal in 1 image (26,835 pixels) (drug/day2/field_07.ome.tif)

- Look at the image at full size: debris, a bubble, a hole, another focus, or another part of the sample?

- If the image is faulty, leave it out and note why. If the cells differ, keep it.

- To leave it out, list it under “Exclude images” in the notebook, or add --exclude IMAGE on the command line, then run preprocessing again.

This assumes: most images of a repeat are good. An image is only compared with the others of its condition and repeat.

**Details**

### 3 images are unlike the others of their repeat

Much brighter or dimmer than the other images of the same condition, repeat and channel, or more than 3 times the usual spread away from them in three questions or more: brightness, unevenness, amount of stain, contrast, texture.

image | what differs | outlines

drug/day3/field_05.ome.tif | DNA brightest pixels 0.21×; stands out in unevenness, amount of stain, contrast, texture, brightness | Outlines in this image: Cells: 80 (the others: 80), Nuclei: 80 (the others: 80)

drug/day2/field_07.ome.tif | Actin median intensity 61×; stands out in unevenness, contrast, texture, brightness | Outlines in this image: Cells: 80 (the others: 80), Nuclei: 80 (the others: 80)

DMSO/day2/field_04.ome.tif | stands out in amount of stain, contrast, texture, brightness, most in DNA | Outlines in this image: Cells: 80 (the others: 80), Nuclei: 80 (the others: 80)

Actin ⚠

dimmer brighter than the median of its condition (ends: 2.4× or more)flagged in Actin: 1 image, and 1 image as a whole of the 3 flagged

**Legend: Actin: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

Actin: median intensity of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 5-6 fields of view per repeat, three biological repeats). Frames indicate fields of view named by any check of this channel or of the whole image.

DNA ⚠

dimmer brighter than the median of its condition (ends: 2.4× or more)flagged in DNA: 1 image, and 1 image as a whole of the 3 flagged

**Legend: DNA: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

DNA: brightest pixels of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the 99.8th percentile of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 5-6 fields of view per repeat, three biological repeats). Frames indicate fields of view named by any check of this channel or of the whole image.

Tubulin ⚠

dimmer brighter than the median of its condition (ends: 2.4× or more)flagged in Tubulin: 1 image, and 1 image as a whole of the 3 flagged

**Legend: Tubulin: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

Tubulin: brightest pixels of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the 99.8th percentile of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 5-6 fields of view per repeat, three biological repeats). Frames indicate fields of view named by any check of this channel or of the whole image.

### Images that stand out, not counted as unlike the others

Too few questions, or too few images to know the usual spread: with many images, some always lie outside it.

image | stands out in (channels)

drug/day1/field_03.ome.tif | contrast (Actin); brightness (a small difference)

drug/day3/field_14.ome.tif | contrast (Actin, DNA); brightness (a small difference)

DMSO/day1/field_03.ome.tif | brightness (a small difference)

DMSO/day2/field_07.ome.tif | brightness (a small difference)

DMSO/day2/field_10.ome.tif | contrast (DNA)

DMSO/day2/field_13.ome.tif | contrast (DNA, Actin)

DMSO/day3/field_02.ome.tif | brightness (a small difference)

DMSO/day3/field_05.ome.tif | brightness (a small difference)

drug/day1/field_09.ome.tif | brightness (a small difference)

drug/day2/field_13.ome.tif | texture (Tubulin)

drug/day3/field_02.ome.tif | brightness (a small difference)

drug/day3/field_08.ome.tif | unevenness (Actin)

drug/day3/field_11.ome.tif | brightness (a small difference)

drug/day3/field_17.ome.tif | contrast (Actin)

10 images differ less than 2-fold from the others of the same repeat, or only by a few grey levels: not listed, all in discovery_report.txt.

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

**Dig into the numbers: other measures of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Otsu threshold

Otsu threshold (otsu_threshold, in the image's intensity units): The two-class Otsu threshold of the plane's histogram.

Two-class Otsu always splits, also a histogram with one mode.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 644 | 636 | 663

DMSO | day2 | 6 | 0 | 643.5 | 638 | 666

DMSO | day3 | 6 | 0 | 1099.5 | 1080 | 1108

drug | day1 | 5 | 0 | 641 | 641 | 660

drug | day2 | 6 | 0 | 654 | 642 | 38040

drug | day3 | 6 | 0 | 1095 | 1076 | 1112

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 1504 | 1496 | 1534

DMSO | day2 | 6 | 0 | 1508 | 1018 | 1548

DMSO | day3 | 6 | 0 | 1524 | 1503 | 1534

drug | day1 | 5 | 0 | 1515 | 1509 | 1524

drug | day2 | 6 | 0 | 1517.5 | 1499 | 1554

drug | day3 | 6 | 0 | 1521.5 | 546 | 1541

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 562 | 544 | 587

DMSO | day2 | 6 | 0 | 567 | 547 | 592

DMSO | day3 | 6 | 0 | 575 | 543 | 600

drug | day1 | 5 | 0 | 558 | 544 | 604

drug | day2 | 6 | 0 | 568 | 546 | 601

drug | day3 | 6 | 0 | 580.5 | 561 | 1505

Data of all the measures (CSV)

Otsu separation

Otsu separation (otsu_separation, 0 to 1): Between-class variance at the Otsu threshold over the total variance.

How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.93581 | 0.935532 | 0.936434

DMSO | day2 | 6 | 0 | 0.93669 | 0.827736 | 0.93955

DMSO | day3 | 6 | 0 | 0.935998 | 0.933859 | 0.938485

drug | day1 | 5 | 0 | 0.937257 | 0.934337 | 0.939969

drug | day2 | 6 | 0 | 0.937362 | 0.934881 | 0.943078

drug | day3 | 6 | 0 | 0.936553 | 0.931263 | 0.938853

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.914141 | 0.914073 | 0.915683

DMSO | day2 | 6 | 0 | 0.916255 | 0.807103 | 0.917026

DMSO | day3 | 6 | 0 | 0.914243 | 0.913509 | 0.915659

drug | day1 | 5 | 0 | 0.915445 | 0.914187 | 0.916697

drug | day2 | 6 | 0 | 0.915562 | 0.914197 | 0.916345

drug | day3 | 6 | 0 | 0.915423 | 0.911425 | 0.934666

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.9364 | 0.931936 | 0.93661

DMSO | day2 | 6 | 0 | 0.934078 | 0.824703 | 0.938326

DMSO | day3 | 6 | 0 | 0.935431 | 0.933422 | 0.936924

drug | day1 | 5 | 0 | 0.935322 | 0.933635 | 0.93663

drug | day2 | 6 | 0 | 0.934323 | 0.928453 | 0.937153

drug | day3 | 6 | 0 | 0.936342 | 0.915991 | 0.937671

Data of all the measures (CSV)

Share above the Otsu threshold

Share above the Otsu threshold (foreground_fraction, 0 to 1): Share of the finite pixels above the Otsu threshold.

Not the area the objects cover: on unimodal noise it is about 0.5.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.365831 | 0.362219 | 0.368812

DMSO | day2 | 6 | 0 | 0.3721 | 0.363463 | 0.381062

DMSO | day3 | 6 | 0 | 0.371006 | 0.370025 | 0.37505

drug | day1 | 5 | 0 | 0.371287 | 0.362375 | 0.371719

drug | day2 | 6 | 0 | 0.370916 | 0.367906 | 0.3768

drug | day3 | 6 | 0 | 0.371163 | 0.367675 | 0.373831

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.0775 | 0.0765125 | 0.0791125

DMSO | day2 | 6 | 0 | 0.0793719 | 0.0783438 | 0.112662

DMSO | day3 | 6 | 0 | 0.0777063 | 0.0770875 | 0.0794625

drug | day1 | 5 | 0 | 0.0786938 | 0.0763187 | 0.0796813

drug | day2 | 6 | 0 | 0.0789219 | 0.0780375 | 0.0797125

drug | day3 | 6 | 0 | 0.0794187 | 0.0781812 | 0.367606

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 0.365719 | 0.36235 | 0.36895

DMSO | day2 | 6 | 0 | 0.371663 | 0.363294 | 0.38105

DMSO | day3 | 6 | 0 | 0.370953 | 0.369994 | 0.375369

drug | day1 | 5 | 0 | 0.370656 | 0.362581 | 0.371869

drug | day2 | 6 | 0 | 0.370172 | 0.368088 | 0.377019

drug | day3 | 6 | 0 | 0.371447 | 0.0785562 | 0.373544

Data of all the measures (CSV)

Entropy

Entropy (entropy, 0 to 6 bits): Shannon entropy of the histogram regrouped into 64 bins over the plane's own range.

Relative to the plane's own minimum and maximum, so one bright pixel changes it.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 4.07656 | 4.04054 | 4.09594

DMSO | day2 | 6 | 0 | 4.07457 | 3.98475 | 5.32158

DMSO | day3 | 6 | 0 | 3.945 | 3.89147 | 4.09233

drug | day1 | 5 | 0 | 4.03766 | 3.99065 | 4.12779

drug | day2 | 6 | 0 | 4.05105 | 3.74422 | 4.10996

drug | day3 | 6 | 0 | 3.95614 | 3.85773 | 4.04265

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 1.42735 | 1.42343 | 1.4513

DMSO | day2 | 6 | 0 | 1.46245 | 1.45159 | 2.90038

DMSO | day3 | 6 | 0 | 1.44061 | 1.42957 | 1.46471

drug | day1 | 5 | 0 | 1.44797 | 1.41106 | 1.47043

drug | day2 | 6 | 0 | 1.45198 | 1.43699 | 1.46016

drug | day3 | 6 | 0 | 1.464 | 1.4448 | 4.5555

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, Tubulin. Each dot represents one field of view. Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 6 | 0 | 4.53415 | 4.4645 | 4.60938

DMSO | day2 | 6 | 0 | 4.59179 | 4.50878 | 5.40919

DMSO | day3 | 6 | 0 | 4.56934 | 4.51228 | 4.59762

drug | day1 | 5 | 0 | 4.54926 | 4.5249 | 4.58968

drug | day2 | 6 | 0 | 4.58986 | 4.49175 | 4.64906

drug | day3 | 6 | 0 | 4.53756 | 1.44049 | 4.57386

Data of all the measures (CSV)

## Is any image there twice? ⚠️ Please check

- 1 pair of images holds the same pixels.

- 1 pair of images may show the same field.

- Not assessed: 12 of 35 images (too few bright spots in the channel compared, so only a field at about the same place would be found (1 image); another pixel size than the rest, or none known, so not compared with the rest (11 images)).

Actin50 µm

DMSO, day1, DMSO/day1/field_06.ome.tif field_06.ome.tif · the same pixels, mirrored · grey range 193 to 1,258

Actin50 µm

DMSO, day1, DMSO/day1/field_09.ome.tif field_09.ome.tif · grey range 193 to 1,258

Actin50 µm

DMSO, day1, DMSO/day1/field_00.ome.tif field_00.ome.tif · 60 of 84 bright spots meet; about 84% of the field is in both · grey range 186 to 1,303

Actin50 µm

DMSO, day1, DMSO/day1/field_03.ome.tif field_03.ome.tif · grey range 186 to 1,303

**Legend: Pairs of images that may show the same field, side by side, compared in DNA**

How to read this

The two pictures of a row are a pair. The first line says where each is from; the first picture also says how the two are alike. Yellow line: the edge of the other image. What lies inside it is in both. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Pairs of images that may show the same field, side by side, compared in DNA. The Actin channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_06.ome.tif, DMSO, day1, DMSO/day1/field_09.ome.tif, DMSO, day1, DMSO/day1/field_00.ome.tif, DMSO, day1, DMSO/day1/field_03.ome.tif. The intensity display range was adjusted for each image (193 to 1,258; 193 to 1,258; 186 to 1,303; 186 to 1,303). Scale bar: 50 µm.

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

- No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif.

- Drawn here: Cells on Tubulin, Nuclei on DNA. The description does not say from which channel these masks were made, so the channel in which they stand out most is shown.

- Not assessed: whether the outlines are right: look at them yourself.

Tubulin20 µm

DMSO field_09.ome.tif · Cells on Tubulin · no channel clearly differs inside these outlines · grey range 399 to 767

DNA20 µm

DMSO field_09.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · grey range 191 to 3,406

Tubulin20 µm

DMSO field_00.ome.tif · Cells on Tubulin · grey range 386 to 743

Tubulin20 µm

drug field_00.ome.tif · Cells on Tubulin · grey range 386 to 735

**Legend: Segmentation of Cells, Nuclei in the images a check names, then in one image of each condition**

How to read this

Look for Cells, Nuclei that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Segmentation of Cells, Nuclei in the images a check names, then in one image of each condition. The Tubulin and DNA channels are displayed. Images are displayed in this order: DMSO (Tubulin, Cells), DMSO (DNA, Nuclei), DMSO (Tubulin, Cells), drug (Tubulin, Cells). The yellow lines highlight the outlines of Cells. The light blue lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (399 to 767; 191 to 3,406; 386 to 743; 386 to 735). Scale bar: 20 µm.

### What to do

- The outlines of Cells, Nuclei may not match the image in field_09.ome.tif. Open the image with its mask: do the outlines lie on the objects, and do most have one? An image without signal, or a copy of another image (see the other findings), comes first: then the mask can be right.

- No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif. Is the image really empty? Open it with its mask.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

### The outlines of Cells, Nuclei may not match the image in field_09.ome.tif

In this image, no channel is clearly brighter or dimmer inside the outlines than outside. In at least half of the other images one is. This is expected where the stain is weak or absent, such as in a negative control or a knock-out. Otherwise the mask file may belong to another image, or be shifted or turned; or most objects may have no outline.

What to do next

- If the outlines do not fit, find the right mask file or segment the image again, then run preprocessing and the mask step again. Measurements made with a wrong mask are wrong.

- If they lie on the objects but many objects have none, correct the segmentation before you count or measure.

- If the outlines are right, for example where the stain is absent or failed, keep the mask.

- DMSO/day1/field_09.ome.tif: Cells. In Tubulin the average brightness (of a reduced picture) is 527 inside the outlines and 524 outside. In the other 18 images: 701 inside and 433 outside.

- DMSO/day1/field_09.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 507 inside the outlines and 426 outside. In the other 33 images: 2,747 inside and 253 outside.

Seen by comparing the pixels inside and outside the outlines in every channel. It is not a warning of the run and excludes nothing. It needs most masks of a kind to be right: if most were wrong, this page could not see it.

### No outline in 1 image (Nuclei): drug/day1/field_09.ome.tif

Other images have outlines in this mask.

What to do next

- If it holds objects, segment it again, then run preprocessing and the mask step again.

- If it is empty, keep the mask.

- Nuclei: drug/day1/field_09.ome.tif

### Also noted

### Mask of excluded image

- Nothing to do; analyse the images again to use their masks.

- 2 masks belong to excluded images (or could belong only to excluded images) and are not used. (Cells/drug/day1/field_12.ome.tif; Nuclei/drug/day1/field_12.ome.tif)

Cells ⚠

Shown on Tubulin, where inside and outside the outlines differ most; yellow lines.

Tubulin50 µm

drug field_05.ome.tif · Cells on Tubulin · the image these outlines follow least · grey range 185 to 3,419

Nuclei ⚠

Shown on DNA, where inside and outside the outlines differ most; light blue lines.

DNA50 µm

drug field_05.ome.tif · Nuclei on DNA · the image these outlines follow least · grey range 386 to 748

DNA20 µm

DMSO field_01.ome.tif · Nuclei on DNA · grey range 192 to 3,425

DNA20 µm

drug field_01.ome.tif · Nuclei on DNA · grey range 191 to 3,390

Objects are shown on the middle of the image, or around the nearest one where the middle holds no whole one; regions on the whole image. Each picture has its own display range.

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

**Show the table: 70 rows, with mask, file, image, state, why**

mask | file | image | state | why

Cells | Cells/DMSO/day1/field_00.ome.tif | DMSO/day1/field_00.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_03.ome.tif | DMSO/day1/field_03.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_06.ome.tif | DMSO/day1/field_06.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_09.ome.tif | DMSO/day1/field_09.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_12.ome.tif | DMSO/day1/field_12.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_15.ome.tif | DMSO/day1/field_15.ome.tif | checked | none

Cells | Cells/DMSO/day2/field_01.ome.tif | DMSO/day2/field_01.ome.tif | checked | none

Cells | Cells/DMSO/day2/field_04.ome.tif | DMSO/day2/field_04.ome.tif | checked | none

Cells | Cells/DMSO/day2/field_07.ome.tif | DMSO/day2/field_07.ome.tif | checked | none

Cells | Cells/DMSO/day2/field_10.ome.tif | DMSO/day2/field_10.ome.tif | checked | none

Cells | Cells/DMSO/day2/field_13.ome.tif | DMSO/day2/field_13.ome.tif | checked | none

Cells | Cells/DMSO/day2/field_16.ome.tif | DMSO/day2/field_16.ome.tif | checked | none

Cells | Cells/DMSO/day3/field_02.ome.tif | DMSO/day3/field_02.ome.tif | checked | none

Cells | Cells/DMSO/day3/field_05.ome.tif | DMSO/day3/field_05.ome.tif | checked | none

Cells | Cells/DMSO/day3/field_08.ome.tif | DMSO/day3/field_08.ome.tif | checked | none

Cells | Cells/DMSO/day3/field_11.ome.tif | DMSO/day3/field_11.ome.tif | checked | none

Cells | Cells/DMSO/day3/field_14.ome.tif | DMSO/day3/field_14.ome.tif | checked | none

Cells | Cells/DMSO/day3/field_17.ome.tif | DMSO/day3/field_17.ome.tif | checked | none

Cells | Cells/drug/day1/field_00.ome.tif | drug/day1/field_00.ome.tif | checked | none

Cells | Cells/drug/day1/field_03.ome.tif | drug/day1/field_03.ome.tif | checked | none

Cells | Cells/drug/day1/field_06.ome.tif | drug/day1/field_06.ome.tif | checked | none

Cells | Cells/drug/day1/field_09.ome.tif | drug/day1/field_09.ome.tif | checked | none

Cells | Cells/drug/day1/field_15.ome.tif | drug/day1/field_15.ome.tif | checked | none

Cells | Cells/drug/day2/field_01.ome.tif | drug/day2/field_01.ome.tif | checked | none

Cells | Cells/drug/day2/field_04.ome.tif | drug/day2/field_04.ome.tif | checked | none

Cells | Cells/drug/day2/field_07.ome.tif | drug/day2/field_07.ome.tif | checked | none

Cells | Cells/drug/day2/field_10.ome.tif | drug/day2/field_10.ome.tif | checked | none

Cells | Cells/drug/day2/field_13.ome.tif | drug/day2/field_13.ome.tif | checked | none

Cells | Cells/drug/day2/field_16.ome.tif | drug/day2/field_16.ome.tif | checked | none

Cells | Cells/drug/day3/field_02.ome.tif | drug/day3/field_02.ome.tif | checked | none

Cells | Cells/drug/day3/field_05.ome.tif | drug/day3/field_05.ome.tif | checked | none

Cells | Cells/drug/day3/field_08.ome.tif | drug/day3/field_08.ome.tif | checked | none

Cells | Cells/drug/day3/field_11.ome.tif | drug/day3/field_11.ome.tif | checked | none

Cells | Cells/drug/day3/field_14.ome.tif | drug/day3/field_14.ome.tif | checked | none

Cells | Cells/drug/day3/field_17.ome.tif | drug/day3/field_17.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_00.ome.tif | DMSO/day1/field_00.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_03.ome.tif | DMSO/day1/field_03.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_06.ome.tif | DMSO/day1/field_06.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_09.ome.tif | DMSO/day1/field_09.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_12.ome.tif | DMSO/day1/field_12.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_15.ome.tif | DMSO/day1/field_15.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day2/field_01.ome.tif | DMSO/day2/field_01.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day2/field_04.ome.tif | DMSO/day2/field_04.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day2/field_07.ome.tif | DMSO/day2/field_07.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day2/field_10.ome.tif | DMSO/day2/field_10.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day2/field_13.ome.tif | DMSO/day2/field_13.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day2/field_16.ome.tif | DMSO/day2/field_16.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day3/field_02.ome.tif | DMSO/day3/field_02.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day3/field_05.ome.tif | DMSO/day3/field_05.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day3/field_08.ome.tif | DMSO/day3/field_08.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day3/field_11.ome.tif | DMSO/day3/field_11.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day3/field_14.ome.tif | DMSO/day3/field_14.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day3/field_17.ome.tif | DMSO/day3/field_17.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_00.ome.tif | drug/day1/field_00.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_03.ome.tif | drug/day1/field_03.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_06.ome.tif | drug/day1/field_06.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_09.ome.tif | drug/day1/field_09.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_15.ome.tif | drug/day1/field_15.ome.tif | checked | none

Nuclei | Nuclei/drug/day2/field_01.ome.tif | drug/day2/field_01.ome.tif | checked | none

Nuclei | Nuclei/drug/day2/field_04.ome.tif | drug/day2/field_04.ome.tif | checked | none

Nuclei | Nuclei/drug/day2/field_07.ome.tif | drug/day2/field_07.ome.tif | checked | none

Nuclei | Nuclei/drug/day2/field_10.ome.tif | drug/day2/field_10.ome.tif | checked | none

Nuclei | Nuclei/drug/day2/field_13.ome.tif | drug/day2/field_13.ome.tif | checked | none

Nuclei | Nuclei/drug/day2/field_16.ome.tif | drug/day2/field_16.ome.tif | checked | none

Nuclei | Nuclei/drug/day3/field_02.ome.tif | drug/day3/field_02.ome.tif | checked | none

Nuclei | Nuclei/drug/day3/field_05.ome.tif | drug/day3/field_05.ome.tif | checked | none

Nuclei | Nuclei/drug/day3/field_08.ome.tif | drug/day3/field_08.ome.tif | checked | none

Nuclei | Nuclei/drug/day3/field_11.ome.tif | drug/day3/field_11.ome.tif | checked | none

Nuclei | Nuclei/drug/day3/field_14.ome.tif | drug/day3/field_14.ome.tif | checked | none

Nuclei | Nuclei/drug/day3/field_17.ome.tif | drug/day3/field_17.ome.tif | checked | none

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Are my objects outlined and whole? ✅ Nothing found

- Looked for and not found: an image without outlines, a condition with missing outlines, objects without a partner, and an unusual number of outlines (35 of 35 images).

- drug/day2/field_04.ome.tif, Cells: 28 % of the outlines cut by the border; 15 % in a typical image.

- Not assessed: merged, split and missing objects.

Cells

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one field of view (number of outlines of Cells). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

Nuclei

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Nuclei in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Nuclei in each image. Each dot represents one field of view (number of outlines of Nuclei). Colours indicate the conditions (n = 5-6 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

This assumes: each outline is one object, and every object has one.

**Details**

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

condition | Cells per image | Nuclei per image | outlines

DMSO | 80 (79 to 80) | 80 (79 to 80) | the outlines of Cells, Nuclei may be wrong in 1 image

drug | 80 (5 to 80) | 80 (0 to 80) | no warning, but Cells judged in 7 of 17 images, Nuclei judged in 16 of 17 images

Per image: the median; in brackets, the lowest and the highest.

Please check: the bright area is at least 1.5 times the outlined area, and this ratio is at least 1.5 times that of the lowest condition. No warning: under this limit, so a smaller part of the objects can still be without an outline. “No warning” in the table is about the outlines only: a condition can have another finding, such as its background.

**How the outlines are counted**

- Cells: median number of whole outlines per image: DMSO about 66, drug 66 (single images: 5 to 72); the border cuts 18 % of them (median of the images)

- Nuclei: median number of whole outlines per image: 77 (single images: 0 to 80); the border cuts 4 % of them (median of the images)

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

- Cells: the image border cuts 476 of 2,724 outlines (17 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 87 of 2,719 outlines (3 %).

- Nuclei: no outline in 1 of 35 images.

- Cells with no Nuclei inside: 80 of 2,724 (3 %).

Outlines of Cells per image, median (lowest to highest): DMSO 80 (79 to 80); drug 80 (5 to 80); the border cuts 18 % of them.

**Suggested relationships**

Computed by the mask step from the mask files the run recorded: the same paths, types, images and axes, with the fingerprints bound when their headers were read. Written to mask_relationships.json, SHA-256 CHECKSUM.

Objects without a partner

- Cells with no Nuclei inside: 80 of 2,724 (3 %)

- Nuclei outside every Cells: 75 of 2,719 (3 %)

Some can be real; many can mean that one of the two segmentations missed objects or found false ones. Open a few images with their masks.

Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 35 | 2,724 | 1

Nuclei | instances | one object per label | 35 | 2,719 | 1

Relationships found

Mask | Relationship (suggested) | Other mask | Objects inside | Other mask's objects with 0/1/2/3+ | Outside the other mask | Less than half inside any one of its objects | Equally in two or more of its objects (no parent)

Nuclei | inside | Cells | 2,644 of 2,719 | 80/2,644/0/0 | 75 | 0 | 0

Hierarchy (direct parents only) Cells Nuclei

Thresholds: the defaults.

Suggestions from overlap evidence, not established biological relationships.

## What was not checked?

Each section marked “Not checked” or “Partly checked” says what could not be checked, and why.

Not in this run: Z step and time step: no file of this run holds several slices or time points. Films: this run has none. Z-stacks: this run keeps none in 3-D. Tissue: this run has no colour images.

No check looks for: debris, one stain leaking into another channel, seams and empty tiles of stitched images, the exposure and laser or lamp power, where on the plate the images were taken, and how much of the range of the detector the signal uses; blur in only part of an image (a gap between the cells gives the same values); in which order the images were taken: the files hold no time.

**Details**

### What no check can tell

- No warning means that the checks that were made found nothing. Each section says which checks could not be made.

- Whether a stain is what its label says. Two channels exchanged in the same way everywhere are not seen.

- Why a repeat or an image differs: it can be the microscope, the preparation or the biology.

- Whether the conditions were imaged with the same exposure, laser or lamp power and gain: these settings are not read from the files.

- Whether most images of a repeat share a fault. An image is compared with the others of its condition and repeat only, so when about half of them are wrong in the same way, none is named.

- What an image measure means: a bright area is not always an object, a low local variance is not always blur, and uneven tiles can be the sample or the light.

- Whether the outlines are right. The mask files can be read; which mask lies inside which is a suggestion from their overlap.

- Whether the conditions differ: they are counted and described, never tested. Whether they can be compared as biology is for you to judge.

- Whether a representative image looks like the others to your eye: it is chosen by its quality measures only.

- Whether the files changed since: the page shows the run it names at the top.
