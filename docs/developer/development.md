# Development guide

How to set up, change, test and release this package. Shared MorphoBricks standards (code
rules, ADRs, documentation standard) are owned by
[MorphoBricks-Spec](https://github.com/CellMigrationLab/MorphoBricks-Spec) and enforced by the
vendored gates; this page adds what is specific to preprocessing. The current structure of the
code is in [architecture.md](architecture.md); release steps are in
[release-checklist.md](release-checklist.md).

## Environment

- Python 3.11 or newer.
- Core dependencies: `numpy`, `tifffile` and `morphobricks-normalization` (installed from
  its GitHub release tag; it holds the histogram, CSV, pooling and normalization code).
  Notebook dependencies (`ipywidgets`,
  `matplotlib`) are in the `notebook` extra, `zarr` (2.18 or 3.x, for OME-Zarr copies) in
  the `zarr` extra, and development tools in the `dev` extra.
- Set up a clone with `python -m venv .venv` and `pip install -e ".[dev]"`.

From a clone, the checks to run before a pull request:

```bash
ruff check .
ruff format .
pytest
```

## Layout

```
src/morphobricks_preprocessing/   importable package, one module per job
tests/                            pytest suite with simulated data
docs/usage.md                     the entry guide (docs/advanced/: user guide, Python, contract)
docs/developer/                   architecture, designs, these conventions, release checklist
experiments/                      studies behind design decisions (not part of the package)
notebooks/                        biologist-facing notebooks, calling the API only
```

The notebook and the CLI contain no processing logic; they call the same public
functions the tests use.
The notebook's Step 0 contains a standalone bootstrap using only the standard library,
so it can locate a checkout or install missing requirements before importing the package.
Its environment alternatives are tested without installing packages during the test suite.
Colab-only setup sits inside `if "google.colab" in sys.modules:` and the GitHub installation
is pinned to the release in `RELEASE_REF`;
`tests/test_notebook_file.py` checks these rules and runs the notebook in a real kernel.

## Style

- PEP 8 naming; lines up to 100 characters.
- `ruff format` formats the code and `ruff check` lints it; both run in CI.
- Type hints on all functions (see the code standards below).
- NumPy-style docstrings on public modules, classes and functions.
- Comments explain *why*, not *what*.

## Code standards (MorphoBricks spec §9)

`python tools/check.py` runs everything a pull request must pass: `ruff check`,
`ruff format --check`, pytest and the code rules. CI runs the code rules with
`python tools/check.py --rules`. `python tools/check.py --release` is a release run
(`MORPHOBRICKS_RELEASE_RUN=1`): it also runs the release-only test that the Cellpose
notebook's `RELEASE_REF` holds the code it runs, which skips otherwise.

A pull request runs the minimal CI gates (`lint`, `wheel-identity`, one test job); the full
matrix runs only in a release run. The CI rules and the notebook pins are part of the
[release checklist](release-checklist.md#ci-and-notebook-pins).

- **Size:** files at most 600 lines; functions at most 60 executable lines, complexity 15
  (`C901`), 8 parameters (`PLR0913`) and 50 statements (`PLR0915`).
- **Annotations** on every function in `src` and `tools`, private and nested ones included
  (`ANN`), with `from __future__ import annotations` in every module (`I002`). Tests are
  exempt, as they are from the docstring rules.
- **Docstrings:** NumPy style for public names (`D`); at least an imperative line for
  private functions over 10 lines.
- **Layers:** every module of the package is declared `pure`, `io`, `ui` or
  `orchestration` in `pyproject.toml` (`[tool.morphobricks.code-rules.layers]`). Pure
  modules do no I/O and no UI; UI modules do not compute.
- **Ownership:** shared logic lives in its owner repository; `RESERVED_NAMES` in
  `tools/gates/code_rules.py` fails a copy anywhere else. Write files with
  `_io.write_text_atomic` and word messages with `validation.plural` and
  `validation.agree`, never a local copy.
- **Enforcement:** `tools/gates/code_rules.py` is the shared file, owned by MorphoBricks-Spec
  and vendored with the ADR 0014 gates (pinned in `tools/gates.PIN`; `tests/test_gates_pin.py`
  fails any changed byte). The violations that existed
  when the rules came in are listed in `tools/code_rules_baseline.json`, with the number of
  `# noqa` comments of the rules above. The baseline may only shrink: a new or grown
  violation fails, and so does an entry the code no longer needs, until
  `python tools/check.py --update-baseline` lowers it (it never adds an entry). A `# noqa`
  must name its rules (`PGH004`), and line and file-level ones are counted, tests included.
- **Embedding API:** `notebook_ui.PreprocessingNotebook` and `notebook_style` are a declared,
  tested embedding API (MorphoRelate builds its notebook from them).
  `tests/test_embedding_api.py` pins their public names and parameters; changing them needs
  a coordinated change in the bricks that embed them.

## Design rules

- Small dataclasses for settings and results; no global state.
- Functions take explicit inputs and return results.
- Expected problems become validation issues with a severity, a plain-language
  message, the affected paths and a suggested action; they are never raw exceptions
  shown to users. Custom exception classes are for genuine failures.
- Technical details go through the `logging` module to the diagnostic log.
- Source images are never modified. Nothing is written inside the experiment folder.

## Determinism and files

- Folders and files are processed in sorted order; the same inputs always produce the
  same output.
- Paths written to outputs are relative and use `/`.
- Floats are written at full precision (`repr`); files are UTF-8.
- Outputs are written to a temporary file and replace the previous version only after a
  complete successful write.
- Experiment runs publish their outputs as one generation (contract §9.4, PP-12): the
  whole generation is written into `.publish`, then the manifest's `os.replace` commits
  it, then the other files are moved in. Whatever takes the output folder's lock first
  finishes or discards an interrupted publication (`run.generation.finish_publication`);
  readers go through the manifest (`published_path`, `read_stable`). Each image's rows are
  staged in `.staging` as soon as it is read, so an interrupted run resumes. Run only one
  writer per output folder (the lock).

## Working rules

- **Ask before deciding.** A choice that is genuinely the owner's (product behaviour, user
  experience, file formats, scientific rules) is asked before coding, with 2–4 options and a
  recommended one first. Record the decision where it applies: the contract, the user
  documentation, or the roadmap.
- **One change per pull request,** against `main`. The description gives a summary, the
  decisions, notes for review (limitations, what was not verified) and the exact test counts.
- **Be honest in reports.** Say what was verified and what was not (for example: "widgets
  tested headless; not looked at in a real JupyterLab"). A skipped test is not a passed test.
- **Scope discipline.** Do the task asked; list unrelated problems as follow-ups.
- **Keep generated or local files out of commits:** test images, outputs
  (`*_MorphoBricks_Preprocessing/`), editor and agent configuration.
- **Changing a public interface** (a name in `__init__.py`, an output file, the contract)
  needs the owner's decision, an update of `docs/advanced/contract.md` and the user pages, and,
  for the embedding API, the bricks that embed it.
- **Documentation:** every Python or command-line block on the task pages is a tested example
  with an `<!-- example: NAME -->` marker (`tests/test_python_docs.py`); links are checked by
  `tests/test_doc_links.py`, including the paths other repositories link to (`INCOMING`); the
  ADR 0016 documentation gate runs with `python -I tools/gates/documentation.py --audit`.

## Programming style (in addition to the code rules)

- Docstrings: an imperative first line for functions and methods (D401: "Return…",
  "Build…"); properties may say "True if…". Module docstrings explain the module's job and
  point to the contract section.
- Bind loop variables in lambdas (B023: `lambda f, i=index: …`).
- Mappings exposed from results are read-only (`MappingProxyType`).
- Files are UTF-8 with LF line endings (`newline="\n"`), written atomically.
- **Messages are for biologists:** short sentences, plain words, a suggested action, the
  affected paths. Use `validation.plural()` for counts. User-facing text uses British spelling
  ("analysed", "colour"); identifiers keep existing names (`normalization`).
- **Console output must be ASCII-safe:** Windows consoles (cp1252) turn "→" into "?", so
  texts the CLI prints use "->"; `cli.py` also sets `errors="replace"`.
- **No new core dependencies** without the owner. tkinter (folder dialogs) is optional and
  imported lazily with a fallback.
- **Public API** is re-exported in `__init__.py`; `__all__` is sorted: constants, then
  classes, then functions. Code from the normalization brick is imported as
  `from morphobricks_normalization.<module> import ...`.

## Tests

- `pytest`; simulated images are generated inside the tests. A bug fix comes with a test that
  fails without it.
- **Simulated data only**, generated in `tmp_path`: `tests/tiff_tree.py` (`write_data`,
  `write_tiff`, `make_tree`, `write_file`) and `tests/simulation.py`. Do not rely on
  example files.
- **Every acceptance check has a test.** A bug fix comes with a test that fails
  without it.
- **Proving "no pixels are read":** monkeypatch `asarray` on `TiffFile`, `TiffPage`,
  `TiffFrame` and `TiffPageSeries` to raise.
- **OME-Zarr test data:** `tests/zarr_tree.py` (`write_ngff`, `write_bioformats2raw`,
  `write_plate`) writes stores with zarr directly; 0.5 tests
  skip with zarr 2.18.
- **Proving "one page at a time":** spy on `planes._read_page`. To prove "only changed
  files are read", spy on `run.rows.iter_xyc_planes` (patch the submodule that uses a
  name: `run.pipeline.file_sha256`, `run.publish` for `os`/`shutil`). For planes in blocks,
  spy on
  `tiff_pieces._read_segment` and make `asarray` of every tifffile class fail.
- **Planes in blocks with small test images:** the memory limit
  `plane_layout(path, mapping, memory_limit=1).block_memory_estimate` gives the smallest
  blocks a file can be read in. Consume each lazy plane (and each `XycPlane`'s channels)
  before the next one (the file closes when `iter_planes`/`iter_xyc_planes` ends). The histogram tests, with an independent copy of the
  original whole-plane formulas (`reference_histogram`), are in the normalization brick.
- **Speed:** rerun tests use 8-bit images (256 bins). Wide 65,536-bin CSVs make every run
  about 1 s.
- **Platform-specific tests** (case-sensitive file system, POSIX permissions) skip with a
  reason on Windows.
- **Notebook widgets are tested headless:** build the pages, drive them with
  `button.click()` and `.value = …`, and assert on `.value` of HTML widgets. Tests skip
  if ipywidgets/matplotlib are missing; CI installs `.[dev,notebook,zarr]`. OME-Zarr
  tests skip without zarr; the release CI's Python 3.11 jobs pin zarr 2.18 and 3.13 jobs
  get zarr 3.
- **The notebook file is tested too:**
  - valid nbformat 4, with no outputs;
  - code cells hidden as Colab forms (`"cellView": "form"`) and titled `# @title <N>. …` (1. Install, 2. Mount Google Drive, 3. Run preprocessing);
  - Colab-only code and `/content` paths only inside the Colab guard; no magics;
  - the GitHub install pinned to `RELEASE_TAG`, equal to `current_version` and the
    version index;
  - exactly three code cells, in order: 1 installs and reports versions, 2 mounts Google Drive
    on Colab (a one-line note elsewhere), 3 displays only widgets built by `notebook_ui` and,
    run before cell 1, names cell 1 (`tests/test_notebook_setup.py`); every stop of a cell is
    one line without a traceback (the cell's `CellStop`, tested in a real kernel);
  - the buttons it names exist;
  - its cells execute, by `exec` and in a real kernel (`nbclient`, `tests/test_notebook_file.py`;
    cell 1's alternatives and the cells out of order in `tests/test_notebook_setup.py`).
- **No test changes the environment running it (#614).** Cell 1 pip-installs the release when
  it does not find the code it pins, which once replaced the package under test mid-suite. In a
  kernel, cell 1 runs through `test_notebook_file.for_this_checkout` (this checkout's version
  and, unless a test checks the refusal, the override), so it loads this checkout and never
  installs; `_execute` runs `no_pip.KERNEL_GUARD` first, and the session (`conftest.py`) refuses
  pip install/uninstall in pytest's process and fails when the installed distributions changed.
  One kernel test runs cell 1 as shipped with the checkout ahead of its pin
  (`test_no_pip.py`): `no_pip.kernel_stub` records each pip install and runs nothing in its
  place, so the install path runs to its end, and `pip freeze` is compared before and after.
  In-process tests of cell 1 replace `subprocess.run` with a ledger (`installed_record`).


## Benchmarks

`tools/benchmark_run_workers.py` times whole runs with 1, 2, 4 and `auto` workers; its
docstring is the protocol. A performance claim needs an acceptance run (at least 10 rounds; the
default is the smallest multiple of the configurations from 10, 12 for `1 2 4 auto`, so every
counterbalancing block is complete; `--quick` is a smoke test, never a result), the counterbalanced seeded order (the default,
recorded with its seed), the speed-up paired by round with its spread, the peak RSS
distribution, CPUs pinned with `--cpus` (`taskset`) where available, the load average
recorded in the report quoted with the numbers, and identical output digests in every run
(the tool exits 1 otherwise). `--phases` times the calling thread's steps of a run.
`tools/benchmark_image_qc.py` times the histogram step with and without the image QC metrics
(contract §19) against a checkout without them (`--baseline-src`), whole and in blocks, and
exits 1 unless every run writes the same `plane_histograms.csv`.

`tools/benchmark_kernels.py` times the kernels under a run one call at a time (#106): the
plane histogram per pixel type (whole plane and over a region), plane and window reads from
TIFF (tiled or stripped, zlib or uncompressed) and OME-Zarr, the mask step's kernels
(`check_labels`, `piece_counts` of the cells and of three pixel-scale masks, `pair_counts`,
one position's scan) and the channel-identity
check. `tools/benchmark_description_read.py` times the strict description reader by number of
repeats, phase by phase, with a `cProfile` of its top functions (#505). Both use
`tools/benchmark_harness.py`: fixed seeded inputs (`tools/benchmark_inputs.py`), the median of
N timed calls, the peak of the traced memory, and a SHA-256 of each output, so an optimisation
of one kernel is comparable only with the digest of the baseline. `--quick` is their smoke mode
(`tests/test_benchmark_kernels.py` runs it), never a result. Baselines recorded on one machine
are in [benchmarks.md](benchmarks.md); they are not claims.

## Spec conformance tests

The experiment-description reader is tested against the fixtures of
[MorphoBricks-Spec](https://github.com/CellMigrationLab/MorphoBricks-Spec)
(conformance plan, sections 1 and 2). They are vendored in `tests/spec_fixtures/` at the full
commit SHA in its `PIN.toml`, never a branch.

- **Pin integrity:** `tests/test_spec_pin.py` fails when one byte of the vendored `fixtures/`
  differs, or a file is added or missing (git tree hash against the pin), so a local edit
  of a fixture cannot make a reader pass. Never edit the vendored files; updating the pin
  is a reviewed change (`tests/spec_fixtures/README.md`).
- **Skip is failure:** every test module named `tests/test_spec_*.py` is held by
  `tests/spec_gate.py`: a skipped or xfailed test there fails the run, and so does a module
  skipped while it is collected (module-level `skip` or `importorskip`). A run over the whole
  tests folder also fails when no test was collected from a module of `EXPECTED_MODULES` in
  that file (a deleted or emptied Spec module); a new Spec module is added to that list.
- **No second copy of the rules:** `tests/test_spec_no_fallback.py` scans the reader's
  modules (`description*.py`) for a second table of codes or names and for lenient, older or
  default-version paths.

The result of the last recorded whole-suite run, with its skips, is in
[conformance.md](conformance.md).

## Versioning

- Semantic versioning for the package.
- `schema_version` in the CSV changes whenever the contract in `docs/advanced/contract.md`
  changes in a way readers must know about.

## ADR 0014 gates (one core, one orchestration, thin routes)

MorphoBricks-Spec ADR 0014 (accepted 5 December 2026) is effective for new code. Its gates are
the Spec's shared tool (S9), vendored into `tools/gates/` and pinned in `tools/gates.PIN`:
**never edit `tools/gates/`**; fix the Spec, then re-pin with the Spec's
`python tools/vendor_gates.py --into <this checkout> --commit <sha>` (`tests/test_gates_pin.py`
fails any changed byte). They run in `python tools/check.py` (and `--rules`) and in CI, where
they are also compared with the pull request's base branch:

```bash
python tools/gates/gates.py                                   # G3-G10 against the baseline
python tools/gates/gates.py --check-against origin/main       # G2: no entry new or grown, register not loosened
python tools/gates/gates.py --test-report tests.xml           # G1: the route tests ran and passed
python tools/gates/gates.py --rename OLD=NEW                  # code moved: move its entries (file::function)
python tools/gates/gates.py --lower-baseline                  # after a fix: lower or drop entries
pytest tests/test_route_equivalence.py                        # G10: Python, CLI, notebook
```

- **Python 3.11:** the gates run on Python 3.11 until Spec issue #103 is fixed (their G5 clone
  sizes depend on the Python version): the CI lint job uses 3.11, the baseline is in 3.11 sizes
  (as CellPatcher's), and `python tools/check.py` prints a warning on stderr on any other
  version. Run `--lower-baseline` on 3.11 only.
- **Register** `tools/gates_register.toml` (G3): each math home and its main definition, each
  scientific constant's home and value, the primitives' homes, the wrappers, the routes and
  refusals; add new math or constants there first. Format: `tools/gates/README.md`.
- **Baseline** `tools/gates_baseline.json` (G2): the migration of 6 December 2026 to the shared
  tool is the first baseline (515 entries since the re-pin to Spec `3ea85e5`, whose G14 adds
  the two untested Cellpose notebook routes; G8 wrapper imports of core modules are most of
  it). The five constants deferred until MorphoBricks-Spec#105 and the notebook's outlier-limit
  bound are registered with the literal scan on (L34, decision 65). It only shrinks. Raising it,
  or loosening the register, needs the owner's decision as an `Owner-decision: ...` trailer,
  quoting each subject in backticks, in a commit of the pull request.
- **Route tests** use the Spec's `tools/gates/equivalence.py` (tables bit for bit, records
  without the run's own timestamps, refusals by code); fast variants would use
  `tools/gates/fast_variants.py`.
- **Code rules** are the shared `tools/gates/code_rules.py`, vendored with the gates.
- **Still missing:** the notebooks are executed by this repository's own kernel tests
  (`tests/test_notebook_file.py`, `tests/test_notebook_cellpose_*.py`), not yet by the shared
  `tools/gates/notebooks.py` (their cells are rewritten from the release pins at run time);
  `tools/gates/notebooks.py` runs in CI and checks that each is excluded with a reason; the
  Cellpose notebooks have no route-equivalence test (two G10 and two G14 entries).
- **Still missing (S3, one orchestration per task; audit of 6 December 2026, updated by L9):**
  the notebook's folder check now starts from `dataset_check.check_folder` (as
  `validate_dataset` and strict answers do) and then writes check's report with
  `dataset_check.check_findings`; it does not call `validate_dataset` itself, which refuses an
  undescribed folder (the notebook checks the folder before its description exists). Its
  *Check and save* goes through `description_service` (`build_candidate`, `review_candidate`,
  `publish_saved_draft`), the service `register_dataset`'s strict answers use too
  (`publish_answers`); the two differ only in where the answers come from (the saved draft
  under its expected generation, or answers held in memory). Still separate: the combined
  notebook's mask registration (`notebook_mask_register`, cell 5, which declares the masks
  through the app's *Check and save*) and `register_masks`; the Cellpose notebooks'
  segmentation (`segmentation_cellpose_run`) and `segment_dataset`; the command line publishes
  fast mode only (no strict answers file). The run options of every route go through one
  resolver (`run_request.resolve_run_request`: given, else recorded, else default; Python's
  `settings=`, `run --settings`, the notebook's Load settings). The run (`plan_preprocessing`,
  `preprocess_dataset`), the mask check (`check_mask_step`), the tissue masks, the copies, the
  mask conversion and the calibration already share one function with the command line.

## Notebook UI guidelines

The lab's standard is the notebooks in
[CellMigrationLab/nucleisky](https://github.com/CellMigrationLab/nucleisky) and
[CellMigrationLab/LabChronicle](https://github.com/CellMigrationLab/LabChronicle). They use
plain core ipywidgets with injected CSS and copy their helpers into each notebook; here the
helpers live in `notebook_style.py` so all steps stay consistent. The notebook UI must remain
compatible with both ipywidgets 7.7 (Colab) and 8 (modern JupyterLab). The user found the first,
plainer version "not interactive enough". Descriptive, guided and forgiving is the bar.

### Notebook file (`notebooks/MorphoBricks_Preprocessing.ipynb`)

- **Title cell:** `# 🔬 **MorphoBricks | Preprocessing**`, a purpose paragraph, "What the
  notebook does", "Quick workflow" (numbered, naming every button), a "Before you start"
  checklist, a 🛡️ safety blockquote, and an example folder tree in a `text` block with
  📂/📄.
- **Per step:** `___`, then `## <emoji> **Step N: <Verb phrase>**`, then numbered
  instructions naming each button in bold. Tips are blockquotes (`> 💡 Tip:`, `> 🩹`,
  `> ℹ️`). Mark optional steps "(optional)" in the heading and say why.
- **Code cells:**
  - Hidden, with metadata
    `{"cellView": "form", "collapsed": false, "jupyter": {"source_hidden": true}, "jupyterlabHideCode": {"locked": true}}`.
  - The first line is a Colab title: `# @title <N>. …`, numbered as the headings (LabConstrictor
    portability guide; every code cell, all hidden, plan Q58). Longer explanations go in Markdown cells.
  - Outputs are stripped.
  - Three code cells (owner, 10 November 2026, as ZeroCostDL4Mic and NucleiSky): **1. Install**,
    **2. Mount Google Drive**, **3. Run preprocessing**, each under a Markdown heading that
    explains it. Cell 3 checks that cell 1 ran (`SETUP_RECORD`), and otherwise stops naming
    cell 1; on Colab without Drive mounted it opens the app after one line saying that only
    files on the runtime are visible (owner, v0.5.1). No cell runs another.
  - A cell that cannot go on raises its own `CellStop` (a `RuntimeError` whose
    `_render_traceback_` returns the message), so Colab and JupyterLab show one line and no
    traceback (owner, v0.5.1). A stop caused by another error (the interface import, the Drive
    mount) names that error on the same line; an error that is not a stop keeps its traceback. Cell 1 checks the Python version before `import tomllib`.
  - Cell 1 is a standalone standard-library bootstrap: nearby checkout (or editable install)
    that is the clean `RELEASE_REF` commit, installed package whose PEP 610 `direct_url.json`
    names `REPOSITORY` at `RELEASE_REF` (never the version alone, #371; `_direct_url`,
    `_installed_commit` and `_replace_other_commit` are one text in both notebooks, tested;
    pip keeps a same-version install from another commit, so it is replaced with
    `--force-reinstall --no-deps`, never `--force-reinstall` alone under a running kernel),
    or GitHub installation of the release `RELEASE_TAG`, with missing requirements
    installed using the kernel's Python (`subprocess`, never `!pip`); on Colab with the
    `zarr` extra too. Missing means not importable, or not matching what the release (or the
    checkout's `pyproject.toml`) declares for the extras installed: a version outside its range,
    no metadata, or a direct reference (normalization's Git pin) that pip's record does not
    name at that URL and commit (#533; `_unmet_requirements`); one pip leaves is refused with
    the command that replaces it (`--force-reinstall --no-deps`; preprocessing's requirements
    must therefore cover normalization's, tested). When pip changes a package the kernel has
    loaded (any installed one: `_loaded_distributions`), or the loaded version is not the
    installed one, cell 1
    stops and keeps refusing until the kernel restarts (`KERNEL_SETUP`, kept on `sys`); the
    preprocessing copy it loaded is bound to its file, commit and files' sizes and times, so a
    rerun after an in-place replacement or a checkout edit is refused too (#532). Colab-only code
    (cell 2's Drive mount) stays inside `if "google.colab" in sys.modules:`; no `/content` path
    outside it, and no custom widget manager is enabled. `current_version`
    and `notebook_name` are LabConstrictor's names; at each release the pin moves, and only
    in the release PR ([release checklist](release-checklist.md#ci-and-notebook-pins)).
  - Later cells are one call each, e.g. `notebook.folder_step()`.
- **Step 0** starts the notebook and shows a green "ready" card with the package version.
- **Runtime callouts:** Steps 0 and 1 carry "**Colab users:**" / "**JupyterLab users:**"
  blockquotes (Drive, output folder outside the experiment, one session per output folder
  on Drive, runtime wiped on disconnect, Browse… only locally).
- **Closing cell:** "✅ After running" checklist and "Common problems" that quote the real
  message texts (check they still match the code).
- **Text:** use bold, not inline code, in the markdown (fenced text blocks such as the
  folder tree are fine).

### Page layout (`notebook_style`)

- **Embedding steps 1 and 2 (Q26, Q31):** `folder_step` and `axis_step` keep this notebook's
  words by default; another brick (MorphoRelate) passes its own `title`, `purpose` and
  `intro` (HTML; `""` leaves the box out), `show_output=False` to hide the output folder
  card (shown again when the check reports `output_inside_experiment`), and `show_next=False` to hide the "What next?" box naming this notebook's
  steps. The widgets and their behaviour are the same either way. `show_design=False`
  leaves out the "Experiment design" card: confirming the labels then writes nothing
  (no `experiment_design.csv`, no output folder), the step's texts name neither the design
  nor step 3, and step 3 runs without a design.
- **Page and cards:** `ui.page(title, subtitle, children)` wraps a step in a grey page
  (`mb-root`) with a title and a one-sentence purpose. `ui.card(header, children)` gives a
  white card with an upper-case header. `ui.intro(html)` adds a blue "what happens here"
  box at the top of each step.
- **Help text:** `ui.help_text(html)` adds a **grey help line under every control**: what
  it is, what the default does, what happens if changed.
- **Status cards:** `ui.status(kind, title, lines)` is the single status-card component.
  - Green "ok": done, next step named.
  - Blue "info": waiting or neutral.
  - Amber "warn": please check.
  - Red "error": action required.
  - Errors are phrased as fixes ("Read the messages below; each one says what to do").
    Successes end with what to do next.
- **Other building blocks:**
  - `ui.working(text)`: spinner status while something runs.
  - `ui.tiles([(emoji, value, label)])`: headline numbers.
  - `ui.table(rows, numeric_from)`: scrollable, sticky header, right-aligned numbers.
  - `ui.checklist([(done, text)])`: ✅/⭕ lists.
  - `ui.path_list(paths)`: long lists folded behind "Show N more".
  - `ui.button(…, main=True)`: full-width (99%), 42 px tall main action at the bottom of
    a step, with a Font Awesome icon and a tooltip. Button style follows meaning: success
    = do it, info = look or preview, warning = change or undo or exclude.
  - `ui.ConfirmToggle(question, explanation, confirm_label, confirmed_text, undo_label)`:
    a yellow question box with a big green "Yes, …" button. Once confirmed the box turns
    green and shows an amber "Undo: …" button. Use it for **every** "the user checked
    this" moment (labels correct, preview looks right, missing axes are single planes).
- **Paths:**
  - `ui.ask_directory()` and `ui.ask_open_file()` open native Tk dialogs (topmost). They
    return None when no dialog is possible, so show "paste the path instead".
  - `ui.clean_path()` strips quotes and smart quotes and expands `~` and environment
    variables.
- **CSS:**
  - Forced light colour scheme and a system sans-serif font.
  - `overflow-x: hidden` on boxes inside pages, so ipywidgets boxes never show stray
    horizontal scrollbars.
  - Escape all dynamic text with `html.escape`.

### Interaction rules (learned)

**Disabled actions.** Every disabled button has a visible `notebook_render.blocked_line` beside
it saying what blocks it; a tooltip alone is a hidden refusal (owner, 10 November 2026).

1. **Gate, don't surprise.** Later steps are locked until earlier ones are confirmed. Step
   3 shows a "Before you run" checklist naming the first thing still to do, and Run stays
   disabled until it is empty.
2. **Inputs reset what depends on them.** Changing the experiment folder resets the
   preflight, the confirmations and the axis roles. Changing the output folder reads the
   experiment design from the new folder, or asks it again (#98); never carried over.
   Changing an axis role resets the preview confirmation. Choosing another CSV clears the
   old statistics.
3. **Explain every choice live.** Each axis card shows its length, the suggested role and a
   dropdown with descriptive options ("Z - depth (focal planes)"). Under it, a sentence
   updates with the choice ("3 depth slices, numbered z = 0 to 2; each becomes its own
   plane"), and a summary says how many planes of which size each image gives.
4. **Show what will happen before it happens.** "What will happen" lists the output folder,
   the files to be written, whether an earlier run exists and what will be reread, and
   (once the axis roles are confirmed, from the headers only, cached) which images will
   be read in blocks or cannot be read within the memory limit. A
   live line under the output folder shows where results go and warns if that is inside
   the experiment.
5. **Recommended settings first.** A ticked "Use the recommended settings" hides the
   advanced controls (bins with dtype-specific bounds and help, memory limit, recompute
   everything). Unticking reveals them, and re-ticking restores the defaults.
6. **Busy discipline.** Disable the button, change its label ("Computing…", spinner
   icon), and restore it in `finally`. The progress bar names the current image. Turn the
   bar green or red at the end.
7. **Previews must be checkable.** A file picker plus z/c/t sliders (hidden for axes of
   length 1 and until the preview is shown; the middle Z slice first). The image is
   stretched for display only (0.5–99.5 percentiles), and the caption gives the file,
   coordinates, size, dtype and value range. Problems reading a plane show as a status
   card, not a traceback.
8. **Results:** tiles (planes, read, kept, new, changed, removed, excluded, checks). The
   statistics table explains its columns. A cumulative intensity plot per group (up to
   12). Unexpected exceptions become a red card with the type and message; the traceback
   goes to the collapsed "Technical details (log)" accordion, which is fed by a
   `logging.Handler` attached during each action.
9. **Optional means optional.** Say so in the title and intro, write nothing, and do not
   compute it automatically.
10. **Visual check.** Before calling UI work done, render pages with
    `ipywidgets.embed.embed_minimal_html(...)`, serve the folder with
    `python -m http.server`, and look at them in a browser. This catches overflow and
    scrollbars, awkward order, and hidden-vs-shown states. Standalone renders lack
    JupyterLab styles and icons; say so when reporting.

## tifffile knowledge (version 2026.x)

- **Axis codes** (`TIFF.AXES_NAMES`): X width, Y height, Z depth, S sample, I sequence, T
  time, C channel, A angle, P phase, R tile, H lifetime, E lambda, L exposure, V event,
  M mosaic, Q other, J column, K row.
- **How tifffile labels a plain stack:** it depends on how the file was written. Without
  metadata, `imwrite(..., metadata=None)` gives `IYX`; with `metadata={}` (a "shaped" series)
  it gives `QYX`. Both must be assigned by the user.
- **When writing test files:**
  - Pass `photometric="minisblack"`, or 3-sample stacks become RGB.
  - RGB contiguous is `YXS`; planar is `SYX` (`planarconfig="separate"`).
  - `volumetric=True` with `tile=(z, y, x)` stores a whole Z stack in one page.
- **Series:** `tif.series[0]` is level 0; OME pyramids have `series[0].levels`. Non-OME
  SubIFD writes create a second series.
- **Aperio SVS:** `is_svs` needs a tiled first page whose description starts `Aperio `; the
  series are `Baseline` (reduced levels in its `levels`), `Thumbnail`, `Label`, `Macro`.
  tifffile drops pages it cannot place, so `svs_slide` counts every page.
- **Planes as pages:** `series.pages[i]` may be a `TiffFrame` (OME, compressed) and may be
  None for missing OME IFDs. `page.asarray()` decodes one page.
- **Splitting a series into pages:** the shape is page-selecting leading axes followed by
  the page shape. Find the split `k` where `prod(shape[:k]) == len(series.pages)` and
  `prod(shape[k:]) == keyframe.size`, with X and Y at or after `k`. Otherwise the layout
  is unsupported (planes would span pages).
- **Encoded size:** use `keyframe.databytecounts`.
- **Byte order:** dtypes may be big-endian; normalise them with `.newbyteorder("=")`.
- **OME details:** `tif.is_ome` and `tif.ome_metadata` hold the XML.
  - Channel names: `Pixels/Channel@Name`. Significant bits: `Pixels@SignificantBits`.
  - Write them in tests with
    `metadata={"axes": ..., "Channel": {"Name": [...]}, "SignificantBits": 12}`.
  - ImageJ "Labels" are slice labels, not channel names.

## Environment gotchas (seen on Windows)

- **Line endings:** files must stay LF. Python's `Path.write_text` on Windows writes CRLF:
  write bytes, or pass `newline="\n"`.
- **Worktrees and the editable install:** an editable install in the main checkout's venv
  imports the *main* checkout's `src`. In a git worktree, run tests with `PYTHONPATH=src`
  so the worktree code is used.
- **Encoding:** set `PYTHONIOENCODING=utf-8` when printing widget HTML (emojis) to a
  Windows console.
- **Long inline scripts:** shell heredocs with non-ASCII characters ("…", emojis) can
  break; write the script to a file and run it instead.
- **What ruff touches:** ruff also lints and formats `.ipynb` code cells and Python code
  blocks inside Markdown files (it reformatted README/user-guide examples). Run
  `ruff format .` before `ruff format --check .`.
