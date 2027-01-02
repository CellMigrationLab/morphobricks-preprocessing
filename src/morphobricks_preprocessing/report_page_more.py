"""The last sections of the report page: what no check can tell, and what the run used.

Pure: everything comes from :class:`.report_page_model.PageInputs`.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._report_text import texts
from .report_kit import note_html, table_html
from .report_page_model import PageInputs, Part

say = texts("more")

LIMITS = say("limits")
"""What no check of the page can tell, in the details of "What was not checked?"."""


def files_part(inputs: PageInputs, outputs: Sequence[str]) -> Part:
    """Return where the results are, then the versions, settings and records used."""
    m = inputs.manifest
    facts = [
        (say("run_manifest_sha_256"), inputs.manifest_sha256),
        (say("written_runs_time"), m.written_at),
        (say("page_written"), inputs.written_by),
        ("Findings", inputs.findings.source),
    ]
    body = table_html(("", ""), facts)
    body += f"<h3>{say('records_used')}</h3>" + table_html(
        ("file", "SHA-256"), list(inputs.records_used)
    )
    body += f"<h3>{say('versions_recorded')}</h3>" + table_html(
        ("package", "version"), sorted(m.versions.items())
    )
    settings = [
        (say("bin_count"), m.settings.bin_count),
        (say("memory_limit_bytes"), m.settings.memory_limit),
        (say("verify_content"), m.settings.verify_content),
    ]
    body += f"<h3>{say('settings_recorded')}</h3>" + table_html(("setting", "value"), settings)
    body += f"<h3>{say('output_files')}</h3>" + table_html(("file",), [(name,) for name in outputs])
    named = [name for name in outputs if name.endswith(".csv")]
    answer = say("where", files=", ".join(named)) if named else ""
    return Part((answer,), details=note_html(say("snapshot")) + body)


__all__ = ["LIMITS", "files_part"]
