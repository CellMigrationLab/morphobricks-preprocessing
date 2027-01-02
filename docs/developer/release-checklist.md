# Release checklist

The one list of what must be done and recorded before a version of preprocessing is tagged.
Every item is mandatory unless it says otherwise. A failure blocks the tag, even when every
automated test passes. Record each result (date, commit, what passed, what failed with its
issue number, what was not run and why) in the release pull request; never record a check that
was not performed as passed.

The detailed procedures are kept on their own pages:
[colab-release-check.md](colab-release-check.md) (the notebook, click by click) and
[testing/cellpose-stepper-human-test.md](testing/cellpose-stepper-human-test.md) (the Cellpose
segmentation widget on a GPU). Evidence goes to [conformance.md](conformance.md) and
[benchmarks.md](benchmarks.md), not here.

## 1. Prepare the release pull request

- [ ] One pull request against `main`, labelled `release`, so that its CI is a release run.
- [ ] `CHANGELOG.md`: a concise entry for the version: user-visible changes, compatibility and
      file-format changes, scientific changes and major fixes, each linking its pull request.
      Older entries stay as they are.
- [ ] The version in `pyproject.toml` and the package, and the release wording of the README
      and `docs/usage.md` (the tagged installation command). Remove the marks "in the next release"
      from the user pages (`grep -rni "in the next release" docs`).
- [ ] **Dependency pins:** the `morphobricks-normalization` pin is the tag (or the commit) the
      release was tested with, and every other pin is unchanged unless the release says why.
- [ ] **Row values (#837):** `tests/test_row_values.py` passes with its stored reference. If the
      reference changed since the last release, `ROW_VALUES_SINCE` (`versions.py`) is the version of
      this release, so rows of earlier versions are recomputed; otherwise it stays as it is.
      `NORMALIZATION_TESTED` is the pinned normalization.
- [ ] **Spec pins:** `tests/spec_fixtures/PIN.toml` and `tools/gates.PIN` name verified
      MorphoBricks-Spec commits, updated only through the Spec's vendoring tools (never by
      editing vendored files).

## CI and notebook pins

- [ ] **The notebook pins move only in the release pull request.** A pull request never
      re-pins `RELEASE_REF`. The release pull request moves the `RELEASE_REF` of every pinned
      notebook (`PINNED_NOTEBOOKS` in `tests/test_notebook_cellpose.py`) with two commits:
      commit A is the release preparation (the code); commit B only points `RELEASE_REF` at A
      and records A's call in `RELEASE_CALLS` of `tests/test_notebook_file.py`, so the code the
      notebooks run at `HEAD` is A's.
- [ ] **One commit for everything that names the release:** the tag, the notebooks'
      `RELEASE_REF` and the README (issue #597).
- [ ] **The release run passes.** A pull request and a push to `main` run the minimal gates
      (`lint`, `wheel-identity`, one test job on Ubuntu with Python 3.13). A release run (the
      `release` label, a manual *Run workflow*, or a pushed `v*` tag; `.github/workflows/ci.yml`)
      runs the full matrix (Ubuntu, Windows and macOS with Python 3.11 and 3.13) with
      `MORPHOBRICKS_RELEASE_RUN=1`. There the freshness test
      `test_release_only_the_preprocessing_pin_is_a_commit_with_this_code` runs and must pass;
      a missing Git history fails it. Locally, `python tools/check.py --release` runs the same.
      A release run is never cancelled by a newer push.

## 2. Automated checks

- [ ] `python tools/check.py --release`: Ruff, formatting, the whole test suite and the code
      rules against their baseline.
- [ ] The ADR 0014 gates on Python 3.11, including `--check-against origin/main` and the
      route-equivalence tests (see [development.md](development.md#adr-0014-gates-one-core-one-orchestration-thin-routes)).
- [ ] **Spec conformance:** the `tests/test_spec_*.py` modules pass with no skip and no xfail;
      record the run in [conformance.md](conformance.md) with every skip elsewhere listed as
      *not run*, with its reason.
- [ ] **Documentation:** `python -I tools/gates/documentation.py --audit`, the documentation
      example tests (`tests/test_usage.py`, `tests/test_python_docs.py` and the task-page
      tests) and the link tests (`tests/test_doc_links.py`, including the paths other
      repositories use).
- [ ] **Optional dependencies:** the tests that need an optional extra (`zarr`, `he-mask`,
      Cellpose) were run in an environment that has it, or are listed as not run.

## 3. Notebooks in a browser

The tests run the notebooks in a real kernel but cannot show that a browser draws the widgets
and reacts to clicks.

- [ ] **Colab:** the whole of [colab-release-check.md](colab-release-check.md) (sections A to
      D) in a fresh Google Colab runtime, from the release pull request's notebook.
- [ ] **JupyterLab or LabConstrictor:** section E of the same page.
- [ ] **The HTML report:** in both environments, the run's **Open the report in a new tab**
      link opens `report.html`, and the report also opens from the output folder.
- [ ] **Cellpose on a GPU:** [the Cellpose widget test](testing/cellpose-stepper-human-test.md)
      on a GPU runtime, with `RELEASE_REF` at the release commit instead of the pull request
      branch it was written for.

## 4. Tag and record

- [ ] Write the results of sections 2 and 3 in the release pull request, then merge it.
- [ ] Tag the merged commit (`v<version>`); the tag's CI run passes.
- [ ] Add the release record to [conformance.md](conformance.md): what ran, what was skipped
      and why, and any outstanding problem with its issue.
