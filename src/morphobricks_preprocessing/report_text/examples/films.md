# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the run. Your images were not changed. The page works without internet.

## What did I image?

- 6 images: 2 conditions, 3 biological repeats in each.

- Every image is a film: 12 time points.

- 1 channel: Tubulin.

- No control is marked. Is DMSO the control?

condition | day1 | day2 | day3 | all images

DMSO | 1 | 1 | 1 | 3

drug | 1 | 1 | 1 | 3

Tubulin20 µm

Tubulin film.ome.tif · time point 1 · grey range 185 to 2,012

**Legend: Representative image of the DMSO condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat day3.

For a figure legend

Representative image of the DMSO condition. [Sample, staining] was imaged using [microscope, objective]. The Tubulin channel is displayed. Shown: time point 1. The intensity display range is 185 to 2,012. Scale bar: 20 µm. Film selected from 3 films, three biological repeats.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

### Also noted

### No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 5, Design, “Compared against”), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

The time points of one film belong together: they are neither repeats nor separate images, so count the film once.

condition | compared with | biological repeats | wells or dishes | images

DMSO | none | 3 | not described | 3

drug | none | 3 | not described | 3

### Images per technical repeat

condition | biological repeat | technical repeat | images

DMSO | day1 | not described | 1

DMSO | day2 | not described | 1

DMSO | day3 | not described | 1

drug | day1 | not described | 1

drug | day2 | not described | 1

drug | day3 | not described | 1

Data (CSV)

Every biological repeat has the number of images the description declares.

The folders were confirmed as biological repeats on 2026-01-01.

### Representative image of each condition

Tubulin20 µm

DMSO film.ome.tif · Tubulin · time point 1 · grey range 185 to 2,012

Tubulin20 µm

drug film.ome.tif · Tubulin · time point 1 · grey range 184 to 1,862

**Legend: Representative image of each condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

Representative image of each condition. The Tubulin channel is displayed. Images are displayed in this order: DMSO, drug. Shown: time point 1. The intensity display range was adjusted for each image (185 to 2,012; 184 to 1,862). Scale bar: 20 µm.

## What should I look at first?

- 3 things to check, the most serious first.

- The time between time points is not recorded in any of the films

- 1 time point darker than the one before and after, in 1 film

- 1 of 6 films gets steadily dimmer, 2-fold or more

- Before you compare conditions: 2 of these can look like a difference between conditions, or hide one.

- 2 of 6 images are named by a check of single images or masks. The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size; a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; an image with too many saturated pixels, and a weak signal cut off at 0

- Not checked, or only in part: Are the repeats of each condition alike?; Is the light even across the image?; Is every image in focus?; Which images are unlike the others?; Is any image there twice?

**Details**

what was found | section | images | can look like a difference between conditions

1 | The time between time points is not recorded in any of the films | Are the Z step and time step the same in all imaging units? | - | no

2 | 1 time point darker than the one before and after, in 1 film | Are my films good from start to end? | 1 | yes

3 | 1 of 6 films gets steadily dimmer, 2-fold or more | Are my films good from start to end? | 1 | yes

4 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

The findings marked “note” are facts to know, not faults.

## Were all my images read, with the right size? ✅ Nothing found

- Looked for and not found: an image file that cannot be read, and a difference in image size or pixel size (6 of 6 images).

- Every image has 160 × 160 pixels (height × width). One pixel is 0.5 µm, so each shows 80 × 80 µm.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

recorded

Pixel type | uint16

Image type | one channel per image

Z projection | not known: this run did not project the images, and does not record whether that was done before

Stored axes | TYX

Channels, in the order of the file | Tubulin

Size of the images | Every image has 160 × 160 pixels (height × width). One pixel is 0.5 µm, so each shows 80 × 80 µm.

Pixel size of X and Y recorded | 6 of 6 images

Calibration file | none

Experiment folder | images

### Pixel sizes

X | X from | Y | Y from | images

0.5 µm | header | 0.5 µm | header | 6

### Dimensions

stored axes | roles | roles from | planes per image | images

TYX | TYX | header | 12 | 6

channel ID | declared name | names in the image headers

Tubulin | none | none in the headers

### Channels of the files, in stored order

condition | biological repeat | technical repeat | channel IDs | header names | images

DMSO | day1 | not described | Tubulin | none | 1

DMSO | day2 | not described | Tubulin | none | 1

DMSO | day3 | not described | Tubulin | none | 1

drug | day1 | not described | Tubulin | none | 1

drug | day2 | not described | Tubulin | none | 1

drug | day3 | not described | Tubulin | none | 1

## Are the Z step and time step the same in all imaging units? ⚠️ Please check

- The time between time points is not recorded in any of the films.

- Time step: not recorded.

condition | biological repeat | well or dish | images | time step

DMSO | day1 | not described | 1 | not recorded

DMSO | day2 | not described | 1 | not recorded

DMSO | day3 | not described | 1 | not recorded

drug | day1 | not described | 1 | not recorded

drug | day2 | not described | 1 | not recorded

drug | day3 | not described | 1 | not recorded

### What to do

- Find it in the microscope's settings, and check that it was the same in every film.

- Export the films again with their metadata (OME TimeIncrement or ImageJ finterval), then run preprocessing again.

This assumes: the steps written in the files are those of the microscope.

**Details**

### The time between time points is not recorded in any of the films

Without it, no speed or rate can be given in units of time.

### Time between frames

- Time between frames: 0 of 6 time series recorded. Images and conditions are compared within 1%; frames are regular when every step is within 5% of the mean step

- DMSO/day1/film.ome.tif: no time between frames recorded

- DMSO/day2/film.ome.tif: no time between frames recorded

- DMSO/day3/film.ome.tif: no time between frames recorded

- drug/day1/film.ome.tif: no time between frames recorded

- drug/day2/film.ome.tif: no time between frames recorded

- drug/day3/film.ome.tif: no time between frames recorded

image | frames | time between frames | from

DMSO/day1/film.ome.tif | 12 | not recorded | no time step in the image metadata

DMSO/day2/film.ome.tif | 12 | not recorded | no time step in the image metadata

DMSO/day3/film.ome.tif | 12 | not recorded | no time step in the image metadata

drug/day1/film.ome.tif | 12 | not recorded | no time step in the image metadata

drug/day2/film.ome.tif | 12 | not recorded | no time step in the image metadata

drug/day3/film.ome.tif | 12 | not recorded | no time step in the image metadata

Read from the image metadata, never guessed. Times within 1% of each other count as the same; different times give a warning, and the run goes on. An image without a recorded time is not compared; when only some images record one, this gives a warning. Frames are regular when every step is within 5% of the mean step.

## Are the repeats of each condition alike? ➖ Partly checked

- Each biological repeat is compared with the other repeats of the same condition.

- Looked for and not found: a large difference in intensity between the repeats of a condition (6 of 6 images).

- The largest difference between the repeats of a condition is 1.1-fold (Tubulin, DMSO).

- Not assessed: the focus of the repeats (films have no such check); the exposure, the laser or lamp power and the gain (they are not read from the files).

Tubulin

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the Tubulin channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the Tubulin channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal intensity does not prove it. Only then does a difference come from the staining or the biology.

**Details**

Tubulin

**Legend: Measures of the Tubulin channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: day1, day2, day3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Not every image has a value of: focus. No statistical test was performed.

For a figure legend

Measures of the Tubulin channel in each biological repeat. Each dot represents one film (n = 1 film per repeat, three biological repeats). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: day1, day2, day3). The black lines indicate the mean of each repeat.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 12 | 307200 | 186 | 202 | 2093

DMSO | day2 | 12 | 307200 | 186 | 202 | 1907

DMSO | day3 | 12 | 307200 | 186 | 202 | 2001

drug | day1 | 12 | 307200 | 186 | 202 | 2083

drug | day2 | 12 | 307200 | 186 | 202 | 1907

drug | day3 | 12 | 307200 | 186 | 202 | 2002

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the Tubulin channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the Tubulin channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 128 intensities are drawn for each line.

Each repeat's value is the mean of its images' values, for the median intensity and for the brightest pixels (for a stain that covers less than half of an image). Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

The focus of the repeats was not judged everywhere: films have no such check.

**Dig into the numbers: every comparison of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats of each condition, in each channel**

How to read this

Each square is one condition and channel: the repeat with the highest intensity divided by the one with the lowest, in the median intensity or the brightest pixels, whichever differs more. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition, in each channel. The highest mean of a biological repeat was divided by the lowest; the mean of a repeat is that of its images (median of the pixel intensities or 99.8th percentile of the pixel intensities, whichever differs more). The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold (three biological repeats per condition). Ratios in bold were flagged by a check (from 1.5-fold).

**Every comparison**

condition | channel | measurement | fold | lowest | highest | flagged

DMSO | Tubulin | brightest pixels | 1.1 | day2 (1,907) | day1 (2,093) | no

drug | Tubulin | brightest pixels | 1.09 | day2 (1,907) | day1 (2,083) | no

DMSO | Tubulin | median intensity | 1 | day1 (202) | day1 (202) | no

drug | Tubulin | median intensity | 1 | day1 (202) | day1 (202) | no

## Do the conditions differ within a repeat? To know

- DMSO is divided by drug in each biological repeat.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions (6 of 6 images).

- The largest difference in intensity is 1× (Tubulin, brightest pixels: DMSO ÷ drug in day1). It is shown, not judged.

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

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

condition | Tubulin: median intensity | Tubulin: brightest pixels

DMSO | 202 | 2,001

drug | 202 | 2,002

The intensity is the median of the images of the condition. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

**Dig into the numbers: the intensity of each repeat, by condition**

Tubulin

**Legend: Intensity of the Tubulin channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: day1, day2, day3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the Tubulin channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: day1, day2, day3).

condition | biological repeats | planes | lowest median | highest

DMSO | 3 | 36 | 202 | 202

drug | 3 | 36 | 202 | 202

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

## Is the light even across the image? ➖ Not checked

- Not assessed: this question (fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light).

**Details**

Not assessed (repeats day1, day2, day3; Tubulin): fewer than 10 images in a biological repeat; with so few, a sample that happens to lie in one place looks like uneven light.

## Is every image in focus? ➖ Not checked

- Not assessed: this question (films have no such check).

**Details**

**Dig into the numbers: sharpness of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Normalised variance

Normalised variance (normalized_variance, 0 or more): Variance over the squared mean (the squared coefficient of variation).

Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale. The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 1.2548 | 1.23511 | 1.2907

DMSO | day2 | 12 | 0 | 1.25744 | 0.0154332 | 1.30104

DMSO | day3 | 12 | 0 | 1.27704 | 1.2475 | 1.31124

drug | day1 | 12 | 0 | 1.23229 | 1.208 | 1.26744

drug | day2 | 12 | 0 | 1.27756 | 1.21939 | 1.31379

drug | day3 | 12 | 0 | 0.887663 | 0.378681 | 1.27997

Data of all the measures (CSV)

Tenengrad (central differences)

Tenengrad (central differences) (tenengrad, 0 or more): Mean squared central difference in X and Y over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone; not the Sobel Tenengrad. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale. The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.13571 | 0.12944 | 0.141069

DMSO | day2 | 12 | 0 | 0.130378 | 0.00228715 | 0.134796

DMSO | day3 | 12 | 0 | 0.138612 | 0.134142 | 0.140696

drug | day1 | 12 | 0 | 0.134206 | 0.131886 | 0.137841

drug | day2 | 12 | 0 | 0.134055 | 0.128639 | 0.13804

drug | day3 | 12 | 0 | 0.0955042 | 0.0412943 | 0.129018

Data of all the measures (CSV)

Variance of the Laplacian

Variance of the Laplacian (laplacian_variance, 0 or more): Variance of the 4-neighbour Laplacian over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale. The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.847933 | 0.827608 | 0.878565

DMSO | day2 | 12 | 0 | 0.818181 | 0.0248482 | 0.847654

DMSO | day3 | 12 | 0 | 0.882666 | 0.852401 | 0.895518

drug | day1 | 12 | 0 | 0.848768 | 0.837136 | 0.870906

drug | day2 | 12 | 0 | 0.849974 | 0.817588 | 0.876986

drug | day3 | 12 | 0 | 0.606476 | 0.267254 | 0.830855

Data of all the measures (CSV)

Neighbour correlation at 1 px

Neighbour correlation at 1 px (correlation_1, -1 to 1): Pearson correlation of each pixel with the pixel 1 to the right and 1 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.945533 | 0.945244 | 0.948759

DMSO | day2 | 12 | 0 | 0.948183 | 0.901393 | 0.950528

DMSO | day3 | 12 | 0 | 0.946297 | 0.945893 | 0.946831

drug | day1 | 12 | 0 | 0.945743 | 0.945 | 0.947012

drug | day2 | 12 | 0 | 0.947487 | 0.946991 | 0.948002

drug | day3 | 12 | 0 | 0.945885 | 0.944852 | 0.949477

Data of all the measures (CSV)

Neighbour correlation at 4 px

Neighbour correlation at 4 px (correlation_4, -1 to 1): Pearson correlation of each pixel with the pixel 4 to the right and 4 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.783394 | 0.780497 | 0.795808

DMSO | day2 | 12 | 0 | 0.792296 | 0.752784 | 0.801373

DMSO | day3 | 12 | 0 | 0.785564 | 0.783093 | 0.788273

drug | day1 | 12 | 0 | 0.782458 | 0.779857 | 0.787732

drug | day2 | 12 | 0 | 0.790581 | 0.786884 | 0.792847

drug | day3 | 12 | 0 | 0.784194 | 0.781263 | 0.799977

Data of all the measures (CSV)

Neighbour correlation at 16 px

Neighbour correlation at 16 px (correlation_16, -1 to 1): Pearson correlation of each pixel with the pixel 16 to the right and 16 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.226725 | 0.205143 | 0.25054

DMSO | day2 | 12 | 0 | 0.221779 | 0.212085 | 0.235526

DMSO | day3 | 12 | 0 | 0.180727 | 0.170125 | 0.194014

drug | day1 | 12 | 0 | 0.186369 | 0.176183 | 0.195184

drug | day2 | 12 | 0 | 0.215811 | 0.204792 | 0.222079

drug | day3 | 12 | 0 | 0.238175 | 0.209917 | 0.265623

Data of all the measures (CSV)

Local variance, median tile

Local variance, median tile (local_focus_median, 0 or more): Median over a grid of 8 x 8 tiles of each tile's variance over the squared mean.

Descriptive, best read on dense fields. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale. The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.471404 | 0.39452 | 0.58583

DMSO | day2 | 12 | 0 | 0.443667 | 0.00539266 | 0.589196

DMSO | day3 | 12 | 0 | 0.472628 | 0.315135 | 0.669525

drug | day1 | 12 | 0 | 0.557868 | 0.384619 | 0.648944

drug | day2 | 12 | 0 | 0.419872 | 0.311897 | 0.543087

drug | day3 | 12 | 0 | 0.36377 | 0.214951 | 0.538921

Data of all the measures (CSV)

Local variance, 10th percentile tile

Local variance, 10th percentile tile (local_focus_p10, 0 or more): 10th percentile over the 64 tiles of each tile's variance over the squared mean.

Sensitive to content coverage, especially in sparse fields: it falls with the share of empty tiles as well as with blur, so it is not a direct measure of blur. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). Values are displayed on a logarithmic scale. The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.000100028 | 9.53696e-05 | 0.000105802

DMSO | day2 | 12 | 0 | 0.000105297 | 9.8491e-05 | 0.000744921

DMSO | day3 | 12 | 0 | 0.000104491 | 9.84029e-05 | 0.000111414

drug | day1 | 12 | 0 | 9.65411e-05 | 9.12299e-05 | 0.000104128

drug | day2 | 12 | 0 | 0.000106979 | 9.99216e-05 | 0.000112961

drug | day3 | 12 | 0 | 0.000175946 | 0.000100295 | 0.000350776

Data of all the measures (CSV)

Unevenness of tile means

Unevenness of tile means (tile_mean_cv, 0 or more): Standard deviation of the 64 tile means over their mean.

Uneven content or illumination, not illumination alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.783552 | 0.753339 | 0.811687

DMSO | day2 | 12 | 0 | 0.801418 | 0.0871004 | 0.816676

DMSO | day3 | 12 | 0 | 0.785493 | 0.761287 | 0.795333

drug | day1 | 12 | 0 | 0.769742 | 0.763535 | 0.795496

drug | day2 | 12 | 0 | 0.801676 | 0.772897 | 0.831112

drug | day3 | 12 | 0 | 0.634658 | 0.402246 | 0.77492

Data of all the measures (CSV)

## Is the signal too bright or cut off? ✅ Nothing found

- Looked for and not found: an image with too many saturated pixels, and a weak signal cut off at 0 (6 of 6 images).

- No pixel is at the highest value. Highest value: Tubulin 2,120 of the 65,535 the files can hold.

- Not assessed: whether the signal is too weak.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

- Pixels at 0: none found.

### Saturated pixels in every image

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger. None of the 6 image channels has one. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

channel | highest value | image | pixels at it

Tubulin | 2,120 | DMSO/day1/film.ome.tif | 1

## Which images are unlike the others? ➖ Not checked

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

Tubulin

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: Tubulin: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 1 image in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

Tubulin: median intensity of each image, compared within each condition. Each square represents one film, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the pixel intensities relative to the median of the films of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 1 film per repeat, three biological repeats).

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

**Dig into the numbers: other measures of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Otsu threshold

Otsu threshold (otsu_threshold, in the image's intensity units): The two-class Otsu threshold of the plane's histogram.

Two-class Otsu always splits, also a histogram with one mode.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 223.5 | 221 | 229

DMSO | day2 | 12 | 0 | 223 | 222 | 228

DMSO | day3 | 12 | 0 | 223 | 221 | 227

drug | day1 | 12 | 0 | 223 | 221 | 229

drug | day2 | 12 | 0 | 224 | 221 | 226

drug | day3 | 12 | 0 | 223 | 221 | 227

Data of all the measures (CSV)

Otsu separation

Otsu separation (otsu_separation, 0 to 1): Between-class variance at the Otsu threshold over the total variance.

How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.992838 | 0.978874 | 0.996965

DMSO | day2 | 12 | 0 | 0.993291 | 0.94438 | 0.997428

DMSO | day3 | 12 | 0 | 0.995442 | 0.989804 | 0.997307

drug | day1 | 12 | 0 | 0.99294 | 0.979351 | 0.996825

drug | day2 | 12 | 0 | 0.993757 | 0.990537 | 0.9972

drug | day3 | 12 | 0 | 0.994908 | 0.989236 | 0.996756

Data of all the measures (CSV)

Share above the Otsu threshold

Share above the Otsu threshold (foreground_fraction, 0 to 1): Share of the finite pixels above the Otsu threshold.

Not the area the objects cover: on unimodal noise it is about 0.5.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 0.260039 | 0.260039 | 0.260039

DMSO | day2 | 12 | 0 | 0.253984 | 0.253945 | 0.253984

DMSO | day3 | 12 | 0 | 0.252617 | 0.252617 | 0.252617

drug | day1 | 12 | 0 | 0.267227 | 0.267227 | 0.267227

drug | day2 | 12 | 0 | 0.250078 | 0.250078 | 0.250078

drug | day3 | 12 | 0 | 0.256641 | 0.256641 | 0.256641

Data of all the measures (CSV)

Entropy

Entropy (entropy, 0 to 6 bits): Shannon entropy of the histogram regrouped into 64 bins over the plane's own range.

Relative to the plane's own minimum and maximum, so one bright pixel changes it.

Tubulin

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, Tubulin**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, Tubulin. Each dot represents one plane. Colours indicate the conditions (n = 12 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: day1, day2, day3). The planes are the time points or slices of 6 images.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 12 | 0 | 2.27319 | 2.0005 | 2.47821

DMSO | day2 | 12 | 0 | 2.26054 | 2.1143 | 4.66424

DMSO | day3 | 12 | 0 | 2.25488 | 2.0783 | 2.39945

drug | day1 | 12 | 0 | 2.35526 | 2.03162 | 2.46662

drug | day2 | 12 | 0 | 2.24968 | 2.08879 | 2.40539

drug | day3 | 12 | 0 | 2.37788 | 2.13987 | 2.93409

Data of all the measures (CSV)

## Is any image there twice? ➖ Partly checked

- Looked for and not found: the same file twice.

- Not assessed: the same pixels twice, and the same field twice (films have no such check).

## Are my films good from start to end? ⚠️ Please check

- 1 time point darker than the one before and after, in 1 film.

- 1 of 6 films gets steadily dimmer, 2-fold or more.

- The largest change: the brightest pixels of Tubulin rise 7× in DMSO/day2/film.ome.tif, from 276 at time point 7 to 1,920 at time point 12.

- Not assessed: the focus over time.

Tubulin over time1: DMSO/day2/film.ome.tif; 2: drug/day3/film.ome.tifthe other films

**Legend: Intensity of the Tubulin channel over time**

How to read this

Each line is one film: the brightest pixels (the 99.8th percentile) at each time point. Point at a line to see which film it is. No statistical test was performed.

For a figure legend

Intensity of the Tubulin channel over time. Each line represents one film: the 99.8th percentile of the pixel intensities is plotted for each time point. Orange lines indicate films named by a check; grey lines indicate the others (n = 6 films).

### What to do

- 1 time point darker than the one before and after, in 1 film. Open the film at this time point and at the ones before and after it: is it empty, dark in some slices only, or shifted?

- 1 of 6 films gets steadily dimmer, 2-fold or more. Look up when the dye was added, and whether the light or the exposure was changed during the film.

At the microscope: check the shutter, the lamp or laser, and the focus.

This assumes: the light and the exposure stayed the same through each film, and what moves together is the picture and not the biology.

**Details**

### 1 time point darker than the one before and after, in 1 film

The light, the shutter or the focus may have failed there, or the sample was moved. It can also be real: look before you decide.

What to do next

- If it is faulty, you can leave this time point out of what you measure over time.

- Look at the other time points too: this check sees only the brightest pixels of each.

- If the image is good, keep it.

film | channel | time point | brightest pixels | before | after | of its darker neighbour

DMSO/day2/film.ome.tif | Tubulin | 7 | 276 | 1,809 | 1,720 | 16 %

Named when the brightest pixels are below 85 % of both neighbours and the drop is at least 5 times the usual step of the film. These limits are provisional. Not found by this check: two dark time points in a row, a dark first or last time point, a blurred one, and any in a film of fewer than 9 time points. Play each film.

### 1 of 6 films gets steadily dimmer, 2-fold or more

A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. The images cannot say which it is.

What to do next

- Compare shapes and positions rather than brightness, also at one time point: a dye can enter faster in one film or condition than in another.

- If a film gets dimmer, think of bleaching first: do the films of the other conditions, taken with the same light, fade too? Next time use less light, a shorter exposure or fewer time points.

- If a dye was still entering, let it settle before the first image next time.

film | channel | first time points | last time points | change | how much

drug/day3/film.ome.tif | Tubulin | 1,763 | 830 | dimmer | 2.1×

The median of the brightest pixels in the first 3 and the last 3 time points, the camera's offset and the background included. Named from 2-fold, when the brightness goes the same way through the film (rank correlation with time of 0.85 or more). These limits are provisional.

### Does the picture stay in place?

How far the picture moves

**Legend: Displacement of the image in each film**

How to read this

Each line is one film. A line that climbs is a picture that slides away; a line that jumps, one that was pushed. Point at a line to see which film it is. No statistical test was performed.

For a figure legend

Displacement of the image in each film. Each line represents one film: the distance from the first time point is plotted for each time point, in % of the side of the image, in the channel that moves least. Orange lines indicate films named by a check; grey lines indicate the others (n = 6 films).

Each film is shown by its first, middle and last time point, with one grey range. Look for a time point that is dark, blurred, shifted or empty, and for a signal that fades or grows. The pictures are small and show three time points only, and only brightness and movement were checked over time: play each film from start to end. Films with a dark time point come first, and are shown by it and its neighbours.

### DMSO/day2/film.ome.tif

DMSO

Tubulin20 µm

The one before film.ome.tif · time point 6 · grey range 185 to 1,806

Tubulin20 µm

Dark in Tubulin film.ome.tif · time point 7 · grey range 185 to 1,806 · dim on the grey range it shares: a weak signal can still look black here

Tubulin20 µm

The one after film.ome.tif · time point 8 · grey range 185 to 1,806

**Legend: Time points of one film: DMSO, day2, DMSO/day2/film.ome.tif**

How to read this

Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Time points of one film: DMSO, day2, DMSO/day2/film.ome.tif. The Tubulin channel is displayed. Images are displayed in this order: time point 6; time point 7; time point 8. The intensity display range is 185 to 1,806 for all images. Scale bar: 20 µm.

Tubulin, brightest pixels: 1,874 at time point 1 and 1,920 at time point 12 (1.02×). Lowest 276 (time point 7), highest 1,920 (time point 12).

Tubulin over timebrightest pixelsmedian intensity

**Legend: Tubulin intensity over time in DMSO/day2/film.ome.tif**

How to read this

Each point is one time point: all pixels of the image, background included. A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. A sudden change can be a fault. Bright objects that cover less than 0.2 % of the image do not show in it. No statistical test was performed.

For a figure legend

Tubulin intensity over time in DMSO/day2/film.ome.tif. The 99.8th percentile of the pixel intensities (orange) and the median of the pixel intensities (grey) of the whole image are plotted for each time point (n = 1 film, 12 time points).

### DMSO/day1/film.ome.tif

DMSO

Tubulin20 µm

First of 12 time points film.ome.tif · time point 1 · grey range 184 to 1,902

Tubulin20 µm

Middle of 12 time points film.ome.tif · time point 6 · grey range 184 to 1,902

Tubulin20 µm

Last of 12 time points film.ome.tif · time point 12 · grey range 184 to 1,902

**Legend: Time points of one film: DMSO, day1, DMSO/day1/film.ome.tif**

How to read this

Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Time points of one film: DMSO, day1, DMSO/day1/film.ome.tif. The Tubulin channel is displayed. Images are displayed in this order: time point 1; time point 6; time point 12. The intensity display range is 184 to 1,902 for all images. Scale bar: 20 µm.

Tubulin, brightest pixels: 1,864 at time point 1 and 1,871 at time point 12 (1.00×). Lowest 1,813 (time point 11), highest 2,107 (time point 4).

Tubulin over timebrightest pixelsmedian intensity

**Legend: Tubulin intensity over time in DMSO/day1/film.ome.tif**

How to read this

Each point is one time point: all pixels of the image, background included. A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. A sudden change can be a fault. Bright objects that cover less than 0.2 % of the image do not show in it. No statistical test was performed.

For a figure legend

Tubulin intensity over time in DMSO/day1/film.ome.tif. The 99.8th percentile of the pixel intensities (orange) and the median of the pixel intensities (grey) of the whole image are plotted for each time point (n = 1 film, 12 time points).

### drug/day1/film.ome.tif

drug

Tubulin20 µm

First of 12 time points film.ome.tif · time point 1 · grey range 184 to 1,901

Tubulin20 µm

Middle of 12 time points film.ome.tif · time point 6 · grey range 184 to 1,901

Tubulin20 µm

Last of 12 time points film.ome.tif · time point 12 · grey range 184 to 1,901

**Legend: Time points of one film: drug, day1, drug/day1/film.ome.tif**

How to read this

Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Time points of one film: drug, day1, drug/day1/film.ome.tif. The Tubulin channel is displayed. Images are displayed in this order: time point 1; time point 6; time point 12. The intensity display range is 184 to 1,901 for all images. Scale bar: 20 µm.

Tubulin, brightest pixels: 1,865 at time point 1 and 1,872 at time point 12 (1.00×). Lowest 1,813 (time point 11), highest 2,106 (time point 4).

Tubulin over timebrightest pixelsmedian intensity

**Legend: Tubulin intensity over time in drug/day1/film.ome.tif**

How to read this

Each point is one time point: all pixels of the image, background included. A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. A sudden change can be a fault. Bright objects that cover less than 0.2 % of the image do not show in it. No statistical test was performed.

For a figure legend

Tubulin intensity over time in drug/day1/film.ome.tif. The 99.8th percentile of the pixel intensities (orange) and the median of the pixel intensities (grey) of the whole image are plotted for each time point (n = 1 film, 12 time points).

### drug/day2/film.ome.tif

drug

Tubulin20 µm

First of 12 time points film.ome.tif · time point 1 · grey range 184 to 1,919

Tubulin20 µm

Middle of 12 time points film.ome.tif · time point 6 · grey range 184 to 1,919

Tubulin20 µm

Last of 12 time points film.ome.tif · time point 12 · grey range 184 to 1,919

**Legend: Time points of one film: drug, day2, drug/day2/film.ome.tif**

How to read this

Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Time points of one film: drug, day2, drug/day2/film.ome.tif. The Tubulin channel is displayed. Images are displayed in this order: time point 1; time point 6; time point 12. The intensity display range is 184 to 1,919 for all images. Scale bar: 20 µm.

Tubulin, brightest pixels: 1,874 at time point 1 and 1,922 at time point 12 (1.03×). Lowest 1,720 (time point 8), highest 1,922 (time point 12).

Tubulin over timebrightest pixelsmedian intensity

**Legend: Tubulin intensity over time in drug/day2/film.ome.tif**

How to read this

Each point is one time point: all pixels of the image, background included. A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. A sudden change can be a fault. Bright objects that cover less than 0.2 % of the image do not show in it. No statistical test was performed.

For a figure legend

Tubulin intensity over time in drug/day2/film.ome.tif. The 99.8th percentile of the pixel intensities (orange) and the median of the pixel intensities (grey) of the whole image are plotted for each time point (n = 1 film, 12 time points).

### DMSO/day3/film.ome.tif

DMSO

Tubulin20 µm

First of 12 time points film.ome.tif · time point 1 · grey range 185 to 2,012

Tubulin20 µm

Middle of 12 time points film.ome.tif · time point 6 · grey range 185 to 2,012

Tubulin20 µm

Last of 12 time points film.ome.tif · time point 12 · grey range 185 to 2,012

**Legend: Time points of one film: DMSO, day3, DMSO/day3/film.ome.tif**

How to read this

Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Time points of one film: DMSO, day3, DMSO/day3/film.ome.tif. The Tubulin channel is displayed. Images are displayed in this order: time point 1; time point 6; time point 12. The intensity display range is 185 to 2,012 for all images. Scale bar: 20 µm.

Tubulin, brightest pixels: 2,015 at time point 1 and 1,795 at time point 12 (0.89×). Lowest 1,761 (time point 6), highest 2,015 (time point 1).

Tubulin over timebrightest pixelsmedian intensity

**Legend: Tubulin intensity over time in DMSO/day3/film.ome.tif**

How to read this

Each point is one time point: all pixels of the image, background included. A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. A sudden change can be a fault. Bright objects that cover less than 0.2 % of the image do not show in it. No statistical test was performed.

For a figure legend

Tubulin intensity over time in DMSO/day3/film.ome.tif. The 99.8th percentile of the pixel intensities (orange) and the median of the pixel intensities (grey) of the whole image are plotted for each time point (n = 1 film, 12 time points).

### drug/day3/film.ome.tif

drug

Tubulin20 µm

First of 12 time points film.ome.tif · time point 1 · grey range 184 to 2,012

Tubulin20 µm

Middle of 12 time points film.ome.tif · time point 6 · grey range 184 to 2,012

Tubulin20 µm

Last of 12 time points film.ome.tif · time point 12 · grey range 184 to 2,012

**Legend: Time points of one film: drug, day3, drug/day3/film.ome.tif**

How to read this

Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Time points of one film: drug, day3, drug/day3/film.ome.tif. The Tubulin channel is displayed. Images are displayed in this order: time point 1; time point 6; time point 12. The intensity display range is 184 to 2,012 for all images. Scale bar: 20 µm.

Tubulin, brightest pixels: 2,015 at time point 1 and 685 at time point 12 (0.34×). Lowest 685 (time point 12), highest 2,015 (time point 1).

Tubulin over timebrightest pixelsmedian intensity

**Legend: Tubulin intensity over time in drug/day3/film.ome.tif**

How to read this

Each point is one time point: all pixels of the image, background included. A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the biology. Until you know which, a difference in brightness between time points can have any of these causes. A sudden change can be a fault. Bright objects that cover less than 0.2 % of the image do not show in it. No statistical test was performed.

For a figure legend

Tubulin intensity over time in drug/day3/film.ome.tif. The 99.8th percentile of the pixel intensities (orange) and the median of the pixel intensities (grey) of the whole image are plotted for each time point (n = 1 film, 12 time points).

Not found by this check: two dark time points in a row, a dark first or last time point, a blurred one, and any in a film of fewer than 9 time points. Play each film.

## What was not checked?

Each section marked “Not checked” or “Partly checked” says what could not be checked, and why.

Not in this run: Channels: the images have only one, or are colour images, so none can be exchanged. Z-stacks: this run keeps none in 3-D. Masks: this run has none. Outlines of objects: this run has no mask of objects. Tissue: this run has no colour images.

No check looks for: debris, one stain leaking into another channel, seams and empty tiles of stitched images, the exposure and laser or lamp power, where on the plate the images were taken, and how much of the range of the detector the signal uses; blur in only part of an image (a gap between the cells gives the same values); blurred time points: play the films; in which order the images were taken: the files hold no time.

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
