# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What did I image?

- 12 images: 2 conditions, 3 biological repeats in each.

- 3 channels: DNA, AGP, Mito.

- No control is marked. Is DMSO the control?

condition | repeat_01 | repeat_02 | repeat_03 | all images

DMSO | 2 | 2 | 2 | 6

FK-866 | 2 | 2 | 2 | 6

cyan: DNA · magenta: AGP · yellow: Mito50 µm

Merged image field_05.tif · intensity display range set for each channel

DNA50 µm

DNA field_05.tif · grey range 659 to 20,741

AGP50 µm

AGP field_05.tif · grey range 1,843 to 17,912

Mito50 µm

Mito field_05.tif · grey range 1,270 to 8,398

**Legend: Representative image of the DMSO condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat repeat_02. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the DMSO condition. [Sample, staining] was imaged using [microscope, objective]. The merged image (DNA, cyan; AGP, magenta; Mito, yellow) and the individual channels (DNA, AGP and Mito) are displayed. The intensity display range was adjusted for each channel. Scale bar: 50 µm. Image selected from 6 fields of view, three biological repeats.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

### Also noted

### No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 5, Design, “Compared against”), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

condition | compared with | biological repeats | wells or dishes | images

DMSO | none | 3 | 6 | 6

FK-866 | none | 3 | 6 | 6

### Images per technical repeat

condition | biological repeat | technical repeat | images

DMSO | repeat_01 | E08 | 1

DMSO | repeat_01 | I15 | 1

DMSO | repeat_02 | E08 | 1

DMSO | repeat_02 | I15 | 1

DMSO | repeat_03 | E08 | 1

DMSO | repeat_03 | I15 | 1

FK-866 | repeat_01 | D19 | 1

FK-866 | repeat_01 | H04 | 1

FK-866 | repeat_02 | D19 | 1

FK-866 | repeat_02 | H04 | 1

FK-866 | repeat_03 | D19 | 1

FK-866 | repeat_03 | H04 | 1

Data (CSV)

Every biological repeat has the number of images the description declares.

The folders were confirmed as biological repeats on 2026-01-01.

## What should I look at first?

- 3 things to check, the most serious first.

- repeat_01 has a lower intensity than the other repeats in Mito, in every condition

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866)

- Saturated signal in 1 image (32 pixels)

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 1 of 12 images is named by a check of single images or masks. The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size; a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; the same file twice, the same pixels twice, and the same field twice; a mask file that does not fit its image, and outlines that follow no channel

- Not checked, or only in part: Are the channels tagged correctly?; Is the light even across the image?; Is every image in focus?; Which images are unlike the others?; Are my objects outlined and whole?

**Details**

what was found | section | images | can look like a difference between conditions

1 | repeat_01 has a lower intensity than the other repeats in Mito, in every condition | Are the repeats of each condition alike? | - | yes

2 | Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866) | Are the repeats of each condition alike? | - | yes

3 | Saturated signal in 1 image (32 pixels) | Is the signal too bright or cut off? | 1 | yes

4 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

The findings marked “note” are facts to know, not faults.

## Were all my images read, with the right size? ✅ Nothing found

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size (12 of 12 images).

- Every image has 392 × 392 pixels (height × width). One pixel is 0.598 µm, so each shows 234 × 234 µm.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

recorded

Pixel type | uint16

Image type | separate channels

Z projection | not known: this run did not project the images, and does not record whether that was done before

Stored axes | CYX

Channels, in the order of the file | DNA, AGP, Mito

Size of the images | Every image has 392 × 392 pixels (height × width). One pixel is 0.598 µm, so each shows 234 × 234 µm.

Pixel size of X and Y recorded | 12 of 12 images

Calibration file | none

Experiment folder | images

### Pixel sizes

X | X from | Y | Y from | images

0.598 µm | header | 0.598 µm | header | 12

### Dimensions

stored axes | roles | roles from | planes per image | images

CYX | CYX | header | 1 | 12

## Are the channels tagged correctly? ➖ Partly checked

- Each channel image is compared with the images of all channels in the other biological repeats, using its intensity and texture measures.

- The channel least like itself: Mito in FK-866, repeat_03, H04, 0%.

- Looked for and not found: exchanged channels (12 of 12 images).

- Not assessed: a channel unlike itself without looking like another (few images to compare with, or a condition in one repeat only); one stain leaking into another channel, and an exchange made in the same way in every repeat.

**Legend: Similarity of each channel to itself in the other biological repeats**

How to read this

For each image of a channel, the 10 most similar images are found among all channels in the other biological repeats, by intensity and texture (equally many in each repeat; fewer when there are few images). The number is how many of them carry the same channel name: 100 %, the channel looks like itself there; 0 %, it looks like other channels. Each row is one well or dish. "Like" names the channel it looks like, where the check names it. Point at a square to see all the shares. No statistical test was performed.

For a figure legend

Similarity of each channel to itself in the other biological repeats. Each channel image was compared with the images of all channels in the other biological repeats, using intensity and texture measures, each divided by its standard deviation within a channel. The percentage of the 10 most similar images that carry the same channel name is displayed (mean of the images; darker squares indicate higher values). Each row is one well or dish (n = 4 fields of view per repeat, three biological repeats).

DNA50 µm

DNA field_01.tif · grey range 379 to 21,198

AGP50 µm

AGP field_01.tif · grey range 700 to 14,764

Mito50 µm

Mito field_01.tif · grey range 1,132 to 13,452

**Legend: Representative image of the FK-866 condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat repeat_03. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the FK-866 condition. [Sample, staining] was imaged using [microscope, objective]. The DNA, AGP and Mito channels are displayed. The intensity display range was adjusted for each channel. Scale bar: 50 µm. Image selected from 6 fields of view, three biological repeats.

This assumes: most images of the other repeats have the right channel names. With two repeats that disagree, both can be named: this check cannot tell which one is right. Two stains that look alike, such as those of the endoplasmic reticulum and of RNA, can be exchanged without being named.

**Details**

**Dig into the numbers: the share of every channel among the most similar images, for each well or dish**

condition | biological repeat | well or dish | channel | DNA | AGP | Mito

DMSO | repeat_01 | E08 | AGP | 0% | 100% | 0%

DMSO | repeat_01 | E08 | DNA | 100% | 0% | 0%

DMSO | repeat_01 | E08 | Mito | 0% | 0% | 100%

DMSO | repeat_01 | I15 | AGP | 0% | 100% | 0%

DMSO | repeat_01 | I15 | DNA | 100% | 0% | 0%

DMSO | repeat_01 | I15 | Mito | 0% | 0% | 100%

DMSO | repeat_02 | E08 | AGP | 0% | 100% | 0%

DMSO | repeat_02 | E08 | DNA | 100% | 0% | 0%

DMSO | repeat_02 | E08 | Mito | 0% | 0% | 100%

DMSO | repeat_02 | I15 | AGP | 0% | 100% | 0%

DMSO | repeat_02 | I15 | DNA | 100% | 0% | 0%

DMSO | repeat_02 | I15 | Mito | 0% | 50% | 50%

DMSO | repeat_03 | E08 | AGP | 0% | 100% | 0%

DMSO | repeat_03 | E08 | DNA | 100% | 0% | 0%

DMSO | repeat_03 | E08 | Mito | 0% | 75% | 25%

DMSO | repeat_03 | I15 | AGP | 0% | 100% | 0%

DMSO | repeat_03 | I15 | DNA | 100% | 0% | 0%

DMSO | repeat_03 | I15 | Mito | 0% | 25% | 75%

FK-866 | repeat_01 | D19 | AGP | 0% | 75% | 25%

FK-866 | repeat_01 | D19 | DNA | 100% | 0% | 0%

FK-866 | repeat_01 | D19 | Mito | 0% | 0% | 100%

FK-866 | repeat_01 | H04 | AGP | 0% | 75% | 25%

FK-866 | repeat_01 | H04 | DNA | 100% | 0% | 0%

FK-866 | repeat_01 | H04 | Mito | 0% | 0% | 100%

FK-866 | repeat_02 | D19 | AGP | 0% | 100% | 0%

FK-866 | repeat_02 | D19 | DNA | 100% | 0% | 0%

FK-866 | repeat_02 | D19 | Mito | 0% | 25% | 75%

FK-866 | repeat_02 | H04 | AGP | 0% | 100% | 0%

FK-866 | repeat_02 | H04 | DNA | 100% | 0% | 0%

FK-866 | repeat_02 | H04 | Mito | 0% | 0% | 100%

FK-866 | repeat_03 | D19 | AGP | 0% | 75% | 25%

FK-866 | repeat_03 | D19 | DNA | 100% | 0% | 0%

FK-866 | repeat_03 | D19 | Mito | 0% | 75% | 25%

FK-866 | repeat_03 | H04 | AGP | 25% | 75% | 0%

FK-866 | repeat_03 | H04 | DNA | 100% | 0% | 0%

FK-866 | repeat_03 | H04 | Mito | 75% | 25% | 0%

Limits: the 10 nearest images; an exchange from 60% of them with the other's name, for both channels; unlike itself up to 10% with its own name.

channel ID | declared name | names in the image headers

AGP | none | AGP

DNA | none | DNA

Mito | none | Mito

### Channels of the files, in stored order

condition | biological repeat | technical repeat | channel IDs | header names | images

DMSO | repeat_01 | E08 | DNA, AGP, Mito | DNA, AGP, Mito | 1

DMSO | repeat_01 | I15 | DNA, AGP, Mito | DNA, AGP, Mito | 1

DMSO | repeat_02 | E08 | DNA, AGP, Mito | DNA, AGP, Mito | 1

DMSO | repeat_02 | I15 | DNA, AGP, Mito | DNA, AGP, Mito | 1

DMSO | repeat_03 | E08 | DNA, AGP, Mito | DNA, AGP, Mito | 1

DMSO | repeat_03 | I15 | DNA, AGP, Mito | DNA, AGP, Mito | 1

FK-866 | repeat_01 | D19 | DNA, AGP, Mito | DNA, AGP, Mito | 1

FK-866 | repeat_01 | H04 | DNA, AGP, Mito | DNA, AGP, Mito | 1

FK-866 | repeat_02 | D19 | DNA, AGP, Mito | DNA, AGP, Mito | 1

FK-866 | repeat_02 | H04 | DNA, AGP, Mito | DNA, AGP, Mito | 1

FK-866 | repeat_03 | D19 | DNA, AGP, Mito | DNA, AGP, Mito | 1

FK-866 | repeat_03 | H04 | DNA, AGP, Mito | DNA, AGP, Mito | 1

## Are the repeats of each condition alike? ⚠️ Please check

- Each biological repeat is compared with the other repeats of the same condition.

- repeat_01 has a lower intensity than the other repeats in Mito, in every condition.

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866).

- The largest difference between the repeats of a condition is 5.38-fold (Mito, FK-866).

- Not assessed: the focus of the repeats (too few images in each repeat to judge the focus of a whole repeat); the exposure, the laser or lamp power and the gain (they are not read from the files).

DNA ⚠

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the DNA channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the DNA channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

AGP ⚠

compared with the other repeats: alike 2.6× or more, up or down

Amount of stain: FK-866, repeat_03 (0.34×). Not judged: this column has no limit and is shown to compare.

**Legend: Differences between the biological repeats of each condition in the AGP channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the AGP channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Mito ⚠

compared with the other repeats: alike 2.6× or more, up or down

Focus: FK-866, repeat_03 (0.33×). Below 1× is less sharp: are the images blurred? Above 1× is sharper: other structures, or noise. Not judged: in this condition a repeat has too few images with a value (5 are needed in each).

**Legend: Differences between the biological repeats of each condition in the Mito channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the Mito channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

### What to do

- repeat_01 has a lower intensity than the other repeats in Mito, in every condition. Look up how Mito was stained and imaged in repeat_01 and in the others: staining batch, exposure, laser or lamp power.

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866). See the map of the repeats: which channel, which condition? The repeats are named in the Details.

At the microscope: use the same exposure, light and gain for all repeats, and stain them alike.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal intensity does not prove it. Only then does a difference come from the staining or the biology.

**Details**

### repeat_01 has a lower intensity than the other repeats in Mito, in every condition

Mito: the intensity of repeat_01 is 2.2 to 2.8 times lower than the median of the other repeats (median intensity), in each of the 2 conditions compared. Largest in FK-866: repeat_01 (908) against 2,504. The numbers do not say why it differs. The camera's offset and the background are not taken off, so the true fold above the background is usually larger.

What to do next

- Compare the conditions within each repeat, so that this difference is not taken for one between conditions.

- If neither the staining nor the imaging differed, the samples may. Keep the images and note the difference.

### FK-866 in each repeat

Mito50 µm

repeat_01 field_04.tif · grey range 656 to 13,452

Mito50 µm

repeat_02 field_05.tif · grey range 656 to 13,452

Mito50 µm

repeat_03 field_01.tif · grey range 656 to 13,452

**Legend: FK-866 in each repeat**

How to read this

For each repeat shown: the image nearest its median. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

FK-866 in each repeat. The Mito channel is displayed. Images are displayed in this order: repeat_01, repeat_02, repeat_03. The intensity display range is 656 to 13,452 for all images. Scale bar: 50 µm.

### Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866)

3 differences of 1.5-fold or more between the repeats of the same condition. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. The median intensity is that of whole images, so a repeat with more stained material per image has a higher one even when all is stained the same.

What to do next

- Look at the images of those repeats: less in the image, a different focus or a different staining?

- If all images of a repeat are faulty, you can leave the repeat out. Repeats also differ when nothing is wrong.

- AGP, median intensity: 1.75-fold in FK-866 (repeat_02 higher)

- AGP, brightest pixels: 1.81-fold in FK-866 (repeat_03 higher)

- DNA, brightest pixels: 1.54-fold in FK-866 (repeat_02 lowest, repeat_03 highest)

DNA ⚠

⚠ a repeat named by a check, in this measurethe other repeats

**Legend: Measures of the DNA channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: repeat_01, repeat_02, repeat_03). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Orange with ⚠: a repeat named by a check, in the measure in which it is named. No statistical test was performed.

For a figure legend

Measures of the DNA channel in each biological repeat. Each dot represents one field of view (n = 2 fields of view per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). The black lines indicate the mean of each repeat. Repeats in orange, with ⚠, were flagged by a check.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | repeat_01 | 2 | 307328 | 524 | 1098 | 23855

DMSO | repeat_02 | 2 | 307328 | 668 | 1299 | 23910

DMSO | repeat_03 | 2 | 307328 | 831 | 1230 | 22184

FK-866 | repeat_01 | 2 | 307328 | 470 | 808 | 31478

FK-866 | repeat_02 | 2 | 307328 | 774 | 1104 | 24740

FK-866 | repeat_03 | 2 | 307328 | 426 | 991 | 46118

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the DNA channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the DNA channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line. Dashed lines indicate the repeats that differ from the others of their condition.

AGP ⚠

⚠ a repeat named by a check, in this measurethe other repeats

**Legend: Measures of the AGP channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: repeat_01, repeat_02, repeat_03). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Orange with ⚠: a repeat named by a check, in the measure in which it is named. No statistical test was performed.

For a figure legend

Measures of the AGP channel in each biological repeat. Each dot represents one field of view (n = 2 fields of view per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). The black lines indicate the mean of each repeat. Repeats in orange, with ⚠, were flagged by a check.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | repeat_01 | 2 | 307328 | 1099 | 5122 | 20908

DMSO | repeat_02 | 2 | 307328 | 2593 | 5777 | 21131

DMSO | repeat_03 | 2 | 307328 | 1326 | 4525 | 16441

FK-866 | repeat_01 | 2 | 307328 | 1066 | 3269 | 19949

FK-866 | repeat_02 | 2 | 307328 | 1334 | 5247 | 16757

FK-866 | repeat_03 | 2 | 307328 | 765 | 2960 | 39405

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the AGP channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the AGP channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line. Dashed lines indicate the repeats that differ from the others of their condition.

Mito ⚠

⚠ a repeat named by a check, in this measurethe other repeats

**Legend: Measures of the Mito channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: repeat_01, repeat_02, repeat_03). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Orange with ⚠: a repeat named by a check, in the measure in which it is named. Dark outline: an image flagged by a check of the intensity in this channel. No statistical test was performed.

For a figure legend

Measures of the Mito channel in each biological repeat. Each dot represents one field of view (n = 2 fields of view per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). The black lines indicate the mean of each repeat. Repeats in orange, with ⚠, were flagged by a check. Fields of view with a dark outline were flagged by a check of the intensity.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | repeat_01 | 2 | 307328 | 637 | 1163 | 6653

DMSO | repeat_02 | 2 | 307328 | 1187 | 2373 | 9040

DMSO | repeat_03 | 2 | 307328 | 1057 | 2804 | 15511

FK-866 | repeat_01 | 2 | 307328 | 582 | 918 | 4706

FK-866 | repeat_02 | 2 | 307328 | 1350 | 2541 | 15993

FK-866 | repeat_03 | 2 | 307328 | 1182 | 2500 | 30144

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the Mito channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the Mito channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line. Dashed lines indicate the repeats that differ from the others of their condition.

Each repeat's value is the mean of its images' values, for the median intensity and for the brightest pixels (for a stain that covers less than half of an image). Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

The focus of the repeats was not judged everywhere: too few images in each repeat to judge the focus of a whole repeat.

**Dig into the numbers: every comparison of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats of each condition, in each channel**

How to read this

Each square is one condition and channel: the repeat with the highest intensity divided by the one with the lowest, in the median intensity or the brightest pixels, whichever differs more. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition, in each channel. The highest mean of a biological repeat was divided by the lowest; the mean of a repeat is that of its images (median of the pixel intensities or 99.8th percentile of the pixel intensities, whichever differs more). The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold (three biological repeats per condition). Ratios in bold were flagged by a check (from 1.5-fold).

**Every comparison**

condition | channel | measurement | fold | lowest | highest | flagged

FK-866 | Mito | brightest pixels | 5.38 | repeat_01 (4,618) | repeat_03 (24,856) | yes

FK-866 | Mito | median intensity | 2.8 | repeat_01 (908) | repeat_02 (2,539) | yes

DMSO | Mito | median intensity | 2.42 | repeat_01 (1,158) | repeat_03 (2,805) | yes

DMSO | Mito | brightest pixels | 2.33 | repeat_01 (6,708) | repeat_03 (15,635) | yes

FK-866 | AGP | brightest pixels | 1.81 | repeat_02 (17,028) | repeat_03 (30,894) | yes

FK-866 | AGP | median intensity | 1.75 | repeat_03 (2,984) | repeat_02 (5,218) | yes

FK-866 | DNA | brightest pixels | 1.54 | repeat_02 (24,708) | repeat_03 (37,938) | yes

FK-866 | DNA | median intensity | 1.37 | repeat_01 (807) | repeat_02 (1,104) | no

DMSO | AGP | brightest pixels | 1.29 | repeat_03 (16,524) | repeat_02 (21,398) | no

DMSO | AGP | median intensity | 1.28 | repeat_03 (4,527) | repeat_02 (5,784) | no

DMSO | DNA | median intensity | 1.2 | repeat_01 (1,092) | repeat_02 (1,308) | no

DMSO | DNA | brightest pixels | 1.1 | repeat_03 (22,134) | repeat_02 (24,354) | no

## Do the conditions differ within a repeat? To know

- DMSO is divided by FK-866 in each biological repeat.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions (12 of 12 images).

- The largest difference in intensity is 0.51× (Mito, brightest pixels: DMSO ÷ FK-866 in repeat_02). It is shown, not judged.

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

DNA

DMSO ÷ FK-866: alike 2.6× or more, up or down

**Legend: Difference between DMSO and FK-866 within each biological repeat in the DNA channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of FK-866 in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and FK-866 within each biological repeat in the DNA channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of FK-866 in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

AGP

DMSO ÷ FK-866: alike 2.6× or more, up or down

**Legend: Difference between DMSO and FK-866 within each biological repeat in the AGP channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of FK-866 in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and FK-866 within each biological repeat in the AGP channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of FK-866 in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Mito

DMSO ÷ FK-866: alike 2.6× or more, up or down

**Legend: Difference between DMSO and FK-866 within each biological repeat in the Mito channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of FK-866 in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and FK-866 within each biological repeat in the Mito channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of FK-866 in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: the conditions of a repeat were stained and imaged alike, which this page cannot see. Only then does a difference between them come from the condition.

**Details**

### How each condition was imaged, and its intensity

condition | AGP: median intensity | AGP: brightest pixels | DNA: median intensity | DNA: brightest pixels | Mito: median intensity | Mito: brightest pixels

DMSO | 5,182 | 19,556 | 1,216 | 22,898 | 2,372 | 8,882

FK-866 | 3,542 | 18,366 | 976 | 26,061 | 2,318 | 13,753

The intensity is the median of the images of the condition. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

**Dig into the numbers: the intensity of each repeat, by condition**

DNA

**Legend: Intensity of the DNA channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: repeat_01, repeat_02, repeat_03). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the DNA channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 1098 | 1299

FK-866 | 3 | 6 | 808 | 1104

AGP

**Legend: Intensity of the AGP channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: repeat_01, repeat_02, repeat_03). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the AGP channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 4525 | 5777

FK-866 | 3 | 6 | 2960 | 5247

Mito

**Legend: Intensity of the Mito channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: repeat_01, repeat_02, repeat_03). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the Mito channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 1163 | 2804

FK-866 | 3 | 6 | 918 | 2541

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

## Is the light even across the image? ➖ Not checked

- Not assessed: this question (fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light).

**Details**

Not assessed (repeats repeat_01, repeat_02, repeat_03; DNA, AGP, Mito): fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light.

## Is every image in focus? ➖ Not checked

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

**Dig into the numbers: sharpness of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Normalised variance

Normalised variance (normalized_variance, 0 or more): Variance over the squared mean (the squared coefficient of variation).

Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.221737 | 0.201837 | 0.241636

DMSO | repeat_02 | 2 | 0 | 0.143647 | 0.139193 | 0.1481

DMSO | repeat_03 | 2 | 0 | 0.186353 | 0.177773 | 0.194933

FK-866 | repeat_01 | 2 | 0 | 0.529416 | 0.338569 | 0.720263

FK-866 | repeat_02 | 2 | 0 | 0.203146 | 0.157038 | 0.249254

FK-866 | repeat_03 | 2 | 0 | 0.9515 | 0.569058 | 1.33394

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 1.8055 | 1.79117 | 1.81983

DMSO | repeat_02 | 2 | 0 | 1.64363 | 1.56842 | 1.71883

DMSO | repeat_03 | 2 | 0 | 1.76748 | 1.59074 | 1.94423

FK-866 | repeat_01 | 2 | 0 | 3.99806 | 3.01132 | 4.98481

FK-866 | repeat_02 | 2 | 0 | 2.25628 | 2.12958 | 2.38298

FK-866 | repeat_03 | 2 | 0 | 3.7191 | 3.1951 | 4.24309

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.300064 | 0.235961 | 0.364166

DMSO | repeat_02 | 2 | 0 | 0.194574 | 0.173039 | 0.216109

DMSO | repeat_03 | 2 | 0 | 0.343824 | 0.308806 | 0.378841

FK-866 | repeat_01 | 2 | 0 | 0.235138 | 0.16574 | 0.304535

FK-866 | repeat_02 | 2 | 0 | 0.392368 | 0.237068 | 0.547668

FK-866 | repeat_03 | 2 | 0 | 0.75618 | 0.496626 | 1.01573

Data of all the measures (CSV)

Tenengrad (central differences)

Tenengrad (central differences) (tenengrad, 0 or more): Mean squared central difference in X and Y over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone; not the Sobel Tenengrad. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0133448 | 0.0128825 | 0.0138071

DMSO | repeat_02 | 2 | 0 | 0.00956599 | 0.00876371 | 0.0103683

DMSO | repeat_03 | 2 | 0 | 0.00830791 | 0.0076918 | 0.00892402

FK-866 | repeat_01 | 2 | 0 | 0.0309327 | 0.0270956 | 0.0347699

FK-866 | repeat_02 | 2 | 0 | 0.0148877 | 0.0126776 | 0.0170977

FK-866 | repeat_03 | 2 | 0 | 0.0296797 | 0.0194912 | 0.0398681

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0678339 | 0.0624116 | 0.0732563

DMSO | repeat_02 | 2 | 0 | 0.0556264 | 0.047036 | 0.0642168

DMSO | repeat_03 | 2 | 0 | 0.0459591 | 0.0398691 | 0.0520491

FK-866 | repeat_01 | 2 | 0 | 0.148527 | 0.108443 | 0.188611

FK-866 | repeat_02 | 2 | 0 | 0.0860895 | 0.0856851 | 0.0864939

FK-866 | repeat_03 | 2 | 0 | 0.118754 | 0.0833515 | 0.154157

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0370506 | 0.0237674 | 0.0503339

DMSO | repeat_02 | 2 | 0 | 0.0155781 | 0.0112169 | 0.0199392

DMSO | repeat_03 | 2 | 0 | 0.0289843 | 0.0173885 | 0.0405801

FK-866 | repeat_01 | 2 | 0 | 0.0165168 | 0.0120128 | 0.0210209

FK-866 | repeat_02 | 2 | 0 | 0.0498303 | 0.0284052 | 0.0712554

FK-866 | repeat_03 | 2 | 0 | 0.0216312 | 0.0151205 | 0.0281418

Data of all the measures (CSV)

Variance of the Laplacian

Variance of the Laplacian (laplacian_variance, 0 or more): Variance of the 4-neighbour Laplacian over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0145774 | 0.012646 | 0.0165088

DMSO | repeat_02 | 2 | 0 | 0.0114259 | 0.0104934 | 0.0123583

DMSO | repeat_03 | 2 | 0 | 0.00800933 | 0.00745348 | 0.00856518

FK-866 | repeat_01 | 2 | 0 | 0.0349622 | 0.0333309 | 0.0365935

FK-866 | repeat_02 | 2 | 0 | 0.0154449 | 0.0130199 | 0.01787

FK-866 | repeat_03 | 2 | 0 | 0.0209947 | 0.0124262 | 0.0295631

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0329152 | 0.0259599 | 0.0398705

DMSO | repeat_02 | 2 | 0 | 0.0221135 | 0.0132962 | 0.0309309

DMSO | repeat_03 | 2 | 0 | 0.0116431 | 0.00858621 | 0.0147

FK-866 | repeat_01 | 2 | 0 | 0.101209 | 0.0873482 | 0.11507

FK-866 | repeat_02 | 2 | 0 | 0.0668241 | 0.0482973 | 0.0853509

FK-866 | repeat_03 | 2 | 0 | 0.046484 | 0.0204075 | 0.0725606

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0528474 | 0.0303978 | 0.0752971

DMSO | repeat_02 | 2 | 0 | 0.0191266 | 0.0134736 | 0.0247797

DMSO | repeat_03 | 2 | 0 | 0.0406779 | 0.0198398 | 0.061516

FK-866 | repeat_01 | 2 | 0 | 0.0220688 | 0.0188266 | 0.025311

FK-866 | repeat_02 | 2 | 0 | 0.0552073 | 0.0412804 | 0.0691342

FK-866 | repeat_03 | 2 | 0 | 0.0139943 | 0.0098288 | 0.0181598

Data of all the measures (CSV)

Neighbour correlation at 1 px

Neighbour correlation at 1 px (correlation_1, -1 to 1): Pearson correlation of each pixel with the pixel 1 to the right and 1 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.981917 | 0.981196 | 0.982638

DMSO | repeat_02 | 2 | 0 | 0.979852 | 0.978794 | 0.98091

DMSO | repeat_03 | 2 | 0 | 0.986955 | 0.986616 | 0.987294

FK-866 | repeat_01 | 2 | 0 | 0.980413 | 0.975055 | 0.985771

FK-866 | repeat_02 | 2 | 0 | 0.977912 | 0.976157 | 0.979667

FK-866 | repeat_03 | 2 | 0 | 0.991006 | 0.990465 | 0.991547

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.989775 | 0.988756 | 0.990794

DMSO | repeat_02 | 2 | 0 | 0.990993 | 0.989859 | 0.992127

DMSO | repeat_03 | 2 | 0 | 0.99323 | 0.992973 | 0.993487

FK-866 | repeat_01 | 2 | 0 | 0.989579 | 0.989499 | 0.989659

FK-866 | repeat_02 | 2 | 0 | 0.98909 | 0.988155 | 0.990026

FK-866 | repeat_03 | 2 | 0 | 0.991697 | 0.990174 | 0.99322

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.962491 | 0.956095 | 0.968888

DMSO | repeat_02 | 2 | 0 | 0.975994 | 0.971683 | 0.980305

DMSO | repeat_03 | 2 | 0 | 0.974445 | 0.965826 | 0.983064

FK-866 | repeat_01 | 2 | 0 | 0.977909 | 0.976804 | 0.979015

FK-866 | repeat_02 | 2 | 0 | 0.962009 | 0.961832 | 0.962186

FK-866 | repeat_03 | 2 | 0 | 0.991896 | 0.991506 | 0.992287

Data of all the measures (CSV)

Neighbour correlation at 4 px

Neighbour correlation at 4 px (correlation_4, -1 to 1): Pearson correlation of each pixel with the pixel 4 to the right and 4 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.845716 | 0.831677 | 0.859754

DMSO | repeat_02 | 2 | 0 | 0.833253 | 0.823971 | 0.842534

DMSO | repeat_03 | 2 | 0 | 0.876632 | 0.874095 | 0.879169

FK-866 | repeat_01 | 2 | 0 | 0.844967 | 0.818453 | 0.871481

FK-866 | repeat_02 | 2 | 0 | 0.810475 | 0.79549 | 0.825459

FK-866 | repeat_03 | 2 | 0 | 0.904765 | 0.896561 | 0.912969

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.879524 | 0.871207 | 0.887841

DMSO | repeat_02 | 2 | 0 | 0.887742 | 0.87974 | 0.895744

DMSO | repeat_03 | 2 | 0 | 0.90784 | 0.906259 | 0.909421

FK-866 | repeat_01 | 2 | 0 | 0.889513 | 0.883093 | 0.895932

FK-866 | repeat_02 | 2 | 0 | 0.887703 | 0.886596 | 0.88881

FK-866 | repeat_03 | 2 | 0 | 0.893294 | 0.879396 | 0.907191

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.726021 | 0.699605 | 0.752437

DMSO | repeat_02 | 2 | 0 | 0.803488 | 0.772134 | 0.834843

DMSO | repeat_03 | 2 | 0 | 0.806882 | 0.761137 | 0.852627

FK-866 | repeat_01 | 2 | 0 | 0.830162 | 0.827095 | 0.83323

FK-866 | repeat_02 | 2 | 0 | 0.701173 | 0.663433 | 0.738914

FK-866 | repeat_03 | 2 | 0 | 0.909858 | 0.905649 | 0.914066

Data of all the measures (CSV)

Neighbour correlation at 16 px

Neighbour correlation at 16 px (correlation_16, -1 to 1): Pearson correlation of each pixel with the pixel 16 to the right and 16 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.49567 | 0.461094 | 0.530247

DMSO | repeat_02 | 2 | 0 | 0.462969 | 0.40861 | 0.517327

DMSO | repeat_03 | 2 | 0 | 0.515572 | 0.513724 | 0.517419

FK-866 | repeat_01 | 2 | 0 | 0.525546 | 0.514757 | 0.536335

FK-866 | repeat_02 | 2 | 0 | 0.452211 | 0.41891 | 0.485513

FK-866 | repeat_03 | 2 | 0 | 0.492568 | 0.473063 | 0.512074

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.276589 | 0.25729 | 0.295887

DMSO | repeat_02 | 2 | 0 | 0.255043 | 0.253138 | 0.256948

DMSO | repeat_03 | 2 | 0 | 0.30515 | 0.30308 | 0.307219

FK-866 | repeat_01 | 2 | 0 | 0.333602 | 0.282187 | 0.385016

FK-866 | repeat_02 | 2 | 0 | 0.326449 | 0.315125 | 0.337772

FK-866 | repeat_03 | 2 | 0 | 0.253991 | 0.205695 | 0.302288

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.28077 | 0.272607 | 0.288933

DMSO | repeat_02 | 2 | 0 | 0.335752 | 0.25812 | 0.413384

DMSO | repeat_03 | 2 | 0 | 0.345963 | 0.31467 | 0.377255

FK-866 | repeat_01 | 2 | 0 | 0.454583 | 0.429396 | 0.479769

FK-866 | repeat_02 | 2 | 0 | 0.293085 | 0.204126 | 0.382044

FK-866 | repeat_03 | 2 | 0 | 0.428372 | 0.405635 | 0.451108

Data of all the measures (CSV)

Local variance, median tile

Local variance, median tile (local_focus_median, 0 or more): Median over a grid of 8 x 8 tiles of each tile's variance over the squared mean.

Descriptive, best read on dense fields. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0824653 | 0.0768492 | 0.0880814

DMSO | repeat_02 | 2 | 0 | 0.0545486 | 0.0507185 | 0.0583787

DMSO | repeat_03 | 2 | 0 | 0.0720388 | 0.071472 | 0.0726056

FK-866 | repeat_01 | 2 | 0 | 0.191034 | 0.155873 | 0.226194

FK-866 | repeat_02 | 2 | 0 | 0.0986166 | 0.0962515 | 0.100982

FK-866 | repeat_03 | 2 | 0 | 0.288059 | 0.236949 | 0.339168

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 1.25413 | 1.188 | 1.32026

DMSO | repeat_02 | 2 | 0 | 1.18922 | 1.18681 | 1.19163

DMSO | repeat_03 | 2 | 0 | 1.2627 | 1.15061 | 1.3748

FK-866 | repeat_01 | 2 | 0 | 1.2669 | 0.356914 | 2.17689

FK-866 | repeat_02 | 2 | 0 | 1.65807 | 1.5979 | 1.71824

FK-866 | repeat_03 | 2 | 0 | 1.68407 | 1.37578 | 1.99237

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.131082 | 0.121151 | 0.141013

DMSO | repeat_02 | 2 | 0 | 0.116486 | 0.0770423 | 0.155929

DMSO | repeat_03 | 2 | 0 | 0.14955 | 0.132033 | 0.167068

FK-866 | repeat_01 | 2 | 0 | 0.084006 | 0.0724604 | 0.0955516

FK-866 | repeat_02 | 2 | 0 | 0.0989749 | 0.0856195 | 0.11233

FK-866 | repeat_03 | 2 | 0 | 0.249621 | 0.199075 | 0.300166

Data of all the measures (CSV)

Local variance, 10th percentile tile

Local variance, 10th percentile tile (local_focus_p10, 0 or more): 10th percentile over the 64 tiles of each tile's variance over the squared mean.

Sensitive to content coverage, especially in sparse fields: it falls with the share of empty tiles as well as with blur, so it is not a direct measure of blur. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.023368 | 0.0207496 | 0.0259863

DMSO | repeat_02 | 2 | 0 | 0.0199998 | 0.0172827 | 0.0227168

DMSO | repeat_03 | 2 | 0 | 0.024425 | 0.0230111 | 0.0258389

FK-866 | repeat_01 | 2 | 0 | 0.0311329 | 0.014519 | 0.0477468

FK-866 | repeat_02 | 2 | 0 | 0.0395792 | 0.0343451 | 0.0448134

FK-866 | repeat_03 | 2 | 0 | 0.0278154 | 0.00912833 | 0.0465025

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0170933 | 0.0013141 | 0.0328726

DMSO | repeat_02 | 2 | 0 | 0.171578 | 0.131453 | 0.211703

DMSO | repeat_03 | 2 | 0 | 0.101648 | 0.0268385 | 0.176458

FK-866 | repeat_01 | 2 | 0 | 0.000449004 | 0.000200981 | 0.000697027

FK-866 | repeat_02 | 2 | 0 | 0.000743425 | 0.000471245 | 0.00101561

FK-866 | repeat_03 | 2 | 0 | 0.000341078 | 0.000204418 | 0.000477737

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.0373307 | 0.0235378 | 0.0511236

DMSO | repeat_02 | 2 | 0 | 0.0372633 | 0.030022 | 0.0445047

DMSO | repeat_03 | 2 | 0 | 0.0547926 | 0.0507773 | 0.0588078

FK-866 | repeat_01 | 2 | 0 | 0.00534751 | 0.0017429 | 0.00895213

FK-866 | repeat_02 | 2 | 0 | 0.0219665 | 0.0142008 | 0.0297322

FK-866 | repeat_03 | 2 | 0 | 0.00609937 | 0.00447114 | 0.0077276

Data of all the measures (CSV)

Unevenness of tile means

Unevenness of tile means (tile_mean_cv, 0 or more): Standard deviation of the 64 tile means over their mean.

Uneven content or illumination, not illumination alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.307049 | 0.288215 | 0.325883

DMSO | repeat_02 | 2 | 0 | 0.230851 | 0.205708 | 0.255994

DMSO | repeat_03 | 2 | 0 | 0.281967 | 0.279963 | 0.28397

FK-866 | repeat_01 | 2 | 0 | 0.443915 | 0.3684 | 0.51943

FK-866 | repeat_02 | 2 | 0 | 0.280199 | 0.226657 | 0.333741

FK-866 | repeat_03 | 2 | 0 | 0.561532 | 0.467566 | 0.655498

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.530763 | 0.487135 | 0.574392

DMSO | repeat_02 | 2 | 0 | 0.464496 | 0.45052 | 0.478472

DMSO | repeat_03 | 2 | 0 | 0.548597 | 0.536079 | 0.561116

FK-866 | repeat_01 | 2 | 0 | 0.837527 | 0.72661 | 0.948443

FK-866 | repeat_02 | 2 | 0 | 0.623957 | 0.578819 | 0.669095

FK-866 | repeat_03 | 2 | 0 | 0.748391 | 0.734511 | 0.76227

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.233538 | 0.217083 | 0.249993

DMSO | repeat_02 | 2 | 0 | 0.214936 | 0.193497 | 0.236374

DMSO | repeat_03 | 2 | 0 | 0.291965 | 0.285033 | 0.298897

FK-866 | repeat_01 | 2 | 0 | 0.26967 | 0.244431 | 0.29491

FK-866 | repeat_02 | 2 | 0 | 0.258025 | 0.248825 | 0.267225

FK-866 | repeat_03 | 2 | 0 | 0.451455 | 0.375414 | 0.527496

Data of all the measures (CSV)

## Is the signal too bright or cut off? ⚠️ Please check

- Saturated signal in 1 image (32 pixels).

- The most saturated: 9.3 % of the signal of an image (field_07.tif, Mito: 32 pixels). Those spots are brighter than measured. An image is named from 5 % of its signal or 1 % of all its pixels, so a few pixels are enough where the signal is small.

- Not assessed: whether the signal is too weak.

Mito50 µm

Look at this one first field_07.tif · saturated, in red: 9.3 % of the signal · grey range 1,262 to 8,815

Mito50 µm

A typical one of the same repeat field_05.tif · FK-866, repeat_02 · grey range 1,262 to 8,815

**Legend: Images with a signal that is cut off**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pixels that are cut off are red. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images with a signal that is cut off. The Mito channel is displayed. Images are displayed in this order: FK-866, repeat_02, field_07.tif, saturated, in red: 9.3 % of the signal; FK-866, repeat_02, FK-866/repeat_02/D19/field_05.tif, for comparison. Pixels at the highest value (65,535) are shown in red. The intensity display range is 1,262 to 8,815 for all images. Scale bar: 50 µm.

### What to do

- In these images the true brightness of this channel is higher than measured, so comparisons of brightness are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

At the microscope: lower the exposure, the laser power or the detector gain until the cells are below the highest value. Single bright specks at it do not matter.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

### Saturated signal in 1 image (32 pixels)

Many of the brightest pixels are at the highest value the files can hold, so their true brightness is lost. The signal is what is brighter than the image's own threshold; the empty background is left out.

- FK-866/repeat_02/H04/field_07.tif, Mito: 9.3 % of the signal, 0.021 % of the whole image

- Pixels at 0: none found.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

FK-866/repeat_02/H04/field_07.tif | Mito | 0.021 % | 9.3 % | 0.22 %

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger: the share of the signal, the pixels above the image's own threshold (Otsu). It is not judged where less than 0.1 % of the image is signal. The other 35 of 36 image channels have none. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

channel | highest value | image | pixels at it

AGP | 62,433 | FK-866/repeat_03/H04/field_03.tif | 1

DNA | 65,517 | FK-866/repeat_03/H04/field_03.tif | 1

Mito | 65,535 | FK-866/repeat_02/H04/field_07.tif | 32

## Which images are unlike the others? ➖ Not checked

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

AGP

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: AGP: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

AGP: brightest pixels of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the 99.8th percentile of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 fields of view per repeat, three biological repeats).

DNA

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: DNA: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

DNA: brightest pixels of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the 99.8th percentile of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 fields of view per repeat, three biological repeats).

Mito

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: Mito: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

Mito: median intensity of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 fields of view per repeat, three biological repeats).

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

**Dig into the numbers: other measures of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Otsu threshold

Otsu threshold (otsu_threshold, in the image's intensity units): The two-class Otsu threshold of the plane's histogram.

Two-class Otsu always splits, also a histogram with one mode.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 6816.5 | 6257 | 7376

DMSO | repeat_02 | 2 | 0 | 7855 | 7145 | 8565

DMSO | repeat_03 | 2 | 0 | 5251.5 | 4941 | 5562

FK-866 | repeat_01 | 2 | 0 | 4393 | 4264 | 4522

FK-866 | repeat_02 | 2 | 0 | 5096.5 | 4988 | 5205

FK-866 | repeat_03 | 2 | 0 | 8718.5 | 4786 | 12651

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 6708 | 6270 | 7146

DMSO | repeat_02 | 2 | 0 | 7140.5 | 6883 | 7398

DMSO | repeat_03 | 2 | 0 | 6825 | 6561 | 7089

FK-866 | repeat_01 | 2 | 0 | 7713.5 | 6096 | 9331

FK-866 | repeat_02 | 2 | 0 | 7283 | 6707 | 7859

FK-866 | repeat_03 | 2 | 0 | 10074 | 7118 | 13030

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 2096.5 | 1785 | 2408

DMSO | repeat_02 | 2 | 0 | 3508 | 3257 | 3759

DMSO | repeat_03 | 2 | 0 | 4539.5 | 4332 | 4747

FK-866 | repeat_01 | 2 | 0 | 1476 | 1254 | 1698

FK-866 | repeat_02 | 2 | 0 | 12405 | 3380 | 21430

FK-866 | repeat_03 | 2 | 0 | 7276 | 4715 | 9837

Data of all the measures (CSV)

Otsu separation

Otsu separation (otsu_separation, 0 to 1): Between-class variance at the Otsu threshold over the total variance.

How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.507704 | 0.485945 | 0.529463

DMSO | repeat_02 | 2 | 0 | 0.516033 | 0.511558 | 0.520509

DMSO | repeat_03 | 2 | 0 | 0.530621 | 0.526461 | 0.53478

FK-866 | repeat_01 | 2 | 0 | 0.565312 | 0.560298 | 0.570327

FK-866 | repeat_02 | 2 | 0 | 0.543856 | 0.529915 | 0.557797

FK-866 | repeat_03 | 2 | 0 | 0.620396 | 0.573927 | 0.666865

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.827625 | 0.799757 | 0.855493

DMSO | repeat_02 | 2 | 0 | 0.827324 | 0.811806 | 0.842841

DMSO | repeat_03 | 2 | 0 | 0.841861 | 0.840992 | 0.84273

FK-866 | repeat_01 | 2 | 0 | 0.836438 | 0.794108 | 0.878768

FK-866 | repeat_02 | 2 | 0 | 0.860158 | 0.843221 | 0.877095

FK-866 | repeat_03 | 2 | 0 | 0.803596 | 0.777033 | 0.830159

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.552221 | 0.506808 | 0.597634

DMSO | repeat_02 | 2 | 0 | 0.624177 | 0.606516 | 0.641838

DMSO | repeat_03 | 2 | 0 | 0.558961 | 0.534924 | 0.582999

FK-866 | repeat_01 | 2 | 0 | 0.64653 | 0.615814 | 0.677246

FK-866 | repeat_02 | 2 | 0 | 0.52063 | 0.516509 | 0.524751

FK-866 | repeat_03 | 2 | 0 | 0.671071 | 0.642689 | 0.699454

Data of all the measures (CSV)

Share above the Otsu threshold

Share above the Otsu threshold (foreground_fraction, 0 to 1): Share of the finite pixels above the Otsu threshold.

Not the area the objects cover: on unimodal noise it is about 0.5.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.207124 | 0.186875 | 0.227373

DMSO | repeat_02 | 2 | 0 | 0.167342 | 0.0872748 | 0.24741

DMSO | repeat_03 | 2 | 0 | 0.332352 | 0.302127 | 0.362577

FK-866 | repeat_01 | 2 | 0 | 0.349077 | 0.25477 | 0.443383

FK-866 | repeat_02 | 2 | 0 | 0.529747 | 0.509013 | 0.55048

FK-866 | repeat_03 | 2 | 0 | 0.149895 | 0.103082 | 0.196708

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.217325 | 0.209997 | 0.224652

DMSO | repeat_02 | 2 | 0 | 0.21287 | 0.19598 | 0.229761

DMSO | repeat_03 | 2 | 0 | 0.161544 | 0.148278 | 0.17481

FK-866 | repeat_01 | 2 | 0 | 0.0840665 | 0.0666584 | 0.101475

FK-866 | repeat_02 | 2 | 0 | 0.149254 | 0.14494 | 0.153569

FK-866 | repeat_03 | 2 | 0 | 0.0831587 | 0.0831555 | 0.083162

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.106326 | 0.088687 | 0.123965

DMSO | repeat_02 | 2 | 0 | 0.173342 | 0.148278 | 0.198407

DMSO | repeat_03 | 2 | 0 | 0.170401 | 0.154278 | 0.186524

FK-866 | repeat_01 | 2 | 0 | 0.17905 | 0.137202 | 0.220898

FK-866 | repeat_02 | 2 | 0 | 0.113843 | 0.00224516 | 0.22544

FK-866 | repeat_03 | 2 | 0 | 0.131094 | 0.120002 | 0.142187

Data of all the measures (CSV)

Entropy

Entropy (entropy, 0 to 6 bits): Shannon entropy of the histogram regrouped into 64 bins over the plane's own range.

Relative to the plane's own minimum and maximum, so one bright pixel changes it.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, AGP. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 4.14698 | 4.14567 | 4.14829

DMSO | repeat_02 | 2 | 0 | 3.88729 | 3.74813 | 4.02646

DMSO | repeat_03 | 2 | 0 | 4.11606 | 3.97737 | 4.25476

FK-866 | repeat_01 | 2 | 0 | 3.34881 | 2.8315 | 3.86613

FK-866 | repeat_02 | 2 | 0 | 3.83697 | 3.73755 | 3.9364

FK-866 | repeat_03 | 2 | 0 | 3.77463 | 3.61212 | 3.93713

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 3.09132 | 2.96879 | 3.21384

DMSO | repeat_02 | 2 | 0 | 3.25651 | 3.17398 | 3.33904

DMSO | repeat_03 | 2 | 0 | 3.15605 | 3.05903 | 3.25307

FK-866 | repeat_01 | 2 | 0 | 1.49591 | 1.01705 | 1.97476

FK-866 | repeat_02 | 2 | 0 | 2.13564 | 1.85035 | 2.42094

FK-866 | repeat_03 | 2 | 0 | 2.04664 | 1.75284 | 2.34045

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, Mito**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, Mito. Each dot represents one field of view. Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 3.04555 | 2.32548 | 3.76562

DMSO | repeat_02 | 2 | 0 | 4.21704 | 4.15493 | 4.27916

DMSO | repeat_03 | 2 | 0 | 3.22294 | 2.64187 | 3.80401

FK-866 | repeat_01 | 2 | 0 | 3.22855 | 2.23544 | 4.22167

FK-866 | repeat_02 | 2 | 0 | 2.27007 | 2.17982 | 2.36032

FK-866 | repeat_03 | 2 | 0 | 3.37965 | 3.18841 | 3.5709

Data of all the measures (CSV)

## Is any image there twice? ✅ Nothing found

- Looked for and not found: the same file twice, the same pixels twice, and the same field twice (12 of 12 images).

This assumes: the bright spots of two different fields never lie in the same pattern.

**Details**

How the same field is looked for: images of one pixel size are compared by their bright spots, also moved, turned, or with only a part of the field in common. The share given for a pair is that of the larger image. Not found: a field imaged again mirrored or at another magnification, with its channels saved in another order, or with the channel that was compared exchanged for another; and most fields with less than about a third in common. A pair can also be missed when the image has few cells or spots. Images that were not compared with all the others are counted, with the reason. A repetitive staining or pattern (such as micropatterns) can make different fields look alike and trigger this flag, or hide a real pair: look at the two pictures.

## Do the masks belong to these images? Nothing found

- Looked for and not found: a mask file that does not fit its image, and outlines that follow no channel (24 of 24 mask files).

- Drawn here: Cells on AGP. The description does not say from which channel this mask was made, so the channel in which they stand out most is shown.

- Not assessed: whether the outlines are right: look at them yourself.

AGP20 µm

DMSO field_01.tif · Cells on AGP · grey range 1,676 to 20,497

AGP20 µm

FK-866 field_04.tif · Cells on AGP · grey range 1,185 to 11,334

**Legend: Segmentation of Cells in one image of each condition**

How to read this

Look for Cells, Nuclei that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Segmentation of Cells in one image of each condition. The AGP channel is displayed. Images are displayed in this order: DMSO, FK-866. The yellow lines highlight the outlines of Cells. The intensity display range was adjusted for each image (1,676 to 20,497; 1,185 to 11,334). Scale bar: 20 µm.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

Cells

Shown on AGP; yellow lines. Inside and outside the outlines differ little in every channel (they cover 79% of the image), so only your eyes can tell whether they fit. Look in the other channels too.

AGP20 µm

DMSO field_06.tif · Cells on AGP · the image these outlines follow least · grey range 1,360 to 13,565

AGP20 µm

DMSO field_05.tif · Cells on AGP · grey range 2,413 to 18,589

AGP20 µm

FK-866 field_05.tif · Cells on AGP · grey range 1,334 to 15,220

Nuclei

Shown on DNA, where inside and outside the outlines differ most; light blue lines.

DNA20 µm

FK-866 field_03.tif · Nuclei on DNA · the image these outlines follow least · grey range 866 to 44,914

DNA20 µm

DMSO field_05.tif · Nuclei on DNA · grey range 883 to 20,913

DNA20 µm

FK-866 field_05.tif · Nuclei on DNA · grey range 788 to 24,799

Objects are shown on the middle of the image, or around the nearest one where the middle holds no whole one; regions on the whole image. Each picture has its own display range.

**Dig into the numbers: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Cells | DNA | 79 | 3,579 | 1,838 | 12

Cells | AGP | 79 | 5,505 | 3,508 | 12

Cells | Mito | 76 | 2,887 | 2,143 | 12

Nuclei | DNA | 99 | 12,074 | 1,501 | 12

Nuclei | Mito | 78 | 3,412 | 2,614 | 12

Nuclei | AGP | 77 | 6,874 | 4,746 | 12

Medians over 12 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

mask | source type | representation | images with a file

Cells | Cells | instances | 12 of 12

Nuclei | Nuclei | instances | 12 of 12

**Show the table: 24 rows, with mask, file, image, state, why**

mask | file | image | state | why

Cells | Cells/DMSO/repeat_01/E08/field_01.tif | DMSO/repeat_01/E08/field_01.tif | checked | none

Cells | Cells/DMSO/repeat_01/I15/field_03.tif | DMSO/repeat_01/I15/field_03.tif | checked | none

Cells | Cells/DMSO/repeat_02/E08/field_05.tif | DMSO/repeat_02/E08/field_05.tif | checked | none

Cells | Cells/DMSO/repeat_02/I15/field_06.tif | DMSO/repeat_02/I15/field_06.tif | checked | none

Cells | Cells/DMSO/repeat_03/E08/field_08.tif | DMSO/repeat_03/E08/field_08.tif | checked | none

Cells | Cells/DMSO/repeat_03/I15/field_06.tif | DMSO/repeat_03/I15/field_06.tif | checked | none

Cells | Cells/FK-866/repeat_01/D19/field_04.tif | FK-866/repeat_01/D19/field_04.tif | checked | none

Cells | Cells/FK-866/repeat_01/H04/field_03.tif | FK-866/repeat_01/H04/field_03.tif | checked | none

Cells | Cells/FK-866/repeat_02/D19/field_05.tif | FK-866/repeat_02/D19/field_05.tif | checked | none

Cells | Cells/FK-866/repeat_02/H04/field_07.tif | FK-866/repeat_02/H04/field_07.tif | checked | none

Cells | Cells/FK-866/repeat_03/D19/field_01.tif | FK-866/repeat_03/D19/field_01.tif | checked | none

Cells | Cells/FK-866/repeat_03/H04/field_03.tif | FK-866/repeat_03/H04/field_03.tif | checked | none

Nuclei | Nuclei/DMSO/repeat_01/E08/field_01.tif | DMSO/repeat_01/E08/field_01.tif | checked | none

Nuclei | Nuclei/DMSO/repeat_01/I15/field_03.tif | DMSO/repeat_01/I15/field_03.tif | checked | none

Nuclei | Nuclei/DMSO/repeat_02/E08/field_05.tif | DMSO/repeat_02/E08/field_05.tif | checked | none

Nuclei | Nuclei/DMSO/repeat_02/I15/field_06.tif | DMSO/repeat_02/I15/field_06.tif | checked | none

Nuclei | Nuclei/DMSO/repeat_03/E08/field_08.tif | DMSO/repeat_03/E08/field_08.tif | checked | none

Nuclei | Nuclei/DMSO/repeat_03/I15/field_06.tif | DMSO/repeat_03/I15/field_06.tif | checked | none

Nuclei | Nuclei/FK-866/repeat_01/D19/field_04.tif | FK-866/repeat_01/D19/field_04.tif | checked | none

Nuclei | Nuclei/FK-866/repeat_01/H04/field_03.tif | FK-866/repeat_01/H04/field_03.tif | checked | none

Nuclei | Nuclei/FK-866/repeat_02/D19/field_05.tif | FK-866/repeat_02/D19/field_05.tif | checked | none

Nuclei | Nuclei/FK-866/repeat_02/H04/field_07.tif | FK-866/repeat_02/H04/field_07.tif | checked | none

Nuclei | Nuclei/FK-866/repeat_03/D19/field_01.tif | FK-866/repeat_03/D19/field_01.tif | checked | none

Nuclei | Nuclei/FK-866/repeat_03/H04/field_03.tif | FK-866/repeat_03/H04/field_03.tif | checked | none

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Are my objects outlined and whole? ➖ Partly checked

- Looked for and not found: an image without outlines, a condition with missing outlines, and objects without a partner (12 of 12 images).

- Outlines of Cells per image, median (lowest to highest): DMSO 50 (43 to 54); FK-866 21 (19 to 39); the border cuts 32 % of them.

- Not assessed: missing outlines in Cells in DMSO (fewer than 5 images can be used there); an unusual number of outlines (too few images in each biological repeat to compare one with the others); merged, split and missing objects.

Cells

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one field of view (number of outlines of Cells). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

Nuclei

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Nuclei in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Nuclei in each image. Each dot represents one field of view (number of outlines of Nuclei). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

This assumes: each outline is one object, and every object has one.

**Details**

condition | Cells per image | Nuclei per image

DMSO | 50 (43 to 54) | about 42 (40 to 48)

FK-866 | 21 (19 to 39) | 19 (18 to 32)

Per image: the median; in brackets, the lowest and the highest.

**How the outlines are counted**

- Cells: median number of whole outlines per image: DMSO about 33, FK-866 15 (single images: 13 to 36); the border cuts 32 % of them (median of the images)

- Nuclei: median number of whole outlines per image: DMSO 36, FK-866 17 (single images: 16 to 39); the border cuts 16 % of them (median of the images)

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

- Cells: the image border cuts 153 of 451 outlines (34 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 63 of 393 outlines (16 %).

- Cells with no Nuclei inside: 58 of 451 (13 %).

Missing outlines were not looked for in Cells in DMSO (1 of 6 images): fewer than 5 images can be used there. An image can be used when it has one slice and one time point, a clear stain, and outlines that follow the stain.

**Suggested relationships**

Computed by the mask step from the mask files the run recorded: the same paths, types, images and axes, with the fingerprints bound when their headers were read. Written to mask_relationships.json, SHA-256 CHECKSUM.

Objects without a partner

- Cells with no Nuclei inside: 58 of 451 (13 %)

Some can be real; many can mean that one of the two segmentations missed objects or found false ones. Open a few images with their masks.

Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 12 | 451 | 1

Nuclei | instances | one object per label | 12 | 393 | 1

Relationships found

Mask | Relationship (suggested) | Other mask | Objects inside | Other mask's objects with 0/1/2/3+ | Outside the other mask | Less than half inside any one of its objects | Equally in two or more of its objects (no parent)

Nuclei | inside | Cells | 393 of 393 | 58/393/0/0 | 0 | 0 | 0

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
