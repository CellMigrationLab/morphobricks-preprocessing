"""project_stack: a Z-stack in memory, projected as preprocessing projects a copy (topology F5).

MorphoRelate projects arrays with NumPy itself. For integers ``project_stack`` gives its values; for
float32 its mean and sum are accumulated in float32, and preprocessing's are in float64.
"""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as package
from morphobricks_preprocessing import (
    AxisMapping,
    Projection,
    ProjectionRefused,
    convert_experiment,
    project_stack,
)
from morphobricks_preprocessing.projection import METHODS, projection_dtype

EXACT = ("uint8", "int8", "uint16", "int16", "uint32", "int32")


def _stack(dtype, shape=(7, 2, 9, 11), seed=3):
    rng = np.random.default_rng(seed)
    if np.dtype(dtype).kind == "f":
        return (rng.gamma(2.0, 300.0, shape)).astype(dtype)
    info = np.iinfo(dtype)
    return rng.integers(info.min, info.max, shape, dtype=dtype, endpoint=True)


def test_it_is_public():
    assert "project_stack" in package.__all__


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("dtype", EXACT)
def test_integers_give_numpys_values_exactly(dtype, method):
    stack = _stack(dtype)
    found = project_stack(stack, method, axis=0)
    assert found.dtype == projection_dtype(dtype, method, 7).output_dtype
    np.testing.assert_array_equal(found, getattr(np, method)(stack, axis=0))


@pytest.mark.parametrize("dtype", ["float32", "float64"])
def test_floats_are_added_in_float64(dtype):
    stack = _stack(dtype)
    np.testing.assert_array_equal(project_stack(stack, "max", axis=0), stack.max(axis=0))
    total = np.zeros(stack.shape[1:])
    for plane in stack:  # ascending z, by hand
        total += plane.astype("float64")
    np.testing.assert_array_equal(project_stack(stack, "sum", axis=0), total)
    mean = project_stack(stack, "mean", axis=0)
    np.testing.assert_array_equal(mean, total / 7)
    assert mean.dtype == "float64"
    if dtype == "float32":  # NumPy keeps float32: close, and not the same
        in_float32 = stack.mean(axis=0)
        assert in_float32.dtype == "float32"
        assert not np.array_equal(mean, in_float32)
        np.testing.assert_allclose(mean, in_float32, rtol=1e-6)


@pytest.mark.parametrize("axis", [0, 1, 2, 3, -1])
def test_any_axis_and_layout_and_the_input_is_only_read(axis):
    stack = np.asfortranarray(_stack("uint16"))[:, :, ::-1]
    before = stack.copy()
    stack.flags.writeable = False
    found = project_stack(stack, "sum", axis=axis)
    np.testing.assert_array_equal(found, stack.sum(axis=axis))
    np.testing.assert_array_equal(stack, before)
    one = project_stack(stack[:1], "max", axis=0)
    assert not np.shares_memory(one, stack)


def test_a_big_endian_array_gives_the_same_values():
    stack = _stack("uint16")
    found = project_stack(stack.astype(">u2"), "max", axis=0)
    assert found.dtype == np.dtype("uint16")
    np.testing.assert_array_equal(found, stack.max(axis=0))


def test_what_a_copy_refuses_is_refused_with_its_code():
    for dtype in ("int64", "uint64", "float16", "bool"):
        with pytest.raises(ProjectionRefused) as refused:
            project_stack(np.zeros((2, 3, 3), dtype), "max", axis=0)
        assert refused.value.code == "cannot_convert_pixel_type"
    huge = np.full((2, 3, 3), np.finfo("float64").max)
    with pytest.raises(ProjectionRefused) as refused:
        project_stack(huge, "sum", axis=0)
    assert refused.value.code == "projection_overflow"
    opposite = np.stack([np.full((3, 3), np.inf), np.full((3, 3), -np.inf)])
    with pytest.raises(ProjectionRefused) as refused:
        project_stack(opposite, "mean", axis=0)
    assert refused.value.code == "projection_undefined"


def test_a_call_that_makes_no_sense_is_refused():
    stack = _stack("uint8")
    with pytest.raises(TypeError):
        project_stack(stack, "max")  # the axis is never guessed
    with pytest.raises(ValueError, match="unknown projection method"):
        project_stack(stack, "median", axis=0)
    with pytest.raises(ValueError, match="at least 3 axes"):
        project_stack(stack[0, 0], "max", axis=0)
    with pytest.raises(ValueError, match="at least one slice"):
        project_stack(stack[:0], "max", axis=0)
    with pytest.raises(ValueError, match="axis"):
        project_stack(stack, "max", axis=4)
    for bad in (True, np.True_, 1.0, None, (0,), "Z"):
        with pytest.raises(TypeError, match="axis must be one integer"):
            project_stack(stack, "max", axis=bad)
    np.testing.assert_array_equal(project_stack(stack, "max", axis=np.int64(1)), stack.max(axis=1))
    for given in (np.ma.masked_equal(stack, 3), stack.tolist()):
        with pytest.raises(TypeError, match="plain NumPy array"):
            project_stack(given, "max", axis=0)


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("dtype", ["uint16", "float32"])
def test_it_is_the_projected_copy_byte_for_byte(tmp_path, dtype, method):
    """The array route and the recorded copy (``convert --project``) are one arithmetic."""
    stack = _stack(dtype)
    folder = tmp_path / "experiment" / "ctrl" / "r1"
    folder.mkdir(parents=True)
    tifffile.imwrite(folder / "f1.tif", stack, metadata={"axes": "ZCYX"}, ome=False)
    copy = tmp_path / "copy"
    mapping = AxisMapping("ZCYX", ("Z", "C", "Y", "X"))
    convert_experiment(tmp_path / "experiment", mapping, copy, projection=Projection(method))
    (written,) = copy.rglob("f1*.tif")
    found = project_stack(stack, method, axis=0)
    read = tifffile.imread(written)
    assert (read.dtype, read.tobytes()) == (found.dtype, found.tobytes())
