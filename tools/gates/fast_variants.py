"""A fast variant gives its canonical function's results (MorphoBricks-Spec ADR 0014 S2, G7).

Shared by every brick (ADR 0014 S9), vendored with the gates. S2 allows a faster equivalent
(vectorised, batched, GPU) of a canonical function only with a test that compares the two on
random data and on the edge cases: constant, missing and tied values. This module makes those
inputs and that comparison the same in every brick::

    from fast_variants import check_fast_variant

    def test_fast_d_equals_cohens_d():
        check_fast_variant(cohens_d, fast_d, make_args=lambda x: (x[:32], x[32:]))

The G7 gate accepts a test that names both functions and calls :func:`check_fast_variant`
without narrowing its ``cases``: the edge cases are then covered by construction.

- **Inputs** (:func:`edge_cases`): ``random``, ``constant`` (zero spread), ``missing`` (NaNs),
  ``tied`` (few distinct values), ``all_missing``, ``infinite`` (+-inf), ``empty``, ``extreme``
  (the dtype's limits, subnormals, -0.0) and ``offset`` (values far from zero, whose differences
  cancel); integer dtypes (pixels) get the cases an integer can hold. Every dtype, shape (1-D,
  2-D, 3-D) and seed asked for is run, each input built afresh for each function.
- **Comparison**: the outputs must be equal, NaN equal to NaN, structure, type and dtype included
  (scalars, arrays, tuples, lists, mappings, pandas objects); by default exactly (``0.0`` is not
  ``-0.0``), and a
  difference reports the largest gap. A tolerance (``rtol``, ``atol``) or a ``compare`` of its
  own (sign or order of eigenvectors) is a scientific choice the test states. When the canonical
  function refuses a case (raises), the fast one must raise the same exception class.

``numpy`` is required (``pandas`` only when an output is a pandas object).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

FLOAT_CASES = ("random", "constant", "missing", "tied", "all_missing", "infinite", "empty", "extreme", "offset")
"""The inputs of S2 for a float dtype: random data, the edge cases (constant, missing, tied), and
the cases bricks found decisive (all missing, infinities, empty, the dtype's extremes, values far
from zero whose differences cancel)."""
INTEGER_CASES = ("random", "constant", "tied", "empty", "extreme")
"""The inputs for an integer dtype (pixels): an integer has no missing or infinite value."""
CASES = FLOAT_CASES


def edge_cases(shape: int | Sequence[int] = 64, seed: int = 0, dtype: Any = "float64") -> dict[str, Any]:
    """Return the S2 inputs of ``shape`` and ``dtype``, by case name (reproducible from ``seed``).

    Float dtypes give :data:`FLOAT_CASES`, integer dtypes :data:`INTEGER_CASES`; ``empty`` has
    zero elements along the first axis whatever ``shape`` is.
    """
    import numpy as np

    rng, dtype = np.random.default_rng(seed), np.dtype(dtype)
    shape = (shape,) if isinstance(shape, int) else tuple(shape)
    empty = np.zeros((0, *shape[1:]), dtype=dtype)
    if dtype.kind in "iu":
        info = np.iinfo(dtype)
        low, high = max(info.min, -1000), min(info.max, 1000)
        extreme = rng.choice(np.array([info.min, info.max, info.min + 1, info.max - 1, 0], dtype=dtype), size=shape)
        return {"random": rng.integers(low, high, size=shape, endpoint=True).astype(dtype),
                "constant": np.full(shape, min(high, 7), dtype=dtype),
                "tied": rng.integers(low, low + 3, size=shape, endpoint=True).astype(dtype),
                "empty": empty, "extreme": extreme}
    info = np.finfo(dtype)
    random = rng.normal(loc=1.0, scale=2.0, size=shape).astype(dtype)
    missing = random.copy()
    missing.flat[:: max(3, missing.size // 8 or 1)] = np.nan
    infinite = random.copy()
    infinite.flat[::5] = np.inf
    infinite.flat[2::7] = -np.inf
    extreme = rng.choice(np.array([info.max, -info.max, info.tiny, info.smallest_subnormal, -0.0, 0.0], dtype=dtype),
                         size=shape)
    offset = (1e6 + rng.normal(scale=1e-3, size=shape)).astype(dtype)
    return {"random": random, "constant": np.full(shape, 1.5, dtype=dtype), "missing": missing,
            "tied": (np.round(rng.normal(size=shape) * 2) / 2).astype(dtype),
            "all_missing": np.full(shape, np.nan, dtype=dtype), "infinite": infinite, "empty": empty,
            "extreme": extreme, "offset": offset}


def differences(expected: Any, actual: Any, rtol: float = 0.0, atol: float = 0.0, where: str = "output") -> list[str]:
    """Return how two outputs differ (empty when equal within the tolerance, NaN equal to NaN)."""
    import numpy as np

    if type(expected).__module__.startswith("pandas"):
        import pandas as pd

        try:
            if isinstance(expected, pd.DataFrame):
                pd.testing.assert_frame_equal(expected, actual, check_exact=not (rtol or atol), rtol=rtol, atol=atol)
            else:
                pd.testing.assert_series_equal(expected, actual, check_exact=not (rtol or atol), rtol=rtol, atol=atol)
        except AssertionError as error:
            return [f"{where}: {str(error).splitlines()[0]}"]
        return []
    if isinstance(expected, Mapping):
        if not isinstance(actual, Mapping) or set(expected) != set(actual):
            return [f"{where}: keys differ"]
        return [p for key in expected for p in differences(expected[key], actual[key], rtol, atol, f"{where}[{key!r}]")]
    if isinstance(expected, (tuple, list)):
        if type(actual) is not type(expected) or len(actual) != len(expected):
            return [f"{where}: {type(expected).__name__} of {len(expected)} != {type(actual).__name__}"]
        return [p for i, (e, a) in enumerate(zip(expected, actual)) for p in differences(e, a, rtol, atol, f"{where}[{i}]")]
    if type(expected) is not type(actual):  # an array is not a list, np.float64 is not float
        return [f"{where}: type {type(expected).__name__} != {type(actual).__name__}"]
    first, second = np.asarray(expected), np.asarray(actual)
    if first.shape != second.shape:
        return [f"{where}: shape {first.shape} != {second.shape}"]
    if first.dtype != second.dtype:
        return [f"{where}: dtype {first.dtype} != {second.dtype}"]
    if first.dtype.kind in "fc":
        equal = np.isclose(first, second, rtol=rtol, atol=atol, equal_nan=True) if (rtol or atol) else (
            ((first == second) & (np.signbit(first.real) == np.signbit(second.real)))  # 0.0 != -0.0
            | (np.isnan(first) & np.isnan(second)))
    else:
        equal = first == second
    if not np.all(equal):
        count = int(np.size(equal) - np.count_nonzero(equal))
        message = f"{where}: {count} of {np.size(equal)} values differ"
        if first.dtype.kind in "fciu":
            with np.errstate(all="ignore"):
                gap = np.abs(first.astype(complex) - second.astype(complex))[~np.asarray(equal)]
            finite = gap[np.isfinite(gap)]
            message += f"; largest difference {float(finite.max()):.3g}" if finite.size else "; NaN or inf placement"
        return [message]
    return []


def _outcome(function: Callable[..., Any], args: tuple, kwargs: dict) -> tuple[str, Any]:
    """Return ``("value", result)`` or ``("refusal", exception class)``."""
    try:
        return "value", function(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 - a refusal is part of the behaviour compared
        return "refusal", type(error)


def check_fast_variant(
    canonical: Callable[..., Any],
    fast: Callable[..., Any],
    make_args: Callable[[Any], tuple | Mapping] = lambda data: (data,),
    *,
    cases: Iterable[str] | None = None,
    shapes: Iterable[int | Sequence[int]] = (64,),
    dtypes: Iterable[Any] = ("float64",),
    seeds: Iterable[int] = (0, 1, 2),
    rtol: float = 0.0,
    atol: float = 0.0,
    prepare: Callable[[Any], Any] | None = None,
    compare: Callable[[Any, Any], list[str]] | None = None,
) -> None:
    """Fail (``AssertionError``) unless ``fast`` gives ``canonical``'s results on every S2 input.

    For each dtype, shape and seed, every case of :func:`edge_cases` (all of them unless ``cases``
    narrows them; the G7 gate then looks for the others elsewhere) is turned into arguments by
    ``make_args`` (a tuple, or a mapping of keyword arguments), called afresh for each function so
    that one cannot change the other's input. ``prepare`` turns the fast function's arguments
    into its own type (a torch tensor). ``compare`` replaces the comparison (an eigenvector's sign,
    an order), a scientific choice the test states; else outputs must be equal within
    ``rtol``/``atol`` (exact by default). When the canonical function refuses, the fast one must
    raise the same exception class.
    """
    import numpy as np

    problems = []
    for dtype in dtypes:
        for shape in shapes:
            for seed in seeds:
                for case, data in edge_cases(shape, seed, dtype).items():
                    if cases is not None and case not in set(cases):
                        continue
                    expected = _outcome(canonical, *_arguments(make_args, np.copy(data)))
                    args, kwargs = _arguments(make_args, np.copy(data))
                    actual = _outcome(fast, tuple(prepare(a) for a in args) if prepare else args, kwargs)
                    label = f"{case} ({np.dtype(dtype)}, shape {shape}, seed {seed})"
                    if expected[0] != actual[0] or (expected[0] == "refusal" and expected[1] is not actual[1]):
                        problems.append(f"{label}: canonical {expected[0]} {expected[1]!r}, "
                                        f"fast {actual[0]} {actual[1]!r}")
                    elif expected[0] == "value":
                        found = compare(expected[1], actual[1]) if compare else differences(
                            expected[1], actual[1], rtol, atol)
                        problems += [f"{label}: {p}" for p in found]
    if problems:
        name = f"{getattr(fast, '__name__', fast)} ~ {getattr(canonical, '__name__', canonical)}"
        raise AssertionError(f"{name} differ (ADR 0014 S2, G7):\n" + "\n".join(problems))


def _arguments(make_args: Callable[[Any], tuple | Mapping], data: Any) -> tuple[tuple, dict]:
    """Return ``(args, kwargs)`` made from one input array."""
    made = make_args(data)
    return ((), dict(made)) if isinstance(made, Mapping) else (tuple(made), {})
