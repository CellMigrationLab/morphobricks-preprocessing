# AGENTS.md — MorphoBricks preprocessing

To **use** the program for an analysis, read [docs/usage.md](docs/usage.md); this file is for changing the code. When you register a dataset for someone, ask that person for the design, the channels, comparability and the control: file names and the look of the images do not establish them.

The entry point for coding agents (and people) changing
[CellMigrationLab/morphobricks-preprocessing](https://github.com/CellMigrationLab/morphobricks-preprocessing).
It says what the package is, which document is authoritative for what, and the rules that
must never be broken. Read the page relevant to your task; you do not need the whole history.

## 1. What the package does and does not do

Preprocessing turns an organised experiment folder of microscopy images (TIFF, OME-TIFF,
ImageJ hyperstacks, supported OME-Zarr) into a **registered MorphoBricks dataset**: an output
folder, outside the experiment, holding the published experiment description
(`morphobricks.toml`), one exact intensity histogram per channel of every XYC plane
(`plane_histograms.parquet`), image QC metrics, mask records, the run manifest and a
self-contained `report.html`. Later bricks open it with `RunInputs.open` and never reread the
raw folder to learn its design.

It **never** modifies source images, writes inside the experiment folder (except the masks it
copies into an image bank that it wrote itself), applies an
intensity normalization, extracts patches or features, or guesses a scientific fact (axes,
channels, repeats, pairing, calibration). The histogram maths, the table format, pooling and
normalization parameters belong to the required dependency `morphobricks-normalization`.
Spatial corrections (flat-field, BaSiC, CLAHE) are out of scope.

## 2. Authoritative documents

| Topic | Authoritative source |
|---|---|
| Organising data; registering a dataset | [`docs/organise-your-data.md`](docs/organise-your-data.md), [`docs/usage.md`](docs/usage.md) |
| Task guides (experiment, calibration, masks, settings, outputs, CLI, Python) | [`docs/advanced/`](docs/advanced/README.md) |
| Rules other bricks rely on (folders, axes, tables, manifest, validation codes) | [`docs/advanced/contract.md`](docs/advanced/contract.md) and the normalization contract |
| Shared MorphoBricks rules (ADRs, code rules, documentation standard) | [MorphoBricks-Spec](https://github.com/CellMigrationLab/MorphoBricks-Spec) |
| Current architecture and module responsibilities | [`docs/developer/architecture.md`](docs/developer/architecture.md) |
| Conventions, tests, gates, notebook UI rules, tifffile notes | [`docs/developer/development.md`](docs/developer/development.md) |
| Releasing | [`docs/developer/release-checklist.md`](docs/developer/release-checklist.md) |
| Owner's decisions, by number | [`docs/developer/plan.md`](docs/developer/plan.md) |
| Unfinished work | [`docs/developer/roadmap.md`](docs/developer/roadmap.md) and GitHub issues |
| Active designs | [`docs/developer/design/`](docs/developer/README.md#active-designs) |
| Validation evidence | [`conformance.md`](docs/developer/conformance.md), [`benchmarks.md`](docs/developer/benchmarks.md) |
| History | [`docs/developer/README.md`](docs/developer/README.md#history), the changelog and Git |

A historical page is evidence of why something was decided, not a statement of current
behaviour. When a historical page and the contract or the code disagree, the contract and the
code describe the present; report the discrepancy instead of choosing silently.

## 3. Architectural rules

- **One core, one orchestration, thin routes** (Spec ADR 0014). The Python workflow, the
  command line (`cli*.py`) and the notebook (`notebook*.py`) call the same orchestration
  functions; routes hold no processing logic. The vendored gates in `tools/gates/` enforce it
  and the route-equivalence tests compare the outputs of the three routes.
- **Layers:** every module is declared `pure`, `io`, `ui` or `orchestration` in
  `pyproject.toml`. Pure modules do no I/O and no UI; UI modules do not compute.
- **Ownership:** shared logic lives in its owning repository (normalization for histogram
  maths and intensity checks; CellPatcher, MorphoRelate and others for their own). Never copy
  it here; `RESERVED_NAMES` in the code rules fails a copy.
- **Outputs are published as one generation:** staged, then committed by the manifest, with
  readers going through the manifest. Mask lineage uses a reader-consistent publication with
  rollback; it is not atomic. One writer per output folder (the lock).
- **Determinism:** sorted inputs, relative `/` paths, full-precision floats, UTF-8 with LF.
  `written_at` is the only field of a run's outputs excluded from byte identity: the same
  inputs give the same bytes whatever the number of workers or the route.
- **Optional backends stay optional** (`zarr`, `he-mask`, Cellpose, the notebook extras), and
  importing the package reads no image and starts nothing.

## 4. Scientific rules that must never be broken

- Nothing is guessed: axes, channels, image type, repeats, pairing, comparability and
  calibration are declared or confirmed by the user. A suggestion is never applied for them.
- Proposed identities are not confirmed identities; matching repeat names imply pairing only
  when they reflect the real design.
- No silent zero-fill, imputation, clamping or undefined-to-zero conversion: a missing value
  is missing (null, with its reason), and a coordinate outside an image is refused.
- No implicit fallback or substitution (CPU/GPU, model, format, normalization); an
  unsupported route is refused with a code that says what to do.
- No reuse of a recorded result when its source or identity is uncertain; changed inputs need
  renewed description, preprocessing or validation, as the contract says.
- Quality warnings never correct measurements, and H&E tissue masks are provisional.
- No performance claim without a benchmark on scientifically identical outputs
  ([`development.md`](docs/developer/development.md#benchmarks)).

## 5. How to implement a change

1. Read the code and tests you will touch, the relevant contract section and, for a shared
   rule, the Spec ADR. Check the open issues before creating one.
2. Ask the owner before deciding anything that is theirs: product behaviour, user experience,
   file formats, scientific rules, public interfaces, dependencies, defaults.
3. Make one bounded change. A bug fix comes with a regression test that fails without it.
4. Update the documentation the change affects: the contract for a guarantee, the task page
   and its tested example for a user-visible change. For the changelog, a PR adds
   `changelog.d/<branch-or-PR>.<added|changed|fixed|removed>.md`, never edits CHANGELOG.md
   (`tools/changelog.py assemble VERSION DATE` merges them at a release; `changelog.d/README.md`).
5. Run the checks below. Report exactly what passed, what was skipped and what was not run.
6. Commit and open a pull request only when the owner asks; never merge without passing CI.

## 6. Commands and gates

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev,notebook,zarr]"
python tools/check.py              # Ruff, formatting, tests and code rules (the pull-request gate)
python tools/check.py --rules      # the code rules and gates only
python tools/check.py --release    # a release run (also the release-only notebook pin test)
python -I tools/gates/documentation.py --audit
```

- The ADR 0014 gates run on **Python 3.11** (their G5 sizes depend on the version).
- **Never edit `tools/gates/` or other vendored files**; re-pin them with the Spec's tools.
- The baselines (`tools/code_rules_baseline.json`, `tools/gates_baseline.json`) only shrink:
  `python tools/check.py --update-baseline` and `tools/gates/gates.py --lower-baseline` lower
  entries. Raising one, or loosening the gates register, needs an `Owner-decision:` trailer.
- Limits: 600 lines per file, 60 executable lines per function.
- Details: [`development.md`](docs/developer/development.md).

## 7. Notebook and documentation requirements

- The notebooks are the biologists' route. Their file rules (three hidden, titled code cells,
  the Colab guard, the pinned install), page layout and interaction rules are in
  [`development.md`](docs/developer/development.md#notebook-ui-guidelines). Widgets are tested
  headless and the notebook files in a real kernel; no test may change the environment
  running it.
- `RELEASE_REF` moves only in the release pull request
  ([release checklist](docs/developer/release-checklist.md#ci-and-notebook-pins)).
- `notebook_ui.PreprocessingNotebook` and `notebook_style` are an embedding API used by other
  bricks; changing them needs a coordinated change.
- Documentation follows Spec ADR 0016: the two shared pages keep their D2 headings and the
  protected anchor `docs/usage.md#prepare-your-images-with-preprocessing`; Python and
  command-line examples are separate collapsed sections, Python first, and every one is
  tested through its `<!-- example: NAME -->` marker. Paths other repositories link to are
  listed in `tests/test_doc_links.py` and must keep resolving.
- User-facing text is plain British English, with a suggested action and the affected paths;
  text the command line prints is ASCII-safe.

### The words of the report page: the text bank

- Every sentence of `report.html` is in `src/morphobricks_preprocessing/report_text/*.toml`, one
  file per part of the page; the first line of a file says which part. To change a sentence, change
  it there. Python only chooses the text and gives its values: `say = texts("masks")`, then
  `say("missing_title", n=3)`; `_report_text.py` says how places are written (`{n:image/images}`,
  `{OTHER_TEXT}`).
- A text that two parts need, and every section title that another text names, is in
  `common.toml`; every part finds it there. A test refuses the same words in two files.
- To find a sentence, search the TOML files for a few of its words, then `src/` for its key.
- Read the words in context in `report_text/examples/*.md`, six whole pages as text;
  `other_texts.md` there holds the texts that no page shows, filled, by part. Never edit them:
  `python tools/report_examples.py` writes them again after a change (`--html DIR` writes the pages,
  to look at).
- Two tests keep the words in the bank. `python tools/text_outside_bank.py` lists the sentences
  still in Python and lets none be added; the tool is shared, vendored from the Spec, and its table in
  `pyproject.toml` says what it reads. `tests/test_report_examples.py` refuses any words of an
  example page that a module writes itself; only why a file cannot be read is still an error's text.
- Style: say what is shown, how to read it and what it assumes; do not interpret one experiment,
  and warn instead of deciding for the user. Every section is a question, a short answer, the
  figure or table, then the fold "How to read this, and what it assumes" (`Section`, `Overview`).
  Under each figure one panel "Legend" (`legend_html`): how to read it, what it assumes, and the text
  for a figure legend, which starts with its title between `**`, says what one point is, n, and what
  is drawn, no more (`report_page_legends` for the plots, `report_page_gallery` for the pictures).
  Write the names of the masks, or "object", not "cell".
  The titles of the action cards are also in `report_findings.json`, which other bricks read.
- What the page shares with the command line, the notebook and the run's report has one source, the
  bank: `warnings.toml` (each warning by its code, `told(code, paths, n=3)` in `validation.py`),
  `identity.toml` and `intensity.toml` (the channel and intensity checks), `mask_text.toml`. A
  warning says what was found and what the user can do; it never decides for the user.
- Not in the bank: errors, the warnings that the normalization brick words, and what only the
  command line and the notebook print.

## 8. When an owner decision is needed

Stop and ask before:

- changing a scientific rule, threshold, default, unit or refusal;
- changing a public API, an output file or its schema, or the contract;
- adding or changing a dependency or a pin (the normalization pin, the Spec pins, `RELEASE_REF`
  outside a release);
- raising a baseline or loosening a gate;
- modifying another MorphoBricks repository;
- reusing data when its provenance is uncertain, or any choice between two scientifically
  different behaviours.

Present 2–4 options with a recommended one first, and record the decision where it applies.
