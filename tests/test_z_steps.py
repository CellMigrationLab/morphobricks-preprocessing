"""#750: the Z step is reported, and differences are warnings that never stop a run."""

from __future__ import annotations

import json
from xml.etree import ElementTree

import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping, read_physical_sizes
from morphobricks_preprocessing.frame_times import plane_spacing
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.step_groups import same_step
from morphobricks_preprocessing.z_steps import (
    CODE,
    FIELD,
    Z_STEP_TOLERANCE,
    ImageZStep,
    z_step_lines,
    z_step_rows,
)
from volume_tree import stack


def pixels_xml(heights=(), z_step=0.5, unit="µm", planes=4, more=""):
    """Return OME-XML of a ZYX image: its Z step (None: none) and the planes' ``PositionZ``."""
    step = "" if z_step is None else f' PhysicalSizeZ="{z_step}"'
    given = "" if unit is None else f' PositionZUnit="{unit}"'
    found = "".join(
        f'<Plane TheC="0" TheT="0" TheZ="{z}" PositionZ="{height}"{given}/>'
        for z, height in enumerate(heights)
    )
    return (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06"><Image ID="Image:0">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYZCT" Type="uint16" SizeX="8" SizeY="6" '
        f'SizeC="1" SizeZ="{planes}" SizeT="1" PhysicalSizeX="0.1" PhysicalSizeY="0.1"{step}>'
        '<Channel ID="Channel:0:0" SamplesPerPixel="1"/>'
        f'<TiffData IFD="0" PlaneCount="{planes}"/>{found}{more}</Pixels></Image></OME>'
    )


def write(path, *heights, **kwargs):
    path.parent.mkdir(parents=True, exist_ok=True)
    xml = pixels_xml(heights, **kwargs).encode()
    data = stack(z=kwargs.get("planes", 4))
    tifffile.imwrite(path, data, description=xml, photometric="minisblack", metadata=None)
    return path


def run(tmp_path, axes="ZYX"):
    out = tmp_path / "out"
    mode = RunMode("restart", workers=1, keep_z_stacks=True)
    result = run_described(tmp_path / "exp", prefill_mapping(axes), output_folder=out, mode=mode)
    assert result.written, [i.message for i in result.issues if i.is_error]
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    return [i for i in result.issues if i.code == CODE], report, out


def spacing(*heights, **kwargs):
    root = ElementTree.fromstring(pixels_xml(heights, planes=len(heights), **kwargs))
    return plane_spacing(root[0][0])


def test_the_step_its_source_and_even_planes_are_reported(tmp_path):
    write(tmp_path / "exp/ctrl/rep1/a.ome.tif", 10, 10.5, 11, 11.5)
    write(tmp_path / "exp/drug/rep1/b.ome.tif", z_step=0.504)  # 0.8 %: the same step
    found, report, out = run(tmp_path)
    assert found == []
    assert report[FIELD]["tolerance"] == 0.01 and report[FIELD]["even_tolerance"] == 0.05
    assert report[FIELD]["images"]["ctrl/rep1/a.ome.tif"] == {
        "planes": 4,
        "micrometers": 0.5,
        "source": "header",
        "positions": {"shortest": 0.5, "mean": 0.5, "longest": 0.5, "in_micrometers": True},
        "evenly_spaced": True,
        "step_agrees": True,
    }
    assert z_step_rows(report)[1][4] == "plane positions not recorded"
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "Z step: 2 of 2 Z-stacks recorded (0.5 micrometres to 0.504 micrometres)" in text
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "<h3>Z step</h3>" in page and "evenly spaced, 0.5 micrometres apart" in page


def test_a_condition_whose_steps_differ_names_its_repeats_and_the_run_goes_on(tmp_path):
    for repeat, step in (("rep1", 0.5), ("rep2", 0.5), ("rep3", 1)):
        write(tmp_path / f"exp/ctrl/{repeat}/a.ome.tif", z_step=step)
    (issue,), _, _ = run(tmp_path)
    assert not issue.is_error and issue.paths == ("ctrl/rep3/a.ome.tif",)
    assert (
        "differs between the images of the condition ctrl: 0.5 micrometres (2 images in "
        "rep1/single, rep2/single); 1 micrometres (1 image in rep3/single) (steps within 1%"
    ) in issue.message
    assert issue.message.isascii() and "calibration.csv" in issue.action


def test_conditions_whose_steps_differ_are_named(tmp_path):
    write(tmp_path / "exp/ctrl/rep1/a.ome.tif")
    write(tmp_path / "exp/drug/rep1/b.ome.tif", z_step=0.51)  # 2 %
    (issue,), report, _ = run(tmp_path)
    assert "0.5 micrometres in the condition ctrl; 0.51 micrometres in the" in issue.message
    assert [i["code"] for i in report["issues"]].count("different_pixel_sizes") == 0


def test_a_stated_step_is_the_one_compared(tmp_path):
    write(tmp_path / "exp/ctrl/rep1/a.ome.tif")
    write(tmp_path / "exp/drug/rep1/b.ome.tif", z_step=1)
    (tmp_path / "out").mkdir()
    stated = "target,axis,size,unit\ndrug,Z,0.5,um\n"
    (tmp_path / "out/calibration.csv").write_text(stated, encoding="utf-8")
    found, report, _ = run(tmp_path)
    assert found == [] and z_step_rows(report)[1][3] == "stated in calibration.csv"


def test_an_image_without_a_step_is_said_plainly_and_positions_never_give_one(tmp_path):
    write(tmp_path / "exp/ctrl/rep1/a.ome.tif", 0, 2, 4, 6, z_step=None)
    write(tmp_path / "exp/ctrl/rep1/b.ome.tif", z_step=None)
    found, report, _ = run(tmp_path)
    assert found == []
    assert "Z step: 0 of 2 Z-stacks recorded." in z_step_lines(report)[0]
    assert "  ctrl/rep1/a.ome.tif: no Z step recorded" in z_step_lines(report)
    assert read_physical_sizes(tmp_path / "exp/ctrl/rep1/a.ome.tif").z is None


def test_uneven_planes_and_a_step_that_disagrees_are_report_lines(tmp_path):
    write(tmp_path / "exp/ctrl/rep1/a.ome.tif", 0, 0.5, 1.5, 2)
    write(tmp_path / "exp/ctrl/rep1/b.ome.tif", 0, 1, 2, 3)
    _, report, _ = run(tmp_path)
    uneven, other = z_step_lines(report)[1:]
    assert "not evenly spaced, 0.5 micrometres to 1 micrometres apart" in uneven
    assert "the Z step differs from the mean distance, 1 micrometres" in other


def test_single_planes_have_no_step(tmp_path):
    write(tmp_path / "exp/ctrl/rep1/a.ome.tif", planes=1)
    _, report, out = run(tmp_path, "YX")
    assert FIELD not in report
    assert "<h3>Z step</h3>" not in (out / "report.html").read_text(encoding="utf-8")


def test_positions_down_and_without_a_length_unit_can_still_be_compared():
    assert spacing(3, 2, 1) == (1, 1, 1, "micrometer")
    assert spacing(1, 2, 4, unit=None) == (1, 1.5, 2, None)  # OME's "reference frame"
    entry = ImageZStep("a", ("", "", ""), 3, 0.5, "header", (1, 1.5, 2)).to_data()
    assert entry["evenly_spaced"] is False and entry["step_agrees"] is None
    (row,) = z_step_rows({FIELD: {"images": {"a": entry}}})
    assert row[4] == "not evenly spaced, 0.667 to 1.33 times the mean distance"


@pytest.mark.parametrize("heights", [(1,), (1, 1, 2), (1, 3, 2), (1, "nan", 3), (1, "x", 3)])
def test_positions_that_are_no_stack_are_not_used(heights):
    assert spacing(*heights) is None


def test_missing_repeated_or_mixed_positions_are_not_used():
    plane = '<Plane TheC="0" TheT="0" TheZ="{}" PositionZ="9" PositionZUnit="{}"/>'
    for z, unit in ((1, "µm"), (4, "µm"), (3, "mm")):
        xml = pixels_xml((0, 1, 2), more=plane.format(z, unit))
        assert plane_spacing(ElementTree.fromstring(xml)[0][0]) is None
    assert plane_spacing(ElementTree.fromstring(pixels_xml((0, 1, 2)))[0][0]) is None


@pytest.mark.parametrize(("longest", "even"), [(1.049, True), (1.06, False)])
def test_even_means_within_five_percent_of_the_mean(longest, even):
    image = ImageZStep("a", ("", "", ""), 9, None, None, (1.0, 1.0, longest))
    assert image.even is even


@pytest.mark.parametrize(
    ("heights", "steps", "even"),
    [
        (("0", "0.95", "2"), (0.95, 1.0, 1.05), True),
        (("5012.2", "5012.39", "5012.6"), (0.19, 0.2, 0.21), True),  # 0.2 um, written to 0.01
        (("5012.6", "5012.39", "5012.2"), (0.19, 0.2, 0.21), True),
        (("5012.200", "5012.389", "5012.600"), (0.189, 0.2, 0.211), False),
    ],
)
def test_exactly_five_percent_is_even_wherever_the_stage_is(heights, steps, even):
    *found, unit = spacing(*heights)
    assert found == pytest.approx(steps, abs=1e-11) and unit == "micrometer"
    assert ImageZStep("a", ("", "", ""), 3, None, None, tuple(found), True).even is even


def test_exactly_one_percent_is_the_same_step():
    for a, b in ((0.99, 1), (0.198, 0.2), (0.297, 0.3), (0.495, 0.5)):
        assert same_step(a, b, Z_STEP_TOLERANCE) and same_step(b, a, Z_STEP_TOLERANCE)
    assert not same_step(0.9899, 1, Z_STEP_TOLERANCE)
