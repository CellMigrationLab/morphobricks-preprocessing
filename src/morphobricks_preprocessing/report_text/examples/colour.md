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

- Looked for and not found: a large difference in brightness between the repeats of a condition; an image with too many saturated pixels; a mask file that does not fit its image, and outlines that follow no channel; an image with much less tissue than the others, and an image that is nearly all tissue or shows no clear glass

- Not checked, or only in part: Is the light even across the image?; Is every image in focus?; Which images are unlike the others?; Is any image there twice?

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

## Are my repeats and conditions imaged alike? ✅ Nothing found

- Looked for and not found: a large difference in brightness between the repeats of a condition (12 of 12 images).

- All repeats of a condition are about equally bright.

- Not assessed: the settings of the microscope, and whether a difference between conditions is real.

R

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Biological repeats compared with each other, R**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. Bold: named by a check. Only the brightness (two columns) and the focus have a limit; the other columns are shown to compare. A dash: no value to compare. Background: the darkest pixels. Unevenness: how much the brightness differs across the image. Amount of stain: the share of the image that is bright. Texture: how alike pixels 4 apart are. Folds in the text are the brightest repeat divided by the dimmest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Biological repeats compared with each other, R. Each square is one biological repeat. Numbers and shades of blue, mean of its images divided by the mean of the other repeats of the condition; strongest colour from 2.6-fold up or down. Bold, named by a check. n = 3 biological repeats per condition.

G

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Biological repeats compared with each other, G**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. Bold: named by a check. Only the brightness (two columns) and the focus have a limit; the other columns are shown to compare. A dash: no value to compare. Background: the darkest pixels. Unevenness: how much the brightness differs across the image. Amount of stain: the share of the image that is bright. Texture: how alike pixels 4 apart are. Folds in the text are the brightest repeat divided by the dimmest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Biological repeats compared with each other, G. Each square is one biological repeat. Numbers and shades of blue, mean of its images divided by the mean of the other repeats of the condition; strongest colour from 2.6-fold up or down. Bold, named by a check. n = 3 biological repeats per condition.

B

compared with the other repeats: alike 2.6× or more, up or down

**Legend: Biological repeats compared with each other, B**

How to read this

Each square is one repeat: the mean of its images divided by the mean of the other repeats of its condition. 1× is alike; the colours are explained above the map. Bold: named by a check. Only the brightness (two columns) and the focus have a limit; the other columns are shown to compare. A dash: no value to compare. Background: the darkest pixels. Unevenness: how much the brightness differs across the image. Amount of stain: the share of the image that is bright. Texture: how alike pixels 4 apart are. Folds in the text are the brightest repeat divided by the dimmest, so they are larger than the numbers here. No statistical test was performed.

For a figure legend

Biological repeats compared with each other, B. Each square is one biological repeat. Numbers and shades of blue, mean of its images divided by the mean of the other repeats of the condition; strongest colour from 2.6-fold up or down. Bold, named by a check. n = 3 biological repeats per condition.

This assumes: all repeats were imaged with the same settings, which this page cannot see: equal brightness does not prove it. Only then does a difference come from the staining or the biology.

**Details**

### How bright the images of each condition are

condition | B: middle brightness, tissue only | B: brightest pixels | G: middle brightness, tissue only | G: brightest pixels | R: middle brightness, tissue only | R: brightest pixels

healthy | 189 | - | 159 | - | 221 | -

tumour | 189 | - | 159 | - | 221 | -

The brightness is that of the middle image. A difference between conditions can come from the microscope, the staining or the condition. The exposure, the laser power and the gain are not read from the files: compare them yourself.

Each repeat's value is the mean of its images' values, for the middle brightness and for the brightest pixels (for a stain that covers less than half of an image). Middle brightness: the median of the stained pixels of the image, the bare glass left out, so an image with less tissue is not brighter for that. Named from 1.5-fold (the limit set; default 1.5). This does not say which repeat is unusual, nor why.

The focus of the repeats was not judged everywhere: colour images have no such check.

### Not assessed

condition | channel | measurement | why no ratio

healthy | B | brightest pixels | no image of the condition has pixels in the channel

healthy | G | brightest pixels | no image of the condition has pixels in the channel

healthy | R | brightest pixels | no image of the condition has pixels in the channel

tumour | B | brightest pixels | no image of the condition has pixels in the channel

tumour | G | brightest pixels | no image of the condition has pixels in the channel

tumour | R | brightest pixels | no image of the condition has pixels in the channel

**Dig into the numbers: every value of the repeats**

### The largest difference in each condition and channel

**Legend: Differences between the biological repeats**

How to read this

Each square is one condition and channel: the brightest repeat divided by the dimmest, in the middle brightness. The stronger the colour, the larger the difference. Bold: flagged, from 1.5-fold, and not made by images that are named elsewhere. No statistical test was performed.

For a figure legend

Differences between the biological repeats. Each square is one condition and one channel. Numbers and shades of blue, highest mean of a repeat divided by the lowest; the mean of a repeat is that of its images (median of the intensities of the tissue pixels). Bold, flagged from 1.5-fold; strongest colour from 2.6-fold. n = 3 biological repeats per condition.

**Every comparison**

condition | channel | measurement | fold | dimmest | brightest | flagged

healthy | G | middle brightness | 1 | patient2 (158) | patient1 (159) | no

healthy | B | middle brightness | 1 | patient2 (188) | patient1 (189) | no

healthy | R | middle brightness | 1 | patient2 (220) | patient1 (221) | no

tumour | B | middle brightness | 1 | patient1 (189) | patient1 (189) | no

tumour | G | middle brightness | 1 | patient1 (159) | patient1 (159) | no

tumour | R | middle brightness | 1 | patient1 (221) | patient1 (221) | no

**Brightness of each image, by repeat**

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: B: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

B: middle brightness of each image. Each dot represents one image (median of the intensities of the tissue pixels). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | image | middle brightness, tissue only | brightest pixels | warnings

healthy | patient1 | healthy/patient1/core_0.tif | 189 | - | none

healthy | patient1 | healthy/patient1/core_3.tif | 189 | - | none

healthy | patient2 | healthy/patient2/core_1.tif | 189 | - | none

healthy | patient2 | healthy/patient2/core_4.tif | 188 | - | none

healthy | patient3 | healthy/patient3/core_2.tif | 189 | - | none

healthy | patient3 | healthy/patient3/core_5.tif | 189 | - | none

tumour | patient1 | tumour/patient1/core_0.tif | 189 | - | none

tumour | patient1 | tumour/patient1/core_3.tif | 189 | - | none

tumour | patient2 | tumour/patient2/core_1.tif | 189 | - | none

tumour | patient2 | tumour/patient2/core_4.tif | 189 | - | none

tumour | patient3 | tumour/patient3/core_2.tif | 189 | - | none

tumour | patient3 | tumour/patient3/core_5.tif | 189 | - | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median, with the glass | 99.8th pct

healthy | patient1 | 2 | 204800 | 136 | 239 | 250

healthy | patient2 | 2 | 204800 | 138 | 241 | 250

healthy | patient3 | 2 | 204800 | 136 | 239 | 250

tumour | patient1 | 2 | 204800 | 137 | 240 | 250

tumour | patient2 | 2 | 204800 | 136 | 239 | 250

tumour | patient3 | 2 | 204800 | 136 | 214 | 249

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the middle brightness of each image: the two values of one image differ.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: B: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. No statistical test was performed.

For a figure legend

B: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 93 intensities at most, so between two of them the true line lies higher. n = 3 biological repeats per condition.

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: G: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

G: middle brightness of each image. Each dot represents one image (median of the intensities of the tissue pixels). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | image | middle brightness, tissue only | brightest pixels | warnings

healthy | patient1 | healthy/patient1/core_0.tif | 159 | - | none

healthy | patient1 | healthy/patient1/core_3.tif | 159 | - | none

healthy | patient2 | healthy/patient2/core_1.tif | 159 | - | none

healthy | patient2 | healthy/patient2/core_4.tif | 158 | - | none

healthy | patient3 | healthy/patient3/core_2.tif | 159 | - | none

healthy | patient3 | healthy/patient3/core_5.tif | 158 | - | none

tumour | patient1 | tumour/patient1/core_0.tif | 159 | - | none

tumour | patient1 | tumour/patient1/core_3.tif | 159 | - | none

tumour | patient2 | tumour/patient2/core_1.tif | 159 | - | none

tumour | patient2 | tumour/patient2/core_4.tif | 159 | - | none

tumour | patient3 | tumour/patient3/core_2.tif | 159 | - | none

tumour | patient3 | tumour/patient3/core_5.tif | 159 | - | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median, with the glass | 99.8th pct

healthy | patient1 | 2 | 204800 | 66 | 239 | 250

healthy | patient2 | 2 | 204800 | 68 | 241 | 250

healthy | patient3 | 2 | 204800 | 66 | 239 | 250

tumour | patient1 | 2 | 204800 | 67 | 240 | 250

tumour | patient2 | 2 | 204800 | 66 | 239 | 250

tumour | patient3 | 2 | 204800 | 66 | 214 | 249

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the middle brightness of each image: the two values of one image differ.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: G: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. No statistical test was performed.

For a figure legend

G: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 94 intensities at most, so between two of them the true line lies higher. n = 3 biological repeats per condition.

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: R: middle brightness of each image**

How to read this

Each point is one image, over all its planes, by condition and, where described, biological repeat. No statistical test was performed.

For a figure legend

R: middle brightness of each image. Each dot represents one image (median of the intensities of the tissue pixels). Colours indicate the conditions (n = 2 images per repeat, three biological repeats). Biological repeats are displayed next to each other (left to right: patient1, patient2, patient3).

condition | biological repeat | image | middle brightness, tissue only | brightest pixels | warnings

healthy | patient1 | healthy/patient1/core_0.tif | 221 | - | none

healthy | patient1 | healthy/patient1/core_3.tif | 221 | - | none

healthy | patient2 | healthy/patient2/core_1.tif | 221 | - | none

healthy | patient2 | healthy/patient2/core_4.tif | 220 | - | none

healthy | patient3 | healthy/patient3/core_2.tif | 221 | - | none

healthy | patient3 | healthy/patient3/core_5.tif | 221 | - | none

tumour | patient1 | tumour/patient1/core_0.tif | 221 | - | none

tumour | patient1 | tumour/patient1/core_3.tif | 221 | - | none

tumour | patient2 | tumour/patient2/core_1.tif | 221 | - | none

tumour | patient2 | tumour/patient2/core_4.tif | 221 | - | none

tumour | patient3 | tumour/patient3/core_2.tif | 221 | - | none

tumour | patient3 | tumour/patient3/core_5.tif | 221 | - | none

### All pixels of each repeat together

condition | biological repeat | planes | pixels | 1st pct | median, with the glass | 99.8th pct

healthy | patient1 | 2 | 204800 | 106 | 239 | 250

healthy | patient2 | 2 | 204800 | 107 | 241 | 250

healthy | patient3 | 2 | 204800 | 106 | 239 | 250

tumour | patient1 | 2 | 204800 | 107 | 240 | 250

tumour | patient2 | 2 | 204800 | 106 | 239 | 250

tumour | patient3 | 2 | 204800 | 106 | 221 | 249

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the middle brightness of each image: the two values of one image differ.

This figure needs JavaScript; its numbers are in the table below it.

**Legend: R: distribution of the pixel intensities**

How to read this

Each curve is one biological repeat: the share of its pooled pixels at or below each intensity, between the 0.1th and 99.9th percentiles. Curves far apart are a difference to inspect, not a test. No statistical test was performed.

For a figure legend

R: distribution of the pixel intensities. Each line is one biological repeat: share of all its pixels at or below each intensity, from the 0.1th to the 99.9th percentile, coloured by condition. Drawn in steps between 68 intensities at most, so between two of them the true line lies higher. n = 3 biological repeats per condition.

**Brightness of each repeat, by condition**

B

This figure needs JavaScript; its numbers are in the table below it.

**Legend: B: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another. No statistical test was performed.

For a figure legend

B: intensity of all pixels together. Each point is one biological repeat: median of the pixel intensities, its images taken together; coloured by condition. n = 3 biological repeats per condition.

condition | biological repeats | planes | lowest median, with the glass | highest

healthy | 3 | 6 | 239 | 241

tumour | 3 | 6 | 214 | 240

G

This figure needs JavaScript; its numbers are in the table below it.

**Legend: G: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another. No statistical test was performed.

For a figure legend

G: intensity of all pixels together. Each point is one biological repeat: median of the pixel intensities, its images taken together; coloured by condition. n = 3 biological repeats per condition.

condition | biological repeats | planes | lowest median, with the glass | highest

healthy | 3 | 6 | 239 | 241

tumour | 3 | 6 | 214 | 240

R

This figure needs JavaScript; its numbers are in the table below it.

**Legend: R: intensity of all pixels together**

How to read this

Each point is one biological repeat: the median of its pooled pixels, by condition. A condition with more images or time points does not weigh more. Descriptive only: no condition is compared with another. No statistical test was performed.

For a figure legend

R: intensity of all pixels together. Each point is one biological repeat: median of the pixel intensities, its images taken together; coloured by condition. n = 3 biological repeats per condition.

condition | biological repeats | planes | lowest median, with the glass | highest

healthy | 3 | 6 | 239 | 241

tumour | 3 | 6 | 221 | 240

All pixels of each repeat are taken together, over all its images and planes, so within a repeat an image with more pixels or more planes (time points, Z) weighs more. The bare glass is included here, and left out of the middle brightness of each image: the two values of one image differ.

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

Middle values over 12 images. 100 pairs of pixels, one inside and one outside the outlines, are compared: in how many is the difference in the same direction? 50 means no difference, 100 a clear one (a pair of equal pixels counts as half). In a large run, most images are compared in the chosen channel only. It chooses the channel shown and says nothing about the quality of the masks. Compared on reduced pixels, the first time point, and the middle of very large images.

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
