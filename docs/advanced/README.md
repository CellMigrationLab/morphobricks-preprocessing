# Advanced documentation

Start with the two shared pages, [Organise your data](../organise-your-data.md) and
[Register your dataset](../usage.md). Come here when one of them sends you to a special case,
or when you need the exact rules: every setting, command, output file and message code, and the
contract other MorphoBricks tools rely on.

## User documentation

| Page | Use it when you need to |
|---|---|
| [Common dataset problems and how to fix them](troubleshooting.md) | Find and fix problems with folders, registration, images, masks, quality checks or downstream handoff |
| [Describe your experiment](describe-your-experiment.md) | Give explicit identities, pair differently named repeats, state comparability per repeat, or describe different channel layouts |
| [Masks](masks.md) | Declare existing masks, convert masks, make H&E tissue masks or segment with Cellpose |
| [Calibration, axes and conversion](calibration-and-conversion.md) | State pixel sizes, correct axis roles, project Z-stacks or convert to OME-Zarr |
| [Settings](settings.md) | Find and change any preprocessing or Cellpose setting |
| [Outputs and quality control](outputs-and-quality-control.md) | Understand the output files, errors, warnings and checks not performed |
| [Preprocessing from Python](python.md) | Script the whole workflow, change a published description or reuse a dataset |
| [Command-line reference](user_guide.md#reference-e-the-command-line-in-detail) | Look up every command and option (each task page has its own CLI example) |
| [Installation in detail](installation.md) | Install extras, set up Colab or JupyterLab, or upgrade |
| [The histogram table in a later tool](histogram-table.md) | Understand how histograms are built and read them in another tool |
| [User guide](user_guide.md) | Look up the detailed notebook and technical reference manual: every notebook step and widget, every command option, output file and message code |
| [Contract](contract.md) | Check the formats and rules other MorphoBricks tools rely on |

## Developer documentation and records

These pages are for contributors; they are not needed to use preprocessing.

- [Development conventions](../developer/development.md): environment, layout, style, code
  standards, tests, benchmarks, Spec conformance tests, versioning.
- [Implementation plan](../developer/plan.md) and its decision ledger (§12);
  [roadmap](../developer/roadmap.md) of planned work.
- [Design v0.4](../developer/design-v0.4.md), imported unchanged from MorphoFeature; and the
  designs of [lazy windows](../developer/design/lazy-windows.md) and the
  [H&E tissue mask](../developer/design/he-tissue-mask.md), with its
  [evaluation on four images](../developer/design/he-tissue-mask-eval-pi.md).
- [Conformance run records](../developer/conformance.md) and
  [kernel benchmark baselines](../developer/benchmarks.md) (data in
  `docs/developer/benchmark_results/`).
- Release checks by hand: [Colab and JupyterLab](../developer/colab-release-check.md) and the
  [Cellpose stepper](../developer/testing/cellpose-stepper-human-test.md).
- Historical records, not current:
  [milestones v0.1 to v0.4](../developer/archive/plan-milestones-v0.1-v0.4.md) and the
  [status log v0.1 to v0.3](../developer/archive/agents-status-history-v0.1-v0.3.md).

## Status

Pre-alpha; the current release is v0.10.1 (what is planned next is in
[docs/developer/roadmap.md](../developer/roadmap.md)). Implemented and tested:

- Folder discovery and validation, TIFF and OME-Zarr header inspection without reading pixels
- Dataset consistency warnings, calibration (never guessed) and axis mapping, with named-axis
  OME-TIFF copies for images whose axes are wrong or unnamed (command `convert`)
- Reading images one 2D plane at a time within a memory limit
- The experiment design, the image type and intensity checks of the written table
- Optional masks: pairing, header checks, and a mask step that writes `mask_relationships.json`
- Running an experiment end to end, updating earlier output incrementally, resuming
  interrupted runs and publishing results in one crash-consistent step
- Reading a run from another tool: `RunInputs.open(output_folder)`
- The shared pieces of every brick's entry on a run folder (Spec ADR 0007): the `RUN_FOLDER_*`
  refusals `RunInputs.open` raises with their codes, the `ENTRY_*` refusals, the entry settings
  reader (one ADR 0011 settings file, the Spec's closed list of defaults), the run record
  `morphobricks_entry.json` with its reuse-or-refuse rule, and the notebook card "Run on a
  validated folder" ([contract §21](contract.md))
- The run-level fits every brick shares (Spec ADR 0012): the repeat groups
  (`RunInputs.repeat_groups`), the scaling fit (`fit_scaling`) and the border rule
  (`border_labels`) ([contract §22](contract.md))
- A Cellpose notebook ([notebooks/MorphoBricks_Cellpose.ipynb](../../notebooks/MorphoBricks_Cellpose.ipynb))
  that makes masks for a described run, channels chosen by channel ID (Cellpose 4.2.1.1; not a
  dependency of the package)
- A combined notebook ([notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb](../../notebooks/MorphoBricks_Preprocessing_Cellpose.ipynb)):
  the Preprocessing notebook's cells, then Cellpose segmentation of the run just made
  (Cellpose and PyTorch installed only when that cell is used and ticked) and the registration
  of the new masks (declaration confirmed by the user, rescan with the histograms reused, masks
  described), so a run is ready for MorphoFeature in one notebook
- A step-by-step notebook ([notebooks/MorphoBricks_Preprocessing.ipynb](../../notebooks/MorphoBricks_Preprocessing.ipynb))
  and a command line (`morphobricks-preprocessing check` / `run` / `masks` / `calibrate` /
  `describe` / `convert`)
- **Every run is described:** publish the experiment description using `describe --publish`
  or the notebook. Every preprocessing run requires a published description
  (`morphobricks.toml`); a run without one is refused with `A_DESCRIPTION_REQUIRED`.

