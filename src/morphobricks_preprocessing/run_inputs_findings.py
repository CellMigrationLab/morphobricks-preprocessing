"""``RunInputs.report_findings``: what the report page asks to solve before comparing.

The findings are read from ``report_findings.json`` (:mod:`.report_findings`), written with
``report.html`` by the run and again by the mask step. The record is no result: ``RunInputs.open``
does not look at it, and a run without it can be used. But a record that is missing, unreadable
or of another run is said so, never read as "nothing was found". A brick that passed the record on
keeps its copy: :func:`warn_older_findings` says when the run's findings are others by now.
"""

from __future__ import annotations

import warnings
from pathlib import Path

from .report_findings import (
    FINDINGS_FILENAME,
    FindingsFormatError,
    ReportFindings,
    parse_findings,
)
from .run.generation import PUBLISH_FOLDER
from .run_inputs_error import RunInputsError

_UNKNOWN = (
    "So it is not known whether the report page of this run asks to solve something before "
    "conditions are compared. Run preprocessing again (and the masks step, if the run has masks) "
    "to write it."
)
_OLDER = (
    "The list of problems to solve first has changed since this output was measured; "
    "MorphoCoverage will show the older list. Measure into a new folder to pass the new one on."
)


def read_findings(folder: Path, manifest_sha256: str) -> ReportFindings:
    """Return the findings in the run folder ``folder``, of the manifest ``manifest_sha256``.

    Raises
    ------
    RunInputsError
        As :meth:`FindingInputs.report_findings`.
    """
    path = folder / FINDINGS_FILENAME
    others = False
    # The second place: a publication that was interrupted after its commit (contract §9.4).
    for place in (path, folder / PUBLISH_FOLDER / FINDINGS_FILENAME):
        try:
            sha256, found = parse_findings(place.read_bytes())
        except FileNotFoundError:
            continue
        except (OSError, FindingsFormatError) as exc:
            raise RunInputsError(f"{place} cannot be read: {exc}. {_UNKNOWN}") from exc
        if sha256 == manifest_sha256:
            return found
        others = True
    why = "belongs to another run than the one opened" if others else "is missing"
    raise RunInputsError(f"{path} {why}. {_UNKNOWN}")


def warn_older_findings(output: Path, run_folder: Path, manifest_sha256: str, brick: str) -> None:
    """Warn when the findings passed on in ``output`` are not the run folder's any more.

    Only the findings are compared, as a reader sees them. Nothing is said when either side has
    no readable record: there is no older list to show, or nothing to compare it with. The
    warning names ``brick`` and no source line, and is given every time.
    """
    try:
        passed_on = parse_findings((output / FINDINGS_FILENAME).read_bytes())[1]
        current = read_findings(run_folder, manifest_sha256)
    except (OSError, FindingsFormatError, RunInputsError):
        return
    if passed_on.findings != current.findings:
        warnings.warn_explicit(_OLDER, UserWarning, brick, 1)  # no registry: every time


class FindingInputs:
    """``RunInputs.report_findings``, mixed into ``RunInputs``."""

    def report_findings(self) -> ReportFindings:
        """Return what the report page asks to solve first, and what it says was not checked.

        Two parts: ``findings``, in the page's order, and ``not_checked``, the page's texts. No
        finding means only that the checks that were made found nothing to solve first.

        Raises
        ------
        RunInputsError
            When the record is missing, cannot be read, or belongs to another run manifest than
            the one opened. The run itself can still be used.
        """
        return read_findings(self.output_folder, self.manifest_sha256)


__all__ = ["FindingInputs", "read_findings", "warn_older_findings"]
