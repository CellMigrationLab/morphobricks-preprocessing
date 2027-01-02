
# Organise your data

Arrange your images in folders so that MorphoBricks knows which condition and biological repeat each image belongs to. This organisation is shared by all MorphoBricks tools that use a registered dataset.

## What you need

- TIFF, OME-TIFF, ImageJ, Aperio SVS or OME-Zarr images ([OME-Zarr needs the `zarr` extra](advanced/installation.md)), fluorescence or RGB colour.
- CZI, ND2, LIF and other microscope files are not read. Export each field of view as one OME-TIFF first (in Fiji: **Plugins > Bio-Formats > Bio-Formats Exporter**), with all its channels, slices and time points and its pixel size.
- One field of view per image file.
- The same pixel type throughout the experiment.

Time-lapses are supported. For Z-stacks you choose between keeping the volumes and making 2-D projections, depending on the tool you will use next: see [Z-stacks: keep them or project them](advanced/calibration-and-conversion.md#z-stacks-keep-them-or-project-them).

See [supported images](advanced/user_guide.md#reference-c-supported-images) for detailed requirements.

## Understand the experiment hierarchy

![Experiment hierarchy: conditions, biological repeats, optional technical repeats and fields of view](images/hierarchy.svg)

- **Condition:** the experimental group, such as control or treated.
- **Biological repeat:** an independent preparation, animal or donor.
- **Technical repeat (optional):** a well, dish, coverslip or tissue section from the same biological preparation.
- **Field of view:** an individual image.

Fields of view, cells and patches are observations within a biological repeat, not independent biological repeats. To compare conditions, plan at least 3 biological repeats per condition.

Place images in the deepest folder of each branch. A folder must contain either images or subfolders, not both. A branch can end early, with the remaining levels recorded as `single`, but parent levels cannot be skipped.

<details>
<summary><strong>Complete example of the folder hierarchy</strong></summary>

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

</details>

### Two orders of the folders

Use the order your folders already have; nothing is moved or renamed.

- **Condition first** (the default): condition / biological repeat / technical repeat. All examples below use it.
- **Repeat first** (in the next release): biological repeat / condition / technical repeat, for example one folder per experiment day. Choose it when you register the dataset: **Order of the folders** in the notebook, or `--folder-order repeat_first` on the command line.

<details>
<summary><strong>Example with the repeat first</strong></summary>

<!-- organise: repeat_first -->
```text
my_experiment/
    repeat_01/                  biological repeat
        ctrl/                   condition
            field_01.tif
        treated/
            field_01.tif
    repeat_02/
        ctrl/
            field_01.tif
        treated/
            field_01.tif
```

Each repeat folder holds all its conditions, so its conditions are proposed as paired (example B below). You are asked to confirm this, as with the condition first. Masks follow the same order as the images.

</details>

If the folder names look like the other order, you are told before anything is measured, with both readings. The order is never changed for you.

## Choose the appropriate folder organisation

Use matching biological-repeat names across conditions only when the samples come from the same biological preparation. Use different names for independent preparations.

Expand the example that matches your experiment.

### A. Simple collection of images

<details>
<summary>Images without experimental groups or biological repeats</summary>

<!-- organise: simple -->
```text
my_experiment/
    field_01.tif
    field_02.tif
    field_03.tif
```

All images belong to one group (`single`). This layout is suitable for image analysis without comparisons between experimental groups.

</details>

### B. Paired biological repeats

<details>
<summary>Each biological preparation is shared across conditions</summary>

For example, one cell culture is split into control and treated samples.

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

</details>

### C. Unpaired biological repeats

<details>
<summary>Each condition contains independent biological preparations</summary>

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

</details>

### D. Technical repeats

<details>
<summary>Several wells, dishes or coverslips from one biological preparation</summary>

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

</details>

### E. Patient-derived material and tissue sections

<details>
<summary>Several tissue sections and images per patient</summary>

In this example, tumour and normal tissue are collected from the same patients.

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

</details>

For experiments that do not fit these examples, see [Describe your experiment](advanced/describe-your-experiment.md).

## Organise your masks

Skip this section if you do not have masks.

Store masks in a separate folder outside the experiment folder. Create one subfolder per mask type, reproducing the image folder structure and filenames. Each mask must match its corresponding image dimensions.

<details>
<summary><strong>Example: cell, nucleus and tissue masks</strong></summary>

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

</details>

For other mask formats, mask generation and validation, see [Masks](advanced/masks.md).

## Check your data organisation

Preprocessing checks your folder organisation during registration.

If your dataset does not fit the standard structure, see [Common dataset problems and how to fix them](advanced/troubleshooting.md#folders-and-file-names).

## Next step

**[Register your dataset](usage.md).**
