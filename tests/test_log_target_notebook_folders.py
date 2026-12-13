"""--log is refused at or inside the notebook's copy folders in the output folder.

``log_target.PROTECTED_OUTPUTS`` is the one registry of what the brick writes there; it lacked
the notebook's OME-Zarr copy folder (``ome_zarr``) and its folders of projected copies
(``projected_<method>...``). The names come from the modules that write them, never repeated.
"""

import pytest

from morphobricks_preprocessing import notebook_projection, notebook_zarr_copy
from morphobricks_preprocessing.log_target import (
    PROTECTED_OUTPUTS,
    PROTECTED_PREFIXES,
    log_refusal,
)
from morphobricks_preprocessing.projection import METHODS, Projection


@pytest.fixture
def output(tmp_path):
    folder = tmp_path / "output"
    folder.mkdir()
    return folder


def test_the_registry_holds_the_notebook_folder_names():
    assert notebook_zarr_copy.FOLDER_NAME in PROTECTED_OUTPUTS
    for method in METHODS:
        assert notebook_projection.FOLDER_PREFIX + method in PROTECTED_PREFIXES


@pytest.mark.parametrize("inside", [False, True], ids=["at", "inside"])
@pytest.mark.parametrize("name", ["ome_zarr", "OME_ZARR"])
def test_a_log_at_or_inside_the_ome_zarr_copy_folder_is_refused(output, name, inside):
    folder = output / name
    folder.mkdir()
    log = folder / "run.log" if inside else folder
    why = log_refusal(log, {}, output)
    assert why is not None and "would write over the run's" in why


@pytest.mark.parametrize(
    ("projection", "store"),
    [
        (Projection("max"), "ome-tiff"),
        (Projection("mean", (2, 5)), "ome-tiff"),
        (Projection("sum"), "ome-zarr"),
    ],
)
@pytest.mark.parametrize("inside", [False, True], ids=["at", "inside"])
def test_a_log_at_or_inside_a_projected_copies_folder_is_refused(output, projection, store, inside):
    folder = notebook_projection.copies_folder(output, projection, store)
    folder.mkdir()
    log = folder / "run.log" if inside else output / folder.name.upper()
    why = log_refusal(log, {}, output)
    assert why is not None and "would write over the run's" in why


def test_other_names_in_the_output_folder_are_still_fine(output):
    for name in (
        "run.log",
        "projection.log",
        "ome_zarr.log",
        "zarr_notes.txt",
        "projected_notes.log",
        "projected_.log",
    ):
        assert log_refusal(output / name, {}, output) is None
