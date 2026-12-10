# Conformance run records

The conformance plan of MorphoBricks-Spec (`docs/conformance-plan.md`, section 5) asks for the
test run to be recorded but names no place for the record, so it is kept here. Every row is a
real run; a skip is never counted as a pass. Owner rulings of 8 November 2026 (issue #235):
"no skips" applies to the Spec conformance modules (`tests/test_spec_*.py`); a skip elsewhere
in the suite is listed as **not run**, with its reason.

## Release record: v0.10.0 (3 December 2026)

A G1-style record of the v0.10.0 release candidate, a minor release with a breaking change of
file format: the histogram table is `plane_histograms.parquet`, schema version 6 (Spec ADR 0008),
with run manifest version 6 (version 5 manifests stay readable, their tables refused until a run
recomputes them); normalization pinned at its v0.10.0 tag (`1bdeb81`, the same tree as the
branch head `de3a2d2` of CellMigrationLab/morphobricks-normalization#125); the wave's entry work
in the release PR #612 (the ADR 0007 entry fixes, the `resolve_settings` fix of one allowed
value among them), on top of what `main` gained since v0.9.1 (CHANGELOG); and #619, the notebook
tests that no longer pip-install into the environment running them. It does not decide a gate;
deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.10.0 preparation commit A without this record: branch `feat/plane-histograms-v6` (release PR #612) at `05abe0d` (#619 merged), then A's changes (normalization re-pinned from the branch commit `62eb84e` to the tag `v0.10.0`, the CHANGELOG, the status, README and release-check texts, the notebooks' and tests' version 0.10.0, this record). The record changes only this file. A keeps the notebooks' `RELEASE_REF` at their v0.9.1 pins; commit B then points the `RELEASE_REF` of all three notebooks at A and records the pair in `RELEASE_CALLS`. |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `232fb38880cc487510532d99dc71d46a27005f23` (unchanged since v0.9.0) |
| Environment | Linux, Python 3.12.13, an existing shared conda environment (not a fresh venv; nothing was installed into it, and `pip freeze` was identical before and after every run): this checkout's `src` first on `PYTHONPATH`, over a non-editable preprocessing 0.9.1 installed from another local checkout; normalization 0.10.0 installed non-editable, its module files identical to the `src` of the tag `v0.10.0` (compared file by file); imagecodecs 2026.11.11, numpy 2.5.4, scipy 1.18.1, tifffile 2026.11.26, zarr 3.4.2, pyarrow 26.0.1, ipywidgets 8.1.9, scikit-image 0.26.0, pytest 9.2.0, pytest-xdist 3.8.0, ruff 0.17.2; `PYTEST_ADDOPTS` unset; run as a normal user on a case-sensitive file system |
| Commands | `ruff check .`; `ruff format --check .`; `python tools/check.py --rules`; `python -m pytest -q -n auto -p no:cacheprovider -rfs --ignore=tests/test_notebook_file.py --ignore=tests/test_notebook_preprocessing_cellpose_file.py`; `python -m pytest -q -p no:cacheprovider tests/test_spec_*.py`; `python -m pytest -q -p no:cacheprovider tests/test_notebook_setup.py tests/test_notebook_installed_commit.py tests/test_notebook_file.py tests/test_notebook_preprocessing_cellpose_file.py -k "not kernel and not faked_colab_without_drive and not unexpected_error_in_a_cell and not stop_for_an_interface"` |
| Ruff and code rules | Ruff clean, Ruff format 830 files already formatted, code rules passed (exit status 0) |
| pytest (the whole suite but the two notebook kernel files) | **9245 passed, 21 skipped** (not run, below), **3 failed** (below) |
| Spec modules (`tests/test_spec_*.py`, 30 files) | **2125 passed, 0 skipped, 0 failed** (one process). Run alone under `-n auto` they fail 1 to 3 order-dependent tests (`test_spec_refval_crosscheck.py::test_the_mutations_reach_every_error_code_of_phases_4_and_5`, which needs the file's mutation tests in the same process, and two of `test_spec_lab_links.py`); in the whole-suite run under `-n auto` all passed. Not a change of this release (`src` is unchanged by A) |
| Notebook pin and version tests | `test_notebook_setup.py`, `test_notebook_installed_commit.py` and the tests of `test_notebook_file.py` and `test_notebook_preprocessing_cellpose_file.py` that start no kernel: **76 passed**, 0 skipped (8 kernel tests deselected) |
| ipywidgets 7.7.5 | **Not measured** for this release |

**Failed (3), all of the environment, none in the Spec modules:**
`test_code_identity.py::test_the_installed_preprocessing_is_identified_for_real`,
`test_he_tissue_mask.py::test_a_non_editable_install_is_verified_and_reused_for_real` and
`test_he_tissue_array.py::test_a_non_editable_install_states_verified_identities_for_real`:
"module not from this installation: morphobricks_preprocessing". They check the installed
non-editable distribution against the imported code, and here the code comes from `PYTHONPATH`
while the installed copy is another checkout's (0.9.1). CI's `wheel-identity` job runs them on a
wheel install; their behaviour is **not verified by this run**.

**Not run (21 skips, none in the Spec modules):** 12 parametrisations of
`tests/test_mask_pieces.py` (`:137`, 2, and `:163`, 10) that skip by design (their case is tested
elsewhere); two bind-mount tests that need root, `tests/test_mounts.py:237` (2) and
`tests/test_folder_rules.py:243`; three that need a case-insensitive file system,
`tests/test_cli_log.py:171` and `tests/test_folder_rules.py:199` and `:230`; and the 3
release-only freshness tests (`tests/release_run.py:40`,
`test_release_only_the_preprocessing_pin_is_a_commit_with_this_code` for each pinned notebook),
which run on commit B with `MORPHOBRICKS_RELEASE_RUN=1`. Also not run: the notebook kernel tests
of `tests/test_notebook_file.py` and `tests/test_notebook_preprocessing_cellpose_file.py` (left
out of this shared environment although #619 stops them from installing) and a wheel install. The behaviours of the skipped and
unrun tests are **not verified by this run**.

**Still the owner's:** the full matrix as a release run, the notebook kernel tests in a clean
environment, the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`) at commit B,
and the Cellpose stepper human test (`docs/developer/testing/cellpose-stepper-human-test.md`), before
tagging.

## Release record: v0.9.1 (27 November 2026)

A G1-style record of the v0.9.1 release candidate, a patch release: the v0.9.1 batch #582 (the
Cellpose and Register fixes of the owner's Colab test of v0.9.0, #574, #579, #580: #577, #578,
#581, and #576, which was already in the v0.9.0 tag), the fixes of its external review (#584),
and the tifffile 2026.11.26 test fix (#585). No format change: the run manifest stays version 5;
normalization stays at v0.8.0. It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.9.1 preparation commit A without this record (branch `claude/release-v0.9.1` from `main` at `7bc61678a7eff69f7fd0df68ca379bc112a820cd`, #582 and #584 merged; then the two commits of the unmerged v0.9.0 release branch that `main` lacks, cherry-picked: `bac58a1` (CI: one passed release-only case per pinned notebook) and `e781564` (#500: the both-spellings test skips where the file system ignores case); then A's changes: the version 0.9.1, the CHANGELOG, the status and release-check texts, the #585 tests, this record and the v0.9.0 record copied from the tag). The record changes only this file. A keeps the notebooks' `RELEASE_REF` at their v0.8.0-era pins (`main` never held the v0.9.0 pins). Commit B then points the `RELEASE_REF` of all three notebooks at A and records the pair in `RELEASE_CALLS`. |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `232fb38880cc487510532d99dc71d46a27005f23` (unchanged since v0.9.0) |
| Environment | Linux, Python 3.13.18, `pip install --no-cache-dir -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.8.0, imagecodecs 2026.11.11, numpy 2.5.5, scipy 1.18.1, tifffile 2026.11.26, zarr 3.4.2, ipywidgets 8.1.9, pytest 9.2.0, ruff 0.17.6; no `he-mask` extra, so scikit-image is not installed); `PYTEST_ADDOPTS` unset; `TMPDIR` a folder of its own; run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (the whole suite in one run); `python -m pytest -q -p no:cacheprovider tests/test_spec_*.py`; `python -m pytest -q -p no:cacheprovider -rs tests/test_notebook_setup.py tests/test_notebook_file.py` |
| `tools/check.py` | Ruff clean, Ruff format 791 files already formatted, pytest **8980 passed, 32 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`, 30 files) | **2122 passed, 0 skipped, 0 failed** |
| Notebook pin and version tests | `test_notebook_setup.py` and `test_notebook_file.py`: **49 passed**, 0 skipped |
| ipywidgets 7.7.5 | The 137 test files that use the widgets or the notebook modules, once, in a second fresh venv with `ipywidgets==7.7.5` (Colab's major version): **2028 passed, 8 skipped**, 0 failed (skips: one 8-only `_repr_mimebundle_` test, the 3 release-only tests, 4 scikit-image tests) |

**Not run (32 skips, none in the Spec modules):** 11 skips that need scikit-image (the `he-mask`
extra is not installed: `tests/test_he_tissue_array.py:27`, `tests/test_he_tissue_consumer_gate.py:24`,
`tests/test_he_tissue_mask.py:23`, `tests/test_he_tissue_rule.py:24` (whole modules, one skip each),
`tests/test_cli_tissue_mask.py:41`, `:61`, `:74` and `tests/test_notebook_tissue_mask.py:33`,
`:81`, `:99`, `:118`); the editable-install identity test `tests/test_code_identity.py:169`
(CI's `wheel-identity` job runs it on a wheel install); three that need a case-insensitive file
system, `tests/test_cli_log.py:166` and `tests/test_folder_rules.py:199` and `:230`; two that
cannot run as root, `tests/test_discovery.py:665` and `tests/test_links_store_unreadable.py:48`;
12 parametrisations of `tests/test_mask_pieces.py` (`:137`, 2, and `:163`, 10) that skip by
design (their case is tested elsewhere); and the 3 release-only freshness tests
(`tests/release_run.py:40`, `test_release_only_the_preprocessing_pin_is_a_commit_with_this_code`
for each pinned notebook), which run on commit B with `MORPHOBRICKS_RELEASE_RUN=1`. The
behaviours of the skips are **not verified by this run**.

**Still the owner's:** the full matrix as a release run (GitHub Actions is blocked by the
organization's billing, so this local run is the gate), the Colab and JupyterLab browser check
(`docs/developer/colab-release-check.md`) at commit B, and the Cellpose stepper human test
(`docs/developer/testing/cellpose-stepper-human-test.md`), before tagging.

## Release record: v0.9.0 (26 November 2026)

Copied from the tag `v0.9.0` (`669a1f9`) in v0.9.1: the release branch `claude/release-v0.9.0` was never merged into `main`. The tag's own file heads it "24 November 2026", the day the release was first prepared; the tag and the GitHub release are of 26 November 2026, the date used here.

A G1-style record of the v0.9.0 release candidate, a minor release, Stable 1: two notebooks
(`MorphoBricks_Preprocessing` and `MorphoBricks_Preprocessing_Cellpose`, #441), normalization
pinned at v0.8.0 (#471), the Spec pin at `232fb38` (fast mode, Spec ADR 0006; draft file
version 4), run integrity checked at read and open (#480, #489, #490, #491), the conversion and
publication fixes (#400, #447, #448, #467, #482, #488, #497), the channel-tag override with its
per-unit review (#376), the removal of a whole repeat or condition (#283, #535), and the work
merged since: quick fixes A and B (#534, #530), the check-folder and calibration-target fixes
(#528), the follow-ups of #535 and #534 (#543), the linear strict description reader (#545), the
kernel and reader benchmarks (#544), the guided channel step and image-type form (#546), the
restore of an output folder's earlier work (#547), the four-step Cellpose widget (#548), and the two blockers of the owner's Colab test, the restore and old-answers scan (#566) and Run progress during the pre-run checks with two linear speed-ups (#567), and the owner's Cellpose test blocker, Preview showing only its own result (#576). The
run manifest stays version 5. It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the merge commit `8125f8383b02a7b4ab826608a45f28d74b4f3e91` (branch `claude/release-v0.9.0` at `3a1b073`, merged with the head `1d43cd3` of #576, branch `claude/cellpose-preview-stale` on `main` at `316be56`; `main` itself is not merged, so #568, #572 and later work stay out of v0.9.0; the release branch holds #528, #534, #543, #545, #544, #530, #548, #547, #546, #566 and #567; one conflict, in the CHANGELOG, both sides kept; `git diff 3a1b073 A -- src` is exactly #576's source change, four `notebook_cellpose*.py` files; the notebooks' `RELEASE_REF`, the `RELEASE_CALLS` entry and the pin assertion are back at their pre-pin values) before this record was added; the record changes only this file, and the commit that adds it is the v0.9.0 preparation commit A (`git diff 8125f8383b02a7b4ab826608a45f28d74b4f3e91 A -- src pyproject.toml` is empty). A keeps the notebooks' `RELEASE_REF` at their v0.8.0-era pins. Commit B then points the `RELEASE_REF` of all three notebooks at A and records the pair in `RELEASE_CALLS`. |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `232fb38880cc487510532d99dc71d46a27005f23` (moved from `bf68d30` in this release, ADR 0006) |
| Environment | Linux, Python 3.13.18, `pip install --no-cache-dir -e '.[dev,notebook,zarr,he-mask]'` in a fresh venv (CI's extras; normalization 0.8.0, imagecodecs 2026.11.11, numpy 2.5.5, scipy 1.18.1, tifffile 2026.11.16, zarr 3.4.2, scikit-image 0.26.0, ipywidgets 8.1.9, pytest 9.2.0, ruff 0.17.6); `PYTEST_ADDOPTS` unset; run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (the whole suite in one run); `python -m pytest -q -p no:cacheprovider -rs tests/test_spec_*.py`; `python -m pytest -q -p no:cacheprovider -rs tests/test_notebook_setup.py tests/test_notebook_file.py` |
| `tools/check.py` | Ruff clean, Ruff format 762 files already formatted, pytest **8843 passed, 12 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`, 30 files) | **2122 passed, 0 skipped, 0 failed** |
| Notebook pin and version tests | `test_notebook_setup.py` and `test_notebook_file.py`: **49 passed**, 0 skipped (run on the tree of the merge commit) |

**Not run (12 skips, none in the Spec modules):** `tests/test_he_tissue_consumer_gate.py:25`
(gate P3 needs fiberfeatures v0.7.0, not installed); the editable-install identity tests
`tests/test_code_identity.py:169`, `tests/test_he_tissue_array.py:286` and
`tests/test_he_tissue_mask.py:500` (preprocessing is an editable install here, never verified;
CI's `wheel-identity` job runs them on a wheel install); three tests that need a
case-insensitive file system, `tests/test_cli_log.py:166` and `tests/test_folder_rules.py:199`
and `:230`; two that cannot run as root, `tests/test_discovery.py:665` and
`tests/test_links_store_unreadable.py:48`; and the 3 release-only freshness tests
(`tests/release_run.py:40`,
`test_release_only_the_preprocessing_pin_is_a_commit_with_this_code` for each pinned notebook),
which run in the release PR with `MORPHOBRICKS_RELEASE_RUN=1` once commit B has moved the pins.
The scikit-image tests ran (the `he-mask` extra is installed). The behaviours of the skips are
**not verified by this run**.

**Still the owner's:** the `release` label (the full matrix as a release run), the Colab and
JupyterLab browser check (`docs/developer/colab-release-check.md`) at commit B, and the Cellpose stepper
human test (`docs/developer/testing/cellpose-stepper-human-test.md`), before tagging.

## Release record: v0.8.0 (19 November 2026)

A G1-style record of the v0.8.0 release candidate (first prepared as v0.7.1; renumbered by owner decision because of the breaking entries), a minor release: lazy windows
(#339), `map_windows` (#346), `he_tissue_mask_array` (#343), the `max_ram` planner (#341), window
memory estimates as upper bounds (#349, #353, #355), and #356 (merged as #357: windows sized from
the decoded pages, the codec allow-list, JPEG by libjpeg alone, `imagecodecs` required). No format
change. It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.8.0 preparation commit A (branch `claude/release-0.7.1`, from `main` at `4e69fbd`: v0.7.0 plus #339 to #357) before this record was added; the record changes only this file. The measured run was on the same `src` as the first v0.7.1 preparation (`aa7ef12`); `git diff 4e69fbd A -- src` is empty. A keeps `RELEASE_REF` at the earlier preparation commit `aa7ef12`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS`. |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `bf68d3032a4548cd908e1d530296fdf22a1a9b7f` (unchanged; no commit since v0.7.0 touches `tests/spec_fixtures`) |
| Environment | Linux, Python 3.13, `pip install --no-cache-dir -e '.[dev,notebook,zarr,he-mask]'` in a fresh venv (CI's extras; normalization 0.7.1, imagecodecs 2026.11.11, numpy 2.5.5, tifffile 2026.11.16, zarr 3.4.2, scikit-image 0.26.0); `PYTEST_ADDOPTS` unset; run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (the whole suite in one run); `python -m pytest -q -p no:cacheprovider -rsxX tests/test_notebook_setup.py tests/test_notebook_file.py tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 565 files already formatted, pytest **6648 passed, 8 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1934 passed, 0 skipped, 0 failed** |
| Notebook pin and version tests | `test_notebook_setup.py` and `test_notebook_file.py`: **51 passed**, 0 skipped (run on the tree of A) |

**Not run (8 skips, none in the Spec modules):** `tests/test_he_tissue_consumer_gate.py:25` (gate
P3 needs fiberfeatures v0.7.0, not installed); `tests/test_cli_log.py:166`,
`tests/test_folder_rules.py:199` and `:230` (they need a case-insensitive file system);
`tests/test_discovery.py:665` (cannot run as root); and the three editable-install identity tests
(`tests/test_code_identity.py:169`, `tests/test_he_tissue_array.py:286`,
`tests/test_he_tissue_mask.py:500`), which CI's `wheel-identity` job runs on a wheel install with
no skip allowed. The behaviours of these skips are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.7.0 (17 November 2026)

A G1-style record of the v0.7.0 release candidate, a minor release: the opt-in H&E tissue mask
(Spec ADR 0005 BM15, rule `he_tissue_v1` provisional), `RunStoppedError` (#322),
`RunInputs.objects_read_plan` (#316), the notebook's *Tag channels* fast mode and **Images read
at once**, `unreadable_planes` naming every failed plane (the run report's new field), Spec `v29`
reported by its one refusal, and normalization pinned at v0.7.1. No format change. It does not
decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.7.0 preparation commit A (branch `claude/release-0.7.0`, from `main` at `83a7492`: v0.6.1, #316 to #337, and one contract wording fix) before this record was added; the record changes only this file. A keeps `RELEASE_REF` at v0.6.1's `9b24a29`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A B -- src pyproject.toml` is empty |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `bf68d3032a4548cd908e1d530296fdf22a1a9b7f` (unchanged) |
| Environment | Linux, Python 3.13.18, `pip install --no-cache-dir -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.7.1 from its tag `v0.7.1` = `fcfaeac`, as `direct_url.json` records; scikit-image not installed; numpy 2.5.5, scipy 1.18.1, tifffile 2026.11.16, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0, ruff 0.17.5); a second fresh venv with `.[dev,notebook,zarr,he-mask]` (scikit-image 0.26.0) for the he-mask subset; `PYTEST_ADDOPTS` unset; run as root on a case-sensitive file system |
| Commands | `ruff check .`; `ruff format --check .`; `python tools/check.py --rules`; the suite in two halves (the 224 `tests/test_*.py` files sorted, 112 each, to stay within the machine's memory), `python -m pytest -q -p no:cacheprovider -rsxX <half>`; `python -m pytest -q -p no:cacheprovider -rsxX tests/test_spec_*.py`; in the he-mask venv, the tissue-mask, code-identity, lineage-reader, brick API surface and unreadable-cap modules |
| Ruff, code rules | Ruff clean, Ruff format 537 files already formatted, code rules passed |
| pytest, two halves | **2606 passed, 11 skipped** and **3587 passed, 4 skipped**: **6193 passed, 15 skipped** (not run, below), 0 failed |
| Spec modules (`tests/test_spec_*.py`) | **1934 passed, 0 skipped, 0 xfailed, 0 failed**, from all 28 modules of `tests/spec_gate.py` `EXPECTED_MODULES` |
| he-mask subset | **181 passed, 3 skipped**, 0 failed: the 11 scikit-image skips of the core venv run here |

**Not run (15 skips in the core venv, none in the Spec modules):** the four environment skips of
v0.6.1 (`tests/test_cli_log.py:166`, `tests/test_folder_rules.py:199` and `:230`, which need a
case-insensitive file system, and `tests/test_discovery.py:665`, which cannot run as root);
`tests/test_code_identity.py:169` (an editable install is never verified); and 10 tests that
need scikit-image (`test_he_tissue_consumer_gate`, `test_he_tissue_mask`, `test_he_tissue_rule`,
three of `test_cli_tissue_mask`, four of `test_notebook_tissue_mask`), which pass in the he-mask
venv. There, 3 are not run: `tests/test_he_tissue_consumer_gate.py:25` (gate P3 needs
fiberfeatures v0.7.0, not installed) and the two editable-install identity tests
(`test_code_identity.py:169`, `test_he_tissue_mask.py:495`), which CI's `wheel-identity` job runs
on a wheel install with no skip allowed. The behaviours of the remaining skips are **not
verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.6.1 (16 November 2026)

A G1-style record of the v0.6.1 release candidate, a patch release: the audit fixes of v0.6.0
(#314: the mask step records exactly the fingerprint it verified; worker parity on raw bytes with
`written_at` the only field excluded from byte identity; the lineage publication described as
reader-consistent with rollback; `RunResult.workers` the thread pool's capacity) and the
notebook's RGB header override checkbox (#313). No format change. It does not decide a gate;
deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.6.1 preparation commit A (branch `claude/release-0.6.1`, from `main` at `5021d13`: v0.6.0, #313 and #314) before this record was added; the record changes only this file. A keeps `RELEASE_REF` at v0.6.0's `835b801`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A B -- src pyproject.toml` is empty |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `bf68d3032a4548cd908e1d530296fdf22a1a9b7f` (unchanged) |
| Environment | Linux, Python 3.13.18, `pip install --no-cache-dir -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.7.0 from its tag `v0.7.0` = `c6a9f9d`, as `direct_url.json` records; scikit-image not installed; numpy 2.5.5, tifffile 2026.11.12, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0, ruff 0.17.5); `PYTEST_ADDOPTS` unset; run as root on a case-sensitive file system |
| Commands | `python tools/check.py`; `python -m pytest -q -p no:cacheprovider -rsxX tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 505 files already formatted, pytest **6021 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1933 passed, 0 skipped, 0 xfailed, 0 failed**, from all 28 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (as v0.6.0) |

**Not run (4 environment skips, outside the Spec modules):** the four of v0.6.0 below
(`tests/test_cli_log.py:166`, `tests/test_folder_rules.py:199` and `:230`, which need a
case-insensitive file system, and `tests/test_discovery.py:665`, which cannot run as root). These
four behaviours are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.6.0 (16 November 2026)

A G1-style record of the v0.6.0 release candidate, the breaking minor release of Spec ADR 0005
steps 2 and 2b (one policy for binary masks): resolver contract version 3, `read_objects`,
`label_binary`, `mask_rules`, strict binary at the mask step (BM11), a `binary` check recorded
before BM11 refused until the mask step runs again (#311) and the conversion helpers (BM12),
with the window-read changes of #305 and #306 and the worker threads of #309. It does not decide
a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.6.0 preparation commit A (branch `claude/release-0.6.0`, with `main` at `3ceb6e4` merged: v0.5.6, #305, #306, #307, #308, #309 and #311) before this record was added; the record changes only this file. A keeps `RELEASE_REF` at v0.5.6's `a2af3d0`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A B -- src pyproject.toml` is empty |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `bf68d3032a4548cd908e1d530296fdf22a1a9b7f` (ADR 0005 merged; was `b635b7d` in v0.5.6) |
| Environment | Linux, Python 3.13.18, `pip install --no-cache-dir -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.7.0 from its tag `v0.7.0` = `c6a9f9d`, as `direct_url.json` records; scikit-image not installed; numpy 2.5.5, tifffile 2026.11.12, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0, ruff 0.17.5); `PYTEST_ADDOPTS` unset; run as root on a case-sensitive file system |
| Commands | `python tools/check.py`; `python -m pytest -q -p no:cacheprovider -rsxX tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 500 files already formatted, pytest **5999 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1932 passed, 0 skipped, 0 xfailed, 0 failed**, from all 28 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (v0.5.6 had 25; ADR 0005 adds `test_spec_binary_masks.py`, `test_spec_class_conversion.py` and `test_spec_mask_conversion.py`) |

**Not run (4 environment skips, outside the Spec modules):** the four of v0.5.4 below (three
tests that need a case-insensitive file system, `tests/test_cli_log.py:166` and
`tests/test_folder_rules.py:199` and `:230`, and `tests/test_discovery.py:665`, which cannot run
as root). These four behaviours are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.5.6 (15 November 2026)

A G1-style record of the v0.5.6 release candidate, a patch release for lazy loading: `read_window`,
`read_mask_window`, `mask_window_plan` and `plane_shape` (contract section 9.1), additive only.
It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.5.6 preparation commit A (`a2af3d0`, branch `claude/release-0.5.6`, from `main` at `d7e9a9b`: v0.5.5, #301 and #302). This record is a separate commit that changes only this file. A keeps `RELEASE_REF` at v0.5.5's `4069826`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS`, so `git diff A B -- src pyproject.toml` is empty |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `b635b7d5bc950529bce9dcc5681cec34b75139b8` (unchanged) |
| Environment | Linux, Python 3.13, `uv pip install -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.6.1 from its tag `v0.6.1` = `b8aa65b`); run as root on a case-sensitive file system |
| Commands | `python tools/check.py`; `python -m pytest -q -p no:cacheprovider -rsxX tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 473 files already formatted, pytest **5762 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1839 passed, 0 skipped, 0 xfailed, 0 failed**, from all 25 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (as v0.5.5) |

**Not run (4 environment skips, outside the Spec modules):** the four of v0.5.5 below. These four
behaviours are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.5.5 (14 November 2026)

A G1-style record of the v0.5.5 release candidate, a pin release: normalization moves from v0.6.0
to v0.6.1, which only adds `stain.check_options` and records a provenance's `axes` as a plain
`str`. It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.5.5 preparation commit A (`4069826`, branch `claude/release-0.5.5`, from `main` at `c41cc40`, v0.5.4). This record is a separate commit that changes only this file. A keeps `RELEASE_REF` at v0.5.4's `05d763a`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A B -- src pyproject.toml` is empty |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `b635b7d5bc950529bce9dcc5681cec34b75139b8` (unchanged) |
| Environment | Linux, Python 3.13.18, `uv pip install -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.6.1 from its tag `v0.6.1` = `b8aa65b`, as `direct_url.json` records; scikit-image not installed; numpy 2.5.4, tifffile 2026.11.12, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0); run as root on a case-sensitive file system |
| Commands | `python tools/check.py`; `python -m pytest -q -p no:cacheprovider -rsxX tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 465 files already formatted, pytest **5600 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1839 passed, 0 skipped, 0 xfailed, 0 failed**, from all 25 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (as v0.5.4) |

**Not run (4 environment skips, outside the Spec modules):** the four of v0.5.4 below. These four
behaviours are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.5.4 (14 November 2026)

A G1-style record of the v0.5.4 release candidate (as for v0.5.3 below): the RGB header override
(Spec amendment RH1, #295) and mask-only requests on RGB units (#298). Normalization stays at
v0.6.0. It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.5.4 preparation commit (commit A of branch `claude/release-0.5.4`, from `main` at `052668e`: v0.5.3, #295 and #298) before this record was added; the record changes only this file. A keeps `RELEASE_REF` at v0.5.3's `14f6b1a`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A B -- src pyproject.toml` is empty: the installed package is the one `RELEASE_REF` names |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `b635b7d5bc950529bce9dcc5681cec34b75139b8` (RH1 merged; was `69a58b3` in v0.5.3), checked by `test_spec_pin` (16 passed) |
| Environment | Linux, Python 3.13.18, the package from this tree (`PYTHONPATH=src` over an editable install of the same checkout) with `[dev,notebook,zarr]` (normalization 0.6.0 from its tag `v0.6.0` = `95e1d6d`, as pip's `direct_url.json` records; scikit-image not installed; numpy 2.5.4, tifffile 2026.11.12, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0); run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (Ruff, Ruff format, pytest over `tests/`, code rules); `python -m pytest -q -p no:cacheprovider -rsxX tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 465 files already formatted, pytest **5600 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1839 passed, 0 skipped, 0 xfailed, 0 failed**, from all 25 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (40 more than v0.5.3: the RH1 cases `v40`, `i140`, `i141`, `t14`, `t15` of the re-pinned Spec) |

**Not run (4 environment skips, outside the Spec modules):** the four of v0.5.3 below
(`tests/test_cli_log.py:166`, `tests/test_folder_rules.py:199` and `:230`: the file system is
case-sensitive; `tests/test_discovery.py:665`: run as root). These four behaviours are **not
verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.5.3 (13 November 2026)

A G1-style record of the v0.5.3 release candidate (as for v0.5.2 below), a pin release:
normalization moves from v0.5.0 to v0.6.0, which only adds the `stain` module and the optional
`histology` extra. It does not decide a gate; deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.5.3 preparation commit (commit A of branch `claude/release-0.5.3`, from `main` at `3c91e7c`: v0.5.2 and #293, the faster *Looks right: confirm the design* click) before this record was added; the record changes only this file. A keeps `RELEASE_REF` at v0.5.2's `cadbed4`. Commit B then points the notebook's `RELEASE_REF` at A and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A B -- src pyproject.toml` is empty: the installed package is the one `RELEASE_REF` names |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `69a58b3e2f89b318364c4c1252c54caf676fb6bb` (unchanged), checked by `test_spec_pin` (16 passed) |
| Environment | Linux, Python 3.13.18, `pip install -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.6.0 from its tag `v0.6.0` = `95e1d6d`, as pip's `direct_url.json` records; scikit-image not installed, the `histology` extra is not requested; numpy 2.5.4, tifffile 2026.11.12, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0); run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (Ruff, Ruff format, pytest over `tests/`, code rules); `python -m pytest -q -p no:cacheprovider -rsxX --junitxml=… tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 461 files already formatted, pytest **5493 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1799 passed, 0 skipped, 0 xfailed, 0 failed**, from all 25 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (JUnit: no `skipped`, `failure` or `error` element in any case); the cases per module are those of v0.5.2 below |

**Not run (4 environment skips, outside the Spec modules):** the four of v0.5.2 below
(`tests/test_cli_log.py:166`, `tests/test_folder_rules.py:199` and `:230`: the file system is
case-sensitive; `tests/test_discovery.py:665`: run as root). These four behaviours are **not
verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging.

## Release record: v0.5.2 (12 November 2026)

A G1-style record of the v0.5.2 release candidate (as for v0.5.1 below). It does not decide a
gate: G2 and G3 also need the bricks' items, and deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.5.2 preparation commit (commit A'' of branch `claude/release-0.5.2`: the first preparation `1244527` and its pointer `c4173dc`; then `main` at `ac2dc27` merged in, which adds #291, conversion record version 4, with the pair A' `6a151b8` and B' `90f86cc`; then `main` at `25c561f` merged in, which adds #292, the axes confirmation shown at once and the image type on Channels; before them `main` at `682e14e`: #278, #280, #282, #288, #289, #284-#287) before this record was added; the record changes only this file. A'' sets `RELEASE_REF` back to v0.5.1's `d023ff9`, as commits A and A' did. Commit B'' then points the notebook's `RELEASE_REF` at A'' and records the pair in `RELEASE_CALLS` (the notebook and two test files only), so `git diff A'' B'' -- src pyproject.toml` is empty: the installed package is the one `RELEASE_REF` names. The measurement on B'' is in the release PR |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `69a58b3e2f89b318364c4c1252c54caf676fb6bb` (fixtures tree `3705f2b`), checked by `test_spec_pin` (16 passed) |
| Environment | Linux, Python 3.13.18, `pip install -e '.[dev,notebook,zarr]'` in a fresh venv (normalization 0.5.0 from its tag `v0.5.0` = `1291b09`, numpy 2.5.4, tifffile 2026.11.8, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0); run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (Ruff, Ruff format, pytest over `tests/`, code rules); `python -m pytest -q -p no:cacheprovider -rsxX --junitxml=… tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 459 files already formatted, pytest **5487 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0). A' `6a151b8`, before #292: 5476 passed, 4 skipped; the first preparation `1244527`, before #291: 5460 passed, 4 skipped |
| Spec modules (`tests/test_spec_*.py`) | **1799 passed, 0 skipped, 0 xfailed, 0 failed**, from all 25 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (JUnit: no `skipped`, `failure` or `error` element in any case) |
| Stage 3 (G3), preprocessing's parts | The conformance plan §4 "Histogram table v5" row on `v13`, `v04`, `v05`, `v06`, `v17` and an ID with `_` (`PAX_488`), the `v17` channel case (a PHASE request: `R002` partial, `R001` unavailable; `ChannelScopeIncompleteError` for its statistics), the `v05` channel case (a PHASE request: `rep1`, the only repeat, partial and none unavailable; recorded `channel_coverage` `PHASE` partial with `CTRL/single` lacking it, `DNA` and `ACTIN` full; `A_SCOPE_INCOMPLETE` "present in 2 of 4 images" naming the CTRL images, no selection; a fit over `rep1` refused for PHASE unless `partial_channels = "planes_with_channel"`: `test_v05_phase_request_leaves_rep1_partial_and_no_repeat_unavailable`), the owner's extra-stain case, and `v29` still refused: `test_stage3_channels` (19 passed), `test_channel_counts_per_folder` (1), `test_notebook_extra_stain` (3); `v04`, `v05`, `v06`, `v17` processed (`test_spec_run_description`). Not shown here: HV3's per-channel measurement failure beyond this brick's own reader (a plane that cannot be read stops the run, `unreadable_planes`, naming each failed plane and channel: `test_run_failed_channel`), parallel shards (preprocessing has none), and the readers of CellPatcher and MorphoFeature |
| Parent labels (§4), preprocessing's parts | `test_spec_parent_labels` (25 passed), as in the re-pin record below. The consumers' parts (manifest key, area measurement, recorded marker) are the bricks' |

Test cases per Spec module: catalogue 386, derived design 84, discovery 17, encoding 60, Fov
image type 14, gate 9, lab links 11, no fallback 15, parent labels 25, pin 16, publication 20,
reader 338, reader phases 1-3 295, reader refusal paths 8, reconcile 26, records 22, records
goldens 76, refval cross-check 210, resolve request 43, rules table 14, run aliases 15, run
description 9, RunInputs semantic 8, transitions 75, vendored missing 3. New since v0.5.1:
`test_spec_parent_labels` (#289).

**Not run (4 environment skips, outside the Spec modules):**

| Test | Reason |
|---|---|
| `tests/test_cli_log.py:166` | Case-sensitive file system: the case-only collision cannot be built |
| `tests/test_folder_rules.py:199` | Same |
| `tests/test_folder_rules.py:230` | Same |
| `tests/test_discovery.py:665` | Run as root: file modes are ignored, so an unreadable folder cannot be made |

These four behaviours are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging; the decision on mixed RGB and channel units (still refused, #288). Decided:
the conversion record is version 4 before v0.5.2 (owner, 12 November 2026; #291), so a v0.5.1
folder of copies is refused, never misread.

## Re-pin to Spec `69a58b3` (11 November 2026, parent-label masks, PL1)

Not a release record. Measured on branch `claude/parent-label-masks` (from `main` at `a775ebf`),
Linux, Python 3.13.18, fresh venv with `.[dev,notebook,zarr]`.

| | |
|---|---|
| Spec pin | MorphoBricks-Spec `69a58b3e2f89b318364c4c1252c54caf676fb6bb` (PR #28), vendored with the Spec's `tools/vendor.py`; `vendor.py --check` reports the folder identical |
| `tools/check.py` | Ruff clean, Ruff format 443 files, pytest **5396 passed, 4 skipped** (the four environment skips below: case-sensitive file system three times, running as root once), 0 failed, code rules passed |
| Spec modules (`tests/test_spec_*.py`) | **1796 passed, 0 skipped**, 25 modules (new: `test_spec_parent_labels`) |
| Mask fields (section 2) | `v38`, `v39` accepted and cross-checked against the oracle (and mutated, `test_spec_refval_crosscheck`); `i136`, `i137` `E_ENUM`; `i138`, `i139` `E_UNKNOWN_FIELD`; `i112` `E_FORBIDDEN_FIELD`; `i111` retired (absent, its number not reused) |
| Parent labels (section 4) | Preprocessing's parts on a described `v38` run (`test_spec_parent_labels`): `Mito` as a region is selected with `representation = "parent_labels"` and `conversion = "parent_labels_as_area"` without the capability, no conversion with it; as objects `A_MASK_NOT_INSTANCES` with and without it; a `binary_mask_policy` on it is a `ValueError`; a non-bool capability is a `ValueError`; the mask step records its files `checked`; the notebook offers *grouped labels* and pre-fills nothing from the `grouped` kind. The consumers' parts (manifest key, area measurement, recorded marker) are the bricks' |

## Release record: v0.5.1 (10 November 2026)

A G1-style record of the v0.5.1 release candidate (as for v0.5.0 below). It does not decide a
gate: the Stage 2 gate (G2) also needs the bricks' items, and deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on `9f61cb9` (branch `claude/release-0.5.1`: `main` at `9a5da03`, the v0.5.1 preparation `d023ff9` (commit A), `a4154ad` (commit B), which points the notebook's `RELEASE_REF` at `d023ff91289a2d2204e1ae56f7dee114d1a665e4`, the first record `7607617`, then the review fixes `7beac12` (a cell's one-line stop names the error that caused it; notebook, tests and docs only) and `9f61cb9` (CHANGELOG)). The commit that updates this record changes only this file. `git diff d023ff9 9f61cb9 -- src pyproject.toml` is empty: the installed package is the one `RELEASE_REF` names. Earlier measurement, on `a4154ad` before the review: 5270 passed, 4 skipped; 1732 in the Spec modules, 0 skipped (reproduced by the review) |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `cc9820f5b84f01bbbb5c8e3f54e70ee13cb5e9eb` (fixtures tree `40fe48c`), checked by `test_spec_pin` (16 passed) |
| Environment | Linux, Python 3.13.18, `pip install -e '.[dev,notebook,zarr]'` in a fresh venv (package version 0.5.1, normalization 0.4.0, numpy 2.5.4, tifffile 2026.11.8, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0); run as root on a case-sensitive file system |
| Commands | `python tools/check.py` (Ruff, Ruff format, pytest over `tests/`, code rules); `python -m pytest -q -p no:cacheprovider -rsxX --junitxml=… tests/test_spec_*.py` |
| `tools/check.py` | Ruff clean, Ruff format 432 files already formatted, pytest **5274 passed, 4 skipped** (not run, below), 0 failed, code rules passed (exit status 0) |
| Spec modules (`tests/test_spec_*.py`) | **1732 passed, 0 skipped, 0 xfailed, 0 failed**, from all 24 modules of `tests/spec_gate.py` `EXPECTED_MODULES` (JUnit: no `skipped`, `failure` or `error` element in any case) |
| Install | `pip install "morphobricks-preprocessing[notebook] @ git+…@d023ff9…"` in a fresh venv reports 0.5.1 (normalization 0.4.0), its package files equal this branch's `src/morphobricks_preprocessing` (`diff -r`), and `PreprocessingNotebook()` builds `welcome()`, `steps()` and `results_step()` |
| Shipped notebook | Its three code cells, unmodified, in a real kernel (`nbclient`) in a fresh venv: cell 3 first stops with one line naming cell 1; cell 1 installs `RELEASE_REF` from GitHub and prints **Ready** (0.5.1, normalization 0.4.0); cell 2 prints its one-line note; cell 3 displays the app. With `google.colab` faked: cell 3 before cell 2 prints the one Drive line and opens the app; after cell 2 it opens without it. Cell 1 on a Python 3.10 kernel stops with the one "Python 3.11 or newer" line (on `a4154ad`). Re-run by the review on `9f61cb9` in a fresh venv (cell 3 alone, cell 1 twice, cell 2 outside Colab, cell 3; faked Colab: cell 1 adds the `zarr` extra, cell 3 without Drive prints the one line and opens the app), plus an interface that cannot load (one line naming the `ModuleNotFoundError`), a failed Drive mount (one line naming the `ValueError`) and an unexpected error in cell 3 (its full traceback) |

Test cases per Spec module: catalogue 376, derived design 80, discovery 17, encoding 58, Fov
image type 14, gate 9, lab links 11, no fallback 15, pin 16, publication 20, reader 330, reader
phases 1-3 287, reader refusal paths 8, reconcile 25, records 22, records goldens 76, refval
cross-check 203, resolve request 43, rules table 14, run aliases 15, run description 9,
RunInputs semantic 8, transitions 73, vendored missing 3. New since v0.5.0:
`test_spec_resolve_request` (PP-0), `test_spec_fov_image_type` (PP-1) and
`test_spec_lab_links` (PP-2, the lab-tool-links part of the section 2 "Provenance" row, which
ADR 0001 GS1 deferred from G1 to the Stage 2 gate). The cases removed since v0.5.0 are the
undescribed and legacy ones (PP-C, SWEEP-PP, PP-03; the P30 legacy case per Spec `cc9820f`).

**Not run (4 environment skips, outside the Spec modules):**

| Test | Reason |
|---|---|
| `tests/test_cli_log.py:166` | Case-sensitive file system: the case-only collision cannot be built |
| `tests/test_folder_rules.py:199` | Same |
| `tests/test_folder_rules.py:230` | Same |
| `tests/test_discovery.py:665` | Run as root: file modes are ignored, so an unreadable folder cannot be made |

These four behaviours are **not verified by this run**.

**Still the owner's:** the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`),
before tagging. P24, P27 and P31 stay brick outcomes for the Stage 2 gate.

## Gate G1 record: release candidate v0.5.0 (10 November 2026)

| | |
|---|---|
| Release candidate | Measured on `1e5390c` (branch `claude/release-0.5.0`: `main` at `bf733ee`, the v0.5.0 preparation `3b616a0`, `c74d717`, the first record `4437067`, the G1 gap tests `a6a0343`, the record `c675f13`, the P21/P29 fix `0a2e25b`, `5cc3b07`, the record `76e09c3`, then `0ea3254`, the merge of `main` at `8c573d6` (#254, #255, #257: the audit fixes listed below), `ba415de`, the record `43d1257`, then the final-review fix `fd7afd3` (below), and `1e5390c`, which points the notebook's `RELEASE_REF` at `fd7afd3`). The commit that updates this record changes only this file, so the code and tests are those of `1e5390c`. `git diff fd7afd3 1e5390c -- src pyproject.toml` is empty: the installed package is the one `RELEASE_REF` names. Earlier measurements: on `ba415de`, before the final review, 5105 passed and 1671 in the Spec modules; on `a6a0343` (5028 passed, 1660 in the Spec modules) P21 and P29 were not met, and `0a2e25b` fixes that source defect; on `5cc3b07`, before the merge of `main`, 5045 passed and 1671 in the Spec modules |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `1bed024e278d104ba4b8f63ae76c020fb2e3470d`. The G1 scope ruling (ADR 0001 GS1, conformance plan sections 4 and 5) was merged later as `cdc1841`, which changes only `docs/adr/0001-experiment-description-v1.md` and `docs/conformance-plan.md`, so the pinned files are unchanged. Fixtures tree `f61b1c2`, `experiment-v1.md` blob `b12678c`, `refval.py` blob `0ea8309`, `refrecords.py` blob `ef06a1e`, each also compared by hand with `git rev-parse 1bed024:<path>` in a fresh clone of the Spec: all four equal |
| Environment | Linux, Python 3.13.18, `pip install -e '.[dev,notebook,zarr]'` in a fresh venv (package version 0.5.0, numpy 2.5.4, tifffile 2026.11.8, ipywidgets 8.1.9, zarr 3.4.2, pytest 9.2.0, normalization 0.3.4); run as root on a case-sensitive file system |
| Commands | `python -m pytest -q -p no:cacheprovider -rsxX --junitxml=… tests/` (the whole suite, with a per-test JUnit report), and `python tools/check.py` (Ruff, Ruff format, pytest over `tests/`, code rules) |
| Whole suite | 5119 collected: 5115 passed, 4 skipped (not run, below), 0 failed, 0 xfailed (the 10 more than on `ba415de` are `tests/test_notebook_final_review.py`; the 60 more on `ba415de` than on `5cc3b07` are the tests of #254, #255 and #257) |
| Spec modules (`tests/test_spec_*.py`) | 1671 passed, **0 skipped, 0 xfailed, 0 failed**, from all 21 modules of `tests/spec_gate.py` `EXPECTED_MODULES` |
| `tools/check.py` (on `1e5390c`) | Ruff clean, Ruff format 416 files already formatted, pytest 5115 passed and 4 skipped, code rules passed (exit status 0) |

**How "no skips" was checked for the Spec modules.** (1) The JUnit report has 1671 test cases
from `test_spec_*` modules, every one passed: none has a `skipped` (or xfail) element. (2) The
`-rsxX` summary of the run lists exactly the four skips below, none in a Spec module, and no
xfail or xpass. (3) All 21 modules of `EXPECTED_MODULES` have test cases in the report
(catalogue 376, derived design 81, discovery 22, encoding 58, gate 9, no fallback 15, pin 16,
publication 20, reader 330, reader phases 1-3 287, reader refusal paths 8, reconcile 25,
records 22, records goldens 76, refval cross-check 203, rules table 14, run aliases 16, run
description 9, RunInputs semantic 8, transitions 73, vendored missing 3), and the gate's
collection check (a deleted, emptied or skipped Spec module stops the run) did not fire.
(4) The gate itself (`tests/spec_gate.py`) turns a skip or xfail in those modules into a
failure, and its own tests (`test_spec_gate.py`, 9) passed.

**Reference validator.** `test_spec_refval_crosscheck.py` (203 passed) compares the reader with
the vendored `refval.py` on every fixture; `test_spec_records_goldens.py` (76 passed) compares
`read_records` with the vendored `refrecords.py` on every records golden; the transitions oracle
(`test_spec_transitions.py::test_the_oracle_agrees_on_every_ordered_pair`) and the derived-CSV
oracle (`test_spec_derived_design.py`) passed.

### Not run (4 environment skips, outside the Spec modules)

| Test | Reason |
|---|---|
| `tests/test_cli_log.py:165` (`test_the_experiment_folder_in_another_case_is_refused`) | The file system tells names apart by case, so the case-only collision cannot be built |
| `tests/test_folder_rules.py:201` (`test_the_masks_folder_spelled_in_another_case_is_the_same_folder`) | Same: case-sensitive file system |
| `tests/test_folder_rules.py:229` (`test_output_folder_in_the_experiment_spelled_in_another_case`) | Same: case-sensitive file system |
| `tests/test_discovery.py:665` (`test_unreadable_folder_is_an_error`) | Run as root: file modes are ignored, so an unreadable folder cannot be made |

These four behaviours are **not verified by this run**.

### Final-review fixes (`fd7afd3`), since the measurement on `ba415de`

Found by the final adversarial review of the candidate, by driving the notebook headless; each
has regression tests in `tests/test_notebook_final_review.py` (10 tests, 8 of which fail on
`ba415de`), all passed in this run. No Spec module and no Spec pin changes.

- **A header refusal lifted by an answer about another cell.** Tagging any channel of any folder
  recomputed every label's `header_names` from every saved tag, so after images were rewritten
  with other header names the `R_HEADER_CONTRADICTION` of folders the user had not tagged again
  vanished, the save published it and the run wrote the table. Now a tag confirms the header
  name of the cell tagged and nothing else (`channel_answers.synced`); the refusal stays until
  the channel it names is tagged again.
- **A "same way?" kept for other folders or another layout in a draft.** With nothing published,
  the date saved in `morphobricks.draft.json` was kept when a folder joined or left the
  replicate, and when a tag or an image type changed after it, and was then published as the
  user's confirmation. Now it is asked again (`published_answers.resumed`, and `reasked` with or
  without a published file); a replicate brought back to the layout it was answered for keeps
  its answer.

### Fixes merged from `main` in `0ea3254` (measured first on `ba415de`)

Each with its own tests, all passed in this run; none changes a Spec module or the Spec pin.

- **Audit batches 33 and 34a (#254):** what is published is what was answered, of the image
  checked. A block's saved tags are exactly those shown; a unit tagging one label twice is
  refused (`E_DUPLICATE_CHANNEL_IN_UNIT`); an unanswered image type is an open question
  (`unit_image_type_unanswered`); `publish_draft` requires each unit's channel count
  (`unit_channels_stale`, `unit_channel_count_unknown`); the notebook's folder check binds each
  header to its file's fingerprint (`bind_headers=True`, beside the P21/P29 `with_description`),
  and pictures, mask evidence and the save are of that revision; records that the records reader
  would refuse are never written (`R_RECORDS_FILE_INVALID`).
- **Audit batch 34b (#255):** *Confirm these axes* is offered only while a preview of exactly
  the offered roles is shown; the reopen reconciles with the folder check's header evidence
  (channel count, raw header names, the RGB flag), so a header rewritten under the same files is
  a channel change, not "nothing changed"; the axis preview is bound with the same header
  fingerprints; non-finite pixels are no longer counted as crop detail.
- **Pre-release follow-ups (#257):** "prepared and imaged the same way?" is asked again only for
  a replicate whose declared layout changes against the published one (experiment-v1 §10),
  every other `confirmed_on` kept byte for byte (§4.4a); header contradictions are the run's
  `R_HEADER_CONTRADICTION`, shown at once; *Check and save* runs publication's transition checks
  (`R_CONFIRMED_ON_CHANGED`, `R_CONFIRMED_ID_CHANGED`, `R_USED_ID_*`); `describe` reads the
  headers (no pixel) when it compares a published description; a unit's channel count comes from
  every image of the unit.

### Physical scenarios P01-P35 (conformance plan section 3)

"Passed" means every test named passed in this run, on the fixtures the plan names (ADR 0001
GS1: a scenario that names fixtures is shown on those fixtures; further fixtures are listed as
"also"). Where the required outcome is not shown on the named fixture, the row says so.

| # | Result | Tests (module: test functions) |
|---|---|---|
| P01 | Passed | `test_physical_check`: `test_p01_an_image_with_another_channel_order_is_not_homogeneous` (`v01`) |
| P02 | Passed | `test_physical_check`: `test_p02_an_image_with_one_channel_is_not_homogeneous_not_a_count_mismatch` (`v01`) |
| P03 | Passed | `test_physical_check`: `test_p03_no_case_folding_and_no_similarity` (`v11`, 2 cases) |
| P04 | Lifted at Stage 3 (Spec roadmap S3.3; owner decision of 11 November 2026) | `test_spec_run_description`: `test_p04_lifted_at_stage_3_different_channel_lists_are_processed` (`v04`, `v05`, `v06`, `v17`: processed, schema version 5), `test_p04_units_of_different_image_types_are_still_refused_naming_the_units` (`v29`, kept refused); `test_heterogeneous_refusal_first` (10, `v29`); `test_stage3_channels` (the conformance plan §4 "Histogram table v5" row on `v13`, `v04`, `v05`, `v06`, `v17` and an ID with `_`; the `v05` and `v17` channel cases (GS2); the owner's extra-stain case) |
| P05 | Passed | `test_spec_run_description`: `test_p05_binary_mask_with_values_0_to_5_is_refused_by_the_mask_step_not_the_run`, `test_p05_an_instances_mask_holding_only_0_and_1_is_accepted` (`v08`) |
| P06 | Passed | `test_physical_check`: `test_p06_swapped_fluorophores_in_unnamed_units_pass_and_each_unit_needs_its_own_look` (`v12` with a second unnamed unit, DrugA/rep1, of the same shape; DrugA's two planes stored the other way round): no issue, the physical report equals that of the unswapped folder, the two units share one layout group that is **not** batch-confirmable (Q3), and `channel_strip` shows each unit's own planes (labels `C0`, `C1`, no name made up); `test_spec_run_aliases`: `test_p06_two_unnamed_units_with_swapped_fluorophores_run_unrefused_on_the_confirmation`: the run is written with no issue, its `experiment_description` entry equals the unswapped run's, and every image of both units is listed under `images_without_header_channel_names` (`none`, positions 0, 1). Also `test_p26_images_without_header_names_need_no_evidence_v12`, `test_an_image_with_names_when_the_channel_has_none_contradicts` (`v12`) |
| P07 | Passed | `test_spec_reconcile`: `test_p07_a_new_technical_repeat_is_pending_and_reopens_only_its_repeat` (`v13`), `test_p07_after_the_user_assigns_the_unit_and_confirms_the_new_date_is_accepted` (`v06`) |
| P08 | Passed | `test_spec_reconcile`: `test_p08_a_renamed_folder_is_removed_plus_new_and_never_paired`, `test_p08_the_removal_is_one_grouped_question_and_publishes_only_when_answered` (`v03`) |
| P09 | Passed | `test_description_file`: `test_p09_a_symlinked_description_is_refused_by_the_reader`, `test_p09_a_dangling_symlink_is_refused_not_missing`, `test_p09_publication_refuses_a_symlink_and_neither_follows_nor_replaces_it` (`v01`) |
| P10 | Passed | `test_physical_check`: `test_p10_an_undeclared_mask_type_is_refused_and_a_declared_empty_one_is_valid` (`v07`) |
| P11 | Passed | `test_spec_run_description`: `test_p11_masks_for_none_some_then_all_images_are_valid_and_completeness_is_recorded` (`v09`) |
| P12 | Passed | `test_physical_check`: `test_p12_a_declared_unit_with_every_image_excluded_is_not_found` (`v01`) |
| P13 | Passed | `test_physical_check`: `test_p13_rgb_units_declared_rgb_match_the_header_and_are_header_verified` (`v28`), `test_a_format_without_a_colour_interpretation_is_recorded_as_not_header_verified` |
| P14 | Passed | `test_spec_run_inputs_semantic`: `test_p14_a_draft_is_never_read`, `test_p14_a_published_file_with_an_unconfirmed_repeat_is_refused`, `test_p14_a_description_changed_since_the_run_is_refused` (`v01`) |
| P15 | Passed | `test_spec_reconcile`: `test_p15_new_fovs_in_an_existing_unit_keep_the_confirmation_and_its_date` (`v13`), `test_p15_a_changed_channel_list_reopens_with_the_date_kept` (`v01`) |
| P16 | Passed | `test_spec_publication`: `test_p16_a_changed_id_is_refused_and_t02_also_drops_a_used_id`, `test_p16_t01_is_accepted_only_with_a_recorded_reconfirmation`, `test_p16_a_display_name_change_is_accepted_and_invalidates_nothing` (`v01`, `t01`, `t02`, `v16`) |
| P17 | Passed | `test_spec_publication`: `test_p17_a_second_draft_from_the_same_base_is_refused_and_not_merged` (`v01`, `v21`, `v16`; includes re-deriving B from A's file) |
| P18 | Passed | `test_spec_publication`: `test_p18_publishing_over_nothing_with_the_absent_base_is_accepted`, `test_p18_another_file_appears_before_publication`, `test_p18_a_draft_without_a_usable_base_is_refused_and_nothing_is_published` (8 cases) |
| P19 | Passed | `test_spec_publication`: `test_p19_a_retired_id_declared_again_is_refused`, `test_p19_also_when_the_returning_folder_is_the_one_the_retired_id_had` (`v25`, `t03`) |
| P20 | Passed | `test_spec_publication`: `test_p20_a_dropped_used_id_is_refused` (`v25`, `t04`), `test_p20_removing_the_last_member_of_a_condition_needs_the_recorded_confirmation` (on `v01`); `test_spec_records`: `test_p35_v25_is_what_removing_the_last_members_of_drug_a_from_v01_publishes` (the accepted removal publishes `v25` byte for byte, DrugA kept in `used_ids`) |
| P21 | Passed | `test_spec_discovery` on `v01` published with a decomposed folder `CTRL/Cafe\u0301` added: `test_p21_a_run_with_published_v01_refuses_a_decomposed_folder` (`run_experiment` refuses with `R_FOLDER_NOT_NFC` naming `CTRL/Cafe\u0301`, beside `R_UNIT_NOT_DECLARED`; nothing written, nothing renamed, no composed twin), `test_p21_the_mask_step_refuses_a_decomposed_experiment_folder`, `test_p21_the_command_line_check_and_run_refuse_a_decomposed_folder`, `test_p21_the_command_line_describe_refuses_a_decomposed_folder`; `test_notebook_name_refusals`: `test_p21_the_described_folder_check_refuses_a_decomposed_folder`, `test_p21_the_v0_4_folder_check_with_a_published_description_refuses_too`, `test_p21_p29_a_refused_name_blocks_check_and_save`. Without a description: `test_p21_p29_an_undescribed_run_of_the_same_trees_is_as_in_v0_4`, `test_p21_p29_the_mask_step_without_a_description_is_as_in_v0_4`, `test_p21_p29_the_command_line_check_without_a_description_is_as_in_v0_4`, `test_p21_p29_without_a_description_the_folder_check_is_as_in_v0_4`. Also the 4 synthetic-tree `test_p21_*` of `preflight(..., with_description=True)`. Fixed in `0a2e25b` (on `a6a0343` the run gave only `R_UNIT_NOT_DECLARED`): each of these fails on `c675f13` except the four without a description |
| P22 | Passed | `test_spec_publication`: `test_p22_confirmed_on_stays_byte_for_byte_through_an_unrelated_publication`, `test_p22_a_new_date_on_an_unchanged_repeat_is_refused` (`t05`), `test_p22_after_a_reopening_and_a_new_confirmation_the_new_date_is_accepted` (`v01`) |
| P23 | Passed | `test_physical_check`: `test_p23_a_unit_declared_rgb_whose_images_are_two_channel_grayscale` (`v28`), `test_p23_an_rgb_tiff_in_a_unit_that_does_not_declare_it` (`v01`), `test_p23_pixels_that_look_like_rgb_are_never_examined` |
| P24 | Deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | The outcome is a brick's (provider manifest `rgb_support`). Preprocessing's own parts passed: the `A_RGB_NOT_SUPPORTED` class (`test_a_error_classes`) and the section 2 "RGB" row (below) |
| P25 | Passed | `test_spec_run_inputs_semantic`: `test_p25_each_fov_carries_the_source_label_and_the_added_repeat_group` (`v03`, `v30`), `test_p25_in_v30_grouping_by_the_source_label_would_merge_different_repeats` |
| P26 | Passed | `test_spec_run_aliases` (9 `test_p26_*`), `test_physical_check` (`test_p26_*`, 2 functions), `test_spec_discovery` (`test_p26_the_header_names_are_recorded_as_read_untrimmed`, `test_p26_the_manifest_records_the_header_name_as_read`): 19 cases (`v11`, `v31`, `v12`) |
| P27 | Deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | The outcome is a brick's (per-request `binary_mask_policy`). Preprocessing's own parts passed: `A_MASK_NOT_INSTANCES` (`test_a_error_classes`) and the section 2 "Mask fields" row (`i111`, `i112`, below) |
| P28 | Passed | `test_spec_run_description`: `test_p28_each_new_batch_is_not_yet_checked_until_the_mask_step_has_read_it` (`v08`, with the 0-5 binary batch); `test_spec_run_inputs_semantic`: `test_p28_a_mask_file_not_yet_checked_is_refused_when_read_until_the_step_checked_it` (`v08`), `test_p28_on_v09_each_batch_of_masks_is_unchecked_until_the_mask_step_reads_it` (`v09`: three batches, each `not yet checked` and `A_MASK_UNCHECKED` until the mask step reads it, earlier batches stay `checked`) |
| P29 | Passed | `test_spec_discovery` on `v07` published with mask folders `NA`, ` cells` and `Cafe\u0301` beside `nuclei` and `cells`: `test_p29_a_run_with_published_v07_refuses_the_mask_type_names` (`run_experiment` refuses with `R_MASK_TYPE_NAME_INVALID` naming ` cells`, `NA` and `R_FOLDER_NOT_NFC` naming `Cafe\u0301`, beside `R_MASK_TYPE_NOT_DECLARED`; nothing renamed), `test_p29_the_mask_step_refuses_the_names_with_a_published_description` (the step is not ready), `test_p29_the_command_line_check_and_masks_refuse_the_mask_type_names` (no `mask_relationships.json`); `test_notebook_name_refusals`: `test_p29_the_described_folder_check_refuses_the_mask_type_names`, `test_p29_pairing_the_masks_again_keeps_the_refusal`, `test_p21_p29_a_refused_name_blocks_check_and_save` (no `morphobricks.toml` is published, so the names never reach `E_ID_TEXT`). Without a description: the four `test_p21_p29_*_as_in_v0_4` above. Also the 5 synthetic-tree `test_p29_*`. Fixed in `0a2e25b` (on `a6a0343` the run gave only `R_MASK_TYPE_NOT_DECLARED`); the new tests fail on `c675f13` except those without a description |
| P30 | Passed | `test_spec_derived_design`: `test_p30_the_derived_file_of_migrated_legacy_answers_differs_only_in_the_earlier_date` (`v13` tree, 2 cases): the `v13` legacy file migrated, answered with the proposed IDs and derived again is the legacy file byte for byte (and the golden); with `rep1` rows dated 2026-10-01 and 2026-10-15, the repeat takes 2026-10-15, the note lists both dates, and the derived file differs from the legacy file in one line only, the CTRL/rep1 date (the one-date groups `rep2`, `rep3` are byte-identical); under a frozen clock no clock is read. Also `test_draft`: `test_p30_a_group_with_two_dates_takes_the_latest_and_a_note_lists_both`, `test_a_confirmed_group_without_any_date_stays_open_and_takes_no_clock_date`. The answers state each unit's image type ("channels"): since audit batch 33 an unanswered image type is an open question (`unit_image_type_unanswered`), so the test answers it, as the merge `0ea3254` records **Amended after this run** (10 November 2026, re-pin to Spec `cc9820f`, ADR 0002 AR10 (9)): the legacy-CSV case was removed from P30; the test is now `test_p30_v13_derived_twice_with_a_clock_moved_by_a_day_equals_the_golden` and the migration tests named here are deleted. This row records the run on `1bed024`. |
| P31 | Deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | The outcome is MorphoCoverage's (prefill, confirmation). Preprocessing's own parts passed: `v27` valid with no warning, and editing `target` or `treatment_key` of `v27` changes no digest and no derived row (section 2 rows below) |
| P32 | Passed | `test_draft`: `test_p32_forbidden_folders_get_no_proposal_and_nothing_is_adopted`, `test_p32_ordinary_folders_are_proposed_as_their_labels`; `test_spec_derived_design`: golden `v33`, `v34` and `test_the_file_names_folders_never_ids` |
| P33 | Passed | `test_spec_reconcile`: `test_p33_a_a_renamed_condition_folder_is_not_attached_to_the_old_id`, `test_p33_b_the_statement_keeps_the_id_moves_the_folder_and_reopens_the_repeats`, `test_p33_c_the_old_folder_removal_needs_its_confirmation_and_the_id_stays_used` (`v33`; (a) asserts that the hand-made attachment is `t12` and gives exactly `R_CONFIRMED_ID_CHANGED`); `t10`, `t11`, `t12` against their predecessors in `test_spec_transitions`; `test_condition_folder_reopens` (2) |
| P34 | Passed | On `v01` (`test_spec_records`): `test_p34_v01_one_changed_count_appends_one_line_and_keeps_every_confirmed_on` (one `image_count_changed` line with the section 4.6 keys, old and new counts and `recorded_on`; the published file differs from `v01` in that one `image_count` line, so no repeat reopens and every `confirmed_on` is byte-identical), `test_p34_v01_a_removal_and_count_changes_write_removed_then_one_line_per_member` (RR3: the `removed` line, then one count line per remaining member, `rep1` keeps its date). Also on `v06`, `v13`: `test_a_changed_image_count_writes_the_old_and_new_counts_with_recorded_on`, `test_several_changed_members_are_written_in_condition_then_repeat_order`, `test_an_image_count_change_needs_a_date_and_writes_nothing_without_one`, `test_a_removal_and_a_count_change_in_one_publication_write_both_in_order` |
| P35 | Passed | On `v25` and `t07` (`test_spec_records`): `test_p35_t07_is_what_a_confirmed_removal_from_v01_publishes` ((a): the confirmed removal of DrugA/rep2 on 2026-11-07 publishes `t07` byte for byte, with the `reconfirmation` lines and one `unit` line), `test_p35_t07_without_the_recorded_removal_is_refused_and_writes_nothing` (`R_CONFIRMED_ID_CHANGED`, nothing written), `test_p35_v25_is_what_removing_the_last_members_of_drug_a_from_v01_publishes` ((b), (c) condition: the `condition` line then each `unit` line, the file is `v25` byte for byte), `test_p35_on_the_v25_base_a_removed_repeat_keeps_every_retired_id` ((c) repeat on the `v25` base: the `repeat` line then its `unit` line; `used_ids` unchanged, DrugA and `rep2` kept), `test_p35_on_the_v25_base_an_unconfirmed_removal_writes_nothing`. (c) technical repeat on `v06` (`v25` has only `single`): `test_a_removed_technical_repeat_names_its_id_and_folder_then_its_unit`. Also `test_a_removed_unit_writes_one_unit_record_naming_all_six_keys`, `test_a_removed_repeat_writes_the_repeat_then_each_of_its_units`, `test_a_removed_condition_writes_the_condition_then_each_of_its_units`, `test_a_dropped_unit_without_a_removal_is_not_published`, `test_nothing_is_written_when_publication_is_refused` |

### Golden CSV comparisons (conformance plan section 2, "Derived CSV")

`tests/test_spec_derived_design.py`, 81 passed (the two P30 cases are in the P30 row):

- `test_the_golden_files_are_the_three_the_catalogue_lists`: `fixtures/expected/` holds exactly
  `v13`, `v33`, `v34`;
- `test_the_derived_file_equals_the_golden_file_byte_for_byte`: `v13`, `v33`, `v34`, byte for byte;
- `test_the_derived_file_equals_the_oracles_on_every_valid_fixture` and
  `test_the_derived_file_is_read_back_by_the_strict_parser`: every valid fixture, against
  `refval.derive_csv` and through `parse_design_bytes`;
- `test_the_file_names_folders_never_ids`: `v33` carries the folder label `control`, never `ctrl`.

Legacy parity with the `v0.4.0` tag (`tests/test_parity_v0_4_0.py`, 24 passed, the tag's `src`
run in a child Python): `plane_histograms.csv` and `experiment_design.csv` byte-identical,
identities and manifest entries equal, a v0.4.0 output folder reused with zero rows recomputed,
and the derived design equal to the bytes v0.4.0 wrote. The goldens for the other valid
fixtures are "to be added" in the Spec (conformance plan section 2); the oracle comparison covers
them meanwhile.

### Notebook items (roadmap Gate G1; Stage 1 design section 5, items a, b, d)

All headless (ipywidgets driven by `click()` and `.value`) and in a real kernel; all passed.

| Item | Tests |
|---|---|
| (a) The notebook starts from raw folders | `test_notebook_check_save` (14): from a folder tree only, every answer, one click publishes `morphobricks.toml` and only then writes `experiment_design.csv` (`test_the_csv_is_written_only_at_save`, `test_save_says_saved_and_enables_run`); `test_notebook_stepper` (13); `test_notebook_description` (25); `test_notebook_channels` (30); `test_notebook_masks_screen` (9); `test_preview` (22); `test_notebook_file` (6, including `test_notebook_runs_in_a_kernel`) |
| (b) The confirmed file reloads and reconciles | `test_notebook_check_save`: `test_reopening_with_nothing_changed_folds_every_screen`, `test_a_folder_that_joins_a_replicate_asks_same_way_again_for_it_only`, `test_a_removed_folder_needs_yes_remove_before_saving` (writes the `removed` record), `test_the_draft_carries_the_pairing_across_a_reopen`; `test_notebook_row_fold` (6); `test_notebook_tag_like` (6); `test_notebook_stepper`: `test_a_reopened_experiment_opens_on_the_axes_its_only_open_step`, `test_a_changed_reopen_turns_the_affected_steps_orange` |
| (c) Legacy exports, identities and caches preserved | `test_parity_v0_4_0` (24, above); `test_notebook_check_save::test_without_describe_the_v04_cards_stay` |
| (d) Heterogeneous refusal explicit and tested | Stage 3: only units of different image types are refused (`v29`): `test_heterogeneous_refusal_first` (10, including `test_the_check_and_save_list_leads_with_the_layout_refusal` and `test_v29_reports_nothing_else_of_preflight_discovery_masks_or_exclusions`); different channel lists are processed: P04 above |
| Shipped notebook install | `test_notebook_file::test_remote_install_is_pinned_to_one_exact_commit`, `test_version_metadata_matches_labconstrictor_index`; `test_notebook_setup` (18, including `test_setup_installs_missing_package_from_the_exact_commit`) |

**Colab and JupyterLab browser check: owner, before tagging.** The browser smoke check of
`docs/developer/colab-release-check.md` (a fresh Google Colab runtime and JupyterLab/LabConstrictor) was not
run for this record: headless tests cannot show that a browser renders the widgets.

### Section 2 rows (conformance plan section 2)

The `confirmed_on` row, and the rows that ADR 0001 GS1 keeps in G1 on the subjects of the
deferred items, each from this run. The other section 2 rows run in the Spec modules above (all
passed, none skipped); they were not re-audited row by row for this update.

| Row | Result | Tests |
|---|---|---|
| `confirmed_on` | Passed | `i98` is `E_MISSING_FIELD` (`test_spec_reader`); `test_description_write`: `test_a_frozen_clock_moved_by_a_day_writes_identical_bytes_for_an_unchanged_model`: with `date` and `datetime` frozen in the `datetime` module and every package module that imports them (`tests/frozen_clock.py`), on 2026-11-09 and then 2026-11-10, the canonical bytes of every valid fixture are identical, the canonical writer reads the clock 0 times, and republishing `v01` the next day leaves `morphobricks.toml` byte-identical with no record written |
| RGB | Passed | `test_spec_reader`: `v28`, `v29` accepted; `i100`-`i106`, `i119` give exactly their codes, each with a table path and the value; `test_spec_refval_crosscheck` agrees on all of them; `test_description_write`: round trip, idempotence and section 9.1 layout of `v28`, `v29` |
| Mask fields | Passed | `test_spec_reader` and `test_spec_refval_crosscheck`: `i111` (`E_ENUM`), `i112` (`E_FORBIDDEN_FIELD`) |
| Descriptive keys, Section digests | Passed | `v27` accepted with no warning (`test_spec_reader`); `test_description_write`: `test_editing_only_target_or_treatment_key_of_v27_changes_no_digest_and_no_grouping` (new: the edited `v27` is valid, all four digests equal, the derived design rows equal), `test_a_display_name_target_or_treatment_key_changes_no_digest` (`v16`, `v21` against `v01`) |
| Provenance | `i99` passed; lab-tool links deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | `i99` is `E_FORBIDDEN_FIELD` (`test_spec_reader`, `test_spec_refval_crosscheck`). Preprocessing has no lab-tool input yet |

### Against the conformance plan

Gate G1 scope, ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`): P24, P27, P31 and the lab-tool-links
part of the section 2 "Provenance" row are deferred to the Stage 2 gate per ADR 0001 GS1
(MorphoBricks-Spec `cdc1841`); nothing else is deferred. Against that scope this run shows:

- P01-P23, P25, P26, P28-P30, P33-P35 passed on the fixtures the plan names. P32
  passed on trees with the `v33` and `v34` folders and on the `v33`, `v34` goldens. The section 2
  rows in the table above passed (Provenance: its `i99` part).
- P21 and P29, not met when measured on `a6a0343` (their codes came only from
  `preflight(..., with_description=True)`, which no production caller passed), are met on `v01`
  and `v07` since `0a2e25b`: the run, the mask step, the command line (`check`, `run`, `masks`,
  `describe`) and the notebook's folder check refuse the names whenever a description is in use
  (owner decision Q1), and *Check and save* does not publish while one is refused. Without a
  published description the run, mask step and check are unchanged: the same trees run without
  a description give byte-identical `plane_histograms.csv`, `mask_relationships.json`,
  `experiment_design.csv` and reports on `c675f13` and `5cc3b07`, the manifests differing only in
  `written_at` (and so the reports in the manifest's SHA-256); `test_parity_v0_4_0` (24) passed.
  The command line's `describe` now refuses a decomposed folder (exit status 1) where it drafted it
  before: it drafts a description, so section 3.3 applies.
- The Colab and JupyterLab browser check is the owner's, before tagging.

So this record does not by itself declare any reader conforming; deciding Gate G1 is the owner's.

## Run of 8 November 2026 (Stage 1, PR 17)

Kept as it was run. Issue #235: this section had been relabelled to later Spec pins (`2975e0e`,
`c8f6852`, `1bed024`) without a new run. The record was written in commit `7418da1`, whose
`tests/spec_fixtures/PIN.toml` and the record's own first text both name `b197ac1`, so that is
the pin restored here. The run on the current pin is the G1 record above.

| | |
|---|---|
| Base commit | `68b2a4b` (`origin/main`, merge of PR 211); the run included the changes of PR 17 |
| Spec pin | MorphoBricks-Spec `b197ac1` (`tests/spec_fixtures/PIN.toml` of that commit) |
| Command | `python tools/check.py` (Ruff, Ruff format, then `pytest -q` over the whole `tests/` folder), then `python tools/check.py --rules` |
| Whole suite | 4324 passed, 4 skipped, 0 failed (301 s) |
| Spec modules (`tests/test_spec_*.py`) | 1535 passed, 0 skipped, 0 failed (the Spec gate fails a skip or xfail there) |
| Code rules | passed, no baseline entry grew |

The 4 skips are outside the Spec modules, each an environment limit of the machine that ran:

- `tests/test_cli_log.py:165`, `tests/test_folder_rules.py:201`, `tests/test_folder_rules.py:229`:
  the file system tells names apart by case, so the case-only collision cannot be built;
- `tests/test_discovery.py:665`: the run had permissions that ignore file modes (root).

These four behaviours were therefore **not verified by that run**. Not covered by it: the Spec's
golden CSVs and the notebook items (PRs 13 to 16), and an end-to-end publication through the
command line (`describe --publish` publishes nothing from a draft of folders).
