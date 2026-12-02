"""The request's scope: the recorded FOV subset and the explicit Z indices (resolver version 5).

Pure rules of the resolver contract that need no file (Spec ADR 0002 AR12, version 4, and
Spec ADR 0010 VZ11, VZ23, VC13, version 5; the two are implemented in one wave, so the code
goes from version 3 to version 5 directly and version 4 is never released, ADR 0010 VZ27):

- ``Request.fov_subset`` (:func:`check_subset`): None (every image of the run, recorded as
  ``"all"``) or a non-empty tuple of FOV keys, each a tuple of four ``str``; a key the run does
  not have is ``A_FOV_NOT_IN_RUN`` (:func:`fov_not_in_run`), the request's only refusal, and no
  ``fov_scope`` is recorded;
- ``Request.z_indices`` (:func:`check_z_indices`): None, or a non-empty, strictly increasing
  ``tuple`` of ``int`` (``type(i) is int``: a ``bool``, a NumPy integer or a float is refused)
  each at least 0; only with ``planes = "plane"``. A malformed value is ``ValueError``, never a
  refusal;
- the ``fov_scope`` record (:func:`fov_scope`), with ``z_indices`` after ``excluded`` and
  before ``scope_digest``, and the ``scope_digest`` over ``fov_subset``, ``fovs`` and
  ``z_indices`` (:func:`scope_digest`, the canonical JSON of ADR 0004 EW11).

Nothing here reads a file.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence

ALL = "all"
EXPLICIT = "explicit"
FOV_NOT_IN_RUN = "A_FOV_NOT_IN_RUN"
"""The resolver-contract code of a ``fov_subset`` key the run does not have (AR12)."""
SCOPE_KEYS = (
    "fov_subset",
    "selected",
    "run_images",
    "repeats",
    "selected_biological_repeats",
    "fovs",
    "excluded",
    "z_indices",
    "scope_digest",
)
"""The keys of the ``fov_scope`` record, in this order (closed; ADR 0010 I4)."""
LISTED = 10
"""Unknown FOVs named one per line in the ``A_FOV_NOT_IN_RUN`` refusal before ``... and m more``."""

FovKey = tuple[str, str, str, str]


def check_subset(subset: object) -> None:
    """Refuse a malformed ``fov_subset`` (``ValueError``), before anything is classified.

    None is valid (every image of the run). Otherwise a non-empty tuple of FOV keys, each a
    tuple of exactly four ``str`` (condition, biological_repeat, technical_repeat,
    position_id), none twice. An index, a path, a list or a key of another length is malformed:
    a FOV is never named by position.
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
    """Refuse a malformed ``z_indices`` (``ValueError``; ADR 0010 VC13), before anything is read.

    None is valid. Otherwise a ``tuple`` (a list or another sequence is refused) of ``int``
    with ``type(i) is int`` (a ``bool``, a NumPy integer or a float is refused: the caller
    converts with ``int(...)``), non-empty, strictly increasing, each at least 0, and only with
    ``planes = "plane"``.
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
    if any(a >= b for a, b in zip(z_indices, z_indices[1:], strict=False)):
        raise ValueError(f"z_indices must be strictly increasing (no repeat), not {z_indices!r}")
    if planes != "plane":
        raise ValueError(
            f"z_indices names planes of a volume: it is only valid with planes='plane', not "
            f"{planes!r}"
        )


def unknown_keys(subset: tuple[FovKey, ...] | None, keys: Iterable[FovKey]) -> tuple[FovKey, ...]:
    """Return the keys of ``subset`` the run does not have, sorted (empty for None)."""
    if subset is None:
        return ()
    known = set(keys)
    return tuple(sorted(k for k in subset if k not in known))


def fov_not_in_run(unknown: Sequence[FovKey], run_images: int) -> str:
    """Return the exact ``A_FOV_NOT_IN_RUN`` message: unknown keys sorted, at most ten listed."""
    keys = tuple(sorted(unknown))
    shown = "\n".join(f"  - {key!r}" for key in keys[:LISTED])
    more = f"\n  ... and {len(keys) - LISTED} more" if len(keys) > LISTED else ""
    return (
        f"The requested FOV subset names {len(keys)} FOV(s) that this run does not have:\n"
        f"{shown}{more}\nNothing was selected or read. Name each FOV by its key (condition, "
        "biological_repeat, technical_repeat, position_id) exactly as RunInputs.fovs() lists it, "
        f"or leave fov_subset unset to use all {run_images} images of the run "
        f"({FOV_NOT_IN_RUN})."
    )


def canonical_json(value: object) -> str:
    """Return the canonical JSON of ADR 0004 EW11: sorted keys, ``,`` and ``:``, ASCII escapes."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def scope_digest(mode: str, fovs: Sequence[FovKey], z_indices: tuple[int, ...] | None) -> str:
    """Return the SHA-256 of ``{"fov_subset", "fovs", "z_indices"}`` (always the three keys)."""
    value = {
        "fov_subset": mode,
        "fovs": [list(k) for k in sorted(fovs)],
        "z_indices": None if z_indices is None else list(z_indices),
    }
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def fov_scope(
    run: Sequence[tuple[FovKey, str]],
    subset: tuple[FovKey, ...] | None,
    z_indices: tuple[int, ...] | None,
) -> dict:
    """Return the ``fov_scope`` record of a request whose keys are all known.

    Parameters
    ----------
    run
        Every FOV of the run as ``(key, repeat_group)``.
    subset
        ``Request.fov_subset``: None (every image) or the explicit keys, all of the run.
    z_indices
        ``Request.z_indices``: None or the explicit Z indices.

    Returns
    -------
    dict
        The keys of :data:`SCOPE_KEYS`, in that order.
    """
    keys = {key for key, _ in run}
    chosen = keys if subset is None else set(subset)
    mode = ALL if subset is None else EXPLICIT
    fovs = sorted(chosen)
    repeats: dict[str, list[int]] = {}
    for key, group in run:
        counts = repeats.setdefault(group, [0, 0])
        counts[0] += key in chosen
        counts[1] += 1
    return {
        "fov_subset": mode,
        "selected": len(fovs),
        "run_images": len(keys),
        "repeats": [
            {"repeat_group": g, "selected": s, "run_images": n}
            for g, (s, n) in sorted(repeats.items())
        ],
        # How many biological repeats have a chosen image; not the inferential N of a comparison.
        "selected_biological_repeats": sum(1 for s, _ in repeats.values() if s > 0),
        "fovs": [list(k) for k in fovs],
        "excluded": [list(k) for k in sorted(keys - chosen)],
        "z_indices": None if z_indices is None else list(z_indices),
        "scope_digest": scope_digest(mode, fovs, z_indices),
    }
