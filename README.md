# MorphoBricks Preprocessing

[![CI](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml/badge.svg)](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml)

MorphoBricks preprocessing is the first step before analysing a microscopy experiment. It
records experimental conditions, repeats, channels, pixel sizes and masks, checks the images,
and prepares the files used by downstream MorphoBricks analysis tools.

## What it does

You describe your experiment once: which folders are conditions and biological repeats, what
each channel is, the axis roles, the pixel sizes and what each mask is. The brick checks the
folders and the image headers against your answers, then reads every image one 2-D plane at a
time and computes one intensity histogram per channel of each plane. Nothing is guessed:
suggestions (proposed IDs, suggested axes, the suggested image type) are shown for you to
review, never applied by themselves.

The brick never modifies source images and never applies a normalization itself.
The histograms, the table format, pooling and the normalization methods come from the
[normalization brick](https://github.com/CellMigrationLab/morphobricks-normalization)
(`morphobricks_normalization`), installed with this package; other bricks import them
from there.

It is for biologists who prepare an experiment for MorphoBricks, in a notebook or from Python,
and for the other bricks, which open a finished run with `RunInputs.open(output_folder)`.

What is implemented and tested in each release is listed in the
[advanced documentation](docs/advanced/README.md#status).

## What can you use it for?

Use it whenever images from several conditions, biological repeats or acquisitions must be
compared fairly. The histograms let a later brick choose how to normalise intensities (per
image, per biological repeat, per condition) without reading the pixels again, and the run's
intensity checks point at repeats or images that may have been stained or acquired differently.
The recorded description tells every later brick which image belongs to which condition and
repeat, which channel is which, and which masks go with it.

![One JUMP Cell Painting field (DNA channel) and the DNA histogram of each of 27 fields written by preprocessing](docs/images/application.png)

*Real data: 27 fields of the public JUMP Cell Painting dataset (cpg0016, source_4, CC0 1.0),
three compounds (DMSO, BI-2536, FK-866) on three plates, the biological repeats. Left: one DMSO
field, DNA channel, contrast stretched for display only. Right: the DNA histogram of every field,
as preprocessing wrote it in `plane_histograms.parquet` (run from Python with this release's
code). The run's intensity checks flagged, among others, the 2021_04_26 plate of BI-2536 in the
DNA channel (`repeat_intensity_shift`).*

## Supported inputs

- One experiment folder of TIFF (`.tif`, `.tiff`, including OME-TIFF and ImageJ hyperstacks) or
  OME-Zarr images (NGFF 0.4 and 0.5, `zarr` extra), with folders for the conditions, the
  biological repeats and, optionally, the technical repeats.
- Integer and floating-point pixel types, one pixel type per experiment; fluorescence channels
  or RGB colour images.
- Optional masks (label images of cells, nuclei, regions) in a separate masks folder outside the
  experiment folder; OME-Zarr label images are found automatically.

MorphoBricks v1 analyses 2-D planes: a Z-stack (more than one depth slice) is refused
(`z_stack_not_supported`); make recorded 2-D projected copies first with
`convert --project max|mean|sum`, and use the copies. Time-lapses work: each time point is one
plane. Every rule is in the [user guide](docs/advanced/user_guide.md#reference-c-supported-images).

## What you get

Its main output is `plane_histograms.parquet`: the intensity histograms of every image plane,
with its experimental labels and channel IDs. The table contains one row per plane and stores
each channel's histogram as lists of bin indices and counts. Later MorphoBricks tools read this
file to calculate normalisation parameters without rereading the image pixels. From v0.10.0,
this file replaces `plane_histograms.csv`. To update an older preprocessing run, run
preprocessing again.

The output folder also holds the published experiment description (`morphobricks.toml`), the
`experiment_design.csv` derived from it, the run manifest (`run_manifest.json`), the check
report (`discovery_report.json` and `.txt`), `image_qc.csv` and the execution record
`run_execution.json`; with masks, `mask_relationships.json`. Every file is described in the
[user guide, Reference F](docs/advanced/user_guide.md#reference-f-output-files).

From the normalization brick (`morphobricks_normalization`, a required dependency, pinned
to the full commit of its v0.11.0 release candidate, `81f6b6c`, until the tag v0.11.0 exists): per-plane histograms with the robust range and the range check
(`histogram`, `ranges`), the histogram table (`parquet_io`, `plane_histograms.parquet` schema
version 6: channels by canonical ID, so acquisitions may have different channels), pooled group statistics
(`pooling`) and normalization parameters (`normalization`); import them from
`morphobricks_normalization` (the deprecated paths through `morphobricks_preprocessing` were
removed in v0.4.0). How a later brick reads the table:
[the histogram table in a later brick](docs/advanced/histogram-table.md).

### How the statistics work

- Every channel of every plane is binned over **its own minimum to maximum**, with
  the same number of bins for every plane. Adding images never changes existing rows.
- Integer bins have **whole-number limits**. When a plane's range fits within
  the bin count (always the case for 8- and 16-bit images with the default
  65,536 bins), the histogram is exact.
- Groups are combined by **pooling pixel counts**, never by averaging per-image
  statistics. Exact minimum and maximum come from the stored extrema.
- No percentile can be off by more than half the widest bin in the group.

The full rules are in [docs/advanced/contract.md](docs/advanced/contract.md). The simulation study
behind these choices is in [experiments/binning_study](experiments/binning_study).

## Get started

Two pages, shared by every MorphoBricks tool that starts from a registered dataset, take you
from your images to a dataset ready for analysis:

1. **[Organise your data](docs/organise-your-data.md)**: arrange the images in condition,
   biological-repeat and technical-repeat folders, with their masks. No programming needed.
2. **[Register your dataset](docs/usage.md)**: install the package, describe the experiment,
   check it and compute the histograms, in Python or on the command line.

The notebook [`notebooks/MorphoBricks_Preprocessing.ipynb`](notebooks/MorphoBricks_Preprocessing.ipynb)
does the same in a widget app for Google Colab, JupyterLab and LabConstrictor: you run three
cells and answer seven steps (**Images → Axes → Channels → Masks → Design → Check and save →
Run**).

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

The command line is described in the advanced documentation:
[docs/advanced/cli.md](docs/advanced/cli.md).

## Limitations

- Pre-alpha; the current release is v0.10.1. Interfaces and file formats may still change
  between releases; there is no backward compatibility before the first pipeline release
  ([upgrading](docs/advanced/installation.md#upgrading)).
- Only 2-D planes are analysed; Z-stacks must be projected first (see Supported inputs).
- The brick does not correct images (no flat-field, no background subtraction) and does not
  normalise them.
- Intensity warnings are prompts to look, not verdicts: they never change a result and never
  stop a run. With very noisy data false warnings are frequent.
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
- [Advanced documentation](docs/advanced/README.md): the full user guide (every notebook
  widget, command, output file and message code), the Python workflow, the command line,
  installation in detail and the contract other bricks rely on.
- [Developer documentation](docs/developer/development.md): conventions, plans, designs and
  release checks.
- Shared MorphoBricks documentation: not published yet.
- [CHANGELOG](CHANGELOG.md).

## Contributing

Coding conventions, the checks a pull request must pass and the development install are in
[docs/developer/development.md](docs/developer/development.md). Planned work after v0.10.1 is in
[docs/developer/roadmap.md](docs/developer/roadmap.md).

## License

MIT, see [LICENSE](LICENSE).
