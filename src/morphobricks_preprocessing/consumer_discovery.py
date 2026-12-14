"""Finding consumer manifests: installed packages and LabConstrictor bundles, read as data.

Spec ADR 0009, *Discovery (CM1)*. Both sources yield **candidates**, each with its source, the
ID it is declared for, its state (``read``: the bytes read once and their SHA-256;
``unreadable``; ``unsafe``) and every reason against it. No candidate is found by running code:
no ``import``, no ``EntryPoint.load``, no ``importlib.metadata`` and no ``find_spec``.

- **Package.** A distribution declares an entry point in the group ``morphobricks.consumers``,
  named by its consumer ID, whose value is its top-level package. The reader lists the
  ``*.dist-info`` folders of every ``sys.path`` directory and reads their ``entry_points.txt``
  as text; the file is located through the declaring distribution's installed-file inventory
  (``RECORD``), which must list ``<package>/morphobricks_consumer.toml`` and
  ``<package>/__init__.py``; both must be regular files below the root with no symbolic link on
  the way.
- **Bundle.** A LabConstrictor app names each manifest with the ID it is for, as a sequence of
  ``(ID, path)`` pairs (``consumer_manifests``; the command line's ``--consumer-manifest
  ID=PATH``). No folder is scanned. The path's last component must not be a symbolic link and
  must be a regular file.

Each ID is then classified over **all** its candidates (:func:`classify`): a **conflict**
(``R_CONSUMER_MANIFEST_CONFLICT``: IDs that differ only by case, two declaring distributions, or
two different byte contents: the bundle never wins, O2), else **invalid**
(``R_CONSUMER_MANIFEST_INVALID``: any reason against any candidate, or an incomplete search), else
**available**. Nothing is chosen by source or by enumeration order.

This is ADR 0009's first pull request. The hardening of the metadata reader (the other
``sys.meta_path`` finders, zip and ``pathlib`` roots read as data, ambiguous distributions, the
``RECORD`` hashes and ownership, component-by-component ``O_NOFOLLOW`` opens) and the
verification of a ``[snapshot]`` are its second (roadmap C2). Until then a root this reader does
not read makes the search **incomplete** (every consumer unavailable, a named reason), and a
manifest with a ``[snapshot]`` is unavailable (``E_CONSUMER_SNAPSHOT_STALE``: a snapshot that is
not verified is never read as current).
"""

from __future__ import annotations

import csv
import io
import os
import stat
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from .consumer_manifest import (
    FILENAME,
    MAX_BYTES,
    ConsumerManifest,
    ManifestReading,
    read_manifest_bytes,
    token_issues,
)
from .consumer_record import normalized_distribution
from .consumer_request import bundle_declarations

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
NOT_IN_EFFECT = "E_CONSUMER_RULE_NOT_IN_EFFECT"
SNAPSHOT_STALE = "E_CONSUMER_SNAPSHOT_STALE"
RECORD_BYTES = 16 * 1024 * 1024
"""The largest ``RECORD`` read (ADR 0009, *Safe file reading*)."""


class UnsafeFile(OSError):
    """A file the safe reading refuses: a link, not a regular file, or too large."""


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
    path_entries: Sequence[object] | None = None,
) -> Discovery:
    """Find and classify every consumer manifest: installed packages and the bundles given.

    Parameters
    ----------
    bundles
        The LabConstrictor app's ``(ID, path)`` declarations, a list of pairs. A mapping is
        refused: it cannot hold one ID twice.
    path_entries
        The roots to search; None: ``sys.path``, read once.

    Raises
    ------
    TypeError
        For bundle declarations that are not a sequence of ``(ID, path)`` pairs.
    """
    declared = bundle_declarations(bundles)
    roots = list(sys.path if path_entries is None else path_entries)
    candidates, unknown = package_candidates(roots)
    notes = []
    seen = set()
    for consumer, path in declared:
        if (consumer, path) in seen:
            notes.append(f"the bundle {consumer}={path} is declared twice; listed once")
            continue
        seen.add((consumer, path))
        candidates.append(bundle_candidate(consumer, path))
    return Discovery(classify(candidates, unknown), tuple(unknown), tuple(notes))


def bundle_candidate(consumer: str, path: str) -> Candidate:
    """Return the candidate of one bundle declaration, read by the safe reading rules."""
    source = Source.bundled(path)
    reasons = tuple(issue.text() for issue in token_issues(consumer, "bundle ID"))
    try:
        data = safe_read(Path(path), MAX_BYTES)
    except UnsafeFile as exc:
        return Candidate(consumer, source, UNSAFE, reasons=(*reasons, f"{UNSAFE_SOURCE}: {exc}"))
    except OSError as exc:
        why = f"{UNSAFE_SOURCE}: unreadable bundle {path}: {exc.strerror or exc}"
        return Candidate(consumer, source, UNREADABLE, reasons=(*reasons, why))
    return read_candidate(consumer, source, data, reasons)


def read_candidate(
    consumer: str, source: Source, data: bytes, reasons: tuple[str, ...] = ()
) -> Candidate:
    """Return a ``read`` candidate: its bytes validated, the ID compared, the rules in effect."""
    reading = read_manifest_bytes(data)
    found = [*reasons, *(issue.text() for issue in reading.errors)]
    manifest = reading.manifest
    if manifest is not None and manifest.consumer != consumer:
        found.append(f"{ID_MISMATCH}: declared {consumer!r}, the file says {manifest.consumer!r}")
    if manifest is not None and manifest.dimensions["requires_calibration"]:
        axes = ", ".join(manifest.dimensions["requires_calibration"])
        found.append(
            f"{NOT_IN_EFFECT}: requires_calibration = [{axes}] takes effect only with Spec ADR "
            "0009 prerequisite P-3 (the validated calibration record of ADR 0010)"
        )
    if manifest is not None and manifest.snapshot is not None:
        found.append(
            f"{SNAPSHOT_STALE}: the [snapshot] cannot be verified against the installed members "
            "by this version of preprocessing, so its derived rules are never read as current"
        )
    return Candidate(consumer, source, READ, reading.sha256, reading, tuple(found))


def safe_read(path: Path, bound: int) -> bytes:
    """Read a regular file whose last component is no link, without blocking, at most ``bound``.

    Raises
    ------
    UnsafeFile
        For a symbolic link, a file that is not regular, or one larger than ``bound``.
    OSError
        When it cannot be opened or read.
    """
    if path.is_symlink():
        raise UnsafeFile(f"{path} is a symbolic link")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_BINARY", 0)
    handle = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise UnsafeFile(f"{path} is not a regular file")
        with os.fdopen(handle, "rb", closefd=False) as stream:
            data = stream.read(bound + 1)
    finally:
        os.close(handle)
    if len(data) > bound:
        raise UnsafeFile(f"{path} is too large (more than {bound} bytes)")
    return data


def package_candidates(roots: Iterable[object]) -> tuple[list[Candidate], list[str]]:
    """Return the candidates every installed distribution declares, and the unknown sources.

    A root that cannot be examined (not even whether it exists: a folder the user cannot
    enter) is an unknown source, never an error: discovery runs for every run, with or without
    a pick. A distribution found more than once (in two roots, or twice in one) is
    ``E_CONSUMER_SOURCE_UNSAFE``, "ambiguous distribution" (ADR 0009, metadata reader step 3).
    """
    candidates, unknown, done, seen = [], [], set(), {}
    for index, entry in enumerate(roots):
        if type(entry) is not str:
            unknown.append(f"unsupported sys.path entry {index} ({type(entry).__name__})")
            continue
        try:
            path = Path(entry or ".")
            if not path.exists():
                continue
            root = path.resolve()
            if root in done:
                continue
            done.add(root)
            if root.is_file():
                unknown.append(f"a zip root this version does not read: {entry}")
                continue
            for child in sorted(root.iterdir()):
                candidates += _distribution_candidates(root, child, unknown, seen)
        except OSError as exc:
            unknown.append(f"unreadable root {entry}: {exc.strerror or exc}")
    return [_unambiguous(candidate, seen) for candidate in candidates], unknown


def _unambiguous(candidate: Candidate, seen: Mapping[str, list[Path]]) -> Candidate:
    """Return a package candidate of a distribution found more than once as unsafe."""
    places = seen.get(candidate.source.key, []) if candidate.source.rank == 0 else []
    if len(places) < 2:
        return candidate
    where = ", ".join(str(place) for place in places)
    why = f"{UNSAFE_SOURCE}: ambiguous distribution {candidate.source.key}: {where}"
    return Candidate(candidate.consumer, candidate.source, UNSAFE, reasons=(why,))


def _distribution_candidates(
    root: Path, child: Path, unknown: list[str], seen: dict[str, list[Path]]
) -> list[Candidate]:
    """Return the consumer candidates one metadata folder of a root declares.

    Every ``*.dist-info`` folder is noted in ``seen`` under its normalized name.
    """
    name = child.name.lower()
    if not name.endswith((".dist-info", ".egg-info")):
        return []
    if name.endswith(".dist-info"):
        stem = child.name[: -len(".dist-info")].partition("-")[0]
        seen.setdefault(normalized_distribution(stem), []).append(child)
    try:
        declared = _declarations(child / "entry_points.txt")
    except (UnicodeDecodeError, OSError, ValueError):
        unknown.append(f"unreadable metadata {child}")
        return []
    if not declared:
        return []
    if name.endswith(".egg-info") or child.is_symlink():
        why = f"{UNSAFE_SOURCE}: unsupported metadata source {child}"
        source = Source.package(
            normalized_distribution(child.name.rsplit("-", 1)[0].split(".")[0]), ""
        )
        return [Candidate(consumer, source, UNSAFE, reasons=(why,)) for consumer, _ in declared]
    return _located(root, child, declared)


def _declarations(path: Path) -> list[tuple[str, str]]:
    """Return the ``(name, value)`` pairs of the consumer group in one ``entry_points.txt``."""
    if not path.exists() and not path.is_symlink():
        return []
    text = safe_read(path, MAX_BYTES).decode("utf-8")
    section, out = None, []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
        elif section == GROUP:
            name, equals, value = line.partition("=")
            if not equals:
                raise ValueError(f"not an entry point: {line!r}")
            out.append((name.strip(), value.strip()))
    return out


def _located(root: Path, info: Path, declared: list[tuple[str, str]]) -> list[Candidate]:
    """Return the candidates of a ``*.dist-info`` distribution, located through its ``RECORD``."""
    distribution, version, problem = _identity(info)
    source = Source.package(distribution, version)
    names = [name for name, _ in declared]
    out = []
    for consumer, value in declared:
        reasons = [issue.text() for issue in token_issues(consumer, "entry point name")]
        if names.count(consumer) > 1:
            reasons.append(f"{ENTRY_POINT}: {consumer} declared more than once in one distribution")
        if not value.isidentifier() or not value.isascii():
            reasons.append(f"{ENTRY_POINT}: {value!r} is not one top-level package name")
        if problem:
            reasons.append(f"{UNSAFE_SOURCE}: {problem}")
        if reasons:
            out.append(Candidate(consumer, source, UNSAFE, reasons=tuple(reasons)))
            continue
        out.append(_package_file(root, info, consumer, value, source))
    return out


def _identity(info: Path) -> tuple[str, str, str | None]:
    """Return a distribution's normalized name and version from ``METADATA``, and any problem."""
    stem = info.name[: -len(".dist-info")]
    dir_name, _, dir_version = stem.partition("-")
    try:
        text = safe_read(info / "METADATA", MAX_BYTES).decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return normalized_distribution(dir_name), dir_version, f"unreadable metadata {info}: {exc}"
    headers = {}
    for line in text.splitlines():
        if not line.strip():
            break  # the header block ends at the first empty line
        key, colon, value = line.partition(":")
        if colon and key in ("Name", "Version") and key not in headers:
            headers[key] = value.strip()
    name, version = normalized_distribution(headers.get("Name", "")), headers.get("Version", "")
    if name != normalized_distribution(dir_name) or version != dir_version:
        return name or normalized_distribution(dir_name), version, f"ambiguous distribution {info}"
    return name, version, None


def _package_file(root: Path, info: Path, consumer: str, value: str, source: Source) -> Candidate:
    """Return the candidate of one declaration: the file located, checked and read."""
    wanted = (f"{value}/{FILENAME}", f"{value}/__init__.py")
    try:
        data = safe_read(info / "RECORD", RECORD_BYTES).decode("utf-8")
        listed = [row[0] for row in csv.reader(io.StringIO(data)) if row]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        why = f"{UNSAFE_SOURCE}: no readable installed-file inventory (RECORD) in {info}: {exc}"
        return Candidate(consumer, source, UNSAFE, reasons=(why,))
    missing = [path for path in wanted if listed.count(path) != 1]
    if missing:
        why = f"{UNSAFE_SOURCE}: {', '.join(missing)} not listed exactly once in {info}/RECORD"
        return Candidate(consumer, source, UNSAFE, reasons=(why,))
    try:
        for relative in wanted:
            _contained(root, relative)
        _ = safe_read(root / wanted[1], MAX_BYTES)
        data = safe_read(root / wanted[0], MAX_BYTES)
    except UnsafeFile as exc:
        return Candidate(consumer, source, UNSAFE, reasons=(f"{UNSAFE_SOURCE}: {exc}",))
    except OSError as exc:
        why = f"{UNSAFE_SOURCE}: {exc.filename or root}: {exc.strerror or exc}"
        return Candidate(consumer, source, UNREADABLE, reasons=(why,))
    return read_candidate(consumer, source, data)


def _contained(root: Path, relative: str) -> None:
    """Raise :class:`UnsafeFile` when a component below the root is a symbolic link."""
    current = root
    for part in relative.split("/"):
        current = current / part
        if current.is_symlink():
            raise UnsafeFile(f"{current} is a symbolic link")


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


def with_reason(found: Classified, reason: str) -> Classified:
    """Return a classification with one more reason (a pinned re-check's)."""
    return replace(found, reasons=(*found.reasons, reason))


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
    "safe_read",
]
