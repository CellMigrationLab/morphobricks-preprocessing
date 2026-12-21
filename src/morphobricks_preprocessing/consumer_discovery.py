"""Finding consumer manifests: installed packages and LabConstrictor bundles, read as data.

Spec ADR 0009, *Discovery (CM1)*. Both sources yield **candidates**, each with its source, the
ID it is declared for, its state (``read``: the bytes read once and their SHA-256;
``unreadable``; ``unsafe``) and every reason against it. No candidate is found by running code:
no ``import``, no ``EntryPoint.load``, no ``importlib.metadata`` and no ``find_spec``.

- **Package.** A distribution declares an entry point in the group ``morphobricks.consumers``,
  named by its consumer ID, whose value is its top-level package. The metadata reader
  (:mod:`.consumer_metadata`) reads every place Python's metadata search could find a
  distribution as data (folder and zip roots, ``pathlib`` entries, ``sys.meta_path`` finders);
  the file is located through the declaring distribution's installed-file inventory
  (:mod:`.consumer_inventory`: listed once, unambiguous, owned by no other distribution, its
  ``sha256`` and size matched), and ``<package>/morphobricks_consumer.toml`` and
  ``<package>/__init__.py`` are read below the root with no symbolic link on the way
  (:mod:`.consumer_files`).
- **Bundle.** A LabConstrictor app names each manifest with the ID it is for, as a sequence of
  ``(ID, path)`` pairs (``consumer_manifests``; the command line's ``--consumer-manifest
  ID=PATH``). No folder is scanned. The path's last component must not be a symbolic link and
  must be a regular file.

A valid manifest with a ``[snapshot]`` is verified against the installed members of its group
(:mod:`.consumer_snapshot`); a stale snapshot makes the consumer unavailable. A metadata source
the reader cannot account for makes the search **incomplete**: every consumer is unavailable,
with the source named; a run with no consumer named is unaffected (owner answer O1). Every rule
of a valid manifest is in effect, ``requires_calibration`` included (ADR 0009 prerequisite P-3:
the calibration record of ADR 0010).

Each ID is then classified over **all** its candidates (:func:`classify`): a **conflict**
(``R_CONSUMER_MANIFEST_CONFLICT``: IDs that differ only by case, two declaring distributions, or
two different byte contents: the bundle never wins, O2), else **invalid**
(``R_CONSUMER_MANIFEST_INVALID``: any reason against any candidate, or an incomplete search), else
**available**. Nothing is chosen by source or by enumeration order.
"""

from __future__ import annotations

import builtins
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from .consumer_files import UnsafeFile, safe_read
from .consumer_inventory import Inventories
from .consumer_manifest import (
    FILENAME,
    MAX_BYTES,
    ConsumerManifest,
    ManifestReading,
    read_manifest_bytes,
    token_issues,
)
from .consumer_metadata import Distribution, Scan, scan
from .consumer_record import normalized_distribution
from .consumer_request import bundle_declarations
from .consumer_snapshot import verify

GROUP = "morphobricks.consumers"
"""The entry-point group a consumer package declares its manifest in."""
CONFLICT = "R_CONSUMER_MANIFEST_CONFLICT"
INVALID = "R_CONSUMER_MANIFEST_INVALID"
NOT_FOUND = "R_CONSUMER_NOT_FOUND"
READ, UNREADABLE, UNSAFE = "read", "unreadable", "unsafe"
AVAILABLE = "available"
UNSAFE_SOURCE = "E_CONSUMER_SOURCE_UNSAFE"
ENTRY_POINT = "E_CONSUMER_ENTRY_POINT"
ID_MISMATCH = "E_CONSUMER_ID_MISMATCH"
SNAPSHOT_STALE = "E_CONSUMER_SNAPSHOT_STALE"

_QUALNAME = type.__dict__["__qualname__"]
"""A class's stored name, read without asking the class (no foreign code)."""
_MODULE = type.__dict__["__module__"]
"""A class's stored module name, read through ``type``'s own descriptor."""
_ARGS = BaseException.__dict__["args"]
"""An exception's stored arguments, read through ``BaseException``'s own descriptor."""


@dataclass(frozen=True, order=True)
class Source:
    """Where a candidate comes from: a package (normalized distribution and version) or a bundle.

    Sorted ``package`` before ``bundled``, then by distribution or by path (code points).
    """

    rank: int
    key: str
    version: str = ""

    @classmethod
    def package(cls, distribution: str, version: str) -> Source:
        """Return a package source."""
        return cls(0, distribution, version)

    @classmethod
    def bundled(cls, path: str) -> Source:
        """Return a bundled source: the path as given."""
        return cls(1, path)

    def to_record(self) -> dict[str, str]:
        """Return the source object of the ``consumer_check`` record."""
        if self.rank == 0:
            return {"kind": "package", "distribution": self.key, "version": self.version}
        return {"kind": "bundled", "path": self.key}

    def text(self) -> str:
        """Return the source in words."""
        if self.rank == 0:
            return f"package {self.key} {self.version}"
        return f"bundled file {self.key}"


@dataclass(frozen=True)
class Candidate:
    """One declaration of a consumer ID, with its state and every reason against it."""

    consumer: str
    source: Source
    state: str
    sha256: str | None = None
    reading: ManifestReading | None = None
    reasons: tuple[str, ...] = ()
    snapshot_members: tuple[dict[str, str], ...] | None = None
    """The verified ``[snapshot]`` members, sorted by name; None without a verified snapshot."""

    def text(self) -> str:
        """Return the candidate in words: source, state, SHA-256 and reasons."""
        sha = f", SHA-256 {self.sha256}" if self.sha256 else ""
        why = f": {'; '.join(self.reasons)}" if self.reasons else ""
        return f"{self.source.text()} ({self.state}{sha}){why}"


@dataclass(frozen=True)
class Classified:
    """One consumer ID over all its candidates: ``available``, ``conflict`` or ``invalid``."""

    consumer: str
    outcome: str
    candidates: tuple[Candidate, ...]
    reasons: tuple[str, ...] = ()

    @property
    def manifest(self) -> ConsumerManifest | None:
        """The valid manifest of an available consumer, else None."""
        if self.outcome != AVAILABLE:
            return None
        return self.candidates[0].reading.manifest

    @property
    def sha256(self) -> str | None:
        """The SHA-256 of an available consumer's one byte content, else None."""
        return self.candidates[0].sha256 if self.outcome == AVAILABLE else None

    @property
    def snapshot_members(self) -> tuple[dict[str, str], ...] | None:
        """An available consumer's verified snapshot members; None without ``[snapshot]``."""
        return self.candidates[0].snapshot_members if self.outcome == AVAILABLE else None

    @property
    def sources(self) -> tuple[Source, ...]:
        """Every source of the ID, sorted."""
        return tuple(sorted(candidate.source for candidate in self.candidates))

    @property
    def refusal(self) -> str | None:
        """The ``R_*`` code that names this ID unavailable, or None when it is available."""
        return {CONFLICT: CONFLICT, INVALID: INVALID}.get(self.outcome)

    def text(self) -> str:
        """Return every candidate and reason, in words."""
        said = [*self.reasons, *(candidate.text() for candidate in self.candidates)]
        return "; ".join(said)


@dataclass(frozen=True)
class Discovery:
    """Every consumer ID found, classified, and the sources the search could not read."""

    consumers: Mapping[str, Classified] = field(default_factory=dict)
    unknown: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def available(self) -> tuple[str, ...]:
        """The available consumer IDs, sorted in code-point order."""
        return tuple(sorted(k for k, v in self.consumers.items() if v.outcome == AVAILABLE))

    def unavailable_text(self) -> str:
        """Return the unavailable IDs with their refusal, in words; ``""`` when there is none."""
        said = [
            f"{key} ({found.refusal})"
            for key, found in sorted(self.consumers.items())
            if found.outcome != AVAILABLE
        ]
        return ", ".join(said)


def discover(
    bundles: Sequence[tuple[str, str | os.PathLike]] = (),
    *,
    path_entries: object = None,
    meta_path: object = None,
) -> Discovery:
    """Find and classify every consumer manifest: installed packages and the bundles given.

    Parameters
    ----------
    bundles
        The LabConstrictor app's ``(ID, path)`` declarations, a list of pairs. A mapping is
        refused: it cannot hold one ID twice.
    path_entries
        The roots to search, a list; None: ``sys.path``, read once.
    meta_path
        The finders to account for, a list; None: ``sys.meta_path``, read once.

    Raises
    ------
    TypeError
        For bundle declarations that are not a sequence of ``(ID, path)`` pairs.
    """
    declared = bundle_declarations(bundles)
    try:
        return _discovered(
            declared,
            sys.path if path_entries is None else path_entries,
            sys.meta_path if meta_path is None else meta_path,
        )
    except Exception as exc:  # noqa: BLE001 (fail closed: every consumer unavailable)
        # Discovery runs for every run, with or without a pick: a run with no consumer named
        # must never fail because of it (owner answer O1). The bundles declared stay named,
        # unavailable, never "not found" (ChatGPT fc M2); the text is the exception's own only
        # for an exception of Python's (never a foreign __str__).
        why = _failure(exc)
        try:
            known = [
                Candidate(consumer, Source.bundled(path), UNREADABLE, reasons=(why,))
                for consumer, path in dict.fromkeys(declared)
            ]
            return Discovery(classify(known, [why]), (why,))
        except Exception:  # noqa: BLE001 (classify itself failed: nothing is available)
            return Discovery(unknown=(why,))


def _failure(exc: BaseException) -> str:
    """Return a failed discovery's reason, reading only stored values (ChatGPT fc B3).

    The exception's own text is given only for an exception class of Python's own (the
    ``builtins`` class of its stored name, exactly) whose arguments are each exactly ``str``:
    nothing of the exception is asked for, so no foreign ``__str__``, ``__repr__``,
    ``__format__`` or metaclass property runs.
    """
    kind = type(exc)
    name = _QUALNAME.__get__(kind)
    if type(name) is not str:
        return "discovery failed"
    module = _MODULE.__get__(kind)
    args = _ARGS.__get__(exc)
    own = type(module) is str and module == "builtins" and vars(builtins).get(name) is kind
    plain = own and type(args) is tuple and all(type(arg) is str for arg in args)
    said = "; ".join(args)[:200] if plain else ""
    return f"discovery failed: {name}: {said}"


def _discovered(
    declared: Sequence[tuple[str, str]], path_entries: object, meta_path: object
) -> Discovery:
    """Find and classify every candidate: the metadata reader's, then the bundles."""
    found = scan(path_entries, meta_path)
    inventories = Inventories(found.distributions)
    ambiguous = _ambiguous(found)
    candidates = package_candidates(found, inventories, ambiguous)
    notes, seen = [], set()
    for consumer, path in declared:
        if (consumer, path) in seen:
            notes.append(f"the bundle {consumer}={path} is declared twice; listed once")
            continue
        seen.add((consumer, path))
        candidates.append(bundle_candidate(consumer, path))
    candidates = _snapshots_verified(candidates, found, inventories, ambiguous)
    notes += _irrelevant(found, candidates, ambiguous)
    unknown = list(found.unknown)
    return Discovery(classify(candidates, unknown), tuple(unknown), tuple(notes))


def bundle_candidate(consumer: str, path: str) -> Candidate:
    """Return the candidate of one bundle declaration, read by the safe reading rules."""
    source = Source.bundled(path)
    reasons = tuple(issue.text() for issue in token_issues(consumer, "bundle ID"))
    try:
        data = safe_read(Path(path), MAX_BYTES)
    except (ValueError, TypeError) as exc:  # a path the system cannot open (NUL, ...): fc M2
        why = f"{UNSAFE_SOURCE}: unreadable bundle {path!r}: {type(exc).__name__}"
        return Candidate(consumer, source, UNREADABLE, reasons=(*reasons, why))
    except UnsafeFile as exc:
        return Candidate(consumer, source, UNSAFE, reasons=(*reasons, f"{UNSAFE_SOURCE}: {exc}"))
    except OSError as exc:
        why = f"{UNSAFE_SOURCE}: unreadable bundle {path}: {exc.strerror or exc}"
        return Candidate(consumer, source, UNREADABLE, reasons=(*reasons, why))
    return read_candidate(consumer, source, data, reasons)


def read_candidate(
    consumer: str, source: Source, data: bytes, reasons: tuple[str, ...] = ()
) -> Candidate:
    """Return a ``read`` candidate: its bytes validated, the ID compared, the rules in effect.

    A ``[snapshot]`` is verified afterwards, against the installed members
    (:func:`_snapshots_verified`).
    """
    reading = read_manifest_bytes(data)
    found = [*reasons, *(issue.text() for issue in reading.errors)]
    manifest = reading.manifest
    if manifest is not None and manifest.consumer != consumer:
        found.append(f"{ID_MISMATCH}: declared {consumer!r}, the file says {manifest.consumer!r}")
    return Candidate(consumer, source, READ, reading.sha256, reading, tuple(found))


def _snapshots_verified(
    candidates: Sequence[Candidate],
    found: Scan,
    inventories: Inventories,
    ambiguous: Mapping[str, Sequence[Path]],
) -> list[Candidate]:
    """Return the candidates with every valid ``[snapshot]`` verified (once per byte content)."""
    done, out = {}, []
    for candidate in candidates:
        manifest = candidate.reading.manifest if candidate.reading else None
        if manifest is None or manifest.snapshot is None:
            out.append(candidate)
            continue
        if candidate.sha256 not in done:
            done[candidate.sha256] = verify(manifest.snapshot, found, inventories, ambiguous)
        verified = done[candidate.sha256]
        reasons = (*candidate.reasons, *verified.reasons)
        out.append(replace(candidate, reasons=reasons, snapshot_members=verified.members))
    return out


def _irrelevant(
    found: Scan, candidates: Sequence[Candidate], ambiguous: Mapping[str, Sequence[Path]]
) -> list[str]:
    """Return the notes naming metadata entries not read that declare nothing relevant.

    Relevant: a consumer entry point, or an entry point of a group some found ``[snapshot]``
    names (those are refused by :func:`package_candidates` and the snapshot verification),
    or a name found more than once (ChatGPT ji B2: it can shadow a distribution).
    """
    groups = {GROUP}
    for candidate in candidates:
        manifest = candidate.reading.manifest if candidate.reading else None
        if manifest is not None and manifest.snapshot is not None:
            groups.add(manifest.snapshot["entry_point_group"])
    return [
        f"irrelevant metadata source {entry.path}"
        for entry in found.not_read
        if not any(item.group in groups for item in entry.declarations)
        and not any(name in ambiguous for name in entry.names)
    ]


def _ambiguous(found: Scan) -> dict[str, list[Path]]:
    """Return the metadata entries of every normalized name found more than once.

    A read folder counts under its ``METADATA`` name and under its folder's own name (Python
    indexes the latter), so a folder whose two names disagree still makes either name
    ambiguous (ChatGPT fc B2). A metadata entry not read counts under every name Python finds
    it by, declaring something or not: Python's global ``entry_points()`` keeps only the first
    distribution of a name, so a same-name ``*.egg-info``, zip entry, linked folder or
    ``EGG-INFO`` decides which one Python treats as installed. Two distinct entries are never
    one because their bytes agree, and no first one wins (ChatGPT ji B2). One root reached
    twice is read once (:func:`.consumer_metadata.scan`): its entries are not found twice.
    """
    places: dict[str, list[Path]] = {}
    for distribution in found.distributions:
        names = {distribution.name, normalized_distribution(distribution.folder_name)} - {""}
        for name in names:
            places.setdefault(name, []).append(distribution.path)
    for entry in found.not_read:
        for name in entry.names:
            places.setdefault(name, []).append(Path(entry.path))
    return {name: paths for name, paths in places.items() if len(paths) > 1}


def package_candidates(
    found: Scan, inventories: Inventories, ambiguous: Mapping[str, Sequence[Path]]
) -> list[Candidate]:
    """Return the candidates the installed distributions declare.

    A metadata entry not read as a distribution that declares a consumer is
    ``E_CONSUMER_SOURCE_UNSAFE``, "unsupported metadata source": a candidate of each ID it
    declares, so that ID is never available and never won by a bundle (O2). A distribution
    read more than once (in two roots, or twice in one) is "ambiguous distribution" (ADR 0009,
    metadata reader step 3).
    """
    candidates = []
    for distribution in found.distributions:
        declared = distribution.declared(GROUP)
        if declared:
            candidates += _located(distribution, declared, inventories, ambiguous)
    for entry in found.not_read:
        source = Source.package(entry.names[0] if entry.names else "", entry.version)
        why = f"{UNSAFE_SOURCE}: unsupported metadata source {entry.path}"
        for item in entry.declarations:
            if item.group == GROUP:
                candidates.append(Candidate(item.name, source, UNSAFE, reasons=(why,)))
    return candidates


def _located(
    distribution: Distribution,
    declared: Sequence[object],
    inventories: Inventories,
    ambiguous: Mapping[str, Sequence[Path]],
) -> list[Candidate]:
    """Return the candidates of a read distribution, located through its inventory."""
    source = Source.package(distribution.name, distribution.version)
    names = [item.name for item in declared]
    places = ambiguous.get(distribution.name, ())
    out = []
    for item in declared:
        consumer, value = item.name, item.value
        reasons = [issue.text() for issue in token_issues(consumer, "entry point name")]
        if names.count(consumer) > 1:
            lines = ", ".join(str(other.line) for other in declared if other.name == consumer)
            reasons.append(
                f"{ENTRY_POINT}: {consumer} declared more than once in one distribution "
                f"({distribution.path}/entry_points.txt lines {lines})"
            )
        if not value.isidentifier() or not value.isascii():
            reasons.append(f"{ENTRY_POINT}: {value!r} is not one top-level package name")
        if distribution.problem:
            reasons.append(f"{UNSAFE_SOURCE}: {distribution.problem}")
        if len(places) > 1:
            where = ", ".join(str(place) for place in places)
            reasons.append(f"{UNSAFE_SOURCE}: ambiguous distribution {distribution.name}: {where}")
        if reasons:
            out.append(Candidate(consumer, source, UNSAFE, reasons=tuple(reasons)))
            continue
        out.append(_package_file(distribution, consumer, value, source, inventories))
    return out


def _package_file(
    distribution: Distribution,
    consumer: str,
    value: str,
    source: Source,
    inventories: Inventories,
) -> Candidate:
    """Return the candidate of one declaration: the file located, checked and read."""
    wanted = (f"{value}/{FILENAME}", f"{value}/__init__.py")
    try:
        data = inventories.read(distribution, wanted, (MAX_BYTES, None))[0]
    except UnsafeFile as exc:
        return Candidate(consumer, source, UNSAFE, reasons=(f"{UNSAFE_SOURCE}: {exc}",))
    except OSError as exc:
        why = f"{UNSAFE_SOURCE}: {exc.filename or distribution.root}: {exc.strerror or exc}"
        return Candidate(consumer, source, UNREADABLE, reasons=(why,))
    return read_candidate(consumer, source, data)


def classify(candidates: Iterable[Candidate], unknown: Sequence[str] = ()) -> dict[str, Classified]:
    """Classify every consumer ID over all its candidates (ADR 0009, *Classifying one ID*).

    In this order, mutually exclusive: a **conflict** (IDs equal after case folding, two
    declaring distributions, or two different byte contents among the ``read`` candidates),
    else **invalid** (any reason against any candidate, a candidate without bytes, or an
    incomplete search), else **available**.
    """
    by_id: dict[str, list[Candidate]] = {}
    for candidate in candidates:
        by_id.setdefault(candidate.consumer, []).append(candidate)
    folded: dict[str, list[str]] = {}
    for key in by_id:
        folded.setdefault(key.casefold(), []).append(key)
    out = {}
    for key, found in by_id.items():
        ordered = tuple(sorted(found, key=lambda c: c.source))
        why = _conflict(key, ordered, folded[key.casefold()])
        if why:
            out[key] = Classified(key, CONFLICT, ordered, tuple(why))
        elif unknown or any(c.state != READ or c.reasons for c in ordered):
            why = [f"{UNSAFE_SOURCE}: candidate completeness unknown: {u}" for u in unknown]
            out[key] = Classified(key, INVALID, ordered, tuple(why))
        else:
            out[key] = Classified(key, AVAILABLE, ordered)
    return out


def _conflict(key: str, found: Sequence[Candidate], spellings: list[str]) -> list[str]:
    """Return why one ID's candidates are a conflict, or nothing."""
    why = []
    others = sorted(spelling for spelling in spellings if spelling != key)
    if others:
        why.append(f"E_ID_CASE_COLLISION: {key} and {', '.join(others)} differ only by case")
    packages = {c.source.key for c in found if c.source.rank == 0}
    if len(packages) > 1:
        why.append(f"declared by more than one distribution: {', '.join(sorted(packages))}")
    digests = {c.sha256 for c in found if c.state == READ}
    if len(digests) > 1:
        why.append("its copies differ (more than one SHA-256); the bundled file never wins")
    return why


__all__ = [
    "AVAILABLE",
    "CONFLICT",
    "GROUP",
    "INVALID",
    "NOT_FOUND",
    "Candidate",
    "Classified",
    "Discovery",
    "Source",
    "classify",
    "discover",
]
