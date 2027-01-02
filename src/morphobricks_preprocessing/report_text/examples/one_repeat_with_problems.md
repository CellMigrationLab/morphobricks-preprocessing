# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What did I image?

- 16 images: 2 conditions, 1 biological repeat in each.

- 2 channels: DNA, Actin.

- No control is marked. Is DMSO the control?

condition | day1 | all images

DMSO | 8 | 8

drug | 8 | 8

cyan: DNA · magenta: Actin20 µm

Merged image field_0.ome.tif · intensity display range set for each channel

DNA20 µm

DNA field_0.ome.tif · grey range 184 to 3,509

Actin20 µm

Actin field_0.ome.tif · grey range 185 to 1,225

**Legend: Representative image of the DMSO condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat day1. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the DMSO condition. [Sample, staining] was imaged using [microscope, objective]. The merged image (DNA, cyan; Actin, magenta) and the individual channels (DNA and Actin) are displayed. The intensity display range was adjusted for each channel. Scale bar: 20 µm. Image selected from 8 fields of view, one biological repeat.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

### Also noted

### Only one biological repeat per condition: you can describe the conditions, not compare them

Images of one repeat are alike because they come from one culture, animal or patient. So one repeat cannot show that a difference would come back.

- If you have more repeats, put the images of each in a folder of its own, or describe them, then run preprocessing again.

- If not, image more of them before you compare: three or more per condition.

### No control is marked. Is DMSO the control?

The description does not say what each condition is compared with, so later steps cannot know which one is the control. Nothing on this page depends on it.

- If one is the control: in the notebook, open this experiment again and choose it under “What is each condition compared against?” (step 5, Design, “Compared against”), then run preprocessing again. The command line has no option for this.

- If there is no control, nothing needs to be done.

condition | compared with | biological repeats | wells or dishes | images

DMSO | none | 1 | not described | 8

drug | none | 1 | not described | 8

### Images per technical repeat

condition | biological repeat | technical repeat | images

DMSO | day1 | not described | 8

drug | day1 | not described | 8

Data (CSV)

Every biological repeat has the number of images the description declares.

The folders were confirmed as biological repeats on 2026-01-01.

## What should I look at first?

- Keep in mind: Only one biological repeat per condition: you can describe the conditions, not compare them.

- 7 things to check, the most serious first.

- 1 pair of images is the same file

- The outlines of Cells, Nuclei may not match the image in 3 images (may come from number 1)

- Many Cells may have no outline in drug

- 1 image or slide file could not be read and is missing from this run (.czi)

- Give the pixel size: 2 of 16 images have none

- Saturated signal in 1 image (1,386 pixels)

- 4 images are unlike the others of their repeat (may come from numbers 1 and 6)

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 6 of 16 images are named by a check of single images or masks. The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions

- Not checked, or only in part: Are the channels tagged correctly?; Are the repeats of each condition alike?; Is the light even across the image?; Is every image in focus?

**Details**

what was found | section | images | can look like a difference between conditions

1 | 1 pair of images is the same file | Is any image there twice? | 2 | yes

2 | The outlines of Cells, Nuclei may not match the image in 3 images | Do the masks belong to these images? | 3 | yes

3 | Many Cells may have no outline in drug | Are my objects outlined and whole? | - | yes

4 | 1 image or slide file could not be read and is missing from this run (.czi) | Were all my images read, with the right size? | - | yes

5 | Give the pixel size: 2 of 16 images have none | Were all my images read, with the right size? | 2 | yes

6 | Saturated signal in 1 image (1,386 pixels) | Is the signal too bright or cut off? | 1 | yes

7 | 4 images are unlike the others of their repeat | Which images are unlike the others? | 4 | yes

8 | Only one biological repeat per condition: you can describe the conditions, not compare them (note) | What did I image? | - | no

9 | No control is marked. Is DMSO the control? (note) | What did I image? | - | no

The findings marked “note” are facts to know, not faults.

## Were all my images read, with the right size? ⚠️ Please check

- 1 image or slide file could not be read and is missing from this run (.czi).

- Give the pixel size: 2 of 16 images have none.

- Every image has 160 × 160 pixels (height × width). The pixel size is not known for all.

### What to do

- 1 image or slide file could not be read and is missing from this run (.czi). If it belongs to the experiment, convert it to OME-TIFF or OME-Zarr, with the pixel size, and run preprocessing again.

- Give the pixel size: 2 of 16 images have none. Find it in the microscope's settings or in the original files.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

### 1 image or slide file could not be read and is missing from this run (.czi)

Only TIFF, Aperio SVS and OME-Zarr are read. Nothing on this page is about this file.

What to do next

- If it does not, for example a picture for a talk, nothing needs to be done.

- drug/day1/raw.czi

### Give the pixel size: 2 of 16 images have none

Without it, nothing in these images can be measured in micrometres. Whether all the images show the same area is not known.

What to do next

- State it on the notebook's pixel size card. On the command line, with your folder and your number: morphobricks-preprocessing calibrate FOLDER --size . XY NUMBER um

- Run preprocessing again. No pixel value changes.

- Until then, numbers and totals per image may not be comparable: some images may show a larger area than others.

area (µm²) | height × width (µm) | size of a pixel | height × width (pixels) | images | conditions | which images

6,400 | 80 × 80 | 0.5 µm | 160 × 160 | 14 | DMSO, drug | DMSO/day1/field_0.ome.tif, DMSO/day1/field_1.ome.tif, DMSO/day1/field_2.ome.tif, DMSO/day1/field_3.ome.tif, DMSO/day1/field_4.ome.tif, DMSO/day1/field_6.ome.tif and 8 more

not known | not known | not known | 160 × 160 | 2 | DMSO, drug | DMSO/day1/field_5.ome.tif, drug/day1/field_5.ome.tif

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

0.5 µm | header | 0.5 µm | header | 14

not recorded | - | not recorded | - | 2

### Dimensions

stored axes | roles | roles from | planes per image | images

CYX | CYX | header | 1 | 16

## Are the channels tagged correctly? ➖ Partly checked

- There is one biological repeat: each channel image is compared with the images of all channels in the other wells or dishes, using its intensity and texture measures.

- The channel least like itself: DNA in DMSO, day1, 88%.

- Looked for and not found: exchanged channels (16 of 16 images).

- Not assessed: a channel unlike itself without looking like another (few images to compare with, or a condition in one repeat only); one stain leaking into another channel, and an exchange made in the same way in every repeat.

**Legend: Similarity of each channel to itself in the other wells or dishes**

How to read this

For each image of a channel, the 10 most similar images are found among all channels in the other wells or dishes, by intensity and texture (equally many in each repeat; fewer when there are few images). The number is how many of them carry the same channel name: 100 %, the channel looks like itself there; 0 %, it looks like other channels. Each row is one well or dish. "Like" names the channel it looks like, where the check names it. Point at a square to see all the shares. No statistical test was performed.

For a figure legend

Similarity of each channel to itself in the other wells or dishes. Each channel image was compared with the images of all channels in the other wells or dishes, using intensity and texture measures, each divided by its standard deviation within a channel. The percentage of the 10 most similar images that carry the same channel name is displayed (mean of the images; darker squares indicate higher values). Each row is one well or dish (n = 16 fields of view per repeat, one biological repeat).

DNA20 µm

DNA field_1.ome.tif · grey range 184 to 3,607

Actin20 µm

Actin field_1.ome.tif · grey range 445 to 1,457

**Legend: Representative image of the drug condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat day1. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the drug condition. [Sample, staining] was imaged using [microscope, objective]. The DNA and Actin channels are displayed. The intensity display range was adjusted for each channel. Scale bar: 20 µm. Image selected from 8 fields of view, one biological repeat.

This assumes: most images of the other repeats have the right channel names. With two repeats that disagree, both can be named: this check cannot tell which one is right. Two stains that look alike, such as those of the endoplasmic reticulum and of RNA, can be exchanged without being named.

**Details**

**Dig into the numbers: the share of every channel among the most similar images, for each well or dish**

condition | biological repeat | well or dish | channel | DNA | Actin

DMSO | day1 | not described | Actin | 0% | 100%

DMSO | day1 | not described | DNA | 88% | 12%

drug | day1 | not described | Actin | 0% | 100%

drug | day1 | not described | DNA | 100% | 0%

Limits: the 10 nearest images; an exchange from 60% of them with the other's name, for both channels; unlike itself up to 10% with its own name.

channel ID | declared name | names in the image headers

Actin | none | none in the headers

DNA | none | none in the headers

### Channels of the files, in stored order

condition | biological repeat | technical repeat | channel IDs | header names | images

DMSO | day1 | not described | DNA, Actin | none | 8

drug | day1 | not described | DNA, Actin | none | 8

## Are the repeats of each condition alike? ➖ Not checked

- Each biological repeat is compared with the other repeats of the same condition.

- Not assessed: this question (a condition needs two biological repeats with a signal to compare them).

**Details**

DNA

**Legend: Measures of the DNA channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat. Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Dark outline: an image flagged by a check of the intensity in this channel. Not every image has a value of: focus. No statistical test was performed.

For a figure legend

Measures of the DNA channel in each biological repeat. Each dot represents one field of view (n = 8 fields of view per repeat, one biological repeat). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other. The black lines indicate the mean of each repeat. Fields of view with a dark outline were flagged by a check of the intensity.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 8 | 204800 | 186 | 200 | 65535

drug | day1 | 8 | 204800 | 186 | 200 | 3687

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the DNA channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the DNA channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (one biological repeat per condition). At most 128 intensities are drawn for each line.

Actin

**Legend: Measures of the Actin channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat. Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Dark outline: an image flagged by a check of the intensity in this channel. Not every image has a value of: focus. No statistical test was performed.

For a figure legend

Measures of the Actin channel in each biological repeat. Each dot represents one field of view (n = 8 fields of view per repeat, one biological repeat). (A) median intensity, median of the pixel intensities; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other. The black lines indicate the mean of each repeat. Fields of view with a dark outline were flagged by a check of the intensity.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median | 99.8th pct

DMSO | day1 | 8 | 204800 | 186 | 202 | 1249

drug | day1 | 8 | 204800 | 0 | 460 | 1490

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the Actin channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the Actin channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (one biological repeat per condition). At most 128 intensities are drawn for each line.

Each repeat's value is the mean of its images' values, for the median intensity and for the brightest pixels (for a stain that covers less than half of an image). Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

Not compared, with one biological repeat: DMSO, drug.

The focus of the repeats was not judged everywhere: no other repeat of the condition to compare with.

## Do the conditions differ within a repeat? To know

- DMSO is divided by drug in each biological repeat.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions (16 of 16 images).

- The largest difference in intensity is 3× (DNA, brightest pixels: DMSO ÷ drug in day1). It is shown, not judged.

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

DNA

DMSO ÷ drug: alike 2.6× or more, up or down

**Legend: Difference between DMSO and drug within each biological repeat in the DNA channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of drug in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and drug within each biological repeat in the DNA channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of drug in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (one biological repeat per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

Actin

DMSO ÷ drug: alike 2.6× or more, up or down

**Legend: Difference between DMSO and drug within each biological repeat in the Actin channel**

How to read this

Each square is one repeat: the mean of the images of DMSO divided by the mean of the images of drug in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between DMSO and drug within each biological repeat in the Actin channel. For each measure, the mean of the images of DMSO was divided by the mean of the images of drug in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (one biological repeat per condition). Measures: median intensity, median of the pixel intensities; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: the conditions of a repeat were stained and imaged alike, which this page cannot see. Only then does a difference between them come from the condition.

**Details**

### How each condition was imaged, and its intensity

condition | pixel size | Actin: median intensity | Actin: brightest pixels | DNA: median intensity | DNA: brightest pixels

DMSO | 0.5 x 0.5 µm, not recorded | 202 | 1,232 | 200 | 3,559

drug | 0.5 x 0.5 µm, not recorded | 462 | 1,455 | 200 | 3,544

The settings in the table are those that differ between images. The intensity is the median of the images of the condition. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

**Dig into the numbers: the intensity of each repeat, by condition**

DNA

**Legend: Intensity of the DNA channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat. A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the DNA channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (one biological repeat per condition). Biological repeats are displayed next to each other.

condition | biological repeats | planes | lowest median | highest

DMSO | 1 | 8 | 200 | 200

drug | 1 | 8 | 200 | 200

Actin

**Legend: Intensity of the Actin channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat. A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the Actin channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (one biological repeat per condition). Biological repeats are displayed next to each other.

condition | biological repeats | planes | lowest median | highest

DMSO | 1 | 8 | 202 | 202

drug | 1 | 8 | 460 | 460

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more.

## Is the light even across the image? ➖ Partly checked

- Looked for and not found: dark corners (16 of 16 images).

- The darkest corner has more than 99 % of the brightness of the centre (Actin, repeat day1).

- With under 30 images in a repeat, only a corner more than 30 % darker than the centre is named.

- Not assessed: fixed shadows (that needs 30 images in a repeat); whether the sample was tilted, which can look the same as uneven light.

100 %100 %100 %100 %

Repeat day1, Actin: usual brightness at each place. Black is 0.3 and white 1.2 times the centre.

**Legend: Illumination profile of the Actin channel**

How to read this

The usual brightness at each place of the image, over all the images of one biological repeat and channel. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample: look at the corners and at large areas. The number in each corner is its brightness as a share of the centre; orange: darker than the limit of the check. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the Actin channel. The median of all fields of view is displayed for repeat day1, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 15 fields of view per repeat, one biological repeat).

This assumes: the sample lies at another place in each image, so that what stays at one place is the light.

**Details**

Nothing found in what was assessed.

With 10 to 29 images in a repeat, only strong uneven light is looked for: a corner more than 30 % darker than the centre (provisional limit). Fixed shadows are not looked for, because a sample that lies in one place looks the same.

Pixel values are used as stored: a camera offset (the value of an image without light) is not taken off. With an offset, shadows and dark corners look weaker than they are, and can be missed altogether.

A shadow in only some images of a repeat looks weaker, or is missed.

repeat | channel | images | darkest corner / centre | shadow: darker by | shadow: share of the image

day1 | DNA | 16 | 1.00 | not judged | -

day1 | Actin | 15 | 1.00 | not judged | -

## Is every image in focus? ➖ Partly checked

- Looked for and not found: an image less sharp than the others (15 of 16 images).

- An image is named below 60 % of the usual sharpness. With several channels, two of them or more must be below it: in one alone, few cells or bright debris are the usual reason. These are listed in Details.

- Not assessed: 1 of 16 images (no value to compare (1 image)); blur in a part of an image.

Actin20 µm

The least sharp image field_6.ome.tif · Actin: 94 % of the usual sharpness · grey range 445 to 1,481

Actin20 µm

A typical one of the same repeat field_0.ome.tif · drug, day1 · grey range 445 to 1,481

**Legend: The least sharp image**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The least sharp image. The Actin channel is displayed. Images are displayed in this order: drug, day1, drug/day1/field_6.ome.tif, Actin: 94 % of the usual sharpness; drug, day1, drug/day1/field_0.ome.tif, for comparison. The intensity display range is 445 to 1,481 for all images. Scale bar: 20 µm.

This assumes: most images of a repeat are sharp: each is compared with them only. A blur of about 1 pixel, or one that all images share, is mostly missed.

**Details**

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

Normalised variance, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.848272 | 0.000908109 | 0.902076

drug | day1 | 8 | 0 | 0.330111 | 0.314087 | 3.03882

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.0862195 | 0.000908408 | 0.0961361

drug | day1 | 8 | 0 | 0.0346425 | 0.030655 | 0.318809

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.553424 | 0.0181648 | 0.616851

drug | day1 | 8 | 0 | 0.222186 | 0.195486 | 2.02694

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.949333 | -0.000870378 | 0.950434

drug | day1 | 8 | 0 | 0.948261 | 0.946501 | 0.952452

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.798042 | 0.00157039 | 0.801867

drug | day1 | 8 | 0 | 0.793306 | 0.786607 | 0.810489

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.221346 | 0.00411865 | 0.247336

drug | day1 | 8 | 0 | 0.225552 | 0.210357 | 0.254336

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.282958 | 0.000903522 | 0.425218

drug | day1 | 8 | 0 | 0.0956267 | 0.0376436 | 0.901104

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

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

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 7-8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.000185822 | 0.000163433 | 0.000843881

drug | day1 | 8 | 0 | 7.27612e-05 | 0 | 0.000188234

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Values are displayed on a logarithmic scale.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.651982 | 0.00143631 | 0.673741

drug | day1 | 8 | 0 | 0.41646 | 0.392838 | 1.17686

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.932457 | 0.00117553 | 1.81874

drug | day1 | 8 | 0 | 0.887218 | 0.767442 | 0.944369

Data of all the measures (CSV)

## Is the signal too bright or cut off? ⚠️ Please check

- Saturated signal in 1 image (1,386 pixels).

- The most saturated: 100 % of the signal of an image (DMSO/day1/field_3.ome.tif, DNA: 1,386 pixels). Those spots are brighter than measured. An image is named from 5 % of its signal or 1 % of all its pixels, so a few pixels are enough where the signal is small.

- Not assessed: whether the signal is too weak.

DNA20 µm

Look at this one first field_3.ome.tif · saturated, in red: 100 % of the signal · grey range 184 to 3,585

DNA

A typical one of the same repeat field_5.ome.tif · DMSO, day1 · grey range 184 to 3,585 · no scale bar: pixel size not known

**Legend: Images with a signal that is cut off**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pixels that are cut off are red. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images with a signal that is cut off. The DNA channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_3.ome.tif, saturated, in red: 100 % of the signal; DMSO, day1, DMSO/day1/field_5.ome.tif, for comparison. Pixels at the highest value (65,535) are shown in red. The intensity display range is 184 to 3,585 for all images. Scale bar: 20 µm. Images without a scale bar have no known pixel size.

### What to do

- In these images the true brightness of this channel is higher than measured, so comparisons of brightness are not reliable. Look at the outlines before you measure shape or position there: where the brightest parts are cut off, edges can shift and neighbouring objects can merge.

At the microscope: lower the exposure, the laser power or the detector gain until the cells are below the highest value. Single bright specks at it do not matter.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

### Saturated signal in 1 image (1,386 pixels)

Many of the brightest pixels are at the highest value the files can hold, so their true brightness is lost. The signal is what is brighter than the image's own threshold; the empty background is left out.

- DMSO/day1/field_3.ome.tif, DNA: 100 % of the signal, 5.4 % of the whole image

- Pixels at 0: none found. In drug/day1/field_4.ome.tif many pixels are 0 but almost none just above it: they look filled in, as outside a mask or around a stitched image, or the background was subtracted before. That is not a warning.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

DMSO/day1/field_3.ome.tif | DNA | 5.4 % | 100 % | 5.4 %

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. Where a stain covers little of the image, its own share is larger: the share of the signal, the pixels above the image's own threshold (Otsu). It is not judged where less than 0.1 % of the image is signal. The other 31 of 32 image channels have none. A camera with fewer bits than the files saturates below that value (a 12-bit camera at 4,095). This page looks for pixels piled up at 1,023, 4,095 and 16,383, and at these values multiplied to fill 16 bits.

channel | highest value | image | pixels at it

Actin | 1,511 | drug/day1/field_5.ome.tif | 1

DNA | 65,535 | DMSO/day1/field_3.ome.tif | 1,386

## Which images are unlike the others? ⚠️ Please check

- 4 images are unlike the others of their repeat.

- More or fewer cells in the image can give this, and so can a fault.

- 2 of the 4 images are in one well or dish: DMSO, day1, not described.

DNA20 µm

Look at this one first field_2.ome.tif · DNA brightest pixels 0.06×; stands out in unevenness, amount of stain, contrast, texture, brightness · grey range 184 to 3,585 · dim on the grey range it shares: a weak signal can still look black here

DNA

A typical one of the same repeat field_5.ome.tif · DMSO, day1 · grey range 184 to 3,585 · no scale bar: pixel size not known

Actin20 µm

Number 2 field_4.ome.tif · Actin median intensity no ratio: a value is 0 or below; stands out in unevenness, contrast, texture, brightness · grey range 445 to 1,481

Actin20 µm

A typical one of the same repeat field_0.ome.tif · drug, day1 · grey range 445 to 1,481

DNA20 µm

Number 3 field_3.ome.tif · DNA brightest pixels at least 19×; stands out in unevenness, contrast, texture, brightness · grey range 184 to 3,585

Actin20 µm

Number 4 field_7.ome.tif · stands out in unevenness, contrast, brightness, most in Actin · grey range 445 to 1,481

**Legend: Images unlike the others of their biological repeat**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images unlike the others of their biological repeat. The DNA and Actin channels are displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_2.ome.tif (DNA); DMSO, day1, DMSO/day1/field_5.ome.tif, for comparison (DNA); drug, day1, drug/day1/field_4.ome.tif (Actin); drug, day1, drug/day1/field_0.ome.tif, for comparison (Actin); DMSO, day1, DMSO/day1/field_3.ome.tif (DNA); drug, day1, drug/day1/field_7.ome.tif (Actin). All images of a channel have the same intensity display range (DNA, 184 to 3,585; Actin, 445 to 1,481). Scale bar: 20 µm. Images without a scale bar have no known pixel size.

### What to do

This may come from another finding. Look there first: 1 pair of images is the same file (drug/day1/field_7.ome.tif); Saturated signal in 1 image (1,386 pixels) (DMSO/day1/field_3.ome.tif)

- Look at the image at full size: debris, a bubble, a hole, another focus, or another part of the sample?

- If the image is faulty, leave it out and note why. If the cells differ, keep it.

- To leave it out, list it under “Exclude images” in the notebook, or add --exclude IMAGE on the command line, then run preprocessing again.

This assumes: most images of a repeat are good. An image is only compared with the others of its condition and repeat.

**Details**

### 4 images are unlike the others of their repeat

Much brighter or dimmer than the other images of the same condition, repeat and channel, or more than 3 times the usual spread away from them in three questions or more: brightness, unevenness, amount of stain, contrast, texture.

image | what differs | outlines

DMSO/day1/field_2.ome.tif | DNA brightest pixels 0.06×; stands out in unevenness, amount of stain, contrast, texture, brightness | Outlines in this image: Cells: 9 (the others: 9), Nuclei: 9 (the others: 9)

drug/day1/field_4.ome.tif | Actin median intensity no ratio: a value is 0 or below; stands out in unevenness, contrast, texture, brightness | Outlines in this image: Cells: 3 (the others: 3), Nuclei: 9 (the others: 9)

DMSO/day1/field_3.ome.tif | DNA brightest pixels at least 19×; stands out in unevenness, contrast, texture, brightness | Outlines in this image: Cells: 9 (the others: 9), Nuclei: 9 (the others: 9)

drug/day1/field_7.ome.tif | stands out in unevenness, contrast, brightness, most in Actin | Outlines in this image: Cells: 3 (the others: 3), Nuclei: 9 (the others: 9)

At least, at most: one of the two values is the highest the files can hold, so the difference can be larger.

Actin ⚠

dimmer brighter than the median of its condition (ends: 2.4× or more)flagged in Actin: 2 images, and 1 image as a whole of the 4 flagged

**Legend: Actin: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Empty with a dashed line: no ratio. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 8 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

Actin: median intensity of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 8 fields of view per repeat, one biological repeat). Frames indicate fields of view named by any check of this channel or of the whole image. Empty squares have no ratio: no value, a value of 0 or below, or too few grey levels.

DNA ⚠

dimmer brighter than the median of its condition (ends: 2.4× or more)flagged in DNA: 3 images, and 1 image as a whole

**Legend: DNA: brightest pixels of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Frame: a check flagged the image. It can be another measure than the one shown, so a framed square can be grey. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 8 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

DNA: brightest pixels of each image, compared within each condition. Each square represents one field of view, arranged by condition (rows) and biological repeat (blocks). Colours indicate the 99.8th percentile of the pixel intensities relative to the median of the fields of view of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 8 fields of view per repeat, one biological repeat). Frames indicate fields of view named by any check of this channel or of the whole image.

### Images that stand out, not counted as unlike the others

Too few questions, or too few images to know the usual spread: with many images, some always lie outside it.

image | stands out in (channels)

DMSO/day1/field_5.ome.tif | contrast (Actin)

drug/day1/field_2.ome.tif | brightness (a small difference)

2 images differ less than 2-fold from the others of the same repeat, or only by a few grey levels: not listed, all in discovery_report.txt.

### Measures that could not be judged

- Actin: whether images are outliers in their median intensity cannot be assessed (zero spread): for each, the other images all have the same value (median absolute deviation and standard deviation both 0), so there is no spread to measure a distance in. So in DMSO (day1).

- DNA: whether images are outliers in their median intensity cannot be assessed (zero spread): for each, the other images all have the same value (median absolute deviation and standard deviation both 0), so there is no spread to measure a distance in. So in DMSO (day1), drug (day1).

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

Otsu threshold, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 223 | 199 | 226

drug | day1 | 8 | 0 | 482.5 | 3 | 485

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.992397 | 0.637487 | 0.994823

drug | day1 | 8 | 0 | 0.990866 | 0.984947 | 0.996332

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.258477 | 0.245273 | 0.504805

drug | day1 | 8 | 0 | 0.254883 | 0.239531 | 0.284609

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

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

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, Actin. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 2.28525 | 2.25684 | 4.63407

drug | day1 | 8 | 0 | 2.27657 | 1.63251 | 2.50339

DNA

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, DNA**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, DNA. Each dot represents one field of view. Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

condition | biological repeat | planes | read in blocks | median | lowest | highest

DMSO | day1 | 8 | 0 | 0.445001 | 0.303732 | 4.61991

drug | day1 | 8 | 0 | 0.435471 | 0.408584 | 0.477603

Data of all the measures (CSV)

## Is any image there twice? ⚠️ Please check

- 1 pair of images is the same file.

- Not assessed: 3 of 16 images (almost no signal, or too few things in the image to tell one field from another (1 image); another pixel size than the rest, or none known, so not compared with the rest (2 images)).

Actin20 µm

DMSO, day1, DMSO/day1/field_1.ome.tif field_1.ome.tif · the same file · grey range 185 to 1,233

Actin20 µm

drug, day1, drug/day1/field_7.ome.tif field_7.ome.tif · grey range 185 to 1,233

**Legend: Two images that may show the same field, side by side**

How to read this

The two pictures of a row are a pair. The first line says where each is from; the first picture also says how the two are alike. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Two images that may show the same field, side by side. The Actin channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_1.ome.tif, drug, day1, drug/day1/field_7.ome.tif. The intensity display range is 185 to 1,233 for all images. Scale bar: 20 µm.

### What to do

- Find out which of the two names is right, and whether another image was lost during copying.

- Put the missing image back, or leave the extra copy out. Then run preprocessing again.

This assumes: the bright spots of two different fields never lie in the same pattern.

**Details**

### 1 pair of images is the same file

The two files of a pair hold exactly the same data. The same objects are then counted twice. In two conditions or repeats, one of the two is in the wrong place.

where | channel or mask | what was found

DMSO/day1/field_1.ome.tif = drug/day1/field_7.ome.tif | - | the same file

How the same field is looked for: images of one pixel size are compared by their bright spots, also moved, turned, or with only a part of the field in common. The share given for a pair is that of the larger image. Not found: a field imaged again mirrored or at another magnification, with its channels saved in another order, or with the channel that was compared exchanged for another; and most fields with less than about a third in common. A pair can also be missed when the image has few cells or spots. Images that were not compared with all the others are counted, with the reason. A repetitive staining or pattern (such as micropatterns) can make different fields look alike and trigger this flag, or hide a real pair: look at the two pictures.

## Do the masks belong to these images? ⚠️ Please check

- The outlines of Cells, Nuclei may not match the image in 3 images.

- Drawn here: Cells on Actin, Nuclei on DNA. The description does not say from which channel these masks were made, so the channel in which they stand out most is shown.

- Missing outlines: see the next section.

- Not assessed: whether the outlines are right: look at them yourself.

Actin20 µm

DMSO field_2.ome.tif · Cells on Actin · no channel clearly differs inside these outlines · grey range 184 to 215

DNA20 µm

DMSO field_2.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · grey range 184 to 215

DNA20 µm

DMSO field_6.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · grey range 184 to 3,620

Actin20 µm

drug field_7.ome.tif · Cells on Actin · no channel clearly differs inside these outlines · grey range 185 to 1,233

Actin20 µm

DMSO field_0.ome.tif · Cells on Actin · grey range 185 to 1,225

Actin20 µm

drug field_0.ome.tif · Cells on Actin · grey range 445 to 1,481

**Legend: Segmentation of Cells, Nuclei in the images a check names, then in one image of each condition**

How to read this

Look for Cells, Nuclei that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Segmentation of Cells, Nuclei in the images a check names, then in one image of each condition. The Actin and DNA channels are displayed. Images are displayed in this order: DMSO (Actin, Cells), DMSO (DNA, Nuclei), DMSO (DNA, Nuclei), drug (Actin, Cells), DMSO (Actin, Cells), drug (Actin, Cells). The yellow lines highlight the outlines of Cells. The light blue lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (184 to 215; 184 to 215; 184 to 3,620; 185 to 1,233; 185 to 1,225; 445 to 1,481). Scale bar: 20 µm.

### What to do

This may come from another finding. Look there first: 1 pair of images is the same file (drug/day1/field_7.ome.tif)

- Open the image with its mask: do the outlines lie on the objects, and do most have one? An image without signal, or a copy of another image (see the other findings), comes first: then the mask can be right.

- If the outlines do not fit, find the right mask file or segment the image again, then run preprocessing and the mask step again. Measurements made with a wrong mask are wrong.

- If they lie on the objects but many objects have none, correct the segmentation before you count or measure.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

### The outlines of Cells, Nuclei may not match the image in 3 images

In these images, no channel is clearly brighter or dimmer inside the outlines than outside. In at least half of the other images one is. This is expected where the stain is weak or absent, such as in a negative control or a knock-out. Otherwise the mask file may belong to another image, or be shifted or turned; or most objects may have no outline.

What to do next

- If the outlines are right, for example where the stain is absent or failed, keep the mask.

- DMSO/day1/field_2.ome.tif: Cells. In Actin the average brightness (of a reduced picture) is 200 inside the outlines and 200 outside. In the other 14 images: 1,143 inside and 200 outside.

- DMSO/day1/field_2.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 199 inside the outlines and 199 outside. In the other 13 images: 3,254 inside and 200 outside.

- DMSO/day1/field_6.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 372 inside the outlines and 368 outside. In the other 13 images: 3,254 inside and 200 outside.

- drug/day1/field_7.ome.tif: Cells. In Actin the average brightness (of a reduced picture) is 474 inside the outlines and 421 outside. In the other 14 images: 1,143 inside and 200 outside.

- drug/day1/field_7.ome.tif: Nuclei. In DNA the average brightness (of a reduced picture) is 247 inside the outlines and 373 outside. In the other 13 images: 3,254 inside and 200 outside.

Seen by comparing the pixels inside and outside the outlines in every channel. It is not a warning of the run and excludes nothing. It needs most masks of a kind to be right: if most were wrong, this page could not see it.

Cells ⚠

Shown on Actin, where inside and outside the outlines differ most; yellow lines.

Actin20 µm

drug field_6.ome.tif · Cells on Actin · the image these outlines follow least · grey range 445 to 1,483

Nuclei ⚠

Shown on DNA, where inside and outside the outlines differ most; light blue lines.

DNA20 µm

DMSO field_0.ome.tif · Nuclei on DNA · the image these outlines follow least · grey range 184 to 3,509

Objects are shown on the middle of the image, or around the nearest one where the middle holds no whole one; regions on the whole image. Each picture has its own display range.

**Dig into the numbers: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Cells | Actin | 98 | 1,129 | 200 | 16

Cells | DNA | 59 | 805 | 252 | 16

Nuclei | DNA | 100 | 3,219 | 200 | 16

Nuclei | Actin | 89 | 1,123 | 426 | 16

Medians over 16 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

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

## Are my objects outlined and whole? ⚠️ Please check

- Many Cells may have no outline in drug.

- Outlines of Cells per image, median (lowest to highest): DMSO 9; drug 3; the border cuts 33 % of them.

- Not assessed: merged, split and missing objects.

Cells ⚠

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one field of view (number of outlines of Cells). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

Nuclei

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Nuclei in each image**

How to read this

Each point is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Nuclei in each image. Each dot represents one field of view (number of outlines of Nuclei). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

### What to do

- Open a few images of drug with their masks, and a few of the other conditions: are there objects without an outline?

- Look too at the conditions without a warning whose value is higher than the others': with fewer missed objects, a condition is not named.

- If objects were missed, correct the segmentation before you count or measure.

This assumes: each outline is one object, and every object has one.

**Details**

### Many Cells may have no outline in drug

In drug, the bright stain covers much more of the image than the outlines do; in another condition it does not. The number of outlines per image can then be too low in drug, and a difference between conditions can come from the segmentation. Objects without an outline are not measured either, and they can be the unusual ones. The table lists every condition, also those without a warning or not checked.

What to do next

- If only objects at the image border have none, they may have been left out on purpose: keep the masks, and remember that the number per image is without them.

- If the objects without an outline are round and very bright, they can be dividing or dying cells. A treatment can make more of them: decide before you count whether they should have an outline.

- If every object has its outline, something else is bright (debris, haze, another structure): keep the masks.

### Bright area divided by outlined area, median of the images

condition | Cells, on Actin | Nuclei, on DNA | result

DMSO | 1.0 (7 of 8 images) | 1.0 (6 of 8 images) | no warning

drug | 3.0 (7 of 8 images) | 1.0 (7 of 8 images) | please check

About 1: the outlines cover the stain. Please check: the bright area is at least 1.5 times the outlined area, and this ratio is at least 1.5 times that of the lowest condition. No warning: under this limit, so a smaller part of the objects can still be without an outline. In brackets: how many images could be used. The bright area is the part of the image above its own threshold. Not used: films, Z-stacks, very large images, images in which the stain does not stand out clearly from the background, and outlines that do not follow it.

condition | Cells per image | Nuclei per image | outlines

DMSO | 9 | 9 | the outlines of Cells, Nuclei may be wrong in 2 images

drug | 3 | 9 | many Cells may have no outline; the outlines of Cells, Nuclei may be wrong in 1 image

Per image: the median; in brackets, the lowest and the highest.

Please check: the bright area is at least 1.5 times the outlined area, and this ratio is at least 1.5 times that of the lowest condition. No warning: under this limit, so a smaller part of the objects can still be without an outline. “No warning” in the table is about the outlines only: a condition can have another finding, such as its background.

**How the outlines are counted**

- Cells: median number of whole outlines per image: DMSO 5, drug 2 (single images: 1 to 8); the border cuts 33 % of them (median of the images)

- Nuclei: median number of whole outlines per image: DMSO 9, drug about 8 (single images: 7 to 9); the image border cuts some outlines, but usually none in an image

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

- Cells: the image border cuts 34 of 96 outlines (35 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 8 of 144 outlines (6 %).

**Suggested relationships**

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
