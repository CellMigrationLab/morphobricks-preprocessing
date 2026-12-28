"""Write ``report.html`` and ``report_findings.json``, what the page asks to solve first.

The page is ``docs/developer/design/html-report.md`` sections 4, 5 and 9, the record
:mod:`.report_findings`. Both are written together.

- :func:`write_run_page`: a completed run writes the page into its publication folder, after its
  report and before the final source check, from what it holds in memory; the page is then
  moved into place with the rest of the generation. A page that cannot be built is replaced by
  :func:`.report_page.failure_page` and a warning is logged: the publication goes on, and no
  page of another generation is left.
- :func:`refresh_page`: the mask step, under the output folder's lock and after its own records,
  writes the page again from the verified output folder with what it found (its refusals, and
  its relationships when its masks are the run's). Without a completed run there is no page; a
  page that cannot be built leaves the earlier one, which can only under-report validation.

For the small run of one image (:func:`..dataset_field.register_field`) only the findings are made:
no page, and no picture is read for it.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path

from .._io import write_text_atomic
from ..calibration import CALIBRATION_FILENAME
from ..channel_identity import ChannelIdentityReport
from ..content_memo import ContentMemo
from ..description_file import DESCRIPTION_FILENAME
from ..fingerprint import Fingerprint
from ..ignored_masks import IGNORED_FILENAME
from ..image_qc_table import QcRow
from ..intensity import IntensityReport
from ..manifest import MANIFEST_FILENAME
from ..mask_record import recorded_roles
from ..mask_representation import REPRESENTATION_FILENAME
from ..mask_scan import MASK_REPORT_FILENAME, MaskReport
from ..masks import MaskInventory
from ..open_checks import Checking
from ..report_findings import FINDINGS_FILENAME, findings_json
from ..report_kit import mark_pending
from ..report_page import (
    NOTEBOOK_BYTES,
    REPORT_HTML_FILENAME,
    Report,
    failure_page,
    only_findings,
    render_report,
)
from ..report_page_films import film_paths
from ..report_page_groups import repeat_groups, with_times
from ..report_page_listed import listed, smaller_text
from ..report_page_model import RUN, Findings, PageInputs, scrub
from ..report_page_pictures import (
    FOLLOW_IMAGES,
    MAX_PNG,
    MAX_TOTAL_PNG,
    RUN_IMAGES,
    read_follows,
    read_pictures,
)
from ..report_page_shots import plan
from ..report_page_source import (
    ReportSourceError,
    mask_page,
    page_inputs,
    recorded_page_inputs,
)
from ..report_page_volume_pictures import kept_pictures, run_pictures
from ..validation import ValidationIssue
from .generation import MOVED_IN_ORDER, PUBLISH_FOLDER
from .mask_records import MaskRecords
from .newer_run import older_run_issues
from .phases import OUTLINES, PICTURES
from .state import RunState
from .volume_staging import StagedVolume

logger = logging.getLogger(__name__)

OTHER_MASKS = (
    "The mask step read masks that are not the ones the run recorded (another folder, or files "
    "added, removed or changed since), so its relationships are not shown as this dataset's."
)


KEPT = (
    DESCRIPTION_FILENAME,
    CALIBRATION_FILENAME,
    IGNORED_FILENAME,
    MASK_REPORT_FILENAME,
    REPRESENTATION_FILENAME,
)
"""Outputs a generation keeps from the folder: the inputs it records and the mask step's."""


def _outputs(output: Path, staged: Path | None = None, removes: Sequence[str] = ()) -> list[str]:
    """Return the generation's output files: its own and the kept ones, page included.

    Only names this package writes are listed (a log or a note of the user's is not), and not
    the files the publication removes. The findings record is the page's own data, not listed.
    """
    own = (MANIFEST_FILENAME, *(name for name in MOVED_IN_ORDER if name != FINDINGS_FILENAME))
    names = {name for name in own + KEPT if (output / name).is_file()}
    if staged is not None:
        names |= {p.name for p in staged.iterdir() if p.is_file() and p.name in own}
    return sorted((names | {REPORT_HTML_FILENAME}) - set(removes))


def _with_pictures(
    inputs: PageInputs,
    root: Path,
    masks: MaskInventory | None,
    roots: Sequence[str] | None,
    kept: MaskRecords | None,
    *,
    verify: bool,
    checking: Checking | None = None,
    compared: int = FOLLOW_IMAGES,
) -> PageInputs:
    """Return ``inputs`` with the pictures its page shows, read from the images and masks.

    First each mask is compared with the channels of its images, in up to ``compared`` images,
    which says where it is drawn. Its numbers are ``kept`` only where the run checks content.
    ``roots`` are the folders no text on a picture names; None: no picture is read.
    """
    kept = kept if inputs.manifest.settings.verify_content else None
    memo = ContentMemo()  # one page: an unchanged image is hashed once for both
    told, comparing = (
        {
            "verify": verify,
            "progress": None if checking is None else partial(checking, phase),
            "memo": memo,
        }
        for phase in (PICTURES, OUTLINES)
    )
    inputs = replace(
        inputs, follows=read_follows(inputs, root, masks, images=compared, kept=kept, **comparing)
    )
    if roots is None:
        return inputs
    pictures = read_pictures(inputs, plan(inputs), root, masks, roots, **told)
    return replace(inputs, pictures=pictures)


def _write_report(folder: Path, report: Report, manifest_sha256: str) -> Path | None:
    """Write the findings, then the page drawn from them, if any; return the page's path."""
    record = findings_json(report.findings, manifest_sha256)
    write_text_atomic(folder / FINDINGS_FILENAME, record)
    if not report.page:
        return None
    return write_text_atomic(folder / REPORT_HTML_FILENAME, report.page)


def write_run_page(
    run: RunState,
    staged: Path,
    report: Mapping,
    checks: tuple[IntensityReport, ChannelIdentityReport],
    qc: Sequence[QcRow],
    removes: Sequence[str] = (),
    records: Sequence[object] = (),
    volumes: Mapping[str, StagedVolume] | None = None,
) -> MaskRecords:
    """Write the page of the generation staged in ``staged``; return what to keep once published.

    ``report`` is the run's report as data, with the manifest's SHA-256; ``checks`` the
    intensity and channel identity reports the manifest records; ``qc`` the QC rows;
    ``records`` the histogram rows, for each repeat's pooled pixels; ``volumes`` the Z-stacks'
    read checks and pictures. Nothing is written when the mask step does it at once
    (:attr:`.image_reads.ImageReads.findings_later`).
    """
    pre = run.pre
    root = pre.discovery.root
    masks_folder = None if pre.masks is None or pre.masks.folder is None else pre.masks.folder
    roots = [str(root), str(run.output), str(staged)]
    roots += [str(masks_folder)] if masks_folder else []
    kept = MaskRecords(run.output, root, pre.masks, {})
    if run.reads is not None and run.reads.findings_later:
        return kept
    manifest_path = staged / MANIFEST_FILENAME
    try:
        described = None if run.description is None else run.description.description
        from ..manifest import read_manifest

        manifest = read_manifest(manifest_path)
        states = mask_page(
            manifest, described, run.output, masks_root=masks_folder, experiment_root=root
        )
        files = (manifest.masks or {}).get("files", ())
        kept.contents = {(f.get("image"), f["path"]): f.get("content_sha256") for f in files}
        findings = Findings(RUN, checks[0], checks[1])
        # verify_content: no content check here, the run's last check before its commit
        # (pipeline._final_content_check) hashes every image after this page is staged.
        groups = with_times(repeat_groups(records), records, film_paths(manifest.files))
        rows = (qc, states)
        inputs = page_inputs(manifest_path, described, report, findings, rows, roots, groups)
        inputs = _with_pictures(
            inputs,
            root,
            pre.masks,
            roots if run.page else None,
            kept,
            verify=False,
            checking=run.checking,
            compared=RUN_IMAGES,
        )
        inputs = run_pictures(inputs, volumes or {}, (MAX_PNG, MAX_TOTAL_PNG))
        render = render_report if run.page else only_findings
        made = render(inputs, _outputs(run.output, staged, removes))
    except Exception as exc:  # a reading aid never stops a publication (design section 9)
        logger.warning("The report page could not be built; a short page says so", exc_info=True)
        if not run.page:
            return kept
        problem = scrub(f"The report page could not be built ({type(exc).__name__}: {exc}).", roots)
        sha256 = report.get("manifest_sha256")
        page = failure_page(sha256 if isinstance(sha256, str) else None, problem)
        write_text_atomic(staged / REPORT_HTML_FILENAME, page)
    else:
        _write_report(staged, made, inputs.manifest_sha256)
    return kept


def refresh_page(
    output: Path,
    experiment_root: Path,
    found: tuple[MaskInventory, Sequence[ValidationIssue], MaskReport],
    checking: Checking | None = None,
    kept: MaskRecords | None = None,
    drawn: bool = True,
) -> Path | None:
    """Write the page again after the mask step (the caller holds the output folder's lock).

    ``found`` is the inventory the step read, its refusals and its report; ``checking`` is told
    each picture (:data:`.phases.OUTLINES`, :data:`.phases.PICTURES`), ``kept`` the records
    of the run's own masks. Without ``drawn`` only the findings are
    written. Returns the page, or None without one: there is no completed run, the run is of a
    version no longer read, or the page could not be built (logged).
    """
    if not (output / MANIFEST_FILENAME).is_file() or (output / PUBLISH_FOLDER).exists():
        return None
    if older_run_issues(output):  # its page cannot be made: the step has warned
        return None
    inventory, refusals, report = found
    output, experiment_root = Path(output).resolve(), Path(experiment_root).resolve()
    roots = [str(output), str(experiment_root)]
    if inventory.folder is not None:
        roots.append(str(Path(inventory.folder).resolve()))
    try:
        from ..manifest import read_manifest

        manifest = read_manifest(output / MANIFEST_FILENAME)
        same = _same_masks(manifest.masks, inventory, experiment_root)
        relationships = (report, "") if same else (None, OTHER_MASKS)
        page_in = recorded_page_inputs(
            output, experiment_root, (tuple(refusals), relationships), inventory.folder
        )
        verify = bool(manifest.settings.verify_content)
        shown = roots if drawn else None
        page_in = _with_pictures(
            page_in, experiment_root, inventory, shown, kept, verify=verify, checking=checking
        )
        if kept is not None:
            kept.write_follows()
        page_in = kept_pictures(page_in, _published_page(output))
        render = render_report if drawn else only_findings
        made = render(page_in, _outputs(output))
    except ReportSourceError as exc:
        problem = scrub(f"The recorded outputs could not be verified: {exc}", roots)
        logger.warning("The report page shows why it could not be built: %s", problem)
        if not drawn:
            return None
        return write_text_atomic(output / REPORT_HTML_FILENAME, failure_page(None, problem))
    except Exception:  # the earlier page stays, marked by mark_page_pending
        logger.warning("The report page could not be written again", exc_info=True)
        return None
    return _write_report(output, made, page_in.manifest_sha256)


def _published_page(output: Path) -> str | None:
    """Return the page being replaced, None without one that can be read."""
    path = output / REPORT_HTML_FILENAME
    if path.is_symlink():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def mark_page_pending(output: Path) -> None:
    """Mark the published page as possibly outdated before the mask step writes its records.

    A program cannot see that mark, so the findings record is removed until the page is written.
    """
    (Path(output) / FINDINGS_FILENAME).unlink(missing_ok=True)
    path = Path(output) / REPORT_HTML_FILENAME
    if not path.is_file() or path.is_symlink():
        return
    page = path.read_text(encoding="utf-8")
    marked = mark_pending(page)
    if marked != page:
        write_text_atomic(path, marked)


def _same_masks(recorded: Mapping | None, inventory: MaskInventory, root: Path) -> bool:
    """Return True when the step's masks are the run's recorded inventory.

    Folder, and for every file its image, type, path, source and roles (as the picture reader
    compares them, :func:`..mask_record.recorded_roles`), with the fingerprint
    bound when the step read its header (not a fingerprint taken now) equal to the recorded one.
    """
    if not recorded:
        return False
    given = recorded.get("folder") or None
    folder = None if inventory.folder is None else Path(inventory.folder).resolve()
    if (given is None) != (folder is None) or (folder is not None and Path(given) != folder):
        return False
    try:
        files = {
            (f["image"], f["type"], f["path"], f["source"], recorded_roles(f) or ""): (
                Fingerprint.recorded(f)
            )
            for f in recorded.get("files", [])
        }
    except (KeyError, TypeError, ValueError):
        return False
    if any(m.bound is None for m in inventory.files):
        return False
    now = {(m.image, m.mask_type, m.path, m.source, m.axes): m.bound for m in inventory.files}
    return now == files


def listed_checks(report: IntensityReport) -> tuple[IntensityReport, str]:
    """Return the intensity findings the page lists, and its line on the others (or "").

    For the notebook, so that it lists the same images as the page.
    """
    shown, smaller = listed(report)
    return shown, smaller_text(smaller, report.limits)


__all__ = [
    "NOTEBOOK_BYTES",
    "REPORT_HTML_FILENAME",
    "listed_checks",
    "mark_page_pending",
    "refresh_page",
    "write_run_page",
]
