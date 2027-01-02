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

DNA field_0.ome.tif · intensity display range 184 to 3,509

Actin20 µm

Actin field_0.ome.tif · intensity display range 185 to 1,225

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

- 1 pair of images is the same file (2 of 16 images)

- The outlines of Cells, Nuclei may not match the image in 3 images (3 of 16 images; may come from number 1)

- Many Cells may have no outline in drug (8 of 16 images)

- 1 image or slide file could not be read and is missing from this run (.czi)

- Give the pixel size: 2 of 16 images have none (2 of 16 images)

- Saturated signal in 1 image (1,386 pixels) (DMSO; DNA; 1 of 16 images)

- 4 images are unlike the others of their repeat (DNA, Actin; 4 of 16 images; may come from numbers 1 and 6)

- Before you compare conditions: each of these can look like a difference between conditions, or hide one.

- 6 of 16 images are named by a check of single images or masks.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; masks that each lie inside one another

- Not assessed:

- Are the channels tagged correctly? a channel unlike itself without looking like another (few images to compare with, or a condition in one repeat only).

- Are the repeats of each condition alike? this question (a condition needs two biological repeats with a signal to compare them).

- Is the light even across the image? fixed shadows (that needs 30 images in a repeat).

- Is every image in focus? 1 of 16 images (no value to compare (1 image)).

- Is any image there twice? 3 of 16 images (almost no signal, or too few things in the image to tell one field from another (1 image); another pixel size than the rest, or none known, so not compared with the rest (2 images)).

**Details**

what was found | section | images | can look like a difference between conditions

1 | 1 pair of images is the same file | Is any image there twice? | 2 | yes

2 | The outlines of Cells, Nuclei may not match the image in 3 images | Do the masks belong to these images? | 3 | yes

3 | Many Cells may have no outline in drug | Does every object have an outline? | 8 | yes

4 | 1 image or slide file could not be read and is missing from this run (.czi) | Were all my images read, with the right size? | - | yes

5 | Give the pixel size: 2 of 16 images have none | Were all my images read, with the right size? | 2 | yes

6 | Saturated signal in 1 image (1,386 pixels) | Is the signal too bright or cut off? | 1 | yes

7 | 4 images are unlike the others of their repeat | Which images are unlike the others? | 4 | yes

8 | Only one biological repeat per condition: you can describe the conditions, not compare them (note) | What did I image? | 16 | no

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

height × width (pixels) | pixel size X | from | pixel size Y | from | images

160 × 160 | 0.5 µm | header | 0.5 µm | header | 14

160 × 160 | not recorded | - | not recorded | - | 2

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

DNA

DNA field_5.ome.tif · intensity display range 185 to 3,672 · no scale bar: pixel size not known

Actin

Actin field_5.ome.tif · intensity display range 445 to 1,497 · no scale bar: pixel size not known

**Legend: Representative image of the drug condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat day1. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the drug condition. [Sample, staining] was imaged using [microscope, objective]. The DNA and Actin channels are displayed. The intensity display range was adjusted for each channel. No scale bar: there is no size in micrometres. Image selected from 8 fields of view, one biological repeat.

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

DNA

0.3× 1.2× the intensity at the centre, in all the pictures

100 %100 %100 %100 %

day1 · 16 images

**Legend: Illumination profile of the DNA channel**

How to read this

Each picture is the usual brightness at each place of the image, over all the images of one biological repeat. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample. The number in a corner is its brightness as a share of the centre; orange: darker than the limit. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the DNA channel. The median of all fields of view is displayed for day1, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 16 fields of view per profile).

Actin

0.3× 1.2× the intensity at the centre, in all the pictures

100 %100 %100 %100 %

day1 · 15 images

**Legend: Illumination profile of the Actin channel**

How to read this

Each picture is the usual brightness at each place of the image, over all the images of one biological repeat. The sample differs from image to image; dirt and uneven light stay. Small spots are most often the sample. The number in a corner is its brightness as a share of the centre; orange: darker than the limit. No image is corrected or left out. No statistical test was performed.

For a figure legend

Illumination profile of the Actin channel. The median of all fields of view is displayed for day1, after division of each image by its own median intensity. The display range is 0.3 to 1.2 times the intensity at the centre. Values indicate the intensity of each corner relative to the centre (n = 15 fields of view per profile).

### Darkest corner of each repeat and channel

**Legend: Intensity of the darkest corner relative to the centre**

How to read this

Each number is the intensity of the darkest corner as a share of the centre. 100 %: as bright as the centre. Stronger blue: darker corner. Framed: darker than the limit. The limit is 80 % from 30 images of a repeat, 70 % with fewer. No statistical test was performed.

For a figure legend

Intensity of the darkest corner relative to the centre. Each square is one channel in one biological repeat: the median of its fields of view, each divided by its own median intensity. Shades of blue, darker corners; framed, darker than the limit of the check.

This assumes: the sample lies at another place in each image, so that what stays at one place is the light.

**Details**

- Nothing found in what was assessed.

- With 10 to 29 images in a repeat, only strong uneven light is looked for: a corner more than 30 % darker than the centre (provisional limit). Fixed shadows are not looked for, because a sample that lies in one place looks the same.

- Pixel values are used as stored: a camera offset (the value of an image without light) is not taken off. With an offset, shadows and dark corners look weaker than they are, and can be missed altogether.

- A shadow in only some images of a repeat looks weaker, or is missed.

repeat | channel | images | darkest corner / centre | shadow: darker by | shadow: share of the image

day1 | DNA | 16 | 1.00 | not judged | -

day1 | Actin | 15 | 1.00 | not judged | -

## Is every image in focus? ➖ Partly checked

- Looked for and not found: an image less sharp than the others (15 of 16 images).

- An image is named below 60 % of the usual sharpness. With several channels, two of them or more must be below it: in one alone, few cells or bright debris are the usual reason. These are listed in Details.

- Not assessed: 1 of 16 images (no value to compare (1 image)); blur in a part of an image.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Sharpness of each image relative to its biological repeat**

How to read this

Each dot is one image. 100 % is the usual sharpness of its condition, biological repeat and channel. With several channels, the value is that of the second least sharp channel: an image is named when two channels are below the line. No statistical test was performed.

For a figure legend

Sharpness of each image relative to its biological repeat. Each dot represents one field of view (fine detail relative to the median image of the same condition, biological repeat and channel). Colours indicate the conditions (n = 7-8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. The dashed line indicates the limit of the check (limit: 60 %).

1 of the 16 images has no dot: it was not judged.

Actin

Actin20 µm

The least sharp image field_6.ome.tif · Actin: 94 % of the usual sharpness · intensity display range 445 to 1,481

Actin20 µm

A typical one of the same repeat field_0.ome.tif · drug, day1 · intensity display range 445 to 1,481

**Legend: The least sharp image**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The least sharp image. The Actin channel is displayed. Images are displayed in this order: drug, day1, drug/day1/field_6.ome.tif, Actin: 94 % of the usual sharpness; drug, day1, drug/day1/field_0.ome.tif, for comparison. The intensity display range is 445 to 1,481 for all images. Scale bar: 20 µm.

DNA

DNA20 µm

The least sharp image field_6.ome.tif · DNA: 97 % of the usual sharpness · intensity display range 184 to 3,509

DNA20 µm

A typical one of the same repeat field_0.ome.tif · DMSO, day1 · intensity display range 184 to 3,509

**Legend: The least sharp image**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

The least sharp image. The DNA channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_6.ome.tif, DNA: 97 % of the usual sharpness; DMSO, day1, DMSO/day1/field_0.ome.tif, for comparison. The intensity display range is 184 to 3,509 for all images. Scale bar: 20 µm.

This assumes: most images of a repeat are sharp: each is compared with them only. A blur of about 1 pixel, or one that all images share, is mostly missed.

**Details**

**Dig into the numbers: sharpness of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

measure | channel | planes | lowest | median | highest

Normalised variance | Actin | 16 | 0.000908109 | 0.834735 | 3.03882

Normalised variance | DNA | 16 | 0.000892164 | 3.59021 | 15.6544

Tenengrad (central differences) | Actin | 16 | 0.000908408 | 0.0828089 | 0.318809

Tenengrad (central differences) | DNA | 16 | 0.000900852 | 0.698057 | 3.01098

Variance of the Laplacian | Actin | 16 | 0.0181648 | 0.525725 | 2.02694

Variance of the Laplacian | DNA | 16 | 0.0180621 | 4.4781 | 19.298

Neighbour correlation at 1 px | Actin | 16 | -0.000870378 | 0.948847 | 0.952452

Neighbour correlation at 1 px | DNA | 16 | -0.00644574 | 0.903529 | 0.905315

Neighbour correlation at 4 px | Actin | 16 | 0.00157039 | 0.795768 | 0.810489

Neighbour correlation at 4 px | DNA | 16 | 0.000548854 | 0.621227 | 0.633858

Neighbour correlation at 16 px | Actin | 16 | 0.00411865 | 0.225055 | 0.254336

Neighbour correlation at 16 px | DNA | 16 | -0.0601094 | -0.0550564 | -0.000907049

Local variance, median tile | Actin | 16 | 0.000903522 | 0.214929 | 0.901104

Local variance, median tile | DNA | 16 | 2.72473e-06 | 0.000293474 | 0.000894777

Local variance, 10th percentile tile | Actin | 16 | 0 | 0.000169699 | 0.000843881

Local variance, 10th percentile tile | DNA | 16 | 2.32585e-06 | 0.000260639 | 0.000808386

Unevenness of tile means | Actin | 16 | 0.00143631 | 0.635167 | 1.17686

Unevenness of tile means | DNA | 16 | 0.00117553 | 0.911511 | 1.81874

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

- Saturated signal in 1 image (1,386 pixels).

- The most saturated: 100 % of the signal of an image (DMSO/day1/field_3.ome.tif, DNA: 1,386 pixels). Those spots are brighter than measured. An image is named from 5 % of its signal or 1 % of all its pixels, so a few pixels are enough where the signal is small.

- Not assessed: whether the signal is too weak.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Saturated part of the signal of each image**

How to read this

Each dot is one image, in its most saturated channel: the share of its signal (the pixels above the image's own threshold) that is at the highest value the files can hold. No statistical test was performed.

For a figure legend

Saturated part of the signal of each image. Each dot represents one field of view (pixels at the highest value as a share of the pixels above the Otsu threshold, in the channel with the largest share). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Red circles indicate fields of view named by this check. The dashed line indicates the limit of the check (limit: 5 %). The channel is written beside the values furthest beyond the limit.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Saturated pixels of each image**

How to read this

Each dot is one image, in its most saturated channel: the share of all its pixels, the background included, that is at the highest value the files can hold. No statistical test was performed.

For a figure legend

Saturated pixels of each image. Each dot represents one field of view (pixels at the highest value as a share of all pixels, in the channel with the largest share). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Red circles indicate fields of view named by this check. The dashed line indicates the limit of the check (limit: 1 %). The channel is written beside the values furthest beyond the limit.

DNA20 µm

Look at this one first field_3.ome.tif · saturated, in blue: 100 % of the signal · intensity display range 184 to 3,585

DNA

A typical one of the same repeat field_5.ome.tif · DMSO, day1 · intensity display range 184 to 3,585 · no scale bar: pixel size not known

**Legend: Images with a signal that is cut off**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Pixels that are cut off are blue. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images with a signal that is cut off. The DNA channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_3.ome.tif, saturated, in blue: 100 % of the signal; DMSO, day1, DMSO/day1/field_5.ome.tif, for comparison. Pixels at the highest value (65,535) are shown in blue. The intensity display range is 184 to 3,585 for all images. Scale bar: 20 µm. Images without a scale bar have no known pixel size.

### Intensity range used in each channel

As a share of 65,535, the highest value the files can hold. Usual image: the median of all images, each by its 99.8th percentile. Shown only: no limit, no warning.

channel | usual image | highest pixel | highest value | pixels at it | image

Actin | 1.89 % | 2.31 % | 1,511 | 1 | drug/day1/field_5.ome.tif

DNA | 5.43 % | 100 % | 65,535 | 1,386 | DMSO/day1/field_3.ome.tif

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

## Which images are unlike the others? ⚠️ Please check

- 4 images are unlike the others of their repeat.

- Each image is compared with the other images of its condition and biological repeat, in ten measures of each channel.

- An image is named above 2.5 times the usual distance from the others: 4 of the 16 images compared.

- The most unusual image: DMSO/day1/field_2.ome.tif, in DNA (68.9 times the usual distance).

- 2 of the 4 images are in one well or dish: DMSO, day1, not described.

- Not assessed: a fault no larger than the differences within a small, varied group of images.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distance of each image from the other images of its biological repeat**

How to read this

Each dot is one image, in its most unusual channel. Ten measures of the image are compared with the other images of its condition and biological repeat and give one distance. 1 is the usual image of the experiment. The axis is logarithmic: equal steps are equal ratios. No statistical test was performed.

For a figure legend

Distance of each image from the other images of its biological repeat. Each dot represents one field of view (distance from the other images of the same condition and biological repeat, relative to the median image of the experiment). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. Red circles indicate fields of view named by this check. Values are displayed on a logarithmic scale. The dashed line indicates the limit of the check (limit: 2.5). The channel is written beside the values furthest beyond the limit.

DNA20 µm

Look at this one first field_2.ome.tif · 68.9 times the usual distance from the others, most in DNA · intensity display range 184 to 3,411 · dim on the grey range it shares: a weak signal can still look black here

DNA20 µm

A typical one of the same repeat (numbers 1, 3) field_1.ome.tif · DMSO, day1 · intensity display range 184 to 3,411

DNA20 µm

Number 3 field_3.ome.tif · 19.3 times the usual distance from the others, most in DNA · intensity display range 184 to 3,411

Actin20 µm

Number 2 field_4.ome.tif · 48.3 times the usual distance from the others, most in Actin · intensity display range 445 to 1,497

Actin

A typical one of the same repeat (numbers 2, 4) field_5.ome.tif · drug, day1 · intensity display range 445 to 1,497 · no scale bar: pixel size not known

Actin20 µm

Number 4 field_7.ome.tif · 9.0 times the usual distance from the others, most in Actin · intensity display range 445 to 1,497

**Legend: Images unlike the others of their biological repeat**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each box holds images and the typical image they are compared with. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. Median intensity: the median of all pixels of the image, background included, so it also depends on how much of the image the sample covers. Brightest pixels: the value that only the brightest 0.2 % of the pixels pass (the 99.8th percentile). Fewer pixels than that, such as a speck of very bright debris, do not show in it. The camera's offset and the background are not taken off, so the true fold above the background is usually larger. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Images unlike the others of their biological repeat. The DNA and Actin channels are displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_2.ome.tif, 68.9 times the usual distance from the others, most in DNA; DMSO, day1, DMSO/day1/field_1.ome.tif, for comparison (DNA); DMSO, day1, DMSO/day1/field_3.ome.tif, 19.3 times the usual distance from the others, most in DNA; drug, day1, drug/day1/field_4.ome.tif, 48.3 times the usual distance from the others, most in Actin; drug, day1, drug/day1/field_5.ome.tif, for comparison (Actin); drug, day1, drug/day1/field_7.ome.tif, 9.0 times the usual distance from the others, most in Actin. All images of a channel have the same intensity display range (DNA, 184 to 3,411; Actin, 445 to 1,497). Scale bar: 20 µm. Images without a scale bar have no known pixel size.

lower than the others higher than the others

Above the limit, named

Next most unusual, not named

**Legend: Measures of the most unusual fields of view**

How to read this

One row is one image in its most unusual channel, with its distance from the others. A number says by how many spreads a measure is above (+) or below (−) the other images of the same condition and repeat; one spread is the usual difference between such images. –: not compared. Unevenness: how much the intensity differs across the image. Amount of stain: the share of pixels above the stain threshold. Stain threshold: the intensity that best splits the image in two, stain and background (Otsu). Stain apart from background: how well that threshold splits them (Otsu separation). Contrast: the variance divided by the squared mean. Texture, and coarse texture: how alike pixels 4 and 16 apart are (correlation). Intensity variety: how evenly the pixels are spread over the intensities (entropy). Brightest pixels: the 99.8th percentile. No statistical test was performed.

For a figure legend

Measures of the most unusual fields of view. Each row is one field of view, in its most unusual channel, with its distance from the other fields of view of the same condition and biological repeat. Numbers indicate the difference of each measure from the median of the other fields of view, in robust standard deviations. Blue, lower; red, higher; the shade changes at 1.5, 3 and 6.

### What to do

This may come from another finding. Look there first: 1 pair of images is the same file; Saturated signal in 1 image (1,386 pixels)

- Look at the image at full size: debris, a bubble, a hole, another focus, or another part of the sample?

- If the image is faulty, leave it out and note why. If the cells differ, keep it.

- To leave it out, list it under “Exclude images” in the notebook, or add --exclude IMAGE on the command line, then run preprocessing again.

This assumes: most images of a repeat are good. An image is only compared with the others of its condition and repeat.

**Details**

### 4 images are unlike the others of their repeat

More than 2.5 times as far from the other images of the same condition and repeat as the usual image of the experiment is from its own, in brightness, unevenness, amount of stain, contrast and texture together.

image | how far from the others | outlines

DMSO/day1/field_2.ome.tif | 68.9 times the usual distance from the others, most in DNA | Outlines in this image: Cells: 9 (the others: 9), Nuclei: 9 (the others: 9)

drug/day1/field_4.ome.tif | 48.3 times the usual distance from the others, most in Actin | Outlines in this image: Cells: 3 (the others: 3), Nuclei: 9 (the others: 9)

DMSO/day1/field_3.ome.tif | 19.3 times the usual distance from the others, most in DNA | Outlines in this image: Cells: 9 (the others: 9), Nuclei: 9 (the others: 9)

drug/day1/field_7.ome.tif | 9.0 times the usual distance from the others, most in Actin | Outlines in this image: Cells: 3 (the others: 3), Nuclei: 9 (the others: 9)

**Dig into the numbers: other measures of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

measure | channel | planes | lowest | median | highest

Otsu threshold | Actin | 16 | 3 | 223.5 | 485

Otsu threshold | DNA | 16 | 199 | 223 | 225

Otsu separation | Actin | 16 | 0.637487 | 0.991811 | 0.996332

Otsu separation | DNA | 16 | 0.6383 | 0.995409 | 1

Share above the Otsu threshold | Actin | 16 | 0.239531 | 0.256348 | 0.504805

Share above the Otsu threshold | DNA | 16 | 0.0480469 | 0.0533008 | 0.495469

Entropy | Actin | 16 | 1.63251 | 2.28525 | 4.63407

Entropy | DNA | 16 | 0.303732 | 0.440128 | 4.61991

**What each measure is**

measure | column of image_qc.csv | what it is | range | what else changes it

Otsu threshold | otsu_threshold | The two-class Otsu threshold of the plane's histogram. | in the image's intensity units | Two-class Otsu always splits, also a histogram with one mode.

Otsu separation | otsu_separation | Between-class variance at the Otsu threshold over the total variance. | 0 to 1 | How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Share above the Otsu threshold | foreground_fraction | Share of the finite pixels above the Otsu threshold. | 0 to 1 | Not the area the objects cover: on unimodal noise it is about 0.5.

Entropy | entropy | Shannon entropy of the histogram regrouped into 64 bins over the plane's own range. | 0 to 6 bits | Relative to the plane's own minimum and maximum, so one bright pixel changes it.

## Is any image there twice? ⚠️ Please check

- 1 pair of images is the same file.

- 67 pairs of images compared.

- Not assessed: 3 of 16 images (almost no signal, or too few things in the image to tell one field from another (1 image); another pixel size than the rest, or none known, so not compared with the rest (2 images)).

Actin20 µm

DMSO, day1 field_1.ome.tif · the same file · intensity display range 185 to 1,233

Actin20 µm

drug, day1 field_7.ome.tif · intensity display range 185 to 1,233

**Legend: Two images that may show the same field, side by side**

How to read this

The two pictures of a row are a pair. The first line says where each is from; the first picture also says how the two are alike. Pictures of one channel share one display range, so their intensities can be compared by eye.

For a figure legend

Two images that may show the same field, side by side. The Actin channel is displayed. Images are displayed in this order: DMSO, day1, DMSO/day1/field_1.ome.tif; drug, day1, drug/day1/field_7.ome.tif. The intensity display range is 185 to 1,233 for all images. Scale bar: 20 µm.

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

- Each mask is drawn on the channel in which it stands out most: Cells on Actin, Nuclei on DNA. The description does not say from which channel they were made.

- Not assessed: whether the outlines are right: look at them yourself.

Cells ⚠

Shown on Actin, where inside and outside the outlines differ most; magenta lines.

Actin20 µm

DMSO field_2.ome.tif · Cells on Actin · no channel clearly differs inside these outlines · intensity display range 184 to 215

Actin20 µm

drug field_7.ome.tif · Cells on Actin · no channel clearly differs inside these outlines · intensity display range 185 to 1,233

Actin20 µm

DMSO field_0.ome.tif · Cells on Actin · intensity display range 185 to 1,225

Actin

drug field_5.ome.tif · Cells on Actin · intensity display range 445 to 1,497 · no scale bar: pixel size not known

**Legend: Segmentation of Cells in the images a check names, then in one image of each condition**

How to read this

Look for Cells that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Segmentation of Cells in the images a check names, then in one image of each condition. The Actin channel is displayed. Images are displayed in this order: DMSO, drug, DMSO, drug. The magenta lines highlight the outlines of Cells. The intensity display range was adjusted for each image (184 to 215; 185 to 1,233; 185 to 1,225; 445 to 1,497). Scale bar: 20 µm. Images without a scale bar have no known pixel size.

Nuclei ⚠

Shown on DNA, where inside and outside the outlines differ most; magenta lines.

DNA20 µm

DMSO field_2.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · intensity display range 184 to 215

DNA20 µm

DMSO field_6.ome.tif · Nuclei on DNA · no channel clearly differs inside these outlines · intensity display range 184 to 3,620

DNA20 µm

DMSO field_0.ome.tif · Nuclei on DNA · intensity display range 184 to 3,509

DNA

drug field_5.ome.tif · Nuclei on DNA · intensity display range 185 to 3,672 · no scale bar: pixel size not known

**Legend: Segmentation of Nuclei in the images a check names, then in one image of each condition**

How to read this

Look for Nuclei that are merged, split, missing or outlined on the background. If another channel shows their border better, judge them there. The lines are the outlines of the mask file, drawn on the channel named above the pictures. An outline that follows its object lies on its edge. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them. Orange frame: an image that a check names.

For a figure legend

Segmentation of Nuclei in the images a check names, then in one image of each condition. The DNA channel is displayed. Images are displayed in this order: DMSO, DMSO, DMSO, drug. The magenta lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (184 to 215; 184 to 3,620; 184 to 3,509; 185 to 3,672). Scale bar: 20 µm. Images without a scale bar have no known pixel size.

### What to do

This may come from another finding. Look there first: 1 pair of images is the same file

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

### The image these outlines follow least, and more images

Actin20 µm

drug field_6.ome.tif · Cells on Actin · the image these outlines follow least · intensity display range 445 to 1,483

Actin

DMSO field_5.ome.tif · Cells on Actin · intensity display range 184 to 1,242 · no scale bar: pixel size not known

DNA

DMSO field_5.ome.tif · Nuclei on DNA · intensity display range 184 to 3,585 · no scale bar: pixel size not known

Actin20 µm

drug field_0.ome.tif · Cells on Actin · intensity display range 445 to 1,481

DNA20 µm

drug field_0.ome.tif · Nuclei on DNA · intensity display range 184 to 3,464

**Legend: The image these outlines follow least, and more images**

How to read this

The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. Each picture has its own display range, so intensities cannot be compared by eye between them.

For a figure legend

The image these outlines follow least, and more images. The Actin and DNA channels are displayed. Images are displayed in this order: drug (Actin, Cells), DMSO (Actin, Cells), DMSO (DNA, Nuclei), drug (Actin, Cells), drug (DNA, Nuclei). The magenta lines highlight the outlines of Cells. The magenta lines highlight the outlines of Nuclei. The intensity display range was adjusted for each image (445 to 1,483; 184 to 1,242; 184 to 3,585; 445 to 1,481; 184 to 3,464). Scale bar: 20 µm. Images without a scale bar have no known pixel size.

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

### Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Cells | instances | one object per label | 16 | 96 | 1

Nuclei | instances | one object per label | 16 | 144 | 1

Every mask file and its state:

Every mask file (mask_representation.json)

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Does every object have an outline? ⚠️ Please check

- Many Cells may have no outline in drug.

- Cells: the bright area is 3.0 times the outlined area in drug. The limit is 1.5 (lowest condition: DMSO, 1.0).

- Not assessed: merged and split objects.

Cells ⚠

Actin20 µm

drug field_1.ome.tif · Cells on Actin · bright area / outlined area: 3.0 · intensity display range 185 to 1,457

Actin20 µm

DMSO field_0.ome.tif · Cells on Actin · bright area / outlined area: 1.0 · intensity display range 185 to 1,457

**Legend: Segmentation of Cells**

How to read this

The image whose value is nearest to the median of the condition named, beside that of the condition with the lowest median. Look for bright objects without a line around them. Pictures of one channel share one display range, so their intensities can be compared by eye. Orange frame: an image that a check names.

For a figure legend

Segmentation of Cells. The Actin channel is displayed. Images are displayed in this order: drug; DMSO. The magenta lines highlight the outlines of Cells. The intensity display range is 185 to 1,457 for all images. Scale bar: 20 µm.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Bright area divided by outlined area, Cells on Actin**

How to read this

Each dot is one image. About 1: the outlines cover the stain. Higher: the stain covers more of the image than the outlines do. The black line is the median of a condition. A condition is named when its black line is at the dashed line (1.5) or above. No statistical test was performed.

For a figure legend

Bright area divided by outlined area, Cells on Actin. Each dot represents one field of view (area of the Actin channel above its own threshold, divided by the area inside the outlines). Colours indicate the conditions (n = 7 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. The black lines indicate the median of each condition. The dashed line indicates the limit of the check (limit: 1.5).

2 of the 16 images have no dot: they were not judged.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Cells in each image**

How to read this

Each dot is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Cells in each image. Each dot represents one field of view (number of outlines of Cells). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

Nuclei

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Bright area divided by outlined area, Nuclei on DNA**

How to read this

Each dot is one image. About 1: the outlines cover the stain. Higher: the stain covers more of the image than the outlines do. The black line is the median of a condition. A condition is named when its black line is at the dashed line (1.5) or above. No statistical test was performed.

For a figure legend

Bright area divided by outlined area, Nuclei on DNA. Each dot represents one field of view (area of the DNA channel above its own threshold, divided by the area inside the outlines). Colours indicate the conditions (n = 6-7 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other. The black lines indicate the median of each condition. The dashed line indicates the limit of the check (limit: 1.5).

3 of the 16 images have no dot: they were not judged.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Outlines of Nuclei in each image**

How to read this

Each dot is one image, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

Outlines of Nuclei in each image. Each dot represents one field of view (number of outlines of Nuclei). Colours indicate the conditions (n = 8 fields of view per repeat, one biological repeat). Biological repeats are displayed next to each other.

### What to do

- Open a few images of drug with their masks, and a few of the other conditions: are there objects without an outline?

- Look too at the conditions without a warning whose value is higher than the others': with fewer missed objects, a condition is not named.

- If objects were missed, correct the segmentation before you count or measure.

This assumes: each outline is one object, and a stain covers about as much beyond its outlines in every condition.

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

- Outlines of Cells per image, median (lowest to highest): DMSO 9; drug 3; the border cuts 33 % of them.

- Outlines of Nuclei per image, median (lowest to highest): DMSO 9; drug 9.

**Dig into the numbers: outlines in each condition**

condition | Cells per image | Nuclei per image | outlines

DMSO | 9 | 9 | the outlines of Cells, Nuclei may be wrong in 2 images

drug | 3 | 9 | many Cells may have no outline; the outlines of Cells, Nuclei may be wrong in 1 image

Per image: the median; in brackets, the lowest and the highest.

“No warning” in the table is about the outlines only: a condition can have another finding, such as its background.

**How the outlines are counted**

- Cells: median number of whole outlines per image: DMSO 5, drug 2 (single images: 1 to 8); the border cuts 33 % of them (median of the images)

- Nuclei: median number of whole outlines per image: DMSO 9, drug about 8 (single images: 7 to 9); the image border cuts some outlines, but usually none in an image

How outlines are counted: one per label of the mask file. An outline that touches the image border is cut, not whole. One in several pieces is one outline. Every one counts, however small: specks left by the segmentation count too, so an image that really has few can be missed.

- Cells: the image border cuts 34 of 96 outlines (35 %). A cut outline shows only part of its object: its size and shape are not those of the whole object. Large objects are cut more often, so keeping only whole ones favours small ones.

- Nuclei: the image border cuts 8 of 144 outlines (6 %).

## How do the masks fit together? ✅ Nothing found

- Looked for and not found: masks that each lie inside one another (16 of 16 images).

- Not assessed: whether two overlapping objects belong together in the sample.

### Relationships

- No mask lies inside another, or is grouped by another.

This assumes: an object belongs to the one that holds most of its pixels.

**Details**

**Dig into the numbers: every pair of masks**

No mask lies inside another, or is grouped by another.

Thresholds: the defaults.

From mask_relationships.json, SHA-256 CHECKSUM.

## What was not checked?

- Not in this run: Z step and time step: no file of this run holds several slices or time points. Films: this run has none. Z-stacks: this run keeps none in 3-D. Tissue: this run has no colour images.

### No check looks for:

- debris

- seams and empty tiles of stitched images

- where on the plate the images were taken

- the exposure, the laser or lamp power and the gain: these settings are not read from the files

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
