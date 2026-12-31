# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What did I image?

12 images: 2 conditions, 3 biological repeats in each. 1 channel: Tubulin. Every image is a Z-stack: 9 slices.

condition | day1 | day2 | day3 | all images

DMSO | 2 | 2 | 2 | 6

drug | 2 | 2 | 2 | 6

Tubulin

One slice stack_0.ome.tif · Tubulin · grey range 184 to 757 · no scale bar: pixel size not known · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin

Maximum projection stack_0.ome.tif · Tubulin · grey range 192 to 1,585 · no scale bar: pixel size not known · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

**Legend: One Z-stack: a slice and its maximum projection**

How to read this

The image was chosen by a rule, not because it is typical. Each picture has its own display range, so a weak stain can look as bright as a strong one.

For a figure legend

One Z-stack: a slice and its maximum projection. In order: One slice, Maximum projection. Channel: Tubulin. Each image has its own display range (184 to 757; 192 to 1,585). No scale bar: there is no size in micrometres.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

### Also noted (nothing to do for most experiments)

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

## What should I look at first?

6 things to check, the most serious first.

- Give the pixel size: 1 of 12 images has none

- Missing pixel size

- Give the Z step: 1 of 12 Z-stacks has none

- The distance between slices (Z step) differs 4 images

- Neighbouring slices are the same image in 1 Z-stack

- Objects cut by the first or last slice: Cells, 9 of 99

Before you compare conditions: each of these can look like a difference between conditions, or hide one.

Nothing found in: Do the masks belong to these images?

Not checked, or only in part: Are the channels tagged correctly?; Are my repeats and conditions imaged alike?; Is the light even across the image?; Is every image in focus?; Is the signal too bright or cut off?; Which images are unlike the others?; Is any image there twice?

**Details**

what was found | section | images | can look like a difference between conditions

1 | Give the pixel size: 1 of 12 images has none | Were all my images read, with the right size? | - | yes

2 | Missing pixel size | Were all my images read, with the right size? | 1 | yes

3 | Give the Z step: 1 of 12 Z-stacks has none | Are the Z step and time step the same in all imaging units? | 1 | yes

4 | The distance between slices (Z step) differs | Are the Z step and time step the same in all imaging units? | 4 | yes

5 | Neighbouring slices are the same image in 1 Z-stack | Are my Z-stacks complete? | 1 | yes

6 | Objects cut by the first or last slice: Cells, 9 of 99 | Are my objects outlined and whole? | - | yes

7 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

The findings marked “note” need nothing for most experiments.

## Were all my images read, with the right size? ⚠️ Please check

2 things to check. Every image has 160 × 160 pixels (height × width). The pixel size is not known for all. The slices are 1 to 2 µm apart, where it is known (11 of 12).

### What to do

- Give the pixel size: 1 of 12 images has none. Find it in the microscope's settings or in the original files.

- Missing pixel size. If you know the sizes, state them in calibration.csv (the 'calibrate' command), or export these images again with their metadata. If pixels are enough, there is nothing to do.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

### Give the pixel size: 1 of 12 images has none

Without it, nothing in these images can be measured in micrometres. The magnification could still differ between the images.

What to do next

- State it on the notebook's pixel size card, or type: morphobricks-preprocessing calibrate FOLDER --size . XY 0.5 um (with your folder and number).

- Run preprocessing again. No pixel value changes.

### Missing pixel size

- The pixel size (x by y) and the z-step are known for some images but not for others, so it cannot be checked that they match. (DMSO/day1/stack_0.ome.tif)

Recorded by the run as missing_pixel_size.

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

0.5 micrometer | header | 0.5 micrometer | header | 11

not recorded | - | not recorded | - | 1

### Dimensions

stored axes | roles | roles from | planes per image | images

ZYX | ZYX | header | 9 | 12

## Are the channels tagged correctly? ➖ Not checked

Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

This assumes: most wells or dishes are right. Two channels exchanged in the same way everywhere are not seen.

**Details**

condition | biological repeat | well or dish | Tubulin

DMSO | day1 | not described | there, not compared

DMSO | day2 | not described | there, not compared

DMSO | day3 | not described | there, not compared

drug | day1 | not described | there, not compared

drug | day2 | not described | there, not compared

drug | day3 | not described | there, not compared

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

Limits: distance over 3.5 robust deviations and a difference of at least 0.6 log units, references of at least 3 other wells or dishes, robust spread at least 0.2 log units; a swap when two channels of a well or dish look like each other (2 times nearer each other; pairs within 0.5 of each other in strength are not told apart), or one is at distance 1 or less from another channel and 3 times nearer it than its own.

## Are the Z step and time step the same in all imaging units? ⚠️ Please check

2 things to check. Z step: 1 micrometre, 1 micrometre, not recorded, 2 micrometres.

condition | biological repeat | well or dish | images | Z step

DMSO | day1 | not described | 2 | 1 micrometre, not recorded

DMSO | day2 | not described | 2 | 1 micrometre

DMSO | day3 | not described | 2 | 2 micrometres

drug | day1 | not described | 2 | 1 micrometre

drug | day2 | not described | 2 | 1 micrometre

drug | day3 | not described | 2 | 2 micrometres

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

Recorded by the run as different_z_steps.

### Z step

- Z step: 11 of 12 Z-stacks recorded (1 micrometre to 2 micrometres). Images and conditions are compared within 1%; planes are evenly spaced when every distance is within 5% of the mean

- DMSO/day1/stack_0.ome.tif: no Z step recorded

image | slices | Z step | from | spacing

DMSO/day1/stack_0.ome.tif | 9 | not recorded | none | plane positions not recorded

DMSO/day1/stack_3.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

DMSO/day2/stack_1.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

DMSO/day2/stack_4.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

DMSO/day3/stack_2.ome.tif | 9 | 2 micrometres | image metadata | plane positions not recorded

DMSO/day3/stack_5.ome.tif | 9 | 2 micrometres | image metadata | plane positions not recorded

drug/day1/stack_0.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

drug/day1/stack_3.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

drug/day2/stack_1.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

drug/day2/stack_4.ome.tif | 9 | 1 micrometre | image metadata | plane positions not recorded

drug/day3/stack_2.ome.tif | 9 | 2 micrometres | image metadata | plane positions not recorded

drug/day3/stack_5.ome.tif | 9 | 2 micrometres | image metadata | plane positions not recorded

The Z step is read from the image metadata or stated by you, never guessed. Steps within 1% of each other count as the same; images and conditions with different steps are the warning different_z_steps (the run goes on). The slice positions (OME PositionZ) only tell whether the slices are evenly spaced: every distance within 5% of the mean.

## Are my repeats and conditions imaged alike? ➖ Not checked

Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection. Brightness and background were not compared between the conditions: the images are Z-stacks.

This assumes: all repeats were imaged with the same settings. Only then does a difference come from the staining or the biology.

**Details**

### How bright the images of each condition are

condition | pixel size | Z step

DMSO | 0.5 x 0.5 µm, not recorded | 3 different values

drug | 0.5 x 0.5 µm | 1 µm, 2 µm

Settings that differ between images, and the middle image's brightness. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

## Is the light even across the image? ➖ Not checked

Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

This assumes: the sample lies at another place in each image, so that what stays at one place is the light.

**Details**

Not assessed (repeats day1, day2, day3; Tubulin): images kept as Z-stacks are not checked.

## Is every image in focus? ➖ Not checked

Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

This assumes: most images of a repeat are sharp: each is compared with them only. A blur of about 1 pixel, or one that all images share, is mostly missed.

**Details**

No measure of single images was recorded: Z-stacks kept in 3-D have none.

## Is the signal too bright or cut off? ➖ Not checked

Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

- Pixels at 0: not looked for: there are no histograms to read it from.

## Which images are unlike the others? ➖ Not checked

Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

This assumes: most images of a repeat are good. An image is only compared with the others of its condition and repeat.

**Details**

No measure of single images was recorded: Z-stacks kept in 3-D have none.

## Is any image there twice? ➖ Partly checked

Nothing found, but not every check could be made: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

This assumes: the bright spots of two different fields never lie in the same pattern.

## Are my Z-stacks complete? ⚠️ Please check

Neighbouring slices are the same image in 1 Z-stack. 12 Z-stacks, every slice read.

### What to do

- Open the Z-stack in the microscope's software or in Fiji and go through these slices: does the picture change?

- If the slices are copies, depth and volume there are not reliable. Export the images again from the original files, if you have them.

This assumes: the number of slices in the files is that of the microscope.

**Details**

### Neighbouring slices are the same image in 1 Z-stack

In 1 Z-stack, 1 of 8 slices have exactly the pixels of the slice before, all channels counted. Two slices differ at least by the noise of the camera, so one slice is a copy of the other: the focus may not have moved, a program wrote or filled in the slice twice, slices and time points were mixed up when the file was saved, or the file is one of a set and the others were not found. Images without noise, such as simulated or strongly processed ones, can also be alike.

Z-stack | channel | slices like the one before | of | first

DMSO/day2/stack_1.ome.tif | Tubulin | 1 | 8 | slices 5 and 6

Neighbouring slices with exactly the same pixels: in 1 Z-stack. Empty slices, of one single value, are not counted, and neighbouring time points are not compared.

Every slice of every Z-stack was opened in this run, in every channel and at every time point, and all of them could be read. This says that the files open, not that the Z-stacks are complete or good.

No next tool was named for this run, so whether it takes Z-stacks was not checked. Few MorphoBricks tools take Z-stacks; the others refuse a run that holds them.

Z-stack | height × width (pixels) | size of a pixel | slices | Z step | Z step from | time points | channels | slices read | pictures

DMSO/day1/stack_0.ome.tif | 160 × 160 | not known | 9 | not known | - | 1 | 1 | 9 | 2 shown

DMSO/day1/stack_3.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

DMSO/day2/stack_1.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

DMSO/day2/stack_4.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

DMSO/day3/stack_2.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 micrometer | image file | 1 | 1 | 9 | 2 shown

DMSO/day3/stack_5.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 micrometer | image file | 1 | 1 | 9 | 2 shown

drug/day1/stack_0.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

drug/day1/stack_3.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

drug/day2/stack_1.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

drug/day2/stack_4.ome.tif | 160 × 160 | 0.5 µm | 9 | 1 micrometer | image file | 1 | 1 | 9 | 2 shown

drug/day3/stack_2.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 micrometer | image file | 1 | 1 | 9 | 2 shown

drug/day3/stack_5.ome.tif | 160 × 160 | 0.5 µm | 9 | 2 micrometer | image file | 1 | 1 | 9 | 2 shown

### What do the Z-stacks look like?

DMSO/day1/stack_0.ome.tif Tubulin

Tubulin

One slice stack_0.ome.tif · grey range 184 to 757 · no scale bar: pixel size not known · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin

Maximum projection stack_0.ome.tif · grey range 192 to 1,585 · no scale bar: pixel size not known · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

drug/day1/stack_0.ome.tif Tubulin

Tubulin20 µm

One slice stack_0.ome.tif · grey range 184 to 757 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_0.ome.tif · grey range 192 to 1,586 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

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

DMSO/day3/stack_5.ome.tif Tubulin

Tubulin20 µm

One slice stack_5.ome.tif · grey range 185 to 771 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_5.ome.tif · grey range 191 to 1,619 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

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

drug/day2/stack_4.ome.tif Tubulin

Tubulin20 µm

One slice stack_4.ome.tif · grey range 185 to 773 · Slice 5 of 9, channel Tubulin: the middle slice. Masks: Cells. For orientation only.

Tubulin20 µm

Maximum projection stack_4.ome.tif · grey range 191 to 1,622 · Maximum over Z of 9 slices, channel Tubulin. For orientation only: not a result, not used by any step.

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

**Legend: Z-stacks, each by one slice and its maximum projection along Z**

How to read this

To recognise each Z-stack. The maximum projection is the brightest value through all slices. For orientation only: nothing was measured on the pictures, and each has its own display range. Masks are drawn in colour on the slice, not on the maximum projection. Each picture has its own display range, so a weak stain can look as bright as a strong one.

For a figure legend

Z-stacks, each by one slice and its maximum projection along Z. 24 images. Channel: Tubulin. Each image has its own display range. Scale bar, 20 µm; none where the pixel size is not known.

## Do the masks belong to these images? ✅ Nothing to check

Nothing found in 12 of 12 mask files. Look at the outlines yourself: no check says that they are right.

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

Objects cut by the first or last slice: Cells, 9 of 99. The main check of this question could not be made: missing outlines were not looked for in Cells in DMSO (0 of 6 images), drug (0 of 6 images): fewer than 5 images can be used there. An image can be used when it has one slice and one time point, a clear stain, and outlines that follow the stain. Outlines of Cells in the middle image: 9 (0 to 9).

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat.

For a figure legend

Outlines of Cells in each image. Points show individual images, coloured by condition, with the biological repeats side by side. n = 3 biological repeats per condition, with 2 images in each. No statistical test was performed.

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

- Are the channels tagged correctly? Are my repeats and conditions imaged alike? Is the light even across the image? Is every image in focus? Is the signal too bright or cut off? Which images are unlike the others? Not checked: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

- Is any image there twice? Not every check could be made: Z-stacks kept in 3-D have no such check: run it on their maximum projection.

- Are my objects outlined and whole? Not checked: missing outlines were not looked for in Cells in DMSO (0 of 6 images), drug (0 of 6 images): fewer than 5 images can be used there. An image can be used when it has one slice and one time point, a clear stain, and outlines that follow the stain.

Not in this run: Films: this run has none. Tissue: this run has no colour images.

No check looks for: debris, one stain leaking into another channel, seams and empty tiles of stitched images, the exposure and laser or lamp power, and where on the plate an image was taken; blur in only part of an image (a gap between the cells gives the same values).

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

- What a typical image looks like: the pictures are examples chosen by a rule.

- Whether the files changed since: the page shows the run it names at the top.
