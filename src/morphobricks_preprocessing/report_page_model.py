"""What the HTML report is built from (``docs/developer/design/html-report.md`` sections 4, 5, 7).

One :class:`PageInputs` holds everything a page shows, all of one recorded generation: the
manifest and its SHA-256, the published description, the run's discovery report when it names
that manifest, the intensity and channel identity reports (the run's own, or recomputed from the
verified table with the recorded settings, :class:`Findings`), the image QC rows, the masks'
states (:class:`MaskPage`) and the pictures (:class:`Picture`). :mod:`.report_page_source`
builds it, during a run from memory and for the mask step from the verified files;
:mod:`.report_page` renders it. Pure: nothing here reads or writes.

:func:`scrub` replaces the recorded folders in any message by their names, so no absolute path
reaches the page (design section 2).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import PurePath, PurePosixPath, PureWindowsPath

from morphobricks_normalization.summaries import ImageSummary

from ._report_text import texts
from .camera_limit import CameraLimit, Highest
from .channel_identity_model import ChannelIdentityReport
from .description import Description
from .description_rules import SINGLE
from .image_qc_table import QcRow
from .intensity import IntensityReport
from .manifest import RunManifest
from .mask_follow import Follows
from .mask_scan import MaskReport
from .notebook_values import natural_key
from .plane_copies import ChannelCopies
from .report_limits import ReportLimits
from .zero_cut import ZeroCut

say = texts("common")

RUN = "run"
"""Findings computed by the run that wrote the page's generation."""
RECOMPUTED = "recomputed"
"""Findings recomputed from the verified histogram table with the recorded settings."""
UNAVAILABLE = "unavailable"

CHECKED = "checked"
NOT_CHECKED = say("not_yet_checked")
NO_LONGER = say("no_longer")
REFUSED = "refused"


@dataclass(frozen=True)
class Findings:
    """The intensity and channel identity reports, and where they come from.

    ``source`` is :data:`RUN`, :data:`RECOMPUTED` or :data:`UNAVAILABLE` (then both reports
    are None and ``reason`` says why).
    """

    source: str
    intensity: IntensityReport | None = None
    identity: ChannelIdentityReport | None = None
    reason: str = ""
    smaller: tuple[str, ...] = ()
    """Images left out of ``intensity``: a difference too small to list."""


@dataclass(frozen=True)
class MaskFileState:
    """One recorded mask file's validation state on the page.

    ``changed`` tells the two cases of :data:`NO_LONGER` apart: the file is not the one the run
    recorded (True), or it is and only the check on record is of an earlier one (False).
    """

    mask_id: str
    path: str
    image: str
    state: str
    message: str = ""
    changed: bool = False


@dataclass(frozen=True)
class MaskPage:
    """The masks the generation records and what their validation records say.

    Attributes
    ----------
    declared
        ``(mask ID, source type, representation)`` of each mask the description declares.
    files
        Each recorded file's state (:data:`CHECKED`, :data:`NOT_CHECKED`, :data:`NO_LONGER`,
        :data:`REFUSED`), sorted.
    record_sha256
        SHA-256 of the ``mask_representation.json`` the states were read from; None without.
    written_by_mask_step
        True on a page the mask step wrote: its refusals are known.
    relationships
        The mask step's relationships, only when its inventory is the generation's.
    relationships_note
        Why no relationships are shown, when none are.
    relationships_sha256
        SHA-256 of the ``mask_relationships.json`` the relationships shown were written to.
    cores
        The record of each file of numbered tissue cores, by mask ID and path
        (:func:`.tissue_cores.recorded_cores`); a mask made otherwise is not in it.
    """

    declared: tuple[tuple[str, str, str], ...] = ()
    files: tuple[MaskFileState, ...] = ()
    record_sha256: str | None = None
    written_by_mask_step: bool = False
    relationships: MaskReport | None = None
    relationships_note: str = ""
    relationships_sha256: str | None = None
    cores: Mapping[str, Mapping[str, Mapping]] = field(default_factory=dict)


LEFT_OUT = say("left_out")
"""Why a picture is not shown when the others took the room for pictures."""


@dataclass(frozen=True)
class DrawnMask:
    """One mask drawn on a picture: a region is tinted outside it, else objects are outlined.

    ``colour`` is the place of the mask's colour in :data:`.report_page_mask_shots.OUTLINES`, the
    first of its picture or the second.
    """

    mask_id: str
    path: str
    region: bool
    colour: int = 0


LARGE = 1080
"""Pixels on the long side of a picture of a whole image at most: what an enlarged one shows."""


@dataclass(frozen=True)
class Shot:
    """One picture the page wants (:mod:`.report_page_shots` plans them, purely).

    ``channels`` is one channel ID, the three of a colour image, or two or three merged. The
    pictures of one ``group`` share their grey range: that of the ones that ``lead``, or of all.
    ``centre`` shows the middle of the plane instead of all of it. ``t`` is the time point
    shown, counted from 0 (0 in an image without any).
    ``side`` is the picture's long side at most, ``within`` (0: no limit) the source
    pixels read on each side of the middle of the plane at most. ``numbered`` writes the
    numbers of its first mask's objects on it (tissue cores). ``cut`` colours what is at this
    value or above, or, when it is 0, at 0 or below (pixels cut off). The pictures of one ``unit``
    (its ``group`` when empty) stay on the page or leave it together. ``maximum`` shows a Z-stack by
    its maximum projection, not one slice.
    """

    key: str
    path: str
    channels: tuple[str, ...]
    group: str = ""
    masks: tuple[DrawnMask, ...] = ()
    centre: bool = False
    side: int = 512
    within: int = 0
    t: int = 0
    numbered: bool = False
    cut: float | None = None
    lead: bool = False
    unit: str = ""
    maximum: bool = False

    @property
    def merged(self) -> bool:
        """Whether several channels are drawn together, other than those of a colour image."""
        return len(self.channels) > 1 and self.channels != ("R", "G", "B")


@dataclass(frozen=True)
class Picture:
    """What :mod:`.report_page_pictures` made of a :class:`Shot`: a PNG, or why there is none.

    ``note`` is what to know about the pixels (flat, not finite, dim, shown smaller);
    ``across`` the micrometres its width shows (None: not known), for the scale bar;
    ``low`` and ``high`` the values drawn black and white (None for a colour picture, whose
    channels have their own); ``numbers`` is ``(number, x, y)`` of each number written on it, its
    place as shares of the width and height.
    """

    shot: Shot
    png: bytes | None = None
    low: float | None = None
    high: float | None = None
    plane: str = ""
    reason: str = ""
    note: str = ""
    across: float | None = None
    numbers: tuple[tuple[int, float, float], ...] = ()


@dataclass(frozen=True)
class StackPicture:
    """One orientation picture of a Z-stack, by its key in :attr:`PageInputs.pictures`.

    ``title`` is what it shows, ``label`` the run's own caption (source coordinates and use),
    ``masks`` those outlined on it, ``limits`` the values drawn black and white (None: not known).
    """

    key: str
    path: str
    channel: str
    title: str
    label: str
    masks: tuple[DrawnMask, ...] = ()
    limits: tuple[float, float] | None = None


@dataclass(frozen=True)
class StackPictures:
    """The Z-stacks' pictures in page order, and why an image or the whole page has none.

    ``parts`` is, by image, how many of an OME-Zarr image's parts (chunks) are stored; ``copies``,
    by image, its neighbouring slices that are alike (:mod:`.plane_copies`), with the channel's
    name for its index; None when that is not known.
    """

    pictures: tuple[StackPicture, ...] = ()
    left_out: Mapping[str, str] = field(default_factory=dict)
    parts: Mapping[str, str] = field(default_factory=dict)
    note: str = ""
    copies: Mapping[str, Mapping[str, ChannelCopies]] | None = None


@dataclass(frozen=True)
class About:
    """What a finding is, as data (:mod:`.report_findings`); folders and paths as recorded.

    ``code`` is its stable short code and ``images`` the images it names. ``conditions`` are
    the condition folders it concerns; None: those of ``images`` and of ``paths``, other files or
    images it is about without naming them as such; the whole run when there is none of these.
    ``pairs`` are for :mod:`.report_page_causes`, where one name is not enough: an image and its
    mask, its time point or its repeat, or a mask and a condition. ``within`` are the images of the
    groups it is about, such as one repeat, where it names none: only their number is said.
    """

    code: str
    images: tuple[str, ...] = ()
    channels: tuple[str, ...] = ()
    masks: tuple[str, ...] = ()
    conditions: tuple[str, ...] | None = None
    paths: tuple[str, ...] = ()
    pairs: tuple[tuple[str, str | int], ...] = ()
    within: tuple[str, ...] = ()


@dataclass(frozen=True)
class Action:
    """One finding: ``found`` says what was found, ``steps`` what to do, in order (plain text).

    ``figure`` is markup for the page itself, ``body`` markup for its details (plots, lists,
    tables). ``about`` says as data what the finding is: its code gives the section it is shown in
    and whether it is a warning or a note (:data:`.report_page_sections.SECTIONS`); an ``error`` is
    never a note. ``compare`` is False for what cannot look like a difference between conditions.
    ``causes`` are the findings it may come from (:mod:`.report_page_causes`): the number of each
    in the page's list, from 1, and the images or masks that both name.
    """

    title: str
    found: str
    steps: tuple[str, ...]
    about: About
    body: str = ""
    figure: str = ""
    compare: bool = True
    error: bool = False
    causes: tuple[tuple[int, tuple[str, ...]], ...] = ()


@dataclass(frozen=True)
class Coverage:
    """How much a question was looked at: ``done`` of ``total`` ``unit``s, and ``why`` not all.

    With a ``total`` of 0 the run holds nothing the question is about. ``partly``: of several
    checks, one could look at more than ``done``, which is what all of them looked at. ``off``: no
    image of this kind is ever checked for it, so the page has one line on it and no section.

    ``parts`` are the checks of the section that were made, by their key in ``sections.toml``: only
    these are named; None is all of them. ``unmade`` says what could not be looked for at all, or
    not everywhere: then there is no tick. ``where`` ends what is said of a check made in part.
    ``on`` says what was looked at in place of the images themselves.
    """

    done: int
    total: int
    why: tuple[str, ...] = ()
    unit: str = "image"
    partly: bool = False
    off: bool = False
    parts: tuple[str, ...] | None = None
    unmade: tuple[str, ...] = ()
    where: str = ""
    on: str = ""


@dataclass(frozen=True)
class Part:
    """What one section shows besides its findings: ``answer`` in words, the rest as markup.

    ``lead`` are facts that stand before what the checks found, such as what is compared with what.
    ``answer`` has one fact in each text; an empty one is left out.
    ``figure`` is on the page with its ``legend``, ``details`` are folded. ``clear`` replaces the
    sentence that nothing was found, where that alone would mislead.
    """

    answer: tuple[str, ...] = ()
    figure: str = ""
    legend: str = ""
    details: str = ""
    clear: str = ""
    lead: tuple[str, ...] = ()


@dataclass(frozen=True)
class Curve:
    """One biological repeat's cumulative intensity distribution in one channel, thinned."""

    condition: str
    repeat: str
    x: tuple[float, ...]
    y: tuple[float, ...]


@dataclass(frozen=True)
class RepeatGroups:
    """Each biological repeat's pixels pooled, per channel (review of PR #656, section 3).

    ``summaries`` are :class:`.report.GroupSummary` at the biological-repeat level; ``curves``
    the thinned cumulative distribution of each repeat, by channel ID. ``note`` says why
    either is empty. ``times`` is, by path, the image summary of each time point of the
    films (:mod:`.report_page_films`), in their order. ``limits`` are the images cut off at a
    camera's highest value (:mod:`.camera_limit`), ``highest`` each channel's highest value,
    ``zeros`` those with many pixels at 0 (:mod:`.zero_cut`).
    """

    summaries: tuple = ()
    curves: Mapping[str, tuple[Curve, ...]] = field(default_factory=dict)
    note: str = say("no_pooled_values")
    times: Mapping[str, tuple[ImageSummary, ...]] = field(default_factory=dict)
    limits: tuple[CameraLimit, ...] = ()
    zeros: tuple[ZeroCut, ...] = ()
    highest: tuple[Highest, ...] = ()


ALL_IMAGES, NO_REPEATS = say("all_images")
"""Said in place of a condition and a biological repeat that nobody described."""
_UNNAMED = (
    say("single", single=SINGLE),
    say("single_repeat", single=SINGLE),
)
"""How the recorded messages name them, and what the page says instead."""


@dataclass(frozen=True)
class PageInputs:
    """Everything one page shows, of one generation.

    Attributes
    ----------
    manifest, manifest_sha256
        The generation's manifest and the SHA-256 of its bytes.
    description
        The published description the manifest records; None when the run records none.
    run_report
        ``discovery_report.json`` as data, only when it is the run's (status ``written`` and
        the manifest's SHA-256); None otherwise, with ``run_report_note``.
    findings
        The intensity and channel identity reports.
    qc_rows
        The rows of ``image_qc.csv``; None with ``qc_note`` when not available.
    masks
        The masks' states.
    pictures
        The pictures the page shows, by :attr:`Shot.key`.
    written_by
        ``"the run"`` or ``"the mask step"``.
    roots
        The absolute folders to replace by their names in any message (:func:`scrub`).
    records_used
        ``(file, SHA-256 or note)`` of every record the page was built from.
    groups
        Each biological repeat's pixels pooled per channel, from the histogram rows.
    stacks
        The Z-stacks' orientation pictures (:mod:`.report_page_volume_pictures`).
    follows
        How each mask stands out in each channel of its images (:mod:`.mask_follow`).
    limits
        From which size the page names something: the run's recorded limits.
    """

    manifest: RunManifest
    manifest_sha256: str
    description: Description | None
    run_report: Mapping | None
    findings: Findings
    qc_rows: tuple[QcRow, ...] | None = None
    masks: MaskPage = field(default_factory=MaskPage)
    pictures: Mapping[str, Picture] = field(default_factory=dict)
    written_by: str = say("run")
    run_report_note: str = ""
    qc_note: str = ""
    roots: tuple[str, ...] = ()
    records_used: tuple[tuple[str, str], ...] = ()
    groups: RepeatGroups = field(default_factory=RepeatGroups)
    stacks: StackPictures = field(default_factory=StackPictures)
    follows: Follows = field(default_factory=Follows)
    limits: ReportLimits = field(default_factory=ReportLimits)

    @cached_property
    def kept(self) -> dict[str, object]:
        """What is worked out once for a page and asked for by several sections, by name."""
        return {}

    @cached_property
    def repeat_names(self) -> dict[tuple[str, str], str]:
        """The declared ID of each (condition, repeat) folder; empty without a description.

        Kept because a page of a plate asks for hundreds of thousands of names (#849); the
        description of one page never changes.
        """
        return {} if self.description is None else repeat_ids(self.description)

    @cached_property
    def _labels_under(self) -> dict[str, set[tuple[str, str]]]:
        found: dict[str, set[tuple[str, str]]] = defaultdict(set)
        for file in self.manifest.files:
            parts = file.relative_path.split("/")
            for end in range(1, len(parts) + 1):
                found["/".join(parts[:end])].add(file.labels[:2])
        return dict(found)

    def labels_under(self, path: str) -> set[tuple[str, str]]:
        """Return the (condition, repeat) of the images at, in or beside ``path``; empty for none.

        From the labels of the manifest, never from the path's own parts: what a folder is
        depends on the order of the folders (:mod:`.folder_order`).
        """
        while path and path not in self._labels_under:
            path = path.rpartition("/")[0]
        return self._labels_under.get(path, set())

    @cached_property
    def condition_ids(self) -> dict[str, str]:
        """The described name of each condition folder, where no other condition has the same."""
        if self.description is None:
            return {}
        described = self.description.conditions.items()
        names = {c.source_folder: c.display_name or key for key, c in described}
        folders = names.keys() | {f.labels[0] for f in self.manifest.files}
        taken = Counter([*names.values(), *(f for f in folders if f not in names)])
        return {
            folder: name
            for folder, name in names.items()
            if taken[name] == 1 and (name == folder or name not in folders)
        }

    def condition(self, folder: str) -> str:
        """Return how a condition is shown: its described name, folder or :data:`ALL_IMAGES`."""
        shown = self.condition_ids.get(folder, folder)
        return ALL_IMAGES if shown == SINGLE else shown

    def repeat(self, condition: str, folder: str) -> str:
        """Return how a biological-repeat folder is shown: its declared ID, else the folder.

        :data:`NO_REPEATS` where nobody described one.
        """
        shown = self.repeat_names.get((condition, folder), folder)
        return NO_REPEATS if shown == SINGLE else shown

    def place(self, labels: tuple[str, str, str]) -> tuple[str, str, str]:
        """Return how a condition, biological and technical repeat are shown in a table."""
        condition, repeat, technical = labels
        last = NO_REPEATS if technical == SINGLE else technical
        return self.condition(condition), self.repeat(condition, repeat), last

    def repeat_order(self, condition: str, folder: str) -> tuple:
        """Return a repeat's sort key: condition, declared ID in natural order, then folder."""
        return (condition, natural_key(self.repeat(condition, folder)), folder)


def repeat_ids(description: Description) -> dict[tuple[str, str], str]:
    """Return the replicate ID ``description`` declares for each (condition, repeat) folder."""
    return {
        (description.conditions[condition].source_folder, member.source_repeat): repeat_id
        for repeat_id, repeat in description.repeats.items()
        for condition, member in repeat.members.items()
    }


def scrub(text: str, roots: Sequence[str]) -> str:
    """Return ``text`` with each folder of ``roots`` (absolute) written as its name.

    The longest folder first, so a folder inside another keeps its own name; both separators
    are matched, so a Windows path is scrubbed too. Any other absolute path left (a library's
    message naming a file outside these folders, a home folder) is then written ``<path>``:
    the known roots keep their names, an unknown location is never shown. A condition or repeat
    that nobody described is not called ``single`` either.
    """
    for recorded, shown in _UNNAMED:
        text = text.replace(recorded, shown)
    # A relative root would match ordinary words: callers give resolved, absolute folders.
    found = {root for root in roots if root and _absolute(root)}
    for root in sorted(found, key=len, reverse=True):
        name = PurePath(root).name or "folder"
        variants = {root, root.replace("\\", "/"), root.replace("/", "\\")}
        for variant in sorted(variants, key=len, reverse=True):
            pattern = r"(?<![\w.-])" + re.escape(variant) + r"(?![\w.-])"
            text = re.sub(pattern, f"<{name}>", text)
    return _OTHER_PATH.sub("<path>", text)


_START = r"(?:/(?=[^\s/][^/\n<>]*/)|[A-Za-z]:[\\/]|\\\\(?=[^\s\\]))"
"""How an absolute path begins: POSIX (of at least two parts), a Windows drive or UNC."""
_KNOWN = "tiff?|zarr|parquet|jsonl?|toml|csv|txt|html|log|png|jpe?g|npy|py|ipynb|partial"
_SAYS = (
    "is|are|was|were|has|have|holds?|cannot|can|could|does|do|did|may|must|differs?|exists?|already"
    "|after|before|while|changed|contains?|contradicts|declares|gives|lists?|names|needs|reaches"
    r"|records?|recorded|remains|line \d+|for loading|given as|as the|by hand|yourself"
)
"""The words that messages of this package put after a path."""
_STOP = (
    rf"(?![:;.,]\s| (?:->|--|\()| (?:{_SAYS})\b| (?:(?:and|from|in|or|to) )?{_START}"
    rf"|\.(?:{_KNOWN})(?:[\s,;:)]|$))"
)
"""What a path written without quotes never goes past, so that the message after it stays."""
_FOLDERS = rf"(?:(?:{_STOP}[^\\/\n<>\"`])*[\\/]+)*"
_NAME = (
    rf"(?:(?:{_STOP}[^\\/\n<>\"`])*\.(?:{_KNOWN})\b"  # up to the extension
    rf"|(?:{_STOP}(?![.,]?(?:\s|$))[^\\/\n<>\"'`,;:)]|{_STOP} (?=\S))*)"  # no extension: the clause
)
_OTHER_PATH = re.compile(
    rf"(?<=')(?={_START})[^'\n]+(?=')|(?<=\")(?={_START})[^\"\n]+(?=\")"
    rf"|(?<=`)(?={_START})[^`\n]+(?=`)|(?<![\w.<>:/\\-]){_START}{_FOLDERS}{_NAME}"
    rf"|file:/+{_FOLDERS}{_NAME}"
)
"""An absolute path, whole: folder and file names may hold spaces.

In quotes it ends at the quote. Without quotes, where a name with spaces ends cannot be told, so
it ends at the first known file extension, at the punctuation that closes the clause, at an arrow
or at a word that messages put after a path (:data:`_STOP`). The price: of a folder name that holds
one of these (``Dr. Ada``), the part after it is shown. The path is always hidden at least up to its
first space.
"""


def _absolute(root: str) -> bool:
    """Return True for an absolute path, POSIX or Windows."""
    return PurePosixPath(root).is_absolute() or PureWindowsPath(root).is_absolute()


__all__ = [
    "CHECKED",
    "NOT_CHECKED",
    "NO_LONGER",
    "RECOMPUTED",
    "REFUSED",
    "RUN",
    "UNAVAILABLE",
    "About",
    "Action",
    "Coverage",
    "Curve",
    "DrawnMask",
    "Findings",
    "MaskFileState",
    "MaskPage",
    "PageInputs",
    "Part",
    "Picture",
    "RepeatGroups",
    "Shot",
    "StackPicture",
    "StackPictures",
    "scrub",
]
