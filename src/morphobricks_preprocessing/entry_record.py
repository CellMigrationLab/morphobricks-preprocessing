"""The run record of a brick's entry output, and its reuse-or-refuse rule (Spec ADR 0007).

Every brick's entry (``<brick>.run_folder``) writes one output folder next to the run folder,
``<parent>/<run folder name>__<brick_id>`` (RE9, :func:`default_output`), and in it, last, the
record ``morphobricks_entry.json`` (RE8). This module is the one implementation of that record
for every brick that depends on preprocessing (ADR 0007 J2-0; MorphoFeature's ``brick_cache``
key is to use the same code identity):

- :func:`brick_identity`: the brick's code identity, at least as strong as MorphoFeature's
  ``brick_cache`` key: the SHA-256 of the brick's installed ``RECORD`` and its Git commit,
  **every installed file of the brick hashed** against ``RECORD`` on each run
  (:func:`.code_identity.code_identity`); the Python version and the machine; every library the
  brick may compute with (its requirements, directly or through another, the names a caller
  adds, every installed ``nvidia-*``), each by name, version, Git commit and the SHA-256 of its
  ``RECORD`` (no per-file hashing of libraries; an absent one recorded absent); the thread
  setting (recorded, not in the identity: RE7, owner decision 3); and the caller's
  provider-manifest and model-weight SHA-256. An editable install of
  the brick or of such a library, a brick or library without ``RECORD`` or a brick file that
  differs from its ``RECORD`` makes the identity ``uncertain`` with the reason.
- :func:`build_record`: the record of one output: ``entry_version`` (1), ``brick``,
  ``run_folder`` (``RunInputs``: the manifest's SHA-256, the description's SHA-256 and section
  digests, the histogram table's digest), ``source`` (each image and mask the request reads: its
  content SHA-256, or ``fingerprint_only``), ``resolver`` (the provenance as is), ``settings``
  (:class:`.entry_settings.EntrySettings`), ``execution``, ``locations`` (information),
  ``outputs`` (every file with its SHA-256), ``identity`` and ``written_at`` (the one volatile
  field).
- :func:`check_entry_record`: the strict reader of a written record (:class:`EntryRecordError`).
- :func:`reuse_or_refuse`: RE10. An output that does not exist is computed (None); one that is
  complete, of an equal and certain identity, with every listed file's SHA-256 verified, is
  reused (an :class:`EntryResult` with ``reused``); anything else is refused with the ADR's code
  (``ENTRY_OUTPUT_EXISTS``, ``ENTRY_OUTPUT_INCOMPLETE``, ``ENTRY_IDENTITY_UNCERTAIN``, or the
  resolver's ``RESOLVER_VERSION_UNSUPPORTED``). An output is never overwritten or deleted.
- :func:`check_output_place` (``ENTRY_OUTPUT_PLACE``), :func:`staging_folder` and
  :func:`publish`: an output is computed into a staging folder in its parent and moved onto its
  path in one rename that fails when the path exists (exclusive publication).
"""

from __future__ import annotations

import dataclasses
import datetime
import hashlib
import json
import os
import re
import warnings
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from ._io import file_sha256, new_name  # the one file digest (ADR 0014 S2)
from .entry_errors import (
    UNCERTAIN_CODE,
    UNCERTAIN_MOVED,
    UNCERTAIN_RECORD,
    EntryError,
    entry_identity_uncertain,
    entry_output_exists,
    entry_output_incomplete,
    other_version_text,
    scope_shown,
    uncertain_code_fix,
)
from .entry_identity import brick_identity as brick_identity
from .entry_identity import library_identity as library_identity
from .entry_identity import plain as _plain
from .entry_identity import uncertain_library as uncertain_library
from .entry_publish import ENTRY_FILENAME as ENTRY_FILENAME
from .entry_publish import check_output_place as check_output_place
from .entry_publish import default_output as default_output
from .entry_publish import publish as publish
from .entry_publish import staging_folder as staging_folder

ENTRY_VERSION = 1
"""The record version this package writes and reads."""
FINGERPRINT_ONLY = "fingerprint_only"
"""A source the run recorded no content SHA-256 for."""
RECORD_KEYS = (
    "brick",
    "entry_version",
    "execution",
    "identity",
    "locations",
    "outputs",
    "resolver",
    "run_folder",
    "settings",
    "source",
    "written_at",
)
"""Every key of a record, sorted (no other key is read or written)."""


class EntryRecordError(ValueError):
    """A ``morphobricks_entry.json`` that is not a record this package reads (the reason)."""


class EntryIdentityWarning(UserWarning):
    """An output written under an uncertain code identity: it will never be reused (RE10)."""


def identity_warning(record: Mapping, output: str | os.PathLike | None = None) -> str | None:
    """Return what a first run under an uncertain identity tells its user, or None if certain.

    ADR 0007 RE10 publishes such an output and never reuses it; saying so when it is written
    spares the user a refusal they cannot explain on the next run. ``output`` is the published
    output's path, when known (:func:`write_entry_record` writes into the staging folder).
    """
    brick = record["brick"]
    if not (reason := brick.get("uncertain")):
        return None
    fix = uncertain_code_fix(brick.get("distribution"), uncertain_library(brick), reason=reason)
    subject = "This output" if output is None else f"The output {output}"
    return (
        f"{subject} is written, but its code identity is uncertain ({reason}), so it "
        "will never be reused: a later run or check with this output is refused with "
        f"ENTRY_IDENTITY_UNCERTAIN. {fix}"
    )


@dataclass(frozen=True)
class EntryResult:
    """What a brick's entry returns (ADR 0007 "The entry contract").

    Attributes
    ----------
    output
        The output folder.
    reused
        True when an equal output was reused: nothing computed, nothing written.
    record
        The output's record, read-only.
    """

    output: Path
    reused: bool
    record: Mapping[str, object]

    def __post_init__(self) -> None:
        object.__setattr__(self, "record", _frozen(self.record))


def _frozen(value: object) -> object:
    """Return ``value`` with every mapping read-only and every list a tuple."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: _frozen(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_frozen(v) for v in value)
    return value


def canonical_json(value: object) -> str:
    """Return ``value`` as canonical JSON: sorted keys, UTF-8 text, ``repr`` floats, compact."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def run_folder_part(inputs: object) -> dict[str, object]:
    """Return the ``run_folder`` part from an opened ``RunInputs`` (no pixel is read).

    ``path`` and ``plane_histograms.file_sha256`` are information only; the histogram table's
    identity digest is its ``content_sha256`` (ADR 0008 PQ6), the one the run manifest records
    (``histogram_table_content_sha256``). ``RunInputs.open`` refuses a schema version 5 run
    before this is built.
    """
    manifest = inputs.manifest
    description = manifest.experiment_description or {}
    return {
        "path": str(inputs.output_folder),
        "run_manifest_sha256": inputs.manifest_sha256,
        "description_sha256": description.get("sha256"),
        "section_digests": dict(sorted(inputs.section_digests().items())),
        "plane_histograms": {
            "schema_version": manifest.schema_version,
            "content_sha256": manifest.histogram_table_content_sha256,
            "file_sha256": manifest.histogram_table_sha256,
        },
    }


def source_part(
    inputs: object, images: Iterable[str], masks: Iterable[str] = ()
) -> dict[str, dict[str, str]]:
    """Return the ``source`` part: each image and mask the request reads, as the run verified it.

    The content SHA-256 ``RunInputs.open`` verified (a run with ``verify_content``), or
    :data:`FINGERPRINT_ONLY` when the run recorded none. A mask is always
    :data:`FINGERPRINT_ONLY`: the open compares its fingerprint, never its content.
    """
    entries = {entry.relative_path: entry for entry in inputs.files}
    found = {}
    for image in sorted(set(images)):
        sha = getattr(entries.get(image), "content_sha256", None) if image in entries else None
        found[image] = sha or FINGERPRINT_ONLY
    return {
        "images": found,
        "masks": {mask: FINGERPRINT_ONLY for mask in sorted(set(masks))},
    }


def resolver_part(provenance: object) -> dict[str, object]:
    """Return the ``resolver`` part: the resolver's ``Provenance`` as plain data, as is.

    ``fov_scope`` is the scope's ``as_record()`` (Spec ADR 0002 AR12), so its ``scope_digest`` is
    part of the output's identity (ADR 0007): a run over other images is not reused.
    ``mask_conversions`` holds each conversion's ``as_record()`` with no key changed (ADR 0005
    BM10).
    """
    conversions = [c.as_record() for c in provenance.mask_conversions]
    scope = provenance.fov_scope
    return {
        "resolver_version": provenance.resolver_version,
        "description_sha256": provenance.description_sha256,
        "section_digests": dict(provenance.section_digests),
        "request": _plain(dataclasses.asdict(provenance.request)),
        "mask_conversions": _plain(conversions),
        "fov_scope": None if scope is None else scope.as_record(),
    }


def _identity_data(record: Mapping) -> dict[str, object]:
    """Return what the identity is the digest of (ADR 0007 "The run record")."""
    run_folder = {
        k: v for k, v in record["run_folder"].items() if k not in ("path", "plane_histograms")
    }
    run_folder["plane_histograms"] = {
        k: v for k, v in record["run_folder"]["plane_histograms"].items() if k != "file_sha256"
    }
    # The thread setting is recorded, not identity (ADR 0007 RE7, E6; owner decision 3 of
    # 1 December 2026; ADR 0004 EW9).
    brick = {k: v for k, v in record["brick"].items() if k not in ("uncertain", "threads")}
    settings = {
        key: entry["value"] for key, entry in record["settings"].items() if entry["affects_values"]
    }
    return {
        "entry_version": record["entry_version"],
        "brick": brick,
        "run_folder": run_folder,
        "resolver": _resolver_identity(record["resolver"]),
        "settings": settings,
    }


def _resolver_identity(resolver: Mapping) -> dict[str, object]:
    """Return the resolver part without the order its images were named in (Spec ADR 0002 AR12).

    ``fov_scope`` holds the same images, sorted, and how they were chosen; a part without it
    keeps the request's own list.
    """
    request = resolver.get("request")
    if resolver.get("fov_scope") is None or not isinstance(request, Mapping):
        return dict(resolver)
    return {**resolver, "request": {k: v for k, v in request.items() if k != "fov_subset"}}


def identity_digest(record: Mapping) -> str:
    """Return the SHA-256 of the canonical JSON of the record's identity fields."""
    return hashlib.sha256(canonical_json(_plain(_identity_data(record))).encode()).hexdigest()


def build_record(
    *,
    brick: Mapping[str, object],
    run_folder: Mapping[str, object],
    source: Mapping[str, object],
    resolver: Mapping[str, object],
    settings: object,
    outputs: Mapping[str, str],
    execution: Mapping[str, object] | None = None,
    locations: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Return a complete record (its ``identity`` computed), ready for :func:`write_entry_record`.

    ``settings`` is an :class:`.entry_settings.EntrySettings` (its ``record()``) or that record
    as a mapping; a default device the CPU replaced is written to ``execution.device_default``
    from the former. ``outputs`` maps every file the entry wrote (relative path with ``/``) to its
    SHA-256 (:func:`output_files`). An uncertain ``brick`` is recorded with its reason; such an
    output is never reused.
    """
    settings_record = settings.record() if hasattr(settings, "record") else settings
    execution = dict(execution or {})
    if (replaced := getattr(settings, "device_default", None)) is not None:
        execution["device_default"] = replaced
    record = _plain(
        {
            "entry_version": ENTRY_VERSION,
            "brick": brick,
            "run_folder": run_folder,
            "source": source,
            "resolver": resolver,
            "settings": settings_record,
            "execution": execution,
            "locations": locations or {},
            "outputs": dict(sorted(outputs.items())),
            "written_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        }
    )
    record["identity"] = identity_digest(record)
    return record


def write_entry_record(folder: str | os.PathLike, record: Mapping) -> Path:
    """Write ``record`` as ``morphobricks_entry.json`` in ``folder`` (canonical, UTF-8, LF).

    Call it last: the record marks a complete output. It is checked by :func:`check_entry_record`
    before it is written, and never replaces an existing record. A record whose ``brick`` is
    uncertain is written and an :class:`EntryIdentityWarning` (:func:`identity_warning`) says that
    the output will never be reused.
    """
    data = _plain(record)
    _checked(data, Path(folder) / ENTRY_FILENAME)
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
    path = Path(folder) / ENTRY_FILENAME
    with open(new_name(path), "x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    # Only once the record is on disk: the warning says the output is written.
    if (message := identity_warning(data)) is not None:
        warnings.warn(message, EntryIdentityWarning, stacklevel=2)
    return path


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict:
    """Build one JSON object, refusing a key given twice."""
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise EntryRecordError("a key is given twice")
    return dict(pairs)


def _no_constant(name: str) -> object:
    """Refuse ``NaN`` and ``Infinity``, which are not JSON."""
    raise EntryRecordError(f"it holds {name}, which is not JSON")


def _checked(data: object, where: Path) -> dict:
    """Return ``data`` as a record of :data:`ENTRY_VERSION`, or refuse it with the reason."""
    if not isinstance(data, dict):
        raise EntryRecordError("it is not a JSON object")
    if data.get("entry_version") != ENTRY_VERSION:
        raise EntryRecordError(
            f"entry version {data.get('entry_version')!r} is not {ENTRY_VERSION}"
        )
    if tuple(sorted(data)) != RECORD_KEYS:
        raise EntryRecordError(f"its keys are not {list(RECORD_KEYS)}")
    shapes = {
        "brick": dict,
        "run_folder": dict,
        "source": dict,
        "resolver": dict,
        "settings": dict,
        "execution": dict,
        "locations": dict,
        "outputs": dict,
        "identity": str,
        "written_at": str,
    }
    for key, kind in shapes.items():
        if not isinstance(data[key], kind):
            raise EntryRecordError(f"its {key!r} is not a {kind.__name__}")
    for name, sha in data["outputs"].items():
        if not _is_sha(sha) or not _safe_relative(name):
            raise EntryRecordError(f"its output {name!r} is not a relative path with a SHA-256")
    if name := next((k for k, v in data["settings"].items() if not _setting_ok(v)), None):
        raise EntryRecordError(f"its setting {name!r} has no value, source and affects_values")
    try:
        expected = identity_digest(data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise EntryRecordError(f"its identity fields are incomplete ({exc})") from exc
    if data["identity"] != expected:
        raise EntryRecordError("its identity is not the digest of its fields")
    return data


def _setting_ok(entry: object) -> bool:
    """Return True for a recorded setting: a value, a source and ``affects_values``."""
    return (
        isinstance(entry, dict)
        and {"value", "source", "affects_values"} <= set(entry)
        and isinstance(entry["affects_values"], bool)
    )


def _is_sha(value: object) -> bool:
    """Return True for a SHA-256 in lower-case hex."""
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _safe_relative(name: str) -> bool:
    """Return True for a relative path with ``/`` that stays inside its folder."""
    parts = name.split("/")
    return bool(name) and not name.startswith("/") and "\\" not in name and ".." not in parts


def check_entry_record(path: str | os.PathLike) -> dict[str, object]:
    """Read and check a ``morphobricks_entry.json``: strict JSON, every key, its identity.

    Raises
    ------
    EntryRecordError
        For a file that is not UTF-8 JSON, gives a key twice or holds ``NaN``, is of another
        entry version, lacks or adds a key, or whose ``identity`` is not its fields' digest.
    OSError
        When the file cannot be read.
    """
    raw = Path(path).read_bytes()
    try:
        data = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_no_duplicates, parse_constant=_no_constant
        )
    except UnicodeDecodeError as exc:
        raise EntryRecordError("it is not UTF-8 text") from exc
    except json.JSONDecodeError as exc:
        raise EntryRecordError(f"it is not valid JSON ({exc.msg})") from exc
    return _checked(data, Path(path))


def output_files(folder: str | os.PathLike) -> dict[str, str]:
    """Return every file of an output folder (relative path with ``/``) and its SHA-256.

    The record is left out. A link, or anything that is not a regular file or folder, is
    refused with :class:`EntryRecordError` (an output holds only regular files and folders).
    """
    root = Path(folder)
    found: dict[str, str] = {}
    for current, folders, files in os.walk(root, followlinks=False):
        for name in sorted(folders):
            if (Path(current) / name).is_symlink():
                raise EntryRecordError(f"it holds the link {name}")
        for name in sorted(files):
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink() or not path.is_file():
                raise EntryRecordError(f"it holds {relative}, which is not a regular file")
            if relative != ENTRY_FILENAME:
                found[relative] = file_sha256(path)
    return dict(sorted(found.items()))


def _differences(old: object, new: object, where: str) -> list[str]:
    """Return the dotted paths of the identity fields that differ, leaf by leaf."""
    if isinstance(old, dict) and isinstance(new, dict):
        found: list[str] = []
        for key in sorted(set(old) | set(new)):
            here = f"{where}.{key}" if where else str(key)
            if key not in old or key not in new:
                found.append(here)
            else:
                found += _differences(old[key], new[key], here)
        return found
    return [] if old == new else [where]


def _moved_problem(old: Mapping, new: Mapping) -> str | None:
    """Return why a moved source cannot be compared, or None when every source is verified equal.

    A source that moved is compared by its content SHA-256 only (ADR 0007 "A moved source"):
    an image or mask recorded or now known only by its fingerprint makes the identity uncertain.
    """
    if old["locations"] == new["locations"]:
        return None
    for kind in ("images", "masks"):
        before, now = old["source"].get(kind, {}), new["source"].get(kind, {})
        unverified = [
            path
            for path in sorted(set(before) | set(now))
            if FINGERPRINT_ONLY in (before.get(path), now.get(path))
            or before.get(path) != now.get(path)
        ]
        if unverified:
            return (
                f"the {kind} are at another location than the output records, and "
                f"{unverified[0]} was not content-verified"
            )
    return None


def reuse_or_refuse(
    output: str | os.PathLike,
    record: Mapping[str, object],
    *,
    supported_resolver_versions: Iterable[int],
) -> EntryResult | None:
    """Decide what an entry does with its output folder (RE10); never writes or deletes.

    Parameters
    ----------
    output
        The output folder (its place already checked).
    record
        The record this run would write (:func:`build_record`, ``outputs`` empty): its identity
        is compared with the existing output's.
    supported_resolver_versions
        The brick's ``SUPPORTED_RESOLVER_VERSIONS``: the existing output's recorded resolver
        version must be one of them (ADR 0005 BM10).

    Returns
    -------
    EntryResult or None
        None when the output does not exist (compute it); a reused result when it holds a
        complete output of an equal, certain identity whose every file is verified.

    Raises
    ------
    EntryError
        ``ENTRY_OUTPUT_INCOMPLETE`` (no readable record, a listed file missing or differing, a
        file not listed, a link), ``ENTRY_IDENTITY_UNCERTAIN`` (the installed code's or the
        record's identity uncertain, a record of another version, a moved source not
        content-verified) or ``ENTRY_OUTPUT_EXISTS`` (another identity, each field named).
    ResolverVersionError
        ``RESOLVER_VERSION_UNSUPPORTED``: the output was made with a resolver version that the
        brick does not support. The message names the folder (:func:`.entry_errors.
        other_version_text`); when the installed resolver is itself not supported, it is
        normalization's text about the installation.
    """
    from morphobricks_normalization.contracts import refuse_resolver_version

    folder = Path(output)
    brick = record["brick"]["brick_id"]
    if not folder.exists():
        return None
    if record["brick"].get("uncertain"):
        raise entry_identity_uncertain(
            folder,
            record["brick"]["uncertain"],
            UNCERTAIN_CODE,
            record["brick"]["distribution"],
            library=uncertain_library(record["brick"]),
        )
    path = folder / ENTRY_FILENAME
    if not path.is_file() or path.is_symlink():
        raise entry_output_incomplete(folder, brick, "it holds no record")
    try:
        found = check_entry_record(path)
    except EntryRecordError as exc:
        if str(exc).startswith("entry version"):
            raise entry_identity_uncertain(folder, str(exc), UNCERTAIN_RECORD) from exc
        raise entry_output_incomplete(folder, brick, f"its record cannot be read: {exc}") from exc
    except OSError as exc:
        raise entry_output_incomplete(folder, brick, f"its record cannot be read: {exc}") from exc
    if found["brick"].get("uncertain"):
        reason = f"it was computed under an uncertain identity: {found['brick']['uncertain']}"
        raise entry_identity_uncertain(folder, reason, UNCERTAIN_RECORD)
    try:
        files = output_files(folder)
    except EntryRecordError as exc:
        raise entry_output_incomplete(folder, brick, str(exc)) from exc
    if files != found["outputs"]:
        changed = sorted(set(files) ^ set(found["outputs"])) or sorted(
            name for name in files if files[name] != found["outputs"][name]
        )
        raise entry_output_incomplete(folder, brick, f"{changed[0]} is not as its record lists it")
    supported = tuple(supported_resolver_versions)
    made_with = found["resolver"].get("resolver_version")
    if made_with not in supported:
        installed = record["resolver"].get("resolver_version")
        refusal = refuse_resolver_version(made_with, supported)
        if installed not in supported:  # the installed one is not supported: the text says so
            raise refuse_resolver_version(installed, supported)
        raise type(refusal)(
            other_version_text(refusal.code, folder, made_with, installed),
            found=refusal.found,
            supported=refusal.supported,
        )
    moved = _moved_problem(found, _plain(record))
    if moved is not None:
        raise entry_identity_uncertain(folder, moved, UNCERTAIN_MOVED)
    if found["identity"] != identity_digest(_plain(record)):
        new = _plain(record)
        differences = _differences(_plain(_identity_data(found)), _plain(_identity_data(new)), "")
        scopes = found["resolver"].get("fov_scope"), new["resolver"].get("fov_scope")
        raise entry_output_exists(
            folder, brick, differences or ["identity"], scope_shown(differences, *scopes)
        )
    return EntryResult(folder, True, found)


def recorded_settings(record: Mapping) -> dict[str, object]:
    """Return an earlier output's settings (``<section>.<key>`` -> value), source ``record``."""
    return {key: entry["value"] for key, entry in record["settings"].items()}


def entry_error_json(error: EntryError | Exception) -> str:
    """Return the one JSON object a command line writes on stderr for a refusal.

    An :class:`.entry_errors.EntryError` gives its four keys; any other coded refusal
    (``RUN_FOLDER_*``, ``A_*``, ``RESOLVER_VERSION_UNSUPPORTED``) its code and message, with its
    ``paths`` as subjects when it has them.
    """
    if isinstance(error, EntryError):
        data = error.as_json()
    else:
        data = {
            "code": getattr(error, "code", None),
            "message": str(error),
            "fix": "",
            "subjects": [str(p) for p in getattr(error, "paths", ())],
        }
    return canonical_json(data)
