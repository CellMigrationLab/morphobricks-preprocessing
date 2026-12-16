"""What a request covers: its images and its Z planes, and their record (pure; no file is read).

Resolver contract version 5: the recorded FOV subset (Spec ADR 0002 AR12) and the Z planes named
by index (Spec ADR 0010 VZ11, VC13). :func:`check_subset` and :func:`check_z_indices` refuse a
malformed value (``ValueError``), and :func:`fov_scope` gives the :class:`FovScope` that
``Provenance.fov_scope`` holds. The messages, the record and its digest are those of the Spec's
reference rules (``tools/fov_scope_spec.py``).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

PLANE = "plane"
VOLUME = "volume"
ALL = "all"
EXPLICIT = "explicit"
"""How a scope was chosen: every image of the run, or the images the request names."""

FovKey = tuple[str, str, str, str]
"""``Fov.key``: condition, biological_repeat, technical_repeat and position_id, as in the folder."""


@dataclass(frozen=True)
class RepeatScope:
    """One biological repeat of the run: how many of its images the request covers."""

    repeat_group: str
    selected: int
    run_images: int


@dataclass(frozen=True)
class FovScope:
    """The ``fov_scope`` record: the images and Z planes a request covers.

    A consumer writes :meth:`as_record` unchanged under ``fov_scope`` in its run record, and
    ``scope_digest`` is part of the identity of every output and cache entry it makes.
    ``selected_biological_repeats`` counts the repeats with a chosen image: it is not the N of a
    comparison between conditions.
    """

    fov_subset: str
    selected: int
    run_images: int
    repeats: tuple[RepeatScope, ...]
    selected_biological_repeats: int
    fovs: tuple[FovKey, ...]
    excluded: tuple[FovKey, ...]
    z_indices: tuple[int, ...] | None
    scope_digest: str

    def as_record(self) -> dict[str, object]:
        """Return the record as plain data, its keys in the Spec's order."""
        return {
            "fov_subset": self.fov_subset,
            "selected": self.selected,
            "run_images": self.run_images,
            "repeats": [dict(vars(repeat)) for repeat in self.repeats],
            "selected_biological_repeats": self.selected_biological_repeats,
            "fovs": [list(key) for key in self.fovs],
            "excluded": [list(key) for key in self.excluded],
            "z_indices": None if self.z_indices is None else list(self.z_indices),
            "scope_digest": self.scope_digest,
        }


def check_subset(subset: object) -> None:
    """Refuse a malformed ``fov_subset``; None covers every image of the run.

    Raises
    ------
    ValueError
        For anything but a non-empty tuple of FOV keys (tuples of four ``str``), or a key named
        twice. A path or a position is never a key.
    """
    if subset is None:
        return
    if not isinstance(subset, tuple) or not all(
        isinstance(k, tuple) and len(k) == 4 and all(isinstance(p, str) for p in k) for k in subset
    ):
        raise ValueError(
            "fov_subset must be None or a tuple of FOV keys, each a tuple of four str "
            f"(condition, biological_repeat, technical_repeat, position_id), not {subset!r}"
        )
    if not subset:
        raise ValueError(
            "fov_subset is empty; name at least one FOV by its key, or leave it unset (None) to "
            "use every image of the run"
        )
    seen: set[FovKey] = set()
    for key in subset:
        if key in seen:
            raise ValueError(f"the FOV {key!r} is named twice in fov_subset")
        seen.add(key)


def check_z_indices(z_indices: object, planes: str) -> None:
    """Refuse a malformed ``z_indices``; None names no Z plane.

    Raises
    ------
    ValueError
        For anything but a non-empty, strictly increasing tuple of ``int`` (not ``bool``, not a
        NumPy integer) from 0, or with another kind of ``planes`` than ``plane``.
    """
    if z_indices is None:
        return
    if not isinstance(z_indices, tuple) or not all(type(i) is int for i in z_indices):
        raise ValueError(
            "z_indices must be None or a tuple of int (type int exactly: not bool, not a NumPy "
            f"integer, not float), not {z_indices!r}"
        )
    if not z_indices:
        raise ValueError("z_indices is empty; name at least one Z index, or leave it unset")
    if any(i < 0 for i in z_indices):
        raise ValueError(f"z_indices must be 0 or more, not {z_indices!r}")
    if any(a >= b for a, b in pairwise(z_indices)):
        raise ValueError(f"z_indices must be strictly increasing (no repeat), not {z_indices!r}")
    if planes != PLANE:
        raise ValueError(
            "z_indices names planes of a volume: it is only valid with planes='plane', not "
            f"{planes!r}"
        )


def fov_scope(
    run: Iterable[tuple[FovKey, str]],
    subset: tuple[FovKey, ...] | None,
    z_indices: tuple[int, ...] | None,
) -> FovScope:
    """Return the scope of a request whose keys the run all has.

    Parameters
    ----------
    run
        Every FOV of the run: its key and its biological repeat (``repeat_group``).
    subset, z_indices
        The request's, checked.
    """
    groups = dict(run)
    chosen = set(groups if subset is None else subset)
    counts: dict[str, list[int]] = {}
    for key, group in groups.items():
        count = counts.setdefault(group, [0, 0])
        count[0] += key in chosen
        count[1] += 1
    mode, fovs = ALL if subset is None else EXPLICIT, tuple(sorted(chosen))
    return FovScope(
        fov_subset=mode,
        selected=len(fovs),
        run_images=len(groups),
        repeats=tuple(RepeatScope(group, *count) for group, count in sorted(counts.items())),
        selected_biological_repeats=sum(1 for selected, _ in counts.values() if selected),
        fovs=fovs,
        excluded=tuple(sorted(set(groups) - chosen)),
        z_indices=z_indices,
        scope_digest=_scope_digest(mode, fovs, z_indices),
    )


def _scope_digest(mode: str, fovs: Sequence[FovKey], z_indices: tuple[int, ...] | None) -> str:
    """Return the SHA-256 of the scope's canonical JSON (Spec ADR 0004 EW11: ASCII escapes).

    Not :func:`.entry_record.canonical_json`, which keeps ``\u00e9`` as it is: a folder name with
    an accent would give another digest than the Spec's.
    """
    value = {"fov_subset": mode, "fovs": fovs, "z_indices": z_indices}
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()
