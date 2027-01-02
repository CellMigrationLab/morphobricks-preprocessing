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

- repeat_01 is dimmer than the other repeats in Mito, in every condition

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866)

- Saturated signal in 1 image (32 pixels)

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 1 of 12 images is named by a check of single images or masks. The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size; the same file twice, the same pixels twice, and the same field twice; a mask file that does not fit its image, and outlines that follow no channel

- Not checked, or only in part: Are the channels tagged correctly?; Is the light even across the image?; Is every image in focus?; Which images are unlike the others?; Are my objects outlined and whole?

**Details**

what was found | section | images | can look like a difference between conditions

1 | repeat_01 is dimmer than the other repeats in Mito, in every condition | Are my repeats and conditions imaged alike? | - | yes

2 | Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866) | Are my repeats and conditions imaged alike? | - | yes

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

- Looked for and not found: a channel unlike itself in other wells or dishes.

- AGP, Mito look different in some wells or dishes only because the whole repeat is brighter or dimmer. The section on repeats and conditions names every channel in which repeats differ.

- Not assessed: exchanged channels (too few images in each biological repeat to compare one with the others); one stain leaking into another channel.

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

This assumes: most wells or dishes are right. Two channels exchanged in the same way everywhere are not seen.

**Details**

condition | biological repeat | well or dish | DNA | AGP | Mito

DMSO | repeat_01 | E08 | as expected | as expected | as expected

DMSO | repeat_01 | I15 | as expected | as expected | as expected

DMSO | repeat_02 | E08 | as expected | as expected | as expected

DMSO | repeat_02 | I15 | as expected | as expected | as expected

DMSO | repeat_03 | E08 | as expected | as expected | as expected

DMSO | repeat_03 | I15 | as expected | as expected | as expected

FK-866 | repeat_01 | D19 | as expected | as expected | as expected

FK-866 | repeat_01 | H04 | as expected | as expected | differs, as its whole repeat does

FK-866 | repeat_02 | D19 | as expected | as expected | as expected

FK-866 | repeat_02 | H04 | as expected | as expected | as expected

FK-866 | repeat_03 | D19 | as expected | as expected | as expected

FK-866 | repeat_03 | H04 | as expected | differs, as its whole repeat does | as expected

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

### How far each channel is from the same one in the other wells or dishes

In usual differences between wells or dishes: about 1 is usual, and one above 3.5 can be named.

condition | biological repeat | well or dish | AGP | DNA | Mito

DMSO | repeat_01 | E08 | 1.1 | 0.32 | 1.9

DMSO | repeat_01 | I15 | 0.57 | 0.61 | 3.3

DMSO | repeat_02 | E08 | 0.84 | 0.21 | 0.14

DMSO | repeat_02 | I15 | 0.65 | 0.75 | 0.17

DMSO | repeat_03 | E08 | 0.82 | 0.22 | 2.3

DMSO | repeat_03 | I15 | 1.2 | 0.34 | 2.9

FK-866 | repeat_01 | D19 | 1.3 | 1.8 | 3

FK-866 | repeat_01 | H04 | 0.33 | 1.1 | 3.8

FK-866 | repeat_02 | D19 | 0.74 | 0.66 | 0.29

FK-866 | repeat_02 | H04 | 1.2 | 0.75 | 0.75

FK-866 | repeat_03 | D19 | 0.49 | 0.55 | 0.33

FK-866 | repeat_03 | H04 | 3.6 | 3 | 1.1

Limits: distance over 3.5 robust deviations and a difference of at least 0.6 log units, references of at least 3 other wells or dishes, robust spread at least 0.2 log units; an exchange when two channels of a well or dish look like each other (2 times nearer each other; pairs within 0.5 of each other in strength are not told apart), or one is at distance 1 or less from another channel and 3 times nearer it than its own.

## Are my repeats and conditions imaged alike? ⚠️ Please check

- repeat_01 is dimmer than the other repeats in Mito, in every condition.

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866).

- The largest difference between the repeats of a condition is 5.38-fold (Mito, FK-866).

- Not assessed: the focus of the repeats (too few images in each repeat to judge the focus of a whole repeat); the settings of the microscope, and whether a difference between conditions is real.

DNA ⚠

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Biological repeats compared with each other, DNA**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. Bold: named by a check. Only the brightness (two columns) and the focus have a limit; the other columns are shown to compare. A dash: no value to compare. Background: the darkest pixels. Unevenness: how much the brightness differs across the image. Amount of stain: the share of the image that is bright. Texture: how alike pixels 4 apart are. Folds in the text are the brightest repeat divided by the dimmest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Biological repeats compared with each other, DNA. Each square is one biological repeat. Numbers and shades of blue, mean of its images divided by the mean of the other repeats of the condition; strongest colour from 2.6-fold up or down. Bold, named by a check. n = 3 biological repeats per condition.

AGP ⚠

compared with the other repeats: alike 2.6× or more, up or down

Amount of stain: FK-866, repeat_03 (0.34×). Not judged: this column has no limit and is shown to compare.

**Legend: Biological repeats compared with each other, AGP**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. Bold: named by a check. Only the brightness (two columns) and the focus have a limit; the other columns are shown to compare. A dash: no value to compare. Background: the darkest pixels. Unevenness: how much the brightness differs across the image. Amount of stain: the share of the image that is bright. Texture: how alike pixels 4 apart are. Folds in the text are the brightest repeat divided by the dimmest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Biological repeats compared with each other, AGP. Each square is one biological repeat. Numbers and shades of blue, mean of its images divided by the mean of the other repeats of the condition; strongest colour from 2.6-fold up or down. Bold, named by a check. n = 3 biological repeats per condition.

Mito ⚠

compared with the other repeats: alike 2.6× or more, up or down

Focus: FK-866, repeat_03 (0.33×). Below 1× is less sharp: are the images blurred? Above 1× is sharper: other structures, or noise. Not judged: in this condition a repeat has too few images with a value (5 are needed in each).

**Legend: Biological repeats compared with each other, Mito**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. Bold: named by a check. Only the brightness (two columns) and the focus have a limit; the other columns are shown to compare. A dash: no value to compare. Background: the darkest pixels. Unevenness: how much the brightness differs across the image. Amount of stain: the share of the image that is bright. Texture: how alike pixels 4 apart are. Folds in the text are the brightest repeat divided by the dimmest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Biological repeats compared with each other, Mito. Each square is one biological repeat. Numbers and shades of blue, mean of its images divided by the mean of the other repeats of the condition; strongest colour from 2.6-fold up or down. Bold, named by a check. n = 3 biological repeats per condition.

### What to do

- repeat_01 is dimmer than the other repeats in Mito, in every condition. Look up how Mito was stained and imaged in repeat_01 and in the others: staining batch, exposure, laser or lamp power.

- Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866). See the map of the repeats: which channel, which condition? The repeats are named in the Details.

At the microscope: use the same exposure, light and gain for all repeats, and stain them alike.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal brightness does not prove it. Only then does a difference come from the staining or the biology.

**Details**

### repeat_01 is dimmer than the other repeats in Mito, in every condition

Mito: repeat_01 is 2.2 to 2.8 times dimmer than the middle of the other repeats (middle brightness), in each of the 2 conditions compared. Largest in FK-866: repeat_01 (908) against 2,504. 1 warning of the check of the channels is about this channel too. The numbers do not say why it differs. The camera's offset and the background are not taken off, so the true fold above the background is usually larger.

What to do next

- Compare the conditions within each repeat, so that this difference is not taken for one between conditions.

- If neither the staining nor the imaging differed, the samples may. Keep the images and note the difference.

repeat_01the other repeats, in their order

**Legend: Mito intensity in each biological repeat**

How to read this

Each point is one image: its middle brightness, by condition and biological repeat. Orange: repeat_01 (left to right: repeat_01, repeat_02, repeat_03). No statistical test was performed.

For a figure legend

Mito intensity in each biological repeat. Points show individual images (median of the pixel intensities); orange, repeat_01; grey, the other repeats (left to right: repeat_01, repeat_02, repeat_03) (n = 2 images per repeat, three biological repeats).

### FK-866 in each repeat

Mito50 µm

repeat_01 field_04.tif · intensity display range 656 to 13,452

Mito50 µm

repeat_02 field_05.tif · intensity display range 656 to 13,452

Mito50 µm

repeat_03 field_01.tif · intensity display range 656 to 13,452

**Legend: FK-866 in each repeat**

How to read this

For each repeat shown: the image nearest its middle value. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

FK-866 in each repeat. The Mito channel is displayed. Images are displayed in this order: repeat_01, repeat_02, repeat_03. The intensity display range is 656 to 13,452 for all images. Scale bar: 50 µm.

### Repeats also differ in AGP, DNA, up to 1.81-fold (FK-866)

3 differences of 1.5-fold or more between the repeats of the same condition. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. The middle brightness is that of whole images, so a repeat with more stained material per image is brighter even when all is stained the same.

What to do next

- Look at the images of those repeats: less in the image, a different focus or a different staining?

- If all images of a repeat are faulty, you can leave the repeat out. Repeats also differ when nothing is wrong.

- AGP, middle brightness: 1.75-fold in FK-866 (repeat_02 brighter)

- AGP, brightest pixels: 1.81-fold in FK-866 (repeat_03 brighter)

- DNA, brightest pixels: 1.54-fold in FK-866 (repeat_02 dimmest, repeat_03 brightest)

### How bright the images of each condition are

condition | AGP: middle brightness | AGP: brightest pixels | DNA: middle brightness | DNA: brightest pixels | Mito: middle brightness | Mito: brightest pixels

DMSO | 5,182 | 19,556 | 1,216 | 22,898 | 2,372 | 8,882

FK-866 | 3,542 | 18,366 | 976 | 26,061 | 2,318 | 13,753

The brightness is that of the middle image. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

Each repeat's value is the mean of its images' values, for the middle brightness and for the brightest pixels (for a stain that covers less than half of an image). Middle brightness: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

The focus of the repeats was not judged everywhere: too few images in each repeat to judge the focus of a whole repeat.

**Dig into the numbers: every value of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats**

How to read this

Each square is one condition and channel: the brightest repeat divided by the dimmest, in the middle brightness or the brightest pixels, whichever differs more. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. No statistical test was performed.

For a figure legend

Differences between the biological repeats. Each square is one condition and one channel. Numbers and shades of blue, highest mean of a repeat divided by the lowest; the mean of a repeat is that of its images (median of the pixel intensities or 99.8th percentile of the pixel intensities, whichever differs more). Bold, flagged from 1.5-fold; strongest colour from 2.6-fold. n = 3 biological repeats per condition.

**Every comparison**

condition | channel | measurement | fold | dimmest | brightest | flagged

FK-866 | Mito | brightest pixels | 5.38 | repeat_01 (4,618) | repeat_03 (24,856) | yes

FK-866 | Mito | middle brightness | 2.8 | repeat_01 (908) | repeat_02 (2,539) | yes

DMSO | Mito | middle brightness | 2.42 | repeat_01 (1,158) | repeat_03 (2,805) | yes

DMSO | Mito | brightest pixels | 2.33 | repeat_01 (6,708) | repeat_03 (15,635) | yes

FK-866 | AGP | brightest pixels | 1.81 | repeat_02 (17,028) | repeat_03 (30,894) | yes

FK-866 | AGP | middle brightness | 1.75 | repeat_03 (2,984) | repeat_02 (5,218) | yes

FK-866 | DNA | brightest pixels | 1.54 | repeat_02 (24,708) | repeat_03 (37,938) | yes

FK-866 | DNA | middle brightness | 1.37 | repeat_01 (807) | repeat_02 (1,104) | no

DMSO | AGP | brightest pixels | 1.29 | repeat_03 (16,524) | repeat_02 (21,398) | no

DMSO | AGP | middle brightness | 1.28 | repeat_03 (4,527) | repeat_02 (5,784) | no

DMSO | DNA | middle brightness | 1.2 | repeat_01 (1,092) | repeat_02 (1,308) | no

DMSO | DNA | brightest pixels | 1.1 | repeat_03 (22,134) | repeat_02 (24,354) | no

**Brightness of each image, by repeat**

AGP ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. ⚠: the repeat furthest from the others of its condition, or both ends when none stands apart, where their difference is named. No statistical test was performed.

For a figure legend

AGP: middle brightness of each image. Each dot represents one image (median of the pixel intensities). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). ⚠ indicates repeats that differ from the others of their condition.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: brightest pixels of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. ⚠: the repeat furthest from the others of its condition, or both ends when none stands apart, where their difference is named. No statistical test was performed.

For a figure legend

AGP: brightest pixels of each image. Each dot represents one image (99.8th percentile of the pixel intensities). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). ⚠ indicates repeats that differ from the others of their condition.

condition | biological repeat | image | middle brightness | brightest pixels | warnings

DMSO | repeat_01 | DMSO/repeat_01/E08/field_01.tif | 5610 | 23644 | none

DMSO | repeat_01 | DMSO/repeat_01/I15/field_03.tif | 4754 | 18475 | none

DMSO | repeat_02 | DMSO/repeat_02/E08/field_05.tif | 5718 | 22160 | none

DMSO | repeat_02 | DMSO/repeat_02/I15/field_06.tif | 5850 | 20637 | none

DMSO | repeat_03 | DMSO/repeat_03/E08/field_08.tif | 4646 | 17363 | none

DMSO | repeat_03 | DMSO/repeat_03/I15/field_06.tif | 4408 | 15686 | none

FK-866 | repeat_01 | FK-866/repeat_01/D19/field_04.tif | 2100 | 22761 | none

FK-866 | repeat_01 | FK-866/repeat_01/H04/field_03.tif | 3997 | 17330 | none

FK-866 | repeat_02 | FK-866/repeat_02/D19/field_05.tif | 5038 | 18468 | none

FK-866 | repeat_02 | FK-866/repeat_02/H04/field_07.tif | 5397 | 15589 | none

FK-866 | repeat_03 | FK-866/repeat_03/D19/field_01.tif | 2883 | 18265 | none

FK-866 | repeat_03 | FK-866/repeat_03/H04/field_03.tif | 3086 | 43524 | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | repeat_01 | 2 | 307328 | 1099 | 5122 | 20908

DMSO | repeat_02 | 2 | 307328 | 2593 | 5777 | 21131

DMSO | repeat_03 | 2 | 307328 | 1326 | 4525 | 16441

FK-866 | repeat_01 | 2 | 307328 | 1066 | 3269 | 19949

FK-866 | repeat_02 | 2 | 307328 | 1334 | 5247 | 16757

FK-866 | repeat_03 | 2 | 307328 | 765 | 2960 | 39405

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

AGP: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. Dashed lines, repeats that differ from the others of their condition. n = 3 biological repeats per condition.

DNA ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

DNA: middle brightness of each image. Each dot represents one image (median of the pixel intensities). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03).

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: brightest pixels of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. ⚠: the repeat furthest from the others of its condition, or both ends when none stands apart, where their difference is named. No statistical test was performed.

For a figure legend

DNA: brightest pixels of each image. Each dot represents one image (99.8th percentile of the pixel intensities). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). ⚠ indicates repeats that differ from the others of their condition.

condition | biological repeat | image | middle brightness | brightest pixels | warnings

DMSO | repeat_01 | DMSO/repeat_01/E08/field_01.tif | 1126 | 23304 | none

DMSO | repeat_01 | DMSO/repeat_01/I15/field_03.tif | 1059 | 24758 | none

DMSO | repeat_02 | DMSO/repeat_02/E08/field_05.tif | 1248 | 22492 | none

DMSO | repeat_02 | DMSO/repeat_02/I15/field_06.tif | 1369 | 26217 | none

DMSO | repeat_03 | DMSO/repeat_03/E08/field_08.tif | 1184 | 22435 | none

DMSO | repeat_03 | DMSO/repeat_03/I15/field_06.tif | 1270 | 21834 | none

FK-866 | repeat_01 | FK-866/repeat_01/D19/field_04.tif | 817 | 36663 | none

FK-866 | repeat_01 | FK-866/repeat_01/H04/field_03.tif | 797 | 19475 | none

FK-866 | repeat_02 | FK-866/repeat_02/D19/field_05.tif | 1108 | 27666 | none

FK-866 | repeat_02 | FK-866/repeat_02/H04/field_07.tif | 1100 | 21749 | none

FK-866 | repeat_03 | FK-866/repeat_03/D19/field_01.tif | 886 | 24456 | none

FK-866 | repeat_03 | FK-866/repeat_03/H04/field_03.tif | 1066 | 51420 | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | repeat_01 | 2 | 307328 | 524 | 1098 | 23855

DMSO | repeat_02 | 2 | 307328 | 668 | 1299 | 23910

DMSO | repeat_03 | 2 | 307328 | 831 | 1230 | 22184

FK-866 | repeat_01 | 2 | 307328 | 470 | 808 | 31478

FK-866 | repeat_02 | 2 | 307328 | 774 | 1104 | 24740

FK-866 | repeat_03 | 2 | 307328 | 426 | 991 | 46118

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

DNA: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. Dashed lines, repeats that differ from the others of their condition. n = 3 biological repeats per condition.

Mito ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. Red circles: images flagged in this channel, in this or another measure. ⚠: the repeat furthest from the others of its condition, or both ends when none stands apart, where their difference is named. No statistical test was performed.

For a figure legend

Mito: middle brightness of each image. Each dot represents one image (median of the pixel intensities). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Red circles indicate images named by any check of this channel. ⚠ indicates repeats that differ from the others of their condition.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: brightest pixels of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. Red circles: images flagged in this channel, in this or another measure. ⚠: the repeat furthest from the others of its condition, or both ends when none stands apart, where their difference is named. No statistical test was performed.

For a figure legend

Mito: brightest pixels of each image. Each dot represents one image (99.8th percentile of the pixel intensities). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: repeat_01, repeat_02, repeat_03). Red circles indicate images named by any check of this channel. ⚠ indicates repeats that differ from the others of their condition.

condition | biological repeat | image | middle brightness | brightest pixels | warnings

DMSO | repeat_01 | DMSO/repeat_01/E08/field_01.tif | 1234 | 8255 | none

DMSO | repeat_01 | DMSO/repeat_01/I15/field_03.tif | 1081 | 5160 | none

DMSO | repeat_02 | DMSO/repeat_02/E08/field_05.tif | 2357 | 9508 | none

DMSO | repeat_02 | DMSO/repeat_02/I15/field_06.tif | 2386 | 8250 | none

DMSO | repeat_03 | DMSO/repeat_03/E08/field_08.tif | 2716 | 14643 | none

DMSO | repeat_03 | DMSO/repeat_03/I15/field_06.tif | 2894 | 16627 | none

FK-866 | repeat_01 | FK-866/repeat_01/D19/field_04.tif | 936 | 6154 | none

FK-866 | repeat_01 | FK-866/repeat_01/H04/field_03.tif | 879 | 3082 | none

FK-866 | repeat_02 | FK-866/repeat_02/D19/field_05.tif | 2390 | 11479 | none

FK-866 | repeat_02 | FK-866/repeat_02/H04/field_07.tif | 2688 | 23006 | saturated_signal

FK-866 | repeat_03 | FK-866/repeat_03/D19/field_01.tif | 2245 | 16027 | none

FK-866 | repeat_03 | FK-866/repeat_03/H04/field_03.tif | 2691 | 33684 | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | repeat_01 | 2 | 307328 | 637 | 1163 | 6653

DMSO | repeat_02 | 2 | 307328 | 1187 | 2373 | 9040

DMSO | repeat_03 | 2 | 307328 | 1057 | 2804 | 15511

FK-866 | repeat_01 | 2 | 307328 | 582 | 918 | 4706

FK-866 | repeat_02 | 2 | 307328 | 1350 | 2541 | 15993

FK-866 | repeat_03 | 2 | 307328 | 1182 | 2500 | 30144

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. Dashed: repeats that differ from the others of their condition. No statistical test was performed.

For a figure legend

Mito: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. Dashed lines, repeats that differ from the others of their condition. n = 3 biological repeats per condition.

**Brightness of each repeat, by condition**

AGP ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another. No statistical test was performed.

For a figure legend

AGP: intensity of all pixels together. Each point is one biological repeat: median of the pixel intensities, its images taken together; coloured by condition. n = 3 biological repeats per condition.

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 4525 | 5777

FK-866 | 3 | 6 | 2960 | 5247

DNA ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another. No statistical test was performed.

For a figure legend

DNA: intensity of all pixels together. Each point is one biological repeat: median of the pixel intensities, its images taken together; coloured by condition. n = 3 biological repeats per condition.

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 1098 | 1299

FK-866 | 3 | 6 | 808 | 1104

Mito ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another. No statistical test was performed.

For a figure legend

Mito: intensity of all pixels together. Each point is one biological repeat: median of the pixel intensities, its images taken together; coloured by condition. n = 3 biological repeats per condition.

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

**Legend: The two most alike images, not named, compared in AGP**

How to read this

The pair of different files with most bright spots at the same place after a turn and a move, as a share of the number a pair is named from. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The two most alike images, not named, compared in AGP. The AGP channel is displayed. Images are displayed in this order: DMSO, repeat_02, I15, DMSO/repeat_02/I15/field_06.tif; FK-866, repeat_03, D19, FK-866/repeat_03/D19/field_01.tif. The intensity display range is 700 to 17,950 for all images. Scale bar: 50 µm.

This assumes: the bright spots of two different fields never lie in the same pattern.

**Details**

The two most alike images, not named, compared in AGP: DMSO/repeat_02/I15/field_06.tif, FK-866/repeat_03/D19/field_01.tif. 4 of 15 bright spots meet; named from 12.

How the same field is looked for: images of one pixel size are compared by their bright spots, also moved, turned, or with only a part of the field in common. The share given for a pair is that of the larger image. Not found: a field imaged again mirrored or at another magnification, with its channels saved in another order, or with the channel that was compared exchanged for another; and most fields with less than about a third in common. A pair can also be missed when the image has few cells or spots. Images that were not compared with all the others are counted, with the reason. A repetitive staining or pattern (such as micropatterns) can make different fields look alike and trigger this flag, or hide a real pair: look at the two pictures.

## Do the masks belong to these images? Nothing found

- Looked for and not found: a mask file that does not fit its image, and outlines that follow no channel (24 of 24 mask files).

- Drawn here: Cells on AGP. The description does not say from which channel this mask was made, so the channel in which they stand out most is shown.

- Not assessed: whether the outlines are right: look at them yourself.

AGP20 µm

DMSO field_01.tif · Cells on AGP · intensity display range 1,676 to 20,497

AGP20 µm

FK-866 field_04.tif · Cells on AGP · intensity display range 1,185 to 11,334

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

DMSO field_06.tif · Cells on AGP · the image these outlines follow least · intensity display range 1,360 to 13,565

AGP20 µm

DMSO field_05.tif · Cells on AGP · intensity display range 2,413 to 18,589

AGP20 µm

FK-866 field_05.tif · Cells on AGP · intensity display range 1,334 to 15,220

Nuclei

Shown on DNA, where inside and outside the outlines differ most; light blue lines.

DNA20 µm

FK-866 field_03.tif · Nuclei on DNA · the image these outlines follow least · intensity display range 866 to 44,914

DNA20 µm

DMSO field_05.tif · Nuclei on DNA · intensity display range 883 to 20,913

DNA20 µm

FK-866 field_05.tif · Nuclei on DNA · intensity display range 788 to 24,799

Objects are shown on the middle of the image, or around the nearest one where the middle holds no whole one; regions on the whole image. Each picture has its own display range.

**Dig into the numbers: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Cells | DNA | 79 | 3,579 | 1,838 | 12

Cells | AGP | 79 | 5,505 | 3,508 | 12

Cells | Mito | 76 | 2,887 | 2,143 | 12

Nuclei | DNA | 99 | 12,074 | 1,501 | 12

Nuclei | Mito | 78 | 3,412 | 2,614 | 12

Nuclei | AGP | 77 | 6,874 | 4,746 | 12

Middle values over 12 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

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

- Outlines of Cells in the middle image (lowest to highest): DMSO 50 (43 to 54); FK-866 21 (19 to 39); the border cuts 32 % of them.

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

Per image: the middle image; in brackets, the lowest and the highest.

**How the outlines are counted**

- Cells: whole outlines in the middle image: DMSO about 33, FK-866 15 (single images: 13 to 36); in the middle image the border cuts 32 % of them

- Nuclei: whole outlines in the middle image: DMSO 36, FK-866 17 (single images: 16 to 39); in the middle image the border cuts 16 % of them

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
