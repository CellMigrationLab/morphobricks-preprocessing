"""#555: a TIFF time step is always validated; one in an unknown unit is named, never dropped."""

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import inspect_images, read_physical_sizes


def ome_xml(increment, unit):
    """Return OME-XML of a TYX image calibrated in X and Y, with the given time step."""
    step = "" if increment is None else f' TimeIncrement="{increment}"'
    step += "" if unit is None else f' TimeIncrementUnit="{unit}"'
    return (
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06"><Image ID="Image:0">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint8" SizeX="4" SizeY="4" '
        f'SizeC="1" SizeZ="1" SizeT="3" PhysicalSizeX="0.5" PhysicalSizeY="0.5"{step}>'
        '<Channel ID="Channel:0:0" SamplesPerPixel="1"/></Pixels></Image></OME>'
    )


def write_ome(path, increment, unit):
    tifffile.imwrite(path, np.zeros((3, 4, 4), np.uint8), description=ome_xml(increment, unit))
    return path


def write_imagej(path, finterval, tunit):
    metadata = {"axes": "TYX", "unit": "um", "finterval": finterval}
    if tunit is not None:
        metadata["tunit"] = tunit
    tifffile.imwrite(
        path, np.zeros((3, 4, 4), np.uint8), imagej=True, resolution=(2, 2), metadata=metadata
    )
    return path


@pytest.mark.parametrize("write", [write_ome, write_imagej])
@pytest.mark.parametrize("unit", ["d", "day", "fortnight", ""])
def test_a_valid_time_step_in_an_unknown_unit_is_named_not_dropped(tmp_path, write, unit):
    sizes = read_physical_sizes(write(tmp_path / "a.tif", 2, unit))
    assert (sizes.t, sizes.time_unit) == (None, None)  # never read as seconds
    assert sizes.unsupported_units == (("T", unit),)
    assert sizes.invalid is None
    assert sizes.x == 0.5


@pytest.mark.parametrize("write", [write_ome, write_imagej])
@pytest.mark.parametrize("unit", ["d", "sec"])
@pytest.mark.parametrize("value", ["NaN", "-2", "inf", "0"])
def test_an_invalid_time_step_is_named_whatever_its_unit(tmp_path, write, unit, value):
    number = float(value)
    if write is write_ome and unit == "sec":
        unit = "s"
    sizes = read_physical_sizes(
        write(tmp_path / "a.tif", value if write is write_ome else number, unit)
    )
    assert sizes.t is None
    assert "T: the size" in (sizes.invalid or "")
    assert sizes.unsupported_units == ()


@pytest.mark.parametrize("write", [write_ome, write_imagej])
def test_known_units_and_absent_steps_are_unchanged(tmp_path, write):
    known = read_physical_sizes(write(tmp_path / "a.tif", 2, "s" if write is write_ome else "sec"))
    assert (known.t, known.time_unit, known.unsupported_units) == (2.0, "second", ())
    default = read_physical_sizes(write(tmp_path / "b.tif", 2, None))  # the format's default
    assert (default.t, default.time_unit, default.unsupported_units) == (2.0, "second", ())


def test_an_absent_ome_time_step_in_an_unknown_unit_is_not_reported(tmp_path):
    sizes = read_physical_sizes(write_ome(tmp_path / "a.tif", None, "d"))
    assert (sizes.t, sizes.invalid, sizes.unsupported_units) == (None, None, ())


def test_the_folder_check_names_the_time_unit_when_x_and_y_are_calibrated(tmp_path):
    write_ome(tmp_path / "a.tif", 2, "d")
    report = inspect_images(tmp_path, ["a.tif"])
    (found,) = [i for i in report.issues if i.code == "unsupported_pixel_size_unit"]
    assert found.paths == ("a.tif",)
    assert "T in 'd'" in found.message
    assert "cannot be stated in calibration.csv" in found.action


@pytest.mark.parametrize(
    ("tunit", "name"),
    [
        ("hr", "hour"),
        ("msec", "millisecond"),
        ("minute", "minute"),
        ("\\u00B5sec", "microsecond"),  # as ImageJ writes a typed "usec" (ImageProperties)
        ("HR", "hour"),  # names no other unit is spelled as are read in any case
        ("Hr", "hour"),
        ("SEC", "second"),
        ("Sec", "second"),
        ("MIN", "minute"),
        ("Minute", "minute"),
    ],
)
def test_imagej_time_unit_spellings_are_known(tmp_path, tunit, name):
    sizes = read_physical_sizes(write_imagej(tmp_path / "a.tif", 2, tunit))
    assert (sizes.t, sizes.time_unit, sizes.unsupported_units) == (2.0, name, ())


@pytest.mark.parametrize(
    "tunit",
    # Ms and Msec: megasecond; S: siemens; H: henry; uS, \u00B5S: microsiemens; Ns: newton
    # second; MS and MSEC: milli or mega. Never read as the lower-case unit (owner, 13 Dec 2026).
    ["Ms", "MS", "Msec", "MSEC", "S", "H", "US", "uS", "\\u00B5S", "\\u00B5SEC", "Ns", "NS"],
)
def test_imagej_time_units_whose_case_is_their_meaning_are_matched_exactly(tmp_path, tunit):
    sizes = read_physical_sizes(write_imagej(tmp_path / "a.tif", 2, tunit))
    written = tunit.replace("\\u00B5", "\u00b5")
    assert (sizes.t, sizes.time_unit, sizes.unsupported_units) == (None, None, (("T", written),))


def test_an_imagej_megasecond_is_named_not_read_as_milliseconds(tmp_path):
    write_imagej(tmp_path / "a.tif", 2, "Ms")
    report = inspect_images(tmp_path, ["a.tif"])
    (found,) = [i for i in report.issues if i.code == "unsupported_pixel_size_unit"]
    assert "T in 'Ms'" in found.message


def test_usec_is_not_an_imagej_time_unit(tmp_path):
    sizes = read_physical_sizes(write_imagej(tmp_path / "a.tif", 2, "usec"))
    assert (sizes.t, sizes.unsupported_units) == (None, (("T", "usec"),))


@pytest.mark.parametrize("unit", ["hr", "msec", "minute", "µsec"])
def test_imagej_only_spellings_are_not_read_in_ome_xml(tmp_path, unit):
    path = tmp_path / "a.tif"  # UTF-8 bytes: tifffile writes text descriptions as ASCII
    tifffile.imwrite(path, np.zeros((3, 4, 4), np.uint8), description=ome_xml(2, unit).encode())
    sizes = read_physical_sizes(path)
    assert (sizes.t, sizes.unsupported_units) == (None, (("T", unit),))


def _unit_message(tmp_path, xml):
    tifffile.imwrite(tmp_path / "a.tif", np.zeros((3, 4, 4), np.uint8), description=xml)
    report = inspect_images(tmp_path, ["a.tif"])
    (found,) = [i for i in report.issues if i.code == "unsupported_pixel_size_unit"]
    return found.message


def test_the_message_names_the_time_units_for_a_time_step(tmp_path):
    message = _unit_message(tmp_path, ome_xml(2, "d"))
    assert "nanoseconds, microseconds, milliseconds, seconds, minutes or hours" in message
    assert "Only pm" not in message  # no length units for a time step
    assert message.isascii()


def test_the_message_names_the_length_units_for_a_pixel_size(tmp_path):
    xml = ome_xml(2, "s").replace(
        'PhysicalSizeY="0.5"', 'PhysicalSizeY="0.5" PhysicalSizeXUnit="in"'
    )
    message = _unit_message(tmp_path, xml)
    assert "Only pm, angstrom, nm, micrometre (um, micron), mm, cm and m" in message
    assert "minutes or hours" not in message
