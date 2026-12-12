"""The notebook's link to the run's report page: one click opens ``report.html`` in a new tab.

A notebook served by Colab or Jupyter cannot link to a file of the output folder by its path,
so the link opens a copy of the page held by the browser (a ``Blob`` URL made when the link is
shown). The page is self-contained (design html-report.md section 8), so the copy is the page.
The page is read once, when the run (or the mask step) has written it; the copy shown is that
snapshot, and the path of the file on disk is shown beside it.
"""

from __future__ import annotations

import base64
import hashlib
import html
import itertools
from pathlib import Path

import ipywidgets as widgets

from .run.report_step import REPORT_HTML_FILENAME

_SHOWN = itertools.count(1)
_LINK = """<div class="mb-help">{intro} <a id="{key}" href="#" target="_blank" rel="noopener"
style="font-weight:600">Open the report in a new tab</a>
<span style="color:#6b7280">({path})</span></div>
<script type="application/octet-stream" id="{key}-page">{data}</script>
<script>(function () {{
  var link = document.getElementById("{key}");
  var data = document.getElementById("{key}-page");
  if (!link || !data) return;
  var bytes = Uint8Array.from(atob(data.textContent), function (c) {{ return c.charCodeAt(0); }});
  link.href = URL.createObjectURL(new Blob([bytes], {{ type: "text/html" }}));
}})();</script>"""


def report_link_html(page: Path, intro: str) -> str:
    """Return the markup of a link opening ``page`` in a new tab, with its path beside it."""
    raw = page.read_bytes()
    # One ID per link shown: the same page can be linked twice in one notebook.
    key = f"mb-report-{hashlib.sha256(raw).hexdigest()[:12]}-{next(_SHOWN)}"
    return _LINK.format(
        intro=html.escape(intro),
        key=key,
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

    def show(self, output_folder: Path | None, intro: str = "The report page is ready.") -> bool:
        """Show the link to ``output_folder``'s page; return False when there is no page."""
        self.clear()
        if output_folder is None:
            return False
        page = Path(output_folder) / REPORT_HTML_FILENAME
        try:
            markup = report_link_html(page, intro)
        except OSError:
            return False
        self.widget.outputs = (
            {"output_type": "display_data", "data": {"text/html": markup}, "metadata": {}},
        )
        return True


__all__ = ["ReportLink", "report_link_html"]
