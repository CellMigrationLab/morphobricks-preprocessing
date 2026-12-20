"""The public Z-stack datasets, read by preprocessing (Z-stack plan step Z7; run in Colab or on a
workstation).

Off unless ``MORPHOBRICKS_PUBLIC_VOLUMES`` names a cache folder: the tests then fetch the pinned
files (``tools/public_volumes.py``: about 315 MB, checked against their SHA-256) and build small
experiments from them. Local CI keeps synthetic volumes only. In Colab::

    !git clone https://github.com/CellMigrationLab/morphobricks-preprocessing
    %cd morphobricks-preprocessing
    !pip install -e ".[dev,zarr]"
    !MORPHOBRICKS_PUBLIC_VOLUMES=/content/pv python -m pytest tests/test_public_volumes.py

What they pin today, with the description gate closed (``z_stack_not_supported``): what
preprocessing reads from each dataset's headers (axes, sizes, pixel type, calibration and its
source) and that every stack is refused, by name, before any read. When the gate opens (PP4, Z3)
the refusals here become the runs of the volumes, with these same header facts; the cross-repo
real-volume gate starts from these experiments."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import public_volumes as pv  # noqa: E402
from morphobricks_preprocessing import AxisMapping, preflight, review_axes  # noqa: E402
from morphobricks_preprocessing.metadata import inspect_tiff  # noqa: E402

pytestmark = pytest.mark.skipif(
    not os.environ.get(pv.ENVIRONMENT),
    reason=f"the public Z-stacks are fetched only when {pv.ENVIRONMENT} names a cache (Colab)",
)

Z_STACK = "z_stack_not_supported"
SHARED = "same_image_listed_twice"


@pytest.fixture(scope="module")
def cache() -> Path:
    """Return the cache folder, every dataset fetched and checked."""
    folder = pv.cache_folder()
    for dataset in pv.DATASETS:
        pv.fetch(dataset, folder)
    return folder


def _experiment(root: Path, files: dict[str, Path]) -> Path:
    """Copy ``files`` (path in the experiment -> cached file) into a new experiment folder."""
    for relative, source in files.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, root / relative)
    return root


def _issue(issues: object, code: str) -> object:
    (found,) = [issue for issue in issues if issue.code == code]
    return found


def _header(report: object, relative: str) -> object:
    (found,) = [header for header in report.files if header.relative_path == relative]
    return found


def test_idr0062a_6001240_is_a_calibrated_two_channel_stack_refused_by_name(cache, tmp_path):
    folder = cache / "idr0062a_6001240"
    root = _experiment(tmp_path / "exp", {"blastocyst/r1/B1_C1.tif": folder / "B1_C1.tif"})
    report = preflight(root).metadata
    header = _header(report, "blastocyst/r1/B1_C1.tif")
    assert (header.axes, header.shape, str(header.dtype)) == ("ZCYX", (236, 2, 275, 271), "uint16")
    assert header.axes_from_metadata and not header.read_with_others
    sizes = header.physical_sizes
    assert (sizes.x, sizes.y, sizes.z) == pytest.approx(
        (0.3603981534640209, 0.3603981534640209, 0.5002025531914894)
    )
    assert (
        sizes.x_unit == sizes.z_unit == "micrometer"
    )  # the Z step IDR shows (0.5002 µm) is in the header
    refused = _issue(report.issues, Z_STACK)
    assert refused.paths == ("blastocyst/r1/B1_C1.tif",) and "236 slices" in refused.message
    # The study's manual 3-D labels: as many planes as the stack, stored as float32 (a conversion
    # is needed
    # before they can be a mask: preprocessing takes integer labels only).
    labels = inspect_tiff(folder / "B1_C1_Manual.tif")
    assert (labels.axes, labels.shape, str(labels.dtype)) == ("ZYX", (236, 275, 271), "float32")


def test_bbbc050_stacks_have_no_z_step_and_are_refused_once_their_z_is_confirmed(cache, tmp_path):
    images = cache / "bbbc050" / "Images" / "Images" / "test" / "Images"
    labels = cache / "bbbc050" / "GroundTruth" / "GroundTruth" / "test" / "GroundTruth_QCANet"
    files = {f"emb{n}/r1/Emb{n}_t001.tif": images / f"Emb{n}_t001.tif" for n in (1, 2)}
    root = _experiment(tmp_path / "exp", files)
    report = preflight(root).metadata
    for relative in files:
        header = _header(report, relative)
        assert (
            header.axes == "QYX" and not header.axes_from_metadata and str(header.dtype) == "uint16"
        )
        assert (
            header.shape[0] > 1
            and header.physical_sizes.z is None
            and header.physical_sizes.x is None
        )
        mask = inspect_tiff(labels / Path(relative).name)
        assert mask.shape == header.shape and mask.dtype.kind == "u"  # 3-D labels, one per stack
    assert {pv.bbbc050_z_um(f) for f in files.values()} == {2.0}  # the test group: not 1.75
    assert {pv.bbbc050_z_um(f) for f in (images.parent.parent / "train").rglob("*.tif")} == {1.75}
    assert Z_STACK not in {issue.code for issue in report.issues}  # the planes are not named Z yet
    review = review_axes(report, AxisMapping("QYX", "ZYX"))
    assert _issue(review.issues, Z_STACK).paths == tuple(sorted(files))


def test_a_lone_tubhiswt_file_opens_as_the_whole_set_and_is_refused_as_a_stack(cache, tmp_path):
    folder = cache / "ome_tubhiswt_4d" / "tubhiswt-4D" / "tubhiswt-4D"
    root = _experiment(
        tmp_path / "exp", {"ctrl/r1/tubhiswt_C0_TP0.ome.tif": folder / "tubhiswt_C0_TP0.ome.tif"}
    )
    report = preflight(root).metadata
    header = _header(report, "ctrl/r1/tubhiswt_C0_TP0.ome.tif")
    assert (header.axes, header.shape, header.page_count) == ("CTZYX", (2, 43, 10, 512, 512), 10)
    assert header.read_with_others  # its OME-XML names the other 85 files, which are not there
    assert _issue(report.issues, Z_STACK).paths == ("ctrl/r1/tubhiswt_C0_TP0.ome.tif",)


@pytest.mark.xfail(
    strict=True,
    reason="PP4: a lone file of a linked OME-TIFF set opens as the whole set (missing planes "
    "zeroed by tifffile); only the Z-stack refusal stops it today. Linked sets are out of scope "
    "(owner decision 10): to refuse by name "
    "before the gate opens.",
)
def test_a_lone_file_of_a_linked_set_is_refused_for_being_part_of_a_set(cache, tmp_path):
    folder = cache / "ome_tubhiswt_4d" / "tubhiswt-4D" / "tubhiswt-4D"
    root = _experiment(
        tmp_path / "exp", {"ctrl/r1/tubhiswt_C0_TP0.ome.tif": folder / "tubhiswt_C0_TP0.ome.tif"}
    )
    codes = {issue.code for issue in preflight(root).metadata.issues if issue.is_error}
    assert codes - {Z_STACK}


def test_the_tubhiswt_set_is_refused_as_one_image_over_several_files(cache, tmp_path):
    folder = cache / "ome_tubhiswt_4d" / "tubhiswt-4D" / "tubhiswt-4D"
    names = [f"tubhiswt_C{c}_TP{t}.ome.tif" for c in (0, 1) for t in (0, 1)]
    root = _experiment(tmp_path / "exp", {f"ctrl/r1/{name}": folder / name for name in names})
    issues = preflight(root).metadata.issues
    assert len(_issue(issues, SHARED).paths) == 4
    assert len(_issue(issues, Z_STACK).paths) == 4
