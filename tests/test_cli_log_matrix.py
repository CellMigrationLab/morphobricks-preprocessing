"""The ``--log`` matrix: every documented place and name, for every command that has the option.

Rebuilt from the documentation (contract, "Every message states"; ``cli.md``, "Logs"; #152): the
names below are written out, not read from the code, and one test compares the two. A refused log
stops the command before anything is read or written, so all cases share one run, whose files must
be the same bytes at the end.
"""

import hashlib

import pytest

from described_tree import main_described
from morphobricks_preprocessing.log_target import (
    PROTECTED_OUTPUTS,
    PROTECTED_PREFIXES,
    run_log_refusal,
)
from morphobricks_preprocessing.testing import make_clean_run

FILES = (
    "plane_histograms.parquet",
    "plane_histograms.csv",
    "run_manifest.json",
    "image_qc.csv",
    "discovery_report.json",
    "discovery_report.txt",
    "report.html",
    "report_findings.json",
    "run_execution.json",
    "check_headers.json",
    "experiment_design.csv",
    "calibration.csv",
    "mask_relationships.json",
    "mask_representation.json",
    "ignored_masks.toml",
    "folder_order.toml",
    "morphobricks.toml",
    "morphobricks.draft.json",
    "morphobricks.records.jsonl",
    "morphobricks_entry.json",
    ".morphobricks-preprocessing.lock",
    ".morphobricks-conversion.json",
    "image_bank.json",
)
FOLDERS = (".publish", ".staging", ".mask_scan", "ome_zarr", "image_bank")
VARYING = {
    "morphobricks.draft.unused-": "morphobricks.draft.unused-3.json",
    "projected_max": "projected_max",
    "projected_mean": "projected_mean_z2-5_zarr",
    "projected_sum": "projected_sum_zarr",
}
"""The documented beginnings of names, each with one name that has it."""
WAYS = {
    "as": lambda name: name,
    "other case": lambda name: name.swapcase(),
    "inside": lambda name: f"{name}/run.log",
}


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    return make_clean_run(
        tmp_path_factory.mktemp("log") / "run",
        axes="YX",
        shape=(16, 20),
        mask_types=("Cells",),
        design=True,
    )


def _tree(clean):
    """Return every file beside the run with its SHA-256."""
    top = clean.output.parent
    return {
        path.relative_to(top).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(top.rglob("*"))
        if path.is_file()
    }


@pytest.fixture(scope="module", autouse=True)
def unchanged(clean):
    """Every case of the module leaves the run, its images and its masks as they were."""
    before = _tree(clean)
    yield
    assert _tree(clean) == before


def _command(name, clean):
    folders = [str(clean.experiment), "--output", str(clean.output), "--masks", str(clean.masks)]
    copies = ["--to", str(clean.output.parent / "copies"), "--axes", "YX"]
    return [name, *folders, *(copies if name == "convert" else [])]


@pytest.mark.parametrize("command", ["run", "masks", "convert"])
@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("name", [*FILES, *FOLDERS, *VARYING.values()])
def test_a_log_named_as_what_the_brick_writes_is_refused(clean, capsys, command, way, name):
    log = clean.output / WAYS[way](name)
    assert main_described([*_command(command, clean), "--log", str(log)]) == 1
    said = " ".join(capsys.readouterr().out.split())
    assert "was not opened: it would write over the run's" in said, said
    assert "Nothing was written" in said


@pytest.mark.parametrize("command", ["run", "masks", "convert"])
@pytest.mark.parametrize(
    ("where", "why"),
    [
        ("experiment/notes.log", "inside the experiment folder"),
        ("experiment/ctrl/rep1/notes.log", "inside the experiment folder"),
        ("masks/notes.log", "inside the masks folder"),
        ("masks/Cells/notes.log", "inside the masks folder"),
        ("output", "output folder"),
        ("missing/run.log", "does not exist"),
    ],
)
def test_a_log_in_a_protected_or_missing_folder_is_refused(clean, capsys, command, where, why):
    top, _, rest = where.partition("/")
    roots = {"experiment": clean.experiment, "masks": clean.masks, "output": clean.output}
    log = roots.get(top, clean.output.parent / top) / rest
    assert main_described([*_command(command, clean), "--log", str(log)]) == 1
    said = " ".join(capsys.readouterr().out.split())
    assert "was not opened" in said and why in said and "Nothing was written" in said


@pytest.mark.parametrize(
    "name", ["run.log", "plane_histograms.log", "projected_notes.log", "report.html.log", "log"]
)
def test_any_other_name_in_the_output_folder_is_allowed(clean, name):
    assert run_log_refusal(clean.output / name, clean.experiment, clean.output, clean.masks) is None


def test_the_matrix_holds_every_registered_name():
    """A name added to the registry is added to the matrix, and to the documentation."""
    assert {*FILES, *FOLDERS} == PROTECTED_OUTPUTS
    assert set(VARYING) == set(PROTECTED_PREFIXES)
