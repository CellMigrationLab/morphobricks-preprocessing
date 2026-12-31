# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What is in this experiment?

In short: comparing conditions is an exploration, each condition has one biological repeat; 9 things to look at before you analyse.

- 16 images. Every image has 160 × 160 pixels (height × width). The pixel size is not known for all.

- 2 channels, in the order of the file (as Fiji shows them): 1 DNA, 2 Actin. Elsewhere on this page the order can differ.

- Saturated pixels: at most 5.4 % of an image (field_3.ome.tif, DNA), 100 % of its signal.

condition | biological repeats | images | Cells per image | Nuclei per image | images flagged | outlines

DMSO | 1 | 8 | 9 | 9 | 2 | the outlines of Cells, Nuclei may be wrong in 2 images

drug | 1 | 8 | 3 | 9 | 1 | many Cells may have no outline; the outlines of Cells, Nuclei may be wrong in 1 image

The last column is about the outlines only.

**What was found, and the masks in numbers**

What was found: many Cells may have no outline in drug; 3 images whose outlines may not match; the same image is in two conditions; 1 image or slide file not read; no control is marked; 3 images flagged.

### Masks

- Cells: the image border cuts 34 of 96 outlines (35 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 8 of 144 outlines (6 %).

**How to read this, and what it assumes**

Cells, Nuclei per image: number of outlines in the middle image; in brackets, the lowest and highest image. An object without an outline is not counted. The column on outlines: a condition with “no warning” there can still have a card below on something else, such as its background. Many outlines may be missing where the bright stain covers much more of the image than the outlines. Please check: the bright area is at least 1.5 times the outlined area, and this ratio is at least 1.5 times that of the lowest condition. No warning: under this limit, so a smaller part of the objects can still be without an outline. Not checked: too few images could be used. Images flagged: those far from the others in brightness, saturated, or with little tissue. A copy, or a mask that does not fit, is in the cards below and not counted there.

This assumes: each outline is one object, and every object has one: the numbers are those of the mask files.

## Before you analyse: 9 things to look at

⚠️ Please check1. The same image is in two conditions⚠️ Please check2. Look at 3 images that stand out⚠️ Please check3. The outlines of Cells, Nuclei may not match the image in 3 images may come from 1, 2⚠️ Please check4. Many Cells may have no outline in drug⚠️ Please check5. Saturated signal in 1 image⚠️ Please check6. 1 image or slide file could not be read and is missing from this run (.czi)⚠️ Please check7. Give the pixel size: 2 of 16 images have none⚠️ Please check8. No control is marked. Is DMSO the control?👁️ Look9. Do the masks follow the image?

Before you compare conditions, look at 1 to 7: each can look like a difference between conditions, or hide one.

## What was checked?

Can conditions be compared? Enough biological repeats: no. You can compare Cells, Nuclei or images between conditions, as an exploration. Each condition has one biological repeat, so this cannot show that a difference is reproducible.

Before you compare: 7 of the things to look at can look like a difference between conditions, or hide one. They are named at the end of the list Before you analyse.

Small differences between images: 2 images differ less than 2-fold from the others of the same repeat, or only by a few grey levels: not listed, all in discovery_report.txt.

Uneven light and fixed shadows: Nothing found in what was assessed. With 10 to 29 images in a repeat, only strong uneven light is looked for: a corner more than 30 % darker than the centre (provisional limit). Fixed shadows are not looked for, because a sample that lies in one place looks the same.

Weak signal cut off at 0: none found. In drug/day1/field_4.ome.tif many pixels are 0 but almost none just above it: they look filled in, as outside a mask or around a stitched image, or the background was subtracted before. That is not a warning.

The same image twice: 2 files to look at, of 16 files. Only exact copies of a file are found, not an image saved again by another program.

Not judged in any image: focus, debris, bleed-through of one stain into another channel, and stitching (seams, empty tiles).

### Not checked, or only in part

Are the stains in the right order? ➖ Not checkedno channel could be checked (see the list of what was not checked).How do the biological repeats compare, in numbers? ➖ Not checkednot compared: each condition has one biological repeatWhich images need a look? ⚠️ Please check ➖ Partly checked3 images flaggedCan the mask files be used? ⚠️ Please check ➖ Fit not checked32 of 32 mask files can be opened and match their declared type; in 3 images the outlines may not match. Only your eyes can tell whether outlines fit

⚠️ Please check 1 of 9

## The same image is in two conditions

2 files are exact copies of each other. The same objects are then counted more than once, and where the copies lie in different conditions or repeats, one of them is in the wrong place.

### What to do

- Find out which name is right, and whether another image was lost when the files were copied.

- Put the missing image back or leave the extra copy out, then run preprocessing again.

- DMSO/day1/field_1.ome.tif = drug/day1/field_7.ome.tif (conditions DMSO, drug)

⚠️ Please check 2 of 9

## Look at 3 images that stand out

3 of 16 images are far from the others of the same repeat (2-fold or more, and outside the usual spread of these). 1 has no ratio: a value is 0 or below. The middle brightness is that of the whole image: an image with more stained material is brighter even when all is stained the same. Some images can stand out by chance when nothing is wrong.

### What to do

- Compare the pairs below: out of focus, debris, an empty field, another exposure, or only more or less stained material?

- If an image is faulty, you can leave it out and run preprocessing again. In the notebook: list it under “Exclude images” on the first page. On the command line: whoever runs the program adds --exclude IMAGE to the describe, check and run commands.

- If the difference is real, for example little stained material, keep the image.

shown belowthe others

**Legend: Images flagged as far from the others of their condition and biological repeat**

How to read this

Each bar is one image, the strongest first: how many times brighter or dimmer it is, in the channel where it differs most. Point at a bar to see which. 1 image without a ratio: a value is 0 or below, or both are close to zero.

For a figure legend

Images flagged as far from the others of their condition and biological repeat. Bars show individual images: how many times brighter or dimmer than the median of the other images of the same condition and biological repeat, in the channel and the measure where it is largest; log scale. Orange, images shown below. Full height, 1 image without a ratio (a value is 0 or below, or both are close to zero). Where many pixels are saturated, the difference is at least the one shown. n = 3 of 16 images. No statistical test was performed.

field_4.ome.tif drug, day1 Actin middle brightness: no ratio: a value is 0 or below; also DNA Outlines in this image: Cells: 3 (the others: 3), Nuclei: 9 (the others: 9)

Actin20 µm

this image field_4.ome.tif · Actin · grey range 0 to 1,481

Actin20 µm

a typical one field_0.ome.tif · Actin · grey range 0 to 1,481

field_3.ome.tif DMSO, day1 DNA brightest pixels: at least 19× the others (this image is saturated) Outlines in this image: Cells: 9 (the others: 9), Nuclei: 9 (the others: 9)

DNA20 µm

this image field_3.ome.tif · DNA · grey range 184 to 65,535

DNA

a typical one field_5.ome.tif · DNA · grey range 184 to 65,535 · no scale bar: pixel size not known · dim on the grey range it shares: a weak signal can still look black here

field_2.ome.tif DMSO, day1 DNA brightest pixels: 0.06× the others; also Actin Outlines in this image: Cells: 9 (the others: 9), Nuclei: 9 (the others: 9)

DNA20 µm

this image field_2.ome.tif · DNA · grey range 184 to 3,585 · dim on the grey range it shares: a weak signal can still look black here

DNA

a typical one field_5.ome.tif · DNA · grey range 184 to 3,585 · no scale bar: pixel size not known

**Legend: Images that stand out, each beside a typical one**

How to read this

The two images of a pair have one grey range. Middle brightness: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Orange frame: an image that the card is about.

For a figure legend

Images that stand out, each beside a typical one. Channels: Actin, DNA. In each pair: left, the image that stands out; right, a typical one, with the same display range. Pair 1: drug, day1, Actin, 0 to 1,481; Pair 2: DMSO, day1, DNA, 184 to 65,535; Pair 3: DMSO, day1, DNA, 184 to 3,585. Scale bar, 20 µm; none where the pixel size is not known.

**All 3 images, the strongest first**

image | channels | differs most in | of the others

1 | drug/day1/field_4.ome.tif | Actin, DNA | Actin middle brightness | no ratio: a value is 0 or below

2 | DMSO/day1/field_3.ome.tif | DNA | DNA brightest pixels | at least 19×

3 | DMSO/day1/field_2.ome.tif | Actin, DNA | DNA brightest pixels | 0.06×

⚠️ Please check 3 of 9

## The outlines of Cells, Nuclei may not match the image in 3 images

This may come from another card, at least for what is in brackets. Look there first:

- 1. The same image is in two conditions (drug/day1/field_7.ome.tif)

- 2. Look at 3 images that stand out (DMSO/day1/field_2.ome.tif)

In these images, no channel is clearly brighter or dimmer inside the outlines than outside. In at least half of the other images one is. This is expected where the stain is weak or absent, such as in a negative control or a knock-out. Otherwise the mask file may belong to another image, or be shifted or turned; or most objects may have no outline.

### What to do

- Open the image with its mask: do the outlines lie on the objects, and do most have one? An image without signal, or a copy of another image (see the other cards), comes first: then the mask can be right.

- If not, find the right mask file or segment the image again, then run preprocessing and the mask step again. Measurements made with a wrong mask are wrong.

- If they lie on the objects but many objects have none, correct the segmentation before you count or measure.

- If the outlines are right, for example where the stain is absent or failed, keep the mask.

- DMSO/day1/field_2.ome.tif: Cells. In Actin the average brightness (of a reduced picture) is 200 inside the outlines and 200 outside. In the other 14 images: 1,143 inside and 200 outside.

- DMSO/day1/field_2.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 199 inside the outlines and 199 outside. In the other 13 images: 3,254 inside and 200 outside.

- DMSO/day1/field_6.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 372 inside the outlines and 368 outside. In the other 13 images: 3,254 inside and 200 outside.

- drug/day1/field_7.ome.tif: Cells. In Actin the average brightness (of a reduced picture) is 474 inside the outlines and 421 outside. In the other 14 images: 1,143 inside and 200 outside.

- drug/day1/field_7.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 247 inside the outlines and 373 outside. In the other 13 images: 3,254 inside and 200 outside.

Actin20 µm

DMSO field_2.ome.tif · Cells on Actin · no channel clearly differs inside these outlines · grey range 184 to 215

DNA20 µm

DMSO field_2.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · grey range 184 to 215

DNA20 µm

DMSO field_6.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · grey range 184 to 3,620

Actin20 µm

drug field_7.ome.tif · Cells on Actin · no channel clearly differs inside these outlines · grey range 185 to 1,233

**Legend: Outlines that may not match the image: Cells, Nuclei**

How to read this

Orange frame: an image that the card is about.

For a figure legend

Outlines that may not match the image: Cells, Nuclei. In order: DMSO (Actin, Cells), DMSO (DNA, Nuclei), DMSO (DNA, Nuclei), drug (Actin, Cells). Channels: Actin, DNA. Yellow lines, outlines of Cells. Light blue lines, outlines of Nuclei. Each image has its own display range (184 to 215; 184 to 215; 184 to 3,620; 185 to 1,233). Scale bar, 20 µm.

Seen by comparing the pixels inside and outside the outlines in every channel. It is not a warning of the run and excludes nothing. It needs most masks of a kind to be right: if most were wrong, this page could not see it.

⚠️ Please check 4 of 9

## Many Cells may have no outline in drug

In drug, the bright stain covers much more of the image than the outlines do; in another condition it does not. The number of outlines per image can then be too low in drug, and a difference between conditions can come from the segmentation. Objects without an outline are not measured either, and they can be the unusual ones. The table lists every condition, also those without a warning or not checked.

### What to do

- Open a few images of drug with their masks, and a few of the other conditions: are there objects without an outline?

- Look too at the conditions without a warning whose value is higher than the others': fewer missed objects stay under the limit.

- If objects were missed, correct the segmentation before you count or measure.

- If only objects at the image border have none, they may have been left out on purpose: keep the masks, and remember that the number per image is without them.

- If the objects without an outline are round and very bright, they can be dividing or dying cells. A treatment can make more of them: decide before you count whether they should have an outline.

- If every object has its outline, something else is bright (debris, haze, another structure): keep the masks.

### Bright area divided by outlined area, in the middle image

condition | Cells, on Actin | Nuclei, on DNA | result

DMSO | 1.0 (7 of 8 images) | 1.0 (6 of 8 images) | no warning

drug | 3.0 (7 of 8 images) | 1.0 (7 of 8 images) | please check

About 1: the outlines cover the stain. Please check: the bright area is at least 1.5 times the outlined area, and this ratio is at least 1.5 times that of the lowest condition. No warning: under this limit, so a smaller part of the objects can still be without an outline. In brackets: how many images could be used. The bright area is the part of the image above its own threshold (foreground_fraction in image_qc.csv). Not used: films, Z-stacks, very large images, images in which the stain does not stand out clearly (otsu_separation of 0.65 or less in image_qc.csv), and outlines that do not follow it.

⚠️ Please check 5 of 9

## Saturated signal in 1 image

Many of the brightest pixels are at the highest value the files can hold, so their true brightness is lost. The signal is what is brighter than the image's own threshold; the empty background is left out.

### What to do

- In these images the true brightness of this channel is higher than measured, so comparisons of brightness are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

- If you image again: lower the exposure, the laser power or the detector gain until no pixel is at the highest value.

- DMSO/day1/field_3.ome.tif, DNA: 100 % of the signal, 5.4 % of the whole image

⚠️ Please check 6 of 9

## 1 image or slide file could not be read and is missing from this run (.czi)

Only TIFF, Aperio SVS and OME-Zarr are read. Nothing on this page is about this file.

### What to do

- If it belongs to the experiment, convert it to OME-TIFF or OME-Zarr, with the pixel size, and run preprocessing again.

- If it does not, for example a picture for a talk, nothing needs to be done.

- drug/day1/raw.czi

⚠️ Please check 7 of 9

## Give the pixel size: 2 of 16 images have none

Without it, nothing in these images can be measured in micrometres. Whether all the images show the same area is not known.

### What to do

- Find it in the microscope's settings or in the original files.

- State it on the notebook's pixel size card, or type: morphobricks-preprocessing calibrate FOLDER --size . XY 0.5 um (with your folder and number).

- Run preprocessing again. No pixel value changes.

- Until then, numbers and totals per image may not be comparable: some images may show a larger area than others.

area (µm²) | height × width (µm) | size of a pixel | height × width (pixels) | images | conditions | which images

6,400 | 80 × 80 | 0.5 µm | 160 × 160 | 14 | DMSO, drug | DMSO/day1/field_0.ome.tif, DMSO/day1/field_1.ome.tif, DMSO/day1/field_2.ome.tif, DMSO/day1/field_3.ome.tif, DMSO/day1/field_4.ome.tif, DMSO/day1/field_6.ome.tif and 8 more

not known | not known | not known | 160 × 160 | 2 | DMSO, drug | DMSO/day1/field_5.ome.tif, drug/day1/field_5.ome.tif

⚠️ Please check 8 of 9

## No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

### What to do

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 1), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

👁️ Look 9 of 9

## Do the masks follow the image?

Whether a mask file can be used is checked; whether its outlines fit the image is for you to see.

### What to do

- Look for outlines of Cells, Nuclei that are merged, split, missing or drawn on the background.

- Compare the conditions: an error in one condition only looks like an effect of that condition. If you find errors, correct the masks: they change every measurement.

### Cells

Shown on Actin, where inside and outside the outlines differ most; yellow lines.

Actin20 µm

DMSO field_0.ome.tif · Cells on Actin · grey range 185 to 1,225

Actin20 µm

drug field_0.ome.tif · Cells on Actin · grey range 445 to 1,481

Actin20 µm

drug field_6.ome.tif · Cells on Actin · the image these outlines follow least · grey range 445 to 1,483

**Legend: Cells on the images**

How to read this

The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge.

This assumes: most masks of a type are right: only then can the page point out a wrong one.

For a figure legend

Cells on the images. In order: DMSO, drug, drug. Channel: Actin. Yellow lines, outlines of Cells. Each image has its own display range (185 to 1,225; 445 to 1,481; 445 to 1,483). Scale bar, 20 µm.

### Nuclei

Shown on DNA, where inside and outside the outlines differ most; light blue lines.

DNA20 µm

DMSO field_0.ome.tif · Nuclei on DNA · the image these outlines follow least · grey range 184 to 3,509

**Legend: Nuclei on the images**

How to read this

The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge.

This assumes: most masks of a type are right: only then can the page point out a wrong one.

For a figure legend

Nuclei on the images. Channel: DNA. Light blue lines, outlines of Nuclei. Display range 184 to 3,509. Scale bar, 20 µm.

Images whose outlines may not match are in the card on them. Objects are shown on the middle of the image, regions on the whole image. Each picture has its own display range.

**For image analysts: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Cells | Actin | 98 | 1,129 | 200 | 16

Cells | DNA | 59 | 805 | 252 | 16

Nuclei | DNA | 100 | 3,219 | 200 | 16

Nuclei | Actin | 89 | 1,123 | 426 | 16

Middle values over 16 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

## Is the light even across the image?

Nothing found in what was assessed. With 10 to 29 images in a repeat, only strong uneven light is looked for: a corner more than 30 % darker than the centre (provisional limit). Fixed shadows are not looked for, because a sample that lies in one place looks the same.

repeat | channel | images | darkest corner / centre | shadow: darker by | shadow: share of the image

day1 | DNA | 16 | 1.00 | not judged | -

day1 | Actin | 15 | 1.00 | not judged | -

**How to read this, and what it assumes**

The usual brightness at each place of the image, over all the images of one biological repeat and channel. The sample differs from image to image; dirt and uneven light stay. An observation: no image is corrected or left out. Pixel values are used as stored: a camera offset (the value of an image without light) is not taken off. With an offset, shadows and dark corners look weaker than they are, and can be missed altogether. A shadow in only some images of a repeat looks weaker, or is missed.

This assumes: the sample lies at another place in each image, so that what stays at one place is the light.

## Which images are unlike the others?

3 images flagged.

Actin

dimmer brighter than the middle image of its condition (ends: 2.4× or more)flagged in Actin: 2 images of the 3 in the table at the top

**Legend: Actin: middle brightness of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the middle image of its condition. Grey: about the same. Empty with a dashed line: no ratio. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 8 images in each block of squares. Conditions are not compared with each other.

This assumes: most images of a condition are good, and all of them were taken with the same settings.

For a figure legend

Actin: middle brightness of each image, compared within each condition. Each square is one image. Rows, conditions; blocks, biological repeats. Colour, median of all pixels relative to the median of the images of the condition: blue, lower; red, higher; darkest from 2.4-fold. Black frame, image flagged by any check of this channel or of the whole image. Empty squares, no ratio: no value, a value of 0 or below, or too few grey levels. n = 1 biological repeat per condition, with 8 images in each. No statistical test was performed.

DNA

dimmer brighter than the middle image of its condition (ends: 2.4× or more)flagged in DNA: 3 images

**Legend: DNA: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the middle image of its condition. Grey: about the same. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 8 images in each block of squares. Conditions are not compared with each other.

This assumes: most images of a condition are good, and all of them were taken with the same settings.

For a figure legend

DNA: brightest pixels of each image, compared within each condition. Each square is one image. Rows, conditions; blocks, biological repeats. Colour, 99.8th percentile of all pixels relative to the median of the images of the condition: blue, lower; red, higher; darkest from 2.4-fold. Black frame, image flagged by any check of this channel or of the whole image. n = 1 biological repeat per condition, with 8 images in each. No statistical test was performed.

## What does each channel show?

One example image in each of its channels, in the order of the file.

DNA20 µm

1. DNA field_0.ome.tif · grey range 184 to 3,509

Actin20 µm

2. Actin field_0.ome.tif · grey range 185 to 1,225

**Legend: One image in each of its channels (DMSO)**

How to read this

Each picture has its own display range, so a weak stain can look as bright as a strong one. The image was chosen by a rule, not because it is typical.

For a figure legend

One image in each of its channels (DMSO). In order: 1. DNA, 2. Actin. Each image has its own display range (184 to 3,509; 185 to 1,225). Scale bar, 20 µm.

## All the details

## What was read from the files?

⚠️ Please check

16 images; 2 conditions, 1 biological repeat in each; 11 warnings recorded, besides small differences in 2 images. What to do is in the cards at the top. Pixel size missing for 2 images.

conditions: 2biological repeats: 1technical repeats, all conditions: not describedimages: 16planes: 16channels: 2

The pixel size is missing for 2 of 16 images: without it, nothing can be measured in micrometres. State it on the notebook's pixel size card, or type: morphobricks-preprocessing calibrate FOLDER --size . XY 0.5 um (with your folder and number). Then run preprocessing again.

recorded

Pixel type | uint16

Image type | separate channels

Z projection | not known: this run did not project the images, and does not record whether that was done before

Stored axes | CYX

Channels, in the order of the file | DNA, Actin

Size of the images | Every image has 160 × 160 pixels (height × width). The pixel size is not known for all.

Pixel size of X and Y recorded | 14 of 16 images

Calibration file | none

Experiment folder | images

### Pixel sizes

X | X from | Y | Y from | images

0.5 micrometer | header | 0.5 micrometer | header | 14

not recorded | - | not recorded | - | 2

### Dimensions

stored axes | roles | roles from | planes per image | images

CYX | CYX | header | 1 | 16

### Images per technical repeat

condition | biological repeat | technical repeat | images

DMSO | day1 | not described | 8

drug | day1 | not described | 8

Data (CSV)

Every biological repeat has the number of images the description declares.

### The run's warnings

severity | code | named | message and what to do

warning | non_tiff_file | drug/day1/raw.czi | 1 file is not in a format that is read (TIFF, Aperio SVS or OME-Zarr) and will not be analysed. No action needed if these are not images. Convert images in other formats to TIFF or OME-Zarr to include them.

warning | missing_pixel_size | DMSO/day1/field_5.ome.tif; drug/day1/field_5.ome.tif | The pixel size (x by y) is known for some images but not for others, so it cannot be checked that they match. If you know the sizes, state them in calibration.csv (the 'calibrate' command), or export these images again with their metadata. If pixels are enough, there is nothing to do.

warning | W_AXIS_UNCALIBRATED | DMSO/day1/field_5.ome.tif; drug/day1/field_5.ome.tif | 2 images have no pixel size in a length unit such as micrometres along X and Y (X: 2 images, Y: 2 images). Intensities are not affected, but lengths and areas in these images can only be given in pixels. If you know the size, state it on the notebook's pixel size card, with the calibrate command or in calibration.csv, then run preprocessing again. If pixels are enough, there is nothing to do.

8 warnings of single images or channels are listed further down, under “Are the stains in the right order?” or “Which images need a look?”.

2 images differ less than 2-fold from the others of the same repeat, or only by a few grey levels: not listed, all in discovery_report.txt.

**How to read this, and what it assumes**

What the run recorded about the images: the design, the sizes, the calibration and the channels, and the warnings the run gave. Check that the counts are the experiment you described; a missing or extra image changes every later comparison.

This assumes: the folders say what was done, and the image files hold the right sizes: the design is read from the first, the calibration from the second or from you.

## Are the stains in the right order?

➖ Not checked

No channel could be checked (see the list of what was not checked).

channel ID | declared name | names in the image headers

Actin | none | none in the headers

DNA | none | none in the headers

### Channels by acquisition

condition | biological repeat | technical repeat | channel IDs | header names | images

DMSO | day1 | not described | DNA, Actin | none | 8

drug | day1 | not described | DNA, Actin | none | 8

Recomputed when this page was written, from the recorded histogram table with the run's recorded settings and the same package versions as the run.

### Not compared (4)

condition | biological repeat | technical repeat | channel | why

DMSO | day1 | not described | Actin | fewer than 3 other wells or dishes of its pixel type have this channel

DMSO | day1 | not described | DNA | fewer than 3 other wells or dishes of its pixel type have this channel

drug | day1 | not described | Actin | fewer than 3 other wells or dishes of its pixel type have this channel

drug | day1 | not described | DNA | fewer than 3 other wells or dishes of its pixel type have this channel

Limits: distance over 3.5 robust deviations and a difference of at least 0.6 log units, references of at least 3 other wells or dishes, robust spread at least 0.2 log units; a swap when two channels of a well or dish look like each other (2 times nearer each other; pairs within 0.5 of each other in strength are not told apart), or one is at distance 1 or less from another channel and 3 times nearer it than its own.

**How to read this, and what it assumes**

Channel identity: whether each channel of each well or dish (one technical repeat) looks like the same channel elsewhere, from its typical brightness pattern. This is consistency, not proof of what was imaged: a swap made the same way in every well or dish is not seen. If a channel is flagged, open its images and check the acquisition.

This assumes: most wells or dishes are right.

## How do the biological repeats compare, in numbers?

➖ Not checked

Not compared: each condition has one biological repeat.

Recomputed when this page was written, from the recorded histogram table with the run's recorded settings and the same package versions as the run.

conditions: 2with 2 or more repeats: 0compared (a ratio in at least one measurement): 0differences flagged: 0

Not compared, with one biological repeat: DMSO, drug.

code | channel | named | message and what to do

repeat_shift_not_assessable | Actin | DMSO/day1 | Condition 'DMSO', channel Actin: biological repeats cannot be compared (fewer than 2 biological repeats): only 'day1' has values in this channel. The images of one repeat do not count as repeats. No action is needed to continue. With one biological repeat, a difference between conditions cannot be shown to be reproducible.

repeat_shift_not_assessable | DNA | DMSO/day1 | Condition 'DMSO', channel DNA: biological repeats cannot be compared (fewer than 2 biological repeats): only 'day1' has values in this channel. The images of one repeat do not count as repeats. No action is needed to continue. With one biological repeat, a difference between conditions cannot be shown to be reproducible.

repeat_shift_not_assessable | Actin | drug/day1 | Condition 'drug', channel Actin: biological repeats cannot be compared (fewer than 2 biological repeats): only 'day1' has values in this channel. The images of one repeat do not count as repeats. No action is needed to continue. With one biological repeat, a difference between conditions cannot be shown to be reproducible.

repeat_shift_not_assessable | DNA | drug/day1 | Condition 'drug', channel DNA: biological repeats cannot be compared (fewer than 2 biological repeats): only 'day1' has values in this channel. The images of one repeat do not count as repeats. No action is needed to continue. With one biological repeat, a difference between conditions cannot be shown to be reproducible.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Actin: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. Red circles: images flagged in this channel, in this or another measure.

For a figure legend

Actin: middle brightness of each image. Points show individual images (median of all pixels), coloured by condition, with the biological repeats side by side. Red circles, images flagged in this channel by any check. n = 1 biological repeat per condition, with 8 images in each. No statistical test was performed.

condition | biological repeat | image | middle brightness | brightest pixels | warnings

DMSO | day1 | DMSO/day1/field_0.ome.tif | 202 | 1228 | none

DMSO | day1 | DMSO/day1/field_1.ome.tif | 202 | 1236 | none

DMSO | day1 | DMSO/day1/field_2.ome.tif | 200 | 217 | image_intensity_outlier

DMSO | day1 | DMSO/day1/field_3.ome.tif | 202 | 1208 | none

DMSO | day1 | DMSO/day1/field_4.ome.tif | 202 | 1235 | none

DMSO | day1 | DMSO/day1/field_5.ome.tif | 202 | 1246 | none

DMSO | day1 | DMSO/day1/field_6.ome.tif | 202 | 1257 | none

DMSO | day1 | DMSO/day1/field_7.ome.tif | 202 | 1221 | none

drug | day1 | drug/day1/field_0.ome.tif | 462 | 1484 | none

drug | day1 | drug/day1/field_1.ome.tif | 463 | 1461 | none

drug | day1 | drug/day1/field_2.ome.tif | 462 | 1405 | none

drug | day1 | drug/day1/field_3.ome.tif | 462 | 1449 | none

drug | day1 | drug/day1/field_4.ome.tif | 0 | 946 | image_intensity_outlier

drug | day1 | drug/day1/field_5.ome.tif | 462 | 1500 | none

drug | day1 | drug/day1/field_6.ome.tif | 462 | 1486 | none

drug | day1 | drug/day1/field_7.ome.tif | 202 | 1236 | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 8 | 204800 | 186 | 202 | 1249

drug | day1 | 8 | 204800 | 0 | 460 | 1490

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Actin: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test.

For a figure legend

Actin: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. n = 1 biological repeat per condition. No statistical test was performed.

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. Red circles: images flagged in this channel, in this or another measure.

For a figure legend

DNA: middle brightness of each image. Points show individual images (median of all pixels), coloured by condition, with the biological repeats side by side. Red circles, images flagged in this channel by any check. n = 1 biological repeat per condition, with 8 images in each. No statistical test was performed.

condition | biological repeat | image | middle brightness | brightest pixels | warnings

DMSO | day1 | DMSO/day1/field_0.ome.tif | 200 | 3514 | none

DMSO | day1 | DMSO/day1/field_1.ome.tif | 200 | 3420 | none

DMSO | day1 | DMSO/day1/field_2.ome.tif | 199 | 217 | image_intensity_outlier

DMSO | day1 | DMSO/day1/field_3.ome.tif | 200 | 65535 | image_intensity_outlier, saturated_image, saturated_signal

DMSO | day1 | DMSO/day1/field_4.ome.tif | 200 | 3600 | none

DMSO | day1 | DMSO/day1/field_5.ome.tif | 200 | 3595 | none

DMSO | day1 | DMSO/day1/field_6.ome.tif | 200 | 3628 | none

DMSO | day1 | DMSO/day1/field_7.ome.tif | 200 | 3523 | none

drug | day1 | drug/day1/field_0.ome.tif | 200 | 3470 | none

drug | day1 | drug/day1/field_1.ome.tif | 200 | 3614 | none

drug | day1 | drug/day1/field_2.ome.tif | 200 | 3721 | none

drug | day1 | drug/day1/field_3.ome.tif | 200 | 3458 | none

drug | day1 | drug/day1/field_4.ome.tif | 200 | 3725 | image_intensity_outlier

drug | day1 | drug/day1/field_5.ome.tif | 200 | 3679 | none

drug | day1 | drug/day1/field_6.ome.tif | 200 | 3474 | none

drug | day1 | drug/day1/field_7.ome.tif | 200 | 3420 | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 8 | 204800 | 186 | 200 | 65535

drug | day1 | 8 | 204800 | 186 | 200 | 3687

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test.

For a figure legend

DNA: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 128 intensities at most, so between two of them the true line lies higher. n = 1 biological repeat per condition. No statistical test was performed.

**How to read this, and what it assumes**

The biological repeats of each condition compared with each other: the brightest divided by the dimmest. A difference is something to inspect: this does not say which repeat is unusual, nor why. Conditions are never compared with each other here. Each repeat's value is the mean of its images' values, for the middle brightness and for the brightest pixels (for a stain that covers less than half of an image). Middle brightness: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Flagged from 1.5-fold (the limit set; default 1.5).

This assumes: all repeats were imaged with the same settings. Only then does a difference come from the staining or the biology.

## Which images need a look?

⚠️ Please check ➖ Partly checked

3 images flagged.

Recomputed when this page was written, from the recorded histogram table with the run's recorded settings and the same package versions as the run.

groups (condition, repeat, channel): 4with fewer than 5 images (not compared): 0images flagged: 3with a small difference, not listed: 2notes (checks that could not be made): 3

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

2 images differ less than 2-fold from the others of the same repeat, or only by a few grey levels: not listed, all in discovery_report.txt.

code | channel | named | message and what to do

image_intensity_outlier | Actin | DMSO/day1/field_2.ome.tif | Image DMSO/day1/field_2.ome.tif, channel Actin: its 99.8th percentile 217 is 62.4 robust deviations from 1235, the median of the other 7 images of condition 'DMSO', biological repeat 'day1' (robust deviation 16.3086; limit 3). Look at the image: an image far from the others of its biological repeat may be out of focus, contain debris or bubbles, or have been acquired with other settings. If it is faulty, remove it from the experiment and run the preprocessing brick again; if the difference is real, no action is needed.

image_intensity_outlier | DNA | DMSO/day1/field_2.ome.tif | Image DMSO/day1/field_2.ome.tif, channel DNA: its 99.8th percentile 217 is 31.6 robust deviations from 3595, the median of the other 7 images of condition 'DMSO', biological repeat 'day1' (robust deviation 106.747; limit 3). Look at the image: an image far from the others of its biological repeat may be out of focus, contain debris or bubbles, or have been acquired with other settings. If it is faulty, remove it from the experiment and run the preprocessing brick again; if the difference is real, no action is needed.

image_intensity_outlier | DNA | DMSO/day1/field_3.ome.tif | Image DMSO/day1/field_3.ome.tif, channel DNA: its 99.8th percentile 65535 is 543 robust deviations from 3523, the median of the other 7 images of condition 'DMSO', biological repeat 'day1' (robust deviation 114.16; limit 3). Look at the image: an image far from the others of its biological repeat may be out of focus, contain debris or bubbles, or have been acquired with other settings. If it is faulty, remove it from the experiment and run the preprocessing brick again; if the difference is real, no action is needed.

image_intensity_outlier | Actin | drug/day1/field_4.ome.tif | Image drug/day1/field_4.ome.tif, channel Actin: its median intensity 0 is 4.7 robust deviations from 462, the median of the other 7 images of condition 'drug', biological repeat 'day1' (robust deviation 98.3345, the standard deviation of the others, since their median absolute deviation is 0; limit 3). Look at the image: an image far from the others of its biological repeat may be out of focus, contain debris or bubbles, or have been acquired with other settings. If it is faulty, remove it from the experiment and run the preprocessing brick again; if the difference is real, no action is needed.

image_intensity_outlier | Actin | drug/day1/field_4.ome.tif | Image drug/day1/field_4.ome.tif, channel Actin: its 99.8th percentile 946 is 13.9 robust deviations from 1461, the median of the other 7 images of condition 'drug', biological repeat 'day1' (robust deviation 37.0651; limit 3). Look at the image: an image far from the others of its biological repeat may be out of focus, contain debris or bubbles, or have been acquired with other settings. If it is faulty, remove it from the experiment and run the preprocessing brick again; if the difference is real, no action is needed.

image_intensity_outlier | DNA | drug/day1/field_4.ome.tif | Image drug/day1/field_4.ome.tif, channel DNA: its 99.8th percentile 3725 is 3.14 robust deviations from 3474, the median of the other 7 images of condition 'drug', biological repeat 'day1' (robust deviation 80.0605; limit 3). Look at the image: an image far from the others of its biological repeat may be out of focus, contain debris or bubbles, or have been acquired with other settings. If it is faulty, remove it from the experiment and run the preprocessing brick again; if the difference is real, no action is needed.

saturated_image | DNA | DMSO/day1/field_3.ome.tif | Image DMSO/day1/field_3.ome.tif, channel DNA: 5.41 % of its pixels are at the maximum of its pixel type, 65535 (uint16), above the limit of 1 %. Saturated pixels have lost their true intensity, so intensities in those regions are underestimated. Check the exposure, gain or laser power, and consider excluding the image or its saturated regions from intensity measurements.

saturated_signal | DNA | DMSO/day1/field_3.ome.tif | Image DMSO/day1/field_3.ome.tif, channel DNA: 100 % of its signal is at the highest value the files can hold, above the limit of 5 %. The signal is the pixels above the image's own threshold, 5.41 % of the image; of all its pixels, 5.41 % are saturated. Saturated pixels have lost their true intensity, so this stain is brighter in this image than the values say: keep that in mind when you compare it with others. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge. Next time, a lower exposure or laser power avoids it.

image_outlier_not_assessable | Actin | DMSO/day1/field_2.ome.tif | Condition 'DMSO', biological repeat 'day1', channel Actin: whether 1 of its 8 images is an outlier in their median intensity cannot be assessed (zero spread): for each, the other images all have the same value (median absolute deviation and standard deviation both 0), so there is no spread to measure a distance in. No action is needed if the values are expected to be identical (a blank or clamped channel, or copies of one image). The check needs some spread among the values compared to judge one of them; look at the images named if one of them could differ.

image_outlier_not_assessable | DNA | DMSO/day1/field_2.ome.tif | Condition 'DMSO', biological repeat 'day1', channel DNA: whether 1 of its 8 images is an outlier in their median intensity cannot be assessed (zero spread): for each, the other images all have the same value (median absolute deviation and standard deviation both 0), so there is no spread to measure a distance in. No action is needed if the values are expected to be identical (a blank or clamped channel, or copies of one image). The check needs some spread among the values compared to judge one of them; look at the images named if one of them could differ.

image_outlier_not_assessable | DNA | drug/day1/field_0.ome.tif; drug/day1/field_1.ome.tif; drug/day1/field_2.ome.tif; drug/day1/field_3.ome.tif; drug/day1/field_4.ome.tif; drug/day1/field_5.ome.tif; drug/day1/field_6.ome.tif; drug/day1/field_7.ome.tif | Condition 'drug', biological repeat 'day1', channel DNA: whether 8 of its 8 images are outliers in their median intensity cannot be assessed (zero spread): for each, the other images all have the same value (median absolute deviation and standard deviation both 0), so there is no spread to measure a distance in. No action is needed if the values are expected to be identical (a blank or clamped channel, or copies of one image). The check needs some spread among the values compared to judge one of them; look at the images named if one of them could differ.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

DMSO/day1/field_3.ome.tif | DNA | 5.4 % | 100 % | 5.4 %

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger: the share of the signal, the pixels above the image's own threshold (Otsu). It is not judged where less than 0.1 % of the image is signal. The other 31 of 32 image channels have none. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

channel | highest value | image | pixels at it

Actin | 1,511 | drug/day1/field_5.ome.tif | 1

DNA | 65,535 | DMSO/day1/field_3.ome.tif | 1,386

**How to read this, and what it assumes**

Images far from the other images of their condition and biological repeat, saturated images, images without intensity spread, and channels without finite pixels. A flag is a reason to open the image, not to exclude it: a rare phenotype can look like an outlier.

This assumes: most images of a repeat are good.

## What do the image measures say? (For image analysts)

13 measures of 32 planes: they describe the images, and none is judged.

channel planes: 32metrics: 13

Otsu threshold

Otsu threshold (otsu_threshold, in the image's intensity units): The two-class Otsu threshold of the plane's histogram.

Two-class Otsu always splits, also a histogram with one mode.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu threshold, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 223 | 199 | 226

drug | day1 | 8 | 0 | 482.5 | 3 | 485

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu threshold, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 222.5 | 199 | 224

drug | day1 | 8 | 0 | 223 | 221 | 225

Data of all the measures (CSV)

Otsu separation

Otsu separation (otsu_separation, 0 to 1): Between-class variance at the Otsu threshold over the total variance.

How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu separation, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.992397 | 0.637487 | 0.994823

drug | day1 | 8 | 0 | 0.990866 | 0.984947 | 0.996332

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Otsu separation, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.994973 | 0.6383 | 1

drug | day1 | 8 | 0 | 0.995539 | 0.989163 | 0.997776

Data of all the measures (CSV)

Share above the Otsu threshold

Share above the Otsu threshold (foreground_fraction, 0 to 1): Share of the finite pixels above the Otsu threshold.

Not the area the objects cover: on unimodal noise it is about 0.5.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Share above the Otsu threshold, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.258477 | 0.245273 | 0.504805

drug | day1 | 8 | 0 | 0.254883 | 0.239531 | 0.284609

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Share above the Otsu threshold, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.0533008 | 0.0480469 | 0.495469

drug | day1 | 8 | 0 | 0.0529102 | 0.0481641 | 0.0553516

Data of all the measures (CSV)

Entropy

Entropy (entropy, 0 to 6 bits): Shannon entropy of the histogram regrouped into 64 bins over the plane's own range.

Relative to the plane's own minimum and maximum, so one bright pixel changes it.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Entropy, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 2.28525 | 2.25684 | 4.63407

drug | day1 | 8 | 0 | 2.27657 | 1.63251 | 2.50339

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Entropy, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.445001 | 0.303732 | 4.61991

drug | day1 | 8 | 0 | 0.435471 | 0.408584 | 0.477603

Data of all the measures (CSV)

Normalised variance

Normalised variance (normalized_variance, 0 or more): Variance over the squared mean (the squared coefficient of variation).

Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Normalised variance, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.848272 | 0.000908109 | 0.902076

drug | day1 | 8 | 0 | 0.330111 | 0.314087 | 3.03882

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Normalised variance, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 3.56367 | 0.000892164 | 15.6544

drug | day1 | 8 | 0 | 3.62947 | 3.36388 | 3.75994

Data of all the measures (CSV)

Tenengrad (central differences)

Tenengrad (central differences) (tenengrad, 0 or more): Mean squared central difference in X and Y over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone; not the Sobel Tenengrad. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Tenengrad (central differences), Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.0862195 | 0.000908408 | 0.0961361

drug | day1 | 8 | 0 | 0.0346425 | 0.030655 | 0.318809

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Tenengrad (central differences), DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.695503 | 0.000900852 | 3.01098

drug | day1 | 8 | 0 | 0.705315 | 0.646853 | 0.743405

Data of all the measures (CSV)

Variance of the Laplacian

Variance of the Laplacian (laplacian_variance, 0 or more): Variance of the 4-neighbour Laplacian over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Variance of the Laplacian, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.553424 | 0.0181648 | 0.616851

drug | day1 | 8 | 0 | 0.222186 | 0.195486 | 2.02694

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Variance of the Laplacian, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 4.45712 | 0.0180621 | 19.298

drug | day1 | 8 | 0 | 4.56683 | 4.13813 | 4.8033

Data of all the measures (CSV)

Neighbour correlation at 1 px

Neighbour correlation at 1 px (correlation_1, -1 to 1): Pearson correlation of each pixel with the pixel 1 to the right and 1 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 1 px, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.949333 | -0.000870378 | 0.950434

drug | day1 | 8 | 0 | 0.948261 | 0.946501 | 0.952452

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 1 px, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.904195 | -0.00644574 | 0.905315

drug | day1 | 8 | 0 | 0.902969 | 0.901367 | 0.905315

Data of all the measures (CSV)

Neighbour correlation at 4 px

Neighbour correlation at 4 px (correlation_4, -1 to 1): Pearson correlation of each pixel with the pixel 4 to the right and 4 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 4 px, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.798042 | 0.00157039 | 0.801867

drug | day1 | 8 | 0 | 0.793306 | 0.786607 | 0.810489

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 4 px, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.620899 | 0.000548854 | 0.633858

drug | day1 | 8 | 0 | 0.621934 | 0.61329 | 0.627132

Data of all the measures (CSV)

Neighbour correlation at 16 px

Neighbour correlation at 16 px (correlation_16, -1 to 1): Pearson correlation of each pixel with the pixel 16 to the right and 16 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 16 px, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.221346 | 0.00411865 | 0.247336

drug | day1 | 8 | 0 | 0.225552 | 0.210357 | 0.254336

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Neighbour correlation at 16 px, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | -0.0544621 | -0.0601094 | -0.000907049

drug | day1 | 8 | 0 | -0.0557733 | -0.0594142 | -0.0455444

Data of all the measures (CSV)

Local variance, median tile

Local variance, median tile (local_focus_median, 0 or more): Median over a grid of 8 x 8 tiles of each tile's variance over the squared mean.

Descriptive, best read on dense fields. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, median tile, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.282958 | 0.000903522 | 0.425218

drug | day1 | 8 | 0 | 0.0956267 | 0.0376436 | 0.901104

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, median tile, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.00029643 | 2.72473e-06 | 0.000894777

drug | day1 | 8 | 0 | 0.000293474 | 0.000272158 | 0.000319171

Data of all the measures (CSV)

Local variance, 10th percentile tile

Local variance, 10th percentile tile (local_focus_p10, 0 or more): 10th percentile over the 64 tiles of each tile's variance over the squared mean.

Sensitive to content coverage, especially in sparse fields: it falls with the share of empty tiles as well as with blur, so it is not a direct measure of blur. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, 10th percentile tile, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 7 to 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.000185822 | 0.000163433 | 0.000843881

drug | day1 | 8 | 0 | 7.27612e-05 | 0 | 0.000188234

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Local variance, 10th percentile tile, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. Log scale. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.000263007 | 2.32585e-06 | 0.000808386

drug | day1 | 8 | 0 | 0.000257331 | 0.000242799 | 0.00027855

Data of all the measures (CSV)

Unevenness of tile means

Unevenness of tile means (tile_mean_cv, 0 or more): Standard deviation of the 64 tile means over their mean.

Uneven content or illumination, not illumination alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, Actin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Unevenness of tile means, Actin. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.651982 | 0.00143631 | 0.673741

drug | day1 | 8 | 0 | 0.41646 | 0.392838 | 1.17686

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. The scale covers the values and need not start at 0. Every value is in image_qc.csv, where slices and time points count from 0.

For a figure legend

Unevenness of tile means, DNA. Points show individual planes, coloured by condition, with the biological repeats side by side. n = 1 biological repeat per condition, with 8 planes in each. No statistical test was performed.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.932457 | 0.00117553 | 1.81874

drug | day1 | 8 | 0 | 0.887218 | 0.767442 | 0.944369

Data of all the measures (CSV)

**How to read this, and what it assumes**

Measures of how each image looks, recorded in image_qc.csv: one value for each plane (one channel of one slice at one time point). These measures leave no image out. Two of them are also used to look for missing outlines: the Otsu separation and the share above the Otsu threshold. A blank value is shown as blank with the recorded reason, never as zero.

This assumes: the images you compare have the same pixel size, camera and settings: these change most of the measures.

## Can the mask files be used?

⚠️ Please check ➖ Fit not checked

32 of 32 mask files can be opened and match their declared type; in 3 images the outlines may not match. Only your eyes can tell whether outlines fit.

files: 32checked: 32

mask | source type | representation | images with a file

Cells | Cells | instances | 16 of 16

Nuclei | Nuclei | instances | 16 of 16

**Show the table: 32 rows, with mask, file, image, state, why**

mask | file | image | state | why

Cells | Cells/DMSO/day1/field_0.ome.tif | DMSO/day1/field_0.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_1.ome.tif | DMSO/day1/field_1.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_2.ome.tif | DMSO/day1/field_2.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_3.ome.tif | DMSO/day1/field_3.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_4.ome.tif | DMSO/day1/field_4.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_5.ome.tif | DMSO/day1/field_5.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_6.ome.tif | DMSO/day1/field_6.ome.tif | checked | none

Cells | Cells/DMSO/day1/field_7.ome.tif | DMSO/day1/field_7.ome.tif | checked | none

Cells | Cells/drug/day1/field_0.ome.tif | drug/day1/field_0.ome.tif | checked | none

Cells | Cells/drug/day1/field_1.ome.tif | drug/day1/field_1.ome.tif | checked | none

Cells | Cells/drug/day1/field_2.ome.tif | drug/day1/field_2.ome.tif | checked | none

Cells | Cells/drug/day1/field_3.ome.tif | drug/day1/field_3.ome.tif | checked | none

Cells | Cells/drug/day1/field_4.ome.tif | drug/day1/field_4.ome.tif | checked | none

Cells | Cells/drug/day1/field_5.ome.tif | drug/day1/field_5.ome.tif | checked | none

Cells | Cells/drug/day1/field_6.ome.tif | drug/day1/field_6.ome.tif | checked | none

Cells | Cells/drug/day1/field_7.ome.tif | drug/day1/field_7.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_0.ome.tif | DMSO/day1/field_0.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_1.ome.tif | DMSO/day1/field_1.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_2.ome.tif | DMSO/day1/field_2.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_3.ome.tif | DMSO/day1/field_3.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_4.ome.tif | DMSO/day1/field_4.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_5.ome.tif | DMSO/day1/field_5.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_6.ome.tif | DMSO/day1/field_6.ome.tif | checked | none

Nuclei | Nuclei/DMSO/day1/field_7.ome.tif | DMSO/day1/field_7.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_0.ome.tif | drug/day1/field_0.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_1.ome.tif | drug/day1/field_1.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_2.ome.tif | drug/day1/field_2.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_3.ome.tif | drug/day1/field_3.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_4.ome.tif | drug/day1/field_4.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_5.ome.tif | drug/day1/field_5.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_6.ome.tif | drug/day1/field_6.ome.tif | checked | none

Nuclei | Nuclei/drug/day1/field_7.ome.tif | drug/day1/field_7.ome.tif | checked | none

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

### Outlines per image

- Cells: whole outlines in the middle image: DMSO 5, drug 2 (single images: 1 to 8); in the middle image the border cuts 33 % of them

- Nuclei: whole outlines in the middle image: DMSO 9, drug about 8 (single images: 7 to 9); the image border cuts some outlines, but usually none in an image

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

### Suggested relationships

Computed by the mask step from the mask files the run recorded: the same paths, types, images and axes, with the fingerprints bound when their headers were read. Written to mask_relationships.json, SHA-256 CHECKSUM.

Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 16 | 96 | 1

Nuclei | instances | one object per label | 16 | 144 | 1

Relationships found

None: no mask type is inside or grouped by another.

Hierarchy (direct parents only) Cells Nuclei

Thresholds: the defaults.

Suggestions from overlap evidence, not established biological relationships.

**How to read this, and what it assumes**

Whether each mask file opens and holds what you declared: outlines with one number per object, tissue or not, or parts numbered by their object. Whether the outlines fit the image is not checked.

This assumes: each mask file has the name of its own image: the names pair them.

## What does each condition hold?

2 conditions, 1 biological repeat in each.

Can conditions be compared? Enough biological repeats: no. You can compare Cells, Nuclei or images between conditions, as an exploration. Each condition has one biological repeat, so this cannot show that a difference is reproducible.

condition | compared with | biological repeats | technical repeats | images | planes | channels

DMSO | none | 1 | not described | 8 | 8 | Actin, DNA

drug | none | 1 | not described | 8 | 8 | Actin, DNA

The biological repeat is what counts: more images of the same repeat do not add a repeat. You can still compare Cells, Nuclei or images between conditions, as an exploration.

### How bright the images of each condition are

condition | pixel size | Actin: middle brightness | Actin: brightest pixels | DNA: middle brightness | DNA: brightest pixels

DMSO | 0.5 x 0.5 µm, not recorded | 202 | 1,232 | 200 | 3,559

drug | 0.5 x 0.5 µm, not recorded | 462 | 1,455 | 200 | 3,544

Settings that differ between images, and the middle image's brightness. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

### Intensity of each repeat, by condition

Actin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Actin: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another.

For a figure legend

Actin: intensity of all pixels together. Each point is one biological repeat: median of all pixels, its images taken together; coloured by condition. n = 1 biological repeat per condition. No statistical test was performed.

condition | biological repeats | planes | lowest median | highest

DMSO | 1 | 8 | 202 | 202

drug | 1 | 8 | 460 | 460

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: DNA: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another.

For a figure legend

DNA: intensity of all pixels together. Each point is one biological repeat: median of all pixels, its images taken together; coloured by condition. n = 1 biological repeat per condition. No statistical test was performed.

condition | biological repeats | planes | lowest median | highest

DMSO | 1 | 8 | 200 | 200

drug | 1 | 8 | 200 | 200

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
