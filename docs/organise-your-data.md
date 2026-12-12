# Organise your data

MorphoBricks reads the experimental design of your images from their folders: which condition
each image belongs to, which biological preparation it comes from, which well or dish it was
imaged in, and which masks go with it. This page shows how to arrange the folders so that this
design is recorded correctly. It needs no programming. It applies to every MorphoBricks tool
that starts from a registered dataset.

When your folders are ready, the next page, [Register your dataset](usage.md), describes them
and prepares them for analysis.

## What you need

**Images.** MorphoBricks reads these image files:

- TIFF files (`.tif`, `.tiff`), including OME-TIFF and ImageJ hyperstacks.
- OME-Zarr images (OME-NGFF 0.4 and 0.5), one image per `.zarr` folder. A plate, or an export
  holding several images in one store, is refused: export each image on its own. OME-Zarr
  needs an optional extra of the installation ([installation in detail](advanced/installation.md)).
- Fluorescence images with one or more separate channels, or RGB colour images (exactly three
  colour samples: red, green and blue, with an integer pixel type), such as brightfield or H&E
  slides.
- Integer or floating-point pixels; every image of one experiment has the same pixel type.
- Time-lapse images: each time point is analysed as its own plane.
- Masks (optional): label images that mark cells, nuclei, tissue or other regions.

**Containers and analysed dimensions are different things.** A file format can store more
than MorphoBricks analyses. MorphoBricks analyses **2-D planes**: every channel of the image at
one time point. A time-lapse is split into one plane per time point, so it is supported. A
Z-stack (more than one depth slice) is refused with the message `z_stack_not_supported`, even
in a supported file format. Make 2-D projected copies of your Z-stacks first (maximum, mean or
sum), then organise and use the copies: see
[projecting Z-stacks](advanced/calibration-and-conversion.md#projecting-z-stacks). A Z axis holding a single
slice is fine. Files that hold several positions, scenes or tiles are not supported yet: export
each position as its own file.

The complete list of supported images is in the
[user guide, Reference C](advanced/user_guide.md#reference-c-supported-images).

## Understand the experiment hierarchy

| Term | Meaning | Example |
|---|---|---|
| **Experiment** | Everything that is analysed together: one folder. | `my_experiment/` |
| **Condition** | What you varied, the groups you compare. | control, treated |
| **Biological repeat** | One independent biological preparation: the unit of independent replication. | a culture prepared on one day, one animal, one donor |
| **Technical repeat** | A repeated measurement of one preparation (optional). | a well, a dish, a coverslip, a tissue section |
| **Field of view** | One image file: one position imaged. | `field_01.tif` |
| **Acquisition** | The images of one technical repeat folder. They share one channel layout. | every image in `repeat_01/well_A1/` |
| **Channel** | One stored intensity component of an image, identified by its stored order. | C0 = DNA stain, C1 = actin |
| **Mask** | A separate label image that marks objects or regions of one image. | the cells, the nuclei, the tissue |

The folders under the experiment folder have up to three levels: the condition, the biological
repeat and, optionally, the technical repeat. The images are in the last folder of each branch.

<!-- organise: hierarchy -->
```text
my_experiment/                  the experiment folder
    ctrl/                       condition
        repeat_01/              biological repeat
            well_A1/            technical repeat (optional)
                field_01.tif    field of view (one image)
                field_02.tif
            well_A2/
                field_01.tif
        repeat_02/
            field_01.tif        technical repeat: single (no folder)
    treated/
        repeat_01/
            well_A1/
                field_01.tif
        repeat_02/
            field_01.tif
```

**Folder names are your labels.** They are proposed as the identities that every later tool
uses. You review them before anything is recorded.

**Optional levels and `single`.** A branch may stop early. A missing level means that the level
has one member, and it is recorded with the identity `single`: above,
`ctrl/repeat_02/field_01.tif` has the technical repeat `single`. Images placed directly in the
experiment folder have the condition, biological repeat and technical repeat `single`. A folder
may itself be named `single` (lower case) when it is the only folder in its place. No fourth
level of folders exists: a folder below the technical repeat is refused
(`folder_too_deep`), so that no layer of images is lost silently.

**Observations are not repeats.** Fields of view, and the cells, nuclei or patches measured in
them later, are observations made within a biological repeat. Imaging more fields, or
measuring more cells, does not add biological repeats: statistical comparisons between
conditions rest on the number of independent biological preparations.

## Choose the appropriate folder organisation

Choose the example that matches how your experiment was actually done.

### A. Simple collection of images

Images placed directly in the experiment folder form one group:

<!-- organise: simple -->
```text
my_images/
    field_01.tif
    field_02.tif
    field_03.tif
```

Every image has the condition, biological repeat and technical repeat `single`. This is fine
for looking at images, making masks or measuring objects, but it records no conditions and no
independent preparations, so it supports no statistical comparison between groups. If the
images come from different conditions or preparations, use one of the layouts below.

### B. Paired biological repeats

Each biological preparation was split between the conditions (for example, one culture
divided into a control dish and a treated dish), and the folders are named the same under
every condition:

<!-- organise: paired -->
```text
my_experiment/
    ctrl/
        repeat_01/
            field_01.tif
            field_02.tif
        repeat_02/
            field_01.tif
        repeat_03/
            field_01.tif
    treated/
        repeat_01/
            field_01.tif
            field_02.tif
        repeat_02/
            field_01.tif
        repeat_03/
            field_01.tif
```

**Matching biological-repeat names mean pairing.** `ctrl/repeat_01` and `treated/repeat_01`
are recorded as the two conditions of one biological repeat, and later tools may normalise and
compare them together. Use the same name only when the folders really come from one matched
preparation, prepared and imaged together. You confirm the pairing, and whether each repeat was
prepared and imaged comparably, when you register the dataset.

### C. Unpaired biological repeats

The preparations of each condition are independent of each other (for example, control and
treated cultures started on different days). Give them different names:

<!-- organise: unpaired -->
```text
my_experiment/
    ctrl/
        2026-03-02/
            field_01.tif
        2026-03-09/
            field_01.tif
    treated/
        2026-03-04/
            field_01.tif
        2026-03-11/
            field_01.tif
```

Each folder is then its own biological repeat. Never rename unrelated preparations to the same
name to make them look paired: that records a design that did not happen. If two folders with
different names do come from one preparation (one condition was imaged a day later, say), they
can be paired explicitly when you describe the experiment, without renaming them: see
[explicit pairing](advanced/describe-your-experiment.md#explicit-pairing).

### D. Technical repeats

Several wells, dishes or coverslips of one preparation are technical repeats. Put them in a
third folder level inside their biological repeat:

<!-- organise: technical -->
```text
my_experiment/
    ctrl/
        repeat_01/
            well_A1/
                field_01.tif
                field_02.tif
            well_A2/
                field_01.tif
        repeat_02/
            well_A1/
                field_01.tif
    treated/
        repeat_01/
            well_B1/
                field_01.tif
            well_B2/
                field_01.tif
        repeat_02/
            well_B1/
                field_01.tif
```

Three wells seeded from one culture are one biological repeat measured three times, not three
biological repeats: they share the preparation, so they do not show how much independent
preparations vary. Do not put wells at the biological-repeat level unless each well really is an
independent preparation. The technical-repeat level is optional: a repeat whose images are all
from one well can keep them directly in its folder.

### E. Patient-derived material and tissue sections

The same three levels can represent material from donors or patients when this is the actual
design. A common case: tumour and adjacent normal tissue from each patient, two sections each,
several fields per section:

<!-- organise: tissue -->
```text
my_cohort/
    tumour/                     condition: the tissue compared
        patient_01/             biological repeat: one patient
            section_1/          technical repeat: one section
                field_01.tif
                field_02.tif
            section_2/
                field_01.tif
        patient_02/
            section_1/
                field_01.tif
    adjacent_normal/
        patient_01/
            section_1/
                field_01.tif
        patient_02/
            section_1/
                field_01.tif
```

Each patient is one biological repeat. The same patient folder name under both conditions
pairs the tumour and normal tissue of that patient. When the conditions come from different
people (patients and healthy donors, say), use different names, as in example C. Sections and
fields are measurements of one patient, not further patients.

The hierarchy has exactly these three levels. It has no further level for cohorts, hospitals,
visits or time points of a longitudinal study, and a deeper folder is refused. Record such
information in your own study records; do not hide it in a folder level that means something
else.

## Organise your masks

Masks are optional. If your analysis needs them (cells or nuclei to measure, a tissue region
to keep), store them in a **masks folder outside the experiment folder**, one subfolder per
mask type, each repeating the experiment's folders with one mask per image under the image's
name:

<!-- organise: masks -->
```text
my_experiment/
    ctrl/repeat_01/field_01.tif

my_masks/
    Cells/ctrl/repeat_01/field_01.tif
    Nuclei/ctrl/repeat_01/field_01.tif
    Tissue/ctrl/repeat_01/field_01.tif
```

- **Keep masks out of the experiment folder**, and keep the experiment and output folders out
  of the masks folder: everything in the experiment folder is read as images, and everything in
  the masks folder as masks.
- **Mask paths match image paths.** `my_masks/Cells/ctrl/repeat_01/field_01.tif` is the
  `Cells` mask of `my_experiment/ctrl/repeat_01/field_01.tif`. A mask has the width and height
  of its image; for a time-lapse, one mask plane per time point.
- **Each mask type has its own identity.** `Cells`, `Nuclei` and `Tissue` are different
  masks, declared separately; their names must differ by more than upper or lower case.
- **Binary masks and instance labels are different.** An instance-label mask gives every object
  its own whole number (background 0), so neighbouring cells stay separate. A binary mask only
  says inside or outside (a tissue region, a foreground). You state which one each mask type is
  when you register the dataset; it is never guessed from the file.
- **Other supported conventions.** Label images stored inside an OME-Zarr image are found
  automatically. Masks may instead carry their type as a file-name ending in the experiment's
  folders, as Cellpose saves them (`my_masks/ctrl/repeat_01/field_01_cp_masks.tif`); do not
  mix the two styles for one mask.

The declaration of masks, their conversion between binary and instance labels, H&E tissue
masks and Cellpose segmentation are on the [masks page](advanced/masks.md); every layout rule is
in the [user guide, masks folder](advanced/user_guide.md#masks-optional).

## Check your data organisation

Before you register the dataset, check that:

- [ ] Every condition folder is named after the condition it holds.
- [ ] Biological-repeat folders reflect the actual design: the same name under two conditions
      only for one matched preparation, different names for independent preparations.
- [ ] Wells, dishes, coverslips or sections of one preparation are technical repeats inside its
      biological-repeat folder, not separate biological repeats.
- [ ] No folder holds both images and subfolders (`tiff_outside_leaf`), and no folder is deeper
      than the technical repeat.
- [ ] The images are supported TIFF or OME-Zarr files of one pixel type, with 2-D planes:
      Z-stacks are projected first.
- [ ] Each mask path repeats the path of its image, in a masks folder outside the experiment.
- [ ] Names follow the folder rules: no leading or trailing spaces, no names that tables read
      as missing values (such as `NA`, `nan`, `none` or `null`), each name spelled with one upper/lower
      case everywhere, and no links to files outside the folder.

Every naming rule, refusal and edge case is in the
[user guide, Reference A](advanced/user_guide.md#reference-a-the-experiment-folder-and-the-masks-folder).
Nothing is renamed for you: when a rule is broken, the check names the folder and you rename it.

## Next step

**Next: [Register your dataset](usage.md).**
