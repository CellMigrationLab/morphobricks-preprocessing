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
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main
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
    # between routes (checked by removing the pattern); every other *_sha256 is compared.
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


DESCRIBE = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]
TAGS = ["DNA", "ACTIN"]
DAY = date.today().isoformat()  # the day the notebook gives every confirmation it records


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
        written[name] = read_output(out, VOLATILE.with_roots(root))
    return written


def test_every_route_writes_the_same_outputs(tmp_path):
    """Every file each route wrote, compared by the Spec's rules (tables bit for bit)."""
    written = _written(tmp_path, experiment(tmp_path / "source"), ROUTES)
    assert_routes_identical(written, compare={"discovery_report.txt": _report_text})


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
    assert_routes_identical(written, compare={"discovery_report.txt": _report_text})


def test_every_route_refuses_an_undescribed_folder_with_one_code(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"

    def notebook():  # the run the notebook calls
        return Refusal(mp.run_experiment(root, None, output_folder=out).issues[0].code)

    assert_same_refusal(
        {
            "python": lambda: Refusal(mp.plan_preprocessing(root, out).refusal.code),
            "cli": lambda: cli_refusal(main, ["run", str(root), "--output", str(out)]),
            "notebook": notebook,
        },
        code="A_DESCRIPTION_REQUIRED",
    )
