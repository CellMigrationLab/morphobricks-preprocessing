# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What is in this experiment?

In short: enough biological repeats to check a difference between conditions; 6 things to look at before you analyse.

- 12 images. Every image has 392 × 392 pixels (height × width). One pixel is 0.598 µm, so each shows 234 × 234 µm.

- 3 channels, in the order of the file (as Fiji shows them): 1 DNA, 2 AGP, 3 Mito. Elsewhere on this page the order can differ.

- Saturated pixels: at most 0.021 % of an image (field_07.tif, Mito), 9.3 % of its signal.

condition | biological repeats | images | Cells per image | Nuclei per image | images flagged

DMSO | 3 | 6 | 50 (43 to 54) | about 42 (40 to 48) | 0

FK-866 | 3 | 6 | 21 (19 to 39) | 19 (18 to 32) | 1

**What was found, and the masks in numbers**

What was found: repeat_01 is the dimmest repeat in Mito; repeats also differ in AGP, DNA; no control is marked; 1 image flagged.

### Masks

- Cells: the image border cuts 153 of 451 outlines (34 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 63 of 393 outlines (16 %).

- Cells with no Nuclei inside: 58 of 451 (13 %).

**How to read this, and what it assumes**

Cells, Nuclei per image: number of outlines in the middle image; in brackets, the lowest and highest image. An object without an outline is not counted. Images flagged: those far from the others in brightness, saturated, or with little tissue. A copy, or a mask that does not fit, is in the cards below and not counted there.

This assumes: each outline is one object, and every object has one: the numbers are those of the mask files.

## Before you analyse: 6 things to look at

⚠️ Please check1. Mito: repeat_01 is the dimmest repeat in every condition⚠️ Please check2. Repeats also differ in AGP, DNA⚠️ Please check3. A channel does not look like itself: AGP⚠️ Please check4. Saturated signal in 1 image⚠️ Please check5. No control is marked. Is DMSO the control?👁️ Look6. Do the masks follow the image?

Before you compare conditions, look at 1 to 4: each can look like a difference between conditions, or hide one.

## What was checked?

Can conditions be compared? Enough biological repeats: yes. The design has 2 conditions, 3 biological repeats in each, so whether a difference is reproducible can be checked across repeats. You can also compare Cells, Nuclei or images. Only the number of repeats is looked at here; this page does not compare the conditions.

Before you compare: 4 of the things to look at can look like a difference between conditions, or hide one. They are named at the end of the list Before you analyse.

Uneven light and fixed shadows: Not assessed (repeats repeat_01, repeat_02, repeat_03; DNA, AGP, Mito): fewer than 10 images; with so few, a sample that happens to lie in one place looks like uneven light.

Weak signal cut off at 0: none found.

The same image twice: none found, of 12 files. Only exact copies of a file are found, not an image saved again by another program.

Not judged in any image: focus, debris, bleed-through of one stain into another channel, and stitching (seams, empty tiles).

Objects without an outline: not checked for Cells in DMSO (1 of 6 images): fewer than 5 images can be used there. An image can be used when it has one slice and one time point, a clear stain, and outlines that follow the stain.

### Not checked, or only in part

Which images need a look? ⚠️ Please check ➖ Partly checked1 image flaggedCan the mask files be used? ➖ Fit not checked24 of 24 mask files can be opened and match their declared type; whether the outlines fit the images was not checked. Cells with no Nuclei inside: 58 of 451 (13 %)

⚠️ Please check 1 of 6

## Mito: repeat_01 is the dimmest repeat in every condition

repeat_01 is the dimmest repeat in each of the 2 conditions compared. The brightest repeat is 2.33 to 5.38-fold brighter (brightest pixels). The camera's offset and the background are not taken off, so the true fold above the background is usually larger. 1 warning of the channel-identity check concerns the same channel and repeat.

### What to do

- Look up how Mito was stained and imaged in each repeat: staining batch, exposure, laser or lamp power.

- If that differed, compare the conditions within each repeat, then see whether the difference is the same in every repeat.

- If it did not differ, the samples themselves may differ. Keep the images and note the difference.

repeat_01the other repeats, in their order

**Legend: Mito intensity in each biological repeat**

How to read this

Each point is one image: its brightest pixels, by condition and biological repeat. Orange: repeat_01. From left to right in each condition: repeat_01, repeat_02, repeat_03.

For a figure legend

Mito intensity in each biological repeat. Points show individual images (99.8th percentile of all pixels); orange, repeat_01; grey, the other repeats. From left to right in each condition: repeat_01, repeat_02, repeat_03. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

### FK-866 in each repeat

Mito50 µm

repeat_01 field_04.tif · grey range 656 to 13,452

Mito50 µm

repeat_02 field_05.tif · grey range 656 to 13,452

Mito50 µm

repeat_03 field_01.tif · grey range 656 to 13,452

**Legend: FK-866 in each repeat**

How to read this

For each repeat shown: the image nearest its middle value. All have one grey range, so their brightness can be compared. Orange frame: an image that the card is about.

For a figure legend

FK-866 in each repeat. In order: repeat_01, repeat_02, repeat_03. Channel: Mito. Display range 656 to 13,452, the same for all images. Scale bar, 50 µm.

⚠️ Please check 2 of 6

## Repeats also differ in AGP, DNA

3 differences of 1.5-fold or more between the repeats of the same condition. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. The middle brightness is that of whole images, so a repeat with more stained material per image is brighter even when all is stained the same.

### What to do

- See the map of repeats below: which channel, which condition? The dimmest and the brightest repeat of each are named under All the details, in the numbers of the repeats.

- Look at the images of those repeats: less in the image, a different focus or a different staining?

- If a repeat is faulty, you can leave it out. Repeats also differ when nothing is wrong.

- AGP, middle brightness: 1.75-fold in FK-866

- AGP, brightest pixels: 1.81-fold in FK-866

- DNA, brightest pixels: 1.54-fold in FK-866

⚠️ Please check 3 of 6

## A channel does not look like itself: AGP

In 1 well or dish, a channel looks different from the same channel in the others.

### What to do

- Open an image of each well or dish listed: does each channel show its stain?

- If two channels are exchanged, correct the channel names in the description and run preprocessing again.

- If they are right, look up whether the stain or the exposure differed there, or whether the condition itself changes the stain.

- In the well or dish FK-866/repeat_03/H04, channel AGP does not look like AGP in the other wells or dishes of its condition: its brightness and contrast differ (distance 3.6 to AGP, 1.4 to Mito; limit 3.5). Nearest channel: Mito.

⚠️ Please check 4 of 6

## Saturated signal in 1 image

Many of the brightest pixels are at the highest value the files can hold, so their true brightness is lost. The signal is what is brighter than the image's own threshold; the empty background is left out.

### What to do

- In these images the true brightness of this channel is higher than measured, so comparisons of brightness are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

- If you image again: lower the exposure, the laser power or the detector gain until no pixel is at the highest value.

- FK-866/repeat_02/H04/field_07.tif, Mito: 9.3 % of the signal, 0.021 % of the whole image

⚠️ Please check 5 of 6

## No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

### What to do

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 1), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

👁️ Look 6 of 6

## Do the masks follow the image?

Whether a mask file can be used is checked; whether its outlines fit the image is for you to see.

### What to do

- Look for outlines of Cells, Nuclei that are merged, split, missing or drawn on the background.

- Compare the conditions: an error in one condition only looks like an effect of that condition. If you find errors, correct the masks: they change every measurement.

### Cells

Shown on AGP; yellow lines. Inside and outside the outlines differ little in every channel (they cover 79% of the image), so only your eyes can tell whether they fit. Look in the other channels too.

AGP20 µm

DMSO field_01.tif · Cells on AGP · grey range 1,676 to 20,497

AGP20 µm

FK-866 field_04.tif · Cells on AGP · grey range 1,185 to 11,334

AGP20 µm

DMSO field_05.tif · Cells on AGP · grey range 2,413 to 18,589

AGP20 µm

FK-866 field_05.tif · Cells on AGP · grey range 1,334 to 15,220

AGP20 µm

DMSO field_06.tif · Cells on AGP · the image these outlines follow least · grey range 1,360 to 13,565

**Legend: Cells on the images**

How to read this

The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge.

This assumes: most masks of a type are right: only then can the page point out a wrong one.

For a figure legend

Cells on the images. In order: DMSO, FK-866, DMSO, FK-866, DMSO. Channel: AGP. Yellow lines, outlines of Cells. Each image has its own display range (1,676 to 20,497; 1,185 to 11,334; 2,413 to 18,589; 1,334 to 15,220; 1,360 to 13,565). Scale bar, 20 µm.

### Nuclei

Shown on DNA, where inside and outside the outlines differ most; light blue lines.

DNA20 µm

DMSO field_05.tif · Nuclei on DNA · grey range 883 to 20,913

DNA20 µm

FK-866 field_05.tif · Nuclei on DNA · grey range 788 to 24,799

DNA20 µm

FK-866 field_03.tif · Nuclei on DNA · the image these outlines follow least · grey range 866 to 44,914

**Legend: Nuclei on the images**

How to read this

The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge.

This assumes: most masks of a type are right: only then can the page point out a wrong one.

For a figure legend

Nuclei on the images. In order: DMSO, FK-866, FK-866. Channel: DNA. Light blue lines, outlines of Nuclei. Each image has its own display range (883 to 20,913; 788 to 24,799; 866 to 44,914). Scale bar, 20 µm.

### Outlines compared with outlines

- Cells with no Nuclei inside: 58 of 451 (13 %)

Only outlines are counted here. An object without an outline is in none of these counts: look for it in the pictures.

Objects are shown on the middle of the image, regions on the whole image. Each picture has its own display range.

**For image analysts: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Cells | DNA | 79 | 3,579 | 1,838 | 12

Cells | AGP | 79 | 5,505 | 3,508 | 12

Cells | Mito | 76 | 2,887 | 2,143 | 12

Nuclei | DNA | 99 | 12,074 | 1,501 | 12

Nuclei | Mito | 78 | 3,412 | 2,614 | 12

Nuclei | AGP | 77 | 6,874 | 4,746 | 12

Middle values over 12 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

## How far do the repeats differ?

7 differences between repeats flagged; in every condition compared: Mito, middle brightness (repeat_01 the dimmest in 2 of 2 conditions compared); Mito, brightest pixels (repeat_01 the dimmest in 2 of 2 conditions compared).

**Legend: Differences between the biological repeats**

How to read this

Each square is one condition and channel: the brightest repeat divided by the dimmest, in the middle brightness or the brightest pixels, whichever differs more. The darker the blue, the larger the difference. Bold: flagged, from 1.5-fold. The camera's offset and the background are not taken off, so the true fold above the background is usually larger.

This assumes: all repeats were imaged with the same settings. Only then does a difference come from the staining or the biology.

For a figure legend

Differences between the biological repeats. Each square is one condition and one channel. Numbers and blue shades, highest mean of a repeat divided by the lowest; the mean of a repeat is that of its images (median of all pixels or 99.8th percentile of all pixels, whichever differs more). Bold, 1.5-fold or more; darkest from 2.6-fold. n = 3 biological repeats per condition. No statistical test was performed.

## Is the light even across the image?

Not assessed (repeats repeat_01, repeat_02, repeat_03; DNA, AGP, Mito): fewer than 10 images; with so few, a sample that happens to lie in one place looks like uneven light.

## Which images are unlike the others?

1 image flagged.

Mito

dimmer brighter than the middle image of its condition (ends: 2.4× or more)flagged in Mito: 1 image

**Legend: Mito: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the middle image of its condition. Grey: about the same. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other.

This assumes: most images of a condition are good, and all of them were taken with the same settings.

For a figure legend

Mito: brightest pixels of each image, compared within each condition. Each square is one image. Rows, conditions; blocks, biological repeats. Colour, 99.8th percentile of all pixels relative to the median of the images of the condition: blue, lower; red, higher; darkest from 2.4-fold. Black frame, image flagged by any check of this channel or of the whole image. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

AGP

dimmer brighter than the middle image of its condition (ends: 2.4× or more)flagged in AGP: 0 images of the 1 in the table at the top

**Legend: AGP: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the middle image of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other.

This assumes: most images of a condition are good, and all of them were taken with the same settings.

For a figure legend

AGP: brightest pixels of each image, compared within each condition. Each square is one image. Rows, conditions; blocks, biological repeats. Colour, 99.8th percentile of all pixels relative to the median of the images of the condition: blue, lower; red, higher; darkest from 2.4-fold. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

DNA

dimmer brighter than the middle image of its condition (ends: 2.4× or more)flagged in DNA: 0 images of the 1 in the table at the top

**Legend: DNA: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the middle image of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other.

This assumes: most images of a condition are good, and all of them were taken with the same settings.

For a figure legend

DNA: brightest pixels of each image, compared within each condition. Each square is one image. Rows, conditions; blocks, biological repeats. Colour, 99.8th percentile of all pixels relative to the median of the images of the condition: blue, lower; red, higher; darkest from 2.4-fold. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

## What does each channel show?

One example image in each of its channels, in the order of the file.

DNA50 µm

1. DNA field_01.tif · grey range 654 to 21,164

AGP50 µm

2. AGP field_01.tif · grey range 1,484 to 18,936

Mito50 µm

3. Mito field_01.tif · grey range 677 to 5,876

**Legend: One image in each of its channels (DMSO)**

How to read this

Each picture has its own display range, so a weak stain can look as bright as a strong one. The image was chosen by a rule, not because it is typical.

For a figure legend

One image in each of its channels (DMSO). In order: 1. DNA, 2. AGP, 3. Mito. Each image has its own display range (654 to 21,164; 1,484 to 18,936; 677 to 5,876). Scale bar, 50 µm.

## All the details

## What was read from the files?

⚠️ Please check

12 images; 2 conditions, 3 biological repeats in each; 10 warnings recorded. What to do is in the cards at the top.

conditions: 2biological repeats: 3technical repeats, all conditions: 12images: 12planes: 12channels: 3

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

0.597976 micrometer | header | 0.597976 micrometer | header | 12

### Dimensions

stored axes | roles | roles from | planes per image | images

CYX | CYX | header | 1 | 12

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

### The run's warnings

severity | code | named | message and what to do

warning | repeat_intensity_shift | DMSO/repeat_01; DMSO/repeat_03 | Condition 'DMSO', channel Mito: the median intensity differs 2.42-fold between biological repeats, from 1157.5 in 'repeat_01' to 2805 in 'repeat_03' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 1157.5, 'repeat_02' 2371.5, 'repeat_03' 2805. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

warning | repeat_intensity_shift | DMSO/repeat_01; DMSO/repeat_03 | Condition 'DMSO', channel Mito: the 99.8th percentile differs 2.33-fold between biological repeats, from 6707.5 in 'repeat_01' to 15635 in 'repeat_03' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 6707.5, 'repeat_02' 8879, 'repeat_03' 15635. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

warning | repeat_intensity_shift | FK-866/repeat_02; FK-866/repeat_03 | Condition 'FK-866', channel AGP: the median intensity differs 1.75-fold between biological repeats, from 2984.5 in 'repeat_03' to 5217.5 in 'repeat_02' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 3048.5, 'repeat_02' 5217.5, 'repeat_03' 2984.5. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

warning | repeat_intensity_shift | FK-866/repeat_02; FK-866/repeat_03 | Condition 'FK-866', channel AGP: the 99.8th percentile differs 1.81-fold between biological repeats, from 17028.5 in 'repeat_02' to 30894.5 in 'repeat_03' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 20045.5, 'repeat_02' 17028.5, 'repeat_03' 30894.5. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

warning | repeat_intensity_shift | FK-866/repeat_02; FK-866/repeat_03 | Condition 'FK-866', channel DNA: the 99.8th percentile differs 1.54-fold between biological repeats, from 24707.5 in 'repeat_02' to 37938 in 'repeat_03' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 28069, 'repeat_02' 24707.5, 'repeat_03' 37938. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

warning | repeat_intensity_shift | FK-866/repeat_01; FK-866/repeat_02 | Condition 'FK-866', channel Mito: the median intensity differs 2.8-fold between biological repeats, from 907.5 in 'repeat_01' to 2539 in 'repeat_02' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 907.5, 'repeat_02' 2539, 'repeat_03' 2468. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

warning | repeat_intensity_shift | FK-866/repeat_01; FK-866/repeat_03 | Condition 'FK-866', channel Mito: the 99.8th percentile differs 5.38-fold between biological repeats, from 4618 in 'repeat_01' to 24855.5 in 'repeat_03' (limit 1.5-fold). Each is the mean of its images' values: 'repeat_01' 4618, 'repeat_02' 17242.5, 'repeat_03' 24855.5. Check whether the biological repeats were prepared or acquired differently (staining, exposure, laser power, microscope settings). If the same repeat differs in every condition, the day or the staining is more likely than the treatment. The biological-repeat scope applies one rescaling per biological repeat, shared by its conditions, which reduces intensity differences between repeats but does not guarantee they vanish; if the repeat cannot be compared with the others, exclude it. If the difference is expected, no action is needed.

3 warnings of single images or channels are listed further down, under “Are the stains in the right order?” or “Which images need a look?”.

**How to read this, and what it assumes**

What the run recorded about the images: the design, the sizes, the calibration and the channels, and the warnings the run gave. Check that the counts are the experiment you described; a missing or extra image changes every later comparison.

This assumes: the folders say what was done, and the image files hold the right sizes: the design is read from the first, the calibration from the second or from you.

## Are the stains in the right order?

⚠️ Please check

36 channels of single wells or dishes compared: 2 channel warnings.

channel ID | declared name | names in the image headers

AGP | none | AGP

DNA | none | DNA

Mito | none | Mito

### Channels by acquisition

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

Recomputed when this page was written, from the recorded histogram table with the run's recorded settings and the same package versions as the run.

### Findings

code | channel | named | message and what to do

channel_unlike_others | none | FK-866/repeat_01/H04 | In the well or dish FK-866/repeat_01/H04, channel Mito does not look like Mito in the other wells or dishes of its condition: its level differs (distance 3.8 to Mito, 5.1 to DNA; limit 3.5). Look at the images of this well or dish in this channel: check its channel tag and how the images were exported, and whether the stain, exposure or acquisition differed from the other wells or dishes. Nothing was changed or blocked.

channel_unlike_others | none | FK-866/repeat_03/H04 | In the well or dish FK-866/repeat_03/H04, channel AGP does not look like AGP in the other wells or dishes of its condition: its brightness and contrast differ (distance 3.6 to AGP, 1.4 to Mito; limit 3.5). Nearest channel: Mito. Look at the images of this well or dish in this channel: check its channel tag and how the images were exported, and whether the stain, exposure or acquisition differed from the other wells or dishes. Nothing was changed or blocked.

Limits: distance over 3.5 robust deviations and a difference of at least 0.6 log units, references of at least 3 other wells or dishes, robust spread at least 0.2 log units; a swap when two channels of a well or dish look like each other (2 times nearer each other; pairs within 0.5 of each other in strength are not told apart), or one is at distance 1 or less from another channel and 3 times nearer it than its own.

**How to read this, and what it assumes**

Channel identity: whether each channel of each well or dish (one technical repeat) looks like the same channel elsewhere, from its typical brightness pattern. This is consistency, not proof of what was imaged: a swap made the same way in every well or dish is not seen. If a channel is flagged, open its images and check the acquisition.

This assumes: most wells or dishes are right.

## How do the biological repeats compare, in numbers?

⚠️ Please check

7 differences between repeats flagged; in every condition compared: Mito, middle brightness (repeat_01 the dimmest in 2 of 2 conditions compared); Mito, brightest pixels (repeat_01 the dimmest in 2 of 2 conditions compared).

Recomputed when this page was written, from the recorded histogram table with the run's recorded settings and the same package versions as the run.

conditions: 2with 2 or more repeats: 2compared (a ratio in at least one measurement): 2differences flagged: 7

- AGP, middle brightness: 1.75-fold in 1 of 2 conditions compared (FK-866; repeat_03 is the dimmest).

- AGP, brightest pixels: 1.81-fold in 1 of 2 conditions compared (FK-866; repeat_02 is the dimmest).

- DNA, brightest pixels: 1.54-fold in 1 of 2 conditions compared (FK-866; repeat_02 is the dimmest).

- Mito, middle brightness: 2.42 to 2.8-fold in 2 of 2 conditions compared; repeat_01 is the dimmest in each, so look first at what the images of one repeat share: the day, the staining or the microscope settings.

- Mito, brightest pixels: 2.33 to 5.38-fold in 2 of 2 conditions compared; repeat_01 is the dimmest in each, so look first at what the images of one repeat share: the day, the staining or the microscope settings.

### Every comparison

condition | channel | measurement | fold | dimmest | brightest | flagged

FK-866 | Mito | brightest pixels | 5.38 | repeat_01 (4618) | repeat_03 (24856) | yes

FK-866 | Mito | middle brightness | 2.8 | repeat_01 (907.5) | repeat_02 (2539) | yes

DMSO | Mito | middle brightness | 2.42 | repeat_01 (1158) | repeat_03 (2805) | yes

DMSO | Mito | brightest pixels | 2.33 | repeat_01 (6708) | repeat_03 (15635) | yes

FK-866 | AGP | brightest pixels | 1.81 | repeat_02 (17028) | repeat_03 (30894) | yes

FK-866 | AGP | middle brightness | 1.75 | repeat_03 (2984) | repeat_02 (5218) | yes

FK-866 | DNA | brightest pixels | 1.54 | repeat_02 (24708) | repeat_03 (37938) | yes

FK-866 | DNA | middle brightness | 1.37 | repeat_01 (807) | repeat_02 (1104) | no

DMSO | AGP | brightest pixels | 1.29 | repeat_03 (16524) | repeat_02 (21398) | no

DMSO | AGP | middle brightness | 1.28 | repeat_03 (4527) | repeat_02 (5784) | no

DMSO | DNA | middle brightness | 1.2 | repeat_01 (1092) | repeat_02 (1308) | no

DMSO | DNA | brightest pixels | 1.1 | repeat_03 (22134) | repeat_02 (24354) | no

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. ⚠: the dimmest and the brightest repeat of a condition where their difference is flagged.

For a figure legend

AGP: middle brightness of each image. Points show individual images (median of all pixels), coloured by condition, with the biological repeats side by side. ⚠, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: brightest pixels of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. ⚠: the dimmest and the brightest repeat of a condition where their difference is flagged.

For a figure legend

AGP: brightest pixels of each image. Points show individual images (99.8th percentile of all pixels), coloured by condition, with the biological repeats side by side. ⚠, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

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

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. Dashed: the dimmest and the brightest repeat where their difference is flagged.

For a figure legend

AGP: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. Dashed lines, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition. No statistical test was performed.

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat.

For a figure legend

DNA: middle brightness of each image. Points show individual images (median of all pixels), coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: brightest pixels of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. ⚠: the dimmest and the brightest repeat of a condition where their difference is flagged.

For a figure legend

DNA: brightest pixels of each image. Points show individual images (99.8th percentile of all pixels), coloured by condition, with the biological repeats side by side. ⚠, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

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

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. Dashed: the dimmest and the brightest repeat where their difference is flagged.

For a figure legend

DNA: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. Dashed lines, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition. No statistical test was performed.

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. Red circles: images flagged in this channel, in this or another measure. ⚠: the dimmest and the brightest repeat of a condition where their difference is flagged.

For a figure legend

Mito: middle brightness of each image. Points show individual images (median of all pixels), coloured by condition, with the biological repeats side by side. Red circles, images flagged in this channel by any check. ⚠, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: brightest pixels of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. Red circles: images flagged in this channel, in this or another measure. ⚠: the dimmest and the brightest repeat of a condition where their difference is flagged.

For a figure legend

Mito: brightest pixels of each image. Points show individual images (99.8th percentile of all pixels), coloured by condition, with the biological repeats side by side. Red circles, images flagged in this channel by any check. ⚠, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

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

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. Dashed: the dimmest and the brightest repeat where their difference is flagged.

For a figure legend

Mito: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. Dashed lines, the dimmest and the brightest repeat where their difference is flagged. n = 3 biological repeats per condition. No statistical test was performed.

**How to read this, and what it assumes**

The biological repeats of each condition compared with each other: the brightest divided by the dimmest. A difference is something to inspect: this does not say which repeat is unusual, nor why. Conditions are never compared with each other here. Each repeat's value is the mean of its images' values, for the middle brightness and for the brightest pixels (for a stain that covers less than half of an image). Middle brightness: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Flagged from 1.5-fold (the limit set; default 1.5).

This assumes: all repeats were imaged with the same settings. Only then does a difference come from the staining or the biology.

## Which images need a look?

⚠️ Please check ➖ Partly checked

1 image flagged.

Recomputed when this page was written, from the recorded histogram table with the run's recorded settings and the same package versions as the run.

groups (condition, repeat, channel): 18with fewer than 5 images (not compared): 18images flagged: 1notes (checks that could not be made): 0

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

code | channel | named | message and what to do

saturated_signal | Mito | FK-866/repeat_02/H04/field_07.tif | Image FK-866/repeat_02/H04/field_07.tif, channel Mito: 9.28 % of its signal is at the highest value the files can hold, above the limit of 5 %. The signal is the pixels above the image's own threshold, 0.225 % of the image; of all its pixels, 0.0208 % are saturated. Saturated pixels have lost their true intensity, so this stain is brighter in this image than the values say: keep that in mind when you compare it with others. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge. Next time, a lower exposure or laser power avoids it.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

FK-866/repeat_02/H04/field_07.tif | Mito | 0.021 % | 9.3 % | 0.22 %

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger: the share of the signal, the pixels above the image's own threshold (Otsu). It is not judged where less than 0.1 % of the image is signal. The other 35 of 36 image channels have none. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

channel | highest value | image | pixels at it

AGP | 62,433 | FK-866/repeat_03/H04/field_03.tif | 1

DNA | 65,517 | FK-866/repeat_03/H04/field_03.tif | 1

Mito | 65,535 | FK-866/repeat_02/H04/field_07.tif | 32

**How to read this, and what it assumes**

Images far from the other images of their condition and biological repeat, saturated images, images without intensity spread, and channels without finite pixels. A flag is a reason to open the image, not to exclude it: a rare phenotype can look like an outlier.

This assumes: most images of a repeat are good.

## What do the image measures say? (For image analysts)

13 measures of 36 planes: they describe the images, and none is judged.

channel planes: 36metrics: 13

Otsu threshold

Otsu threshold (otsu_threshold, in the image's intensity units): The two-class Otsu threshold of the plane's histogram.

Two-class Otsu always splits, also a histogram with one mode.

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu threshold, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu threshold, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu threshold, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu separation, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu separation, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu separation, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Share above the Otsu threshold, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Share above the Otsu threshold, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Share above the Otsu threshold, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Entropy, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Entropy, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Entropy, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 3.04555 | 2.32548 | 3.76562

DMSO | repeat_02 | 2 | 0 | 4.21704 | 4.15493 | 4.27916

DMSO | repeat_03 | 2 | 0 | 3.22294 | 2.64187 | 3.80401

FK-866 | repeat_01 | 2 | 0 | 3.22855 | 2.23544 | 4.22167

FK-866 | repeat_02 | 2 | 0 | 2.27007 | 2.17982 | 2.36032

FK-866 | repeat_03 | 2 | 0 | 3.37965 | 3.18841 | 3.5709

Data of all the measures (CSV)

Normalised variance

Normalised variance (normalized_variance, 0 or more): Variance over the squared mean (the squared coefficient of variation).

Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, AGP**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Normalised variance, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Normalised variance, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Normalised variance, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Tenengrad (central differences), AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Tenengrad (central differences), DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Tenengrad (central differences), Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Variance of the Laplacian, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Variance of the Laplacian, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Variance of the Laplacian, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 1 px, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 1 px, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 1 px, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 4 px, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 4 px, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 4 px, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 16 px, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 16 px, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 16 px, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, median tile, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, median tile, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, median tile, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, 10th percentile tile, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, 10th percentile tile, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, 10th percentile tile, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Unevenness of tile means, AGP. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Unevenness of tile means, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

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

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Unevenness of tile means, Mito. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | repeat_01 | 2 | 0 | 0.233538 | 0.217083 | 0.249993

DMSO | repeat_02 | 2 | 0 | 0.214936 | 0.193497 | 0.236374

DMSO | repeat_03 | 2 | 0 | 0.291965 | 0.285033 | 0.298897

FK-866 | repeat_01 | 2 | 0 | 0.26967 | 0.244431 | 0.29491

FK-866 | repeat_02 | 2 | 0 | 0.258025 | 0.248825 | 0.267225

FK-866 | repeat_03 | 2 | 0 | 0.451455 | 0.375414 | 0.527496

Data of all the measures (CSV)

**How to read this, and what it assumes**

Measures of how each image looks, recorded in image_qc.csv: one value for each plane (one channel of one slice at one time point). These measures leave no image out. Two of them are also used to look for missing outlines: the Otsu separation and the share above the Otsu threshold. A blank value is shown as blank with the recorded reason, never as zero.

This assumes: the images you compare have the same pixel size, camera and settings: these change most of the measures.

## Can the mask files be used?

➖ Fit not checked

24 of 24 mask files can be opened and match their declared type; whether the outlines fit the images was not checked. Cells with no Nuclei inside: 58 of 451 (13 %).

files: 24checked: 24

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

### Outlines per image

- Cells: whole outlines in the middle image: DMSO about 33, FK-866 15 (single images: 13 to 36); in the middle image the border cuts 32 % of them

- Nuclei: whole outlines in the middle image: DMSO 36, FK-866 17 (single images: 16 to 39); in the middle image the border cuts 16 % of them

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

### Suggested relationships

Computed by the mask step from the mask files the run recorded: the same paths, types, images and axes, with the fingerprints bound when their headers were read. Written to mask_relationships.json, SHA-256 CHECKSUM.

Objects without a partner

- Cells with no Nuclei inside: 58 of 451 (13 %)

Some can be real; many can mean that one of the two segmentations missed objects or found false ones. Open a few images with their masks.

Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 12 | 451 | 1

Nuclei | instances | one object per label | 12 | 393 | 1

Relationships found

Mask | Relationship (suggested) | Other mask | Objects inside | Other mask's objects with 0/1/2/3+ | Outside the other mask | Split between two of its objects | Equally in two or more of its objects (no parent)

Nuclei | inside | Cells | 393 of 393 | 58/393/0/0 | 0 | 0 | 0

Hierarchy (direct parents only) Cells Nuclei

Thresholds: the defaults.

Suggestions from overlap evidence, not established biological relationships.

**How to read this, and what it assumes**

Whether each mask file opens and holds what you declared: outlines with one number per object, tissue or not, or parts numbered by their object. Whether the outlines fit the image is not checked.

This assumes: each mask file has the name of its own image: the names pair them.

## What does each condition hold?

2 conditions, 3 biological repeats in each.

Can conditions be compared? Enough biological repeats: yes. The design has 2 conditions, 3 biological repeats in each, so whether a difference is reproducible can be checked across repeats. You can also compare Cells, Nuclei or images. Only the number of repeats is looked at here; this page does not compare the conditions.

condition | compared with | biological repeats | technical repeats | images | planes | channels

DMSO | none | 3 | 6 | 6 | 6 | AGP, DNA, Mito

FK-866 | none | 3 | 6 | 6 | 6 | AGP, DNA, Mito

The biological repeat is what counts: more images of the same repeat do not add a repeat. You can still compare Cells, Nuclei or images between conditions, as an exploration.

### How bright the images of each condition are

condition | AGP: middle brightness | AGP: brightest pixels | DNA: middle brightness | DNA: brightest pixels | Mito: middle brightness | Mito: brightest pixels

DMSO | 5,182 | 19,556 | 1,216 | 22,898 | 2,372 | 8,882

FK-866 | 3,542 | 18,366 | 976 | 26,061 | 2,318 | 13,753

Settings that differ between images, and the middle image's brightness. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

### Intensity of each repeat, by condition

AGP

This figure needs JavaScript; its numbers are in the table below it.

**Legend: AGP: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another.

For a figure legend

AGP: intensity of all pixels together. Each point is one biological repeat: median of all pixels, its images taken together; coloured by condition. n = 3 biological repeats per condition. No statistical test was performed.

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 4525 | 5777

FK-866 | 3 | 6 | 2960 | 5247

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another.

For a figure legend

DNA: intensity of all pixels together. Each point is one biological repeat: median of all pixels, its images taken together; coloured by condition. n = 3 biological repeats per condition. No statistical test was performed.

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 1098 | 1299

FK-866 | 3 | 6 | 808 | 1104

Mito

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Mito: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another.

For a figure legend

Mito: intensity of all pixels together. Each point is one biological repeat: median of all pixels, its images taken together; coloured by condition. n = 3 biological repeats per condition. No statistical test was performed.

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 6 | 1163 | 2804

FK-866 | 3 | 6 | 918 | 2541

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

**How to read this, and what it assumes**

What each condition holds, and each repeat's pooled intensity grouped by condition. Descriptive only: no condition is compared with another and no test is made.

This assumes: each biological repeat is independent of the others (another animal, patient or culture), and all conditions were imaged with the same settings.

## What can this page not tell?

What this page cannot tell you, even when no warning is shown.

- No warning means that the checks that were made found nothing. Each section says which checks could not be made.

- Whether a stain is what its label says. Two channels exchanged in the same way everywhere are not seen.

- Why a repeat or an image differs: it can be the microscope, the preparation or the biology.

- Whether the conditions were imaged with the same exposure, laser or lamp power and gain: these settings are not read from the files.

- Whether most images of a repeat share a fault. An image is compared with the others of its condition and repeat only, so when about half of them are wrong in the same way, none is named.

- Whether an image is in focus. The image measures describe: a bright area is not always an object, a low local variance is not always blur, and uneven tiles can be the sample or the light.

- Whether the outlines are right. The mask files can be read; which mask lies inside which is a suggestion from their overlap.

- Whether the conditions differ: they are counted and described, never tested. Whether they can be compared as biology is for you to judge.

- What a typical image looks like: the pictures are examples chosen by a rule.

- Whether the files changed since: the page shows the run it names at the top.
