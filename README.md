# MorphoBricks Preprocessing

[![CI](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml/badge.svg)](https://github.com/CellMigrationLab/morphobricks-preprocessing/actions/workflows/ci.yml)

## What it does

It turns a folder of microscopy images into a registered dataset: your description of the experiment, one intensity histogram per channel of every image plane, checks and a report. Your images are never changed, and nothing about the experiment is guessed.

## What can you use it for?

Use it before you compare images from several conditions, biological repeats or days. Every MorphoBricks tool that starts from a registered dataset reads its output folder.

![One JUMP Cell Painting field (DNA channel) and the DNA histogram of each of 27 fields written by preprocessing](docs/images/application.png)

*27 fields of the public JUMP Cell Painting data (cpg0016, source_4, CC0 1.0): one field, and the DNA histogram of each field as preprocessing wrote it.*

## Supported inputs

TIFF, OME-TIFF, ImageJ, Aperio SVS and OME-Zarr images (not CZI, ND2 or LIF: [export them first](docs/organise-your-data.md#what-you-need)), with separate channels or RGB, as single planes, time-lapses or Z-stacks, in [condition and repeat folders](docs/organise-your-data.md). [Every rule](docs/advanced/user_guide.md#reference-c-supported-images).

## What you get

One [output folder](docs/advanced/outputs-and-quality-control.md) beside the experiment, with `plane_histograms.parquet`, `morphobricks.toml`, `run_manifest.json` and `report.html`. Start with `report.html`. [Every column of the tables](docs/output-tables.md).

## Get started

**No programming:** [organise your data](docs/organise-your-data.md), then open the notebook and click through its seven steps: [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

**Python:** with Python 3.11 to 3.14 and Git:

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.13.0a2"
```

This registers the twelve example images that come with the package:

<details open>
<summary><strong>Python — First example</strong></summary>

<!-- example: readme -->
```python
import morphobricks_preprocessing as mp

experiment = mp.write_example("example") / "my_experiment"  # a new folder
statements = mp.FastStatements(
    channels=["DNA", "AGP", "Mito"],  # the stored order
    image_type="channels",
    accept_ids=True,  # you agree with the names read from the folders
    comparable=True,  # your statement: in each repeat, all conditions were prepared and imaged the same way
    confirmed_on="2026-12-27",  # the day of these statements
)
mp.register_dataset(mp.scan_dataset(experiment), statements)
result = mp.preprocess_dataset(mp.plan_preprocessing(experiment))
print(result.output_folder)  # open report.html there
```

</details>

With masks, and on the command line: [Example data](docs/advanced/example-data.md). Then [register your dataset](docs/usage.md).

## Limitations

It is pre-alpha: interfaces and file formats may change between releases. Warnings are prompts to look at the images; they never change a result. The H&E tissue mask is provisional. Images are not corrected (no flat-field or background subtraction) and not normalised.

## Documentation

People who code: [advanced documentation](docs/advanced/README.md). Other tools: [the contract](docs/advanced/contract.md). AI agents: [AGENTS.md](AGENTS.md). Developers: [developer documentation](docs/developer/README.md). Also the [changelog](CHANGELOG.md) and the [MIT licence](LICENSE).
