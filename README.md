# MorphoBricks Preprocessing

[![CI](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml/badge.svg)](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml)

Quantitative microscopy needs a reliable record of how the images were obtained: which
condition each image belongs to, which independent biological preparation it comes from, what
each channel shows, how large a pixel is and which masks go with it. MorphoBricks Preprocessing
records this information, checks your images and prepares a registered dataset that compatible
MorphoBricks analysis tools can reuse. Registration does not by itself establish comparability.

## What it does

You organise your images in folders and describe the experiment: the conditions and biological
repeats, the meaning and order of each channel, the role of each image axis, the pixel sizes
and the masks. Preprocessing checks the folders and image headers against your description,
then reads every image one 2-D plane at a time and records an intensity histogram of each
channel of every plane.

Nothing is guessed. Proposed identities, suggested axes and the suggested image type are shown
for you to review, and only your confirmed statements are recorded. Your images are never
modified, and no intensity normalisation is applied: later tools normalise from the recorded
histograms.

## What can you use it for?

Use it whenever images from several conditions, biological repeats or acquisitions must be
compared fairly. The recorded description tells every later tool which image belongs to which
condition and repeat, which channel is which, and which masks go with it. The histograms let a
later tool derive intensity normalisation parameters per image, per biological repeat or per
condition from the histograms, without recomputing them, and the intensity checks point at repeats or images that may have
been stained or acquired differently.

![One JUMP Cell Painting field (DNA channel) and the DNA histogram of each of 27 fields written by preprocessing](docs/images/application.png)

*Real data: 27 fields of the public JUMP Cell Painting dataset (cpg0016, source_4, CC0 1.0),
three compounds (DMSO, BI-2536, FK-866) on three plates, the biological repeats. Left: one DMSO
field, DNA channel, contrast stretched for display only. Right: the DNA histogram of every field,
as preprocessing wrote it in `plane_histograms.parquet` (run from Python). The distributions
illustrate why intensity review is useful. The run also compares
the biological repeats of each condition with each other and names those that differ 1.5-fold or
more.*

## Supported inputs

- TIFF images (`.tif`, `.tiff`, including OME-TIFF and ImageJ hyperstacks) and OME-Zarr images
  (OME-NGFF 0.4 and 0.5, with the `zarr` extra), organised in folders for conditions,
  biological repeats and, optionally, technical repeats.
- Fluorescence images with separate channels, or RGB colour images such as brightfield and H&E.
- Integer or floating-point pixels, one pixel type per experiment.
- Time-lapses: each time point is analysed as its own 2-D plane.
- Optional masks in a separate folder outside the experiment folder; label images inside
  OME-Zarr images are found automatically.

Most tools analyse 2-D planes. For Z-stacks you choose: keep them as volumes for tools that analyse
volumes (the notebook's Axes step, or `run --keep-z-stacks`), or make 2-D projected copies, as
described in [calibration, axes and conversion](docs/advanced/calibration-and-conversion.md#projecting-z-stacks).
Every rule is in the [user guide](docs/advanced/user_guide.md#reference-c-supported-images).

## What you get

One output folder, next to your experiment folder, that is the registered dataset:

- `plane_histograms.parquet`: one row per image plane, with an intensity histogram of each
  channel and the plane's experimental labels. Later tools compute normalisation parameters from
  it without recomputing the image histograms.
- `morphobricks.toml`: your published experiment description.
- `run_manifest.json`: what was read and with which settings, so that later tools can verify that
  the dataset is current.
- Check reports and quality measures (`discovery_report.txt`, `image_qc.csv`) and, with masks,
  their checks (`mask_relationships.json`).

The histograms are exact for 8- and 16-bit images with the default settings (one bin per
value); wider integers and floating-point images are binned over a range you can choose. How the
histograms are built and read is in
[the histogram table in a later tool](docs/advanced/histogram-table.md); every output file is
described in [Outputs and quality control](docs/advanced/outputs-and-quality-control.md).

## Get started

Two pages, shared by every MorphoBricks tool that starts from a registered dataset, take you
from your images to a dataset ready for analysis:

1. [Organise your data](docs/organise-your-data.md): arrange the images in condition,
   biological-repeat and technical-repeat folders, with their masks. No programming needed.
2. [Register your dataset](docs/usage.md): install the package, describe the experiment, check
   it and compute the histograms, in the notebook, in Python or on the command line.

Prefer to click? Open the notebook
[`MorphoBricks_Preprocessing.ipynb`](notebooks/MorphoBricks_Preprocessing.ipynb) in Google Colab,
JupyterLab or LabConstrictor and answer its seven steps.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

## Limitations

- Pre-alpha; the current release is v0.11.3. Interfaces and file formats may still change
  between releases; there is no backward compatibility before the first pipeline release
  ([upgrading](docs/advanced/installation.md#upgrading)).
- Z-stacks can be kept as volumes (command line and Python), but no histogram or QC metric is
  computed for them, and most tools analyse 2-D planes only (see Supported inputs).
- Images are not corrected (no flat-field or background subtraction) and not normalised.
- Intensity warnings are prompts to look at the images, not verdicts: they never change a result
  and never stop a run. With very noisy data, false warnings are frequent.
- The H&E tissue mask rules (`he_tissue_v1`, `he_tissue_v2`) are provisional.
- Cellpose segmentation is in the notebooks and in Python (`workflow.segment_dataset`), not on
  the command line; Cellpose and PyTorch are not dependencies of the package.
- Which outputs the tests prove identical between the notebook, Python and the command line,
  and which they do not, is in the
  [user guide](docs/advanced/user_guide.md#1-three-ways-to-run-it-and-where-they-differ).

## Documentation

- [Organise your data](docs/organise-your-data.md): the folder layout of an experiment and its
  masks.
- [Register your dataset](docs/usage.md): install, prepare your inputs, a first analysis,
  settings, checks and troubleshooting.
- [Common dataset problems and how to fix them](docs/advanced/troubleshooting.md): find the
  reported symptom, fix it and repeat the appropriate registration step.
- [Advanced documentation](docs/advanced/README.md): the full user guide (every notebook
  widget, command, output file and message code), the Python workflow, the command line,
  installation in detail and the contract other MorphoBricks tools rely on.
- [Developer documentation](docs/developer/development.md): conventions, plans, designs and
  release checks.
- Shared MorphoBricks documentation: not published yet.
- [CHANGELOG](CHANGELOG.md).

## Contributing

Coding conventions, the checks a pull request must pass and the development install are in
[docs/developer/development.md](docs/developer/development.md). Planned work after v0.11.0 is in
[docs/developer/roadmap.md](docs/developer/roadmap.md).

## License

MIT, see [LICENSE](LICENSE).
