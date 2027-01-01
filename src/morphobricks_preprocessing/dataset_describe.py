"""Describe a dataset and register (publish) its description: the public Python route.

Two operations on one :class:`.dataset_scan.DatasetScan`:

- :func:`describe_dataset` applies the user's answers and checks the result **without writing
  anything**: the proposed IDs, every question still open, the description that would be
  published, and every refusal publication would give.
- :func:`register_dataset` does the same, then publishes ``morphobricks.toml`` (and the derived
  ``experiment_design.csv``) through the one authorised writer, or writes nothing.

The answers take one of two forms, both the user's statements, never defaults:

- :class:`FastStatements`, the fast mode of a **new** description (Spec ADR 0006, FC1): one
  channel list for the experiment, in the order of the tagged unit (the first acquisition in
  folder order). It is exactly the command line's ``describe --channels ... --publish``: the
  command calls :func:`describe_fast`, the function behind both. Every image's header is
  checked against the list before anything is written (``R_FAST_LAYOUT_CONTRADICTION``).
- :class:`.draft_answers.DraftAnswers`, the strict (per-acquisition) answers the notebook
  saves: each unit's channel IDs by C position, its image type, the declared channels and
  masks, the repeat pairing, references and confirmations. They need the axis roles the user
  confirmed (``axes``), since each unit's channel count is read through them. The candidate is
  checked on its exact bytes by the notebook's own check (:func:`.description_candidate.
  check_candidate`), then published by :func:`.description_service.publish_answers`, the writer
  the notebook's *Check and save* also reaches (:mod:`.description_service`). This also
  changes a published description (reopening): start from
  :attr:`.dataset_scan.DatasetScan.published_answers`, and confirm each removed folder with a
  :class:`.description_removal.Removal`.

Nothing here confirms anything for the user, infers a channel, or reads the clock.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from ._damaged_images import DAMAGED_CODE as DAMAGED_CODE
from ._damaged_images import damaged_issues
from .added_folders import _with_published
from .axes import AxisMapping, AxisReview, prefill_experiment_mapping, reference_axes
from .axis_review import review_axes
from .channel_order import CHANNEL_NOT_IN_HEADER as CHANNEL_NOT_IN_HEADER
from .channel_order import CHANNEL_ORDER_DIFFERS as CHANNEL_ORDER_DIFFERS
from .channel_order import agreement, describe_warnings
from .consumer_describe import describe_gate, gated, rechecked
from .consumer_request import BundledManifests, ConsumerRequest, request_from
from .dataset_axes import AxisAnswer, axes_for_run
from .dataset_scan import DatasetScan, id_list, require_bool
from .describe_ids import apply_ids
from .description import Description
from .description_run_text import physical_issues
from .draft import Draft, DraftError
from .draft_answers import DraftAnswers, UnitKey, description_from_draft
from .fast_answers import fast_answers, tagged_unit
from .image_consistency import ARRANGED_DIFFERENTLY
from .metadata import MetadataReport, header_depth_slices, inspect_images
from .physical_check import check_physical
from .run._damaged_step import without_damaged_headers
from .run.check_step import missing_answered
from .run.description_file import Publication, publish_description
from .run.description_run import without_global_channel_checks
from .size_checks import Z_STACK_CODE
from .validation import ValidationIssue

ALREADY_PUBLISHED = "description_already_published"
"""The refusal code of fast-mode statements for a dataset whose description is published."""
CANNOT_DESCRIBE = "dataset_cannot_be_described"
"""The refusal code of a scan whose errors stop any description."""


class DescribeRefused(ValueError):
    """The request cannot be applied to this dataset; nothing was written.

    ``code`` is stable, ``message`` says why and ``action`` what to do instead.
    """

    def __init__(self, code: str, message: str, action: str) -> None:
        self.code, self.message, self.action = code, message, action
        super().__init__(f"{message} {action}")


FAST_IMAGE_TYPES = ("channels", "rgb", "")
"""The fast-mode image types (``""``: not answered yet, reported as a blocker)."""


@dataclass(frozen=True, kw_only=True)
class FastStatements:
    """The user's statements of a new fast-mode description (Spec ADR 0006, FC1).

    Every field is a statement, given explicitly; none is inferred.

    Parameters
    ----------
    channels
        The canonical channel IDs of the tagged unit, in stored order (C0, C1, ...); for a
        colour list exactly ``("R", "G", "B")``.
    image_type
        ``"channels"`` (separate stains or markers) or ``"rgb"`` (colour images).
    comparable
        The N35 answer for every biological repeat: True only if the samples of each repeat
        were prepared and acquired comparably. False leaves the repeats unconfirmed (nothing
        is published); repeats that differ are answered one by one in strict mode.
    confirmed_on
        The day of these statements, ``YYYY-MM-DD`` (never the clock's).
    accept_ids
        Accept every proposed ID (review :attr:`.dataset_scan.DatasetScan.draft` first).
    ids
        IDs for folders, by folder label (``{"control": "ctrl"}``); a label used at two levels
        takes ``condition:``, ``repeat:`` or ``technical:``. Checked with the notebook's rules.
    rgb_header_override
        With a colour list only: True for every acquisition, or the acquisition folders
        (relative to the experiment) whose images store R, G and B as three interleaved
        samples although their TIFF header does not say colour (experiment-v1 4.4b).
    axes
        The axis roles you confirm for every image (an :class:`.axes.AxisMapping`, or one letter
        per stored axis, ``"ZYX"``, ``-`` for none), when the headers do not name every axis:
        the channel counts are then read through them. None: from the headers alone.
    """

    channels: Sequence[str]
    image_type: str
    comparable: bool
    confirmed_on: str | None
    accept_ids: bool = False
    ids: Mapping[str, str] = field(default_factory=dict)
    rgb_header_override: bool | Sequence[str | bool] = False
    axes: AxisMapping | str | None = None

    def __post_init__(self) -> None:
        """Refuse a statement of the wrong kind; nothing is coerced, dropped or defaulted.

        ``channels`` is one non-empty ID per channel (a plain string is refused, never read
        letter by letter); ``comparable`` and ``accept_ids`` are True or False (``"no"`` is
        refused, never read as true); ``image_type`` is ``"channels"`` or ``"rgb"`` (``""``:
        not answered yet, a blocker); ``rgb_header_override`` is True, False or a list. The
        command line splits ``--channels`` itself and argparse limits ``--image-type``.
        """
        object.__setattr__(self, "channels", id_list("channels", self.channels))
        require_bool("comparable", self.comparable)
        require_bool("accept_ids", self.accept_ids)
        if self.image_type not in FAST_IMAGE_TYPES:
            raise ValueError(f"image_type: 'channels' or 'rgb', got {self.image_type!r}")
        if self.confirmed_on is not None and not isinstance(self.confirmed_on, str):
            raise TypeError(f"confirmed_on: a 'YYYY-MM-DD' string, got {self.confirmed_on!r}")
        if not isinstance(self.ids, Mapping):
            raise TypeError("ids: a mapping {folder label: ID}")
        if isinstance(self.rgb_header_override, (str, bytes)):
            raise TypeError("rgb_header_override: give True or a list of folders, not a string")
        if not isinstance(self.axes, AxisMapping | str | None):
            raise TypeError(f"axes: an AxisMapping or a text like 'ZYX', got {self.axes!r}")


@dataclass(frozen=True)
class DatasetDescription:
    """What describing a dataset found, and what was published (``publication``).

    ``blockers`` are the user's answers still missing, in words (nothing is published while any
    remains; they name the command line's options, ``--channels``, whose Python keywords are
    the same names with underscores); ``issues`` the refusals of the images or of the
    candidate's checks. ``run_axes``: what the run will say about the axis roles of the images
    published in fast mode.
    ``description`` is the candidate that would be (or was) published. ``tagged_unit`` and
    ``header_names`` are the fast mode's tagged unit and its header channel names; in strict
    mode ``suggested_axes`` are the roles the headers suggest when ``axes`` were not given
    (a suggestion: give them back as ``axes`` only once you confirmed them). ``has_z_stacks``:
    fast mode published images that ``check`` and ``run`` need the user's Z choice for;
    ``suggested_axes`` are then given too, or None with the reason in ``warnings``, which also
    say when the headers name the listed channels in another order. ``agreement``: what the
    headers say about the channel list, in one sentence. ``unchanged``: the statements are those
    of the description already published, so nothing was written.
    """

    scan: DatasetScan
    answers: DraftAnswers | None = None
    description: Description | None = None
    blockers: tuple[str, ...] = ()
    issues: tuple[ValidationIssue, ...] = ()
    unchecked: tuple[str, ...] = ()
    tagged_unit: UnitKey | None = None
    header_names: tuple[str | None, ...] = ()
    override_fits: bool = False
    run_axes: AxisAnswer | None = None
    suggested_axes: AxisMapping | None = None
    warnings: tuple[ValidationIssue, ...] = ()
    refusal: str | None = None
    publication: Publication | None = None
    has_z_stacks: bool = False
    agreement: str = ""
    unchanged: bool = False

    @property
    def ready(self) -> bool:
        """True when nothing stops publication: every answer given, every check passed."""
        return (
            self.description is not None
            and not self.blockers
            and not self.issues
            and not self.unchecked
            and self.refusal is None
        )

    @property
    def published(self) -> bool:
        """True when this call published the description."""
        return self.publication is not None

    @property
    def path(self) -> Path | None:
        """The published ``morphobricks.toml``, or None when nothing was published."""
        return None if self.publication is None else self.publication.path


def _new_draft(scan: DatasetScan) -> Draft:
    """Return the draft of a new description, or refuse a scan that cannot be described."""
    if scan.draft is None:
        raise DescribeRefused(
            CANNOT_DESCRIBE,
            "The dataset cannot be described: the folder check found errors.",
            "Read DatasetScan.issues; each says what to correct, then scan again.",
        )
    if scan.published is not None:
        raise DescribeRefused(
            ALREADY_PUBLISHED,
            f"{scan.output_folder / 'morphobricks.toml'} is already published; fast-mode "
            "statements only create a new description.",
            "Change it with strict answers (start from DatasetScan.published_answers), or "
            "describe into another output folder.",
        )
    return scan.draft


def name_ids(draft: Draft, ids: Mapping[str, str]) -> tuple[Draft, list[str]]:
    """Return the draft with the user's IDs confirmed, and every refusal in words."""
    return apply_ids(draft, [f"{folder}={value}" for folder, value in ids.items()])


def override_units(
    given: bool | Sequence[str | bool], scan: DatasetScan, draft: Draft
) -> tuple[list[UnitKey], list[str]]:
    """Return the units the RGB header override names, and every folder it names in vain.

    ``True`` names every imaging unit of the draft (an acquisition folder whose images are all
    excluded is none); a folder is an acquisition (leaf) folder relative to the experiment,
    with ``/`` (or Windows) separators. A sequence may hold ``True`` (the command line's option
    given without a folder), never beside a folder.
    """
    given = [True] if given is True else list(given or ())
    leaves = {leaf.relative_path: leaf.labels for leaf in scan.discovery.leaves}
    found, unknown = set(), []
    every = any(value is True for value in given)
    if every and len(given) > 1:  # a folder beside "every acquisition" is never dropped
        unknown.append(
            "--rgb-header-override is given both without a folder (every acquisition) and with "
            "folders: give one or the other"
        )
    if every:
        rows = draft.unit_rows()
        keys = {(r.condition, r.biological_repeat, r.technical_repeat) for r in rows}
        return sorted(keys), unknown
    for value in given:
        folder = str(value).replace("\\", "/").strip("/") or "."
        if folder in leaves:
            found.add(leaves[folder])
        else:
            unknown.append(
                f"--rgb-header-override {value}: not an acquisition folder of this experiment "
                f"(acquisition folders: {', '.join(sorted(leaves))})"
            )
    return sorted(found), unknown


def tagged_headers(scan: DatasetScan, draft: Draft) -> tuple:
    """Return the tagged unit, its header channel names, every image's header, the damaged ones.

    No pixel is read. The damaged images (:mod:`._damaged_images`) are not among the headers.
    Fast mode's channel list is in the order of the tagged unit (the first in folder order with a
    readable image); the command line names it and its header names also after a refusal.
    """
    images = [image for image in scan.discovery.images if image not in scan.excluded]
    # Describing asks for no choice about Z-stacks: the run does (ADR 0010 VZ1, VZ32).
    inspected = inspect_images(scan.discovery.root, images, allow_z=True)
    inspected, damaged = without_damaged_headers(scan.discovery.root, inspected, {}, allow_z=True)
    units = {image: leaf.labels for leaf in scan.discovery.leaves for image in leaf.images}
    key = tagged_unit(draft, [units.get(m.relative_path) for m in inspected.files if m.readable])
    tagged = next(
        (m for m in inspected.files if key is not None and units.get(m.relative_path) == key),
        None,
    )
    return key, (() if tagged is None else tuple(tagged.raw_channel_names)), inspected, damaged


def _roles_given(
    given: AxisMapping | str | None, inspected: MetadataReport
) -> tuple[AxisMapping | None, str | None]:
    """Return the user's axis roles for these images (None when not given), or why not."""
    if given is None or isinstance(given, AxisMapping):
        return given, None
    axes = reference_axes(inspected.files)
    try:
        return AxisMapping(axes or "", tuple(given)), None
    except ValueError:
        return None, (
            f"the axis roles {given} (--axes) do not fit the images, whose axes are "
            f"{axes or 'not known'}: give one role (X, Y, Z, C, T or -) for each axis"
        )


def describe_fast(
    scan: DatasetScan,
    statements: FastStatements,
    *,
    publish: bool,
    draft: Draft | None = None,
    consumer: ConsumerRequest | str | None = None,
    consumer_manifests: BundledManifests = (),
    no_consumer: bool = False,
    missing_as_singleton: bool = False,
) -> DatasetDescription:
    """Check fast-mode statements against the dataset; publish them only with ``publish``.

    ``draft`` is the scan's draft with the IDs already named (the command line names them
    first, to print the draft); None names them here. Every image header is read (no pixel).
    ``consumer`` (an ID, or a :class:`.consumer_request.ConsumerRequest`),
    ``consumer_manifests`` and ``no_consumer``: the consumer the description is checked for
    (Spec ADR 0009, O7), with the roles the headers name; a refused check publishes nothing.
    ``missing_as_singleton``: the user's answer that an image lacking some of the axes has one
    plane along them, judged by the roles the headers suggest, as ``check`` does.
    For a scan with a published description (give ``draft``) only folders that joined since are
    published (:mod:`.added_folders`); ``unchanged``: the statements are the published ones.
    """
    if not isinstance(consumer, ConsumerRequest):
        consumer = request_from(consumer, consumer_manifests, no_consumer=no_consumer)
    if draft is None:
        draft, refused = name_ids(_new_draft(scan), statements.ids)
        if refused:
            return DatasetDescription(scan, blockers=tuple(refused))
    key, names, inspected, damaged = tagged_headers(scan, draft)
    left_out = damaged_issues(damaged)
    base = DatasetDescription(scan, tagged_unit=key, header_names=names, warnings=left_out)
    channels = list(statements.channels)
    override, unknown = override_units(statements.rgb_header_override, scan, draft)
    answers, blockers = fast_answers(
        draft,
        channels,
        statements.image_type or "",
        names,
        accept_ids=statements.accept_ids,
        comparable=statements.comparable,
        confirmed_on=statements.confirmed_on,
        rgb_override=override,
    )
    blockers += unknown
    if answers is not None and scan.published is not None and scan.reconciliation.new:
        answers, blockers = _with_published(answers, draft, scan.published)
    axes, misfit = _roles_given(statements.axes, inspected)
    if misfit is not None:
        blockers.append(misfit)
    if not channels:
        blockers.insert(0, "give the tagged unit's channel IDs in order (--channels)")
    if not statements.image_type:
        blockers.insert(0, "give the image type of the list (--image-type)")
    if answers is None or blockers:
        return replace(base, blockers=tuple(blockers))
    found, review = inspected.issues, None
    suggested = prefill_experiment_mapping(inspected) if missing_as_singleton else None
    if axes is not None:  # judged as the run judges them, the choice on Z-stacks left to it
        review = review_axes(
            inspected, axes, missing_as_singleton=missing_as_singleton, keep_z_stacks=True
        )
        found = review.combined_issues(inspected)
    elif suggested is not None:
        found = missing_answered(
            found,
            review_axes(inspected, suggested, missing_as_singleton=True, keep_z_stacks=True),
        )
    refused = [i for i in without_global_channel_checks(found) if i.is_error]
    if refused:  # an image whose header cannot be read is never published unchecked
        return replace(base, answers=answers, issues=tuple(refused))
    gate = (consumer, statements.image_type)
    base = replace(base, answers=answers)
    day = statements.confirmed_on if publish else None
    made = _checked_fast(base, draft, inspected.files, day, gate, (axes, review))
    done = made.published or made.unchanged
    return _with_z_question(made, inspected, axes) if done else made


def _with_z_question(
    made: DatasetDescription, inspected: MetadataReport, given: AxisMapping | None = None
) -> DatasetDescription:
    """Say whether ``check`` will ask for the Z choice, with the roles given or suggested."""
    axes = given or prefill_experiment_mapping(inspected)
    if axes is None:  # the headers' own refusal, which no --axes and no choice answers
        asked = any(header_depth_slices(found) > 1 for found in inspected.files)
    else:
        review = review_axes(inspected, axes, missing_as_singleton=True)
        asked = any(issue.code == Z_STACK_CODE for issue in review.issues)
    clash = tuple(i for i in inspected.issues if i.code == ARRANGED_DIFFERENTLY)
    asked_of = replace(
        made, has_z_stacks=True, suggested_axes=axes, warnings=(*made.warnings, *clash)
    )
    return asked_of if asked else made


def _same_statements(candidate: Description, published: Description) -> bool:
    """Return True when the published description is the candidate, its masks left aside.

    Masks are declared after the publication and are no statement of the fast mode.
    """
    ids = {kind: used for kind, used in published.used_ids.items() if kind != "masks"}
    mine = {kind: used for kind, used in candidate.used_ids.items() if kind != "masks"}
    return replace(candidate, used_ids=mine) == replace(published, masks={}, used_ids=ids)


def _checked_fast(
    base: DatasetDescription,
    draft: Draft,
    headers: list,
    publish: str | None,
    consumer: tuple[ConsumerRequest | None, str] = (None, ""),
    confirmed: tuple[AxisMapping | None, AxisReview | None] = (None, None),
) -> DatasetDescription:
    """Build the candidate, check every image against it, then publish on the day ``publish``.

    ``confirmed``: the axis roles the user gave and their review, or None for both.
    """
    axes, review = confirmed
    try:
        candidate = description_from_draft(draft, base.answers)
    except DraftError as exc:
        return replace(base, refusal=str(exc))
    read = {meta.relative_path for meta in headers}  # the others are excluded or damaged
    excluded = {image for image in base.scan.discovery.images if image not in read}
    headers_of = (candidate, base.scan.discovery, headers, excluded)
    roles = {} if review is None else {p: f.roles for p, f in review.file_mappings.items()}
    report = check_physical(
        candidate, base.scan.discovery, headers, excluded=tuple(sorted(excluded)), roles=roles
    )
    found = replace(
        base,
        description=candidate,
        issues=tuple(physical_issues(report.issues)),
        unchecked=tuple(report.unchecked),
        override_fits=any(issue.override_fits for issue in report.issues),
        warnings=(*base.warnings, *describe_warnings(*headers_of)),
        agreement=agreement(*headers_of),
    )
    gate = describe_gate(
        consumer[0], base.scan, axes=axes, image_type=consumer[1], issues=found.issues
    )
    found = gated(found, gate)
    sha = base.answers.base_sha256  # "absent", or that of the description new folders join
    if base.scan.published is not None and sha == "absent":  # the same again, or a change
        if not found.ready or not _same_statements(candidate, base.scan.published.description):
            return found
        return replace(found, unchanged=True, run_axes=_run_axes(headers, axes))
    if publish is None or not found.ready:
        return found
    if (refused := rechecked(found, gate)) is not None:  # just before publication
        return refused
    output = base.scan.output_folder
    output.mkdir(parents=True, exist_ok=True)
    publication = publish_description(
        output,
        candidate,
        base_sha256=sha,
        recorded_on=publish,
        write_design=True,
        folder_order=draft.folder_order,
    )
    return replace(found, publication=publication, run_axes=_run_axes(headers, axes))


def _run_axes(headers: list, given: AxisMapping | None) -> AxisAnswer:
    """Return the run's answer on the axis roles: the roles given, already reviewed, if any."""
    return axes_for_run(headers) if given is None else AxisAnswer(given, stated=True)


def describe_dataset(
    scan: DatasetScan,
    answers: FastStatements | DraftAnswers,
    *,
    axes: AxisMapping | None = None,
    missing_as_singleton: bool = False,
    removals: tuple = (),
    recorded_on: str | None = None,
    consumer: str | None = None,
    consumer_manifests: BundledManifests = (),
) -> DatasetDescription:
    """Apply the user's answers to a scanned dataset and check them; nothing is written.

    Parameters
    ----------
    scan
        :func:`.dataset_scan.scan_dataset`'s result.
    answers
        :class:`FastStatements` (a new fast-mode description) or the strict
        :class:`.draft_answers.DraftAnswers`.
    axes
        The axis roles the user confirmed for every image. Strict answers need them: without
        them nothing can be published and :attr:`DatasetDescription.suggested_axes` holds the
        headers' suggestion. Fast-mode statements need them only when the headers leave an axis
        without a name (the same as :attr:`FastStatements.axes`).
    missing_as_singleton
        Whether images lacking some axes have one plane along them.
    removals
        Strict answers only: the user's :class:`.description_removal.Removal` of each group of
        folders gone from a published description (:attr:`.dataset_scan.DatasetScan.removals`).
    recorded_on
        Strict answers only: the day (``YYYY-MM-DD``) you confirm changed image counts of a
        published description; required when any count changed, never defaulted.
    consumer, consumer_manifests
        The next app the description is checked for (Spec ADR 0009, owner answer O7): its ID,
        matched exactly, and the manifests a LabConstrictor app bundles, ``(ID, path)``
        pairs. A mismatch is a refusal naming the consumer (``R_CONSUMER_*``), and nothing is
        published. None (the default): no consumer check. The description never names it.

    Returns
    -------
    DatasetDescription
        Read :attr:`~DatasetDescription.ready`, ``blockers`` and ``issues``.

    Raises
    ------
    DescribeRefused
        For a scan with errors, or fast-mode statements for a published description.
    """
    strict = (axes, missing_as_singleton, removals, recorded_on)
    return _answered(scan, answers, strict, request_from(consumer, consumer_manifests), False)


def register_dataset(
    scan: DatasetScan,
    answers: FastStatements | DraftAnswers,
    *,
    axes: AxisMapping | None = None,
    missing_as_singleton: bool = False,
    removals: tuple = (),
    recorded_on: str | None = None,
    consumer: str | None = None,
    consumer_manifests: BundledManifests = (),
) -> DatasetDescription:
    """Check the user's answers as :func:`describe_dataset`, then publish the description.

    Publication goes through the one writer (:func:`.run.description_file.publish_description`,
    or for strict answers :func:`.description_service.publish_answers`): under the output
    folder's lock, the exact bytes read back strictly, the base SHA-256 compared, the
    transitions checked, the records appended and ``experiment_design.csv`` derived, all or
    nothing. When anything is missing or refused nothing is written and
    :attr:`DatasetDescription.publication` is None.

    With ``consumer``, the check of :func:`describe_dataset` blocks publication, and the
    consumer is discovered again just before the description is written (ADR 0009's pinned
    re-check).

    Raises
    ------
    DescribeRefused
        As :func:`describe_dataset`.
    PublicationRefused, DraftExists, OutputLockedError, DescriptionError
        When the writer refuses (another description published meanwhile, a saved notebook
        draft in the folder, a run holding the lock, ...); nothing is written.
    """
    picked = request_from(consumer, consumer_manifests)
    return _answered(
        scan, answers, (axes, missing_as_singleton, removals, recorded_on), picked, True
    )


def _answered(
    scan: DatasetScan,
    answers: FastStatements | DraftAnswers,
    strict: tuple,
    consumer: ConsumerRequest | None,
    publish: bool,
) -> DatasetDescription:
    """Check fast or strict answers (``strict``: axes, singleton, removals, day); publish them."""
    axes, missing, removals, day = strict
    if isinstance(answers, FastStatements):
        if axes is not None and answers.axes not in (None, axes):
            raise ValueError("axes: given twice, with two different values")
        answers = answers if axes is None else replace(answers, axes=axes)
        return describe_fast(
            scan, answers, publish=publish, consumer=consumer, missing_as_singleton=missing
        )
    from .dataset_strict import describe_strict

    return describe_strict(
        scan, answers, axes, missing, removals, recorded_on=day, publish=publish, consumer=consumer
    )


__all__ = [
    "tagged_headers",
    "ALREADY_PUBLISHED",
    "CANNOT_DESCRIBE",
    "DatasetDescription",
    "DescribeRefused",
    "FastStatements",
    "describe_dataset",
    "describe_fast",
    "name_ids",
    "override_units",
    "register_dataset",
]
