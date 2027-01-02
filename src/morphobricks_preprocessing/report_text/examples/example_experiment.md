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

DNA field_05.tif · intensity display range 659 to 20,741

AGP50 µm

AGP field_05.tif · intensity display range 1,843 to 17,912

Mito50 µm

Mito field_05.tif · intensity display range 1,270 to 8,398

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

- repeat_01 has a lower intensity than the other repeats in Mito, in every condition (4 of 12 images)

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866) (repeat_02, repeat_03; 4 of 12 images)

- Saturated signal in 1 image (32 pixels) (FK-866; repeat_02; Mito; 1 of 12 images)

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 1 of 12 images is named by a check of single images or masks.

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size; a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; the same file twice, the same pixels twice, and the same field twice; a mask file that does not fit its image, and outlines that follow no channel; many objects without a partner, and masks that each lie inside one another

- Not assessed:

- Are the channels tagged correctly? a channel unlike itself without looking like another (few images to compare with, or a condition in one repeat only).

- Are the repeats of each condition alike? the focus of the repeats (too few images in each repeat to judge the focus of a whole repeat).

- Is the light even across the image? this question (fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light).

- Is every image in focus? Which images are unlike the others? this question (too few images in each biological repeat to compare one with the others).

- Does every object have an outline? missing outlines in Cells in DMSO (fewer than 5 images can be used there); an unusual number of outlines (too few images in each biological repeat to compare one with the others).

**Details**

what was found | section | images | can look like a difference between conditions

1 | repeat_01 has a lower intensity than the other repeats in Mito, in every condition | Are the repeats of each condition alike? | 4 | yes

2 | Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866) | Are the repeats of each condition alike? | 4 | yes

3 | Saturated signal in 1 image (32 pixels) | Is the signal too bright or cut off? | 1 | yes

4 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

The findings marked “note” are facts to know, not faults.

## Were all my images read, with the right size? ✅ Nothing found

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size (12 of 12 images).

- Every image has 392 × 392 pixels (height × width). One pixel is 0.598 µm, so each shows 234 × 234 µm.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

height × width (pixels) | pixel size X | from | pixel size Y | from | images

392 × 392 | 0.598 µm | header | 0.598 µm | header | 12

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

DNA field_01.tif · intensity display range 379 to 21,198

AGP50 µm

AGP field_01.tif · intensity display range 700 to 14,764

Mito50 µm

Mito field_01.tif · intensity display range 1,132 to 13,452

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

repeat_01 field_04.tif · intensity display range 656 to 13,452

Mito50 µm

repeat_02 field_05.tif · intensity display range 656 to 13,452

Mito50 µm

repeat_03 field_01.tif · intensity display range 656 to 13,452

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

- Not assessed (repeats repeat_01, repeat_02, repeat_03; DNA, AGP, Mito): fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light.

## Is every image in focus? ➖ Not checked

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

**Dig into the numbers: sharpness of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

**Show the table: 27 rows, with measure, channel, planes, lowest, median, highest**

measure | channel | planes | lowest | median | highest

Normalised variance | AGP | 12 | 0.139193 | 0.221737 | 1.33394

Normalised variance | DNA | 12 | 1.56842 | 2.0369 | 4.98481

Normalised variance | Mito | 12 | 0.16574 | 0.306671 | 1.01573

Tenengrad (central differences) | AGP | 12 | 0.0076918 | 0.0133448 | 0.0398681

Tenengrad (central differences) | DNA | 12 | 0.0398691 | 0.0783039 | 0.188611

Tenengrad (central differences) | Mito | 12 | 0.0112169 | 0.0223941 | 0.0712554

Variance of the Laplacian | AGP | 12 | 0.00745348 | 0.0128329 | 0.0365935

Variance of the Laplacian | DNA | 12 | 0.00858621 | 0.0354007 | 0.11507

Variance of the Laplacian | Mito | 12 | 0.0098288 | 0.0250454 | 0.0752971

Neighbour correlation at 1 px | AGP | 12 | 0.975055 | 0.981917 | 0.991547

Neighbour correlation at 1 px | DNA | 12 | 0.988155 | 0.9901 | 0.993487

Neighbour correlation at 1 px | Mito | 12 | 0.956095 | 0.974243 | 0.992287

Neighbour correlation at 4 px | AGP | 12 | 0.79549 | 0.851144 | 0.912969

Neighbour correlation at 4 px | DNA | 12 | 0.871207 | 0.888325 | 0.909421

Neighbour correlation at 4 px | Mito | 12 | 0.663433 | 0.799614 | 0.914066

Neighbour correlation at 16 px | AGP | 12 | 0.40861 | 0.512899 | 0.536335

Neighbour correlation at 16 px | DNA | 12 | 0.205695 | 0.299087 | 0.385016

Neighbour correlation at 16 px | Mito | 12 | 0.204126 | 0.37965 | 0.479769

Local variance, median tile | AGP | 12 | 0.0507185 | 0.0921664 | 0.339168

Local variance, median tile | DNA | 12 | 0.356914 | 1.34753 | 2.17689

Local variance, median tile | Mito | 12 | 0.0724604 | 0.126592 | 0.300166

Local variance, 10th percentile tile | AGP | 12 | 0.00912833 | 0.024425 | 0.0477468

Local variance, 10th percentile tile | DNA | 12 | 0.000200981 | 0.00116485 | 0.211703

Local variance, 10th percentile tile | Mito | 12 | 0.0017429 | 0.026635 | 0.0588078

Unevenness of tile means | AGP | 12 | 0.205708 | 0.307049 | 0.655498

Unevenness of tile means | DNA | 12 | 0.45052 | 0.576606 | 0.948443

Unevenness of tile means | Mito | 12 | 0.193497 | 0.258609 | 0.527496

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

- Saturated signal in 1 image (32 pixels).

- The most saturated: 9.3 % of the signal of an image (field_07.tif, Mito: 32 pixels). Those spots are brighter than measured. An image is named from 5 % of its signal or 1 % of all its pixels, so a few pixels are enough where the signal is small.

- Not assessed: whether the signal is too weak.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Saturated part of the signal of each image**

How to read this

Each dot is one image, in its most saturated channel: the share of its signal (the pixels above the image's own threshold) that is at the highest value the files can hold. No statistical test was performed.

For a figure legend

Saturated part of the signal of each image. Each dot represents one field of view (pixels at the highest value as a share of the pixels above the Otsu threshold, in the channel with the largest share). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Red circles indicate fields of view named by this check. The dashed line indicates the limit of the check (limit: 5 %). The channel is written beside the values furthest beyond the limit.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Saturated pixels of each image**

How to read this

Each dot is one image, in its most saturated channel: the share of all its pixels, the background included, that is at the highest value the files can hold. No statistical test was performed.

For a figure legend

Saturated pixels of each image. Each dot represents one field of view (pixels at the highest value as a share of all pixels, in the channel with the largest share). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). The dashed line indicates the limit of the check (limit: 1 %).

Mito50 µm

Look at this one first field_07.tif · saturated, in blue: 9.3 % of the signal · intensity display range 1,262 to 8,815

Mito50 µm

A typical one of the same repeat field_05.tif · FK-866, repeat_02 · intensity display range 1,262 to 8,815

**Legend: Images with a signal that is cut off**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pixels that are cut off are blue. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images with a signal that is cut off. The Mito channel is displayed. Images are displayed in this order: FK-866, repeat_02, field_07.tif, saturated, in blue: 9.3 % of the signal; FK-866, repeat_02, FK-866/repeat_02/D19/field_05.tif, for comparison. Pixels at the highest value (65,535) are shown in blue. The intensity display range is 1,262 to 8,815 for all images. Scale bar: 50 µm.

### Intensity range used in each channel

As a share of 65,535, the highest value the files can hold. Usual image: the median of all images, each by its 99.8th percentile. Shown only: no limit, no warning.

channel | usual image | highest pixel | highest value | pixels at it | image

AGP | 28.2 % | 95.3 % | 62,433 | 1 | FK-866/repeat_03/H04/field_03.tif

DNA | 36.4 % | 100 % | 65,517 | 1 | FK-866/repeat_03/H04/field_03.tif

Mito | 16 % | 100 % | 65,535 | 32 | FK-866/repeat_02/H04/field_07.tif

### What to do

- In these images the true intensity of this channel is higher than measured, so comparisons of intensity are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

At the microscope: lower the exposure, the laser power or the detector gain until the cells are below the highest value. Single bright specks at it do not matter.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

### Saturated signal in 1 image (32 pixels)

Many of the brightest pixels are at the highest value the files can hold, so their true intensity is lost. The signal is what is brighter than the image's own threshold; the empty background is left out.

- FK-866/repeat_02/H04/field_07.tif, Mito: 9.3 % of the signal, 0.021 % of the whole image

- Pixels at 0: none found.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

FK-866/repeat_02/H04/field_07.tif | Mito | 0.021 % | 9.3 % | 0.22 %

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger: the share of the signal, the pixels above the image's own threshold (Otsu). It is not judged where less than 0.1 % of the image is signal. The other 35 of 36 image channels have none. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

## Which images are unlike the others? ➖ Not checked

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

**Dig into the numbers: other measures of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

measure | channel | planes | lowest | median | highest

Otsu threshold | AGP | 12 | 4264 | 5383.5 | 12651

Otsu threshold | DNA | 12 | 6096 | 7103.5 | 13030

Otsu threshold | Mito | 12 | 1254 | 3569.5 | 21430

Otsu separation | AGP | 12 | 0.485945 | 0.532348 | 0.666865

Otsu separation | DNA | 12 | 0.777033 | 0.841861 | 0.878768

Otsu separation | Mito | 12 | 0.506808 | 0.602075 | 0.699454

Share above the Otsu threshold | AGP | 12 | 0.0872748 | 0.25109 | 0.55048

Share above the Otsu threshold | DNA | 12 | 0.0666584 | 0.150923 | 0.229761

Share above the Otsu threshold | Mito | 12 | 0.00224516 | 0.145232 | 0.22544

Entropy | AGP | 12 | 2.8315 | 3.93676 | 4.25476

Entropy | DNA | 12 | 1.01705 | 2.69486 | 3.33904

Entropy | Mito | 12 | 2.17982 | 3.37965 | 4.27916

**What each measure is**

measure | column of image_qc.csv | what it is | range | what else changes it

Otsu threshold | otsu_threshold | The two-class Otsu threshold of the plane's histogram. | in the image's intensity units | Two-class Otsu always splits, also a histogram with one mode.

Otsu separation | otsu_separation | Between-class variance at the Otsu threshold over the total variance. | 0 to 1 | How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Share above the Otsu threshold | foreground_fraction | Share of the finite pixels above the Otsu threshold. | 0 to 1 | Not the area the objects cover: on unimodal noise it is about 0.5.

Entropy | entropy | Shannon entropy of the histogram regrouped into 64 bins over the plane's own range. | 0 to 6 bits | Relative to the plane's own minimum and maximum, so one bright pixel changes it.

## Is any image there twice? ✅ Nothing found

- Looked for and not found: the same file twice, the same pixels twice, and the same field twice (12 of 12 images).

- 66 pairs of images compared.

AGP50 µm

DMSO, repeat_02, I15 field_06.tif · 4 of 15 bright spots meet; named from 12 · intensity display range 700 to 17,950

AGP50 µm

FK-866, repeat_03, D19 field_01.tif · intensity display range 700 to 17,950

**Legend: The most alike pair found, not named, compared in AGP**

How to read this

The pair of different files found with most bright spots at the same place after a turn and a move, as a share of the number a pair is named from. Only the most promising pairs are compared in this way. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The most alike pair found, not named, compared in AGP. The AGP channel is displayed. Images are displayed in this order: DMSO, repeat_02, I15, DMSO/repeat_02/I15/field_06.tif; FK-866, repeat_03, D19, FK-866/repeat_03/D19/field_01.tif. The intensity display range is 700 to 17,950 for all images. Scale bar: 50 µm.

This assumes: the bright spots of two different fields never lie in the same pattern.

**Details**

The most alike pair found, not named, compared in AGP: DMSO/repeat_02/I15/field_06.tif, FK-866/repeat_03/D19/field_01.tif. 4 of 15 bright spots meet; named from 12.

How the same field is looked for: images of one pixel size are compared by their bright spots, also moved, turned, or with only a part of the field in common. The share given for a pair is that of the larger image. Not found: a field imaged again mirrored or at another magnification, with its channels saved in another order, or with the channel that was compared exchanged for another; and most fields with less than about a third in common. A pair can also be missed when the image has few cells or spots. Images that were not compared with all the others are counted, with the reason. A repetitive staining or pattern (such as micropatterns) can make different fields look alike and trigger this flag, or hide a real pair: look at the two pictures.

## Do the masks belong to these images? Nothing found

- Looked for and not found: a mask file that does not fit its image, and outlines that follow no channel (24 of 24 mask files).

- Each mask is drawn on the channel in which it stands out most: Cells on AGP, Nuclei on DNA. The description does not say from which channel they were made.

- Not assessed: whether the outlines are right: look at them yourself.

Cells

Shown on AGP; magenta lines. Inside and outside the outlines differ little in every channel (they cover 79% of the image), so only your eyes can tell whether they fit. Look in the other channels too.

AGP20 µm

DMSO field_05.tif · Cells on AGP · intensity display range 2,413 to 18,589

AGP20 µm

FK-866 field_01.tif · Cells on AGP · intensity display range 786 to 14,892

**Legend: Segmentation of Cells in one image of each condition**

How to read this

Look for Cells that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Segmentation of Cells in one image of each condition. The AGP channel is displayed. Images are displayed in this order: DMSO, FK-866. The magenta lines highlight the outlines of Cells. The intensity display range was adjusted for each image (2,413 to 18,589; 786 to 14,892). Scale bar: 20 µm.

Nuclei

Shown on DNA, where inside and outside the outlines differ most; magenta lines.

DNA20 µm

DMSO field_05.tif · Nuclei on DNA · intensity display range 883 to 20,913

DNA20 µm

FK-866 field_01.tif · Nuclei on DNA · intensity display range 455 to 22,580

**Legend: Segmentation of Nuclei in one image of each condition**

How to read this

Look for Nuclei that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Segmentation of Nuclei in one image of each condition. The DNA channel is displayed. Images are displayed in this order: DMSO, FK-866. The magenta lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (883 to 20,913; 455 to 22,580). Scale bar: 20 µm.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

### The image these outlines follow least, and more images

AGP20 µm

DMSO field_06.tif · Cells on AGP · the image these outlines follow least · intensity display range 1,360 to 13,565

DNA20 µm

FK-866 field_03.tif · Nuclei on DNA · the image these outlines follow least · intensity display range 866 to 44,914

AGP20 µm

DMSO field_03.tif · Cells on AGP · intensity display range 1,269 to 16,706

DNA20 µm

DMSO field_03.tif · Nuclei on DNA · intensity display range 604 to 21,489

AGP20 µm

FK-866 field_04.tif · Cells on AGP · intensity display range 1,185 to 11,334

DNA20 µm

FK-866 field_04.tif · Nuclei on DNA · intensity display range 642 to 23,556

**Legend: The image these outlines follow least, and more images**

How to read this

The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

The image these outlines follow least, and more images. The AGP and DNA channels are displayed. Images are displayed in this order: DMSO (AGP, Cells), FK-866 (DNA, Nuclei), DMSO (AGP, Cells), DMSO (DNA, Nuclei), FK-866 (AGP, Cells), FK-866 (DNA, Nuclei). The magenta lines highlight the outlines of Cells. The magenta lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (1,360 to 13,565; 866 to 44,914; 1,269 to 16,706; 604 to 21,489; 1,185 to 11,334; 642 to 23,556). Scale bar: 20 µm.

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

### Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 12 | 451 | 1

Nuclei | instances | one object per label | 12 | 393 | 1

Every mask file and its state:

Every mask file (mask_representation.json)

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Does every object have an outline? ➖ Partly checked

- Looked for and not found: an image without outlines, and a condition with missing outlines (12 of 12 images).

- Not assessed: missing outlines in Cells in DMSO (fewer than 5 images can be used there); an unusual number of outlines (too few images in each biological repeat to compare one with the others); merged and split objects.

Cells

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Bright area divided by outlined area, Cells on DNA**

How to read this

Each dot is one image. About 1: the outlines cover the stain. Higher: the stain covers more of the image than the outlines do. The black line is the median of a condition. A condition is named when its black line is at the dashed line (1.5) or above. No statistical test was performed.

For a figure legend

Bright area divided by outlined area, Cells on DNA. Each dot represents one field of view (area of the DNA channel above its own threshold, divided by the area inside the outlines). Colours indicate the conditions (n = 1-2 fields of view per repeat, 1-3 biological repeats). Biological repeats are displayed next to each other. The black lines indicate the median of each condition. The dashed line indicates the limit of the check (limit: 1.5).

6 of the 12 images have no dot: they were not judged.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each dot is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one field of view (number of outlines of Cells). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

Nuclei

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Bright area divided by outlined area, Nuclei on DNA**

How to read this

Each dot is one image. About 1: the outlines cover the stain. Higher: the stain covers more of the image than the outlines do. The black line is the median of a condition. A condition is named when its black line is at the dashed line (1.5) or above. No statistical test was performed.

For a figure legend

Bright area divided by outlined area, Nuclei on DNA. Each dot represents one field of view (area of the DNA channel above its own threshold, divided by the area inside the outlines). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). The black lines indicate the median of each condition. The dashed line indicates the limit of the check (limit: 1.5).

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Nuclei in each image**

How to read this

Each dot is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Nuclei in each image. Each dot represents one field of view (number of outlines of Nuclei). Colours indicate the conditions (n = 2 fields of view per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

This assumes: each outline is one object, and a stain covers about as much beyond its outlines in every condition.

**Details**

- Outlines of Cells per image, median (lowest to highest): DMSO 50 (43 to 54); FK-866 21 (19 to 39); the border cuts 32 % of them.

- Outlines of Nuclei per image, median (lowest to highest): DMSO about 42 (40 to 48); FK-866 19 (18 to 32); the border cuts 16 % of them.

**Dig into the numbers: outlines in each condition**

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

Missing outlines were not looked for in Cells in DMSO (1 of 6 images): fewer than 5 images can be used there. An image can be used when it has one slice and one time point, a clear stain, and outlines that follow the stain.

## How do the masks fit together? ✅ Nothing found

- Looked for and not found: many objects without a partner, and masks that each lie inside one another (12 of 12 images).

- Not assessed: whether two overlapping objects belong together in the sample.

### Relationships

- Nuclei: inside Cells (393 of 393)

### Objects without a partner

- Cells with no Nuclei inside: 58 of 451 (13 %)

Some can be real; many can mean that one of the two segmentations missed objects or found false ones.

### Hierarchy

Cells Nuclei

Each mask is written under the one that its objects lie in.

This assumes: an object belongs to the one that holds most of its pixels.

**Details**

**Dig into the numbers: every pair of masks**

Mask | Relationship (suggested) | Other mask | Objects inside | Other mask's objects with 0/1/2/3+ | Outside the other mask | Less than half inside any one of its objects | Equally in two or more of its objects (no parent)

Nuclei | inside | Cells | 393 of 393 | 58/393/0/0 | 0 | 0 | 0

Thresholds: the defaults.

From mask_relationships.json, SHA-256 CHECKSUM.

## What was not checked?

- Not in this run: Z step and time step: no file of this run holds several slices or time points. Films: this run has none. Z-stacks: this run keeps none in 3-D. Tissue: this run has no colour images.

### No check looks for:

- debris

- seams and empty tiles of stitched images

- where on the plate the images were taken

- blur in only part of an image (a gap between the cells gives the same values)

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
