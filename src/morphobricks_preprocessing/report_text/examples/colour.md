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

- Give the pixel size: 12 of 12 images have none (12 of 12 images)

- No single image is named by a check (12 images).

- Looked for and not found: a recorded setting (image size, pixel size, Z step, slices, time points) that differs between conditions; an image with too many saturated pixels; a mask file that does not fit its image, and outlines that follow no channel; an image with much less tissue than the others, and an image that is nearly all tissue or shows no clear glass

- Not assessed:

- Are the repeats of each condition alike? B in healthy, tumour (no image of the condition has pixels in the channel); G in healthy, tumour (no image of the condition has pixels in the channel); R in healthy, tumour (no image of the condition has pixels in the channel).

- Which images are unlike the others? this question (too few images in each biological repeat to compare one with the others).

- Is any image there twice? the same pixels twice, and the same field twice (colour images have no such check).

**Details**

what was found | section | images | can look like a difference between conditions

1 | Give the pixel size: 12 of 12 images have none | Were all my images read, with the right size? | 12 | no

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

height × width (pixels) | pixel size X | from | pixel size Y | from | images

320 × 320 | not recorded | - | not recorded | - | 12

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

No plot for colour images: empty glass is at or near the highest value, so a share of saturated pixels says nothing about the stain.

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

**Dig into the numbers: other measures of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

measure | channel | planes | lowest | median | highest

Otsu threshold | B | 12 | 153 | 202 | 203

Otsu threshold | G | 12 | 168 | 172 | 173

Otsu threshold | R | 12 | 117 | 120.5 | 123

Otsu separation | B | 12 | 0.692898 | 0.850892 | 0.870956

Otsu separation | G | 12 | 0.717665 | 0.826847 | 0.85253

Otsu separation | R | 12 | 0.818942 | 0.923273 | 0.976455

Share above the Otsu threshold | B | 12 | 0.629209 | 0.629209 | 0.981045

Share above the Otsu threshold | G | 12 | 0.629209 | 0.629209 | 0.981045

Share above the Otsu threshold | R | 12 | 0.925273 | 0.926167 | 0.996074

Entropy | B | 12 | 2.8026 | 3.88203 | 4.1105

Entropy | G | 12 | 2.25345 | 3.3212 | 3.48445

Entropy | R | 12 | 2.56669 | 3.55037 | 3.62165

**What each measure is**

measure | column of image_qc.csv | what it is | range | what else changes it

Otsu threshold | otsu_threshold | The two-class Otsu threshold of the plane's histogram. | in the image's intensity units | Two-class Otsu always splits, also a histogram with one mode.

Otsu separation | otsu_separation | Between-class variance at the Otsu threshold over the total variance. | 0 to 1 | How two-class the histogram is, not evidence that the image contains objects: an empty noisy field and a dense field can both read about 0.64.

Share above the Otsu threshold | foreground_fraction | Share of the finite pixels above the Otsu threshold. | 0 to 1 | Not the area the objects cover: on unimodal noise it is about 0.5.

Entropy | entropy | Shannon entropy of the histogram regrouped into 64 bins over the plane's own range. | 0 to 6 bits | Relative to the plane's own minimum and maximum, so one bright pixel changes it.

**Dig into the numbers: sharpness of each image**

- One value for each plane (one channel of one slice at one time point). None is judged here.

- The value of every plane is in image_qc.csv, where slices and time points count from 0.

Data of all the measures (CSV)

**Show the table: 27 rows, with measure, channel, planes, lowest, median, highest**

measure | channel | planes | lowest | median | highest

Normalised variance | B | 12 | 0.00154543 | 0.0220379 | 0.0221659

Normalised variance | G | 12 | 0.00387804 | 0.0674206 | 0.0678043

Normalised variance | R | 12 | 0.00142754 | 0.0229077 | 0.0231867

Tenengrad (central differences) | B | 12 | 0.000355301 | 0.00365561 | 0.00400834

Tenengrad (central differences) | G | 12 | 0.000773817 | 0.0128015 | 0.0146342

Tenengrad (central differences) | R | 12 | 0.000877167 | 0.0149825 | 0.0173223

Variance of the Laplacian | B | 12 | 0.00628578 | 0.0688199 | 0.0788019

Variance of the Laplacian | G | 12 | 0.0134637 | 0.242829 | 0.285709

Variance of the Laplacian | R | 12 | 0.0173863 | 0.299072 | 0.348113

Neighbour correlation at 1 px | B | 12 | 0.639512 | 0.842478 | 0.865492

Neighbour correlation at 1 px | G | 12 | 0.710592 | 0.818848 | 0.847301

Neighbour correlation at 1 px | R | 12 | 0.067423 | 0.353553 | 0.404085

Neighbour correlation at 4 px | B | 12 | 0.622706 | 0.81829 | 0.848498

Neighbour correlation at 4 px | G | 12 | 0.6917 | 0.794846 | 0.830951

Neighbour correlation at 4 px | R | 12 | 0.0708139 | 0.343133 | 0.399354

Neighbour correlation at 16 px | B | 12 | 0.482312 | 0.718258 | 0.775242

Neighbour correlation at 16 px | G | 12 | 0.500804 | 0.69728 | 0.758365

Neighbour correlation at 16 px | R | 12 | 0.0540016 | 0.295974 | 0.357277

Local variance, median tile | B | 12 | 0.000155965 | 0.00410913 | 0.00425657

Local variance, median tile | G | 12 | 0.000158876 | 0.0147564 | 0.0178604

Local variance, median tile | R | 12 | 0.000156866 | 0.00804823 | 0.00873188

Local variance, 10th percentile tile | B | 12 | 0.000150068 | 0.00018478 | 0.00021784

Local variance, 10th percentile tile | G | 12 | 0.000151677 | 0.000210192 | 0.000252249

Local variance, 10th percentile tile | R | 12 | 0.000149989 | 0.000171447 | 0.000202067

Unevenness of tile means | B | 12 | 0.0190993 | 0.120386 | 0.120788

Unevenness of tile means | G | 12 | 0.0308938 | 0.207453 | 0.208254

Unevenness of tile means | R | 12 | 0.0131661 | 0.0793717 | 0.0802769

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

## Is any image there twice? ➖ Partly checked

- Looked for and not found: the same file twice.

- Not assessed: the same pixels twice, and the same field twice (colour images have no such check).

## Do the masks belong to these images? Nothing found

- Looked for and not found: a mask file that does not fit its image, and outlines that follow no channel (12 of 12 mask files).

- Not assessed: whether the outlines are right: look at them yourself.

Shown in colour; what is outside Tissue is tinted green.

colour image · green: left out by the mask

healthy core_0.tif · Tissue, in colour · intensity display range set for each channel · no scale bar: pixel size not known

colour image · green: left out by the mask

tumour core_0.tif · Tissue, in colour · intensity display range set for each channel · no scale bar: pixel size not known

colour image · green: left out by the mask

tumour core_5.tif · Tissue, in colour · closer · the image these outlines follow least · at an edge of the mask · intensity display range set for each channel · no scale bar: pixel size not known

**Legend: What Tissue leaves out in one image of each condition**

How to read this

Look for tissue that is left out, and for background that is taken in. The tint is what the mask file leaves out. The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

What Tissue leaves out in one image of each condition. Images are displayed in this order: healthy, tumour, tumour. The area outside Tissue is shown in green. The intensity display range was adjusted for each channel of each image. No scale bar: there is no size in micrometres.

This assumes: each mask has the name of its own image, and most masks of a type are right: only then can the page point out a wrong one.

**Details**

### The image these outlines follow least, and more images

colour image · green: left out by the mask

tumour core_5.tif · Tissue, in colour · the image these outlines follow least · intensity display range set for each channel · no scale bar: pixel size not known

colour image · green: left out by the mask

healthy core_5.tif · Tissue, in colour · intensity display range set for each channel · no scale bar: pixel size not known

colour image · green: left out by the mask

tumour core_2.tif · Tissue, in colour · intensity display range set for each channel · no scale bar: pixel size not known

**Legend: The image these outlines follow least, and more images**

How to read this

The middle of each image is shown, or the part around the nearest object where the middle holds no whole one; areas on the whole image. The intensity display range is set for each channel of each image on its own, from its 0.5th to its 99.5th percentile as drawn, so intensities cannot be compared by eye between channels or between images.

For a figure legend

The image these outlines follow least, and more images. Images are displayed in this order: tumour, healthy, tumour. The area outside Tissue is shown in green. The intensity display range was adjusted for each channel of each image. No scale bar: there is no size in micrometres.

**Dig into the numbers: every mask against every channel**

mask | channel | pairs of 100 | mean inside | mean outside | images

Tissue | B | 100 | 180 | 241 | 12

Tissue | G | 100 | 142 | 241 | 12

Tissue | R | 100 | 199 | 241 | 12

Medians over 12 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

mask | source type | representation | images with a file

Tissue | Tissue | binary | 12 of 12

### Mask types (suggested kinds)

Mask | Declared kind | Kind (suggested) | Images | Objects | Median pieces per label

Tissue | binary | one value per image (a binary mask or a single object) | 12 | 12 | 1

Every mask file and its state:

Every mask file (mask_representation.json)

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

- Not in this run: Channels: the images have only one, or are colour images, so none can be exchanged. Z step and time step: no file of this run holds several slices or time points. Films: this run has none. Z-stacks: this run keeps none in 3-D. Outlines of objects: this run has no mask of objects. Masks that fit together: this run has no images with two masks.

### No check looks for:

- debris

- seams and empty tiles of stitched images

- where on the plate the images were taken

- one stain leaking into another channel, and an exchange made in the same way in every repeat

- blur in only part of an image (a gap between the cells gives the same values)

- in which order the images were taken: the files hold no time

- signal cut off at 0 in colour images

### No check can tell:

- More than was looked for: no warning means that the checks that were made found nothing.

- Whether a stain is what its label says. Two channels exchanged in the same way everywhere are not seen.

- Why a repeat or an image differs: it can be the microscope, the preparation or the biology.

- Whether most images of a repeat share a fault. An image is compared with the others of its condition and repeat only, so when about half of them are wrong in the same way, none is named.

- What an image measure means: a bright area is not always an object, a low local variance is not always blur, and uneven tiles can be the sample or the light.

- Whether the conditions differ: they are counted and described, never tested. Whether they can be compared as biology is for you to judge.

- Whether a representative image looks like the others to your eye: it is chosen by its quality measures only.

- Whether the files changed since: the page shows the run it names at the top.
