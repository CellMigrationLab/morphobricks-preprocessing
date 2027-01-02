# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What did I image?

- 12 images: 2 conditions, 3 biological repeats in each.

- Every image is a Z-stack: 9 slices.

- 1 channel: Tubulin.

- No control is marked. Is DMSO the control?

condition | day1 | day2 | day3 | all images

DMSO | 2 | 2 | 2 | 6

drug | 2 | 2 | 2 | 6

Tubulin20 µm

One slice stack_5.ome.tif · Tubulin · grey range 185 to 771 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_5.ome.tif · Tubulin · grey range 191 to 1,619 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

**Legend: Representative Z-stack of the DMSO condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition; an image that a check names is shown only when there is no other. It is from biological repeat day3. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Representative Z-stack of the DMSO condition. [Cell type, staining] cells were imaged using [microscope, objective]. The Tubulin channel is displayed. A single Z-plane and the maximum intensity projection are displayed. The intensity display range was adjusted for each image (185 to 771; 191 to 1,619). Scale bar: 20 µm. Z-stack selected from 6 Z-stacks, three biological repeats.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

### Also noted

### No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 5, Design, “Compared against”), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

condition | compared with | biological repeats | wells or dishes | images

DMSO | none | 3 | not described | 6

drug | none | 3 | not described | 6

### Images per technical repeat

condition | biological repeat | technical repeat | images

DMSO | day1 | not described | 2

DMSO | day2 | not described | 2

DMSO | day3 | not described | 2

drug | day1 | not described | 2

drug | day2 | not described | 2

drug | day3 | not described | 2

Data (CSV)

Every biological repeat has the number of images the description declares.

The folders were confirmed as biological repeats on 2026-01-01.

## What should I look at first?

- 8 things to check, the most serious first.

- 1 of 8 slices repeat the one before (1 Z-stack)

- Give the pixel size: 1 of 12 images has none

- Missing pixel size

- Give the Z step: 1 of 12 Z-stacks has none

- The distance between slices (Z step) differs (4 images)

- The first or last slice still has much signal in 1 of 12 Z-stacks

- The signal changes 2-fold or more with depth in 1 of 12 Z-stacks

- Objects cut by the first or last slice: Cells, 9 of 99

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 2 of 12 images are named by a check of single images or masks. The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; an image with too many saturated pixels, and a weak signal cut off at 0; a mask file that does not fit its image

- Not checked, or only in part: Are the repeats of each condition alike?; Is the light even across the image?; Is every image in focus?; Which images are unlike the others?; Is any image there twice?

**Details**

what was found | section | images | can look like a difference between conditions

1 | 1 of 8 slices repeat the one before (1 Z-stack) | Are my Z-stacks complete? | 1 | yes

2 | Give the pixel size: 1 of 12 images has none | Were all my images read, with the right size? | - | yes

3 | Missing pixel size | Were all my images read, with the right size? | 1 | yes

4 | Give the Z step: 1 of 12 Z-stacks has none | Are the Z step and time step the same in all imaging units? | 1 | yes

5 | The distance between slices (Z step) differs | Are the Z step and time step the same in all imaging units? | 4 | yes

6 | The first or last slice still has much signal in 1 of 12 Z-stacks | Are my Z-stacks complete? | 1 | yes

7 | The signal changes 2-fold or more with depth in 1 of 12 Z-stacks | Are my Z-stacks complete? | 1 | yes

8 | Objects cut by the first or last slice: Cells, 9 of 99 | Are my objects outlined and whole? | - | yes

9 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

The findings marked “note” are facts to know, not faults.

## Were all my images read, with the right size? ⚠️ Please check

- Give the pixel size: 1 of 12 images has none.

- Missing pixel size.

- Every image has 160 × 160 pixels (height × width). The pixel size is not known for all. The slices are 1 to 2 µm apart, where it is known (11 of 12).

### What to do

- Give the pixel size: 1 of 12 images has none. Find it in the microscope's settings or in the original files.

- Missing pixel size. If you know the sizes, state them in calibration.csv (the 'calibrate' command), or export these images again with their metadata. If pixels are enough, there is nothing to do.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

### Give the pixel size: 1 of 12 images has none

Without it, nothing in these images can be measured in micrometres. The magnification could still differ between the images.

What to do next

- State it on the notebook's pixel size card. On the command line, with your folder and your number: morphobricks-preprocessing calibrate FOLDER --size . XY NUMBER um

- Run preprocessing again. No pixel value changes.

### Missing pixel size

- The pixel size (x by y) and the z-step are known for some images but not for others, so it cannot be checked that they match. (DMSO/day1/stack_0.ome.tif)

recorded

Pixel type | uint16

Image type | one channel per image

Z projection | not known: this run did not project the images, and does not record whether that was done before

Stored axes | ZYX

Channels, in the order of the file | Tubulin

Size of the images | Every image has 160 × 160 pixels (height × width). The pixel size is not known for all. The slices are 1 to 2 µm apart, where it is known (11 of 12).

Pixel size of X and Y recorded | 11 of 12 images

Calibration file | none

Experiment folder | images

### Pixel sizes

X | X from | Y | Y from | images

0.5 µm | header | 0.5 µm | header | 11

not recorded | - | not recorded | - | 1

### Dimensions

stored axes | roles | roles from | planes per image | images

ZYX | ZYX | header | 9 | 12

channel ID | declared name | names in the image headers

Tubulin | none | none in the headers

### Channels of the files, in stored order

condition | biological repeat | technical repeat | channel IDs | header names | images

DMSO | day1 | not described | Tubulin | none | 2

DMSO | day2 | not described | Tubulin | none | 2

DMSO | day3 | not described | Tubulin | none | 2

drug | day1 | not described | Tubulin | none | 2

drug | day2 | not described | Tubulin | none | 2

drug | day3 | not described | Tubulin | none | 2

## Are the Z step and time step the same in all imaging units? ⚠️ Please check

- Give the Z step: 1 of 12 Z-stacks has none.

- The distance between slices (Z step) differs.

- Z step: 1 µm, 2 µm, not recorded.

condition | biological repeat | well or dish | images | Z step

DMSO | day1 | not described | 2 | 1 µm, not recorded

DMSO | day2 | not described | 2 | 1 µm

DMSO | day3 | not described | 2 | 2 µm

drug | day1 | not described | 2 | 1 µm

drug | day2 | not described | 2 | 1 µm

drug | day3 | not described | 2 | 2 µm

### What to do

- Give the Z step: 1 of 12 Z-stacks has none. Find it in the microscope's settings or in the original files.

- The distance between slices (Z step) differs. No action needed if the images were acquired with different Z steps on purpose: depths and volumes in micrometres can still be compared. Otherwise check the acquisition settings, the metadata of these images or the Z steps stated in calibration.csv.

This assumes: the steps written in the files are those of the microscope.

**Details**

### Give the Z step: 1 of 12 Z-stacks has none

The Z step is the distance between two slices. It is not recorded in this file, and it is never guessed. Without it, depths and volumes cannot be measured in micrometres, and a tool that measures in 3-D may refuse the run.

What to do next

- State it (axis Z) on the notebook's pixel size card, or with the calibrate command.

- Run preprocessing again. No pixel value changes.

- DMSO/day1/stack_0.ome.tif

### The distance between slices (Z step) differs

2 warnings of this kind.

- The Z step (the distance between planes) differs between the images of the condition DMSO: 1 micrometre (3 images in day1/single, day2/single); 2 micrometres (2 images in day3/single) (steps within 1% of each other count as the same). Anything counted in planes, such as a depth or a volume, then means something different in these images. (DMSO/day3/stack_2.ome.tif; DMSO/day3/stack_5.ome.tif)

- The Z step (the distance between planes) differs between the images of the condition drug: 1 micrometre (4 images in day1/single, day2/single); 2 micrometres (2 images in day3/single) (steps within 1% of each other count as the same). Anything counted in planes, such as a depth or a volume, then means something different in these images. (drug/day3/stack_2.ome.tif; drug/day3/stack_5.ome.tif)

### Z step

- Z step: 11 of 12 Z-stacks recorded (1 µm to 2 µm). Images and conditions are compared within 1%; planes are evenly spaced when every distance is within 5% of the mean

- DMSO/day1/stack_0.ome.tif: no Z step recorded

image | slices | Z step | from | spacing

DMSO/day1/stack_0.ome.tif | 9 | not recorded | none | plane positions not recorded

DMSO/day1/stack_3.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

DMSO/day2/stack_1.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

DMSO/day2/stack_4.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

DMSO/day3/stack_2.ome.tif | 9 | 2 µm | image metadata | plane positions not recorded

DMSO/day3/stack_5.ome.tif | 9 | 2 µm | image metadata | plane positions not recorded

drug/day1/stack_0.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

drug/day1/stack_3.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

drug/day2/stack_1.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

drug/day2/stack_4.ome.tif | 9 | 1 µm | image metadata | plane positions not recorded

drug/day3/stack_2.ome.tif | 9 | 2 µm | image metadata | plane positions not recorded

drug/day3/stack_5.ome.tif | 9 | 2 µm | image metadata | plane positions not recorded

The Z step is read from the image metadata or stated by you, never guessed. Steps within 1% of each other count as the same; different steps give a warning, and the run goes on. The slice positions (OME PositionZ) only tell whether the slices are evenly spaced: every distance within 5% of the mean.

## Are the repeats of each condition alike? ➖ Partly checked

- Each biological repeat is compared with the other repeats of the same condition.

- Looked for and not found: a large difference in intensity between the repeats of a condition (12 of 12 images).

- Of each Z-stack, the sum of its slices is used.

- The largest difference between the repeats of a condition is 1.15-fold (Tubulin, drug).

- Not assessed: the focus of the repeats (the slices of a Z-stack that are out of focus hide a blur in their sum); the exposure, the laser or lamp power and the gain (they are not read from the files).

Tubulin

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the Tubulin channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the Tubulin channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: middle intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal intensity does not prove it. Only then does a difference come from the staining or the biology.

**Details**

Tubulin

**Legend: Measures of the Tubulin channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: day1, day2, day3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Not every image has a value of: focus. No statistical test was performed.

For a figure legend

Measures of the Tubulin channel in each biological repeat. Each dot represents one Z-stack (n = 2 Z-stacks per repeat, three biological repeats). (A) middle intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the mean of each repeat.

**All pixels of each repeat together**

No pooled values: Z-stacks are not in the histogram table.

Each repeat's value is the mean of its images' values, for the middle intensity and for the brightest pixels (for a stain that covers less than half of an image). Middle intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

The focus of the repeats was not judged everywhere: the slices of a Z-stack that are out of focus hide a blur in their sum.

**Dig into the numbers: every comparison of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats of each condition, in each channel**

How to read this

Each square is one condition and channel: the repeat with the highest intensity divided by the one with the lowest, in the middle intensity or the brightest pixels, whichever differs more. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition, in each channel. The highest mean of a biological repeat was divided by the lowest; the mean of a repeat is that of its images (median of the pixel intensities or 99.8th percentile of the pixel intensities, whichever differs more). The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold (three biological repeats per condition). Ratios in bold were flagged by a check (from 1.5-fold).

**Every comparison**

condition | channel | measurement | fold | lowest | highest | flagged

drug | Tubulin | brightest pixels | 1.15 | day2 (5,790) | day3 (6,676) | no

DMSO | Tubulin | brightest pixels | 1.03 | day3 (5,915) | day1 (6,097) | no

drug | Tubulin | middle intensity | 1 | day2 (1,816) | day3 (1,818) | no

DMSO | Tubulin | middle intensity | 1 | day2 (1,814) | day1 (1,815) | no

## Do the conditions differ within a repeat? To know

- Each condition is compared with the other conditions of the same biological repeat.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions (12 of 12 images).

- The largest difference in intensity is 0.89× (Tubulin, brightest pixels: DMSO in day3). It is shown, not judged.

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

Tubulin

compared with the other conditions of the repeat: alike 2.6× or more, up or down

**Legend: Differences between the conditions within each biological repeat in the Tubulin channel**

How to read this

Each square is one condition in one repeat: the mean of its images divided by the mean of the other conditions of the same repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Differences between the conditions within each biological repeat in the Tubulin channel. For each measure, the mean of the images of a condition was divided by the mean of the other conditions of the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: middle intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: the conditions of a repeat were stained and imaged alike, which this page cannot see. Only then does a difference between them come from the condition.

**Details**

### How each condition was imaged, and its intensity

condition | pixel size | Z step | Tubulin: middle intensity, sum of slices | Tubulin: brightest pixels, sum of slices

DMSO | 0.5 x 0.5 µm, not recorded | 3 different values | 1,815 | 5,916

drug | 0.5 x 0.5 µm | 1 µm, 2 µm | 1,818 | 5,898

The settings in the table are those that differ between images. The intensity is that of the middle image. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

**Dig into the numbers: the intensity of each repeat, by condition**

No pooled values: Z-stacks are not in the histogram table.

## Is the light even across the image? ➖ Not checked

- Of each Z-stack, the sum of its slices is used.

- Not assessed: this question (fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light).

**Details**

Not assessed (repeats day1, day2, day3; Tubulin): fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light.

## Is every image in focus? ➖ Not checked

- Not assessed: this question (the slices of a Z-stack that are out of focus hide a blur in their sum).

## Is the signal too bright or cut off? ✅ Nothing found

- Looked for and not found: an image with too many saturated pixels, and a weak signal cut off at 0 (12 of 12 images).

- Not assessed: whether the signal is too weak.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

- Pixels at 0: counted in each slice of the Z-stacks. A camera of 10, 12 or 14 bits stops below the highest value of a 16-bit file: unless the file says so, its cut-off pixels are not found in Z-stacks.

## Which images are unlike the others? ➖ Not checked

- Of each Z-stack, the sum of its slices is used.

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

Tubulin

dimmer brighter than the middle image of its condition (ends: 2.4× or more)

**Legend: Tubulin: middle intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the middle image of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

Tubulin: middle intensity of each image, compared within each condition. Each square represents one Z-stack, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the pixel intensities relative to the median of the Z-stacks of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 Z-stacks per repeat, three biological repeats).

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

## Is any image there twice? ➖ Partly checked

- Looked for and not found: the same file twice, and the same field twice (11 of 12 images).

- Of each Z-stack, the sum of its slices is used.

- Not assessed: 1 of 12 images (another pixel size than the rest, or none known, so not compared with the rest (1 image)).

This assumes: the bright spots of two different fields never lie in the same pattern.

**Details**

How the same field is looked for: images of one pixel size are compared by their bright spots, also moved, turned, or with only a part of the field in common. The share given for a pair is that of the larger image. Not found: a field imaged again mirrored or at another magnification, with its channels saved in another order, or with the channel that was compared exchanged for another; and most fields with less than about a third in common. A pair can also be missed when the image has few cells or spots. Images that were not compared with all the others are counted, with the reason. A repetitive staining or pattern (such as micropatterns) can make different fields look alike and trigger this flag, or hide a real pair: look at the two pictures.

## Are my Z-stacks complete? ⚠️ Please check

- 1 of 8 slices repeat the one before (1 Z-stack).

- The first or last slice still has much signal in 1 of 12 Z-stacks.

- The signal changes 2-fold or more with depth in 1 of 12 Z-stacks.

- 12 Z-stacks, every slice read.

- Not assessed: signal lost with depth where the sample does not fill the Z-stack.

Tubulin through the slices1: drug/day3/stack_2.ome.tifthe other Z-stacks

**Legend: Signal of each slice of the Tubulin channel**

How to read this

Each line is one Z-stack, from its first slice to its last. A sample that lies whole in the stack begins and ends low. Point at a line to see which Z-stack it is. No statistical test was performed.

For a figure legend

Signal of each slice of the Tubulin channel. Each line represents one Z-stack: the difference between the 99.8th percentile and the median of the pixel intensities is plotted for each slice, as the median of all time points. Orange lines indicate Z-stacks named by a check; grey lines indicate the others (n = 12 Z-stacks).

### What to do

- 1 of 8 slices repeat the one before (1 Z-stack). Open the Z-stack in the microscope's software or in Fiji and go through these slices: does the picture change?

- The first or last slice still has much signal in 1 of 12 Z-stacks. Look at the first and the last slice: do you see sharp structures there?

- The signal changes 2-fold or more with depth in 1 of 12 Z-stacks. Compare objects at the same depth only, or count and measure shapes instead of brightness.

This assumes: the number of slices in the files is that of the microscope, and the whole sample was to be imaged.

**Details**

### 1 of 8 slices repeat the one before (1 Z-stack)

In 1 Z-stack, 1 of 8 slices have exactly the pixels of the slice before, all channels counted. Two slices differ at least by the noise of the camera, so one slice is a copy of the other: the focus may not have moved, a program wrote or filled in the slice twice, slices and time points were mixed up when the file was saved, or the file is one of a set and the others were not found. Images without noise, such as simulated or strongly processed ones, can also be alike.

What to do next

- If the slices are copies, depth and volume there are not reliable. Export the images again from the original files, if you have them.

Z-stack | channel | slices like the one before | of | first

DMSO/day2/stack_1.ome.tif | Tubulin | 1 | 8 | slices 5 and 6

### The first or last slice still has much signal in 1 of 12 Z-stacks

A sample that lies whole in the Z-stack is dim in the first and in the last slice. Here one of them has much of the signal of the brightest slice, so a part of the sample may lie outside. That is normal when you imaged a part of a thick sample on purpose.

What to do next

- If the sample is cut, do not compare volumes, heights or total signal: the missing part is not the same everywhere.

- Next time, start above the sample and end below it.

Z-stack | channel | first slice | last slice

drug/day3/stack_2.ome.tif | Tubulin | 100 % | 1.2 %

Signal of the first and the last slice in % of the brightest one, the median of all time points. Named from 50 %; this limit is provisional. Light from out of focus counts too, so a widefield Z-stack is named more easily, and so is an empty channel, whose noise is alike in all slices.

### The signal changes 2-fold or more with depth in 1 of 12 Z-stacks

From the first to the last slice the signal goes one way. Light is lost in thick samples, and bleaching during the Z-stack does the same. The sample can also really have more signal on one side.

What to do next

- Look at a side view of the Z-stack: do objects fade with depth, or are there fewer of them?

- Next time, clear the sample, use a longer wavelength, or raise the light with depth.

Z-stack | channel | first slices | last slices | change | with depth it gets

drug/day3/stack_2.ome.tif | Tubulin | 1,436 | 20 | 72× | dimmer

The middle value of the first 3 and of the last 3 slices. Named from 2-fold, when the signal goes the same way through the slices (rank correlation with depth of 0.85 or more). These limits are provisional. Which end is deep in the sample, the file does not say.

Not found: a slice that is dark at two time points in a row, and in a Z-stack without time two dark slices in a row, the first and the last one.

Neighbouring slices with exactly the same pixels: in 1 Z-stack. Empty slices, of one single value, are not counted, and neighbouring time points are not compared.

### Can every slice of the Z-stacks be read?

Every slice of every Z-stack was opened in this run, in every channel and at every time point, and all of them could be read. This says that the files open, not that the Z-stacks are complete or good.

No next tool was named for this run, so whether it takes Z-stacks was not checked. Few MorphoBricks tools take Z-stacks; the others refuse a run that holds them.

Z-stack | height × width (pixels) | size of a pixel | slices | Z step | Z step from | time points | channels | slices read | pictures

DMSO/day1/stack_0.ome.tif | 160 × 160 | not known | 9 | not known | - | 1 | 1 | 9 | 2 shown

DMSO/day1/stack_3.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

DMSO/day2/stack_1.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

DMSO/day2/stack_4.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

DMSO/day3/stack_2.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 µm | image file | 1 | 1 | 9 | 2 shown

DMSO/day3/stack_5.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 µm | image file | 1 | 1 | 9 | 2 shown

drug/day1/stack_0.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

drug/day1/stack_3.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

drug/day2/stack_1.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

drug/day2/stack_4.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 µm | image file | 1 | 1 | 9 | 2 shown

drug/day3/stack_2.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 µm | image file | 1 | 1 | 9 | 2 shown

drug/day3/stack_5.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 µm | image file | 1 | 1 | 9 | 2 shown

### What do the Z-stacks look like?

DMSO/day3/stack_5.ome.tif Tubulin

Tubulin20 µm

One slice stack_5.ome.tif · grey range 185 to 771 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_5.ome.tif · grey range 191 to 1,619 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day2/stack_4.ome.tif Tubulin

Tubulin20 µm

One slice stack_4.ome.tif · grey range 185 to 773 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_4.ome.tif · grey range 191 to 1,622 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

DMSO/day1/stack_0.ome.tif Tubulin

Tubulin

One slice stack_0.ome.tif · grey range 184 to 757 · no scale bar: pixel size not known · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin

Maximum projection stack_0.ome.tif · grey range 192 to 1,585 · no scale bar: pixel size not known · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

DMSO/day1/stack_3.ome.tif Tubulin

Tubulin20 µm

One slice stack_3.ome.tif · grey range 185 to 839 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. No labelled pixels. For orientation only.

Tubulin20 µm

Maximum projection stack_3.ome.tif · grey range 191 to 1,788 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

DMSO/day2/stack_1.ome.tif Tubulin

Tubulin20 µm

One slice stack_1.ome.tif · grey range 185 to 742 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_1.ome.tif · grey range 191 to 1,545 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

DMSO/day2/stack_4.ome.tif Tubulin

Tubulin20 µm

One slice stack_4.ome.tif · grey range 185 to 770 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_4.ome.tif · grey range 191 to 1,620 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

DMSO/day3/stack_2.ome.tif Tubulin

Tubulin20 µm

One slice stack_2.ome.tif · grey range 185 to 777 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_2.ome.tif · grey range 191 to 1,635 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day1/stack_0.ome.tif Tubulin

Tubulin20 µm

One slice stack_0.ome.tif · grey range 184 to 757 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_0.ome.tif · grey range 192 to 1,586 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day1/stack_3.ome.tif Tubulin

Tubulin20 µm

One slice stack_3.ome.tif · grey range 185 to 838 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_3.ome.tif · grey range 192 to 1,788 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day2/stack_1.ome.tif Tubulin

Tubulin20 µm

One slice stack_1.ome.tif · grey range 185 to 742 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_1.ome.tif · grey range 191 to 1,545 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day3/stack_2.ome.tif Tubulin

Tubulin20 µm

One slice stack_2.ome.tif · grey range 185 to 777 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_2.ome.tif · grey range 185 to 1,921 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day3/stack_5.ome.tif Tubulin

Tubulin20 µm

One slice stack_5.ome.tif · grey range 185 to 771 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_5.ome.tif · grey range 191 to 1,619 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

**Legend: Images of the Z-stacks**

How to read this

To recognise each Z-stack. The maximum projection is the brightest value through all slices. For orientation only: nothing was measured on the pictures. Masks are drawn in colour on the slice, not on the maximum projection. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Images of the Z-stacks. The Tubulin channel is displayed. A single Z-plane and the maximum intensity projection are displayed for each Z-stack. The intensity display range was adjusted for each image. Scale bar: 20 µm. Images without a scale bar have no known pixel size.

## Do the masks belong to these images? Nothing found

- Looked for and not found: a mask file that does not fit its image (12 of 12 mask files).

- Not assessed: whether the outlines are right: look at them yourself.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

mask | source type | representation | images with a file

Cells | Cells | instances | 12 of 12

mask | file | image | state | why

Cells | Cells/DMSO/day1/stack_0.ome.tif | DMSO/day1/stack_0.ome.tif | checked | none

Cells | Cells/DMSO/day1/stack_3.ome.tif | DMSO/day1/stack_3.ome.tif | checked | none

Cells | Cells/DMSO/day2/stack_1.ome.tif | DMSO/day2/stack_1.ome.tif | checked | none

Cells | Cells/DMSO/day2/stack_4.ome.tif | DMSO/day2/stack_4.ome.tif | checked | none

Cells | Cells/DMSO/day3/stack_2.ome.tif | DMSO/day3/stack_2.ome.tif | checked | none

Cells | Cells/DMSO/day3/stack_5.ome.tif | DMSO/day3/stack_5.ome.tif | checked | none

Cells | Cells/drug/day1/stack_0.ome.tif | drug/day1/stack_0.ome.tif | checked | none

Cells | Cells/drug/day1/stack_3.ome.tif | drug/day1/stack_3.ome.tif | checked | none

Cells | Cells/drug/day2/stack_1.ome.tif | drug/day2/stack_1.ome.tif | checked | none

Cells | Cells/drug/day2/stack_4.ome.tif | drug/day2/stack_4.ome.tif | checked | none

Cells | Cells/drug/day3/stack_2.ome.tif | drug/day3/stack_2.ome.tif | checked | none

Cells | Cells/drug/day3/stack_5.ome.tif | drug/day3/stack_5.ome.tif | checked | none

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Are my objects outlined and whole? ⚠️ Please check

- Objects cut by the first or last slice: Cells, 9 of 99.

- Outlines of Cells in the middle image (lowest to highest): DMSO 9 (0 to 9); drug 9.

- Not assessed: missing outlines in Cells in every condition (fewer than 5 images can be used there); an unusual number of outlines (no value to compare); merged, split and missing objects.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one Z-stack (number of outlines of Cells). Colours indicate the conditions (n = 2 Z-stacks per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

### What to do

- Look whether the share is alike in the conditions: if not, volumes differ for that reason alone.

- Volume and shape of these objects are not complete. Mean brightness is less affected.

- To have whole objects, image more slices above and below next time.

This assumes: each outline is one object, and every object has one.

**Details**

### Objects cut by the first or last slice: Cells, 9 of 99

These objects of the masks are on the first or the last slice, so the rest of them may lie outside the Z-stack. This is normal when a part of a thicker sample was imaged on purpose. Their volume and height are then too small. Labels are counted: the numbers are right only if an object keeps its label from slice to slice.

mask | condition | objects | on either | share | on the first slice | on the last slice

Cells | DMSO | 45 | 0 | 0 % | 0 | 0

Cells | drug | 54 | 9 | 17 % | 9 | 9

Shown from 10 % of the objects of a condition; this limit is provisional. Every time point is counted.

condition | Cells per image

DMSO | 9 (0 to 9)

drug | 9

Per image: the middle image; in brackets, the lowest and the highest.

**How the outlines are counted**

- Cells: objects in the middle Z-stack: 9 (single images: 0 to 9); the first or last slice cuts 9 of 99 (9 %); how many the image border cuts is not counted

- Cells: no outline in 1 of 12 images.

For Z-stacks, the number of different labels in the whole stack. This is the number of objects only if a label keeps its number from slice to slice.

Missing outlines were not looked for in Cells in every condition: fewer than 5 images can be used there. An image can be used when it has one slice and one time point, a clear stain, and outlines that follow the stain.

**Suggested relationships**

Computed by the mask step from the mask files the run recorded: the same paths, types, images and axes, with the fingerprints bound when their headers were read. Written to mask_relationships.json, SHA-256 CHECKSUM.

Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Counted once per slice | Median pieces per label

Cells | instances | one object per label | 12 | 99 | 711 | 1

Z-stacks (Cells): Objects is the number of different labels in the whole stack. It is the number of objects only if a label keeps its number from slice to slice. “Counted once per slice” and the relationships below: objects counted in each plane, then summed; one nucleus spans several planes.

Relationships found

None: no mask type is inside or grouped by another.

Hierarchy (direct parents only) Cells

Thresholds: the defaults.

Suggestions from overlap evidence, not established biological relationships.

## What was not checked?

Each section marked “Not checked” or “Partly checked” says what could not be checked, and why.

Not in this run: Channels: the images have only one, or are colour images, so none can be exchanged. Films: this run has none. Tissue: this run has no colour images.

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
