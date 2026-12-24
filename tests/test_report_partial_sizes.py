"""#559: the run report keeps every known size, even when X or Y is unknown."""

from morphobricks_preprocessing.discovery_report import _image_lines, _sizes
from morphobricks_preprocessing.recorded_sizes import HEADER, RecordedSize


def _data(sizes, roles="TYX"):
    image = {"axes": roles, "roles": roles, "axes_from": "header", "pixel_sizes": sizes}
    return {
        "channels": 1,
        "channel_names": [],
        "images": {"a.tif": image},
        "calibration": {"file": None, "statements": []},
    }


def test_a_known_time_step_is_kept_without_a_pixel_size():
    sizes = _sizes((RecordedSize("T", 2.0, "second", HEADER),))
    assert sizes == {"T": {"value": 2.0, "unit": "second", "source": HEADER}}
    lines = _image_lines(_data(sizes))
    assert any(
        "Pixel sizes: 0 from the header" in line and "1 uncalibrated" in line for line in lines
    )
    assert any("Time step: 1 from the header" in line and "0 unknown" in line for line in lines)


def test_one_known_side_is_kept_but_does_not_calibrate_the_plane():
    sizes = _sizes((RecordedSize("X", 0.5, "micrometer", HEADER),))
    assert sizes["X"]["value"] == 0.5
    lines = _image_lines(_data(sizes, "YX"))
    assert any("0 from the header" in line and "1 uncalibrated" in line for line in lines)


def test_nothing_known_is_still_written_uncalibrated():
    assert _sizes(()) == "uncalibrated"
    unknown = RecordedSize("X", None, None, None)
    assert _sizes((unknown,)) == "uncalibrated"
