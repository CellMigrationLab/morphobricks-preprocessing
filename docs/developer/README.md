# Developer documentation

For people and coding agents who maintain preprocessing. Users start at
[Organise your data](../organise-your-data.md) and [Register your dataset](../usage.md); the
guarantees other bricks rely on are in the [technical contract](../advanced/contract.md).
Coding agents start at [`AGENTS.md`](../../AGENTS.md).

## Current

| Page | What it is for |
|---|---|
| [Development guide](development.md) | Setting up, code rules, tests, the ADR 0014 gates, notebook UI rules, tifffile and environment notes |
| [Architecture](architecture.md) | How the code is organised today: stages, modules, routes, outputs |
| [Release checklist](release-checklist.md) | Everything that must pass and be recorded before a tag |
| [Roadmap](roadmap.md) | Unfinished work, with its dependencies and open decisions |
| [Stable 2 checklist](stable-2-checklist.md) | What is left before Stable 2 (v0.12.0); the open issues; owner questions |

## Active designs

| Design | Status |
|---|---|
| [HTML report](design/html-report.md) | Implemented (#656); the accepted design and its decisions |
| [Lazy windows](design/lazy-windows.md) | Implemented access layer; a cached mask reader and image levels still open |
| [Light check](design/illumination-check.md) | Implemented: uneven light and fixed shadows, an observation of the report |
| [H&E tissue mask](design/he-tissue-mask.md) | Implemented as a provisional rule; validation requirements still open |

## Validation evidence

Records of runs that actually happened. They are evidence, not instructions, and are never
rewritten as though produced by the current code.

| Record | What it holds |
|---|---|
| [Conformance runs](conformance.md) | Spec conformance and release test records, with every skip |
| [Benchmarks](benchmarks.md) and [`benchmark_results/`](benchmark_results/) | Measured timings and memory, with their inputs and digests |
| [H&E tissue mask evaluation](design/he-tissue-mask-eval-pi.md) | The evaluation of the H&E rule on real slides |
| [Colab and JupyterLab release check](colab-release-check.md) | The click-by-click notebook check of the release checklist |
| [Cellpose widget test](testing/cellpose-stepper-human-test.md) | The click-by-click Cellpose check on a GPU runtime |

## History

Frozen pages, kept because code and other bricks cite them. They explain why things are as they
are; they do not describe the current behaviour.

| Page | What it is |
|---|---|
| [Implementation plan](plan.md) | The v0.1–v0.4 plan and its decision ledger (§12), cited by question number |
| [Design v0.4](design-v0.4.md) | The consolidated v0.4 design, cited across the bricks as "design v0.4 §N" |
| [Milestones v0.1–v0.4](archive/plan-milestones-v0.1-v0.4.md) | The early milestones |
| [Decisions log](archive/decisions-log-v0.10.md) | The decisions table `AGENTS.md` carried up to v0.10 |
| [Status history v0.1–v0.3](archive/agents-status-history-v0.1-v0.3.md) | Early release status |
| [Changelog](../../CHANGELOG.md) | Every release |
