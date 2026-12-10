"""Relative Markdown link and anchor resolution, shared by ``tools/check_doc_links.py`` and D1/D2.

It lives in ``tools/gates/`` so that bricks receive it with the vendored D1/D2 draft (ADR 0016 S5).
External URLs and reference-style links are not checked. Heading slugs follow GitHub's common
ATX-heading conventions, including repeated headings. Standard library only.
"""

import re
from urllib.parse import unquote, urlsplit

CODE_SPAN = re.compile(r"(\x60+)(?:(?!\1).)+?\1")
"""An inline code span: its text is shown literally, never a link."""
# The destination is ``<...>`` (CommonMark: may hold spaces) or a run without spaces; see ``targets``.
LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\((?:<([^>\n]*)>|([^)\s]+))(?:\s+[^)]*)?\)")
IMAGE = re.compile(r"!\[[^\]\n]*\]\((?:<([^>\n]*)>|([^)\s]+))(?:\s+[^)]*)?\)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")


def targets(text, images=False):
    """The link (and, with ``images``, image) destinations of ``text``, angle brackets removed."""
    found = [a or b for a, b in LINK.findall(text)]
    return found + ([a or b for a, b in IMAGE.findall(text)] if images else [])


def lines(path):
    """The lines of ``path`` outside fenced code, including fences indented inside list items."""
    fence = None
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        marker = re.match(r"^[ \t]*(\x60{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is None:
            yield number, line


def anchors(path):
    result = set()
    for _, line in lines(path):
        match = HEADING.match(line)
        if match:
            name = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", match.group(1))
            name = re.sub(r"<[^>]*>", "", name).lower()
            slug = re.sub(r"[^\w\- ]", "", name).replace(" ", "-")
            candidate, count = slug, 0
            while candidate in result:
                count += 1
                candidate = f"{slug}-{count}"
            result.add(candidate)
        result.update(re.findall(r'<a\s+(?:id|name)=["\x27]([^"\x27]+)', line))
    return result


def resolve(root, path, raw, cache):
    """Return the problem with the relative link ``raw`` of ``path`` (``None`` when it resolves or is external)."""
    link = urlsplit(raw)
    if link.scheme or link.netloc:
        return None
    if not link.path:
        target = path
    elif link.path.startswith("/"):  # root-relative: GitHub resolves it against the repository root
        target = (root / unquote(link.path).lstrip("/")).resolve()
    else:
        target = (path.parent / unquote(link.path)).resolve()
    if not target.is_relative_to(root) or not target.exists():
        return f"missing target {raw}"
    if link.fragment and target.suffix.lower() == ".md":
        if target not in cache:
            cache[target] = anchors(target)
        if unquote(link.fragment) not in cache[target]:
            return f"missing anchor {raw}"
    return None


def check(root, paths, images=False):
    """Return ``(links checked, issues)``; ``images=True`` checks inline images too."""
    issues, checked, cache = [], 0, {}
    for path in paths:
        for number, line in lines(path):
            text = CODE_SPAN.sub("", line)
            for raw in targets(text, images):
                if urlsplit(raw).scheme or urlsplit(raw).netloc:
                    continue
                checked += 1
                problem = resolve(root, path, raw, cache)
                if problem is not None:
                    issues.append(f"{path.relative_to(root)}:{number}: {problem}")
    return checked, issues
