"""Write ``report.html`` (``docs/developer/design/html-report.md`` sections 4, 5 and 9).

- :func:`write_run_page`: a completed run writes the page into its publication folder, after its
  report and before the final source check, from what it holds in memory; the page is then
  moved into place with the rest of the generation. A page that cannot be built is replaced by
  :func:`.report_page.failure_page` and a warning is logged: the publication goes on, and no
  page of another generation is left.
- :func:`refresh_page`: the mask step, under the output folder's lock and after its own records,
  writes the page again from the verified output folder with what it found (its refusals, and
  its relationships when its masks are the run's). Without a completed run there is no page; a
  page that cannot be built leaves the earlier one, which can only under-report validation.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from pathlib import Path

from .._io import write_text_atomic
from ..channel_identity import ChannelIdentityReport
from ..check_record import CHECK_RECORD_FILENAME
from ..fingerprint import Fingerprint
from ..image_qc_table import QcRow
from ..intensity import IntensityReport
from ..manifest import MANIFEST_FILENAME
from ..mask_scan import MaskReport
from ..masks import MaskInventory
from ..report_page import REPORT_HTML_FILENAME, failure_page, render_page
from ..report_page_model import RUN, Findings, scrub
from ..report_page_source import (
    ReportSourceError,
    mask_page,
    page_inputs,
    recorded_page_inputs,
)
from ..report_page_vignettes import vignettes
from ..validation import ValidationIssue
from .generation import PUBLISH_FOLDER
from .state import RunState

logger = logging.getLogger(__name__)

OTHER_MASKS = (
    "The mask step read masks that are not the ones the run recorded (another folder, or files "
    "added, removed or changed since), so its relationships are not shown as this dataset's."
)


def _outputs(output: Path, staged: Path | None = None) -> list[str]:
    """Return the output folder's file names (and the staged generation's), page included."""
    names = {p.name for p in output.iterdir() if p.is_file() and not p.name.startswith(".")}
    if staged is not None:
        names |= {p.name for p in staged.iterdir() if p.is_file()}
    # The notebook's header cache is route-specific and read by no brick: it is not listed.
    return sorted((names | {REPORT_HTML_FILENAME}) - {"publication.json", CHECK_RECORD_FILENAME})


def write_run_page(
    run: RunState,
    staged: Path,
    report: Mapping,
    checks: tuple[IntensityReport, ChannelIdentityReport],
    qc: Sequence[QcRow],
) -> Path:
    """Write the page of the generation staged in ``staged``; return its path.

    ``report`` is the run's report as data, with the manifest's SHA-256; ``checks`` the
    intensity and channel identity reports the manifest records; ``qc`` the QC rows.
    """
    pre = run.pre
    root = pre.discovery.root
    masks_folder = None if pre.masks is None or pre.masks.folder is None else pre.masks.folder
    roots = [str(root), str(run.output), str(staged)]
    roots += [str(masks_folder)] if masks_folder else []
    target = staged / REPORT_HTML_FILENAME
    manifest_path = staged / MANIFEST_FILENAME
    try:
        described = None if run.description is None else run.description.description
        from ..manifest import read_manifest

        manifest = read_manifest(manifest_path)
        states = mask_page(manifest, described, run.output)
        findings = Findings(RUN, checks[0], checks[1])
        shown = vignettes(
            manifest.files, root, checks[0], bool(manifest.settings.verify_content), roots
        )
        inputs = page_inputs(manifest_path, described, report, findings, (qc, states, shown), roots)
        page = render_page(inputs, _outputs(run.output, staged))
    except Exception as exc:  # a reading aid never stops a publication (design section 9)
        logger.warning("The report page could not be built; a short page says so", exc_info=True)
        problem = scrub(f"The report page could not be built ({type(exc).__name__}: {exc}).", roots)
        sha256 = report.get("manifest_sha256")
        page = failure_page(sha256 if isinstance(sha256, str) else None, problem)
    return write_text_atomic(target, page)


def refresh_page(
    output: Path,
    experiment_root: Path,
    found: tuple[MaskInventory, Sequence[ValidationIssue], MaskReport],
) -> Path | None:
    """Write the page again after the mask step (the caller holds the output folder's lock).

    ``found`` is the inventory the step read, its refusals and its report. Returns the page,
    or None when there is no completed run or the page could not be built (logged).
    """
    if not (output / MANIFEST_FILENAME).is_file() or (output / PUBLISH_FOLDER).exists():
        return None
    inventory, refusals, report = found
    roots = [str(output), str(experiment_root)]
    if inventory.folder is not None:
        roots.append(str(inventory.folder))
    try:
        from ..manifest import read_manifest

        manifest = read_manifest(output / MANIFEST_FILENAME)
        same = _same_masks(manifest.masks, inventory, experiment_root)
        relationships = (report, "") if same else (None, OTHER_MASKS)

        def shown(inputs: object, findings: Findings) -> object:
            return vignettes(
                inputs.manifest.files,
                inputs.experiment_root,
                findings.intensity,
                bool(inputs.manifest.settings.verify_content),
                roots,
            )

        page_in = recorded_page_inputs(
            output, experiment_root, (tuple(refusals), relationships), shown
        )
        page = render_page(page_in, _outputs(output))
    except ReportSourceError as exc:
        problem = scrub(f"The recorded outputs could not be verified: {exc}", roots)
        logger.warning("The report page shows why it could not be built: %s", problem)
        page = failure_page(None, problem)
    except Exception:  # the earlier page stays: it can only under-report validation
        logger.warning("The report page could not be written again", exc_info=True)
        return None
    return write_text_atomic(output / REPORT_HTML_FILENAME, page)


def _same_masks(recorded: Mapping | None, inventory: MaskInventory, root: Path) -> bool:
    """Return True when the step's masks are the run's: folder, paths and fingerprints."""
    if not recorded:
        return False
    folder = None if inventory.folder is None else str(Path(inventory.folder).resolve())
    if (recorded.get("folder") or None) != folder:
        return False
    files = {f["path"]: Fingerprint.recorded(f) for f in recorded.get("files", [])}
    try:
        now = {m.path: Fingerprint.of(m.location(inventory.folder, root)) for m in inventory.files}
    except OSError:
        return False
    return now == files


__all__ = ["refresh_page", "write_run_page"]
