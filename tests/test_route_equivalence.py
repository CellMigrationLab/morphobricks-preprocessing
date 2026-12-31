"""MorphoBricks-Spec ADR 0014 S6/G10: every route gives the same outputs and the same refusals.

One experiment is described and preprocessed through each documented route, from the raw folder:
Python (``scan_dataset``, ``register_dataset``, ``validate_dataset``, ``preprocess_dataset``), the
command line (``describe --publish``, ``check``, ``run``) and the notebook, driven by its own
cards and buttons as a user clicks them (*Check folder*, the axis roles, *Channels*, *Design*,
*Check and save*, *Compute histograms*). The notebook's folder check and its *Check and save*
go through the same orchestration as Python's (``dataset_check.check_folder`` and the
description service, ``description_service``). Every file each route wrote is compared by the
Spec's rules: the tables (values, dtypes, missingness), the description and
``experiment_design.csv``, the records and the reports must be identical once the volatile
fields (timestamps, durations, absolute paths) are removed. An undescribed folder is refused
with the same code on each route. A new route is added here, or the gate refuses it.

Strict (per-acquisition) answers, which only Python and the notebook can give today, are compared
the same way between those two routes.

The run's settings go through one resolver on every route (``run_request.resolve_run_request``):
the same partial settings file, given to ``preprocess_dataset(settings=...)``, to ``run
--settings`` and to the notebook's *Load settings*, gives the same outputs, and a key it does
not name keeps the earlier run's value (owner decision 10 of 7 December 2026).

Before the SHA-256 of ``run_manifest.json`` is masked, each route's own manifest is hashed and
every reference to it checked (``manifest_digests.checked_manifest_digest``, review bm B1): a
wrong or missing digest fails, it is never masked away.

The notebook dates every confirmation the day of the click (never a typed date), so the other
routes state that same day.
"""

from __future__ import annotations

import re
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

import morphobricks_preprocessing as mp
from channel_images import write_channels
from manifest_digests import RECORDS, checked_manifest_digest, record_digest_pattern
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.run_request import DEFAULT, GIVEN, RECORDED, resolve_run_request
from morphobricks_preprocessing.settings import load_settings
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import experiment, fast

# The Spec's shared helpers, vendored with the ADR 0014 gates (tools/gates.PIN).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "gates"))

from equivalence import (  # noqa: E402
    VOLATILE_KEYS,
    Refusal,
    Volatile,
    assert_routes_identical,
    assert_same_refusal,
    cli_refusal,
    read_output,
    value_differences,
)

VOLATILE = Volatile(
    # The report's hash of run_manifest.json: that file holds the run's own times and absolute
    # paths (masked when the manifest itself is compared). It is the only digest that differs
    # between routes (checked by removing the pattern); every other *_sha256 is compared. Each
    # route's references to it are checked against its own manifest first (_written).
    keys=(*VOLATILE_KEYS, r"^manifest_sha256$"),
    # The notebook's header cache (check_record.py, owner decision of 25 November 2026): no
    # brick reads it, and only the notebook route writes it.
    files=("check_headers.json",),
)
MANIFEST_HASH = re.compile(rb"Run manifest SHA-256: [0-9a-f]{64}")


def _report_text(first: bytes, second: bytes, name: str) -> list[str]:
    """Compare the text report byte for byte, but for the run manifest's hash (it holds the
    run's own times); every other line counts."""
    mask = b"Run manifest SHA-256: <volatile>"
    masked = [MANIFEST_HASH.sub(mask, text) for text in (first, second)]
    return value_differences(*masked, name)


PAGE_META = re.compile(rb'<meta name="morphobricks-run-manifest-sha256" content="([0-9a-f]{64})">')
WRITTEN_AT = re.compile(rb"\d{4}-\d\d-\d\d(?:T\d\d:\d\d:\d\d\+00:00| \d\d:\d\d UTC)")


def masked_page(page: bytes) -> bytes:
    """Return a report page with its manifest's hash and written_at, and the digests of
    ``RECORDS``, masked: each checked against its file before (``checked_manifest_digest``)."""
    found = PAGE_META.search(page)
    page = page.replace(found.group(1), b"<volatile>") if found else page
    for record in RECORDS:
        page = record_digest_pattern(record).sub(
            lambda m: m.group(0).replace(m.group(1), b"<volatile>"), page
        )
    return WRITTEN_AT.sub(b"<volatile>", page)


def _report_page(first: bytes, second: bytes, name: str) -> list[str]:
    """Compare the report page byte for byte, but for the manifest's hash and its written_at.

    Both are the manifest's own volatile values, which the page repeats: every occurrence of
    the hash its ``<meta>`` names (checked against the route's own manifest before, _written)
    and the run's time; and the digests of the records that hold them (``RECORDS``, each checked
    against its file before). Every other byte counts.
    """
    return value_differences(masked_page(first), masked_page(second), name)


COMPARE = {"discovery_report.txt": _report_text, "report.html": _report_page}


DESCRIBE = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]
TAGS = ["DNA", "ACTIN"]
DAY = date.today().isoformat()  # the day the notebook gives every confirmation it records


class _Day(date):
    """``datetime.date`` whose ``today()`` is :data:`DAY`, the day every route states."""

    @classmethod
    def today(cls):
        return cls.fromisoformat(DAY)


@pytest.fixture(autouse=True)
def one_day(monkeypatch):
    """Date the notebook's clicks :data:`DAY` too, so routes run across midnight still agree.

    The notebook reads the day from ``date.today()`` at each click (``from datetime import
    date`` in its modules); the other routes state ``DAY``. Without this, a test started before
    00:00 and finished after it compared two different days (a flaky failure, not a route
    difference). Nothing is masked: the routes must write the same ``confirmed_on``.
    """
    try:  # the notebook's modules, imported now so that each of them is dated below
        import morphobricks_preprocessing.notebook_ui  # noqa: F401
    except ImportError:  # no notebook extra: the notebook route is skipped
        pass
    for name, module in list(sys.modules.items()):
        if name.startswith("morphobricks_preprocessing") and getattr(module, "date", None) is date:
            monkeypatch.setattr(module, "date", _Day)


def _python(root, out):
    assert mp.register_dataset(mp.scan_dataset(root, out), fast(confirmed_on=DAY)).published
    assert mp.validate_dataset(root, out).ok  # the check every route makes before its run
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written


def _cli(root, out):
    assert main(["describe", str(root), "--output", str(out), *DESCRIBE,
                 "--confirmed-on", DAY, "--publish"]) == 0  # fmt: skip
    assert main(["check", str(root), "--output", str(out)]) == 0
    assert main(["run", str(root), "--output", str(out)]) == 0


def _opened(root, out):
    """Open the shipped notebook and click through Images and Axes to Channels' labels."""
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook

    nb = PreprocessingNotebook(str(root), output_folder=str(out))
    nb.welcome()
    nb.steps()  # the stepper of the shipped notebook
    nb.results_step()
    nb.check_button.click()  # 1. Images: Check folder (writes check's report)
    nb.preview_checked.set(True)  # 2. Axes: the roles the headers name, reviewed and confirmed
    nb.show_preview()
    nb.confirm_button.click()
    nb._stepper.go(2)  # 3. Channels
    nb.type_line.apply.click()  # the image type: "Use for all folders"
    labels = nb.channel_labels
    for row, text in zip(labels.rows, TAGS, strict=True):
        row.id_box.value = text
    labels.confirm.button.click()
    return nb


def _saved_and_run(nb, conditions):
    """Answer Design and Check and save as a user does, save, then run."""
    for condition in conditions:  # 5. Design: compared against nothing, as the CLI states it
        nb.reference_boxes[condition].value = ""
    nb.design_confirm.click()
    for toggle in list(nb.same_way.values()):  # 6. Check and save: "prepared the same way?"
        toggle.button.click()
    assert nb.save_experiment()  # Yes, save the experiment description
    assert nb.run().written  # 7. Run: Compute histograms


def _notebook(root, out):
    """The shipped notebook's steps, by its own cards and buttons; nothing published for it."""
    nb = _opened(root, out)
    guide = nb.channel_grid.guide
    guide.same.value = "yes"  # the same channel order for the whole dataset (fast mode)
    for drop, tag in zip(guide.drops[guide.rows[0].key], TAGS, strict=True):
        drop.value = tag
    assert guide.submit()
    _saved_and_run(nb, ("ctrl", "treated"))


ROUTES = {"python": _python, "cli": _cli, "notebook": _notebook}


def _written(tmp_path, source, routes):
    """Run each route on its own copy of ``source``; return every file each wrote."""
    written = {}
    for name, route in routes.items():
        root = tmp_path / name / "experiment"
        shutil.copytree(source, root)
        out = tmp_path / name / "out"
        route(root, out)
        checked_manifest_digest(out)  # bm B1: every reference is its own manifest's, then masked
        written[name] = read_output(out, VOLATILE.with_roots(root))
    return written


def test_every_module_that_reads_the_day_states_the_routes_day():
    # The regression of the midnight flake: no package module reads another day than DAY.
    pytest.importorskip("ipywidgets")
    from morphobricks_preprocessing import notebook_check_save

    assert notebook_check_save.date.today().isoformat() == DAY
    dated = [
        name
        for name, module in sys.modules.items()
        if name.startswith("morphobricks_preprocessing")
        and isinstance(getattr(module, "date", None), type)
        and issubclass(module.date, date)
        and module.date.today().isoformat() != DAY
    ]
    assert not dated


def test_every_route_writes_the_same_outputs(tmp_path):
    """Every file each route wrote, compared by the Spec's rules (tables bit for bit)."""
    written = _written(tmp_path, experiment(tmp_path / "source"), ROUTES)
    assert_routes_identical(written, compare=COMPARE)


# --- strict (per-acquisition) answers: Python and the notebook --------------------------------

ORDERS = {"ctrl": ("DNA", "ACTIN"), "treated": ("ACTIN", "DNA")}
"""Each condition's stored channel order (no header names): only strict answers describe it."""
CYX = mp.AxisMapping("CYX", ("C", "Y", "X"))


def _layouts(root):
    for i, condition in enumerate(ORDERS):
        for j in (1, 2):
            path = root / condition / "repeat_1" / f"image_0{j}.tif"
            write_channels(path, None, ["blobs", "filaments"], seed=10 * i + j)
    return root


def _python_strict(root, out):
    scan = mp.scan_dataset(root, out)
    rows = scan.draft.unit_rows()
    answers = wf.DraftAnswers(
        "absent",
        wf.SPEC_COMMIT,
        conditions={k: wf.ConditionAnswer(k, reference="") for k in ORDERS},
        technical_repeats={k: s.proposed for k, s in scan.draft.technical_repeats.items()},
        repeats={k: wf.RepeatAnswer(r.id.proposed, DAY) for k, r in scan.draft.repeats.items()},
        units={
            (r.condition, r.biological_repeat, r.technical_repeat): wf.UnitAnswer(
                ORDERS[r.condition], "channels"
            )
            for r in rows
        },
        channels={tag: wf.ChannelAnswer() for tag in TAGS},
    )
    assert mp.register_dataset(scan, answers, axes=CYX).published
    assert mp.validate_dataset(root, out).ok
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, axes=CYX)).written


def _notebook_strict(root, out):
    nb = _opened(root, out)
    guide = nb.channel_grid.guide
    guide.same.value = "no"
    guide.narrow.value = "unit"  # "Tag every imaging unit"
    for row in guide.rows:
        condition = row.key[1][0]  # ("unit", (condition, repeat, technical))
        for drop, tag in zip(guide.drops[row.key], ORDERS[condition], strict=True):
            drop.value = tag
    assert guide.submit()
    _saved_and_run(nb, ORDERS)


def test_strict_answers_write_the_same_outputs_from_python_and_the_notebook(tmp_path):
    """The description service from both routes: the same strict description and run.

    The command line publishes fast mode only (strict answers from a file are a follow-up), so
    it has no row here.
    """
    routes = {"python": _python_strict, "notebook": _notebook_strict}
    written = _written(tmp_path, _layouts(tmp_path / "source"), routes)
    assert_routes_identical(written, compare=COMPARE)


def test_every_route_refuses_an_undescribed_folder_with_one_code(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"

    def notebook():
        # The notebook's own path cannot reach this refusal: its Run waits for Check and save
        # (the press is blocked, nothing is run or written). Its code is that of the run the
        # notebook calls (tools/gates_register.toml, route_callables).
        nb = _opened(root, out)
        assert nb.run() is None and nb.run_button.disabled
        assert "Save the experiment description" in nb.readiness.value
        assert not (out / "plane_histograms.parquet").exists()
        return Refusal(mp.run_experiment(root, None, output_folder=out).issues[0].code)

    assert_same_refusal(
        {
            "python": lambda: Refusal(mp.plan_preprocessing(root, out).refusal.code),
            "cli": lambda: cli_refusal(main, ["run", str(root), "--output", str(out)]),
            "notebook": notebook,
        },
        code="A_DESCRIPTION_REQUIRED",
    )


# --- settings: one resolver on every route (owner decision 10 of 7 December 2026) ------------

FIRST = """settings_version = 1

[common]
bin_count = 128
histogram_range = "robust"
robust_quantiles = [1.0, 99.0]
min_central_bins = 50
outlier_limit = 2.5
min_images = 3
verify_content = false
"""
"""The first run's settings: values other than the defaults, recorded by the run."""
PARTIAL = """settings_version = 1

[common]
outlier_limit = 4.0
saturation_limit = 0.02
"""
"""The second run's partial file: it changes only what it names."""


def _settings_files(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "first.toml").write_text(FIRST, encoding="utf-8")
    (folder / "partial.toml").write_text(PARTIAL, encoding="utf-8")
    return [folder / "first.toml", folder / "partial.toml"]


def _python_settings(files):
    def route(root, out):
        assert mp.register_dataset(mp.scan_dataset(root, out), fast(confirmed_on=DAY)).published
        assert mp.validate_dataset(root, out).ok
        for path in files:
            plan = mp.plan_preprocessing(root, out)
            assert mp.preprocess_dataset(plan, settings=path).written

    return route


def _cli_settings(files):
    def route(root, out):
        assert main(["describe", str(root), "--output", str(out), *DESCRIBE,
                     "--confirmed-on", DAY, "--publish"]) == 0  # fmt: skip
        assert main(["check", str(root), "--output", str(out)]) == 0
        for path in files:
            assert main(["run", str(root), "--output", str(out), "--settings", str(path)]) == 0

    return route


def _load(nb, path):
    nb.settings_path.value = str(path)
    nb.load_settings_button.click()
    assert "Settings loaded" in nb.settings_file_status.value, nb.settings_file_status.value


def _notebook_settings(files, saved=None):
    def route(root, out):
        nb = _opened(root, out)
        guide = nb.channel_grid.guide
        guide.same.value = "yes"
        for drop, tag in zip(guide.drops[guide.rows[0].key], TAGS, strict=True):
            drop.value = tag
        assert guide.submit()
        for condition in ("ctrl", "treated"):
            nb.reference_boxes[condition].value = ""
        nb.design_confirm.click()
        for toggle in list(nb.same_way.values()):
            toggle.button.click()
        assert nb.save_experiment()
        for path in files:  # 7. Run: Load settings, then Compute histograms
            _load(nb, path)
            assert nb.run().written
        if saved is not None:  # Save settings: the file the other routes read
            nb.settings_path.value = str(saved)
            nb.save_settings_button.click()
            assert "Settings saved" in nb.settings_file_status.value

    return route


def test_one_partial_settings_file_writes_the_same_outputs_on_every_route(tmp_path):
    """The same two settings files, on Python, the command line and the notebook."""
    files = _settings_files(tmp_path / "settings")
    saved = tmp_path / "settings" / "saved.toml"
    routes = {
        "python": _python_settings(files),
        "cli": _cli_settings(files),
        "notebook": _notebook_settings(files, saved),
    }
    written = _written(tmp_path, experiment(tmp_path / "source"), routes)
    assert_routes_identical(written, compare=COMPARE)
    # The keys the partial file does not name kept the first run's values (recorded), the
    # others are the partial file's: on every route, as the comparison above requires.
    manifest = mp.read_manifest(tmp_path / "python" / "out" / "run_manifest.json")
    assert manifest.settings.bin_count == 128 and manifest.settings.verify_content is False
    histogram = manifest.settings.histogram
    assert (histogram.histogram_range, histogram.robust_quantiles) == ("robust", (1.0, 99.0))
    assert histogram.min_central_bins == 50
    limits = manifest.intensity_checks
    assert (limits.outlier_limit, limits.saturation_limit, limits.min_images) == (4.0, 0.02, 3)
    # The notebook's Save settings, run from Python on its folder: no input changes, no file but
    # the report (which no longer lists the partial file's changes) is different.
    out, root = tmp_path / "python" / "out", tmp_path / "python" / "experiment"
    digest = checked_manifest_digest(out)  # br FILE: checked before it is masked, as above
    before = read_output(out, VOLATILE.with_roots(root))
    result = mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=saved)
    assert result.written and result.input_changes == () and result.read == ()
    assert checked_manifest_digest(out) == digest  # the replay changed no manifest byte
    after = read_output(out, VOLATILE.with_roots(root))
    kept = sorted(name for name in before if not name.startswith("discovery_report"))
    assert sorted(after) == sorted(before)
    assert_routes_identical(  # the page names the new discovery report's digest: masked
        {"before": {n: before[n] for n in kept}, "saved": {n: after[n] for n in kept}},
        compare=COMPARE,
    )


def test_a_key_the_settings_do_not_name_keeps_the_recorded_value(tmp_path):
    """Precedence: given, then recorded, then default; load_settings gives every key."""
    files = _settings_files(tmp_path / "settings")
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    _python_settings(files)(root, out)
    plan = mp.plan_preprocessing(root, out)
    request = resolve_run_request(plan, files[1])
    assert dict(request.given) == {"outlier_limit": 4.0, "saturation_limit": 0.02}
    assert request.sources["outlier_limit"] == GIVEN
    assert request.sources["histogram_range"] == request.sources["bin_count"] == RECORDED
    assert request.sources["memory_limit"] == request.sources["workers"] == DEFAULT
    assert request.histogram_settings is None  # none given: the run takes the recorded ones
    assert request.intensity_settings.min_images == 3  # recorded; the two named are given
    # Behaviour change (CHANGELOG): load_settings() completes the file with every default, so
    # its result names every key and the recorded histogram range is not kept.
    full = resolve_run_request(plan, load_settings(files[1]))
    assert full.histogram_settings.histogram_range == "minmax"
    assert full.intensity_settings.min_images == 5
