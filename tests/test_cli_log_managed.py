"""#536, #537: ``--log`` never writes over a file the brick manages, nor into convert's scope.

#536: the description, the draft (and its unused copies), the records and the mask step's
files of the output folder were not protected. #537: ``convert --log`` protected only the
experiment and the copies, not the masks folder (given or recorded) nor the originals' output
folder that ``convert`` resolves.
"""

import pytest

from described_tree import main_described
from morphobricks_preprocessing.discovery import default_output_folder
from morphobricks_preprocessing.testing import make_clean_run
from test_cli_log import _masks, _refused, _run

MANAGED = [
    "morphobricks.toml",
    "morphobricks.draft.json",
    "morphobricks.records.jsonl",
    "morphobricks.draft.unused-1.json",
    "Morphobricks.Draft.Unused-12.json",
    "mask_representation.json",
    "ignored_masks.toml",
    "morphobricks_entry.json",
]


@pytest.fixture
def clean(tmp_path):
    return make_clean_run(
        tmp_path / "run", axes="YX", shape=(16, 20), mask_types=("Cells",), design=True
    )


@pytest.mark.parametrize("command", [_run, _masks])
@pytest.mark.parametrize("name", MANAGED)
def test_a_log_over_a_managed_output_is_refused(clean, capsys, command, name):
    target = clean.output / name
    before = target.read_bytes() if target.is_file() else None
    assert main_described(command(clean, "--log", str(target))) == 1
    assert f"the run's {name}" in _refused(capsys, target, before)


def test_the_published_description_is_kept_byte_for_byte(clean, capsys):
    target = clean.output / "morphobricks.toml"
    before = target.read_bytes()
    assert main_described(_run(clean, "--log", str(target))) == 1
    _refused(capsys, target, before)


def _convert(clean, tmp_path, *more):
    copies = tmp_path / "copies"
    return ["convert", str(clean.experiment), "--to", str(copies), "--axes", "YX", *more]


def _mask_file(clean):
    return next(p for p in sorted((clean.masks / "Cells").rglob("*.tif")) if p.is_file())


@pytest.mark.parametrize("given", [True, False], ids=["given", "recorded"])
def test_convert_refuses_a_log_over_a_mask(clean, capsys, tmp_path, given):
    mask = _mask_file(clean)
    before = mask.read_bytes()
    more = ["--masks", str(clean.masks)] if given else []
    args = _convert(clean, tmp_path, "--output", str(clean.output), *more)
    assert main_described([*args, "--log", str(mask)]) == 1
    assert "inside the masks folder" in _refused(capsys, mask, before)
    assert not (tmp_path / "copies").exists()


def test_convert_refuses_a_link_to_a_mask(clean, capsys, tmp_path):
    mask = _mask_file(clean)
    before = mask.read_bytes()
    link = tmp_path / "convert.log"
    try:
        link.symlink_to(mask)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links cannot be made here")
    args = _convert(clean, tmp_path, "--masks", str(clean.masks), "--output", str(clean.output))
    assert main_described([*args, "--log", str(link)]) == 1
    _refused(capsys, mask, before)


@pytest.mark.parametrize("name", ["run_manifest.json", "morphobricks.toml", *MANAGED[1:3]])
def test_convert_refuses_a_log_over_the_originals_outputs(clean, capsys, tmp_path, name):
    target = clean.output / name
    before = target.read_bytes() if target.is_file() else None
    args = _convert(clean, tmp_path, "--output", str(clean.output))
    assert main_described([*args, "--log", str(target)]) == 1
    assert f"the run's {name}" in _refused(capsys, target, before)


def test_convert_without_output_protects_the_default_output_folder(clean, capsys, tmp_path):
    default = default_output_folder(clean.experiment.resolve())
    default.mkdir()
    target = default / "run_manifest.json"
    assert main_described([*_convert(clean, tmp_path), "--log", str(target)]) == 1
    assert "the run's run_manifest.json" in _refused(capsys, target)


def test_convert_writes_a_log_elsewhere_in_the_originals_output(clean, capsys, tmp_path):
    log = clean.output / "convert.log"
    args = _convert(clean, tmp_path, "--output", str(clean.output))
    assert main_described([*args, "--log", str(log)]) == 0
    assert "was not opened" not in capsys.readouterr().out
    assert log.read_text(encoding="utf-8")


def test_mask_files_are_unchanged_by_a_refused_convert(clean, capsys, tmp_path):
    files = {p: p.read_bytes() for p in sorted(clean.masks.rglob("*")) if p.is_file()}
    args = _convert(clean, tmp_path, "--output", str(clean.output))
    log = clean.masks / "Cells" / "notes.txt"
    assert main_described([*args, "--log", str(log)]) == 1
    _refused(capsys, log)
    assert {p: p.read_bytes() for p in files} == files
