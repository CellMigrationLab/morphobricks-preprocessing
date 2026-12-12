# Organise your data

A comparison between conditions is only as good as the record of how the images were obtained.
Before any analysis, MorphoBricks needs to know which condition each image belongs to, which
independent preparation it comes from, which well or dish it was imaged in, and which masks go
with it. You record this by arranging your images in folders. This page shows how, needs no
programming, and applies to every MorphoBricks tool that starts from a registered dataset.

When your folders are ready, continue with [Register your dataset](usage.md).

## What you need

| You have | Supported | Note |
|---|---|---|
| TIFF images | `.tif`, `.tiff`, OME-TIFF, ImageJ hyperstacks | |
| OME-Zarr images | OME-NGFF 0.4 and 0.5, one image per `.zarr` folder | Needs the `zarr` [installation extra](advanced/installation.md) |
| Fluorescence images | One or more separate channels | |
| Colour images | RGB, such as brightfield or H&E slides | |
| Time-lapses | Each time point is analysed as its own 2-D plane | |
| Z-stacks | Only as 2-D projections | Project them first ([projecting Z-stacks](advanced/calibration-and-conversion.md#projecting-z-stacks)) |
| Several positions, scenes or tiles in one file | Not yet | Export each position as its own file |
| Masks (optional) | Label images of cells, nuclei, tissue or other regions | See [Organise your masks](#organise-your-masks) |

Every image of one experiment has the same pixel type (integer or floating point).

A file format can store more than MorphoBricks analyses. Analysis is of **2-D planes**: a
time-lapse is split into one plane per time point, but a Z-stack, which has several depth
slices, is refused with `z_stack_not_supported` even in a supported format. The complete list
is in the [user guide, Reference C](advanced/user_guide.md#reference-c-supported-images).

## Understand the experiment hierarchy

| Term | Meaning | Example |
|---|---|---|
| **Experiment** | Everything analysed together: one folder. | `my_experiment/` |
| **Condition** | What you varied: the groups you compare. | `ctrl`, `treated` |
| **Biological repeat** | One independent biological preparation: the unit of replication. | a culture prepared on one day, one animal, one donor |
| **Technical repeat** | A repeated measurement of one preparation (optional). | a well, a dish, a coverslip, a tissue section |
| **Field of view** | One image file: one position imaged. | `field_01.tif` |
| **Acquisition** | The images of one technical repeat folder; they share one channel layout. | every image in `repeat_01/well_01/` |
| **Channel** | One stored intensity component of an image, identified by its stored order. | C0 = DNA stain, C1 = actin |
| **Mask** | A separate label image marking objects or regions of one image. | the cells, the nuclei, the tissue |

The folders under the experiment folder have up to three levels: the condition, the biological
repeat and, optionally, the technical repeat. The images are in the last folder of each branch.

![Schematic of the experiment hierarchy: my_experiment holds the conditions ctrl and treated; each holds biological repeats repeat_01 and repeat_02; repeat_01 has the same name under both conditions and is one paired preparation; repeat_01 holds the technical repeats well_01 and well_02; a well holds the fields of view field_01.tif and field_02.tif](images/hierarchy.svg)

*Schematic of the hierarchy. Conditions are what you compare; biological repeats are
independent preparations; technical repeats are wells or dishes of one preparation; each field
of view is one image file. The tree below shows the actual layout on disk. The schematic
expands only selected branches; [open it at full size](images/hierarchy.svg) for the labels.*

<!-- organise: hierarchy -->
```text
my_experiment/                  experiment
    ctrl/                       condition
        repeat_01/              biological repeat
            well_01/            technical repeat (optional)
                field_01.tif    field of view (one image)
                field_02.tif
            well_02/
                field_01.tif
        repeat_02/
            field_01.tif        technical repeat: single (no folder)
    treated/
        repeat_01/
            well_01/
                field_01.tif
        repeat_02/
            field_01.tif
```

**Folder names are your labels.** They are proposed as the identities every later tool uses;
you review them before anything is recorded.

**Optional levels and `single`.** A missing level has one member, recorded with the identity
`single`: above, `ctrl/repeat_02/field_01.tif` has the technical repeat `single`. No fourth
folder level exists: a folder below the technical repeat is refused (`folder_too_deep`), so
that no layer of images is lost silently.

**Observations are not repeats.** Fields of view, and the cells, nuclei or patches measured in
them later, are observations within a biological repeat. More fields or more cells do not add
biological repeats: comparisons between conditions rest on the number of independent
preparations.

## Choose the appropriate folder organisation

Choose the layout that matches how the experiment was actually done:

| Your experiment | Layout |
|---|---|
| Each preparation was split between the conditions (one culture into a control and a treated dish). | [B. Paired biological repeats](#b-paired-biological-repeats) |
| The conditions come from independent preparations (different days, animals or donors). | [C. Unpaired biological repeats](#c-unpaired-biological-repeats) |
| Several wells, dishes, coverslips or sections come from one preparation. | [D. Technical repeats](#d-technical-repeats), inside B or C |
| Samples from patients or donors, with several sections each. | [E. Patient-derived material and tissue sections](#e-patient-derived-material-and-tissue-sections) |
| Images with no conditions or preparations to compare. | [A. Simple collection of images](#a-simple-collection-of-images) |

### A. Simple collection of images

<details>
<summary>Images placed directly in the experiment folder form one group.</summary>

<!-- organise: simple -->
```text
my_experiment/
    field_01.tif
    field_02.tif
    field_03.tif
```

Every image has the condition, biological repeat and technical repeat `single`. This is fine
for looking at images, making masks or measuring objects, but it records no conditions and no
independent preparations, so it supports no statistical comparison between groups.

</details>

### B. Paired biological repeats

Each biological preparation was split between the conditions, and its folder has the same name
under every condition:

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

Matching biological-repeat names mean pairing: `ctrl/repeat_01` and `treated/repeat_01` are
recorded as the two conditions of one biological preparation, and later tools may normalise and
compare them together. Use the same name only when the folders really come from one matched
preparation.

Pairing and comparability are separate decisions. Pairing says which conditions share a
biological preparation. When you register the dataset, separately confirm that sample preparation
and imaging are sufficiently comparable for the intended quantitative analysis, accounting for
the experimental intervention. Paired samples are not automatically comparable, and unpaired
samples can be. See [Comparability](advanced/describe-your-experiment.md#comparability).

### C. Unpaired biological repeats

The preparations of each condition are independent of each other. Give them different names:

<!-- organise: unpaired -->
```text
my_experiment/
    ctrl/
        repeat_01/
            field_01.tif
        repeat_02/
            field_01.tif
    treated/
        repeat_03/
            field_01.tif
        repeat_04/
            field_01.tif
```

Each folder is then its own biological repeat. Never give unrelated preparations the same name
to make them look paired: that records a design that did not happen. If two differently named
folders do come from one preparation, pair them when you describe the experiment, without
renaming them ([explicit pairing](advanced/describe-your-experiment.md#explicit-pairing)).

### D. Technical repeats

Wells, dishes or coverslips of one preparation go in a third folder level inside their
biological repeat:

<!-- organise: technical -->
```text
my_experiment/
    ctrl/
        repeat_01/
            well_01/
                field_01.tif
                field_02.tif
            well_02/
                field_01.tif
        repeat_02/
            well_01/
                field_01.tif
    treated/
        repeat_01/
            well_01/
                field_01.tif
            well_02/
                field_01.tif
        repeat_02/
            well_01/
                field_01.tif
```

Three wells seeded from one culture are one biological repeat measured three times, not three
biological repeats: they share the preparation, so they do not show how much independent
preparations vary. Put wells at the biological-repeat level only if each well really is an
independent preparation.

### E. Patient-derived material and tissue sections

<details>
<summary>Donors, patients and tissue sections use the same three levels.</summary>

A common case: tumour and adjacent normal tissue from each patient, one or more sections each,
several fields per section.

<!-- organise: tissue -->
```text
my_experiment/
    tumour/                     condition: the tissue compared
        patient_01/             biological repeat: one patient
            section_01/         technical repeat: one section
                field_01.tif
                field_02.tif
            section_02/
                field_01.tif
        patient_02/
            section_01/
                field_01.tif
    normal/
        patient_01/
            section_01/
                field_01.tif
        patient_02/
            section_01/
                field_01.tif
```

Each patient is one biological repeat; the same patient folder under both conditions pairs that
patient's tumour and normal tissue. When the conditions come from different people (patients
and healthy donors), use different names, as in C. Sections and fields are measurements of one
patient, not further patients.

The hierarchy has no further level for cohorts, hospitals, visits or time points of a
longitudinal study, and a deeper folder is refused. Keep such information in your own study
records; do not hide it in a folder level that means something else.

</details>

## Organise your masks

Masks are optional. Store them in a **masks folder outside the experiment folder**, with one
subfolder per mask type, each repeating the experiment's folders, one mask per image under the
image's name:

<!-- organise: masks -->
```text
my_experiment/
    ctrl/
        repeat_01/
            field_01.tif

my_masks/
    Cells/
        ctrl/
            repeat_01/
                field_01.tif
    Nuclei/
        ctrl/
            repeat_01/
                field_01.tif
    Tissue/
        ctrl/
            repeat_01/
                field_01.tif
```

- **Keep masks out of the experiment folder**, and keep the experiment and output folders out of
  the masks folder: everything in the experiment folder is read as an image.
- **Mask paths match image paths.** `my_masks/Cells/ctrl/repeat_01/field_01.tif` is the `Cells`
  mask of `my_experiment/ctrl/repeat_01/field_01.tif`, with the width and height of its image.
- **A time-lapse needs one mask plane per time point.** A single 2-D mask is never applied to
  every time point of a time-lapse: it is refused (`mask_planes_mismatch`). Save the mask with
  the time points of its image.
- **Each mask type has its own identity.** `Cells`, `Nuclei` and `Tissue` are declared
  separately.
- **Binary masks and instance labels are different.** An instance-label mask gives every object
  its own number (background 0), so touching cells stay separate; a binary mask only says inside
  or outside. You state which one each mask type is when you register the dataset; it is never
  guessed.
- **Other conventions.** Label images inside an OME-Zarr image are found automatically. Masks
  may instead carry their type as a file-name ending, as Cellpose saves them
  (`field_01_cp_masks.tif`); do not mix the two styles for one mask.

Declaring, converting and making masks (H&E tissue masks, Cellpose) is on the
[masks page](advanced/masks.md).

## Check your data organisation

Before you register the dataset, check that:

- [ ] Every condition folder is named after the condition it holds.
- [ ] Biological-repeat names reflect the actual design: the same name under two conditions only
      for one matched preparation.
- [ ] Wells, dishes, coverslips or sections of one preparation are technical repeats inside its
      biological-repeat folder.
- [ ] No folder holds both images and subfolders (`tiff_outside_leaf`), and none is deeper than
      the technical repeat.
- [ ] The images are supported files of one pixel type, with 2-D planes.
- [ ] Each mask path repeats the path of its image, in a masks folder outside the experiment.
- [ ] Names have no leading or trailing spaces, are not read as missing values (`NA`, `nan`,
      `none`, `null`), use one upper/lower case everywhere, and no link leads outside the folder.

Nothing is renamed for you: when a rule is broken, the check names the folder. Every naming rule
and refusal is in the
[user guide, Reference A](advanced/user_guide.md#reference-a-the-experiment-folder-and-the-masks-folder).

## Next step

**Next: [Register your dataset](usage.md).**
