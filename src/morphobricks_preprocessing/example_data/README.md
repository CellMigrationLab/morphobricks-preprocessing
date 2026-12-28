# Example experiment: 12 public Cell Painting images with masks

For trying the MorphoBricks programs. Human U2OS cells, two conditions, three biological repeats, two wells of each,
one image per well.

| Folder or file | Content |
|---|---|
| `my_experiment` | The images: condition / biological repeat / well / image. 392 x 392 pixels, 16 bit, 3 channels in this order: `DNA` (nuclei), `AGP` (actin, Golgi and plasma membrane), `Mito` (mitochondria). One pixel is 0.598 µm; the size and the channel names are in the files. |
| `my_masks` | `Cells` and `Nuclei`, one mask per image, each object with its own number. A nucleus has the number of its cell. |
| `fields.csv` | For each image: the compound, plate, date, well and field it was cut from, the top and left pixel of the cut, and its number of whole cells. |

Conditions: `DMSO` (the solvent, control) and `FK-866` (a compound that blocks the enzyme NAMPT). Both were on the same
three plates, so `repeat_01` of one condition belongs with `repeat_01` of the other (paired repeats):
`repeat_01` is plate BR00121438, `repeat_02` is BR00121430, `repeat_03` is BR00121427.

## Source and licence

Images: JUMP Cell Painting data set, `cpg0016-jump`, `source_4`, in the Cell Painting Gallery
(<https://github.com/broadinstitute/cellpainting-gallery>), folders
`cpg0016-jump/source_4/images/2021_04_26_Batch1`, `2021_06_07_Batch5` and `2021_07_26_Batch9`.

Masks: made by the Theis lab with Cellpose 3.1.1.2 (<https://github.com/theislab/jump-cpg0016-segmentation>, v0.2.0)
and published in the same gallery, `cpg0016-jump/source_4/workspace/segmentation/cellpose_3_1_1_2`.

Licence of both: CC0 1.0 (<https://creativecommons.org/publicdomain/zero/1.0/>). The gallery releases all its data
under CC0 1.0 (<https://broadinstitute.github.io/cellpainting-gallery/citing.html>, read on 27 December 2026).

Please cite:

- Chandrasekaran S. N. et al. (2023), JUMP Cell Painting dataset, bioRxiv, <https://doi.org/10.1101/2023.03.23.534023>
- Weisbart E. et al. (2024), Cell Painting Gallery, Nature Methods, <https://doi.org/10.1038/s41592-024-02399-z>
- Stringer C. et al. (2021), Cellpose, Nature Methods, <https://doi.org/10.1038/s41592-020-01018-x>

The data are hosted by the Registry of Open Data on AWS.

## What was changed

- Three of the five fluorescence channels were kept and joined in one file. ER and RNA were left out to keep the
  example small.
- One square was cut from one of the nine fields of each well: the field and the square with the most whole cells.
  Pixel values and mask numbers are unchanged. Nothing was chosen by its brightness or by a result.

## What it cannot show

- The fullest squares were taken, so do not compare the number of cells between the conditions.
- The published masks leave out some cells, among them those that touched the edge of the original field. Cells cut by
  the edge of the small images have a mask.
- Twelve small images are enough to try every step, not to draw a conclusion about the compound.
