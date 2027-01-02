"""#749: the time between frames is reported, and differences are warnings that never stop a run."""

from __future__ import annotations

import json

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping, read_physical_sizes
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.frame_intervals import (
    CODE,
    FIELD,
    MISSING_CODE,
    ImageInterval,
    interval_rows,
    interval_warnings,
    same_time,
    time_text,
)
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


def missing(result):
    return [issue for issue in result.issues if issue.code == MISSING_CODE]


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
        "step_agrees": None,
    }
    assert report[FIELD]["tolerance"] == 0.01
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "Time between frames: 4 of 4 time series recorded (5 min)" in text
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "<h3>Time between frames</h3>" in page and "ImageJ finterval" in page
    # A time step is no length: it must not keep the pictures from the page.
    assert "Not shown" not in page and "data:image/webp;base64," in page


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
    assert not warnings(result)  # no different_frame_intervals: b is not compared
    (partial,) = missing(result)  # some record a time, others do not: a warning (18 Dec)
    assert not partial.is_error and partial.paths == ("drug/rep1/b.tif",)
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
    ("planes", "frames", "expected"),
    [
        (  # the TheZ filter: other depths' times must not mix in
            '<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="10"/>'
            '<Plane TheT="0" TheZ="1" DeltaT="3"/><Plane TheT="1" TheZ="1" DeltaT="99"/>',
            2,
            (10, 10, 10),
        ),
        (  # a full regular series
            '<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="10"/>'
            '<Plane TheT="2" DeltaT="20"/>',
            3,
            (10, 10, 10),
        ),
        (  # out of file order is fine when every frame is there once
            '<Plane TheT="2" DeltaT="20"/><Plane TheT="0" DeltaT="0"/>'
            '<Plane TheT="1" DeltaT="10"/>',
            3,
            (10, 10, 10),
        ),
        (
            '<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="2" DeltaTUnit="min"/>',
            2,
            (120,) * 3,
        ),
        # ip-B2: a missing middle frame must not make a two-frame span one step
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="2" DeltaT="20"/>', 3, None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="10"/>', 3, None),  # last missing
        ('<Plane TheT="1" DeltaT="10"/><Plane TheT="2" DeltaT="20"/>', 3, None),  # first missing
        (  # duplicate T entries, conflicting or not
            '<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="10"/>'
            '<Plane TheT="1" DeltaT="30"/><Plane TheT="2" DeltaT="20"/>',
            3,
            None,
        ),
        (
            '<Plane TheT="0" DeltaT="0"/><Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="10"/>',
            2,
            None,
        ),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="5" DeltaT="10"/>', 2, None),  # out of range
        (  # not increasing
            '<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="30"/>'
            '<Plane TheT="2" DeltaT="20"/>',
            3,
            None,
        ),
        ('<Plane TheT="0" DeltaT="5"/><Plane TheT="1" DeltaT="5"/>', 2, None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="10"/>', None, None),  # no SizeT
        ('<Plane TheT="1" TheC="1" DeltaT="5"/><Plane TheT="0" DeltaT="0"/>', 2, None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="2" DeltaTUnit="d"/>', 2, None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="NaN"/>', 2, None),
        ('<Plane TheT="0" DeltaT="0"/><Plane TheT="1" DeltaT="1e308" DeltaTUnit="h"/>', 2, None),
    ],
)
def test_plane_steps_need_every_frame_once_and_known_finite_increasing_times(
    planes, frames, expected
):
    from xml.etree import ElementTree

    size = "" if frames is None else f' SizeT="{frames}"'
    pixels = ElementTree.fromstring(f"<Pixels{size}>{planes}</Pixels>")
    for plane in pixels:  # schema-valid coordinates: the cases leave out only the zero ones
        plane.attrib.setdefault("TheC", "0")
        plane.attrib.setdefault("TheZ", "0")
    assert plane_steps(pixels) == expected


@pytest.mark.parametrize("missing", ["TheC", "TheZ", "TheT"])
def test_a_plane_without_a_required_index_is_not_timed(missing):
    """jj-B2: a missing TheC, TheZ or TheT is not read as 0, which would complete a series."""
    from xml.etree import ElementTree

    planes = [
        {"TheC": "0", "TheZ": "0", "TheT": "0", "DeltaT": "0"},
        {"TheC": "0", "TheZ": "0", "TheT": "1", "DeltaT": "10"},
    ]
    pixels = ElementTree.fromstring('<Pixels SizeT="2"/>')
    for attributes in planes:
        ElementTree.SubElement(pixels, "Plane", attributes)
    assert plane_steps(pixels) == (10, 10, 10)
    del pixels[0].attrib[missing]
    assert plane_steps(pixels) is None


@pytest.mark.parametrize("name", ["TheC", "TheZ", "TheT"])
@pytest.mark.parametrize(
    ("zero", "read"),
    [("00", True), ("+0", True), ("-0", True), (" 0\n", True)]
    + [("0.0", False), ("0_0", False), ("\u0660", False), ("", False), ("-1", False), ("x", False)],
)
def test_an_index_is_read_as_the_xml_integer_it_is(name, zero, read):
    """jn-S1: every spelling of 0 the OME schema allows is 0, and nothing else is."""
    from xml.etree import ElementTree

    pixels = ElementTree.fromstring(
        '<Pixels SizeT="2"><Plane TheC="0" TheZ="0" TheT="0" DeltaT="0"/>'
        '<Plane TheC="0" TheZ="0" TheT="1" DeltaT="10"/></Pixels>'
    )
    pixels[0].attrib[name] = zero
    assert plane_steps(pixels) == ((10, 10, 10) if read else None)


def test_a_malformed_frame_number_refuses_the_times_even_beside_a_complete_set():
    """A plane whose TheT is no integer contradicts the others: nothing is read from them."""
    from xml.etree import ElementTree

    pixels = ElementTree.fromstring(
        '<Pixels SizeT="2">'
        + "".join(
            f'<Plane TheC="0" TheZ="0" TheT="{t}" DeltaT="{d}"/>'
            for t, d in ((0, 0), (1, 10), ("1_0", 5))
        )
        + "</Pixels>"
    )
    assert plane_steps(pixels) is None


@pytest.mark.parametrize("name", ["TheC", "TheZ", "TheT", "SizeT"])
def test_an_index_with_more_digits_than_python_converts_is_not_an_integer(name):
    """``int`` raises above 4,300 digits: untrusted metadata must not stop the reading."""
    from xml.etree import ElementTree

    pixels = ElementTree.fromstring(
        '<Pixels SizeT="2"><Plane TheC="0" TheZ="0" TheT="0" DeltaT="0"/>'
        '<Plane TheC="0" TheZ="0" TheT="1" DeltaT="10"/></Pixels>'
    )
    assert plane_steps(pixels) == (10.0, 10.0, 10.0)
    (pixels if name == "SizeT" else pixels[1]).set(name, "1" * 5000)
    assert plane_steps(pixels) is None


def test_an_untrusted_size_t_allocates_nothing_in_proportion():
    """jj-B1: SizeT is read from the file, so it must never size a list."""
    import tracemalloc
    from xml.etree import ElementTree

    pixels = ElementTree.fromstring(
        '<Pixels SizeT="5000000"><Plane TheC="0" TheZ="0" TheT="0" DeltaT="0"/>'
        '<Plane TheC="0" TheZ="0" TheT="1" DeltaT="10"/></Pixels>'
    )
    tracemalloc.start()
    try:
        assert plane_steps(pixels) is None
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 1_000_000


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


def test_exactly_one_percent_is_the_same_time_and_beyond_it_is_not():
    assert same_time(100, 99) and same_time(99, 100)  # the edge: <= not <
    assert not same_time(100, 98.9)


def test_exactly_one_percent_in_a_run_is_not_a_warning(tmp_path):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", 100)
    write_imagej(root / "drug/rep1/b.tif", 99)
    result, _ = run(root, tmp_path / "out")
    assert not warnings(result)


def test_none_recording_a_time_is_a_report_line_only(tmp_path):
    root = tmp_path / "exp"
    write_imagej(root / "ctrl/rep1/a.tif", None)
    write_imagej(root / "drug/rep1/b.tif", None)
    out = tmp_path / "out"
    result, _ = run(root, out)
    assert not warnings(result) and not missing(result)
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "Time between frames: 0 of 2 time series recorded" in text
    assert "  drug/rep1/b.tif: no time between frames recorded" in text


def test_regularity_is_judged_within_five_percent_of_the_mean_step(tmp_path):
    root = tmp_path / "exp"
    write_ome(root / "ctrl/rep1/a.tif", None, (0, 10, 20.4))  # steps 10, 10.4: 2 % of 10.2
    write_ome(root / "ctrl/rep1/b.tif", None, (0, 10, 21.5))  # steps 10, 11.5: 7 % of 10.75
    out = tmp_path / "out"
    _, report = run(root, out)
    images = report[FIELD]["images"]
    assert images["ctrl/rep1/a.tif"]["regular"] is True  # not regular at 1 %
    assert images["ctrl/rep1/b.tif"]["regular"] is False
    assert (report[FIELD]["tolerance"], report[FIELD]["regularity_tolerance"]) == (0.01, 0.05)
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "compared within 1%" in text and "within 5% of the mean step" in text


def test_one_long_step_makes_frames_irregular_although_the_shortest_is_near_the_mean(tmp_path):
    root = tmp_path / "exp"
    times = [0, *(10 * k for k in range(1, 10)), 90 + 11.2]  # nine steps of 10, one of 11.2
    write_ome(root / "ctrl/rep1/a.tif", None, times, frames=11)
    _, report = run(root, tmp_path / "out")
    entry = report[FIELD]["images"]["ctrl/rep1/a.tif"]
    shortest, mean, longest = (entry["delta_t"][k] for k in ("shortest", "mean", "longest"))
    assert mean - shortest <= 0.05 * mean < longest - mean  # only the longest step is off
    assert entry["regular"] is False


def test_a_stated_step_that_disagrees_with_the_mean_delta_t_is_a_report_line(tmp_path):
    root = tmp_path / "exp"
    write_ome(root / "ctrl/rep1/a.tif", 10, (0, 12, 24))  # stated 10 s, mean 12 s
    write_ome(root / "ctrl/rep1/b.tif", 10, (0, 10, 20))  # agree
    out = tmp_path / "out"
    result, report = run(root, out)
    images = report[FIELD]["images"]
    assert images["ctrl/rep1/a.tif"]["step_agrees"] is False
    assert images["ctrl/rep1/b.tif"]["step_agrees"] is True
    assert images["ctrl/rep1/a.tif"]["seconds"] == 10  # the stated step still counts
    assert not warnings(result)
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "ctrl/rep1/a.tif: the stated time step (10 s) and the mean DeltaT (12 s)" in text
    assert "ctrl/rep1/b.tif: the stated" not in text


def test_a_single_frame_image_with_a_time_increment_shows_single_frame():
    entry = {"frames": 1, "seconds": 600.0, "source": "OME TimeIncrement", "delta_t": None}
    assert interval_rows({FIELD: {"images": {"s.tif": entry}}}) == [
        ("s.tif", "1", "single frame", "")
    ]


def test_an_empty_condition_label_names_the_experiment_folder():
    images = [
        ImageInterval("a.tif", ("", "", ""), 3, 60.0, "ImageJ finterval"),
        ImageInterval("b.tif", ("", "", ""), 3, 30.0, "ImageJ finterval"),
    ]
    (issue,) = interval_warnings(images)
    assert "the experiment folder: " in issue.message and "condition :" not in issue.message
