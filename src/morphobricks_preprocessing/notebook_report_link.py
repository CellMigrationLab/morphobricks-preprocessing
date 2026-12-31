"""The notebook's link to the run's report page: one click opens ``report.html`` in a new tab.

A notebook served by Colab or Jupyter cannot link to a file of the output folder by its path,
so the page is embedded once, as a ``data:`` URL: a **Download report.html** link that works
without JavaScript, and, where the notebook runs scripts, an **Open the report in a new tab**
link made from the same bytes (a ``Blob`` URL). The page is self-contained (design html-report.md
section 8), so the copy is the page: the snapshot written by the run or the mask step. The path
of the file on disk is always shown. Of a page over :data:`MAX_EMBEDDED` bytes, a copy with smaller
pictures is embedded, or only the path when that is too large too: the saved notebook stays small.
Above the link, a short summary of the
run's warnings (no plots) is shown by the caller.
"""

from __future__ import annotations

import base64
import hashlib
import html
from pathlib import Path

import ipywidgets as widgets

from . import notebook_style as ui
from .notebook_plots import intensity_findings_html
from .report_page_room import in_notebook
from .run import RunResult
from .run.report_step import NOTEBOOK_BYTES, REPORT_HTML_FILENAME, listed_checks


def _count(n: int, word: str) -> str:
    """Return ``"1 warning"`` or ``"2 warnings"``."""
    return f"{n} {word}" + ("" if n == 1 else "s")


MAX_EMBEDDED = NOTEBOOK_BYTES
"""Bytes of a page embedded in the notebook at most; a larger page is named by its path only."""
# The first link has no href: Jupyter reads one and puts its own address back after the script.
# The script finds its links by the page's key, and does each once: two notebooks open in one
# JupyterLab window are one document, so an id would lead to the other notebook's link (#730).
_LINK = """<div class="mb-help" data-mb-report="{key}">{intro} <a target="_blank" rel="noopener"
style="font-weight:600;display:none">Open the report in a new tab</a>
<a download="report.html" href="data:text/html;base64,{data}">Download
report.html</a> (opens in any browser) <span style="color:#6b7280">· {path}</span>
<div role="alert"></div></div>
<script>(function () {{
  document.querySelectorAll('[data-mb-report="{key}"]').forEach(function (shown) {{
    var links = shown.querySelectorAll("a"), link = links[0], blocked = shown.lastElementChild;
    if (links.length !== 2 || link.href) return;
    var data = links[1].getAttribute("href").split(",")[1];
    var bytes = Uint8Array.from(atob(data), function (c) {{ return c.charCodeAt(0); }});
    link.href = URL.createObjectURL(new Blob([bytes], {{ type: "text/html" }}));
    link.style.display = "inline";
    link.insertAdjacentText("afterend", " · ");
    link.addEventListener("click", function (event) {{
      if (event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      var tab = window.open(link.href, "_blank");  // null when the browser blocks it
      if (tab) tab.opener = null;
      blocked.textContent = tab ? "" : "{blocked}";
    }});
  }});
}})();</script>"""
_BLOCKED = (
    "The browser blocked the new tab. Allow pop-ups for this page and click again, or click "
    "Download report.html and open the file."
)
_PATH_ONLY = """<div class="mb-help">{intro} The page is too large to show here: open
<b>{path}</b> in a browser.</div>"""


def report_link_html(page: Path, intro: str) -> str:
    """Return the markup that opens or downloads ``page``, with its path beside it."""
    raw = page.read_bytes()
    if len(raw) > MAX_EMBEDDED:
        raw = (in_notebook(raw.decode("utf-8"), MAX_EMBEDDED) or "").encode("utf-8")
    if not raw:
        return _PATH_ONLY.format(intro=html.escape(intro), path=html.escape(str(page)))
    return _LINK.format(
        intro=html.escape(intro),
        key=hashlib.sha256(raw).hexdigest()[:16],
        blocked=_BLOCKED,
        path=html.escape(str(page)),
        data=base64.b64encode(raw).decode("ascii"),
    )


class ReportLink:
    """The link to an output folder's ``report.html``, shown under the run's result."""

    def __init__(self) -> None:
        self.widget = widgets.Output()

    def clear(self) -> None:
        """Show nothing (a new run, or a run that wrote no page)."""
        self.widget.outputs = ()  # set, not cleared: nothing is printed outside a kernel

    def show(
        self,
        output_folder: Path | None,
        intro: str = "The report page is ready.",
        summary: str = "",
    ) -> bool:
        """Show ``summary`` (HTML) and the link to ``output_folder``'s page.

        Returns False when there is no page; the summary is shown either way.
        """
        self.clear()
        markup = ""
        if output_folder is not None:
            page = Path(output_folder) / REPORT_HTML_FILENAME
            try:
                markup = report_link_html(page, intro)
            except OSError:
                markup = ""
        if summary or markup:
            self.widget.outputs = (
                {
                    "output_type": "display_data",
                    "data": {"text/html": summary + markup},
                    "metadata": {},
                },
            )
        return bool(markup)


def warnings_summary(result: RunResult) -> str:
    """Return a short summary of a run's warnings (no plots), shown above the report link.

    Never a green verdict: an empty list means no warning among the checks that were made.
    """
    lines = []
    intensity = result.intensity
    if intensity is not None and not intensity.summaries:
        lines.append("Intensity checks: not made. Intensity is not checked for Z-stacks.")
    elif intensity is not None:
        intensity, smaller = listed_checks(intensity)
        made = "" if not intensity.notes else f"; {_count(len(intensity.notes), 'check')} not made"
        lines.append(f"Intensity checks: {_count(len(intensity.warnings), 'warning')}{made}.")
        lines += intensity.not_compared_lines()
        if smaller:
            lines.append(smaller)
    identity = result.channel_identity
    if identity is not None and not (identity.compared or identity.not_checked):
        lines.append("Channel identity: no channel could be checked.")  # as the command line says
    elif identity is not None:
        lines.append(f"Channel identity: {_count(len(identity.findings), 'finding')}.")
    if not lines:
        return ""
    lines.append(
        "No warning means none among the checks that could be made. The report page shows "
        "what each check covered."
    )
    summary = ui.status("info", "What the run's checks found", lines)
    if intensity is not None and intensity.warnings:
        summary += intensity_findings_html(intensity)
    return summary


__all__ = ["MAX_EMBEDDED", "ReportLink", "report_link_html", "warnings_summary"]
