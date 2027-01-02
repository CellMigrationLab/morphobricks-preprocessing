"""What holds on every report page: no empty reason, no pointer to nothing."""

from __future__ import annotations

import re
from html import unescape

from morphobricks_preprocessing._report_text import texts

PARTS = {
    "the files": "read",
    "the repeats of each condition": "alike",
    "Z-stacks": "stacks",
    "films": "films",
}
"""The section that "the section on ..." means, by its words."""


def _plain(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def sections(page: str) -> dict[str, str]:
    """Return the markup of each section by its key."""
    found = re.findall(r'<section class="card" id="(\w+)">(.*?)</section>', page, re.S)
    return dict(found)


def check_page(page: str) -> None:
    """Assert what no page may break."""
    parts = sections(page)
    shown = _plain(" ".join(parts.values()))
    assert not re.search(r"(reason|others|checked|made|not found): ?[.;]", shown)
    assert not re.search(r"\b(QYX|micrometer|1 outlines)\b", shown)
    headings = {_plain(text) for text in re.findall(r"<h[2-5][^>]*>(.*?)</h[2-5]>", page, re.S)}
    for name in re.findall(r"table “([^”]+)”", shown):
        assert name in headings, f"no table is called {name}"
    for name in re.findall(rf"section on (?:the )?({'|'.join(PARTS)}|films)", shown):
        assert PARTS.get(name, PARTS.get(f"the {name}")) in parts, f"no section on {name}"
    found = texts("common")("nothing_found"), texts("common")("not_checked")
    for key, body in parts.items():
        mark = _plain(body.partition("</h2>")[0])
        if any(mark.endswith(said) for said in found):  # no sign where the mark says: nothing
            assert not re.search(r'role="tab"[^>]*>[^<]*⚠', body), key
        if mark.endswith(found[1]):
            assert not re.search(r"flagged( in \S+)?: 0 images", body), key
    if "The most saturated:" in shown:
        named = re.search(r"The most saturated: [^(]+\((\S+), (\S+):", shown)
        table = parts["bright"].partition("the image</th></tr>")[2].partition("</tr>")[0]
        assert named[1] in table and f">{named[2]}<" in table
