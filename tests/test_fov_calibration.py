"""The one reader of a provider's calibration version 1 (topology study F3).

MorphoFeature, fiberfeatures, MorphoRelate and MorphoObjects each hold a copy. The cases below are
theirs, with the result every copy gives written out. The copies differ on a size nothing gives and
on no calibration at all, so the reader reports those and leaves the refusal to the caller (Spec
register CAL-011, CAL-017).
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

import numpy as np
import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing import fov_calibration, pixel_shapes
from morphobricks_preprocessing.fov_calibration import (
    FovCalibration,
    FovCalibrationError,
    read_fov_calibration,
    recorded_fov_calibration,
)
from morphobricks_preprocessing.recorded_sizes import RecordedSize


def _mapping(y, x, y_source="header", x_source="stated", **changes):
    return {
        "version": 1,
        "y": {"size_um": y, "source": y_source},
        "x": {"size_um": x, "source": x_source},
    } | changes


def test_the_namespace_is_public_and_its_names_are_pinned():
    assert "fov_calibration" in package.__all__
    assert set(fov_calibration.__all__) == {
        "ABSENT",
        "FOV_CALIBRATION_STATUSES",
        "FOV_CALIBRATION_VERSION",
        "LENGTH",
        "PARTIAL",
        "PIXELS",
        "UNKNOWN",
        "FovCalibration",
        "FovCalibrationError",
        "read_fov_calibration",
        "recorded_fov_calibration",
    }


@pytest.mark.parametrize(
    ("y", "x", "square"),
    [
        (0.65, 0.65, True),
        (0.10048828, 0.10049512, True),  # two exact sizes inside the tolerance: kept, not averaged
        (1.0, 1.001, True),
        (1.0, 1.00100075, True),  # square by the larger size, not by the mean (D4)
        (1.0, 1.0011, False),
        (0.5, 0.25, False),
        (1, 2, False),
        (np.float32(0.5), Fraction(1, 2), True),
    ],
)
def test_two_sizes_are_read_exactly_and_never_averaged(y, x, square):
    found = read_fov_calibration(_mapping(y, x))
    assert found.size_um == (float(y), float(x))
    assert all(type(size) is float for size in found.size_um)
    assert (found.y_source, found.x_source) == ("header", "stated")
    assert found.square is square is pixel_shapes.square_pixels(float(y), float(x))
    assert (found.status, found.reason, found.given) == ("length", None, True)
    assert found.as_mapping() == _mapping(float(y), float(x))


@pytest.mark.parametrize(
    ("y", "x", "status", "reason"),
    [
        ((None, "pixels"), (None, "pixels"), "pixels", None),
        ((None, None), (None, None), "unknown", "nothing gives the size along X, Y"),
        ((None, None), (None, "pixels"), "unknown", "nothing gives the size along Y"),
        ((None, "pixels"), (None, None), "unknown", "nothing gives the size along X"),
        ((0.5, "header"), (None, None), "partial", "a length along Y but unknown along X"),
        (
            (None, "pixels"),
            (0.5, "stated"),
            "partial",
            "a length along X but stated as pixels along Y",
        ),
    ],
)
def test_a_missing_size_is_reported_and_never_becomes_another_thing(y, x, status, reason):
    """Unknown is neither stated pixels nor a size of 1; the caller refuses or not (CAL-011)."""
    given = _mapping(y[0], x[0], y[1], x[1])
    found = read_fov_calibration(given)
    square = True if status == "pixels" else None  # declared pixels are square, as in pixel_shape
    assert (found.status, found.size_um, found.square, found.given) == (status, None, square, True)
    assert (found.y_um, found.x_um, found.y_source, found.x_source) == (y[0], x[0], y[1], x[1])
    assert found.as_mapping() == given
    if reason is None:
        assert found.reason is None
    else:
        assert re.search(reason, found.reason)


def test_no_calibration_at_all_is_its_own_status():
    found = read_fov_calibration(None)
    assert (found.status, found.size_um, found.square, found.given) == ("absent", None, None, False)
    assert found.as_mapping() is None
    assert "no calibration was given" in found.reason
    with pytest.raises(FovCalibrationError, match="was not given"):
        FovCalibration(y_source="pixels", x_source="pixels", given=False)


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (_mapping(1e-200, 1e-200), "not a normal float64"),
        (_mapping(1e200, 1e200), "not a normal float64"),
        (_mapping(0, 1), "positive finite"),
        (_mapping(-1.0, 1), "positive finite"),
        (_mapping(math.nan, 1), "positive finite"),
        (_mapping(math.inf, 1), "positive finite"),
        (_mapping(True, 1), "positive finite"),
        (_mapping("0.5", 1), "positive finite"),
        (_mapping(None, 1), "positive finite"),
        (_mapping(10**400, 1), "too large"),
        (_mapping(0.5, 0.5, "guessed"), "source 'guessed' is not one of"),
        (_mapping(0.5, 0.5, ["header"]), "is not one of"),
        (_mapping(0.5, 0.5, "pixels"), "a size from source 'pixels'"),
        (_mapping(0.5, 0.5, None), "a size from source None"),
        (_mapping(0.5, 0.5, version=2), "version 2"),
        (_mapping(0.5, 0.5, version=True), "version True"),
        (_mapping(0.5, 0.5, version=1.0), "version 1.0"),
        (_mapping(0.5, 0.5, unit="um"), "got the fields"),
        (_mapping(0.5, 0.5) | {"y": 0.5}, "calibration y must be"),
        (
            _mapping(0.5, 0.5) | {"x": {"size_um": 1, "source": "header", "unit": "nm"}},
            "calibration x",
        ),
        ({"mode": "pixel"}, "got the fields"),
        ({1: 2, "y": 3}, "got the fields"),
        ([("version", 1)], "must be a mapping"),
        (0.5, "must be a mapping"),
    ],
)
def test_anything_else_is_refused(value, message):
    with pytest.raises(FovCalibrationError, match=message):
        read_fov_calibration(value)


def test_a_calibration_built_directly_is_held_to_the_same_rules():
    with pytest.raises(FovCalibrationError, match="positive finite"):
        FovCalibration(-0.5, 0.5, "header", "header")


def _sizes(y, x):
    return {"Y": RecordedSize("Y", *y), "X": RecordedSize("X", *x)}


def test_a_runs_recorded_sizes_give_the_mapping_a_provider_reads():
    sizes = _sizes((650.0, "nanometer", "header"), (0.6501, "micrometer", "stated"))
    found = recorded_fov_calibration(sizes)
    assert found.as_mapping() == _mapping(0.65, 0.6501)
    assert read_fov_calibration(found.as_mapping()) == found
    shape = pixel_shapes.pixel_shape(sizes)
    assert (found.size_um, found.square) == ((shape.y, shape.x), shape.square)
    pixels = _sizes((None, None, "pixels"), (None, None, "pixels"))
    assert recorded_fov_calibration(pixels).as_mapping() == _mapping(None, None, "pixels", "pixels")


@pytest.mark.parametrize("source", [None, "unknown"])  # a version 6 run, a version 7 run
def test_a_size_a_run_does_not_know_is_reported_as_unknown(source):
    unknown = (None, None, source)
    found = recorded_fov_calibration(_sizes(unknown, unknown))
    assert found.status == fov_calibration.UNKNOWN
    assert found.as_mapping() == _mapping(None, None, None, None)
    length = (0.5, "micrometer", "header")
    assert recorded_fov_calibration(_sizes(length, unknown)).status == fov_calibration.PARTIAL


def test_a_recorded_size_that_is_not_a_length_is_refused():
    good = (0.5, "micrometer", "header")
    with pytest.raises(FovCalibrationError, match="the Y pixel size 0.5 furlong"):
        recorded_fov_calibration(_sizes((0.5, "furlong", "header"), good))
    with pytest.raises(FovCalibrationError, match="give no X size"):
        recorded_fov_calibration({"Y": RecordedSize("Y", *good)})


def test_both_readers_say_the_same_of_every_pair_of_sources():
    """``pixel_shape`` and this reader: one status, unknown never refused, partial always."""
    sources = {"header": "length", "stated": "length", "pixels": "pixels", None: None}
    for y, x in [(a, b) for a in (*sources, "unknown") for b in (*sources, "unknown")]:
        given = [
            (0.5, "micrometer", s) if sources.get(s) == "length" else (None, None, s)
            for s in (y, x)
        ]
        shape = pixel_shapes.pixel_shape(_sizes(*given))
        found = recorded_fov_calibration(_sizes(*given))
        assert found.status == ("length" if shape.status == "square" else shape.status), (y, x)
        assert shape.refused is (found.status == fov_calibration.PARTIAL), (y, x)
        assert (shape.reason, shape.square) == (found.reason, found.square), (y, x)


@pytest.mark.parametrize("source", ["pixels", None, "unknown"])
@pytest.mark.parametrize("unit", [None, "micrometer"])
def test_a_value_on_an_axis_without_a_length_source_is_refused(source, unit):
    """#819: the value was dropped without a word; ``pixel_shape`` refuses it."""
    good = (0.5, "micrometer", "header")
    for sizes in (_sizes((0.5, unit, source), good), _sizes(good, (0.5, unit, source))):
        with pytest.raises(ValueError, match="has a value from source"):
            pixel_shapes.pixel_shape(sizes)
        with pytest.raises(FovCalibrationError, match="has a value from source"):
            recorded_fov_calibration(sizes)


def test_both_readers_agree_on_random_recorded_pairs():
    """Same refusal or same answer for pairs the run could not record, fixed seed (#819)."""
    import random

    rng = random.Random(819)
    for _ in range(300):
        given = [
            (
                rng.choice([None, 0.5, 2.0]),
                rng.choice([None, "micrometer", "nanometer", "furlong"]),
                rng.choice(["header", "stated", "pixels", None, "unknown"]),
            )
            for _ in range(2)
        ]
        sizes = _sizes(*given)
        try:
            shape = pixel_shapes.pixel_shape(sizes)
        except ValueError as error:
            with pytest.raises(FovCalibrationError) as raised:
                recorded_fov_calibration(sizes)
            assert str(raised.value) == str(error), given
        else:
            found = recorded_fov_calibration(sizes)
            assert (found.status, found.square) == (
                "length" if shape.status in ("square", "not_square") else shape.status,
                shape.square,
            ), given
