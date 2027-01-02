"""The last sections of the report page: what no check can tell, and what the run used.

Pure: everything comes from :class:`.report_page_model.PageInputs`.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._report_text import texts
from .manifest import MANIFEST_FILENAME
from .report_kit import folded, note_html, table_html
from .report_page_data import dimensions_table
from .report_page_model import PageInputs, Part
from .report_page_size import data_facts
from .versions import package_versions

say = texts("more")

PACKAGE = "morphobricks-preprocessing"

LIMITS = say("limits")
"""What no check of the page can tell, in the details of "What was not checked?"."""


def _holds(name: str) -> str:
    """Return what an output file holds; empty for one without a text of its own."""
    return say("holds").get(name.replace(".", "_"), "")


def files_part(inputs: PageInputs, outputs: Sequence[str]) -> Part:
    """Return where the results are and which version made them, then every file and setting."""
    m, here = inputs.manifest, package_versions()[PACKAGE]
    settings = [
        (say("bin_count"), m.settings.bin_count),
        (say("memory_limit_bytes"), m.settings.memory_limit),
        (say("verify_content"), m.settings.verify_content),
        (say("written_runs_time"), m.written_at),
        ("Findings", inputs.findings.source),
    ]
    body = f"<h3>{say('output_files')}</h3>"
    body += table_html(say("file_columns"), [(name, _holds(name)) for name in outputs])
    body += f"<h3>{say('images_recorded')}</h3>"
    body += table_html(("", "recorded"), data_facts(inputs)) + dimensions_table(m.files)
    body += f"<h3>{say('versions_recorded')}</h3>"
    body += table_html(("package", "version"), sorted(m.versions.items()))
    body += f"<h3>{say('settings_recorded')}</h3>" + table_html(("setting", "value"), settings)
    records = [(name, sha) for name, sha in inputs.records_used if name != MANIFEST_FILENAME]
    records = [(say("run_manifest_sha_256"), inputs.manifest_sha256), *records]
    body += folded(say("records_used"), table_html(("file", "SHA-256"), records))
    named = [name for name in outputs if name.endswith(".csv")]
    answer = (
        say("where", files=", ".join(named)) if named else "",
        say("unchanged"),
        say("run_version", version=m.versions.get(PACKAGE, say("not_recorded"))),
        say("page_version", version=here, by=inputs.written_by),
    )
    return Part(answer, details=body + note_html(say("snapshot")))


__all__ = ["LIMITS", "files_part"]
