# Example data

Twelve small public images with cell and nucleus masks come with the package, to try every step before you use your own
images. Nothing is downloaded. The example comes with the version after v0.11.3.

| | |
|---|---|
| Cells | Human U2OS cells, Cell Painting |
| Conditions | `DMSO` (control) and `FK-866` (a compound that blocks the enzyme NAMPT) |
| Biological repeats | 3, paired: each repeat is one plate that holds both conditions |
| Images | 2 wells per condition and repeat, one image each, 392 x 392 pixels, 0.598 µm per pixel (in the files) |
| Channels, in order | `DNA`, `AGP` (actin, Golgi, plasma membrane), `Mito` |
| Masks | `Cells` and `Nuclei`, one number per object |

The images are in `my_experiment` and the masks in `my_masks`, arranged as in [Organise your data](../organise-your-data.md).

## Register the example

<details>
<summary><strong>Python</strong></summary>

<!-- example: example-data -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

folder = mp.write_example("example")  # a new folder
experiment, masks = folder / "my_experiment", folder / "my_masks"

statements = mp.FastStatements(
    channels=["DNA", "AGP", "Mito"],
    image_type="channels",
    accept_ids=True,
    comparable=True,
    confirmed_on="2026-12-27",
)
registered = mp.register_dataset(mp.scan_dataset(experiment), statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
run = registered.path.parent  # example/my_experiment_MorphoBricks_Preprocessing
wf.register_masks(run, {"Cells": "instances", "Nuclei": "instances"}, masks_folder=masks)

if not mp.validate_dataset(experiment, masks_folder=masks).ok:
    raise SystemExit("The check found errors: see discovery_report.txt")
plan = mp.plan_preprocessing(experiment, masks_folder=masks)
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
if not mp.preprocess_dataset(plan).written:
    raise SystemExit("Not written")
if not wf.validate_masks(output_folder=run).ok:
    raise SystemExit("Masks refused")
print(run)  # give this folder to the next MorphoBricks tool
```

</details>

<details>
<summary><strong>Command line</strong></summary>

<!-- example: example-data-cli -->
```bash
morphobricks-preprocessing example --output example
morphobricks-preprocessing describe example/my_experiment
morphobricks-preprocessing describe example/my_experiment --channels DNA,AGP,Mito --image-type channels --accept-ids --comparable --confirmed-on 2026-12-27 --publish
morphobricks-preprocessing declare-masks --output example/my_experiment_MorphoBricks_Preprocessing --masks example/my_masks --type Cells=instances --type Nuclei=instances
morphobricks-preprocessing check example/my_experiment --masks example/my_masks
morphobricks-preprocessing run example/my_experiment --masks example/my_masks
morphobricks-preprocessing masks --output example/my_experiment_MorphoBricks_Preprocessing
```

</details>

Then open `report.html` in the output folder. It lists real findings: the plates differ in brightness, some channels do
not look like the others, and one image is saturated. Your own images can show the same.

## What the example cannot show

The images are the fullest parts of their wells, so do not compare cell numbers between the conditions. Twelve small
images are enough to try the tools, not to draw a conclusion about the compound.

## Source and licence

The images are from the JUMP Cell Painting data set (`cpg0016-jump`, `source_4`) and the masks were made by the Theis lab
with Cellpose. Both are published in the [Cell Painting Gallery](https://broadinstitute.github.io/cellpainting-gallery/citing.html)
under CC0 1.0. `README.md` in the example folder has the papers to cite, the plates and wells, and what was cut.
