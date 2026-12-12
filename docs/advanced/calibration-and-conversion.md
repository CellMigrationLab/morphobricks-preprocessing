# Calibration, axes and conversion

Measurements in micrometres need verified pixel sizes, and every analysis needs to know which
image dimension is depth, channel, time, Y or X. Preprocessing reads both from the image
metadata. This page is for images whose metadata lack or contradict what you know, and for
images that need new copies: Z-stacks to project, axes to name, or a different file format.
Each operation needs your decision; nothing is guessed, and the original images are only read.
It follows [Register your dataset](../usage.md#prepare-your-inputs).

## When you need this

| Your situation | Operation | Then |
|---|---|---|
| The headers give no pixel size, or a wrong one | Calibration: state the verified sizes | Preprocess again; calibration alone does not change histograms |
| The images do not name their axes, or name them wrongly | State the roles for the run, or write named-axis copies | Copies: describe and preprocess them |
| The images are Z-stacks | Projection: write 2-D copies (maximum, mean or sum) | Describe and preprocess the copies |
| Large images, such as RGB slides, that later tools should read in windows | Conversion: write OME-Zarr copies ([example](#ome-zarr-copies-of-rgb-images)) | Describe and preprocess the copies |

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

**Masks are not converted.** Your masks folder stays outside the copies, and a mask is only
valid for a copy whose planes correspond to it pixel for pixel. After a projection, a mask made
for one slice or for the stack is not automatically valid for the projected image; the run
records such masks and warns (`masks_on_projected_images`). After a Y/X swap, masks of the
original images no longer align. Make or check the masks on the copies.

## Parameters

| Operation | Python | Command line |
|---|---|---|
| State a pixel size | `wf.calibration_entry`, `wf.update_calibration` | `calibrate EXP --size TARGET AXES SIZE UNIT` |
| State the roles for a run | `axes=mp.AxisMapping(...)` | `run --axes ROLES` |
| Write named-axis copies | `wf.convert_experiment(exp, axes, destination)` | `convert EXP --to DEST --axes ROLES` |
| Project Z-stacks | `projection=wf.Projection("max")` | `--project max` |
| Write OME-Zarr copies | `store="ome-zarr"` | `--store ome-zarr` |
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
- OME-Zarr copies cannot record that an image is RGB: declare `image_type="rgb"` yourself.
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

### Projecting Z-stacks

`my_zstacks` holds OME-TIFF Z-stacks of collagen and fibronectin, stored depth, channel, Y, X.
Maximum projections are written to `my_zstacks_max`, then described and run as their own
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

### OME-Zarr copies of RGB images

Large RGB slides (brightfield, H&E) are best read by later tools in windows, which OME-Zarr
copies allow: each copy is stored in chunks of one plane by at most 1024 x 1024 pixels. Here an
organised experiment of RGB TIFF images is converted to OME-Zarr, then described, registered and
preprocessed as its own experiment:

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
- Writing the copies needs nothing extra; reading them needs the `zarr` extra
  ([installation](installation.md)).

The copies are written to `my_experiment_zarr`, as `field_01.ome.zarr` and so on, so each
image keeps its position ID. The registered dataset is `my_experiment_zarr_MorphoBricks_Preprocessing`.

<details>
<summary><strong>Python — Convert RGB images to OME-Zarr and register them</strong></summary>

<!-- example: ome-zarr-rgb -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

axes = mp.AxisMapping("YXS", ("Y", "X", "C"))  # the stored order and its roles
copies = wf.convert_experiment("my_experiment", axes, "my_experiment_zarr", store="ome-zarr")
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
registered = mp.register_dataset(mp.scan_dataset("my_experiment_zarr"), statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
if not mp.validate_dataset("my_experiment_zarr").ok:
    raise SystemExit("Fix the errors of the check report, then check again.")
plan = mp.plan_preprocessing("my_experiment_zarr")
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
print(mp.RunInputs.open(result.output_folder).manifest.image_type)  # rgb
```

</details>

<details>
<summary><strong>CLI — Convert RGB images to OME-Zarr and register them</strong></summary>

<!-- example: ome-zarr-rgb-cli -->
```bash
morphobricks-preprocessing convert my_experiment --to my_experiment_zarr --axes YXC --store ome-zarr
morphobricks-preprocessing describe my_experiment_zarr --channels R,G,B --image-type rgb --accept-ids --comparable --confirmed-on 2026-12-04 --publish
morphobricks-preprocessing check my_experiment_zarr
morphobricks-preprocessing run my_experiment_zarr
```

Run the commands in order and stop at the first one that does not succeed.

</details>

Fluorescence images are converted the same way with `store="ome-zarr"` (`--store ome-zarr`) and
their own axes; `--project` writes OME-Zarr projections.
