"""What "identical" means between two routes of a brick (MorphoBricks-Spec ADR 0014 S6, G10).

Shared by every brick (ADR 0014 S9), vendored with the gates. A brick's route-equivalence test
runs its own routes (Python, CLI, notebook, provider) on the same input, collects what each
wrote or refused, and calls :func:`assert_routes_identical`. This module decides whether the
outputs are the same, so that the definition is one piece of code in every brick:

- **tables** (``pandas.DataFrame``, or ``.parquet``/``.csv``/``.tsv`` files read as tables):
  the same columns in the same order, the same dtypes, the same index, the same missing cells
  and bit-identical values (NaN equals NaN; ``-0.0`` differs from ``0.0``);
- **refusals** (:class:`Refusal`, from :func:`refusal_of` or :func:`cli_refusal`): the same code;
- **records** (JSON, JSON Lines, TOML): equal after masking the volatile fields;
- **every other file** (reports, settings, text): byte for byte, after replacing the run roots
  and the timestamps.

Only what a brick lists as volatile is masked (G10: timestamps, durations, absolute paths):
:data:`VOLATILE_KEYS` by default, plus the brick's own patterns. A volatile key keeps its place
with the value ``<volatile>``, so a missing field still differs. The run roots are replaced by
``<ROOT>`` and ISO-like timestamps by ``<time>`` in every string and text file. Hidden files
(locks, staging) are left out. Nothing else is ignored. An output that holds nothing fails, so a
test cannot pass on nothing. A brick that must align rows or allow a tolerance for one output
passes its own comparison for that output (``compare=``), a scientific choice its test records.

``pandas`` is imported only when a table is compared. Standard library otherwise.
"""

from __future__ import annotations

import json
import math
import re
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RUN_EVENTS = ("created", "written", "started", "finished", "ended", "completed", "saved", "checked", "generated",
              "updated", "modified")
"""The run's own events whose ``<event>_at`` key is a timestamp of the run (G10; L36 review of 7 December 2026)."""
VOLATILE_KEYS = (rf"^({'|'.join(RUN_EVENTS)})_at$",
                 r"^(timestamp|datetime|created|written|started|finished|generated_on)$",
                 r"(^|_)(timestamp|datetime)$",
                 r"^(run_|wall_|total_)?(duration|elapsed|runtime|wall_time)(_seconds|_s|_ms)?$",
                 r"(^|_)mtime(_ns)?$")
"""Record keys whose values change from one run to the next (G10's timestamps and durations).

Deliberately narrow: only the run's own timestamps and duration. A key such as ``per_time_point``,
``time_interval``, ``exposure_time``, ``track_duration``, ``max_compute_seconds`` or
``audit_date`` is a setting or a result, and is compared. An ``_at`` key is volatile only when it names
an event of the run (:data:`RUN_EVENTS`: ``written_at``, ``started_at``...); any other (``acquired_at``,
a time of the data; ``cut_at``, ``saturates_at``, a setting or a result) is compared (L36 review of
7 December 2026; it was every ``_at`` key before). Dates: :data:`TIMESTAMP` masks a date *with* a time
of day in text and record strings; a date alone (``2026-12-07``) is compared. A brick adds its own volatile
keys (``n_jobs``, a hash of a volatile record) to :class:`Volatile`'s ``keys``.
"""
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2}| ?UTC)?")
"""An ISO-like date and time, replaced by ``<time>`` in text files and record strings."""
VOLATILE_MARK = "<volatile>"
TIME_MARK = "<time>"
TABLE_SUFFIXES = (".parquet", ".csv", ".tsv")
RECORD_SUFFIXES = (".json", ".jsonl", ".toml")
ROOT_MARK = "<ROOT>"


@dataclass(frozen=True)
class Refusal:
    """A route's refusal, by its code (the same code on every route is the G10 requirement)."""

    code: str

    def __str__(self) -> str:
        return f"refusal {self.code}"


CODE_WORD = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")


def code_of(error: BaseException, output: str = "") -> str:
    """Return a refusal's code: the exception's ``code`` (or the first of its ``codes``), else the first
    ``UPPER_CASE`` word of its message or of the route's ``output``, else the exception's class name."""
    code = getattr(error, "code", None)
    if isinstance(error, SystemExit) and not isinstance(code, str):
        code = None  # an exit status, not a refusal code
    if not code and getattr(error, "codes", None):
        code = next(iter(error.codes))  # type: ignore[attr-defined]
    if not code:
        found = CODE_WORD.search(f"{error}\n{output}")
        code = found.group() if found else type(error).__name__
    return str(code)


def refusal_of(run: Callable[[], object]) -> Refusal | object:
    """Run a route; return its :class:`Refusal` when it raises (``SystemExit`` included), else its result.

    A command-line route that exits with a non-zero status counts as a refusal; use
    :func:`cli_refusal` when its code is printed rather than raised.
    """
    try:
        result = run()
    except KeyboardInterrupt:
        raise
    except BaseException as error:  # noqa: BLE001 - every refusal is compared, whatever its class
        if isinstance(error, SystemExit) and error.code in (None, 0):
            return None
        return Refusal(code_of(error))
    return result


def cli_refusal(main: Callable[[Sequence[str]], int | None], argv: Sequence[str]) -> Refusal | int | None:
    """Run a command-line ``main(argv)``; a non-zero exit (returned or raised) is a :class:`Refusal`.

    The code is read from what the command printed (standard output and error), as a user sees it.
    """
    import contextlib
    import io

    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = main(list(argv))
    except KeyboardInterrupt:
        raise
    except BaseException as error:  # noqa: BLE001
        if isinstance(error, SystemExit) and error.code in (None, 0):
            return 0
        return Refusal(code_of(error, out.getvalue()))
    if status:
        found = CODE_WORD.search(out.getvalue())
        return Refusal(found.group() if found else f"exit {status}")
    return status


@dataclass(frozen=True)
class Volatile:
    """What a brick masks before comparing: record keys (regular expressions), timestamps and run roots.

    A volatile key keeps its place with the value ``<volatile>``, so a route that does not write
    the field (or writes it elsewhere) still differs. Hidden files (a name starting with ``.``:
    locks, staging) and the ``files`` patterns are left out of :func:`read_output`.
    """

    keys: Sequence[str] = VOLATILE_KEYS
    roots: Sequence[str | Path] = ()
    files: Sequence[str] = ()
    """Glob patterns (relative to an output folder) of files left out entirely, such as logs."""
    timestamps: bool = True
    """Replace ISO-like dates and times in text files and record strings by ``<time>``."""
    _pattern: re.Pattern = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_pattern", re.compile("|".join(f"(?:{key})" for key in self.keys) or r"(?!)"))

    def with_roots(self, *roots: str | Path) -> Volatile:
        """Return a copy that also replaces these run roots."""
        return Volatile(self.keys, (*self.roots, *roots), self.files, self.timestamps)

    def key(self, name: str) -> bool:
        """Return whether a record key is volatile."""
        return bool(self._pattern.search(name.lower()))

    def text(self, value: str) -> str:
        """Return a text with every run root (as given, resolved, POSIX form) and timestamp replaced."""
        forms = set()
        for root in self.roots:
            path = Path(root)
            forms |= {str(root), str(path), path.as_posix(), str(path.resolve()), path.resolve().as_posix()}
        for form in sorted((f for f in forms if f and f != "."), key=len, reverse=True):
            value = value.replace(form, ROOT_MARK)
        return TIMESTAMP.sub(TIME_MARK, value) if self.timestamps else value

    def record(self, value: Any) -> Any:
        """Return a JSON-like value with volatile keys masked (kept, value ``<volatile>``) and roots replaced."""
        if isinstance(value, Mapping):
            return {k: VOLATILE_MARK if self.key(str(k)) else self.record(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.record(v) for v in value]
        if isinstance(value, str):
            return self.text(value)
        return value


# --- reading a route's output folder -----------------------------------------------------


def read_output(folder: Path, volatile: Volatile = Volatile()) -> dict[str, Any]:
    """Return everything a route wrote under ``folder``, by relative path, ready to compare.

    Tables are read as ``pandas.DataFrame`` (CSV and TSV with every column as text, so that no
    type inference hides a difference); records are parsed and cleaned of volatile fields; every
    other file is kept as bytes, with the run roots replaced when it is UTF-8 text.
    """
    volatile = volatile.with_roots(folder)
    found: dict[str, Any] = {}
    for path in sorted(p for p in Path(folder).rglob("*") if p.is_file()):
        relative = path.relative_to(folder)
        name = relative.as_posix()
        if any(part.startswith(".") for part in relative.parts) or any(relative.match(p) for p in volatile.files):
            continue
        found[name] = _read(path, volatile)
    return found


def _read(path: Path, volatile: Volatile) -> Any:
    """Return one file's comparable content (see :func:`read_output`)."""
    suffix = path.suffix.lower()
    if suffix in TABLE_SUFFIXES:
        import pandas as pd

        if suffix == ".parquet":
            return pd.read_parquet(path)
        import io

        text = volatile.text(path.read_bytes().decode("utf-8"))  # run roots and timestamps in cells
        table = pd.read_csv(io.StringIO(text), sep="\t" if suffix == ".tsv" else ",", dtype=str,
                            keep_default_na=False)
        table.attrs["text"] = text  # quoting, line endings and blank lines are compared too
        return table
    if suffix == ".json":
        return volatile.record(json.loads(path.read_text(encoding="utf-8")))
    if suffix == ".jsonl":
        return [volatile.record(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if suffix == ".toml":
        return volatile.record(tomllib.loads(path.read_text(encoding="utf-8")))
    data = path.read_bytes()
    try:
        return volatile.text(data.decode("utf-8")).encode("utf-8")
    except UnicodeDecodeError:
        return data


# --- comparing ---------------------------------------------------------------------------


def table_differences(first: Any, second: Any, name: str) -> list[str]:
    """Return how two tables differ: columns, dtypes, index, missing cells, values (bit for bit)."""
    import numpy as np
    import pandas as pd

    if list(first.columns) != list(second.columns):
        return [f"{name}: columns differ: {list(first.columns)} != {list(second.columns)}"]
    problems = []

    def index_form(index: Any) -> tuple:
        dtypes = list(map(str, index.dtypes)) if isinstance(index, pd.MultiIndex) else [str(index.dtype)]
        return type(index).__name__, list(index.names), dtypes

    if index_form(first.index) != index_form(second.index) or not first.index.equals(second.index):
        problems.append(f"{name}: the index differs ({index_form(first.index)} vs {index_form(second.index)})")
        return problems
    for position, column in enumerate(first.columns):  # by position: two columns may share a name
        a, b = first.iloc[:, position], second.iloc[:, position]
        if a.dtype != b.dtype:
            problems.append(f"{name}.{column}: dtype {a.dtype} != {b.dtype}")
            continue
        if a.dtype == object:  # cell by cell, types compared: 1 != True, None != NaN, 0.0 != -0.0
            unequal = np.array([not _equal(_plain(x), _plain(y)) for x, y in zip(a, b)], dtype=bool)
            if unequal.any():
                row = int(np.flatnonzero(unequal)[0])
                problems.append(f"{name}.{column}: {int(unequal.sum())} values differ "
                                f"({a.iloc[row]!r} != {b.iloc[row]!r} at row {row})")
            continue
        missing_a, missing_b = a.isna().to_numpy(), b.isna().to_numpy()
        if len(a) != len(b) or not np.array_equal(missing_a, missing_b):
            problems.append(f"{name}.{column}: missing cells differ")
            continue
        left, right = a.to_numpy()[~missing_a], b.to_numpy()[~missing_b]
        if pd.api.types.is_float_dtype(a.dtype) or pd.api.types.is_complex_dtype(a.dtype):
            unequal = np.array([x.tobytes() != y.tobytes() for x, y in zip(left, right)], dtype=bool)  # -0.0 != 0.0
        else:
            unequal = np.array([not (x == y) for x, y in zip(left, right)], dtype=bool)
        if unequal.any():
            rows = np.flatnonzero(~missing_a)[unequal]
            first_row = rows[0]
            detail = f"{a.iloc[first_row]!r} != {b.iloc[first_row]!r} at row {first_row}"
            if pd.api.types.is_numeric_dtype(a.dtype) and not pd.api.types.is_bool_dtype(a.dtype):
                gap = np.max(np.abs(left[unequal].astype(complex) - right[unequal].astype(complex)))
                detail += f"; largest difference {float(gap):.3g}"
            problems.append(f"{name}.{column}: {unequal.sum()} values differ ({detail})")
    if not problems and first.attrs.get("text") != second.attrs.get("text"):
        problems.append(f"{name}: the same cells, written differently (quoting, line endings or blank lines)")
    return problems


def _plain(value: Any) -> Any:
    """Return a numpy scalar as the Python value of its kind (``np.float64(1.0)`` -> ``1.0``), else ``value``."""
    if type(value).__module__ == "numpy" and getattr(value, "ndim", None) == 0:
        return value.item()
    return value


def _is_table(value: Any) -> bool:
    """Return whether ``value`` is a pandas table (without importing pandas when it is not)."""
    return type(value).__name__ == "DataFrame" and type(value).__module__.startswith("pandas")


def value_differences(first: Any, second: Any, name: str) -> list[str]:
    """Return how two outputs of the same name differ (empty when identical)."""
    if _is_table(first) or _is_table(second):
        if not (_is_table(first) and _is_table(second)):
            return [f"{name}: a table on one route only"]
        return table_differences(first, second, name)
    if isinstance(first, Refusal) or isinstance(second, Refusal):
        return [] if first == second else [f"{name}: {_short(first)} != {_short(second)}"]
    if isinstance(first, bytes) or isinstance(second, bytes):
        return [] if first == second else [f"{name}: the bytes differ ({_first_difference(first, second)})"]
    if _equal(first, second):
        return []
    return [f"{name}: {_short(first)} != {_short(second)}"]


def _equal(first: Any, second: Any) -> bool:
    """Return whether two JSON-like values are equal, NaN equal to NaN, types compared."""
    if type(first) is not type(second):
        return False
    if type(first).__module__ == "numpy" and hasattr(first, "dtype"):  # an array in a cell: bit for bit
        return first.dtype == second.dtype and first.shape == second.shape and first.tobytes() == second.tobytes()
    if isinstance(first, float):
        return (math.isnan(first) and math.isnan(second)) or (first == second and
                                                              math.copysign(1, first) == math.copysign(1, second))
    if isinstance(first, Mapping):
        return first.keys() == second.keys() and all(_equal(first[k], second[k]) for k in first)
    if isinstance(first, (list, tuple)):
        return len(first) == len(second) and all(_equal(a, b) for a, b in zip(first, second))
    return first == second


def _short(value: Any) -> str:
    """Return a value for a message, cut to a readable length."""
    text = repr(value)
    return text if len(text) <= 120 else text[:117] + "..."


def _first_difference(first: Any, second: Any) -> str:
    """Return where two byte strings first differ."""
    if not (isinstance(first, bytes) and isinstance(second, bytes)):
        return "bytes on one route only"
    index = next((i for i, (a, b) in enumerate(zip(first, second)) if a != b), min(len(first), len(second)))
    return f"first difference at byte {index}; lengths {len(first)} and {len(second)}"


Compare = Callable[[Any, Any, str], list[str]]
"""A brick's comparison of one output: ``(first, second, name) -> differences``."""


def _vacuous(output: Any) -> bool:
    """Return whether an output holds nothing to compare (nothing written, or only empty tables)."""
    if isinstance(output, Mapping):
        return all(_vacuous(value) for value in output.values())
    if _is_table(output):
        return output.shape[0] == 0
    return output is None or (isinstance(output, (bytes, str, list)) and len(output) == 0)


def route_differences(outputs: Mapping[str, Mapping[str, Any] | Refusal | Any],
                      compare: Mapping[str, Compare] | None = None) -> list[str]:
    """Return every difference between the routes' outputs, each route compared with the first.

    ``outputs`` maps a route name to what it gave: a mapping of output names to values (as
    :func:`read_output` returns), a :class:`Refusal`, or any other value. ``compare`` replaces the
    comparison of named outputs (row alignment by key, a column map, a stated tolerance): a
    scientific choice the brick's test records. Outputs that hold nothing (no file, only empty
    tables) fail, so the test cannot pass vacuously.
    """
    routes = list(outputs)
    if len(routes) < 2:
        return [f"G10 needs at least two routes to compare, got {routes}"]
    if all(_vacuous(outputs[route]) for route in routes):
        return ["G10: every route's output is empty; the comparison would pass on nothing"]
    compare = compare or {}
    reference, problems = routes[0], []
    for route in routes[1:]:
        first, second = outputs[reference], outputs[route]
        label = f"{reference} vs {route}"
        if isinstance(first, Mapping) and isinstance(second, Mapping):
            only = sorted(set(first) ^ set(second))
            if only:
                problems.append(f"{label}: written by one route only: {only}")
            for name in sorted(set(first) & set(second)):
                check = compare.get(name, value_differences)
                problems += [f"{label}: {p}" for p in check(first[name], second[name], name)]
        else:
            problems += [f"{label}: {p}" for p in value_differences(first, second, "output")]
    return problems


def assert_routes_identical(outputs: Mapping[str, Any], compare: Mapping[str, Compare] | None = None) -> None:
    """Fail (``AssertionError``) with every difference unless every route gave the same output."""
    problems = route_differences(outputs, compare)
    if problems:
        raise AssertionError("the routes differ (ADR 0014 G10):\n" + "\n".join(problems))


def assert_same_refusal(runs: Mapping[str, Callable[[], object]], code: str | None = None) -> None:
    """Run each route; fail unless every one refuses, with the same code (and ``code`` when given)."""
    found = {route: refusal_of(run) for route, run in runs.items()}
    problems = [f"{route}: did not refuse ({_short(value)})" for route, value in found.items()
                if not isinstance(value, Refusal)]
    if code is not None:
        problems += [f"{route}: {value} instead of {code}" for route, value in found.items()
                     if isinstance(value, Refusal) and value.code != code]
    problems += route_differences(found) if not problems else []
    if problems:
        raise AssertionError("the routes refuse differently (ADR 0014 G10):\n" + "\n".join(problems))

