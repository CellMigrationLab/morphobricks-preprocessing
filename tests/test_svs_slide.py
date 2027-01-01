"""Aperio SVS slides: the baseline image is read, nothing else (issue #294, owner 12 Dec 2026).

The files are small synthetic SVS-like TIFFs written with tifffile in the layout Aperio uses
(tiled baseline with an ``Aperio`` description, a thumbnail, a reduced level, a label and a
macro image). No real slide is used: CMU-1.svs is 177 MB and is not downloaded by the suite.
"""

from pathlib import Path

import numpy as np
import pytest
import tifffile
from imagecodecs import DeflateError

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, prefill_mapping, read_physical_sizes
from morphobricks_preprocessing.conversion import convert_experiment
from morphobricks_preprocessing.discovery import discover_experiment
from morphobricks_preprocessing.image_names import position_id
from morphobricks_preprocessing.metadata import check_metadata, inspect_image
from morphobricks_preprocessing.ome_zarr_copy import zarr_copy_name
from morphobricks_preprocessing.planes import plane_layout
from morphobricks_preprocessing.projection import Projection
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run_inputs import RunInputs
from morphobricks_preprocessing.windows import WindowLevelError
from tiff_tree import write_data, write_file
from zarr_tree import needs_zarr3

DESCRIPTION = "Aperio Image Library v12.0.15\r\n64x48 (16x16) RGB|AppMag = 20|MPP = {mpp}"
CALIBRATED = DESCRIPTION.format(mpp="0.4990")
SHAPE = (48, 64)


def write_svs(path, seed=0, description=CALIBRATED, extra_page=False, focal_planes=1):
    """Write an SVS-like slide; return its baseline (Y, X, RGB) and the associated pages."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    base = np.random.default_rng(seed).integers(0, 255, (*SHAPE, 3), dtype=np.uint8)
    rgb = {"photometric": "rgb", "metadata": None, "compression": "zlib"}
    with tifffile.TiffWriter(path) as tif:
        tif.write(base, tile=(16, 16), description=description, **rgb)
        tif.write(base[::4, ::4].copy(), description="Aperio thumbnail", **rgb)
        for _ in range(focal_planes - 1):  # more baseline pages: a Z axis (ZYXS)
            tif.write(base, tile=(16, 16), description="Aperio plane", **rgb)
        for _ in range(focal_planes):  # the reduced level has the same focal planes
            tif.write(base[::2, ::2].copy(), tile=(16, 16), description="Aperio level", **rgb)
        tif.write(base[:8, :8].copy(), subfiletype=1, description="Aperio label", **rgb)
        tif.write(base[:8, :16].copy(), subfiletype=9, description="Aperio macro", **rgb)
        if extra_page:  # a page tifffile places in no series
            tif.write(base[:4, :4].copy(), subfiletype=1, **rgb)
    return base


def spoil_all_but_the_baseline(path):
    """Overwrite the compressed data of every page but the first: decoding any of them fails."""
    with tifffile.TiffFile(path) as tif:
        pieces = [
            (offset, count)
            for page in tif.pages[1:]
            for offset, count in zip(page.dataoffsets, page.databytecounts, strict=True)
        ]
    with open(path, "r+b") as handle:
        for offset, count in pieces:
            handle.seek(offset)
            handle.write(b"\xff" * count)


def issue_codes(files):
    return [issue.code for issue in check_metadata(files)]


def test_a_slide_is_one_rgb_image_its_baseline(tmp_path):
    write_svs(tmp_path / "slide.svs")
    meta = inspect_image(tmp_path / "slide.svs", "slide.svs")
    assert meta.readable and (meta.axes, meta.shape) == ("YXS", (*SHAPE, 3))
    assert meta.series_count == 4 and meta.ignored_series == ("Thumbnail", "Label", "Macro")
    assert meta.rgb_samples and meta.photometric == "rgb"
    issues = check_metadata([meta])
    assert [(i.code, i.severity.value) for i in issues] == [("svs_baseline_only", "warning")]
    assert issues[0].paths == ("slide.svs",)
    assert "(thumbnail, label, macro) are not read" in issues[0].message


def test_the_pixel_size_is_the_aperio_mpp(tmp_path):
    write_svs(tmp_path / "slide.svs")
    for sizes in (
        read_physical_sizes(tmp_path / "slide.svs"),
        inspect_image(tmp_path / "slide.svs").physical_sizes,
    ):
        assert (sizes.x, sizes.y, sizes.z, sizes.t) == (0.499, 0.499, None, None)
        assert sizes.unit("X") == sizes.unit("Y") == "micrometer" and sizes.invalid is None


def test_without_an_mpp_the_slide_is_uncalibrated(tmp_path):
    write_svs(tmp_path / "slide.svs", description="Aperio Image Library v12.0.15|AppMag = 20")
    meta = inspect_image(tmp_path / "slide.svs")
    assert (meta.physical_sizes.x, meta.physical_sizes.y, meta.physical_sizes.invalid) == (
        None,
        None,
        None,
    )  # never inferred from the magnification
    assert issue_codes([meta]) == ["svs_baseline_only"]


@pytest.mark.parametrize(
    ("description", "named"),
    [
        (DESCRIPTION.format(mpp="0"), "'0' is not a positive finite number"),
        (DESCRIPTION.format(mpp="about half"), "'about half' is not a positive finite number"),
        (DESCRIPTION.format(mpp="0.25|MPP = 0.5"), "given with different values (0.25, 0.5)"),
    ],
)
def test_an_unusable_mpp_gives_no_size_and_is_named(tmp_path, description, named):
    write_svs(tmp_path / "slide.svs", description=description)
    meta = inspect_image(tmp_path / "slide.svs", "slide.svs")
    assert (meta.physical_sizes.x, meta.physical_sizes.y) == (None, None)
    assert "Aperio MPP" in meta.physical_sizes.invalid and named in meta.physical_sizes.invalid
    found = {i.code: i for i in check_metadata([meta])}
    assert set(found) == {"svs_baseline_only", "invalid_physical_calibration"}
    assert found["invalid_physical_calibration"].paths == ("slide.svs",)


def test_an_mpp_given_twice_alike_is_used(tmp_path):
    write_svs(tmp_path / "slide.svs", description=DESCRIPTION.format(mpp="0.25|MPP = 0.25"))
    assert read_physical_sizes(tmp_path / "slide.svs").x == 0.25


def test_other_multi_series_files_keep_the_refusal(tmp_path):
    write_svs(tmp_path / "slide.svs")
    (tmp_path / "renamed.tif").write_bytes((tmp_path / "slide.svs").read_bytes())
    write_svs(tmp_path / "unplaced.svs", extra_page=True)  # a page outside every series
    with tifffile.TiffWriter(tmp_path / "two.tif") as tif:  # two shaped series, not SVS
        tif.write(np.zeros((8, 8), np.uint8), photometric="minisblack")
        tif.write(np.ones((8, 8), np.uint8), photometric="minisblack")
    files = [inspect_image(tmp_path / n, n) for n in ("renamed.tif", "unplaced.svs", "two.tif")]
    assert [f.ignored_series for f in files] == [(), (), ()]
    found = {i.code: i for i in check_metadata(files)}
    assert "svs_baseline_only" not in found
    assert found["multiple_series"].paths == ("renamed.tif", "two.tif", "unplaced.svs")


def test_a_svs_name_that_is_not_aperio_svs_is_not_read(tmp_path):
    write_data(tmp_path / "plain.svs", np.zeros((8, 8), np.uint8))
    meta = inspect_image(tmp_path / "plain.svs", "plain.svs")
    assert not meta.readable and "does not identify it as Aperio SVS" in meta.error
    assert issue_codes([meta]) == ["unreadable_tiff"]


def test_discovery_takes_svs_slides_and_still_skips_ndpi(tmp_path):
    write_svs(tmp_path / "ctrl" / "rep1" / "Slide.SVS")
    write_file(tmp_path / "ctrl" / "rep1" / "other.ndpi")
    found = discover_experiment(tmp_path)
    assert found.images == ("ctrl/rep1/Slide.SVS",)
    skipped = [i for i in found.issues if i.code == "non_tiff_file"]
    assert [i.paths for i in skipped] == [("ctrl/rep1/other.ndpi",)]
    assert position_id("ctrl/rep1/Slide.SVS") == "Slide"


def test_a_slide_and_a_tiff_of_one_name_are_one_position(tmp_path):
    write_svs(tmp_path / "ctrl" / "slide.svs")
    write_data(tmp_path / "ctrl" / "slide.tif", np.zeros((8, 8), np.uint8))
    codes = [i.code for i in discover_experiment(tmp_path).issues]
    assert "duplicate_position_id" in codes


@pytest.fixture
def slide_run(tmp_path):
    """A described run of two slides whose associated pages cannot be decoded."""
    root, bases = tmp_path / "exp", {}
    for seed, rel in enumerate(("ctrl/rep1/s1.svs", "drug/rep1/s1.svs")):
        bases[rel] = write_svs(root / rel, seed=seed)
        spoil_all_but_the_baseline(root / rel)
    output = tmp_path / "out"
    result = run_described(
        root,
        prefill_mapping("YXS"),
        output_folder=output,
        image_type="rgb",
        mode=RunMode("restart", verify_content=True),
    )
    return root, output, bases, result


def test_a_run_reads_the_baseline_only(slide_run):
    root, output, bases, result = slide_run
    with tifffile.TiffFile(root / "ctrl/rep1/s1.svs") as tif, pytest.raises(DeflateError):
        tif.series[2].asarray()  # the label cannot be decoded: the run never decodes it
    assert result.written
    assert [i.code for i in result.issues] == ["svs_baseline_only"]
    inputs = RunInputs.open(output, verify_content=True)
    for fov in inputs.fovs():
        assert fov.channel_ids == ("R", "G", "B")
        baseline = np.moveaxis(bases[fov.relative_path], -1, 0)
        assert inputs.read_plane(fov).tobytes() == baseline.tobytes()
        window = inputs.read_window(fov, t=0, z=0, bounds=(5, 40, 3, 50), channels=["B", "R"])
        assert window.tobytes() == baseline[[2, 0], 5:40, 3:50].tobytes()
        with pytest.raises(WindowLevelError):  # the reduced levels are never read
            inputs.read_window(fov, t=0, z=0, bounds=(0, 4, 0, 4), channels=["R"], level=1)


def test_windows_equal_tifffile_reads_of_the_baseline(tmp_path):
    path = tmp_path / "exp" / "ctrl" / "s1.svs"
    write_svs(path)
    output = tmp_path / "out"
    run_described(tmp_path / "exp", prefill_mapping("YXS"), output_folder=output, image_type="rgb")
    with tifffile.TiffFile(path) as tif:
        direct = np.moveaxis(tif.series[0].asarray(), -1, 0)
    inputs = RunInputs.open(output)
    fov = inputs.fovs()[0]
    for bounds in ((0, 48, 0, 64), (15, 33, 15, 49), (47, 48, 0, 1)):
        y0, y1, x0, x1 = bounds
        window = inputs.read_window(fov, t=0, z=0, bounds=bounds, channels=fov.channel_ids)
        assert window.tobytes() == direct[:, y0:y1, x0:x1].tobytes()


def test_planes_read_in_blocks_are_the_baseline_too(tmp_path):
    root = tmp_path / "exp"
    write_svs(root / "ctrl" / "s1.svs")
    spoil_all_but_the_baseline(root / "ctrl" / "s1.svs")
    mapping = prefill_mapping("YXS")
    smallest = plane_layout(root / "ctrl" / "s1.svs", mapping, memory_limit=1)
    whole = run_described(root, mapping, output_folder=tmp_path / "a")
    blocks = run_described(
        root, mapping, output_folder=tmp_path / "b", memory_limit=smallest.block_memory_estimate
    )
    assert "planes_read_in_blocks" in [i.code for i in blocks.issues]
    assert whole.csv_path.read_bytes() == blocks.csv_path.read_bytes()


@needs_zarr3
def test_an_ome_zarr_copy_holds_the_baseline_only(slide_run):
    zarr = pytest.importorskip("zarr")
    root, _, bases, _ = slide_run
    result = convert_experiment(
        root, prefill_mapping("YXS"), root.parent / "copies", store="ome-zarr"
    )
    assert result.written and result.converted == ("ctrl/rep1/s1.ome.zarr", "drug/rep1/s1.ome.zarr")
    for rel, base in bases.items():
        group = zarr.open_group(str(root.parent / "copies" / zarr_copy_name(rel)), mode="r")
        datasets = group.attrs["ome"]["multiscales"][0]["datasets"]
        assert [d["path"] for d in datasets] == ["0"]
        assert datasets[0]["coordinateTransformations"][0]["scale"] == [1.0, 0.499, 0.499]
        assert np.asarray(group["0"]).tobytes() == np.moveaxis(base, -1, 0).tobytes()


def test_an_ome_tiff_conversion_copies_a_slide_as_it_is(slide_run):
    root, _, _, _ = slide_run
    result = convert_experiment(root, prefill_mapping("YXS"), root.parent / "copies")
    assert result.written and result.converted == ()
    assert result.copied == ("ctrl/rep1/s1.svs", "drug/rep1/s1.svs")
    for rel in result.copied:
        assert (root.parent / "copies" / rel).read_bytes() == (root / rel).read_bytes()


def test_an_aperio_tiff_named_tif_has_no_mpp_size(tmp_path):
    path = tmp_path / "single.tif"  # one series: read as a plain TIFF, uncalibrated as before
    with tifffile.TiffWriter(path) as tif:
        tif.write(np.zeros((32, 32, 3), np.uint8), tile=(16, 16), photometric="rgb",
                  description=CALIBRATED, metadata=None)  # fmt: skip
    meta = inspect_image(path, "single.tif")
    assert meta.series_count == 1 and meta.ignored_series == ()
    sizes = read_physical_sizes(path)
    assert (sizes.x, sizes.y, sizes.invalid) == (None, None, None)
    assert meta.physical_sizes == sizes


def nothing_written(copies):
    return not copies.exists() or not any(copies.iterdir())


def test_a_slide_to_convert_to_ome_tiff_is_refused_before_writing(tmp_path):
    root, copies = tmp_path / "exp", tmp_path / "copies"
    write_svs(root / "ctrl" / "s1.svs")
    swapped = AxisMapping("YXS", ("X", "Y", "C"))  # an axis error: the slide would be converted
    result = convert_experiment(root, swapped, copies)
    assert not result.written and nothing_written(copies)
    refused = [i for i in result.issues if i.is_error]
    assert [(i.code, i.paths) for i in refused] == [("svs_needs_ome_zarr_copy", ("ctrl/s1.svs",))]
    assert "--store ome-zarr" in refused[0].action


@needs_zarr3
def test_a_slide_to_project_to_ome_tiff_is_refused_before_writing(tmp_path):
    root, copies = tmp_path / "exp", tmp_path / "copies"
    write_svs(root / "ctrl" / "s1.svs", focal_planes=2)
    assert inspect_image(root / "ctrl" / "s1.svs").axes == "ZYXS"
    mapping = AxisMapping("ZYXS", ("Z", "Y", "X", "C"))
    result = convert_experiment(root, mapping, copies, projection=Projection("max"))
    assert not result.written and nothing_written(copies)
    codes = [i.code for i in result.issues if i.is_error]
    assert codes == ["svs_needs_ome_zarr_copy"]
    as_zarr = convert_experiment(
        root, mapping, tmp_path / "zarr", projection=Projection("max"), store="ome-zarr"
    )
    assert as_zarr.written and as_zarr.projected == ("ctrl/s1.ome.zarr",)
