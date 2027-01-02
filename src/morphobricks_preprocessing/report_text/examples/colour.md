# MorphoBricks preprocessing report

Experiment folder images: what was read, what was checked, and what to look at before you analyse.

This page describes the run of DATE, written by the mask step. Your images were not changed. The page works without internet.

## What did I image?

- 12 images: 2 conditions, 3 biological repeats in each.

- Colour images (RGB).

- No control is marked.

condition | patient1 | patient2 | patient3 | all images

healthy | 2 | 2 | 2 | 6

tumour | 2 | 2 | 2 | 6

colour image

Colour image core_0.tif · intensity display range set for each channel · no scale bar: pixel size not known

**Legend: Representative image of the healthy condition**

How to read this

The image shown is the one whose quality measures, in all its channels, lie nearest to the median of its condition. An image named by a check of the image itself is shown only when there is no other; checks of masks, tissue and repeated slices do not count here. It is from biological repeat patient1. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

Representative image of the healthy condition. [Sample, staining] was imaged using [microscope, objective]. The intensity display range was adjusted for each channel. No scale bar: there is no size in micrometres. Image selected from 6 images, three biological repeats.

This assumes: the folder names say what was done: conditions and repeats are read from them.

**Details**

condition | compared with | biological repeats | wells or dishes | images

healthy | none | 3 | not described | 6

tumour | none | 3 | not described | 6

### Images per technical repeat

condition | biological repeat | technical repeat | images

healthy | patient1 | not described | 2

healthy | patient2 | not described | 2

healthy | patient3 | not described | 2

tumour | patient1 | not described | 2

tumour | patient2 | not described | 2

tumour | patient3 | not described | 2

Data (CSV)

Every biological repeat has the number of images the description declares.

The folders were confirmed as biological repeats on 2026-01-01.

## What should I look at first?

- 1 thing to check.

- Give the pixel size: 12 of 12 images have none

- No single image is named by a check (12 images). The findings on whole repeats, conditions or the experiment concern more images.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; an image with too many saturated pixels; a mask file that does not fit its image, and outlines that follow no channel; an image with much less tissue than the others, and an image that is nearly all tissue or shows no clear glass

- Not checked, or only in part: Are the repeats of each condition alike?; Is the light even across the image?; Is every image in focus?; Which images are unlike the others?; Is any image there twice?

**Details**

what was found | section | images | can look like a difference between conditions

1 | Give the pixel size: 12 of 12 images have none | Were all my images read, with the right size? | - | no

## Were all my images read, with the right size? ⚠️ Please check

- Give the pixel size: 12 of 12 images have none.

- Every image has 320 × 320 pixels (height × width). The pixel size is not known.

### What to do

- Find it in the microscope's settings or in the original files.

- State it on the notebook's pixel size card. On the command line, with your folder and your number: morphobricks-preprocessing calibrate FOLDER --size . XY NUMBER um

- Run preprocessing again. No pixel value changes.

This assumes: the pixel size in the files, or the one you gave, is that of the microscope.

**Details**

### Give the pixel size: 12 of 12 images have none

Without it, nothing in these images can be measured in micrometres. The magnification could still differ between the images.

recorded

Pixel type | uint8

Image type | colour (RGB)

Z projection | not known: this run did not project the images, and does not record whether that was done before

Stored axes | YXS

Channels, in the order of the file | R, G, B

Size of the images | Every image has 320 × 320 pixels (height × width). The pixel size is not known.

Pixel size of X and Y recorded | 0 of 12 images

Calibration file | none

Experiment folder | images

### Pixel sizes

X | X from | Y | Y from | images

not recorded | - | not recorded | - | 12

### Dimensions

stored axes | roles | roles from | planes per image | images

YXS | YXC | header | 1 | 12

channel ID | declared name | names in the image headers

B | none | none in the headers

G | none | none in the headers

R | none | none in the headers

### Channels of the files, in stored order

condition | biological repeat | technical repeat | channel IDs | header names | images

healthy | patient1 | not described | R, G, B | none | 2

healthy | patient2 | not described | R, G, B | none | 2

healthy | patient3 | not described | R, G, B | none | 2

tumour | patient1 | not described | R, G, B | none | 2

tumour | patient2 | not described | R, G, B | none | 2

tumour | patient3 | not described | R, G, B | none | 2

## Are the repeats of each condition alike? ➖ Partly checked

- Each biological repeat is compared with the other repeats of the same condition.

- Looked for and not found: a large difference in intensity between the repeats of a condition (12 of 12 images).

- All repeats of a condition have about the same intensity.

- Not assessed: B in healthy, tumour (no image of the condition has pixels in the channel); G in healthy, tumour (no image of the condition has pixels in the channel); R in healthy, tumour (no image of the condition has pixels in the channel); the exposure, the laser or lamp power and the gain (they are not read from the files).

R

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the R channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the R channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the intensities of the tissue pixels; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

G

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the G channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the G channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the intensities of the tissue pixels; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

B

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Differences between the biological repeats of each condition in the B channel**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Bold: named by a check. Only the intensity (two columns) and the focus have a limit; the other columns are shown to compare. Folds in the text are the highest repeat divided by the lowest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition in the B channel. For each measure, the mean of the images of a biological repeat was divided by the mean of the other biological repeats of the same condition. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Ratios in bold were flagged by a check. Measures: median intensity, median of the intensities of the tissue pixels; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal intensity does not prove it. Only then does a difference come from the staining or the biology.

**Details**

R

**Legend: Measures of the R channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: patient1, patient2, patient3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Not every image has a value of: brightest pixels, background, focus. No statistical test was performed.

For a figure legend

Measures of the R channel in each biological repeat. Each dot represents one image (n = 2 images per repeat, three biological repeats). (A) median intensity, median of the intensities of the tissue pixels; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). The black lines indicate the mean of each repeat.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median, with the glass | 99.8th pct

healthy | patient1 | 2 | 204800 | 106 | 239 | 250

healthy | patient2 | 2 | 204800 | 107 | 241 | 250

healthy | patient3 | 2 | 204800 | 106 | 239 | 250

tumour | patient1 | 2 | 204800 | 107 | 240 | 250

tumour | patient2 | 2 | 204800 | 106 | 239 | 250

tumour | patient3 | 2 | 204800 | 106 | 221 | 249

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the median intensity of each image: the two values of one image differ.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the R channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the R channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 68 intensities are drawn for each line.

G

**Legend: Measures of the G channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: patient1, patient2, patient3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Not every image has a value of: brightest pixels, background, focus. No statistical test was performed.

For a figure legend

Measures of the G channel in each biological repeat. Each dot represents one image (n = 2 images per repeat, three biological repeats). (A) median intensity, median of the intensities of the tissue pixels; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). The black lines indicate the mean of each repeat.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median, with the glass | 99.8th pct

healthy | patient1 | 2 | 204800 | 66 | 239 | 250

healthy | patient2 | 2 | 204800 | 68 | 241 | 250

healthy | patient3 | 2 | 204800 | 66 | 239 | 250

tumour | patient1 | 2 | 204800 | 67 | 240 | 250

tumour | patient2 | 2 | 204800 | 66 | 239 | 250

tumour | patient3 | 2 | 204800 | 66 | 214 | 249

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the median intensity of each image: the two values of one image differ.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the G channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the G channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 94 intensities are drawn for each line.

B

**Legend: Measures of the B channel in each biological repeat**

How to read this

One plot for each measure of the map. Each point is one image, by condition and biological repeat (left to right: patient1, patient2, patient3). Lines: the mean of each repeat, which the map compares. Each vertical axis has its own scale and starts at 0. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. Not every image has a value of: brightest pixels, background, focus. No statistical test was performed.

For a figure legend

Measures of the B channel in each biological repeat. Each dot represents one image (n = 2 images per repeat, three biological repeats). (A) median intensity, median of the intensities of the tissue pixels; (B) brightest pixels, 99.8th percentile of the pixel intensities; (C) background, intensity below which 1 % of the pixels lie; (D) focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; (E) unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; (F) amount of stain, share of the pixels above the Otsu threshold; (G) texture, correlation between pixels 4 apart. Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). The black lines indicate the mean of each repeat.

**All pixels of each repeat together**

condition | biological repeat | planes | pixels | 1st pct | median, with the glass | 99.8th pct

healthy | patient1 | 2 | 204800 | 136 | 239 | 250

healthy | patient2 | 2 | 204800 | 138 | 241 | 250

healthy | patient3 | 2 | 204800 | 136 | 239 | 250

tumour | patient1 | 2 | 204800 | 137 | 240 | 250

tumour | patient2 | 2 | 204800 | 136 | 239 | 250

tumour | patient3 | 2 | 204800 | 136 | 214 | 249

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the median intensity of each image: the two values of one image differ.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Distribution of the pixel intensities of the B channel**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect. No statistical test was performed.

For a figure legend

Distribution of the pixel intensities of the B channel. Each line represents one biological repeat: the cumulative distribution of the intensities of all its pixels, from the 0.1th to the 99.9th percentile. Colours indicate the conditions (three biological repeats per condition). At most 93 intensities are drawn for each line.

Each repeat's value is the mean of its images' values, for the median intensity and for the brightest pixels (for a stain that covers less than half of an image). Median intensity: the median of the stained pixels of the image, the bare glass left out, so an image with less tissue does not have a higher one for that. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

The focus of the repeats was not judged everywhere: colour images have no such check.

### Not assessed

condition | channel | measurement | why no ratio

healthy | B | brightest pixels | no image of the condition has pixels in the channel

healthy | G | brightest pixels | no image of the condition has pixels in the channel

healthy | R | brightest pixels | no image of the condition has pixels in the channel

tumour | B | brightest pixels | no image of the condition has pixels in the channel

tumour | G | brightest pixels | no image of the condition has pixels in the channel

tumour | R | brightest pixels | no image of the condition has pixels in the channel

**Dig into the numbers: every comparison of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats of each condition, in each channel**

How to read this

Each square is one condition and channel: the repeat with the highest intensity divided by the one with the lowest, in the median intensity. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. No statistical test was performed.

For a figure legend

Differences between the biological repeats of each condition, in each channel. The highest mean of a biological repeat was divided by the lowest; the mean of a repeat is that of its images (median of the intensities of the tissue pixels). The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold (three biological repeats per condition). Ratios in bold were flagged by a check (from 1.5-fold).

**Every comparison**

condition | channel | measurement | fold | lowest | highest | flagged

healthy | G | median intensity | 1 | patient2 (158) | patient1 (159) | no

healthy | B | median intensity | 1 | patient2 (188) | patient1 (189) | no

healthy | R | median intensity | 1 | patient2 (220) | patient1 (221) | no

tumour | B | median intensity | 1 | patient1 (189) | patient1 (189) | no

tumour | G | median intensity | 1 | patient1 (159) | patient1 (159) | no

tumour | R | median intensity | 1 | patient1 (221) | patient1 (221) | no

## Do the conditions differ within a repeat? To know

- healthy is divided by tumour in each biological repeat.

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions (12 of 12 images).

- The largest difference in intensity is 1× (G, median intensity: healthy ÷ tumour in patient3). It is shown, not judged.

- Not assessed: the exposure, the laser or lamp power and the gain (they are not read from the files).

R

healthy ÷ tumour: alike 2.6× or more, up or down

**Legend: Difference between healthy and tumour within each biological repeat in the R channel**

How to read this

Each square is one repeat: the mean of the images of healthy divided by the mean of the images of tumour in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between healthy and tumour within each biological repeat in the R channel. For each measure, the mean of the images of healthy was divided by the mean of the images of tumour in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the intensities of the tissue pixels; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

G

healthy ÷ tumour: alike 2.6× or more, up or down

**Legend: Difference between healthy and tumour within each biological repeat in the G channel**

How to read this

Each square is one repeat: the mean of the images of healthy divided by the mean of the images of tumour in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between healthy and tumour within each biological repeat in the G channel. For each measure, the mean of the images of healthy was divided by the mean of the images of tumour in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the intensities of the tissue pixels; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

B

healthy ÷ tumour: alike 2.6× or more, up or down

**Legend: Difference between healthy and tumour within each biological repeat in the B channel**

How to read this

Each square is one repeat: the mean of the images of healthy divided by the mean of the images of tumour in that repeat. 1× is alike; the colours are explained above the map. A dash: no value to compare. Background: the darkest pixels. Focus: how much fine detail the image has. Unevenness: how much the intensity differs across the image. Amount of stain: the share of the image that is stained. Texture: how alike pixels 4 apart are. No column has a limit: all are shown to compare. A difference can come from the condition, the staining or the imaging. No statistical test was performed.

For a figure legend

Difference between healthy and tumour within each biological repeat in the B channel. For each measure, the mean of the images of healthy was divided by the mean of the images of tumour in the same biological repeat. The ratios are displayed as numbers and as shades of blue, the strongest from 2.6-fold up or down (three biological repeats per condition). Measures: median intensity, median of the intensities of the tissue pixels; brightest pixels, 99.8th percentile of the pixel intensities; background, intensity below which 1 % of the pixels lie; focus, change of the intensity over 1 to 2 pixels divided by that over 1 to 16 pixels; unevenness, standard deviation of the mean intensities of the tiles of the image divided by their mean; amount of stain, share of the pixels above the Otsu threshold; texture, correlation between pixels 4 apart.

This assumes: the conditions of a repeat were stained and imaged alike, which this page cannot see. Only then does a difference between them come from the condition.

**Details**

### How each condition was imaged, and its intensity

condition | B: median intensity, tissue only | B: brightest pixels | G: median intensity, tissue only | G: brightest pixels | R: median intensity, tissue only | R: brightest pixels

healthy | 189 | - | 159 | - | 221 | -

tumour | 189 | - | 159 | - | 221 | -

The intensity is the median of the images of the condition. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

**Dig into the numbers: the intensity of each repeat, by condition**

R

**Legend: Intensity of the R channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: patient1, patient2, patient3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the R channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeats | planes | lowest median, with the glass | highest

healthy | 3 | 6 | 239 | 241

tumour | 3 | 6 | 221 | 240

G

**Legend: Intensity of the G channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: patient1, patient2, patient3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the G channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeats | planes | lowest median, with the glass | highest

healthy | 3 | 6 | 239 | 241

tumour | 3 | 6 | 214 | 240

B

**Legend: Intensity of the B channel in each condition**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition and biological repeat (left to right: patient1, patient2, patient3). A condition with more images or time points does not weigh more. The vertical axis starts at 0. No statistical test was performed.

For a figure legend

Intensity of the B channel in each condition. Each dot represents one biological repeat: the median of the pixel intensities, its images taken together (three biological repeats per condition). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeats | planes | lowest median, with the glass | highest

healthy | 3 | 6 | 239 | 241

tumour | 3 | 6 | 214 | 240

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the median intensity of each image: the two values of one image differ.

## Is the signal too bright or cut off? ✅ Nothing found

- Looked for and not found: an image with too many saturated pixels (12 of 12 images).

- Not assessed: whether the signal is too weak.

This assumes: a signal is cut off only at 0 and at the highest value the files or the camera can hold.

**Details**

- Level of the empty glass (255 is the highest value), usually R 241, G 241, B 242; lowest 214 in core_5.tif. The pictures here are stretched for display, so glass looks white also where it is darker.

- Pixels at 0: not looked for in colour images.

### Saturated pixels in every image

image | channel | saturated, of the image | saturated, of its signal | signal, of the image

healthy/patient1/core_0.tif | G | less than 0.001 % | - | -

healthy/patient1/core_0.tif | R | less than 0.001 % | - | -

healthy/patient1/core_3.tif | B | less than 0.001 % | - | -

healthy/patient1/core_3.tif | G | less than 0.001 % | - | -

healthy/patient2/core_4.tif | B | less than 0.001 % | - | -

healthy/patient2/core_4.tif | G | less than 0.001 % | - | -

healthy/patient2/core_4.tif | R | less than 0.001 % | - | -

healthy/patient3/core_2.tif | B | less than 0.001 % | - | -

healthy/patient3/core_2.tif | G | less than 0.001 % | - | -

tumour/patient1/core_3.tif | G | less than 0.001 % | - | -

tumour/patient2/core_1.tif | B | less than 0.001 % | - | -

tumour/patient2/core_1.tif | G | less than 0.001 % | - | -

tumour/patient2/core_4.tif | B | less than 0.001 % | - | -

tumour/patient2/core_4.tif | R | less than 0.001 % | - | -

The share of all pixels of the image that are at the highest value the files can hold, the empty background included. The other 22 of 36 image channels have none. These are colour images: bare, white glass can be at the highest value in all three colours, which says nothing about the stains. Where one colour has a larger share than the others, some pixels are at it in some colours only: tinted glass, or a strong stain whose colour is cut off. No image is flagged for either.

## Which images are unlike the others? ➖ Not checked

- Not assessed: this question (too few images in each biological repeat to compare one with the others).

**Details**

B

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: B: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

B: median intensity of each image, compared within each condition. Each square represents one image, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the intensities of the tissue pixels relative to the median of the images of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 images per repeat, three biological repeats).

G

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: G: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

G: median intensity of each image, compared within each condition. Each square represents one image, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the intensities of the tissue pixels relative to the median of the images of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 images per repeat, three biological repeats).

R

dimmer brighter than the median of its condition (ends: 2.4× or more)

**Legend: R: median intensity of each image, compared within each condition**

How to read this

Each square is one image, beside the others of its biological repeat; its colour is its ratio to the median of its condition. Grey: about the same. Odd squares side by side: a whole repeat can be dim or bright. It has no frame for that, as a check compares an image with those of its own repeat. 2 images in each block of squares. Conditions are not compared with each other. No statistical test was performed.

This assumes: most images of a repeat are good.

For a figure legend

R: median intensity of each image, compared within each condition. Each square represents one image, arranged by condition (rows) and biological repeat (blocks). Colours indicate the median of the intensities of the tissue pixels relative to the median of the images of the condition (blue, lower; red, higher; strongest colour from 2.4-fold) (n = 2 images per repeat, three biological repeats).

Limits: more than 3 robust deviations from the others, more than 1 % saturated pixels, comparisons with at least 5 images, biological repeats 1.5-fold apart or more.

**Dig into the numbers: other measures of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Otsu threshold

Otsu threshold (otsu_threshold, in the image's intensity units): The two-class Otsu threshold of the plane's histogram.

Two-class Otsu always splits, also a histogram with one mode.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 201 | 200 | 202

healthy | patient2 | 2 | 0 | 200.5 | 199 | 202

healthy | patient3 | 2 | 0 | 202 | 202 | 202

tumour | patient1 | 2 | 0 | 201.5 | 201 | 202

tumour | patient2 | 2 | 0 | 202 | 201 | 203

tumour | patient3 | 2 | 0 | 177.5 | 153 | 202

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 171.5 | 171 | 172

healthy | patient2 | 2 | 0 | 169.5 | 168 | 171

healthy | patient3 | 2 | 0 | 172.5 | 172 | 173

tumour | patient1 | 2 | 0 | 172.5 | 172 | 173

tumour | patient2 | 2 | 0 | 171.5 | 170 | 173

tumour | patient3 | 2 | 0 | 172.5 | 172 | 173

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu threshold, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu threshold, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 121.5 | 121 | 122

healthy | patient2 | 2 | 0 | 119 | 117 | 121

healthy | patient3 | 2 | 0 | 121.5 | 120 | 123

tumour | patient1 | 2 | 0 | 120 | 120 | 120

tumour | patient2 | 2 | 0 | 120.5 | 120 | 121

tumour | patient3 | 2 | 0 | 121 | 120 | 122

Data of all the measures (CSV)

Otsu separation

Otsu separation (otsu_separation, 0 to 1): Between-class variance at the Otsu threshold over the total variance.

How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.850836 | 0.850771 | 0.850901

healthy | patient2 | 2 | 0 | 0.831751 | 0.813056 | 0.850447

healthy | patient3 | 2 | 0 | 0.850859 | 0.850779 | 0.850938

tumour | patient1 | 2 | 0 | 0.861019 | 0.851082 | 0.870956

tumour | patient2 | 2 | 0 | 0.851126 | 0.850882 | 0.85137

tumour | patient3 | 2 | 0 | 0.772082 | 0.692898 | 0.851266

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.826675 | 0.826494 | 0.826856

healthy | patient2 | 2 | 0 | 0.836309 | 0.826305 | 0.846313

healthy | patient3 | 2 | 0 | 0.826563 | 0.826224 | 0.826903

tumour | patient1 | 2 | 0 | 0.839768 | 0.827006 | 0.85253

tumour | patient2 | 2 | 0 | 0.826722 | 0.826232 | 0.827212

tumour | patient3 | 2 | 0 | 0.772251 | 0.717665 | 0.826838

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Otsu separation, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Otsu separation, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.923368 | 0.923076 | 0.92366

healthy | patient2 | 2 | 0 | 0.8716 | 0.818942 | 0.924257

healthy | patient3 | 2 | 0 | 0.9234 | 0.923174 | 0.923627

tumour | patient1 | 2 | 0 | 0.918064 | 0.913196 | 0.922933

tumour | patient2 | 2 | 0 | 0.923041 | 0.92239 | 0.923692

tumour | patient3 | 2 | 0 | 0.949913 | 0.923372 | 0.976455

Data of all the measures (CSV)

Share above the Otsu threshold

Share above the Otsu threshold (foreground_fraction, 0 to 1): Share of the finite pixels above the Otsu threshold.

Not the area the objects cover: on unimodal noise it is about 0.5.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

healthy | patient2 | 2 | 0 | 0.805127 | 0.629209 | 0.981045

healthy | patient3 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

tumour | patient1 | 2 | 0 | 0.701104 | 0.629209 | 0.772998

tumour | patient2 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

tumour | patient3 | 2 | 0 | 0.777773 | 0.629209 | 0.926338

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

healthy | patient2 | 2 | 0 | 0.805127 | 0.629209 | 0.981045

healthy | patient3 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

tumour | patient1 | 2 | 0 | 0.701104 | 0.629209 | 0.772998

tumour | patient2 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

tumour | patient3 | 2 | 0 | 0.629209 | 0.629209 | 0.629209

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Share above the Otsu threshold, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Share above the Otsu threshold, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.925933 | 0.925723 | 0.926143

healthy | patient2 | 2 | 0 | 0.960674 | 0.925273 | 0.996074

healthy | patient3 | 2 | 0 | 0.925815 | 0.925439 | 0.926191

tumour | patient1 | 2 | 0 | 0.940405 | 0.926426 | 0.954385

tumour | patient2 | 2 | 0 | 0.926182 | 0.925615 | 0.926748

tumour | patient3 | 2 | 0 | 0.926235 | 0.926133 | 0.926338

Data of all the measures (CSV)

Entropy

Entropy (entropy, 0 to 6 bits): Shannon entropy of the histogram regrouped into 64 bins over the plane's own range.

Relative to the plane's own minimum and maximum, so one bright pixel changes it.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 3.89241 | 3.87853 | 3.90629

healthy | patient2 | 2 | 0 | 3.34075 | 2.8026 | 3.87889

healthy | patient3 | 2 | 0 | 3.89673 | 3.88152 | 3.91193

tumour | patient1 | 2 | 0 | 3.7369 | 3.59127 | 3.88253

tumour | patient2 | 2 | 0 | 3.89204 | 3.87484 | 3.90925

tumour | patient3 | 2 | 0 | 4.01405 | 3.9176 | 4.1105

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 3.32084 | 3.32046 | 3.32122

healthy | patient2 | 2 | 0 | 2.78962 | 2.25345 | 3.32578

healthy | patient3 | 2 | 0 | 3.29807 | 3.27303 | 3.32311

tumour | patient1 | 2 | 0 | 3.13872 | 3.01221 | 3.26522

tumour | patient2 | 2 | 0 | 3.32439 | 3.32179 | 3.32699

tumour | patient3 | 2 | 0 | 3.40282 | 3.32119 | 3.48445

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Entropy, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Entropy, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 3.5816 | 3.54786 | 3.61534

healthy | patient2 | 2 | 0 | 3.08845 | 2.56669 | 3.61022

healthy | patient3 | 2 | 0 | 3.58559 | 3.55087 | 3.62032

tumour | patient1 | 2 | 0 | 3.44102 | 3.2604 | 3.62165

tumour | patient2 | 2 | 0 | 3.54537 | 3.54088 | 3.54987

tumour | patient3 | 2 | 0 | 3.50346 | 3.38735 | 3.61956

Data of all the measures (CSV)

**Dig into the numbers: sharpness of each image**

One value for each plane (one channel of one slice at one time point), as recorded in image_qc.csv. They describe the images; none is judged here. They change with the pixel size, the camera and the settings, so compare images taken alike. A blank value is shown as blank with the reason, never as 0.

Normalised variance

Normalised variance (normalized_variance, 0 or more): Variance over the squared mean (the squared coefficient of variation).

Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0220676 | 0.0220357 | 0.0220994

healthy | patient2 | 2 | 0 | 0.0118556 | 0.00154543 | 0.0221659

healthy | patient3 | 2 | 0 | 0.0220804 | 0.0220476 | 0.0221132

tumour | patient1 | 2 | 0 | 0.0185174 | 0.0150055 | 0.0220293

tumour | patient2 | 2 | 0 | 0.0220135 | 0.0219453 | 0.0220817

tumour | patient3 | 2 | 0 | 0.0164517 | 0.0108634 | 0.0220401

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0675049 | 0.0674275 | 0.0675824

healthy | patient2 | 2 | 0 | 0.0358412 | 0.00387804 | 0.0678043

healthy | patient3 | 2 | 0 | 0.0675801 | 0.0674257 | 0.0677344

tumour | patient1 | 2 | 0 | 0.055176 | 0.0430824 | 0.0672696

tumour | patient2 | 2 | 0 | 0.0673951 | 0.0671375 | 0.0676527

tumour | patient3 | 2 | 0 | 0.058286 | 0.0491566 | 0.0674155

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Normalised variance, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Normalised variance, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0229672 | 0.0228996 | 0.0230348

healthy | patient2 | 2 | 0 | 0.0123071 | 0.00142754 | 0.0231867

healthy | patient3 | 2 | 0 | 0.0230127 | 0.0229157 | 0.0231096

tumour | patient1 | 2 | 0 | 0.0187072 | 0.014572 | 0.0228424

tumour | patient2 | 2 | 0 | 0.0228862 | 0.0227212 | 0.0230512

tumour | patient3 | 2 | 0 | 0.0206792 | 0.0184262 | 0.0229321

Data of all the measures (CSV)

Tenengrad (central differences)

Tenengrad (central differences) (tenengrad, 0 or more): Mean squared central difference in X and Y over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone; not the Sobel Tenengrad. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.00366599 | 0.00366511 | 0.00366687

healthy | patient2 | 2 | 0 | 0.00202644 | 0.000355301 | 0.00369757

healthy | patient3 | 2 | 0 | 0.00365975 | 0.00364922 | 0.00367028

tumour | patient1 | 2 | 0 | 0.00288308 | 0.00212116 | 0.00364501

tumour | patient2 | 2 | 0 | 0.00364494 | 0.00362788 | 0.00366201

tumour | patient3 | 2 | 0 | 0.00382806 | 0.00364778 | 0.00400834

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0128265 | 0.0128064 | 0.0128466

healthy | patient2 | 2 | 0 | 0.00685417 | 0.000773817 | 0.0129345

healthy | patient3 | 2 | 0 | 0.0128219 | 0.0127457 | 0.012898

tumour | patient1 | 2 | 0 | 0.00980706 | 0.00687503 | 0.0127391

tumour | patient2 | 2 | 0 | 0.0127922 | 0.012703 | 0.0128814

tumour | patient3 | 2 | 0 | 0.0137154 | 0.0127967 | 0.0146342

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Tenengrad (central differences), R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Tenengrad (central differences), R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0150017 | 0.0149629 | 0.0150405

healthy | patient2 | 2 | 0 | 0.00804495 | 0.000877167 | 0.0152127

healthy | patient3 | 2 | 0 | 0.014992 | 0.0148869 | 0.0150972

tumour | patient1 | 2 | 0 | 0.011862 | 0.0088102 | 0.0149138

tumour | patient2 | 2 | 0 | 0.0149307 | 0.0148213 | 0.01504

tumour | patient3 | 2 | 0 | 0.0161622 | 0.0150021 | 0.0173223

Data of all the measures (CSV)

Variance of the Laplacian

Variance of the Laplacian (laplacian_variance, 0 or more): Variance of the 4-neighbour Laplacian over the squared mean.

Descriptive: structure, background, acquisition and block-wise reading change it, not focus alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0690829 | 0.0687966 | 0.0693692

healthy | patient2 | 2 | 0 | 0.0377713 | 0.00628578 | 0.0692569

healthy | patient3 | 2 | 0 | 0.0684988 | 0.0681389 | 0.0688587

tumour | patient1 | 2 | 0 | 0.0542917 | 0.0397401 | 0.0688432

tumour | patient2 | 2 | 0 | 0.0686967 | 0.0683754 | 0.069018

tumour | patient3 | 2 | 0 | 0.0735829 | 0.0683639 | 0.0788019

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.244187 | 0.242775 | 0.245599

healthy | patient2 | 2 | 0 | 0.128957 | 0.0134637 | 0.24445

healthy | patient3 | 2 | 0 | 0.242647 | 0.2419 | 0.243395

tumour | patient1 | 2 | 0 | 0.186443 | 0.130005 | 0.242882

tumour | patient2 | 2 | 0 | 0.244219 | 0.241874 | 0.246563

tumour | patient3 | 2 | 0 | 0.263645 | 0.241582 | 0.285709

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Variance of the Laplacian, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Variance of the Laplacian, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.300539 | 0.298767 | 0.30231

healthy | patient2 | 2 | 0 | 0.159687 | 0.0173863 | 0.301989

healthy | patient3 | 2 | 0 | 0.298446 | 0.296543 | 0.300349

tumour | patient1 | 2 | 0 | 0.236496 | 0.173614 | 0.299377

tumour | patient2 | 2 | 0 | 0.299798 | 0.297219 | 0.302378

tumour | patient3 | 2 | 0 | 0.323125 | 0.298137 | 0.348113

Data of all the measures (CSV)

Neighbour correlation at 1 px

Neighbour correlation at 1 px (correlation_1, -1 to 1): Pearson correlation of each pixel with the pixel 1 to the right and 1 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.842216 | 0.842 | 0.842431

healthy | patient2 | 2 | 0 | 0.816967 | 0.791307 | 0.842627

healthy | patient3 | 2 | 0 | 0.843164 | 0.842525 | 0.843804

tumour | patient1 | 2 | 0 | 0.853956 | 0.842421 | 0.865492

tumour | patient2 | 2 | 0 | 0.842722 | 0.842257 | 0.843187

tumour | patient3 | 2 | 0 | 0.74135 | 0.639512 | 0.843188

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.818267 | 0.817746 | 0.818789

healthy | patient2 | 2 | 0 | 0.82054 | 0.818907 | 0.822174

healthy | patient3 | 2 | 0 | 0.819119 | 0.818636 | 0.819602

tumour | patient1 | 2 | 0 | 0.832919 | 0.818536 | 0.847301

tumour | patient2 | 2 | 0 | 0.818203 | 0.817091 | 0.819315

tumour | patient3 | 2 | 0 | 0.764889 | 0.710592 | 0.819185

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 1 px, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 1 px, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.352497 | 0.351437 | 0.353556

healthy | patient2 | 2 | 0 | 0.377855 | 0.355141 | 0.400569

healthy | patient3 | 2 | 0 | 0.356384 | 0.352165 | 0.360603

tumour | patient1 | 2 | 0 | 0.377593 | 0.351101 | 0.404085

tumour | patient2 | 2 | 0 | 0.352277 | 0.351003 | 0.353551

tumour | patient3 | 2 | 0 | 0.210675 | 0.067423 | 0.353927

Data of all the measures (CSV)

Neighbour correlation at 4 px

Neighbour correlation at 4 px (correlation_4, -1 to 1): Pearson correlation of each pixel with the pixel 4 to the right and 4 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.818491 | 0.817858 | 0.819123

healthy | patient2 | 2 | 0 | 0.77364 | 0.729132 | 0.818148

healthy | patient3 | 2 | 0 | 0.81798 | 0.817831 | 0.81813

tumour | patient1 | 2 | 0 | 0.833736 | 0.818974 | 0.848498

tumour | patient2 | 2 | 0 | 0.818548 | 0.818431 | 0.818665

tumour | patient3 | 2 | 0 | 0.721408 | 0.622706 | 0.82011

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.79504 | 0.794475 | 0.795604

healthy | patient2 | 2 | 0 | 0.77641 | 0.75784 | 0.794981

healthy | patient3 | 2 | 0 | 0.794485 | 0.79426 | 0.794711

tumour | patient1 | 2 | 0 | 0.813342 | 0.795733 | 0.830951

tumour | patient2 | 2 | 0 | 0.794833 | 0.794422 | 0.795244

tumour | patient3 | 2 | 0 | 0.744136 | 0.6917 | 0.796572

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 4 px, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 4 px, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.343371 | 0.340684 | 0.346057

healthy | patient2 | 2 | 0 | 0.355105 | 0.343425 | 0.366785

healthy | patient3 | 2 | 0 | 0.342059 | 0.341913 | 0.342205

tumour | patient1 | 2 | 0 | 0.372077 | 0.3448 | 0.399354

tumour | patient2 | 2 | 0 | 0.342674 | 0.342507 | 0.342841

tumour | patient3 | 2 | 0 | 0.20897 | 0.0708139 | 0.347126

Data of all the measures (CSV)

Neighbour correlation at 16 px

Neighbour correlation at 16 px (correlation_16, -1 to 1): Pearson correlation of each pixel with the pixel 16 to the right and 16 below (the mean of the two directions).

Near 0 for an empty field of camera noise, high for fields with structure; optics and binning can correlate noise, so read it as a flag, not a verdict. Not CellProfiler's texture correlation.

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.718468 | 0.716747 | 0.72019

healthy | patient2 | 2 | 0 | 0.600232 | 0.482312 | 0.718153

healthy | patient3 | 2 | 0 | 0.718565 | 0.717903 | 0.719227

tumour | patient1 | 2 | 0 | 0.746803 | 0.718364 | 0.775242

tumour | patient2 | 2 | 0 | 0.718539 | 0.717759 | 0.71932

tumour | patient3 | 2 | 0 | 0.630551 | 0.542151 | 0.718951

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.697088 | 0.695408 | 0.698768

healthy | patient2 | 2 | 0 | 0.598995 | 0.500804 | 0.697186

healthy | patient3 | 2 | 0 | 0.697216 | 0.696794 | 0.697639

tumour | patient1 | 2 | 0 | 0.727869 | 0.697374 | 0.758365

tumour | patient2 | 2 | 0 | 0.697049 | 0.696538 | 0.697561

tumour | patient3 | 2 | 0 | 0.650607 | 0.60341 | 0.697804

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Neighbour correlation at 16 px, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Neighbour correlation at 16 px, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.295916 | 0.290663 | 0.301169

healthy | patient2 | 2 | 0 | 0.269468 | 0.240781 | 0.298156

healthy | patient3 | 2 | 0 | 0.29736 | 0.296502 | 0.298218

tumour | patient1 | 2 | 0 | 0.326362 | 0.295447 | 0.357277

tumour | patient2 | 2 | 0 | 0.29483 | 0.292988 | 0.296672

tumour | patient3 | 2 | 0 | 0.174217 | 0.0540016 | 0.294432

Data of all the measures (CSV)

Local variance, median tile

Local variance, median tile (local_focus_median, 0 or more): Median over a grid of 8 x 8 tiles of each tile's variance over the squared mean.

Descriptive, best read on dense fields. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.00413671 | 0.00411283 | 0.00416058

healthy | patient2 | 2 | 0 | 0.00217743 | 0.000155965 | 0.0041989

healthy | patient3 | 2 | 0 | 0.00413624 | 0.00401591 | 0.00425657

tumour | patient1 | 2 | 0 | 0.00216868 | 0.000179409 | 0.00415796

tumour | patient2 | 2 | 0 | 0.00405267 | 0.00404422 | 0.00406111

tumour | patient3 | 2 | 0 | 0.00417651 | 0.00410543 | 0.00424759

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.014801 | 0.0147425 | 0.0148595

healthy | patient2 | 2 | 0 | 0.00758008 | 0.000158876 | 0.0150013

healthy | patient3 | 2 | 0 | 0.0148523 | 0.0145001 | 0.0152045

tumour | patient1 | 2 | 0 | 0.00760437 | 0.000194517 | 0.0150142

tumour | patient2 | 2 | 0 | 0.0146383 | 0.0145425 | 0.0147341

tumour | patient3 | 2 | 0 | 0.0163154 | 0.0147704 | 0.0178604

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, median tile, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, median tile, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0084575 | 0.00825574 | 0.00865926

healthy | patient2 | 2 | 0 | 0.00410109 | 0.000156866 | 0.00804531

healthy | patient3 | 2 | 0 | 0.00839152 | 0.00805116 | 0.00873188

tumour | patient1 | 2 | 0 | 0.00440676 | 0.000171667 | 0.00864186

tumour | patient2 | 2 | 0 | 0.00821645 | 0.00785372 | 0.00857918

tumour | patient3 | 2 | 0 | 0.0070457 | 0.00620597 | 0.00788543

Data of all the measures (CSV)

Local variance, 10th percentile tile

Local variance, 10th percentile tile (local_focus_p10, 0 or more): 10th percentile over the 64 tiles of each tile's variance over the squared mean.

Sensitive to content coverage, especially in sparse fields: it falls with the share of empty tiles as well as with blur, so it is not a direct measure of blur. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.000184926 | 0.000183183 | 0.000186669

healthy | patient2 | 2 | 0 | 0.00016708 | 0.000150068 | 0.000184091

healthy | patient3 | 2 | 0 | 0.000183475 | 0.000181226 | 0.000185723

tumour | patient1 | 2 | 0 | 0.000177289 | 0.00016672 | 0.000187857

tumour | patient2 | 2 | 0 | 0.000183716 | 0.000181964 | 0.000185468

tumour | patient3 | 2 | 0 | 0.000201662 | 0.000185484 | 0.00021784

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.000209723 | 0.000209091 | 0.000210355

healthy | patient2 | 2 | 0 | 0.000180853 | 0.000151677 | 0.000210029

healthy | patient3 | 2 | 0 | 0.0002121 | 0.000211604 | 0.000212596

tumour | patient1 | 2 | 0 | 0.000195463 | 0.000182832 | 0.000208095

tumour | patient2 | 2 | 0 | 0.000212928 | 0.000211394 | 0.000214461

tumour | patient3 | 2 | 0 | 0.000230952 | 0.000209655 | 0.000252249

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Local variance, 10th percentile tile, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Log scale: values of 0 are not drawn. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Local variance, 10th percentile tile, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3). Values are displayed on a logarithmic scale.

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.000172614 | 0.00017094 | 0.000174288

healthy | patient2 | 2 | 0 | 0.00016045 | 0.000149989 | 0.00017091

healthy | patient3 | 2 | 0 | 0.000171447 | 0.000171289 | 0.000171605

tumour | patient1 | 2 | 0 | 0.000168286 | 0.00016344 | 0.000173132

tumour | patient2 | 2 | 0 | 0.000172852 | 0.000172672 | 0.000173032

tumour | patient3 | 2 | 0 | 0.000186641 | 0.000171215 | 0.000202067

Data of all the measures (CSV)

Unevenness of tile means

Unevenness of tile means (tile_mean_cv, 0 or more): Standard deviation of the 64 tile means over their mean.

Uneven content or illumination, not illumination alone. Divided by the plane's mean or its square: a background offset or pedestal changes it, so compare it only between images with the same offset (same camera and settings).

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, B**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, B. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.120491 | 0.120322 | 0.12066

healthy | patient2 | 2 | 0 | 0.0699049 | 0.0190993 | 0.120711

healthy | patient3 | 2 | 0 | 0.120577 | 0.120366 | 0.120788

tumour | patient1 | 2 | 0 | 0.112953 | 0.1055 | 0.120407

tumour | patient2 | 2 | 0 | 0.120376 | 0.120184 | 0.120568

tumour | patient3 | 2 | 0 | 0.0971507 | 0.0737422 | 0.120559

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, G**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, G. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.207688 | 0.207396 | 0.207981

healthy | patient2 | 2 | 0 | 0.119506 | 0.0308938 | 0.208118

healthy | patient3 | 2 | 0 | 0.207866 | 0.207478 | 0.208254

tumour | patient1 | 2 | 0 | 0.192138 | 0.176848 | 0.207428

tumour | patient2 | 2 | 0 | 0.207544 | 0.207205 | 0.207883

tumour | patient3 | 2 | 0 | 0.186565 | 0.165326 | 0.207803

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: Unevenness of tile means, R**

How to read this

Each point is one plane, by condition and, where described, biological repeat. Every value is in image_qc.csv, where slices and time points count from 0. No statistical test was performed.

For a figure legend

Unevenness of tile means, R. Each dot represents one plane. Colours indicate the conditions (n = 2 planes per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | planes | read in blocks | median | lowest | highest

healthy | patient1 | 2 | 0 | 0.0796281 | 0.0792742 | 0.0799819

healthy | patient2 | 2 | 0 | 0.0465981 | 0.0131661 | 0.0800301

healthy | patient3 | 2 | 0 | 0.0798232 | 0.0793695 | 0.0802769

tumour | patient1 | 2 | 0 | 0.0750899 | 0.070806 | 0.0793738

tumour | patient2 | 2 | 0 | 0.0794845 | 0.0791469 | 0.0798222

tumour | patient3 | 2 | 0 | 0.05553 | 0.031317 | 0.079743

Data of all the measures (CSV)

## Is any image there twice? ➖ Partly checked

- Looked for and not found: the same file twice.

- Not assessed: the same pixels twice, and the same field twice (colour images have no such check).

## Do the masks belong to these images? Nothing found

- Looked for and not found: a mask file that does not fit its image, and outlines that follow no channel (12 of 12 mask files).

- Not assessed: whether the outlines are right: look at them yourself.

colour image · green: left out by the mask

healthy core_0.tif · Tissue, in colour · intensity display range set for each channel · no scale bar: pixel size not known

colour image · green: left out by the mask

tumour core_0.tif · Tissue, in colour · intensity display range set for each channel · no scale bar: pixel size not known

**Legend: What Tissue leaves out in one image of each condition**

How to read this

Look for tissue that is left out, and for background that is taken in. The tint is what the mask file leaves out. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

What Tissue leaves out in one image of each condition. Images are displayed in this order: healthy, tumour. The area outside Tissue is shown in green. The intensity display range was adjusted for each channel of each image. No scale bar: there is no size in micrometres.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

Tissue

Shown in colour; what is outside Tissue is tinted green.

colour image · green: left out by the mask

tumour core_5.tif · Tissue, in colour · the image these outlines follow least · intensity display range set for each channel · no scale bar: pixel size not known

colour image · green: left out by the mask

tumour core_5.tif · Tissue, in colour · closer · the image these outlines follow least · at an edge of the mask · intensity display range set for each channel · no scale bar: pixel size not known

Objects are shown on the middle of the image, or around the nearest one where the middle holds no whole one; regions on the whole image. Each picture has its own display range.

**Dig into the numbers: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Tissue | B | 100 | 180 | 241 | 12

Tissue | G | 100 | 142 | 241 | 12

Tissue | R | 100 | 199 | 241 | 12

Medians over 12 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

mask | source type | representation | images with a file

Tissue | Tissue | binary | 12 of 12

mask | file | image | state | why

Tissue | Tissue/healthy/patient1/core_0.tif | healthy/patient1/core_0.tif | checked | none

Tissue | Tissue/healthy/patient1/core_3.tif | healthy/patient1/core_3.tif | checked | none

Tissue | Tissue/healthy/patient2/core_1.tif | healthy/patient2/core_1.tif | checked | none

Tissue | Tissue/healthy/patient2/core_4.tif | healthy/patient2/core_4.tif | checked | none

Tissue | Tissue/healthy/patient3/core_2.tif | healthy/patient3/core_2.tif | checked | none

Tissue | Tissue/healthy/patient3/core_5.tif | healthy/patient3/core_5.tif | checked | none

Tissue | Tissue/tumour/patient1/core_0.tif | tumour/patient1/core_0.tif | checked | none

Tissue | Tissue/tumour/patient1/core_3.tif | tumour/patient1/core_3.tif | checked | none

Tissue | Tissue/tumour/patient2/core_1.tif | tumour/patient2/core_1.tif | checked | none

Tissue | Tissue/tumour/patient2/core_4.tif | tumour/patient2/core_4.tif | checked | none

Tissue | Tissue/tumour/patient3/core_2.tif | tumour/patient3/core_2.tif | checked | none

Tissue | Tissue/tumour/patient3/core_5.tif | tumour/patient3/core_5.tif | checked | none

Validation record used: mask_representation.json, SHA-256 CHECKSUM. A mask file is checked again against its recorded fingerprint when this page is written, a label stored inside an OME-Zarr image with its own fingerprint.

## Was the tissue found well? ✅ Nothing found

- Looked for and not found: an image with much less tissue than the others, and an image that is nearly all tissue or shows no clear glass (12 of 12 images).

- Tissue covers 2 % to 37 % of an image.

- Not assessed: whether the edge of the tissue is right.

colour image

The image with the least tissue core_4.tif · tissue covers 2 % of the image · intensity display range set for each channel · no scale bar: pixel size not known

colour image

A typical one of the same repeat core_1.tif · healthy, patient2 · intensity display range set for each channel · no scale bar: pixel size not known

**Legend: The image with the least tissue**

How to read this

On the left the image that differs most, on the right a typical one of the same repeat. Each image has the display range of the one it is compared with, so a much brighter image can have white areas: they are above that range, not always saturated. Enlarge a picture to read more. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

The image with the least tissue. Images are displayed in this order: healthy, patient2, healthy/patient2/core_4.tif, tissue covers 2 % of the image; healthy, patient2, healthy/patient2/core_1.tif, for comparison. The intensity display range was adjusted for each channel of each image. No scale bar: there is no size in micrometres.

This assumes: the glass is brighter than the tissue, and the images of a repeat hold about as much tissue.

**Details**

The share of tissue is measured on the image itself, not on a tissue mask, so the two can differ.

## What was not checked?

- Is the light even across the image? Is every image in focus? Not assessed: this question (colour images have no such check).

Each section marked “Not checked” or “Partly checked” says what could not be checked, and why.

Not in this run: Channels: the images have only one, or are colour images, so none can be exchanged. Z step and time step: no file of this run holds several slices or time points. Films: this run has none. Z-stacks: this run keeps none in 3-D. Outlines of objects: this run has no mask of objects.

No check looks for: debris, one stain leaking into another channel, seams and empty tiles of stitched images, the exposure and laser or lamp power, where on the plate the images were taken, and how much of the range of the detector the signal uses; blur in only part of an image (a gap between the cells gives the same values); in which order the images were taken: the files hold no time; signal cut off at 0 in colour images.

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
