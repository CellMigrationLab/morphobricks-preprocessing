"""#555 follow-up: an OME-Zarr time step in an unknown unit is unknown, as for TIFF."""

import math

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.physical_sizes import ngff_physical_sizes
from morphobricks_preprocessing.recorded_sizes import header_sizes
from morphobricks_preprocessing.run_inputs import RunInputs
from zarr_tree import write_ngff


def multiscale(t_scale, t_unit):
    """Return a TYX multiscales entry calibrated in X and Y, with the given time step."""
    time = {"name": "t", "type": "time"} | ({} if t_unit is None else {"unit": t_unit})
    return {
        "axes": [
            time,
            {"name": "y", "type": "space", "unit": "micrometer"},
            {"name": "x", "type": "space", "unit": "micrometer"},
        ],
        "datasets": [
            {
                "path": "0",
                "coordinateTransformations": [{"type": "scale", "scale": [t_scale, 0.5, 0.5]}],
            }
        ],
    }


@pytest.mark.parametrize("unit", ["day", "d", "picosecond", "fortnight", "seconds"])
def test_a_valid_time_step_in_an_unknown_unit_is_unknown_and_named(unit):
    sizes = ngff_physical_sizes(multiscale(2.0, unit), "TYX")
    assert (sizes.t, sizes.time_unit, sizes.unit("T")) == (None, None, None)
    assert sizes.unsupported_units == (("T", unit),)  # as written, never as seconds
    assert sizes.invalid is None
    assert (sizes.x, sizes.y) == (0.5, 0.5)
    assert header_sizes(sizes)[3].value is None


@pytest.mark.parametrize("unit", ["day", "second"])
@pytest.mark.parametrize("value", [math.nan, -2.0, math.inf, 0.0])
def test_an_invalid_time_step_is_named_whatever_its_unit(unit, value):
    sizes = ngff_physical_sizes(multiscale(value, unit), "TYX")
    assert sizes.t is None
    assert sizes.invalid and "T" in sizes.invalid
    assert sizes.unsupported_units == ()


@pytest.mark.parametrize(
    ("unit", "name"),
    [
        ("s", "second"),
        ("second", "second"),
        ("Second", "second"),
        ("millisecond", "millisecond"),
        ("ms", "millisecond"),
        ("minute", "minute"),
        ("hour", "hour"),
        ("microsecond", "microsecond"),
        ("nanosecond", "nanosecond"),
    ],
)
def test_known_time_units_keep_their_step(unit, name):
    sizes = ngff_physical_sizes(multiscale(2.0, unit), "TYX")
    assert (sizes.t, sizes.time_unit, sizes.unsupported_units) == (2.0, name, ())


def test_a_time_step_without_a_unit_is_unchanged():
    sizes = ngff_physical_sizes(multiscale(3.0, None), "TYX")  # issue #155
    assert (sizes.t, sizes.time_unit, sizes.unsupported_units) == (3.0, None, (("T", ""),))


def test_a_run_records_a_time_step_in_days_as_unknown_and_names_it(tmp_path):
    root = tmp_path / "exp"
    for name, unit in (("a", "day"), ("b", "second")):
        write_ngff(
            root / f"c/{name}.ome.zarr", np.zeros((2, 8, 8), np.uint16), "tyx",
            scale=[2.0, 0.5, 0.5], units={"t": unit, "y": "micrometer", "x": "micrometer"},
        )  # fmt: skip
    result = run_described(root, prefill_mapping("TYX"))
    (found,) = [i for i in result.issues if i.code == "unsupported_pixel_size_unit"]
    assert found.paths == ("c/a.ome.zarr",)
    assert "T in 'day'" in found.message
    inputs = RunInputs.open(result.output_folder)
    days, seconds = inputs.pixel_sizes("c/a.ome.zarr"), inputs.pixel_sizes("c/b.ome.zarr")
    assert (days["T"].value, days["T"].unit, days["T"].source) == (None, None, "unknown")
    assert (seconds["T"].value, seconds["T"].unit) == (2.0, "second")
