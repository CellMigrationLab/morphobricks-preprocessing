"""``RunInputs.report_findings``: what the report page asks to solve before comparing.

The findings are read from ``report_findings.json`` (:mod:`.report_findings`), written with
``report.html`` by the run and again by the mask step. The record is no result: ``RunInputs.open``
does not look at it, and a run without it can be used. But a record that is missing, unreadable
or of another run is said so, never read as "nothing was found".
"""

from __future__ import annotations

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
        path = self.output_folder / FINDINGS_FILENAME
        others = False
        # The second place: a publication that was interrupted after its commit (contract §9.4).
        for place in (path, self.output_folder / PUBLISH_FOLDER / FINDINGS_FILENAME):
            try:
                sha256, found = parse_findings(place.read_bytes())
            except FileNotFoundError:
                continue
            except (OSError, FindingsFormatError) as exc:
                raise RunInputsError(f"{place} cannot be read: {exc}. {_UNKNOWN}") from exc
            if sha256 == self.manifest_sha256:
                return found
            others = True
        why = "belongs to another run than the one opened" if others else "is missing"
        raise RunInputsError(f"{path} {why}. {_UNKNOWN}")


__all__ = ["FindingInputs"]
