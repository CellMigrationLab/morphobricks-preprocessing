# MorphoBricks Preprocessing

[![CI](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml/badge.svg)](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml)

MorphoBricks preprocessing is the first step before analysing a microscopy experiment. It
records experimental conditions, repeats, channels, pixel sizes and masks, checks the images,
and prepares the files used by downstream MorphoBricks analysis tools.

Its main output is `plane_histograms.parquet`: the intensity histograms of every image plane,
with its experimental labels and channel IDs. The table contains one row per plane and stores
each channel's histogram as lists of bin indices and counts. Later MorphoBricks tools read this
file to calculate normalisation parameters without rereading the image pixels. From v0.10.0,
this file replaces `plane_histograms.csv`. To update an older preprocessing run, run
preprocessing again.

MorphoBricks v1 analyses 2-D planes: a Z-stack (more than one depth slice) is refused
(`z_stack_not_supported`); make recorded 2-D projected copies first with
`convert --project max|mean|sum`, and use the copies.

The brick never modifies source images and never applies a normalization itself.
The histograms, the table format, pooling and the normalization methods come from the
[normalization brick](https://github.com/CellMigrationLab/morphobricks-normalization)
(`morphobricks_normalization`), installed with this package; other bricks import them
from there.

## Status

Pre-alpha; the current release is v0.10.0 (what is planned next is in
[docs/roadmap.md](docs/roadmap.md)). Implemented and tested:

- Folder discovery and validation, TIFF and OME-Zarr header inspection without reading pixels
- Dataset consistency warnings, calibration (never guessed) and axis mapping, with named-axis
  OME-TIFF copies for images whose axes are wrong or unnamed (command `convert`)
- Reading images one 2D plane at a time within a memory limit
- The experiment design, the image type and intensity checks of the written table
- Optional masks: pairing, header checks, and a mask step that writes `mask_relationships.json`
- Running an experiment end to end, updating earlier output incrementally, resuming
  interrupted runs and publishing results in one crash-consistent step
- Reading a run from another brick: `RunInputs.open(output_folder)`
- The shared pieces of every brick's entry on a run folder (Spec ADR 0007): the `RUN_FOLDER_*`
  refusals `RunInputs.open` raises with their codes, the `ENTRY_*` refusals, the entry settings
  reader (one ADR 0011 settings file, the Spec's closed list of defaults), the run record
  `morphobricks_entry.json` with its reuse-or-refuse rule, and the notebook card "Run on a
  validated folder" ([contract §21](docs/contract.md))
- The run-level fits every brick shares (Spec ADR 0012): the repeat groups
  (`RunInputs.repeat_groups`), the scaling fit (`fit_scaling`) and the border rule
  (`border_labels`) ([contract §22](docs/contract.md))
- A Cellpose notebook ([notebooks/MorphoBricks_Cellpose.ipynb](notebooks/MorphoBricks_Cellpose.ipynb))
  that makes masks for a described run, channels chosen by channel ID (Cellpose 4.2.1.1; not a
  dependency of the brick)
- A combined notebook ([notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb](notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb)):
  the Preprocessing notebook's cells, then Cellpose segmentation of the run just made
  (Cellpose and PyTorch installed only when that cell is used and ticked) and the registration
  of the new masks (declaration confirmed by the user, rescan with the histograms reused, masks
  described), so a run is ready for MorphoFeature in one notebook
- A step-by-step notebook ([notebooks/MorphoBricks_Preprocessing.ipynb](notebooks/MorphoBricks_Preprocessing.ipynb))
  and a command line (`morphobricks-preprocessing check` / `run` / `masks` / `calibrate` /
  `describe` / `convert`)
- **Every run is described:** publish the experiment description using `describe --publish`
  or the notebook. Every preprocessing run requires a published description
  (`morphobricks.toml`); a run without one is refused with `A_DESCRIPTION_REQUIRED`.

**Start with the [user guide](docs/user_guide.md):** it follows the notebook step by step, with the
Python call and the command line beside each step. Every feature, message code and output file is
described there.

From the normalization brick (`morphobricks_normalization`, a required dependency, pinned
to its release v0.10.0): per-plane histograms with the robust range and the range check
(`histogram`, `ranges`), the histogram table (`parquet_io`, `plane_histograms.parquet` schema
version 6: channels by canonical ID, so acquisitions may have different channels), pooled group statistics
(`pooling`) and normalization parameters (`normalization`); import them from
`morphobricks_normalization` (the deprecated paths through `morphobricks_preprocessing` were
removed in v0.4.0).

Optional (the `zarr` extra): OME-Zarr images as input (`zarr_input`). **New users: start with the
[user guide](docs/user_guide.md), the start page.**

**Upgrading:** there is no backward compatibility before the first pipeline release (Spec
ADR 0002 AR10). Every run needs a published experiment description, and a run written before
v0.5.1 is refused until it is run again; since v0.5.2 so is a run of v0.5.1 (run manifest
version 4, before the histogram table's schema version 5), and a folder of copies made by
v0.5.1 (conversion record version 3): convert the originals again into a new folder. Nothing is
converted. Since v0.6.0 (Spec ADR 0005) a mask declared `binary` must hold, in each file, only
0 and one other value, as integers or booleans: a file that passed before with two positive
values, or as floats, is refused at the mask step; redeclare the mask `instances` or
`parent_labels`, or fix the file, and run the mask step again. The other bricks read resolver
contract version 3 and an objects use with `RunInputs.read_objects`. See the
[CHANGELOG](CHANGELOG.md).

## Installation

You need Python 3.11 or newer, Git and an internet connection. We recommend installing into a
new Python virtual environment. JupyterLab is not required for command-line use.

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

For OME-Zarr images or the H&E tissue mask, install the extras too:

```bash
python -m pip install "morphobricks-preprocessing[zarr,he-mask] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

For development, from a clone:

```bash
pip install -e ".[dev]"
```

The optional `notebook` extra installs the widget dependencies for the notebook
(`python -m pip install "morphobricks-preprocessing[notebook] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"`).
The notebook's first code cell (**1. Install**) can set this up automatically: it uses a nearby
checkout or an installed package only when it is the pinned `RELEASE_REF` commit (never by version alone),
and installs missing requirements into the active kernel. A standalone
download installs from GitHub if needed (internet access and Git required).

The optional `he-mask` extra installs scikit-image (through `morphobricks-normalization[histology]`)
for the opt-in H&E tissue mask (`tissue-mask`, `RunInputs.he_tissue_mask`; rule `he_tissue_v2`
by default, provisional); without it, nothing of that helper is imported. `he_tissue_mask_array(rgb)` computes
the same mask on a `uint8` `(Y, X, 3)` array with no run and writes nothing (no lineage; for runs,
use `tissue-mask`); see the [user guide](docs/user_guide.md#an-he-tissue-mask-optional) and
[contract §15.4](docs/contract.md#154-the-he-tissue-mask-of-an-array-with-no-run-roadmap-k3).

### Notebook: Google Colab and JupyterLab

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

[`notebooks/MorphoBricks_Preprocessing.ipynb`](notebooks/MorphoBricks_Preprocessing.ipynb)
is one portable widget app for Google Colab, JupyterLab and LabConstrictor. It follows
LabConstrictor's
[notebook portability guide](https://github.com/CellMigrationLab/LabConstrictor/blob/main/.tools/docs/notebook_portability.md):

1. The notebook is intentionally small: a short Markdown introduction and three `# @title …`
   code cells, each under a heading that explains it, as in the lab's ZeroCostDL4Mic and
   NucleiSky notebooks: **1. Install MorphoBricks preprocessing** (prepares the environment and
   reports versions), **2. Mount Google Drive** (Colab only; elsewhere a one-line note) and
   **3. Run preprocessing** (explicitly displays the complete preprocessing UI). Cell 3 run
   before cell 1 says in one line to run cell 1 and never runs it for the user; a cell that
   cannot go on stops with one line, without a traceback. Users never edit code: each code
   cell is a Colab form with its code hidden, and LabConstrictor may hide it.
2. Colab-only setup stays inside `if "google.colab" in sys.modules:` and mounts Google Drive.
   The UI uses only core ipywidgets supported by both ipywidgets 7.7 and 8; it does not force an
   ipywidgets upgrade/restart or enable Colab's custom-widget manager. Locally the same notebook
   uses the Jupyter kernel and normal local paths. No shell or line magics are used.
3. A downloaded/Colab notebook installs one immutable preprocessing commit, recorded as
   `RELEASE_REF`, rather than moving `main`. A nearby source checkout is preferred for local
   development, but only when it is exactly the `RELEASE_REF` commit with a clean tree; the setup
   shows its commit and tree state, and `DEVELOPMENT_OVERRIDE = True` is the explicit, printed
   way to use another commit or local edits. A pre-existing remote installation is reused only when its package version
   matches the notebook.
4. `current_version` and `notebook_name` are the variables LabConstrictor reads;
   [`notebooks/notebook_latest_versions.yaml`](notebooks/notebook_latest_versions.yaml) tracks
   the published notebook version. The setup output also reports preprocessing, normalization
   and ipywidgets versions and the selected source.
5. On Colab the setup installs the `notebook` and `zarr` extras; locally it installs the
   `notebook` extra when needed. The scientific processing remains in the package:
   the widget app ultimately calls the same `run_experiment()` pipeline as the CLI.
6. Notebook/bootstrap changes must be smoke-tested in both a fresh Google Colab runtime and
   JupyterLab/LabConstrictor before their release candidate is tagged; see
   [docs/colab-release-check.md](docs/colab-release-check.md).

From a terminal, see [Command line](#command-line) below.

## Running an experiment

From Python, the steps of the notebook and the command line (details in
[docs/python.md](docs/python.md); where the three routes still differ is in the
[user guide](docs/user_guide.md#1-three-ways-to-run-it-and-where-they-differ)). Every scientific statement is yours; nothing is confirmed
for you:

```python
import morphobricks_preprocessing as mp

scan = mp.scan_dataset("/data/exp1")  # proposed IDs and open questions; nothing written
statements = mp.FastStatements(
    channels=["COL", "FN"],  # the stored channel order
    image_type="channels",
    accept_ids=True,  # after reviewing scan.draft
    comparable=True,  # only if true for every biological repeat
    confirmed_on="2026-12-04",
)
registered = mp.register_dataset(scan, statements)  # publishes morphobricks.toml
check = mp.validate_dataset("/data/exp1")  # folder and headers only, no pixels read
for issue in check.issues:
    print(issue)
result = mp.preprocess_dataset(mp.plan_preprocessing("/data/exp1"))
print(result.written, result.read, result.unchanged)  # in /data/exp1_MorphoBricks_Preprocessing
```

Rerunning (`mode="restart"`, the default) only reads images that are new or changed, and
reuses every input the earlier run recorded in the output folder (axis roles, masks,
exclusions, design, image type, settings); `mode="full"` recomputes everything, and
`exclude=[...]` leaves out damaged files. One run at a time holds the output folder's lock,
and every run, also one that stops, writes `discovery_report.json` and a text version. The notebook
asks for the experiment description (conditions, which biological repeats pair
across conditions and that they are comparable, channels, masks) and publishes
`morphobricks.toml`; every run needs it, and writes the `experiment_design.csv` derived from
it (an output only). The run's image type, `fluorescence` or `rgb`, is given (`--image-type`, or `image_type=` in Python), else the one type the published description declares for every acquisition, else the earlier run's; the
headers' suggestion (`review_image_type`) is shown, never applied, and the type is recorded in
the manifest. After writing, the run checks the images' intensities from the table
(`result.intensity`); `check_table(path)` checks any table.

Settings (the run's and Cellpose's) are loaded, modified and saved with
`morphobricks_preprocessing.settings` (`load_settings`, `update_settings`, `save_settings`,
`request_parameters`; MorphoBricks-Spec ADR 0011), from the defaults declared in the package's
`defaults.toml`; `run_experiment(..., **run_arguments(settings))` runs with them. Details in
the [user guide](docs/user_guide.md#settings-load-modify-save-run), "Settings: load, modify, save, run".

## Command line

A complete workflow. This example assumes that every image contains collagen and fibronectin
in that order, that the image axes are named correctly, and that your biological repeats were
prepared and acquired comparably. Replace the channel names and date with your own. Review the
proposed IDs before accepting them. If these assumptions do not fit your experiment, use the
relevant instructions in the [user guide](docs/user_guide.md#reference-e-the-command-line-in-detail).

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
last (`YXC`). Details in the [user guide](docs/user_guide.md#reference-e-the-command-line-in-detail).

## Example

```python
import numpy as np
from morphobricks_normalization import (
    PlaneRecord,
    PooledHistogram,
    compute_plane_histogram,
    group_records,
    percentile_range,
    read_plane_histograms,
    write_plane_histograms,
)

plane = np.random.default_rng(0).integers(100, 4000, (512, 512), dtype=np.uint16)
record = PlaneRecord(
    source_relative_path="control/bio_rep1/tech_rep1/img_01.tif",
    condition="control",
    biological_repeat="bio_rep1",
    technical_repeat="tech_rep1",
    histograms=[compute_plane_histogram(plane)],  # one per channel
    position_id="img_01",  # required: the XY position within its technical repeat
    channels=("DNA",),  # the channel ID of each histogram, in order
)
write_plane_histograms([record], "plane_histograms.parquet", channel_ids=["DNA"])

# In a later brick: pool one channel of any group and derive normalization parameters
records = read_plane_histograms("plane_histograms.parquet")
for key, members in group_records(records, "condition").items():
    pooled = PooledHistogram(members, channel="DNA")
    params = percentile_range(pooled, low=1, high=99.8)
    normalized = params.apply(plane, clip=(0, 1))
```

## How the statistics work

- Every channel of every plane is binned over **its own minimum to maximum**, with
  the same number of bins for every plane. Adding images never changes existing rows.
- Integer bins have **whole-number limits**. When a plane's range fits within
  the bin count (always the case for 8- and 16-bit images with the default
  65,536 bins), the histogram is exact.
- Groups are combined by **pooling pixel counts**, never by averaging per-image
  statistics. Exact minimum and maximum come from the stored extrema.
- No percentile can be off by more than half the widest bin in the group.

The full rules are in [docs/contract.md](docs/contract.md). The simulation study
behind these choices is in [experiments/binning_study](experiments/binning_study).

## Development

```bash
ruff check .
ruff format .
pytest
```

Coding conventions are described in [docs/development.md](docs/development.md). Planned work after v0.10.0 is in [docs/roadmap.md](docs/roadmap.md).

## License

MIT, see [LICENSE](LICENSE).
