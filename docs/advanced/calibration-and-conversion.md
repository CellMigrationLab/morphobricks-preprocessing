# Calibration, axes and conversion

Measurements in micrometres need verified pixel sizes, and every analysis needs to know which
image dimension is depth, channel, time, Y or X. Preprocessing reads both from the image
metadata. This page is for images whose metadata lack or contradict what you know, and for
images that need a choice or new copies: Z-stacks, axes to name, or a different file format.
Each operation needs your decision; nothing is guessed, and the original images are only read.
It follows [Register your dataset](../usage.md#prepare-your-inputs).

## When you need this

| Your situation | Operation | Then |
|---|---|---|
| The headers give no pixel size, or a wrong one | Calibration: state the verified sizes | Preprocess again; calibration alone does not change histograms |
| The images do not name their axes, or name them wrongly | State the roles for the run, or write named-axis copies | Copies: describe and preprocess them |
| The images are Z-stacks | [Keep them as volumes, or project them](#z-stacks-keep-them-or-project-them) | Kept: run on the stacks. Projected: describe and preprocess the copies |
| You want your images and masks in one compressed folder, or later tools should read large images such as slides in parts | [Make an image bank](#the-image-bank) | Describe and preprocess the image bank |

## Axis roles

![Schematic: a Z-stack stored in the order Z, C, Y, X with the role of each dimension, and four cards comparing calibration (pixel size stated, pixels unchanged, no copies), axis correction (metadata name your roles, pixels unchanged, copies), projection (depth slices combined, pixels changed, copies) and conversion (same pixels in another format, copies)](../images/image-operations.svg)

*Schematic. An image file stores its dimensions in an order; the role of each is what it
means. The four operations on this page differ in what they change.*

A file stores its dimensions in an order, for example `ZCYX`: depth slices, then channels, then
rows and columns. The roles are your statement of what each stored dimension is. They are read
from the headers when every image names its axes. Otherwise you state them for the run
(`plan_preprocessing(axes=...)`, `run --axes`), or write named-axis copies whose metadata name
them, which the command line needs before it can publish a description.

In Python, `AxisMapping` takes the dimensions as the file stores them (a plain stack's pages
are `I`, an RGB TIFF's colour samples `S`) and your role for each. On the command line,
`--axes` lists your roles in stored order.

## Z-stacks: keep them or project them

A *volume* is a Z-stack kept whole, as one 3-D stack, instead of being reduced to a flat image.
An image with several depth slices needs your choice; there is no default. Without one, `check`
and `run` stop (`z_stacks_not_chosen`). Choose by the tool you will use next:

| | Keep the volumes | Project them to 2-D |
|---|---|---|
| Tools that take the result | Today only fiberfeatures. CellPatcher, MorphoEmbed, MorphoFeature, MorphoObjects and MorphoRelate refuse the run with a message. | Tools that analyse 2-D planes |
| What is written | No copies. The run folder holds the report and the record that these are volumes | 2-D copies in a new folder, described and run as their own experiment |
| Histograms, normalization and quality measures | None: every plane is opened, to check that it can be read | As for any 2-D image |
| When you run again | Every plane is read again | Unchanged images are not recomputed |
| Notebook | **Axes**: *Keep the 3-D stacks* | **Axes**: *Make flat (2-D) copies* |
| Python | `plan_preprocessing(..., keep_z_stacks=True)` | `convert_experiment(..., projection=...)` |
| Command line | `check` and `run` with `--keep-z-stacks` | `convert --project max`, `mean` or `sum` |

- The choice is recorded, and a later run in the same output folder takes it over.
- A run of volumes only writes no `plane_histograms.parquet` and no `image_qc.csv`. Open
  `report.html` to look at the stacks.
- Plane images and kept Z-stacks can be in one run (`W_MIXED_PLANES_AND_VOLUMES`), but today every
  tool, fiberfeatures included, refuses such a run. Put them in two experiments. If you keep them
  together, confirm the plane images' missing depth with `--missing-as-singleton` on `describe`,
  `check` and `run`.
- A mask of a kept Z-stack needs one plane per depth slice.
- Cellpose does not segment Z-stacks.
- OME-Zarr Z-stacks can be kept but not projected (`projection_zarr_not_supported`).

Complete examples: [keeping Z-stacks](#keeping-z-stacks) and
[projecting Z-stacks](#projecting-z-stacks).

## What you need

- For calibration: a registered dataset and pixel sizes you have verified, for example from the
  microscope's acquisition settings or a calibration slide.
- For copies: the stored order of each image's dimensions and the role of each, and a new, empty
  folder outside the experiment for the copies.

## What changes

**Calibration** changes no pixel and no histogram. Your statements are written to
`calibration.csv` in the output folder, and the next run records each image's sizes with their
source (`header`, `stated` or `pixels`). Calibration alone does not require histogram
recomputation in an otherwise unchanged restart run. The most specific statement applies:
an image's over its folder's, a folder's over the whole experiment's (`.`). A
stated size that differs from the header is used and reported
(`calibration_differs_from_header`). An image with neither a header size nor a statement is
reported as uncalibrated, never given a size.

**Copies form a new experiment folder.** `convert_experiment` (`convert`) writes the copies with
the experiment's folders and file names, and a conversion record
(`.morphobricks-conversion.json`) listing every original and copy with their checksums. Each
copy must be described and preprocessed as its own dataset. A folder of copies that changed after
conversion is refused (`copy_changed_after_conversion`): convert the originals again into a new
folder.

- *Axis correction* and *conversion* keep the pixel values: each plane of a copy holds exactly
  the values preprocessing reads from the original, with the same pixel type.
- *Projection* combines the depth slices of each channel and time point (`max`, `mean` or
  `sum`, optionally over a range of slices). It is a scientific choice: a maximum projection and
  a sum describe different quantities. The run records the method, and later tools can read it.

**`convert` does not copy masks.** Your masks folder stays outside the copies (the run puts the masks
in [an image bank](#the-image-bank)), and a mask is only
valid for a copy whose planes correspond to it pixel for pixel. After a projection, a mask made
for one slice or for the stack is not automatically valid for the projected image; the run
records such masks and warns (`masks_on_projected_images`). After a Y/X swap, masks of the
original images no longer align. Make or check the masks on the copies.

## The image bank

In the next release: masks in the image bank, OME-NGFF 0.5 and the notebook's button. Version
0.13.0a1 writes OME-Zarr copies of the images only.

An image bank is one folder that holds a compressed copy of all your images and the outlines of
your objects (your masks). You make it before the run, and the run works on it instead of on your
original files. It is optional.

**When to use it.** You want one tidy folder to keep, move or share. Your images are large, and
later tools should read only small parts of them. Or you want to see images and outlines together in
napari or Fiji. With small images and no such need, work on the original files.

**Steps.**

1. Make the image bank: `convert --store ome-zarr` on the command line,
   `convert_experiment(..., store="ome-zarr")` in Python, or **Work on an image bank** on the first
   screen of the notebook. Put it beside your experiment, for example `my_experiment_image_bank`.
   The notebook does this by itself.
2. Describe and run the image bank as your experiment, and give your masks folder as usual. The run
   first copies the masks into the image bank, unchanged, and then reads only the image bank.
3. To run again with other settings, use the same image bank with another output folder. Nothing is
   copied again.

```bash
morphobricks-preprocessing convert my_experiment --to my_experiment_image_bank --axes CYX --store ome-zarr
morphobricks-preprocessing describe my_experiment_image_bank --channels DNA,Actin --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing declare-masks --output my_experiment_image_bank_MorphoBricks_Preprocessing --masks my_masks --type Cells=instances
morphobricks-preprocessing run my_experiment_image_bank --masks my_masks
morphobricks-preprocessing masks --output my_experiment_image_bank_MorphoBricks_Preprocessing
```

**Space.** The image bank takes about the space of TIFF files compressed without loss. It is smaller
than uncompressed files, and several times larger than images saved as JPEG, as many slides are. The
largest size it can have is shown before it is written. Your original files are only read: you decide
whether to keep them on this computer.

**To move or share it.** Copy the whole folder, by any means. Run it in its new place with a new output
folder. A run checks that no image in it changed.

**If a mask changes.** The next run copies it again and says so. Earlier runs on the same image bank
then have to be run again. You can move the masks folder away once its masks are in the image bank:
leave out `--masks` then. A mask that cannot be copied is used from the masks folder, with a warning
that says why, for example when the image bank is on a disk that is full or read-only. A run that read
its masks from their files must be run again when the masks folder is moved away. If a run was
stopped while it copied masks, give `--remove-stale-lock` to the next `run`.

**What it does not do.**

- The results do not change: they are the same as on the original files.
- It holds one set of outlines for each name of mask. To compare two segmentations, give them two
  names, such as `Cells` and `Cells_v2`.
- All runs on an image bank see all its outlines. A run described before a kind of mask was added asks
  what this mask is, or you leave it out with `declare-masks --ignore`.
- `convert-mask` does not read masks in an image bank yet. Run your original images first and
  check their masks (`masks`), use `convert-mask` with that run's output folder, then run the image bank with the same masks folder.
- Images that were already OME-Zarr are copied as they are. Those of the older form 0.4 take no
  outlines: their masks are used from the masks folder, with a warning.
- Some parts of other MorphoBricks tools do not read OME-Zarr images yet, for example some cell
  pictures and live previews.

Making an image bank needs the `zarr` extra with zarr 3 ([installation](installation.md)).

## Parameters

| Operation | Python | Command line |
|---|---|---|
| State a pixel size | `wf.calibration_entry`, `wf.update_calibration` | `calibrate EXP --size TARGET AXES SIZE UNIT` |
| State the roles for a run | `axes=mp.AxisMapping(...)` | `run --axes ROLES` |
| Write named-axis copies | `wf.convert_experiment(exp, axes, destination)` | `convert EXP --to DEST --axes ROLES` |
| Keep Z-stacks as volumes | `keep_z_stacks=True` | `--keep-z-stacks` |
| Project Z-stacks | `projection=wf.Projection("max")` | `--project max` |
| Make an image bank | `store="ome-zarr"` | `--store ome-zarr` |
| Preview a conversion | `wf.preview_conversion(...)` | printed by `convert` |

A calibration statement has a target (`.` for the whole experiment, a folder or an image,
relative to the experiment), an axis (`X`, `Y`, `Z` or `T`; `XY` for both on the command line), a
positive size and a unit (`nm`, `um`, `mm`, ...). A deliberately uncalibrated image is stated
with `--pixels`. The complete signatures are in the examples below and in the
[command-line reference](cli.md#stating-pixel-sizes-calibrate).

## Expected output

- Calibration: `calibration.csv` in the output folder and, after the next run, each image's
  sizes and their source in `run_manifest.json`, which `RunInputs` gives to later tools.
- Copies: the destination folder with the copies and `.morphobricks-conversion.json`; once
  described and preprocessed, a registered dataset whose manifest records the conversion and any
  projection.

## Quality checks and limitations

- Never state a size you have not verified.
- A Z or T size is recorded only for images that have that axis; a projection whose metadata
  still give the stack's z-step gets no Z size.
- After a Y/X swap the copy has no X or Y size unless both were equal: state them again.
- `convert` keeps each image's stored order of dimensions; images stored in different orders
  must be exported again in one order. A plain stack holding several dimensions interleaved
  cannot be split by roles: save it again with its dimensions named.
- An image bank cannot record that an image is RGB: declare `image_type="rgb"` yourself.
- Every option and refusal is in the command-line reference:
  [stating pixel sizes](cli.md#stating-pixel-sizes-calibrate) and
  [named-axis copies](cli.md#named-axis-copies-convert).

## Complete examples

### Stating pixel sizes

The headers of the images of the first analysis of
[Register your dataset](../usage.md#your-first-analysis) give no pixel
size; the microscope's settings give 0.65 µm in X and Y for the whole experiment. Starting from
that registered dataset:

<details>
<summary><strong>Python — State verified pixel sizes</strong></summary>

<!-- example: calibration -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "my_experiment_MorphoBricks_Preprocessing"
stated = [wf.calibration_entry(".", axis, 0.65, "um") for axis in ("X", "Y")]
calibration, path = wf.update_calibration(
    out, lambda current: current.stating(stated), experiment_root="my_experiment"
)
print(path)  # calibration.csv in the output folder

plan = mp.plan_preprocessing("my_experiment")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)  # records the sizes; no row is recomputed
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(mp.RunInputs.open(out).manifest.files[0].pixel_sizes)  # X and Y: 0.65, stated
```

</details>

<details>
<summary><strong>CLI — State verified pixel sizes</strong></summary>

<!-- example: calibration-cli -->
```bash
morphobricks-preprocessing calibrate my_experiment --size . XY 0.65 um
morphobricks-preprocessing run my_experiment
```

</details>

### Named-axis copies of images that do not name their axes

`plain` holds plain TIFF stacks of two channels, collagen then fibronectin, whose files do not
name their axes, so their channel count cannot be checked against the description. You know
each is stored channel, then Y, then X:

```text
plain/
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
<summary><strong>Python — Write named-axis copies</strong></summary>

<!-- example: named-axis-copies -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

# Stored as a sequence of pages (I), then Y and X; your roles: channel, Y, X.
axes = mp.AxisMapping("IYX", ("C", "Y", "X"))
copies = wf.convert_experiment("plain", axes, "plain_named")  # the originals are only read
if not copies.written:
    raise SystemExit(f"Not converted: {[issue.code for issue in copies.issues]}")
print(copies.converted, copies.suggested_axes)  # the copies name their axes: CYX

statements = mp.FastStatements(
    channels=["COL", "FN"],
    image_type="channels",
    accept_ids=True,  # after reviewing the proposed IDs
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",
)
registered = mp.register_dataset(mp.scan_dataset("plain_named"), statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
if not mp.validate_dataset("plain_named").ok:
    raise SystemExit("Fix the errors of the check report, then check again.")
plan = mp.plan_preprocessing("plain_named")  # the copies name their axes
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
```

</details>

<details>
<summary><strong>CLI — Write named-axis copies</strong></summary>

<!-- example: named-axis-copies-cli -->
```bash
morphobricks-preprocessing convert plain --to plain_named --axes CYX
morphobricks-preprocessing describe plain_named --channels COL,FN --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check plain_named
morphobricks-preprocessing run plain_named
```

</details>

### Keeping Z-stacks

`my_zstacks` holds OME-TIFF Z-stacks of collagen and fibronectin, stored depth, channel, Y, X (its
folders are drawn [below](#projecting-z-stacks)). They are described and run as they are, for a
tool that takes volumes:

<details>
<summary><strong>Python — Register Z-stacks as volumes</strong></summary>

<!-- example: keep-z-stacks -->
```python
import morphobricks_preprocessing as mp

statements = mp.FastStatements(
    channels=["COL", "FN"],
    image_type="channels",
    accept_ids=True,  # after reviewing the proposed IDs
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",
)
registered = mp.register_dataset(mp.scan_dataset("my_zstacks"), statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
if not mp.validate_dataset("my_zstacks", keep_z_stacks=True).ok:
    raise SystemExit("Fix the errors of the check report, then check again.")
plan = mp.plan_preprocessing("my_zstacks", keep_z_stacks=True)  # your choice, recorded
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(mp.RunInputs.open(result.output_folder).fovs()[0].z_count)  # the depth slices
```

</details>

<details>
<summary><strong>CLI — Register Z-stacks as volumes</strong></summary>

<!-- example: keep-z-stacks-cli -->
```bash
morphobricks-preprocessing describe my_zstacks --channels COL,FN --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_zstacks --keep-z-stacks
morphobricks-preprocessing run my_zstacks --keep-z-stacks
```

</details>

### Projecting Z-stacks

`my_zstacks` is the same experiment. Maximum projections are written to `my_zstacks_max`, then described and run as their own
experiment:

```text
my_zstacks/
    ctrl/
        repeat_01/
            field_01.tif        ZCYX (every image)
            field_02.tif
    treated/
        repeat_01/
            field_01.tif
            field_02.tif
```

<details>
<summary><strong>Python — Project Z-stacks and register the copies</strong></summary>

<!-- example: projection -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

axes = mp.AxisMapping("ZCYX", ("Z", "C", "Y", "X"))  # the stored order and its roles
copies = wf.convert_experiment(
    "my_zstacks", axes, "my_zstacks_max", projection=wf.Projection("max")
)
if not copies.written:
    raise SystemExit(f"Not converted: {[issue.code for issue in copies.issues]}")
print(copies.projected)

statements = mp.FastStatements(
    channels=["COL", "FN"],
    image_type="channels",
    accept_ids=True,  # after reviewing the proposed IDs
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",
)
registered = mp.register_dataset(mp.scan_dataset("my_zstacks_max"), statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
if not mp.validate_dataset("my_zstacks_max").ok:
    raise SystemExit("Fix the errors of the check report, then check again.")
plan = mp.plan_preprocessing("my_zstacks_max")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(mp.RunInputs.open(result.output_folder).projection.method)  # max
```

</details>

<details>
<summary><strong>CLI — Project Z-stacks and register the copies</strong></summary>

<!-- example: projection-cli -->
```bash
morphobricks-preprocessing convert my_zstacks --to my_zstacks_max --axes ZCYX --project max
morphobricks-preprocessing describe my_zstacks_max --channels COL,FN --image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_zstacks_max
morphobricks-preprocessing run my_zstacks_max
```

</details>

### An image bank of RGB images

Later tools read large RGB slides (brightfield, H&E) best in small parts, which an
[image bank](#the-image-bank) allows. Here an image bank is made of an organised experiment of RGB
TIFF images, then described, registered and preprocessed as its own experiment:

```text
my_experiment/
    ctrl/
        repeat_01/
            field_01.tif        8-bit RGB (every image)
            field_02.tif
    treated/
        repeat_01/
            field_01.tif
            field_02.tif
```

What differs from the other copies:

- An RGB TIFF stores its three colour samples last. In Python the stored order is `YXS` (`S`:
  the samples) with the roles `Y`, `X`, `C`; on the command line the roles are `--axes YXC`. The
  samples become the copy's channel axis.
- OME-NGFF has no field for colour, so the copies cannot say RGB themselves. **Declare the image
  type yourself**: `image_type="rgb"` with the channels `R`, `G`, `B` (`--image-type rgb
  --channels R,G,B`). The run then uses the type the published description declares.
- Writing and reading the copies need the `zarr` extra with zarr 3
  ([installation](installation.md)).

The copies are written to `my_experiment_image_bank`, as `field_01.ome.zarr` and so on, so each
image keeps its position ID. The registered dataset is `my_experiment_image_bank_MorphoBricks_Preprocessing`.

<details>
<summary><strong>Python — Make an image bank of RGB images and register it</strong></summary>

<!-- example: ome-zarr-rgb -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

axes = mp.AxisMapping("YXS", ("Y", "X", "C"))  # the stored order and its roles
copies = wf.convert_experiment("my_experiment", axes, "my_experiment_image_bank", store="ome-zarr")
if not copies.written:
    raise SystemExit(f"Not converted: {[issue.code for issue in copies.issues]}")
print(copies.converted)  # one .ome.zarr image per TIFF

statements = mp.FastStatements(
    channels=["R", "G", "B"],
    image_type="rgb",  # your statement: OME-Zarr cannot say colour itself
    accept_ids=True,  # after reviewing the proposed IDs
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",
)
registered = mp.register_dataset(mp.scan_dataset("my_experiment_image_bank"), statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
if not mp.validate_dataset("my_experiment_image_bank").ok:
    raise SystemExit("Fix the errors of the check report, then check again.")
plan = mp.plan_preprocessing("my_experiment_image_bank")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(mp.RunInputs.open(result.output_folder).manifest.image_type)  # rgb
```

</details>

<details>
<summary><strong>CLI — Make an image bank of RGB images and register it</strong></summary>

<!-- example: ome-zarr-rgb-cli -->
```bash
morphobricks-preprocessing convert my_experiment --to my_experiment_image_bank --axes YXC --store ome-zarr
morphobricks-preprocessing describe my_experiment_image_bank --channels R,G,B --image-type rgb --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment_image_bank
morphobricks-preprocessing run my_experiment_image_bank
```

Run the commands in order and stop at the first one that does not succeed.

</details>

Fluorescence images are converted the same way with `store="ome-zarr"` (`--store ome-zarr`) and
their own axes; `--project` writes an image bank of projections.
