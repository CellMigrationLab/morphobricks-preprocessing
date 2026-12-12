"""Every relative link and image of the user documentation resolves, anchors included.

The checked pages are the README, the shared entry pages (``docs/*.md``) and the advanced pages
(``docs/advanced/*.md``). Other repositories link to them (``docs/usage.md``,
``docs/organise-your-data.md``, ``docs/advanced/python.md#masks``...), so a moved heading or page
must keep its anchor. The rules are the Spec's shared ``tools/gates/doc_links.py`` (ADR 0016 S5),
vendored with the gates.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "gates"))  # the vendored Spec copy (tools/gates.PIN)

import doc_links  # noqa: E402

PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
PAGES += sorted((ROOT / "docs" / "advanced").glob("*.md"))

# Incoming links (inventory of 12 December 2026), protected anchors and retained user URLs.
# Each must keep resolving.
INCOMING = [
    "docs/usage.md",
    "docs/usage.md#prepare-your-images-with-preprocessing",
    "docs/organise-your-data.md",
    "docs/advanced/user_guide.md",
    "docs/advanced/python.md",
    "docs/advanced/python.md#masks",
    "docs/advanced/cli.md",
    "docs/advanced/outputs-and-quality-control.md#failures",
]


def test_every_relative_link_of_the_user_documentation_resolves():
    checked, issues = doc_links.check(ROOT, PAGES, images=True)
    assert checked > 100
    assert issues == []


def test_the_links_other_repositories_use_still_resolve():
    cache: dict = {}
    problems = [doc_links.resolve(ROOT, ROOT / "README.md", link, cache) for link in INCOMING]
    assert [p for p in problems if p] == []
