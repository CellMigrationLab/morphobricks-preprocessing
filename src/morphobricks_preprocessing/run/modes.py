"""The two run modes, ``restart`` and ``full`` (design v0.4 §1).

- ``restart`` (the default) reuses the rows of unchanged files that the installed versions
  computed (:mod:`.reuse`) and processes new or changed ones.
- ``full`` recomputes every row and every check, and reuses no earlier row.

Both keep the user's confirmations (design, axis and mask-axis statements, image type),
publish atomically and only on success, and list in the report what they reused,
recomputed and replaced.

Either can verify content (:class:`RunMode`, CLI ``--verify-content``; owner, 3 November
2026): rows are then reused only when the source's content SHA-256 is the one recorded with
them, not only its fingerprint (:mod:`..source_content`). It is a recorded input: a run not
asking keeps the earlier run's choice, and turning it on or off recomputes every row.

A :class:`RunMode` also carries the lab-tool links of the run (:mod:`..lab_links`, PP-2):
provenance recorded only in the run manifest, which changes no row, check or other output and
is not taken over by the next run.

And it says how many images the run reads at once (``workers``, ``max_ram``; issue #107,
:mod:`.workers`): operational only, in no row key, output file or recorded input. Unset
(``workers=None``), the default of every route (owner decision of 7 December 2026): Auto under
half the memory available when the run starts, one image at a time when that memory cannot
be read or when the images are small (:data:`.workers.SMALL_IMAGE`,
:func:`.workers.default_workers`). :func:`settings_workers` turns the settings
file's and the command line's ``workers`` and ``max_ram`` into these.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Literal

from ..consumer_request import ConsumerRequest
from ..content_memo import ContentMemo
from ..lab_links import LabLinks
from ..report_limits import ReportLimits
from .expected import ExpectedSources
from .image_reads import ImageReads

RESTART = "restart"
"""Reuse the rows of unchanged files; process new or changed ones (the default)."""

FULL = "full"
"""Recompute every row and every check; reuse no earlier row."""

MODES = (RESTART, FULL)

AUTO = "auto"
"""``RunMode(workers="auto")``: as many workers as the CPUs and ``max_ram`` allow."""
MAX_RAM_ONLY_WITH_AUTO = "max_ram is used only with workers='auto'"
"""The refusal of ``max_ram`` with a whole number of workers (plan §12 item 82)."""


def check_mode(mode: object) -> str:
    """Return ``mode`` if it is one of :data:`MODES`.

    Parameters
    ----------
    mode
        The mode asked for.

    Returns
    -------
    str
        ``"restart"`` or ``"full"``.

    Raises
    ------
    ValueError
        For any other value.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}; found {mode!r}")
    return str(mode)


@dataclass(frozen=True)
class RunMode:
    """A run mode, its reuse rule, lab-tool links and workers, for ``run_experiment(mode=)``.

    Attributes
    ----------
    name
        ``"restart"`` or ``"full"``.
    verify_content
        True: record each source's content SHA-256 and reuse a row only for the same
        content; False: the fingerprint only (an explicit opt-out, recorded in the manifest's
        ``settings.verify_content``); None (the default): as the earlier run recorded, True
        without one (#159).
    lab_links
        The lab-tool links the user gave this run (:class:`..lab_links.LabLinks`), recorded
        verbatim in the run manifest only; None: none (an earlier run's are not taken over).
    workers
        How many images are read at once, each whole in its own worker thread (issue #107,
        :mod:`.workers`): 1, one after another in the calling thread; a whole number; or
        ``"auto"``: at most the CPUs this process may use and, with ``max_ram``, as many as
        the largest image's working-memory estimate fits. None (the default, owner decision
        of 7 December 2026): ``"auto"`` under half the memory available when the run starts,
        one image at a time when that memory cannot be read or that cap cannot hold the
        largest image to read, or when the images are small
        (:data:`.workers.SMALL_IMAGE`, :func:`.workers.default_workers`). The outputs are byte for
        byte the same with any value; it is not recorded.
    max_ram
        With ``workers="auto"``, the bytes of memory the run may use; None: no RAM cap.
    checking
        Called while the run checks the folder and every image header again, before any
        image is read, as :func:`.preflight.preflight`'s ``progress``:
        ``(phase, done, total, path)``, a phase of :data:`.phases.PHASES`, once per header,
        then in a ``verify_content`` run :data:`.phases.CONTENTS`, once per image hashed,
        and at the end, for the report page, :data:`.phases.OUTLINES`, once per image with a
        mask, and :data:`.phases.PICTURES`, once per picture.
        On a large experiment this check takes minutes (owner test of v0.9.0). Operational
        only, like ``workers``: not recorded, not compared, and the outputs are the same.
    memo
        Within one press of the notebook, the content SHA-256s the press already took
        (:mod:`..content_memo`): the run's content pass reuses one while the file's identity is
        unchanged. Its check before it publishes never does. Operational only, like
        ``checking``; None (the default): every image is read whole.
    expected
        The generation of the images the run must be of (:class:`.expected.ExpectedSources`):
        the one masks were segmented from, for the notebook's **Register the masks** (v0.9.1,
        review bc B2). A run whose images are not it is refused (``source_not_segmented``) and
        publishes nothing. Not recorded; None (the default): no such constraint.
    recorded_manifest
        The SHA-256 of the earlier run's ``run_manifest.json`` the run's settings were
        resolved against (:func:`..run_request.resolve_run_request`; ``""``: no earlier run).
        A run whose output folder holds another one when it takes the lock is refused
        (``earlier_run_changed``) before anything is read (review br blocker 3). Not
        recorded; None (the default): not bound.
    consumer
        The consumer to check the run for, and the app's bundled manifests
        (:class:`..consumer_request.ConsumerRequest`, Spec ADR 0009): refused early, before any
        pixel is read, and again just before publication. Never a recorded input: None (the
        default) checks nothing and records the consumers available.
    keep_z_stacks
        The choice to keep the 3-D stacks (Spec ADR 0010 VZ32): True, each image with several
        depth slices is recorded as a volume and every plane of it decoded once; no histogram or
        QC metric of it is computed. False: not kept, a run with Z-stacks is refused
        (``z_stacks_not_chosen``). None (the default): as the earlier run recorded
        (``z_handling`` ``"kept"``), else no choice was made and it is refused.
    page
        False: the report page and its pictures are not made, for the small run of one image
        (:func:`..dataset_field.register_field`); its findings (``report_findings.json``) are.
        Not recorded.
    reads
        What the registration of one new image already read of it (:mod:`.image_reads`), used
        while the file is unchanged. Operational only, like ``checking``; None (the default):
        everything is read.
    report_limits
        From which size the report page names something (:class:`..report_limits.ReportLimits`),
        recorded in ``run_execution.json``. They change no row. None (the default): as the
        earlier run recorded, else the defaults.
    image_bank
        True: once the results are published, write the image bank (:mod:`..image_bank`), a second
        copy of the images with their outlines. Each run's own choice: not taken over.
    """

    name: str = RESTART
    verify_content: bool | None = None
    lab_links: LabLinks | None = None
    workers: int | Literal["auto"] | None = None
    max_ram: int | None = None
    checking: Callable[[str, int, int, str], None] | None = field(default=None, compare=False)
    memo: ContentMemo | None = field(default=None, compare=False)
    expected: ExpectedSources | None = field(default=None, compare=False)
    recorded_manifest: str | None = field(default=None, compare=False)
    consumer: ConsumerRequest | None = field(default=None, compare=False)
    keep_z_stacks: bool | None = None
    page: bool = field(default=True, compare=False)
    reads: ImageReads | None = field(default=None, compare=False)
    report_limits: ReportLimits | None = None
    image_bank: bool = False


def run_mode(mode: object) -> RunMode:
    """Return ``mode`` as a :class:`RunMode`: a mode's name, or a :class:`RunMode`.

    Parameters
    ----------
    mode
        ``"restart"``, ``"full"`` or a :class:`RunMode`.

    Returns
    -------
    RunMode
        With its name checked (:func:`check_mode`).

    Raises
    ------
    ValueError
        For an unknown mode, a ``verify_content`` or ``keep_z_stacks`` that is not True,
        False or None, ``lab_links`` that are not :class:`..lab_links.LabLinks` or None, or
        ``workers`` and ``max_ram`` that :func:`check_workers` refuses.
    """
    if not isinstance(mode, RunMode):
        return RunMode(check_mode(mode))
    flag = mode.verify_content
    if flag is not None and not isinstance(flag, bool):
        raise ValueError(f"verify_content must be True, False or None; found {flag!r}")
    links = mode.lab_links
    if links is not None and not isinstance(links, LabLinks):
        raise ValueError(f"lab_links must be LabLinks or None; found {type(links).__name__}")
    check_workers(mode.workers, mode.max_ram)
    if mode.checking is not None and not callable(mode.checking):
        raise ValueError(f"checking must be callable or None; found {mode.checking!r}")
    if mode.memo is not None and not isinstance(mode.memo, ContentMemo):
        raise ValueError(f"memo must be a ContentMemo or None; found {mode.memo!r}")
    if mode.expected is not None and not isinstance(mode.expected, ExpectedSources):
        raise ValueError(f"expected must be ExpectedSources or None; found {mode.expected!r}")
    bound = mode.recorded_manifest
    if bound is not None and not isinstance(bound, str):
        raise ValueError(f"recorded_manifest must be a SHA-256 text or None; found {bound!r}")
    limits = mode.report_limits
    if limits is not None and not isinstance(limits, ReportLimits):
        raise ValueError(f"report_limits must be ReportLimits or None; found {limits!r}")
    if mode.consumer is not None and not isinstance(mode.consumer, ConsumerRequest):
        raise ValueError(f"consumer must be a ConsumerRequest or None; found {mode.consumer!r}")
    if mode.reads is not None and not isinstance(mode.reads, ImageReads):
        raise ValueError(f"reads must be ImageReads or None; found {mode.reads!r}")
    if not isinstance(mode.image_bank, bool):
        raise ValueError(f"image_bank must be True or False; found {mode.image_bank!r}")
    if mode.keep_z_stacks is not None and not isinstance(mode.keep_z_stacks, bool):
        raise ValueError(f"keep_z_stacks must be True, False or None; found {mode.keep_z_stacks!r}")
    return replace(mode, name=check_mode(mode.name))


def check_workers(workers: object, max_ram: object) -> None:
    """Refuse ``workers`` and ``max_ram`` that are not allowed (issue #107).

    Parameters
    ----------
    workers
        A whole number of at least 1 (not a bool), ``"auto"``, or None (the default).
    max_ram
        None, or with ``workers="auto"`` a whole number of bytes above 0.

    Raises
    ------
    ValueError
        For any other ``workers``, a ``max_ram`` that is not a positive whole number, or a
        ``max_ram`` without ``workers="auto"``.
    """
    if (
        workers is not None
        and workers != AUTO
        and (isinstance(workers, bool) or not isinstance(workers, int) or workers < 1)
    ):
        raise ValueError(f"workers must be a whole number of at least 1 or 'auto', not {workers!r}")
    if max_ram is not None:
        if isinstance(max_ram, bool) or not isinstance(max_ram, int) or max_ram < 1:
            raise ValueError(f"max_ram must be a whole number of bytes above 0, not {max_ram!r}")
        if workers != AUTO:
            raise ValueError(MAX_RAM_ONLY_WITH_AUTO)


def settings_workers(workers: object, max_ram: object) -> tuple[object, object]:
    """Return a settings file's ``workers`` and ``max_ram`` as :class:`RunMode`'s.

    The settings file and the command line say ``workers = "auto"`` for the default (owner
    decision of 7 December 2026); there, ``max_ram`` unset is the default cap and ``0`` is no
    cap (as the notebook's *Memory cap (GiB)*). So:

    - neither given, or ``"auto"`` without ``max_ram``: ``(None, None)``, the default;
    - ``"auto"`` (or no ``workers``) with ``max_ram`` 0: ``("auto", None)``, Auto without a cap;
    - ``"auto"`` (or no ``workers``) with ``max_ram``: ``("auto", max_ram)``;
    - a whole number: itself, without ``max_ram``.

    Raises
    ------
    ValueError
        For ``max_ram`` with a whole number of workers, or a value :func:`check_workers`
        refuses (``max_ram`` must be a whole number of bytes, at least 0).
    """
    if workers is not None and workers != AUTO:
        if max_ram is not None:
            raise ValueError(MAX_RAM_ONLY_WITH_AUTO)
        check_workers(workers, None)
        return workers, None
    if max_ram is None:
        return None, None
    if max_ram == 0 and not isinstance(max_ram, bool):
        return AUTO, None
    check_workers(AUTO, max_ram)
    return AUTO, max_ram
