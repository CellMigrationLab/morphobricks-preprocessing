# Advanced documentation

Start with the two shared pages, [Organise your data](../organise-your-data.md) and
[Register your dataset](../usage.md). Come here when one of them sends you to a special case, or
when you need the exact rules.

## Prepare and describe your experiment

| Page | Use it when you need to |
|---|---|
| [Describe your experiment](describe-your-experiment.md) | Give explicit identities, pair differently named repeats, state comparability per repeat, or describe different channel layouts |
| [Calibration, axes and conversion](calibration-and-conversion.md) | State pixel sizes, correct axis roles, keep or project Z-stacks, or convert to OME-Zarr |
| [Masks](masks.md) | Declare existing masks, convert masks, make H&E tissue masks or segment with Cellpose |
| [Example data](example-data.md) | Try the tools on 12 small public images with cell and nucleus masks |

## Configure and run

| Page | Use it when you need to |
|---|---|
| [Installation in detail](installation.md) | Install extras, set up Colab or JupyterLab, or upgrade |
| [Settings](settings.md) | Find and change any preprocessing or Cellpose setting |
| [Rules and message codes](user_guide.md) | See where the routes differ, what the notebook records, and the rules for Cellpose |
| [Python workflows](python.md) | Script the workflow, change a published description or reuse a dataset |
| [Command-line reference](cli.md) | Look up every command and option |

## Understand and use the results

| Page | Use it when you need to |
|---|---|
| [Outputs and quality control](outputs-and-quality-control.md) | Read the report page, the output files, errors, warnings and checks not performed |
| [Using the histogram table](histogram-table.md) | Read the histograms in another tool |

## Solve problems

| Page | Use it when you need to |
|---|---|
| [Common dataset problems and how to fix them](troubleshooting.md) | Find and fix problems with folders, registration, images, masks, quality checks or handoff |
| [Technical reference and message codes](user_guide.md#reference-g-every-message-code) | Look up a message code, the [folder rules](user_guide.md#reference-a-the-experiment-folder-and-the-masks-folder) or the [supported images](user_guide.md#reference-c-supported-images) |

## For developers

The [technical contract](contract.md) states the formats and rules other MorphoBricks tools rely
on. Everything about developing preprocessing itself is in the
[developer documentation](../developer/README.md).
