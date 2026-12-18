"""#749: the time between frames is reported, and differences are warnings that never stop a run."""

from __future__ import annotations

import json

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping, read_physical_sizes
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.frame_intervals import CODE, FIELD, time_text
from morphobricks_preprocessing.frame_times import plane_steps
from zarr_tree import write_ngff

RNG = np.random.default_rng(749)


def write_imagej(path, finterval, frames=3, tunit=None):
    """Write an ImageJ TYX image with ``finterval`` (left out when None)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {"axes": "TYX", "unit": "um"}
    if finterval is not None:
        metadata["finterval"] = finterval
    if tunit is not None:
        metadata["tunit"] = tunit
    data = RNG.integers(0, 200, (frames, 8, 8), dtype=np.uint8)
    tifffile.imwrite(path, data, imagej=True, resolution=(2, 2), metadata=metadata)
    return path


def ome_xml(increment=None, delta_t=(), frames=3):
    """Return OME-XML of a TYX image with a ``TimeIncrement`` and planes' ``DeltaT``."""
    step = "" if increment is None else f' TimeIncrement="{increment}" TimeIncrementUnit="s"'
    planes = "".join(
        f'<Plane TheC="0" TheZ="0" TheT="{t}" DeltaT="{value}" DeltaTUnit="s"/>'
        for t, value in enumerate(delta_t)
    )
    return (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06"><Image ID="Image:0">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint8" SizeX="8" SizeY="8" '
        f'SizeC="1" SizeZ="1" SizeT="{frames}" PhysicalSizeX="0.5" PhysicalSizeY="0.5"{step}>'
        '<Channel ID="Channel:0:0" SamplesPerPixel="1"/>'
        f'<TiffData IFD="0" PlaneCount="{frames}"/>{planes}</Pixels></Image></OME>'
    )


def write_ome(path, increment=None, delta_t=(), frames=3):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = RNG.integers(0, 200, (frames, 8, 8), dtype=np.uint8)
    tifffile.imwrite(
        path,
        data,
        description=ome_xml(increment, delta_t, frames),
        photometric="minisblack",
        metadata=None,
    )
    return path


def run(root, out, roles="TYX"):
    result = run_described(root, prefill_mapping(roles), output_folder=out)
    assert result.written  # never refused
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    return result, report


def warnings(result):
    return [issue for issue in result.issues if issue.code == CODE]


def test_a_uniform_interval_is_reported_and_not_a_warning(tmp_path):
    root = tmp_path / "exp"
    for rel in ("ctrl/rep1/a.tif", "ctrl/rep2/b.tif", "drug/rep1/c.tif"):
        write_imagej(root / rel, 300)
    write_imagej(root / "drug/rep2/d.tif", 5, tunit="min")  # the same 5 minutes
    out = tmp_path / "out"
    result, report = run(root, out)
    assert not warnings(result)
    entry = report[FIELD]["images"]["drug/rep2/d.tif"]
    assert entry == {
        "frames": 3,
        "seconds": 300.0,
        "source": "ImageJ finterval",
        "delta_t": None,
        "regular": None,
    }
    assert report[FIELD]["tolerance"] == 0.01
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "Time between frames: 4 of 4 time series recorded (5 min)" in text
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "<h3>Time between frames</h3>" in page and "ImageJ finterval" in page


def test_a_difference_within_tolerance_is_the_same_time(tmp_path):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", 60)
    write_imagej(root / "drug/rep1/b.tif", 60.5)  # 0.8 %
    result, _ = run(root, tmp_path / "out")
    assert not warnings(result)


def test_conditions_with_different_intervals_get_a_warning_and_the_run_goes_on(tmp_path):
    root = tmp_path / "exp"
    for rel in ("ctrl/rep1/a.tif", "ctrl/rep2/b.tif"):
        write_imagej(root / rel, 60)
    write_imagej(root / "drug/rep1/c.tif", 120)
    result, report = run(root, tmp_path / "out")
    (issue,) = warnings(result)
    assert not issue.is_error
    assert issue.paths == ("drug/rep1/c.tif",)
    assert (
        "differs between conditions: 60 s in the condition ctrl; 2 min in the condition drug"
        in (issue.message)
    )
    assert "within 1%" in issue.message
    assert [i["code"] for i in report["issues"]].count(CODE) == 1


def test_images_of_one_condition_with_different_intervals_name_their_repeats(tmp_path):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", 60)
    write_imagej(root / "ctrl/rep1/b.tif", 60)
    write_imagej(root / "ctrl/rep2/c.tif", 30)
    result, _ = run(root, tmp_path / "out")
    (issue,) = warnings(result)
    assert issue.paths == ("ctrl/rep2/c.tif",)
    assert (
        "differs between the images of the condition ctrl: 60 s (2 images in rep1/single); "
        "30 s (1 image in rep2/single)"
    ) in issue.message


def test_check_warns_too_without_an_error(tmp_path, capsys):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", 60)
    write_imagej(root / "drug/rep1/b.tif", 90)
    out = tmp_path / "out"
    run(root, out)
    capsys.readouterr()
    assert main(["check", str(root), "--output", str(out)]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert "The time between frames differs between conditions: 60 s" in said
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert report["step"] == "check" and FIELD in report


def test_missing_metadata_is_reported_not_compared_nor_refused(tmp_path):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", 60)
    write_imagej(root / "drug/rep1/b.tif", None)
    out = tmp_path / "out"
    result, report = run(root, out)
    assert not warnings(result)
    entry = report[FIELD]["images"]["drug/rep1/b.tif"]
    assert (entry["seconds"], entry["source"]) == (None, None)
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "Time between frames: 1 of 2 time series recorded (60 s)" in text
    assert "  drug/rep1/b.tif: no time between frames recorded" in text
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "not recorded" in page and "no time step in the image metadata" in page


def write_still(path, increment):
    """Write a single-frame OME-TIFF with a ``TimeIncrement``: tifffile reads it as YX."""
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {"axes": "TYX", "TimeIncrement": increment, "TimeIncrementUnit": "s"}
    tifffile.imwrite(
        path, RNG.integers(0, 9, (1, 8, 8), dtype=np.uint8), ome=True, metadata=metadata
    )


def test_single_frame_images_have_no_interval_and_are_not_compared(tmp_path):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", 60)
    write_still(root / "still/rep1/b.tif", 600)  # a time step, but one frame
    write_still(root / "still/rep1/c.tif", 60)
    out = tmp_path / "out"
    result = run_described(
        root, prefill_mapping("TYX"), output_folder=out, missing_as_singleton=True
    )
    assert result.written and not warnings(result)
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert report[FIELD]["images"]["still/rep1/b.tif"]["frames"] == 1
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "Time between frames: 1 of 1 time series recorded (60 s); 2 single-frame images" in text


def test_images_without_a_t_role_add_nothing_to_the_report(tmp_path):
    root = tmp_path / "exp"
    for rel in ("ctrl/rep1/a.tif", "drug/rep1/b.tif"):
        (root / rel).parent.mkdir(parents=True)
        tifffile.imwrite(root / rel, RNG.integers(0, 9, (8, 8), dtype=np.uint8))
    out = tmp_path / "out"
    result, report = run(root, out, roles="YX")
    assert FIELD not in report and not warnings(result)
    assert "Time between frames" not in (out / "report.html").read_text(encoding="utf-8")


def test_ome_delta_t_says_whether_frames_are_regular(tmp_path):
    regular = read_physical_sizes(write_ome(tmp_path / "a.tif", 10, (0, 10, 20)))
    assert (regular.t, regular.time_from, regular.delta_t) == (
        10,
        "OME TimeIncrement",
        (10, 10, 10),
    )
    late = read_physical_sizes(write_ome(tmp_path / "b.tif", None, (0, 10, 25)))
    assert (late.t, late.time_from, late.delta_t) == (None, None, (10, 12.5, 15))


def test_irregular_frames_are_reported_and_delta_t_gives_the_mean(tmp_path):
    root = tmp_path / "exp"
    write_ome(root / "ctrl/rep1/a.tif", 10, (0, 10, 20))
    write_ome(root / "ctrl/rep1/b.tif", None, (0, 10, 30))  # mean 15 s, not regular
    out = tmp_path / "out"
    result, report = run(root, out)
    entry = report[FIELD]["images"]["ctrl/rep1/b.tif"]
    assert entry["source"] == "OME Plane DeltaT (mean)" and entry["seconds"] == 15
    assert entry["regular"] is False
    assert entry["delta_t"] == {"shortest": 10, "mean": 15, "longest": 20}
    assert report[FIELD]["images"]["ctrl/rep1/a.tif"]["regular"] is True
    (issue,) = warnings(result)
    assert issue.paths == ("ctrl/rep1/b.tif",)  # 10 s and 15 s: the tie keeps the shorter
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "  ctrl/rep1/b.tif: frames not regular (OME Plane DeltaT (mean); frame times" in text


@pytest.mark.parametrize(
    ("planes", "expected"),
    [
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="2" DeltaTUnit="min"/>', (120,) * 3),
        ('<Plane TheT="1" TheC="1" DeltaT="5"/><Plane TheT="0" DeltaT="0"/>', None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="2" DeltaTUnit="d"/>', None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="NaN"/>', None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="1e308" DeltaTUnit="h"/>', None),
    ],
)
def test_plane_steps_read_only_known_finite_times(planes, expected):
    from xml.etree import ElementTree

    assert plane_steps(ElementTree.fromstring(f"<Pixels>{planes}</Pixels>")) == expected


def test_an_ome_zarr_time_scale_is_read_with_its_source(tmp_path):
    root = tmp_path / "exp"
    data = RNG.integers(0, 200, (3, 8, 8), dtype=np.uint8)
    for rel, step in (("ctrl/rep1/a.ome.zarr", 2.0), ("drug/rep1/b.ome.zarr", 4.0)):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        write_ngff(
            root / rel, data, "tyx", scale=[step, 1, 1], units={"t": "minute", "y": "micrometer"}
        )
    result, report = run(root, tmp_path / "out")
    entry = report[FIELD]["images"]["drug/rep1/b.ome.zarr"]
    assert (entry["seconds"], entry["source"]) == (240.0, "OME-NGFF scale")
    (issue,) = warnings(result)
    assert issue.paths == ("drug/rep1/b.ome.zarr",)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(0.05, "50 ms"), (90, "90 s"), (300, "5 min"), (7200, "2 h")],
)
def test_times_are_shown_in_a_readable_unit(seconds, text):
    assert time_text(seconds) == text
