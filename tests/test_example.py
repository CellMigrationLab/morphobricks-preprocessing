"""The example experiment the package ships: what it holds, and that its page works as written."""

from __future__ import annotations

import csv
import hashlib

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import ADVANCED, assert_same, run_cli, run_python, written
from morphobricks_preprocessing.cli import main
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)

PAGE = ADVANCED / "example-data.md"
OUT = "my_experiment_MorphoBricks_Preprocessing"
PIXELS_SHA256 = "deb0763ddf0c6a8f69bc46a0992baab3d075e9652a06ac811d27bcb1f64afef2"
"""Of every image and mask, in path order: path, shape and little-endian pixels."""


def _files(folder) -> dict[str, bytes]:
    files = sorted(path for path in folder.rglob("*") if path.is_file())
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in files}


def test_the_images_carry_what_the_tools_need_and_their_pinned_pixels(tmp_path):
    folder = mp.write_example(tmp_path / "example")
    images = sorted((folder / "my_experiment").rglob("*.tif"))
    listed = list(csv.DictReader((folder / "fields.csv").open(encoding="utf-8")))
    names = [path.relative_to(folder / "my_experiment").as_posix() for path in images]
    assert names == sorted(row["image"] for row in listed)
    assert len(names) == 12
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*.tif")):
        pixels = tifffile.imread(path)
        assert pixels.dtype == np.uint16
        digest.update(f"{path.relative_to(folder).as_posix()} {pixels.shape}\n".encode())
        digest.update(pixels.astype("<u2").tobytes())
    assert digest.hexdigest() == PIXELS_SHA256
    for path, row in zip(images, sorted(listed, key=lambda row: row["image"]), strict=True):
        header = mp.inspect_tiff(path)
        assert header.axes == "CYX"
        assert mp.read_physical_sizes(path).x == pytest.approx(0.5979760809567617)
        cells = tifffile.imread(folder / "my_masks" / "Cells" / row["image"])
        edge = np.unique(np.concatenate([cells[0], cells[-1], cells[:, 0], cells[:, -1]]))
        whole = np.setdiff1d(cells, np.append(edge, 0))
        assert whole.size == int(row["whole_cells"]) >= 13


def test_the_command_writes_the_same_bytes_and_says_what_to_type_next(tmp_path, capsys):
    empty = tmp_path / "two words"
    empty.mkdir()
    assert main(["example", "--output", str(empty)]) == 0
    printed = capsys.readouterr().out
    assert "morphobricks-preprocessing describe" in printed
    assert "DNA,AGP,Mito" in printed
    assert _files(empty) == _files(mp.write_example(tmp_path / "again"))


@pytest.mark.parametrize("kind", ["folder", "file"])
def test_a_folder_that_holds_something_is_refused_and_left_alone(tmp_path, capsys, kind):
    target = tmp_path / "mine"
    if kind == "folder":
        target.mkdir()
        (target / "notes.txt").write_text("mine", encoding="utf-8")
    else:
        target.write_text("mine", encoding="utf-8")
    before = _files(tmp_path)
    assert main(["example", "--output", str(target)]) == 1
    assert "Give --output a new folder" in capsys.readouterr().out
    assert _files(tmp_path) == before


def test_the_page_works_as_written_from_python_and_the_command_line(tmp_path, monkeypatch):
    routes = {}
    for route, run, name in (("python", run_python, ""), ("cli", run_cli, "-cli")):
        (tmp_path / route).mkdir()
        monkeypatch.chdir(tmp_path / route)
        run(PAGE, f"example-data{name}")
        folder = tmp_path / route / "example"
        assert {"Cells", "Nuclei"} == set(mp.RunInputs.open(folder / OUT).manifest.masks["types"])
        roots = (folder / "my_experiment", folder / "my_masks")
        routes[route] = written(folder / OUT, *roots, generated=True)
    assert_same(routes)
