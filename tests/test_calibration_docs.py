"""The complete examples of ``docs/advanced/calibration-and-conversion.md`` run as written.

Each runs in a fresh folder holding the inputs the page draws: the registered first analysis
(calibration), plain stacks that do not name their axes (named-axis copies) or ZCYX Z-stacks
(projection). Python and the command line run on copies of the same images, and every file
each writes in its output folder is compared (Spec ADR 0014 G10); the stated sizes, the copies'
recorded conversion and the projection are checked through ``RunInputs``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import (
    ADVANCED,
    assert_same,
    copy,
    examples,
    experiment,
    run_cli,
    run_python,
    same_conversion,
    written,
)
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import _plain

PAGE = ADVANCED / "calibration-and-conversion.md"
PYTHON = ADVANCED / "python.md"
NAMES = {
    "calibration", "calibration-cli", "named-axis-copies", "named-axis-copies-cli",
    "projection", "projection-cli",
}  # fmt: skip


def _routes(tmp_path, monkeypatch, source: Path, name: str, before=None) -> dict:
    """Run the Python and the command-line example ``name`` on copies of ``source``."""
    found = {}
    for route in ("python", "cli"):
        folder = tmp_path / route
        copy(source, folder)
        monkeypatch.chdir(folder)
        if before is not None:
            before()
        if route == "python":
            run_python(PAGE, name)
        else:
            run_cli(PAGE, f"{name}-cli")
        found[route] = folder
    return found


def test_every_example_of_the_page_is_tested():
    assert set(examples(PAGE)) == NAMES
    text = PAGE.read_text(encoding="utf-8")
    assert text.count("```python") == sum(not name.endswith("-cli") for name in NAMES)


def test_stated_pixel_sizes_from_python_and_the_cli(tmp_path, monkeypatch):
    source = experiment(tmp_path / "source")

    def registered():  # the page's starting point: the first analysis, registered
        assert run_python(PYTHON, "quick-start")["result"].written

    folders = _routes(tmp_path, monkeypatch, source, "calibration", registered)
    out = "my_experiment_MorphoBricks_Preprocessing"
    csv = {
        route: (folder / out / "calibration.csv").read_bytes() for route, folder in folders.items()
    }
    assert csv["python"] == csv["cli"]
    for folder in folders.values():
        sizes = mp.RunInputs.open(folder / out).manifest.files[0].pixel_sizes
        stated = {size.role: (size.value, size.source) for size in sizes if size.value is not None}
        assert stated == {"X": (0.65, "stated"), "Y": (0.65, "stated")}
    assert_same({r: written(f / out, f / "my_experiment") for r, f in folders.items()})


def test_named_axis_copies_from_python_and_the_cli(tmp_path, monkeypatch):
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            _plain(
                tmp_path / "source" / "plain" / condition / "repeat_1" / f"image_0{j}.tif", seed=j
            )
    folders = _routes(tmp_path, monkeypatch, tmp_path / "source" / "plain", "named-axis-copies")
    out = "plain_named_MorphoBricks_Preprocessing"
    for folder in folders.values():
        inputs = mp.RunInputs.open(folder / out)
        assert inputs.manifest.conversion_record_sha256 is not None
        assert [f.axes_from for f in inputs.manifest.files] == ["header"] * 4
    same_conversion(*(f / "plain_named" for f in folders.values()))
    roots = {r: (f / "plain_named", f / "plain") for r, f in folders.items()}
    assert_same({r: written(f / out, *roots[r], generated=True) for r, f in folders.items()})


def test_maximum_projections_from_python_and_the_cli(tmp_path, monkeypatch):
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            path = tmp_path / "source" / "my_zstacks" / condition / "repeat_1" / f"image_0{j}.tif"
            path.parent.mkdir(parents=True, exist_ok=True)
            data = np.random.default_rng(j).integers(0, 200, (3, 2, 16, 16), dtype=np.uint8)
            metadata = {"axes": "ZCYX", "Channel": {"Name": ["COL", "FN"]}}
            tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata=metadata)
    source = tmp_path / "source" / "my_zstacks"
    folders = _routes(tmp_path, monkeypatch, source, "projection")
    out = "my_zstacks_max_MorphoBricks_Preprocessing"
    for folder in folders.values():
        assert mp.RunInputs.open(folder / out).projection.method == "max"
    same_conversion(*(f / "my_zstacks_max" for f in folders.values()))
    roots = {r: (f / "my_zstacks_max", f / "my_zstacks") for r, f in folders.items()}
    assert_same({r: written(f / out, *roots[r], generated=True) for r, f in folders.items()})
