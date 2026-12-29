# Developer documentation

For people and coding agents who change preprocessing. Agents start at
[`AGENTS.md`](../../AGENTS.md). What other bricks rely on is in the
[contract](../advanced/contract.md).

## Current

| Page | What it is for |
|---|---|
| [Development guide](development.md) | Code rules, tests, gates, benchmarks, notebook rules, tifffile notes |
| [Architecture](architecture.md) | Stages, modules, routes and outputs of today |
| [Decision ledger](plan.md) | The owner's decisions by question number, cited in code as "plan §12 question N" |
| [Roadmap](roadmap.md) | What is not done |
| [Release checklist](release-checklist.md) | Everything that must pass before a tag. It uses the [notebook check](colab-release-check.md) and the [Cellpose widget check](testing/cellpose-stepper-human-test.md) |
| [Public Z-stacks](testing/public-volumes.md) | Test data that is downloaded, and how to run its tests |

## Active designs

| Design | What it explains |
|---|---|
| [HTML report](design/html-report.md) | The report page and its decisions |
| [Lazy windows](design/lazy-windows.md) | Reading parts of a large image: memory limits and threads |
| [Light check](design/illumination-check.md) | Uneven light and fixed shadows |
| [H&E tissue mask](design/he-tissue-mask.md) | Why the provisional rule is as it is, and what is left to check |

## Evidence

Records of real runs. They are never rewritten as though today's code had made them.

| Record | What it holds |
|---|---|
| [Conformance runs](conformance.md) | The newest release record, and the test that shows each Spec scenario |
| [Benchmarks](benchmarks.md) and [`benchmark_results/`](benchmark_results/) | Timings and memory, with their inputs and digests |
| [Binning study](../../experiments/binning_study/README.md) | The simulations behind the histogram design |

## History

[archive/design-v0.4.md](archive/design-v0.4.md) is the one page kept, because code cites it as
"design v0.4 §N". Everything else is in the [changelog](../../CHANGELOG.md) and Git: the pages as they
were for v0.12.0 are at the tag `v0.12.0`.
