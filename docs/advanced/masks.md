# Masks

Masks mark the objects or regions you want to measure in each image: cells, nuclei, a tissue
region. They are optional. Preprocessing checks them and records them in the registered dataset,
so that later tools can measure objects or restrict a measurement to a region; masks never
change the intensity histograms. For each mask type you decide what it represents. This page
covers existing masks, converting masks, the H&E tissue mask and Cellpose segmentation. How to
arrange the masks folder is on [Organise your data](../organise-your-data.md#organise-your-masks).

## When you need this

| Your situation | What to do |
|---|---|
| You have segmentation masks (cells, nuclei, ...) | Declare them, preprocess again with the masks folder, validate them |
| A later tool needs objects, but your mask is binary; or you have a class image | Convert the mask, then declare the new mask |
| You have 8-bit RGB H&E slides and need the tissue region | Generate an H&E tissue mask (provisional rule) |
| You have no masks and need cells or nuclei | Segment with Cellpose (Python or the notebooks) |

## What you need

- A registered dataset: the output folder of [Register your dataset](../usage.md). Masks are
  added after a first run.
- A masks folder outside the experiment folder, with one subfolder per mask type and each mask
  at the path of its image (`my_masks/Cells/ctrl/repeat_01/field_01.tif` for
  `my_experiment/ctrl/repeat_01/field_01.tif`), or with the mask type as a file-name ending
  (`my_masks/ctrl/repeat_01/field_01_cp_masks.tif`, as Cellpose saves them). Label images inside
  an OME-Zarr image are found automatically. Do not mix the two external naming conventions
  for the same mask.
- Each mask with the width and height of its image and, for a time-lapse, one mask plane per
  time point: a 2-D mask is never applied to every time point. Save a stack of masks with one
  page per time point, as Fiji and most programs do. A file that packs many planes into one
  compressed block has to be opened whole to show one of them: it is refused when that needs more
  than 1 GiB of memory, with how to save it again. A higher memory limit helps the mask step and
  the mask conversion only; the step then warns that later steps will refuse the mask.
- Complete files. A mask whose end is missing (an interrupted copy or download) is refused; copy it
  again.
- For each mask type, its representation. This is your statement; it is never inferred:

![Schematic, not experimental data: a binary mask where all objects have the value 1 and touching objects merge; instance labels where each object has its own number; parent labels where several pieces share the number of their parent](../images/mask-representations.svg)

*The three mask representations, drawn as a schematic.*

| Representation | Meaning | Example |
|---|---|---|
| `binary` | Inside or outside: 0 and one other value (or true/false). | A tissue region |
| `instances` | Every object has its own whole number; 0 is the background. | Cells or nuclei from Cellpose |
| `parent_labels` | One number per parent object, whose pixels may lie in several pieces. | Mitochondria labelled with their cell's number |

Every layout rule is in [the user guide, Reference A](user_guide.md#masks-optional).

## What changes

Masks add three steps after a first run:

1. **Declare** each mask type and its representation (`workflow.register_masks`,
   `declare-masks`). This updates the published description (`morphobricks.toml`). A type you do
   not use can be ignored instead (`ignore=`, `--ignore`).
2. **Preprocess again** with the masks folder (`plan_preprocessing(..., masks_folder=...)`,
   `run --masks`). The run records the mask files. With otherwise unchanged inputs and
   settings, restart mode reuses the existing image histograms, except after an upgrade; verification can still read
   source files.
3. **Validate** the masks (`workflow.validate_masks`, `masks`). Every mask's pixels are read and
   checked against its declared representation, and the relationships between mask types (which
   lie inside which) are written to `mask_relationships.json`. Later tools accept only validated
   masks (`A_MASK_UNCHECKED`).

When you add, change or convert masks later, repeat the three steps. A later tool refuses masks
the run did not record (`UnrecordedFilesError`).

## Parameters

| Step | Python (`workflow`) | Command line |
|---|---|---|
| Declare | `register_masks` | `declare-masks --type Cells=instances` |
| Record | `plan_preprocessing(masks_folder=...)` | `run --masks FOLDER` |
| Validate | `validate_masks` | `masks --output OUT` |
| Convert | `convert_masks` | `convert-mask` |
| H&E tissue | `generate_tissue_masks` | `tissue-mask` |
| Cellpose | `segment_dataset` | none |

- For masks named by a file-name ending, `--type cp_masks=instances:Cells` gives the ending,
  then the mask type.
- `mask_axes` (`--mask-axes Cells=TYX`) states the axes of plain mask stacks of time points.
- `masks_folder=False` (`--no-masks`) drops a recorded masks folder.
- `convert_masks` writes the 8-connected objects of a binary mask (`to_instances`), or one binary
  mask per class value of a class image (`to_classes`), or the numbered cores of a tissue mask
  (`to_cores`).
- Cellpose settings are on the [settings page](settings.md#cellpose-settings-cellpose).

The complete calls are in the examples below.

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
- The H&E tissue rules (`he_tissue_v3` by default) are provisional. They are fixed
  colour rules, not trained segmentations, and their sizes are in pixels. Inspect the masks and
  the "kept" share before you use them, and use the result as a region (`region_mask` in the
  next tool), never as cells.
- Cellpose is not a dependency. Its model is never substituted and a GPU that is not
  available is refused, never replaced by the CPU. Review the masks it makes: they define the
  objects later tools measure.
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
<summary><strong>Python — Declare, record and validate existing masks</strong></summary>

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
result = mp.preprocess_dataset(plan)  # the masks; histograms are reused, except after an upgrade
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")

checked = wf.validate_masks(output_folder=out)  # reads the masks; mask_relationships.json
if not checked.ok:
    raise SystemExit(f"Masks refused: {[issue.code for issue in checked.issues]}")
print(checked.path)
```

</details>

<details>
<summary><strong>CLI — Declare, record and validate existing masks</strong></summary>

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
<summary><strong>Python — Convert a binary mask to objects</strong></summary>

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
<summary><strong>CLI — Convert a binary mask to objects</strong></summary>

<!-- example: convert-mask-cli -->
```bash
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing --mask Tissue --to-instances TissueRegions
morphobricks-preprocessing declare-masks --output my_experiment_MorphoBricks_Preprocessing --type TissueRegions=instances
morphobricks-preprocessing run my_experiment
morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing
```

</details>

### Numbering tissue cores

**This step is optional.** A slide can hold several separate pieces of tissue, such as the cores of
a tissue microarray. This step gives each piece its own number, so that you can compare results
per core. It writes a new mask; your tissue mask is only read and does not change.

```bash
morphobricks-preprocessing convert-mask --output my_experiment_MorphoBricks_Preprocessing --mask Tissue --to-cores TissueCores
```

In Python: `workflow.convert_masks(out, "Tissue", to_cores="TissueCores")`. Add
`smallest_core_mm2=0.4` for your own limit in mm². The command and Python both say how many cores
were numbered in each image.

Then declare `TissueCores` as `instances`, run preprocessing and the mask step again, as for any
converted mask. The report then shows the slide with the numbers, and the number of cores in each
image.

- **What gets a number:** each separate piece of at least 0.05 mm². Smaller bits stay in the tissue
  mask and get no number. `--smallest-core-mm2 0.2` sets another limit. The image
  needs a pixel size; without one the step stops and says so. A wrong pixel size gives a wrong
  limit, without a message.
- **The order:** 1, 2, 3, ... by each core's topmost row, from the top of the image down (from the
  left within a row). In a tilted row of cores the numbers can jump, so look at the picture.
- **Cores cut by the image border** get a number too. The report counts them.

**Please check the number of cores.** The step does not know what a core is. Dirt larger than the
limit gets a number too. Cores that touch share one number, and a core in several large parts gets
several. We tried it on one made-up sheet of seven cores (all seven found) and on a few real slides.
The dirty slide CMU-1 gave 13 numbers: 4 pieces of tissue (12 to 22 mm²) and 9 pieces of dirt (0.06
to 0.36 mm²). We have not tried it on a real tissue microarray.

**If dirt gets numbers, use a larger limit:** one above the dirt and below your smallest core. On
CMU-1, `--smallest-core-mm2 0.4` leaves out all the dirt and keeps the 4 pieces of tissue.

### H&E tissue masks

**This step is optional.** If you make no tissue mask, none is made and none is used. To use your
own tissue or region mask instead, declare it as in [Existing masks](#existing-masks); no command
here changes or overwrites it.

For H&E images (a unit declared `image_type = "rgb"`), the tissue-mask rule writes a binary region
mask of the tissue. The images must be 8-bit RGB, with three colour channels, one depth plane and
one time point. Inspect the masks (the notebook's preview, the pictures, or the "kept" share)
before declaring them.

**The rule in two sentences.** `he_tissue_v3` finds the bare glass in each image: the largest
area of almost exactly one brightness and colour (tissue varies more), leaving out white and black
filling. A pixel more than 3.5 % darker than that glass is tissue: nuclei, dense epithelium, pale stroma, red blood cells and folds are kept.

| Rule | Keeps | Use it for |
|---|---|---|
| `he_tissue_v3` (the default since v0.12.0) | Every kind of tissue, nuclei included; leaves out empty glass, lumens and fat holes of 800 pixels or more, and specks under 200 pixels | Tissue area, anything measured per tissue area, choosing where to look |
| `he_tissue_v2` (the default before) | Only the tissue **between** the nuclei: leaves out nuclei and red blood cells as well | Fibre measurements, for example in fiberfeatures, where nuclei would be measured as fibres |
| `he_tissue_v1` | As `he_tissue_v2`, with the glass taken as pure white (255) | Repeating old runs; it keeps nothing when the glass is grey |

**What is wrong with `he_tissue_v2` as a tissue mask.** It leaves out 91 to 99.8 % of the dark
nuclear pixels of seven public tissue cores, so glands, epithelium and other cell-rich tissue
disappear, and it also loses pale stroma that it should keep: on one core it kept 7 % of the image
where the tissue is about 16 %. Never use its area as the tissue area. It stays available,
unchanged, so that old runs can be repeated. **Tissue areas from different rules are not
comparable:** use one rule for a whole study, and make the masks again (under a new mask ID) if you
change it. One mask ID holds the masks of one rule: `tissue-mask` refuses to add masks of another
rule to it, and names the `--rule` that continues it and a free ID.

- It is a **fixed rule**, not a trained segmentation. All the rules are provisional and may be
  replaced in a later version; the rule is recorded with each mask. Its sizes are **in pixels**:
  the same rule on images of another magnification leaves out pieces of another physical size.
- **What the rule cannot do.** Look at these masks before you use them, or draw your own:
    - **Images without bare glass.** The rule needs some empty glass (or an empty lumen) to compare
      with. In an image that is tissue from edge to edge, the palest tissue is taken as glass and
      left out.
    - **Uneven light and stitched tiles.** Glass more than 3.5 % darker than the glass the rule found
      is kept as tissue. In a stitched image, a tile whose glass is about 4 % darker than the rest is
      kept whole, without a warning. Where the light falls smoothly, a fall of 8 % across the image
      kept glass in four of our nine test images, and 15 % in most. Correct the light first, or draw your own mask.
    - **Narrow gaps.** Gaps and lumens under 800 pixels count as tissue, and so can narrow empty
      spaces between fibres or cells.
    - **Lumens darker than the outside glass.** Scanner stray light can make an empty lumen inside the
      tissue a little darker than the glass around it. It is then kept: on one of our two test
      slides the whole uterine lumen, 4 to 5 % darker, was kept (about 1 % of the kept area).
    - **Black filling** (exact black, as around a stitched image) is left out as empty space, in pieces
      of 800 pixels or more. Tissue clipped to exact black over such an area, such as a dark fold or
      dense pigment, is left out too. Nearly black pixels are kept.
    - **Little glass and a white border.** A white border, white filling or glare does no harm while
      the image shows clear glass of its own. Without it, the white is taken as the glass,
      unless the image holds a pale, even area: that is then taken as the glass and left out, even if
      it is tissue. The command warns when there is more pure white than glass.
- **How far it was checked.** On hand-drawn areas of nine public images it kept 98 to 99 % of the
  tissue and 0.4 to 0.6 % of the glass. The 3.5 % was chosen after all nine images had been seen, so
  this is only a partial check on new images: look at your own masks.
- **Warnings.** The mask is always written, but `tissue-mask` (and the notebook card, and
  `warnings` on the Python results) warns you when 95 % or more of the image is kept, and when no
  clear area of bare glass was found. The second warning is a check on the colours in the image: it
  can miss an image without glass, and it can also appear when there is glass of uneven colour. A
  third warning says that much of the image is pure white and that a darker, even area was taken as
  the glass. If the white is filling, the mask is right. If the white is the glass itself, pale
  tissue may be missing: draw or supply your own mask.
- **Dirt and faint tissue.** Pen marks, dust, hairs, cover-slip edges and other dirt larger than 200 pixels are
  kept as tissue, because they are darker than the glass. Very pale stroma is lost in places, and
  out-of-focus edges can be a few pixels too wide.
- The optical densities, and the stain maps shown in the pictures, are computed by the
  normalization brick.
- `--image PATH` (repeatable) writes only those images; by default every image of a unit
  declared rgb. Images with depth slices or time points, not 8-bit or not three channels are
  refused.
- The files go to `<NEW_ID>/<the image's folders>/<image name>.tif` (1 = kept, 0 = left out),
  compressed without loss (deflate), next to `mask_lineage.jsonl`, which records the image, the
  complete rule and its digest, the exact installed code that computed it, the library versions
  and the mask's purpose, `tissue_region`. An image where nothing is kept gives an all-zero
  mask: a valid, empty region.
- **Pictures to check each mask.** `<NEW_ID>/inspection/`, in the masks folder, holds one folder
  per image (`<condition>/<repeat>/<technical repeat>/<image name>/`, for example
  `HETissue/inspection/CTRL/rep1/single/a/`) of small
  pictures (at most 1024 pixels a side) of each colour channel as read (`input.R.png`, ...) and
  of the mask drawn over it (`tissue.R.png`, ...), and one `inspection.json` for all of
  them, which says what each picture shows. Three more, each with a legend and a caption, say
  why a pixel is left out:
  - `stain_hematoxylin.png` and `stain_eosin.png`: how much of each stain the rule measured
    (brighter = more). `he_tissue_v3` does not use them; they are there to help you read the
    image. For `he_tissue_v2` and `he_tissue_v1` the rule's limit is an orange mark on the grey
    scale: nuclei are
    found where hematoxylin reaches 0.05; red blood cells where eosin reaches 0.06, the colour
    is strongly red and there is little hematoxylin (under 0.03). Empty space is found from how
    dark the image is, not from these maps. The limits apply to single pixels, while each point
    of a picture is the average of many (45 x 45 pixels on a large slide), so small nuclei and
    red blood cells look dimmer than they are. The scale is set for each image and leaves out
    the brightest 0.5 % of the points: do not compare brightness between images, and a limit
    "off this scale" can still be reached by single pixels.
  - `excluded.png`: what the mask leaves out: empty space (yellow) and, for `he_tissue_v2` and
    `he_tissue_v1`, nuclei (light blue) and red blood cells (dark orange, "(none)" when none were
    found), over the green channel. An outlined
    area is mostly left out. A paler tint without an outline is at least partly left out: on a
    slide, one point can hold both kept and left-out pixels, so scattered nuclei look pale
    rather than outlined. Where areas overlap, empty space is drawn on top, then red blood
    cells, then nuclei. `he_tissue_v3` keeps gaps under 800 pixels and leaves out specks under 200
    pixels; `he_tissue_v2` and `he_tissue_v1` keep the specks they ignore. For the exact pixels,
    open the mask itself.

  That is nine pictures an image, usually 3 to 6 MB together. `--inspection none` (Python
  `RouteChoice(..., inspection="none")`) writes
  only the mask; `full` writes the same nine pictures, as the mask itself is the full-resolution
  region (stain maps and left-out regions at full resolution are missing: #714). A mask written before these three
  pictures existed keeps its six; for all nine, write it under another mask ID. The mask step never takes this folder for masks. Each image adds its own
  pictures, so you can write the images in several runs. Do not add or remove single files there:
  `tissue-mask` then refuses to add to the folder and says what to do. To remove one image's
  pictures, delete its whole folder. A picture you edit under its own name is replaced when its
  mask is written again: keep edits elsewhere.
- **One `tissue-mask` at a time per mask ID.** Two commands writing the same mask ID at once can
  lose pictures of each other's masks and, if they save a mask in the same instant, a line of
  `mask_lineage.jsonl`. A mask without its line cannot be used: the command then
  stops with an error after its last image, which names the masks and says what to do. Run them one
  after the other, or give each its own `--to`.
- **Do not add files while it runs.** The experiment and masks folders are listed once, before the
  first image. A mask added to them meanwhile is reported after the last image, not before.
- **Masks already saved.** A mask already saved and reused keeps the pictures it was written
  with; the command says so when you asked for others, or when the pictures there are of an
  earlier mask.
- **Masks written by an earlier version** (uncompressed, without a recorded purpose) are not
  reused, overwritten or added to: `tissue-mask` refuses their mask ID before reading anything
  and says how to rebuild: write the masks under a new ID with `--to` (then declare that one),
  or remove the old folder and its declaration and run the command again.
- Before declaring the generated mask, an identical retry can reuse existing files when their
  contents and the software identity can be verified. Once the mask ID is declared,
  `tissue-mask` refuses to write under that ID. To generate another version, choose a new ID
  with `--to`. If the command says the mask will not be reused on retry, the installed code
  could not be verified (for example a development install, `pip install -e`): the mask is
  written, but a second run with the same ID is refused; use a new ID.
- **A run without a masks folder** (scanner images often have no masks) gets one first:
  `tissue-mask` creates `<experiment>_masks` beside the experiment folder (or the new, empty
  folder `--masks FOLDER` names), records it by running preprocessing again on the output folder
  with that masks folder, exactly as `run --masks FOLDER` records one, and says so in one line.
  Histograms of verified unchanged images are reused, except after an upgrade; content verification may still reread
  the source files. A folder that exists and is not empty is never adopted:
  give another, or run preprocessing with `--masks` yourself if it is your masks folder.
- **Whole slides are masked by tiles.** By default (`--route auto`, `route="auto"`) an image
  whose whole-plane computation fits the memory budget (1 GiB, about 9.5 million pixels) is
  computed at once; a larger one, such as a whole slide, is read and computed by tiles. Both
  routes write the same file, byte for byte, with the same `mask_lineage.jsonl` line, so a mask
  written one way is reused by the same call the other way. `--route whole_plane` or
  `--route tiled` chooses one; a route that cannot run (over the memory budget, or a file the
  tiled reader cannot read by windows) is refused, naming the other, and never switches by
  itself. `--memory-limit SIZE` (for example `4GiB`) raises the budget, for example to compute
  at once a large image that cannot be read by windows. **An ordinary slide needs no option:** to
  stay within the budget the tiled route first makes its read cache smaller, then uses fewer
  workers than you asked for, and the command says so. It never uses more memory than the budget
  by itself, and the mask is the same. If that is still not enough, the refusal starts with the
  `--memory-limit` to type. The budget bounds the computation's
  working memory, not the whole process: Python and its libraries (about 300 MiB) come on top.
  `--workers N` computes tiles in `N`
  threads, each needing about 700 MiB more of the budget: for 4 on a whole slide, add
  `--memory-limit 4GiB` (in Python, `route=RouteChoice(...)` of `dataset_tissue`). The command prints the route each image was computed on (for a mask already saved
  and reused, the route it was checked on); it is not written beside the mask. A saved mask
  whose file is not laid out as written (another size, dtype, compression, strips or tiling) is not
  reused on either route: the command refuses it as a different mask. The preview reads the whole image, so it refuses a whole slide: write the mask instead.
  The notebook card then shows a picture of the written mask (white kept, black left out, at
  most 1024 pixels a side); in Python, `he_tissue_thumbnail.tissue_mask_thumbnail(run, result)`
  returns it; the command line shows no picture. The mask step (`masks`) reads a mask over its
  memory limit, such as a whole-slide tissue mask, by bands of rows, with the same results.
- A refusal names the image once, then what to do.
- Then declare it as `binary`, run preprocessing and the mask step again (the command prints
  these commands with your folders; the complete example follows). Use it **as a region**: in
  the next brick's settings, `region_mask = "HETissue"` (for example fiberfeatures). It is never
  a set of cells: do not pass it as cell-mode labels.
- **In the notebook**, the card **Make an H&E tissue mask (optional)**, beside **Convert a
  mask**, runs the same function: choose the RGB positions (or **Choose all of this unit**),
  **Preview** one image (empty space tinted grey, with the kept share; nothing is written), type the new mask ID, then **Write the tissue mask**. It uses
  `he_tissue_v3` unless you choose another rule and, unlike the command line and Python, needs a run that already records a
  masks folder (it creates none). Its closed **Advanced** section offers the command line's
  choices, with the same values and defaults: **Rule** (as `--rule`), **Route** (`auto`, `whole_plane`
  or `tiled`), **Memory budget** (1 GiB; a size such as `2 GiB`, read like `--memory-limit`),
  **Workers** (1; a whole number of at least 1) and **Inspection pictures** (`thumbnails`, `none`
  or `full`, as `--inspection`). A wrong value is named in the card and nothing is read; the
  card's refusals name these controls, not a flag. The route, the budget and the workers never
  change the masks; the rule does.
- **Without a run**, Python's `he_tissue_mask_array` computes the same rule on one 8-bit
  `(Y, X, 3)` array and writes nothing: it has no lineage file and cannot be declared as a mask
  of a run.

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
<summary><strong>Python — Make H&E tissue masks</strong></summary>

<!-- example: he-tissue-masks -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

out = "he_MorphoBricks_Preprocessing"
made = wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v3")  # provisional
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
<summary><strong>CLI — Make H&E tissue masks</strong></summary>

<!-- example: he-tissue-masks-cli -->
```bash
morphobricks-preprocessing tissue-mask --output he_MorphoBricks_Preprocessing --to HETissue --rule he_tissue_v3
morphobricks-preprocessing declare-masks --output he_MorphoBricks_Preprocessing --type HETissue=binary --masks he_masks
morphobricks-preprocessing run --output he_MorphoBricks_Preprocessing
morphobricks-preprocessing masks --output he_MorphoBricks_Preprocessing
```

</details>

`images=None` (the default) masks every image declared RGB; an empty list is refused, never read
as "every image". Use `HETissue` as a region in the next tool, never as cells.

### Cellpose

Cellpose segmentation has no command-line route: use Python, or the notebooks
[`MorphoBricks_Cellpose.ipynb`](../../notebooks/MorphoBricks_Cellpose.ipynb) and
[`MorphoBricks_Preprocessing_Cellpose.ipynb`](../../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb).
Cellpose 4.2.1.1 must be installed (the notebook's *Install Cellpose*, or yourself).
Preprocessing downloads the weights of a built-in model the first time you use it and checks
them ([details](user_guide.md#reference-b-cellpose-in-detail)).

This example starts from the registered dataset `layouts` of
[different channel layouts](describe-your-experiment.md#different-channel-layouts-strict-answers),
whose channels include `ACTIN` and `DNA`. It goes the whole way: segment the cells into
`my_masks/Cells`, declare `Cells` as instance labels, run preprocessing again with the masks
folder, and validate the masks. Every choice is yours and recorded: the channels and their roles,
the model, the device and the settings ([Cellpose settings](settings.md#cellpose-settings-cellpose)).
The device is never replaced: `"cuda"` without a GPU is refused, not run on the CPU.
A time-lapse is segmented one time point at a time, each on its own, into one mask with a plane
per time point (axes `TYX`, so no `mask_axes` is needed); its labels are not linked across time
points. An image with more than one Z plane fails.

<details>
<summary><strong>Python — Segment with Cellpose and register the masks</strong></summary>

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
