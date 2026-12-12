# Masks

Masks mark the objects or regions of each image: cells, nuclei, a tissue region. They are
optional. Preprocessing never uses them to change `plane_histograms.parquet`; it checks them
and records them in the registered dataset, so that later bricks can measure objects or keep a
region. This page covers existing masks, converting masks, the H&E tissue mask and Cellpose
segmentation. How to arrange the masks folder is on [Organise your data](../organise-your-data.md#organise-your-masks).

## When you need this

| Your situation | What to do |
|---|---|
| You have segmentation masks (cells, nuclei, ...) | Declare them, run again with the masks folder, validate them |
| A brick needs objects, and your mask is binary; or you have a class image | Convert the mask, then declare the new mask |
| You have 8-bit H&E (RGB) slides and need the tissue region | Generate an H&E tissue mask (provisional rule) |
| You have no masks and need cells or nuclei | Segment with Cellpose (Python or the notebooks) |

## What you need

- A registered dataset: the output folder of [Register your dataset](../usage.md). Masks come
  after a first run.
- A **masks folder outside the experiment folder**, one subfolder per mask type, each mask at
  the path of its image (`my_masks/Cells/ctrl/repeat_01/field_01.tif` for
  `my_experiment/ctrl/repeat_01/field_01.tif`), or the mask type as the file-name ending
  (`my_masks/ctrl/repeat_01/field_01_cp_masks.tif`, as Cellpose saves them). OME-Zarr label
  images inside an image are found automatically.
- For each mask type, what it represents. This is your statement; it is never inferred from a
  file:

| Representation | Meaning | Example |
|---|---|---|
| `instances` | Every object has its own whole number; 0 is the background. | Cellpose cells or nuclei |
| `binary` | Foreground and background only: 0 and one other value (or true/false). | a tissue region |
| `parent_labels` | One value per parent object, whose pixels may lie in several pieces. | mitochondria labelled with their cell's number |

A mask is a TIFF label image with the width and height of its image; for a time-lapse, one mask
plane per time point. Every layout rule is in
[the user guide, Reference A](user_guide.md#masks-optional).

## What differs from the standard workflow

Masks add three steps after a first run, and each changes what must be renewed:

1. **Declare** each mask type and its representation (`workflow.register_masks`,
   `declare-masks`). This updates the published description (`morphobricks.toml`); a type you
   do not use can be ignored instead (`ignore=`, `--ignore`, recorded in `ignored_masks.toml`).
2. **Run again** with the masks folder (`plan_preprocessing(..., masks_folder=...)`,
   `run --masks`). The run records every mask file; unchanged images are not read again, and the
   histograms do not change.
3. **Validate** the masks (`workflow.validate_masks`, `masks`): every mask's pixels are read
   and checked against its declared representation, and the relationships between mask types
   (which lie inside which) are written to `mask_relationships.json`. Later bricks accept only
   validated masks (`A_MASK_UNCHECKED`).

Adding, changing or converting masks later repeats the three steps. A later brick opening the
dataset refuses masks the run did not record (`UnrecordedFilesError`).

## Parameters

| Python | Command line | Meaning |
|---|---|---|
| `register_masks(out, {"Cells": "instances"}, masks_folder=...)` | `declare-masks --output OUT --masks FOLDER --type Cells=instances` | Your statement of each mask type's representation. For the file-name style, `--type cp_masks=instances:Cells` names the ending, then the mask ID. |
| `plan_preprocessing(..., masks_folder=..., mask_axes=...)` | `run --masks FOLDER --mask-axes Cells=TYX` | The masks folder for the run; `mask_axes` states the axes of plain mask stacks of time points. `masks_folder=False` (`--no-masks`) drops a recorded folder. |
| `validate_masks(output_folder=out)` | `masks --output OUT` | Read and check every recorded mask. |
| `convert_masks(out, "Tissue", to_instances=...)` or `to_classes=...` | `convert-mask --output OUT --mask Tissue --to-instances ...` or `--to-classes ...` | The 8-connected objects of a binary mask, or one binary mask per class value of a class image. |
| `generate_tissue_masks(out, mask_id=..., rule="he_tissue_v2")` | `tissue-mask --output OUT --to ... --rule he_tissue_v2` | A binary H&E tissue region per 8-bit RGB image. |
| `segment_dataset(out, choice, masks_folder=...)` | (notebook or Python only) | Cellpose segmentation; its settings are on the [settings page](settings.md#cellpose-settings-cellpose). |

## Expected output

In the output folder: the declarations in `morphobricks.toml`, `ignored_masks.toml` (types you
skip), the recorded masks in `run_manifest.json`, and `mask_representation.json` and
`mask_relationships.json` from the validation. Converted and generated masks are new files in
the masks folder, next to a `mask_lineage.jsonl` recording how each was made. Existing files are
never overwritten.

## Quality checks and limitations

- A `binary` mask holding two or more object values is refused
  (`R_MASK_CONTRADICTS_REPRESENTATION`); pixels cannot prove `instances` or `parent_labels`, so
  those are recorded as checked once read.
- A mask whose size or time points differ from its image's stops the run
  (`mask_size_mismatch`, `mask_planes_mismatch`); a 2-D mask is never reused for every plane of
  a time-lapse.
- `mask_missing` warns about images without a mask of a kind others have: their objects of that
  kind cannot be measured.
- **The H&E tissue rules `he_tissue_v1` and `he_tissue_v2` are provisional.** They are fixed
  colour rules, not trained segmentations, and their sizes are in pixels. Inspect the masks and
  the "kept" share before you use them, and use the result as a region (`region_mask` in the
  next brick), never as cells.
- **Cellpose** is not a dependency. Its model is never substituted and a GPU that is not
  available is refused, never replaced by the CPU. Review the masks it makes: they define the
  objects later bricks measure.
- Every mask refusal is in the [user guide](user_guide.md#7-step-4-masks-optional) and
  [Reference G](user_guide.md#reference-g-every-message-code).

## Complete examples

Each example starts from the registered dataset of the
first analysis of [Register your dataset](../usage.md#your-first-analysis) (`my_experiment` and its output folder
`my_experiment_MorphoBricks_Preprocessing`), unless it says otherwise.

### Existing masks

`my_masks` holds a `Cells` instance mask and a `Tissue` binary mask for every image:

```text
my_masks/
    Cells/
        ctrl/
            repeat_01/
                field_01.tif
                field_02.tif
        treated/
            repeat_01/
                field_01.tif
                field_02.tif
    Tissue/
        ctrl/
            repeat_01/
                field_01.tif
                field_02.tif
        treated/
            repeat_01/
                field_01.tif
                field_02.tif
```

<details>
<summary><strong>Python</strong></summary>

<!-- example: existing-masks -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "my_experiment_MorphoBricks_Preprocessing"
kinds = {"Cells": "instances", "Tissue": "binary"}  # your statement for each mask type
wf.register_masks(out, kinds, masks_folder="my_masks")  # updates morphobricks.toml

plan = mp.plan_preprocessing("my_experiment", masks_folder="my_masks")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)  # records the masks; the histograms are reused
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")

checked = wf.validate_masks(output_folder=out)  # reads every mask; mask_relationships.json
if not checked.ok:
    raise SystemExit(f"Masks refused: {[issue.code for issue in checked.issues]}")
print(checked.path)
```

</details>

<details>
<summary><strong>Command line (CLI)</strong></summary>

<!-- example: existing-masks-cli -->
```bash
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing --masks my_masks --type Cells=instances --type Tissue=binary
morphobricks-preprocessing run my_experiment --masks my_masks
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

</details>

### Converting a binary mask to objects

Continuing from the previous example, the connected pieces of the binary `Tissue` mask become
the instance mask `TissueRegions`, which is then declared, recorded and validated like any mask:

<details>
<summary><strong>Python</strong></summary>

<!-- example: convert-mask -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "my_experiment_MorphoBricks_Preprocessing"
made = wf.convert_masks(out, "Tissue", to_instances="TissueRegions")  # new files only
if not made.complete:
    raise SystemExit(f"Not converted: {made.failed}")
wf.register_masks(out, {"TissueRegions": "instances"})  # the new mask type

plan = mp.plan_preprocessing("my_experiment")  # the recorded masks folder
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
if not mp.preprocess_dataset(plan).written:
    raise SystemExit("Not written")
checked = wf.validate_masks(output_folder=out)
if not checked.ok:
    raise SystemExit(f"Masks refused: {[issue.code for issue in checked.issues]}")
```

</details>

<details>
<summary><strong>Command line (CLI)</strong></summary>

<!-- example: convert-mask-cli -->
```bash
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing --mask Tissue --to-instances TissueRegions
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing --type TissueRegions=instances
morphobricks-preprocessing run my_experiment
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

</details>

### H&E tissue masks

This example needs the `he-mask` extra ([installation](installation.md)). It starts from a
registered dataset `he` of 8-bit RGB slides, described with `image_type="rgb"` and the channels
`R`, `G`, `B` (`--image-type rgb --channels R,G,B`) and preprocessed, with no masks folder yet:

```text
he/
    core_a/a.tif
    core_b/a.tif
```

The rule writes the masks to a new folder `he_masks` beside the experiment, and records it by
running preprocessing again.

<details>
<summary><strong>Python</strong></summary>

<!-- example: he-tissue-masks -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "he_MorphoBricks_Preprocessing"
made = wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")  # provisional
if not made.complete:
    raise SystemExit("Some tissue masks were not written")
print(made.masks_folder, [r.fractions["kept"] for r in made.written])  # inspect the kept share
wf.register_masks(out, {"HETissue": "binary"}, masks_folder=made.masks_folder)

plan = mp.plan_preprocessing(output_folder=out)
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
if not mp.preprocess_dataset(plan).written:
    raise SystemExit("Not written")
checked = wf.validate_masks(output_folder=out)
if not checked.ok:
    raise SystemExit(f"Masks refused: {[issue.code for issue in checked.issues]}")
```

</details>

<details>
<summary><strong>Command line (CLI)</strong></summary>

<!-- example: he-tissue-masks-cli -->
```bash
morphobricks-preprocessing tissue-mask --output he_MorphoBricks_Preprocessing --to HETissue --rule he_tissue_v2
morphobricks-preprocessing declare-masks --output he_MorphoBricks_Preprocessing --type HETissue=binary --masks he_masks
morphobricks-preprocessing run --output he_MorphoBricks_Preprocessing
morphobricks-preprocessing masks --output he_MorphoBricks_Preprocessing
```

</details>

`images=None` (the default) masks every image declared RGB; an empty list is refused, never read
as "every image". Use `HETissue` as a region in the next brick, never as cells.

### Cellpose

Cellpose segmentation has no command-line route: use Python, or the notebooks
[`MorphoBricks_Cellpose.ipynb`](../../notebooks/MorphoBricks_Cellpose.ipynb) and
[`MorphoBricks_Preprocessing_Cellpose.ipynb`](../../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb).
Cellpose 4.2.1.1 must be installed (the notebook's *Install Cellpose*, or yourself), and the
model's weights are downloaded by Cellpose the first time it is used.

This example starts from the registered dataset `layouts` of
[different channel layouts](describe-your-experiment.md#different-channel-layouts-strict-answers),
whose channels include `ACTIN` and `DNA`. It goes the whole way: segment the cells into
`my_masks/Cells`, declare `Cells` as instance labels, run preprocessing again with the masks
folder, and validate the masks. Every choice is yours and recorded: the channels and their roles,
the model, the device and the settings ([Cellpose settings](settings.md#cellpose-settings-cellpose)).
The device is never replaced: `"cuda"` without a GPU is refused, not run on the CPU.

<details>
<summary><strong>Python</strong></summary>

<!-- example: cellpose -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.segmentation_cellpose import Settings

out = "layouts_MorphoBricks_Preprocessing"

# 1. Segment every image of the run into my_masks/Cells.
choice = wf.SegmentationChoice(
    mask_type="Cells",
    channels=["ACTIN", "DNA"],
    model="cpsam",
    device="cpu",  # or "cuda" on a GPU; never replaced by the other
    settings=Settings(diameter=30.0),
    output="cells",
    channel_roles=["cell", "nuclear"],
)
done = wf.segment_dataset(out, choice, masks_folder="my_masks")
if not done.complete:  # an image failed, or the batch stopped
    raise SystemExit(f"Segmentation incomplete: {done.counts}")

# 2. Declare what the new masks are: your statement, never inferred.
wf.register_masks(out, {"Cells": "instances"}, masks_folder="my_masks")  # morphobricks.toml

# 3. Run preprocessing again with the masks folder, so the run records the masks.
plan = mp.plan_preprocessing("layouts", masks_folder="my_masks")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")

# 4. Validate the masks: their pixel values and how the mask types relate.
checked = wf.validate_masks(output_folder=out)
if not checked.ok:
    raise SystemExit(f"Masks not valid: {[issue.code for issue in checked.issues]}")
print(mp.RunInputs.open(out).mask_types())  # ('Cells',)
```

</details>

Cellpose in detail, its notebooks and its record are in the
[user guide, Reference B](user_guide.md#reference-b-cellpose-in-detail).
