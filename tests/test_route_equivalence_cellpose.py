"""MorphoBricks-Spec ADR 0014 S6/G10: the Cellpose routes write the same masks and records.

The standalone Cellpose notebook (``MorphoBricks_Cellpose.ipynb``, its own cells run in one
namespace as in a kernel, each form filled in and its button pressed) and Python's
``workflow.segment_dataset`` segment the same preprocessing run, each into its own masks folder,
with the same choices: mask type ``Cells``, channels TUB (cell) then DNA (nuclear), the
built-in ``cpsam_v2`` on the CPU, the default settings. Every file each wrote (the masks and
``segmentation_record.json``) is compared by the Spec's rules once the run's own times and the
two masks folders are masked. Cellpose itself is the deterministic stand-in of
``tests/cellpose_stub.py`` (a fixed label image per call; no weights are downloaded): the
routing, the channels, the writer and the record are the package's own.

The refusal compared: a model asked on a GPU that is not there (never
replaced by the CPU); nothing is written on either route.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.notebook_stop import CellStop
from morphobricks_preprocessing.segmentation_cellpose import Settings
from test_notebook_cellpose import BATCH, CHANNELS, MODEL, OPEN, PREVIEW, run_cell
from test_notebook_cellpose_cwd import setup

pytest.importorskip("ipywidgets")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "gates"))

from equivalence import (  # noqa: E402
    VOLATILE_KEYS,
    Volatile,
    assert_routes_identical,
    assert_same_refusal,
    read_output,
)

__all__ = ["setup"]  # the fixture: a two-channel run (DNA, TUB) and the stand-in Cellpose

VOLATILE = Volatile(
    # A batch's identifier: its start time and a random suffix (segmentation_record.new_batch_id),
    # unique per press; every other field of the record is compared (the run manifest's SHA-256,
    # the model's, each mask's).
    keys=(*VOLATILE_KEYS, r"^batch_id$"),
)


def _python(run, masks):
    choice = wf.SegmentationChoice(
        mask_type="Cells",
        channels=("TUB", "DNA"),
        model="cpsam_v2",
        device="cpu",
        settings=Settings(),
        output="cells",
        channel_roles=("cell", "nuclear"),
    )
    done = wf.segment_dataset(run.out, choice, masks_folder=masks)
    assert done.complete


def _notebook(run, masks):
    ns = {}
    run_cell(ns, OPEN, run_folder=str(run.out), masks_folder=str(masks))
    run_cell(ns, CHANNELS, output="cells")
    ns["workflow"].picker.cell.value, ns["workflow"].picker.nuclear.value = "TUB", "DNA"
    run_cell(ns, MODEL, device="cpu")
    run_cell(ns, PREVIEW)
    run_cell(ns, BATCH)
    assert ns["workflow"].results


def test_the_standalone_notebook_and_python_write_the_same_masks_and_records(setup):
    written = {}
    for name, route in {"python": _python, "notebook": _notebook}.items():
        masks = setup.a / name
        route(setup.run, masks)
        written[name] = read_output(masks, VOLATILE.with_roots(masks, setup.run.out))
    assert sorted(written["python"]) == sorted(written["notebook"])
    assert any(name.endswith(".tif") for name in written["python"])
    assert_routes_identical(written)


def _python_refusal(run, masks, messages, **changes):
    values = dict(mask_type="Cells", channels=("TUB", "DNA"), model="cpsam_v2", device="cpu")
    try:
        choice = wf.SegmentationChoice(**{**values, **changes})
        wf.segment_dataset(run.out, choice, masks_folder=masks)
    except Exception as exc:  # noqa: BLE001 - recorded, then raised again to be compared
        messages["python"] = str(exc)
        raise
    raise AssertionError("not refused")


def _notebook_refusal(run, masks, messages, device):
    ns = {}
    run_cell(ns, OPEN, run_folder=str(run.out), masks_folder=str(masks))
    run_cell(ns, CHANNELS, output="cells")
    ns["workflow"].picker.cell.value, ns["workflow"].picker.nuclear.value = "TUB", "DNA"
    try:
        run_cell(ns, MODEL, device=device)
    except CellStop as stop:
        # The cell stops with the refusal's message on one line (no traceback); the refusal
        # itself is the stop's cause, and that is what the routes are compared by.
        messages["notebook"] = str(stop)
        raise stop.__cause__ from None
    raise AssertionError("not refused")


def test_a_gpu_that_is_not_there_is_refused_on_both_routes(setup):
    """Never replaced by the CPU; nothing is written."""
    masks = {name: setup.a / name for name in ("python", "notebook")}
    messages = {}
    assert_same_refusal(
        {
            "python": lambda: _python_refusal(setup.run, masks["python"], messages, device="cuda"),
            "notebook": lambda: _notebook_refusal(setup.run, masks["notebook"], messages, "cuda"),
        }
    )
    assert messages["python"] == messages["notebook"]
    assert setup.stub.calls == []
    assert not any(folder.exists() and any(folder.rglob("*.tif")) for folder in masks.values())
