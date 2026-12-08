# Command line

The command `morphobricks-preprocessing` runs the same functions as the
[Python workflow](python.md): `describe`, `check`, `run`, `declare-masks`, `masks` and
`tissue-mask` call them and print their results. Every command and option is in the
[user guide, Reference E](user_guide.md#reference-e-the-command-line-in-detail).

A complete workflow. This example assumes that every image contains collagen and fibronectin
in that order, that the image axes are named correctly, and that your biological repeats were
prepared and acquired comparably. Replace the channel names and date with your own. Review the
proposed IDs before accepting them. If these assumptions do not fit your experiment, use the
relevant instructions in the [user guide](user_guide.md#reference-e-the-command-line-in-detail).

```bash
morphobricks-preprocessing describe my_experiment    # preview: proposed IDs, open questions
morphobricks-preprocessing describe my_experiment --channels COL,FN --image-type channels \
    --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment
morphobricks-preprocessing run my_experiment
```

Your experiment is now described, checked and processed. The default output folder is
`my_experiment_MorphoBricks_Preprocessing`. Give this folder to the MorphoBricks tool that will
analyse your images.

Fast publication from the command line creates a new description for an experiment with a
shared channel layout. Use the notebook to edit an existing description, change repeat pairing
or describe acquisitions with different channel lists or orders. Give `--comparable` only if
the samples of each biological repeat were prepared and acquired comparably; never give it
just to get past the question.

Other commands:

```bash
morphobricks-preprocessing run --output my_experiment_MorphoBricks_Preprocessing   # later runs
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing \
    --masks my_masks --type Cells=instances                                         # declare masks
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing # check masks
morphobricks-preprocessing calibrate my_experiment --size . XY 0.65 um              # pixel sizes
morphobricks-preprocessing convert my_experiment --to my_experiment_max --axes ZCYX --project max  # 2-D projections
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing --mask TumorRegion --to-instances TumorObjects  # new mask files
morphobricks-preprocessing tissue-mask --output my_experiment_MorphoBricks_Preprocessing --to HETissue  # H&E tissue region (he-mask extra; provisional rule)
```

`check`, `run` and `masks` need the experiment description published in the output folder
(`describe --publish` or the notebook's describe steps); without it they stop with
`A_DESCRIPTION_REQUIRED` and write nothing. `check` inspects the folders, image headers and
supplied masks, and suggests axis roles; it does not measure image pixels or perform every
validation of the published description. `run` validates the description and confirmed axis
roles before processing. `run` and `masks` reuse every input the run in
the output folder recorded. External TIFF masks are stored in a separate masks folder, given
with `--masks`; OME-Zarr label images are discovered automatically. If your analysis uses
masks, run `masks` after preprocessing. After `calibrate`, run preprocessing again. Every
output file gets the permissions a file you save yourself would (your umask). `convert` writes
copies of the images in a new folder (named-axis OME-TIFF, OME-Zarr with `--store ome-zarr`,
or 2-D projections with `--project`); the copies are a new experiment folder, described and
published before `check` and `run`. Use the actual stored axis order of your images: RGB TIFFs store their colour samples
last (`YXC`). Details in the [user guide](user_guide.md#reference-e-the-command-line-in-detail).
