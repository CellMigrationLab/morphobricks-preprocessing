"""The filesystem-only metadata reader of consumer discovery (Spec ADR 0009, steps 1-4).

``importlib.metadata`` consults every ``sys.meta_path`` finder and calls methods of objects it
did not create, so discovery reads Python's metadata as data instead. Every place Python's own
metadata search could find a distribution is **accounted for**: read, found irrelevant by
reading it as data, or recorded as an **unknown source** with a named reason.

1. **Roots.** ``sys.path`` and ``sys.meta_path`` are read once; either not exactly a ``list``
   is an unknown source. A ``sys.path`` entry that is exactly ``str`` or exactly the standard
   library's concrete ``pathlib`` path class is a path; any other entry is an unknown source
   ("unsupported sys.path entry"). A path that does not exist, or a regular file that is not a
   zip archive, contributes nothing; a folder is a **folder root**, a zip archive a **zip
   root**; a path that cannot be examined or read is an unknown source ("unreadable root").
   A root is resolved once (links at or above it are the interpreter's configuration); one
   physical folder reached twice is one root.
2. **Metadata entries.** Each root's children whose name ends, ignoring case, in
   ``.dist-info`` or ``.egg-info`` (and the ``EGG-INFO`` of a root named ``*.egg``). A
   ``*.dist-info`` folder that is not a link, with a regular ``METADATA`` and, when present,
   a regular ``entry_points.txt``, is **read** (:class:`Distribution`). Anything else (an
   ``*.egg-info``, ``EGG-INFO``, a linked ``*.dist-info``, any entry of a zip root) is **not
   read as a distribution** (:class:`NotRead`): its ``entry_points.txt`` is read once as
   bytes, only to decide its relevance. Metadata whose relevance cannot be decided, and a
   read ``*.dist-info`` with an unreadable or malformed ``METADATA`` or ``entry_points.txt``,
   is an unknown source ("unreadable metadata").
3. **Identity, apart from relevance** (ChatGPT ji B2). Every metadata entry, read or not,
   keeps the names Python finds it by: the name its search indexes it under (the folder name's
   part before ``-``; an ``EGG-INFO``'s, the ``.egg`` root's as written) and the name its
   global ``entry_points()`` keeps only the first distribution of (that folder name when the
   entry ends exactly in ``.dist-info`` or ``.egg-info``, else its ``METADATA`` or
   ``PKG-INFO`` ``Name``). A same-name entry that declares nothing still decides which
   distribution Python treats as installed. A name that must be read and cannot be is an
   unknown source ("unreadable metadata"), never a guess.
4. Ambiguous distributions are judged by discovery, from :attr:`Scan.distributions` and the
   identities of :attr:`Scan.not_read`.
5. ``sys.meta_path``: :mod:`.consumer_finders`.

No finder, path hook, loader, ``EntryPoint`` or ``Distribution`` method is called. The
trusted-interpreter boundary (owner answer O11): audit hooks, tracers and patched standard
library objects already installed are not detected.
"""

from __future__ import annotations

import codecs
import os
import pathlib
import re
import stat
import sys
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from .consumer_files import UnsafeFile, read_below, read_followed
from .consumer_finders import unknown_finders
from .consumer_record import normalized_distribution

METADATA_BYTES = 1024 * 1024
"""The most bytes read of an ``entry_points.txt`` or a ``METADATA`` header block (1 MiB)."""
_PATH_CLASSES = (pathlib.PosixPath, pathlib.WindowsPath)
_ENTRIES = (".dist-info", ".egg-info")
_QUALNAME = type.__dict__["__qualname__"]
_ROOT_ERRORS = (
    OSError,
    ValueError,
    RuntimeError,
    NotImplementedError,
    EOFError,
    zlib.error,
    zipfile.BadZipFile,
)
"""What reading one root may raise (a damaged or encrypted zip archive included)."""


@dataclass(frozen=True)
class Declaration:
    """One entry point as its ``entry_points.txt`` states it: group, name, value and line."""

    group: str
    name: str
    value: str
    line: int


# zipfile decodes member names without the UTF-8 flag as CP437. Looking the codec up the first
# time imports ``encodings.cp437`` through ``sys.meta_path``, a foreign finder's callback: it is
# looked up here, when this module is imported, never during a scan (ChatGPT ji B1).
codecs.lookup("cp437")

_LINE_END = re.compile(r"\r\n|\r|\n")
"""A line end of a ``METADATA`` header block (the email parser's)."""
_FIELD = re.compile(r"[\x21-\x39\x3b-\x7e]+")
"""A header field name as Python's email parser reads one: printable ASCII but ``:`` (RFC 5322
``ftext``). A line before the empty line that starts otherwise ends the headers for that parser,
so the ``Name`` and ``Version`` after it would be body text (ChatGPT ji B3)."""


class MalformedMetadata(ValueError):  # noqa: N818 - a ValueError, as the callers catch
    """A ``METADATA`` header block this reader refuses rather than guess an identity from."""


_NAME = re.compile(r"[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?")
"""A valid distribution name (the core metadata ``Name`` grammar)."""


@dataclass(frozen=True)
class Distribution:
    """A read ``*.dist-info``: its root, folder, normalized name, version and entry points.

    ``problem`` is "ambiguous distribution" when ``METADATA`` disagrees with the folder name,
    "malformed distribution metadata" when its name or version is missing or not valid.
    ``folder_name`` is the name in the folder's own name, as Python indexes it.
    """

    root: Path
    folder: str
    name: str
    version: str
    declarations: tuple[Declaration, ...]
    problem: str | None = None
    folder_name: str = ""

    @property
    def path(self) -> Path:
        """The ``*.dist-info`` folder."""
        return self.root / self.folder

    def declared(self, group: str) -> tuple[Declaration, ...]:
        """Return the entry points of one group, in file order."""
        return tuple(item for item in self.declarations if item.group == group)


@dataclass(frozen=True)
class NotRead:
    """A metadata entry not read as a distribution, the groups its bytes declare, its identity.

    ``names`` are the normalized names Python finds the entry by (step 3), ``version`` the one
    its name states.
    """

    path: str
    declarations: tuple[Declaration, ...]
    names: tuple[str, ...] = ()
    version: str = ""


@dataclass(frozen=True)
class Scan:
    """What the reader found: read distributions, other metadata entries, unknown sources."""

    distributions: tuple[Distribution, ...] = ()
    not_read: tuple[NotRead, ...] = ()
    unknown: tuple[str, ...] = ()


def scan(path_entries: object, meta_path: object) -> Scan:
    """Read every metadata source of ``sys.path`` and classify ``sys.meta_path``, as data.

    Parameters
    ----------
    path_entries
        ``sys.path`` as read once (not exactly a ``list``: an unknown source).
    meta_path
        ``sys.meta_path`` as read once.

    Returns
    -------
    Scan
        Never raises for what it finds: whatever it cannot read is an unknown source.
    """
    unknown = unknown_finders(meta_path, sys.modules, os.path.isfile)
    if type(path_entries) is not list:
        unknown.append("sys.path is not a list: its roots cannot be accounted for")
        return Scan(unknown=tuple(unknown))
    found, not_read, done = [], [], {}
    for index, entry in enumerate(list.copy(path_entries)):  # one snapshot of the list
        if type(entry) is str:
            text = entry
        elif any(type(entry) is cls for cls in _PATH_CLASSES):  # identity: no foreign __eq__
            text = str(entry)
        else:
            kind = _QUALNAME.__get__(type(entry))
            kind = kind if type(kind) is str else "<class name not text>"  # fc B3
            unknown.append(f"unsupported sys.path entry {index} ({kind})")
            continue
        try:
            _root(Path(text or "."), text, done, found, not_read, unknown)
        except _ROOT_ERRORS as exc:
            unknown.append(f"unreadable root {text}: {getattr(exc, 'strerror', None) or exc}")
    return Scan(tuple(found), tuple(not_read), tuple(unknown))


def _root(
    path: Path,
    written: str,
    done: dict,
    found: list[Distribution],
    not_read: list[NotRead],
    unknown: list[str],
) -> None:
    """Read one root: a folder or a zip archive; a missing path contributes nothing.

    A root met again (the same real path, or the same file by a nonzero device and inode) is
    read once, but every alias keeps its own search rule: Python indexes a root's ``EGG-INFO``
    when the path as written ends in ``.egg``, whatever it resolves to, so an ``.egg`` alias of
    a root already read adds that one child (ChatGPT fc B1).
    """
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return
    root = Path(os.path.realpath(path))
    # Python's search names the root by os.path.basename of the entry as written ("x.egg/" is
    # "", not an egg): the same rule here (fc B1).
    base = os.path.basename(written).lower()
    egg = base.endswith(".egg")
    rules = {"plain", "egg"} if egg else {"plain"}
    keys = [root] + ([(info.st_dev, info.st_ino)] if info.st_ino else [])
    seen = set().union(*(done.get(key, set()) for key in keys))
    new = rules - seen
    if not new:
        return
    for key in keys:
        done[key] = seen | rules
    if stat.S_ISDIR(info.st_mode):
        for name in sorted(os.listdir(root)):
            if _is_entry(name, new):
                _entry(root, name, base, found, not_read, unknown)
    elif stat.S_ISREG(info.st_mode):
        with open(root, "rb") as stream:
            if zipfile.is_zipfile(stream):
                _zip_root(root, stream, new, base, not_read, unknown)
    else:
        unknown.append(f"unsupported root {path}: neither a folder nor a regular file")


def _is_entry(name: str, rules: set[str]) -> bool:
    """Return whether a root's child is metadata Python's search indexes under these rules."""
    if "plain" in rules and name.lower().endswith(_ENTRIES):
        return True
    return "egg" in rules and name.lower() == "egg-info"


def _entry(
    root: Path,
    name: str,
    base: str,
    found: list[Distribution],
    not_read: list[NotRead],
    unknown: list[str],
) -> None:
    """Classify one metadata child of a folder root: read, not read, or unknown.

    ``base`` is the root's name as written, in lower case (an ``EGG-INFO``'s identity).
    """
    child = root / name
    try:
        readable = _readable_dist_info(child)
    except OSError as exc:
        unknown.append(f"unreadable metadata {child}: {_why(exc)}")
        return
    if readable:
        try:
            found.append(_distribution(root, name))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            unknown.append(f"unreadable metadata {child}: {_why(exc)}")
        return
    try:
        data = read_followed(child / "entry_points.txt", METADATA_BYTES)
    except (FileNotFoundError, NotADirectoryError):
        data = b""  # an *.egg-info file, or no entry points: it declares nothing
    except OSError as exc:
        unknown.append(f"unreadable metadata {child}: {_why(exc)}")
        return
    folder = os.path.isdir(child)  # followed: a linked folder is read as its target

    def part(member: str) -> bytes | None:
        if folder != bool(member):  # a folder's METADATA or PKG-INFO; a file is itself
            return None
        try:
            return read_followed(child / member if member else child, METADATA_BYTES, True)
        except (FileNotFoundError, NotADirectoryError):
            return None

    names, version = _identity(name, base, part, str(child), unknown)
    _not_read(NotRead(str(child), (), names, version), data, not_read, unknown)


def _not_read(entry: NotRead, data: bytes, not_read: list[NotRead], unknown: list[str]) -> None:
    """Record a metadata entry not read as a distribution, with what its bytes declare."""
    try:
        declarations = entry_points(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        unknown.append(f"unreadable metadata {entry.path}: {_why(exc)}")
        return
    not_read.append(replace(entry, declarations=declarations))


def _identity(
    child: str,
    base: str,
    part: Callable[[str], bytes | None],
    path: str,
    unknown: list[str],
    *,
    stated: bool = False,
) -> tuple[tuple[str, ...], str]:
    """Return the normalized names Python finds a metadata entry by, and its stated version.

    CPython's ``importlib.metadata`` (3.11 to 3.13): its search indexes ``*.dist-info`` and
    ``*.egg-info`` (any case) under the lower-case folder name's part before ``-``, and an
    ``.egg`` root's ``EGG-INFO`` under the root's; its global ``entry_points()`` keeps the first
    distribution of each name, the folder's when the entry ends exactly in ``.dist-info`` or
    ``.egg-info`` (and that part is not empty) and is not a zip folder (``stated``: its path
    ends in ``/``), else ``Name`` as ``METADATA``, ``PKG-INFO`` or an ``*.egg-info`` file
    states it (read by ``part``: a member's bytes, None when missing).

    A name that must be read and is missing, not valid or unreadable is an unknown source
    (``unknown``, naming ``path``); the names known are still returned (its declarations are
    still judged).
    """
    egg = child.lower() == "egg-info"  # an EGG-INFO: _is_entry let it in by the egg rule
    stem = (base if egg else child).rpartition(".")[0]
    index, _, version = stem.partition("-")
    names = [normalized_distribution(index)]
    if stated or not names[0] or os.path.splitext(child)[1] not in _ENTRIES:  # EGG-INFO too
        try:
            names.append(normalized_distribution(_metadata_name(part)))
        except (OSError, ValueError) as exc:
            unknown.append(f"unreadable metadata {path}: {_why(exc)}")
    return tuple(dict.fromkeys(name for name in names if name)), version


def _metadata_name(part: Callable[[str], bytes | None]) -> str:
    """Return the ``Name`` Python reads: ``METADATA``, else ``PKG-INFO``, else the file itself."""
    for member in ("METADATA", "PKG-INFO", ""):
        data = part(member)
        if data:  # Python takes the first that is not missing or empty
            name = metadata_headers(data).get("name", "")
            if not _NAME.fullmatch(name):
                raise ValueError("its distribution name is missing or not valid")
            return name
    raise ValueError("no METADATA or PKG-INFO states its distribution name")


def _readable_dist_info(child: Path) -> bool:
    """Return whether a child is a ``*.dist-info`` read as a distribution (step 2).

    A link or a regular file named ``*.dist-info`` is not read (its relevance is judged).

    Raises
    ------
    OSError
        When the folder or its files cannot be examined (``unreadable metadata``).
    """
    if not child.name.lower().endswith(".dist-info"):
        return False
    if not stat.S_ISDIR(os.lstat(child).st_mode):
        return False  # a link (lstat) or a file
    kinds = []
    for part in ("METADATA", "entry_points.txt"):
        try:
            kinds.append(os.lstat(child / part).st_mode)
        except FileNotFoundError:
            kinds.append(None)
    metadata, points = kinds
    regular = metadata is not None and stat.S_ISREG(metadata)
    return regular and (points is None or stat.S_ISREG(points))


def _distribution(root: Path, name: str) -> Distribution:
    """Read one ``*.dist-info``: ``METADATA``'s name and version, then its entry points."""
    header = read_below(root, f"{name}/METADATA", METADATA_BYTES, prefix=True)
    try:
        headers = metadata_headers(header)
    except MalformedMetadata as exc:  # no identity is read from it (ChatGPT ji B3)
        headers = {}
        malformed = f": {exc}"
    else:
        malformed = ""
    try:
        points = read_below(root, f"{name}/entry_points.txt", METADATA_BYTES)
    except FileNotFoundError:
        points = b""
    declarations = entry_points(points.decode("utf-8"))
    stem = name[: -len(".dist-info")]
    folder_name, _, folder_version = stem.partition("-")
    raw_name, version = headers.get("name", ""), headers.get("version", "")
    meta_name = normalized_distribution(raw_name)
    problem = None
    if not _NAME.fullmatch(raw_name) or not version or not _NAME.fullmatch(folder_name):
        # No identity is invented for missing or malformed metadata (ChatGPT fc B2).
        problem = f"malformed distribution metadata {root / name}{malformed}"
    elif meta_name != normalized_distribution(folder_name) or version != folder_version:
        problem = f"ambiguous distribution {root / name}"
    distribution = meta_name or normalized_distribution(folder_name)
    return Distribution(root, name, distribution, version, declarations, problem, folder_name)


def metadata_headers(data: bytes) -> dict[str, str]:
    """Return the first ``name`` and ``version`` of a ``METADATA`` header block (keys lower case).

    Only the header block is decoded (it ends at the first empty line), so a long description
    cut at the bound is never decoded. Header names are matched without regard to case and the
    first occurrence is kept, as Python's email-style metadata parser does (ChatGPT fc B2).

    Raises
    ------
    ValueError
        When the header block does not end within the bytes read (longer than 1 MiB), is not
        UTF-8 (as :class:`ValueError`); or, as :class:`MalformedMetadata`, when a line is not
        ``Key: value`` with a field name Python's email parser reads as one (printable ASCII but
        ``:``; ChatGPT ji B3), a ``Name`` or ``Version`` header is folded over more lines, or its
        value ends in white space Python would keep (syntax this reader does not follow: never
        a guessed or rewritten identity).
    """
    lines = data.splitlines(keepends=True)
    block = []
    for line in lines:
        if not line.rstrip(b"\r\n"):
            break  # the header block ends at the first empty line; white space continues a header
        block.append(line)
    else:
        if len(data) >= METADATA_BYTES:
            raise ValueError("the METADATA header block is longer than 1 MiB")
    headers: dict[str, str] = {}
    last = None
    # Lines end at \r, \n or \r\n only, as the email parser splits them: str.splitlines would
    # also split at \x0c, \x1c, \x85 or \u2028 inside a value.
    for line in _LINE_END.split(b"".join(block).decode("utf-8").rstrip("\r\n")):
        if line[:1] in (" ", "\t"):  # a folded continuation of the header before
            if last in ("name", "version"):
                raise MalformedMetadata(f"the METADATA header {last!r} is folded over lines")
            continue
        key, colon, value = line.partition(":")
        if not colon or not _FIELD.fullmatch(key):
            raise MalformedMetadata(f"a METADATA header line is not 'Key: value': {line[:80]!r}")
        last = key.lower()
        if last in ("name", "version") and last not in headers:
            value = value.lstrip(" \t")  # what Python's parser drops; it keeps the rest
            if value != value.strip():
                raise MalformedMetadata(f"the METADATA header {last!r} ends in white space")
            headers[last] = value
    return headers


def entry_points(text: str) -> tuple[Declaration, ...]:
    """Parse an ``entry_points.txt`` exactly as Python's ``importlib.metadata`` does.

    CPython 3.11 ``Sectioned``: every line is stripped; empty lines and lines starting with
    ``#`` are skipped (``;`` is not a comment); a line starting with ``[`` and ending with
    ``]`` names a section, ``value.strip("[]")`` (so ``[[group]]`` is ``group``); lines before
    the first section are ignored; any other line is ``name = value``, split at the first
    ``=``, both sides stripped. Every declaration is kept, duplicates included.

    Raises
    ------
    ValueError
        For a line in a section without ``=`` (Python's parser fails on it too).
    """
    group, out = None, []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            group = line.strip("[]")
            continue
        if group is None:
            continue
        name, equals, value = line.partition("=")
        if not equals:
            raise ValueError(f"line {number} is not an entry point: {line!r}")
        out.append(Declaration(group, name.strip(), value.strip(), number))
    return tuple(out)


def _zip_root(
    root: Path,
    stream: object,
    rules: set[str],
    base: str,
    not_read: list[NotRead],
    unknown: list[str],
) -> None:
    """Read a zip root's metadata entries: none is read as a distribution (relevance, identity)."""
    with zipfile.ZipFile(stream) as archive:
        members = {info.filename: info for info in archive.infolist()}
        children = sorted({name.split("/", 1)[0] for name in members})
        for child in children:
            if not _is_entry(child, rules):
                continue
            info = members.get(f"{child}/entry_points.txt")
            if info is None:
                data = b""
            else:
                with archive.open(info) as member:
                    data = member.read(METADATA_BYTES + 1)
                if len(data) > METADATA_BYTES:
                    unknown.append(f"unreadable metadata {root}/{child}: too large")
                    continue
            part = _member_reader(archive, members, child)
            # A zip folder's path ends in "/": Python's global entry_points() names it by its
            # Name, not by the folder name.
            folder = any(name.startswith(f"{child}/") for name in members)
            path = f"{root}/{child}"
            names, version = _identity(child, base, part, path, unknown, stated=folder)
            _not_read(NotRead(f"{root}/{child}", (), names, version), data, not_read, unknown)


def _member_reader(
    archive: zipfile.ZipFile, members: dict, child: str
) -> Callable[[str], bytes | None]:
    """Return the reader of one zip entry's members (``""``: the entry itself, as a file)."""

    def part(member: str) -> bytes | None:
        info = members.get(f"{child}/{member}" if member else child)
        if info is None:
            return None
        with archive.open(info) as stream:
            return stream.read(METADATA_BYTES)

    return part


def _why(exc: BaseException) -> str:
    """Return an error in words: its message (an :class:`UnsafeFile`) or its ``strerror``."""
    if isinstance(exc, UnsafeFile) or not isinstance(exc, OSError):
        return str(exc)
    return exc.strerror or str(exc)


__all__ = [
    "METADATA_BYTES",
    "Declaration",
    "Distribution",
    "MalformedMetadata",
    "NotRead",
    "Scan",
    "entry_points",
    "metadata_headers",
    "scan",
]
