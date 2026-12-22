"""Which files an image's planes are stored in, and the images that would be counted twice (#733).

Some programs store one image over several TIFF files: an OME-TIFF set, whose files name each
other, or a Micro-Manager image over 4 GB. ``tifffile`` opens the whole image from each of these
files. Listed file by file, one image would count as several, and the number of images is what
the statistics rest on. A renamed OME-TIFF file can also open as the image of another file.

Both are found from the headers (:func:`other_files`) and refused (:func:`shared_image_issues`).
"""

from __future__ import annotations

import os
import re
import unicodedata
from collections.abc import Iterable
from typing import TYPE_CHECKING
from xml.etree import ElementTree

import tifffile

from .axis_names import POSITION_AXES
from .validation import ValidationIssue, agree, error, plural

if TYPE_CHECKING:
    from .metadata import TiffMetadata


_NAMED = 5
"""How many files or images a message names."""
_MICROMANAGER_TAG = 51123
_FILE_NAME = re.compile(r"""\bFileName\s*=\s*(?:"([^"]*)"|'([^']*)')""")


def other_files(
    tif: tifffile.TiffFile, series: tifffile.TiffPageSeries, relative_path: str
) -> tuple[str, ...]:
    """Return the files an image's planes are stored in, when not only in the file opened.

    Parameters
    ----------
    tif
        The file opened.
    series
        Its image.
    relative_path
        The file's path relative to the experiment; the other files are named the same way.

    Returns
    -------
    tuple of str
        The sorted relative paths, the file's own among them when it stores some planes; empty
        for an ordinary file, whose pages are then not gone through.
    """
    if not series.is_multifile and series.keyframe.parent is tif:
        return ()
    here = os.path.dirname(os.path.abspath(tif.filehandle.path))
    folder = os.path.dirname(relative_path)
    found = set()
    for path in {page.parent.filehandle.path for page in series.pages if page is not None}:
        if os.path.abspath(path) == os.path.abspath(tif.filehandle.path):
            found.add(relative_path)
        else:
            joined = os.path.join(folder, os.path.relpath(path, here))
            found.add(os.path.normpath(joined).replace(os.sep, "/"))
    return tuple(sorted(found))


def read_with_others(tif: tifffile.TiffFile) -> bool:
    """Return whether other files can change how this one opens, also files not there now.

    So for an OME-TIFF header that names a file other than this one, for example because this one
    was renamed, and for a Micro-Manager file (OME-TIFF or NDTiff), whose other files ``tifffile``
    looks for in the folder.
    """
    if _MICROMANAGER_TAG in tif.pages.first.tags:
        return True
    if not tif.is_ome:
        return False
    named = _FILE_NAME.finditer(tif.ome_metadata or "")
    return any((found[1] or found[2]) != tif.filename for found in named)


def missing_files(tif: tifffile.TiffFile, series: tifffile.TiffPageSeries) -> tuple[str, ...]:
    """Return the files that an OME-TIFF header names for the image opened and that are not there.

    Empty when every plane of the image is found: another image (a position) of the same
    acquisition may be missing. The file itself is never named, also when it was renamed: the
    header knows it by its UUID. The header is gone through only when it names other files.
    """
    if not tif.is_ome or not read_with_others(tif) or all(page is not None for page in series):
        return ()
    folder = os.path.dirname(os.path.abspath(tif.filehandle.path))
    root = ElementTree.fromstring(tif.ome_metadata)  # tifffile read the image from this text
    own_id = root.get("UUID")
    for image in root.iterfind("{*}Image"):
        named = {(found.text, found.get("FileName", "")) for found in image.iterfind(".//{*}UUID")}
        own = {n for text, n in named if text == own_id or n.lower() == tif.filename.lower()}
        others = {name for _, name in named if name} - own
        missing = {n for n in others if not os.path.exists(os.path.join(folder, n))}
        if own or missing != others:  # the first image with a plane there: the one opened
            return tuple(sorted(missing))
    return ()


def shared_image_issues(files: Iterable[TiffMetadata]) -> list[ValidationIssue]:
    """Refuse images that would be counted several times, or be read from another file.

    A file that opens as several images or positions is left out: it is refused as such
    (``multiple_series``, ``unsupported_axis``).

    Parameters
    ----------
    files
        The readable headers of the images listed.

    Returns
    -------
    list of ValidationIssue
        ``image_of_another_file``: files that open as an image of which they store no plane.
        ``same_image_listed_twice``: files whose images have planes in common.
        ``linked_files_missing``: any other file whose image has planes in files not there.
    """
    files = [f for f in files if _one_position(f)]
    foreign = [f for f in files if f.stored_in and f.relative_path not in f.stored_in]
    groups = _sharing([f for f in files if f not in foreign])
    issues = []
    if foreign:
        issues.append(_foreign_issue(foreign))
    if groups:
        issues.append(_shared_issue(groups))
    named = {path for issue in issues for path in issue.paths}
    if lone := [f for f in files if f.missing_files and f.relative_path not in named]:
        issues.append(_missing_issue(lone))
    return issues


def _key(path: str) -> str:
    """Return a path as compared: the header may spell a name in another case or Unicode form."""
    return unicodedata.normalize("NFC", path).casefold()


def _sharing(files: list[TiffMetadata]) -> list[list[TiffMetadata]]:
    """Return the groups of two or more files whose images have a stored file in common."""
    if not any(f.stored_in for f in files):
        return []
    groups: dict[int, tuple[list[str], list[TiffMetadata]]] = {}
    group_of: dict[str, int] = {}  # the group of each stored file
    for number, f in enumerate(files):
        stored = list({_key(path) for path in f.stored_in or (f.relative_path,)})
        members = [f]
        for found in sorted({group_of[key] for key in stored if key in group_of}, reverse=True):
            keys, others = groups.pop(found)
            stored += keys
            members = others + members
        groups[number] = stored, members
        group_of.update(dict.fromkeys(stored, number))
    return [members for _, members in groups.values() if len(members) > 1]


def _one_position(f: TiffMetadata) -> bool:
    """Return whether a file opens as one image: no other series and no position axis."""
    if any(axis in POSITION_AXES and f.length(axis) > 1 for axis in f.axes):
        return False
    return f.series_count <= 1 + len(f.ignored_series)


def _some(texts: list[str]) -> str:
    """Return the first few texts; the issue lists every file."""
    more = len(texts) - _NAMED
    return "; ".join(texts[:_NAMED]) + (f"; and {more} more" if more > 0 else "")


def _foreign_issue(foreign: list[TiffMetadata]) -> ValidationIssue:
    """Say which files open as the image of another file."""
    said = _some([f"{f.relative_path} opens as {', '.join(f.stored_in)}" for f in foreign])
    return error(
        "image_of_another_file",
        f"{plural(len(foreign), 'file')} would be read with the pixels of another file: {said}. "
        "An OME-TIFF file names the files of its image in its header. A file that was renamed "
        "can then open as another one, for example as another position of the same acquisition.",
        [f.relative_path for f in foreign],
        "Give each file the name it had when it was saved and put all files of the acquisition "
        "in one folder outside the experiment. In Fiji, open one of them with File > Import > "
        'Bio-Formats and tick "Open all series". Save each position with File > Save As > '
        "OME-TIFF, and put these new files in the experiment folder instead.",
    )


def _shared_issue(groups: list[list[TiffMetadata]]) -> ValidationIssue:
    """Say which files are parts of one image."""
    listed = [f.relative_path for members in groups for f in members]
    said = _some([" + ".join(f.relative_path for f in members) for members in groups])
    return error(
        "same_image_listed_twice",
        f"{len(listed)} files are parts of {plural(len(groups), 'image')} stored over several "
        f"files: {said}. Each image would be counted several times, as if you had acquired more "
        "images than you did.",
        listed,
        "Save each image as one file. In Fiji, open one of its files with File > Import > "
        "Bio-Formats: the whole image opens. Save it with File > Save As > OME-TIFF (not Tiff, "
        "which cannot be read here above 4 GB) and leave the boxes for separate files unticked. "
        "Put the new file in the experiment folder instead of the parts.",
    )


def _missing_issue(lone: list[TiffMetadata]) -> ValidationIssue:
    """Say which files are parts of a linked set whose other files are not there."""
    said = _some([f"{f.relative_path} (not found: {_some(list(f.missing_files))})" for f in lone])
    return error(
        "linked_files_missing",
        f"{plural(len(lone), 'file')} {agree(lone, 'is', 'are')} part of a linked set: the header "
        f"says that other planes of the image are in files that are not beside it: {said}. The "
        "image is not complete without them.",
        [f.relative_path for f in lone],
        "Put all files of the image in one folder outside the experiment. In Fiji, open one of "
        "them with File > Import > Bio-Formats: the whole image opens. Save it with File > Save "
        "As > OME-TIFF, and put the new file in the experiment folder instead of the part.",
    )


__all__ = ["missing_files", "other_files", "read_with_others", "shared_image_issues"]
