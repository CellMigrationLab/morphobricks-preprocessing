"""Draft D1/D2: the MorphoBricks README and entry-guide structure.

This is a proposal, not an accepted Spec gate. Run offline with Python 3.11+:
    python tools/gates/documentation.py [BRICK_ROOT] [--audit]

The gates are vendored into every brick but inactive there until its register opts in with
``[documentation] adopted = true`` (ADR 0016 S10); ``--audit`` checks a brick that has not.
D1/D2 findings are never baselined.

Only literal, column-zero ATX headings in the two source Markdown files are
part of this contract. No website, imports of the brick, or network are needed.
The checker is deliberately not a general Markdown renderer or scientific audit.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))  # ``python -I`` does not add the script's folder

import doc_links  # noqa: E402
import documentation_usage  # noqa: E402

README = "README.md"
GUIDE = "docs/usage.md"
APPLICATIONS = "What can you use it for?"
REQUIRED = {
    README: (
        "What it does",
        APPLICATIONS,
        "Supported inputs",
        "What you get",
        "Get started",
        "Limitations",
        "Documentation",
    ),
    GUIDE: (
        "Before you start",
        "Installation",
        "Prepare your inputs",
        "Your first analysis",
        "Change the settings",
        "Check that it worked",
        "If something does not work",
    ),
}
GATES = {README: "D1", GUIDE: "D2"}
ATX = re.compile(r"^(#{1,6})[ \t]+(.+?)\s*$")
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
RAW_BLOCK = re.compile(r"^\s*<(details|div|pre|script|style|textarea|table|section|article|figure)\b[^>]*>", re.I)
# Any other CommonMark type-6 HTML block start: raw HTML up to the next blank line, never Markdown.
HTML_BLOCK = re.compile(
    r"^[ ]{0,3}</?(address|aside|blockquote|center|dd|dir|dl|dt|fieldset|footer|form|h[1-6]|header|hr|li|main|"
    r"nav|ol|p|summary|ul)(?:\s|/?>|$)", re.I)
# The required link uses this deliberately simple, portable Markdown form.
GUIDE_LINK = re.compile(r"(?<![!\\])\[[^\]\n]+\]\((?:\./)?docs/usage\.md\)")
# One portable, standalone inline Markdown image; not a linked badge or HTML.
FIGURE = re.compile(r"^[ ]{0,3}!\[([^\]\n]+)\]\(([^\s()<>]+)\)[ \t]*$")
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif"})
INLINE_CODE = re.compile(r"(`+)(?!`)(.*?)\1(?!`)")
PLACEHOLDER = re.compile(r"^(?:TODO|TBD|FIXME|WIP|PLACEHOLDER|COMING SOON|\.\.\.)[.!:]?$", re.I)
# S4: a line that starts with a placeholder word is never content, whatever follows it.
PLACEHOLDER_START = re.compile(r"^(?:[-+*>]\s*|\d+[.)]\s*)?(?:(?:TODO|TBD|FIXME|WIP|XXX)\b|(?i:placeholder|coming soon))")
# S4, in any case: a line that starts, after markup, with TODO, TBD or FIXME (``todo:``, ``**TODO**``,
# ``[TODO]``, `` `TBD` ``), or holds a bracketed or bold marker (``[TODO]``, ``(TBD)``, ``**FIXME**``), is not content.
PLACEHOLDER_LEAD = re.compile(r"^(?:[-+*>]\s*|\d+[.)]\s*)?[\s*_`\[(]*(?:TODO|TBD|FIXME)(?![^\W_])", re.I)
PLACEHOLDER_MARK = re.compile(r"(?:\[|\(|\*\*|__)\s*(?:TODO|TBD|FIXME)\s*:?\s*(?:\]|\)|\*\*|__)", re.I)
QUOTE = re.compile(r"^(?:[ ]{0,3}>[ ]?)+")  # every level of a nested blockquote (``>> ```bash``)
LIST_ITEM = re.compile(r"^[ ]{0,3}(?:[-+*]|\d+[.)])(?:[ \t]|$)")
# Raw HTML containers whose content is literal text, never Markdown: fences inside are not fences.
LITERAL_RAW = frozenset({"pre", "script", "style", "textarea"})
MIN_WORDS = 3
ADVANCED = "docs/advanced/README.md"
ADVANCED_LINK = re.compile(r"(?<![!\\])\[[^\]\n]+\]\((?:\./)?docs/advanced/(?:README\.md)?\)")


@dataclass(frozen=True)
class Issue:
    """Stable finding data; adapt to scan.Finding when the draft is adopted."""

    gate: str
    file: str
    section: str
    rule: str
    size: int
    detail: str

    @property
    def key(self) -> str:
        return f"{self.gate} {self.file}::{self.section} {self.rule}"


@dataclass
class Section:
    title: str
    line: int
    has_content: bool = False
    prose: list[str] = field(default_factory=list)


@dataclass
class Page:
    titles: list[tuple[str, int]] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    unclosed: list[tuple[str, int]] = field(default_factory=list)
    blocks: list[documentation_usage.Block] = field(default_factory=list)
    source: list[str] = field(default_factory=list)


def heading_text(line: str) -> tuple[int, str] | None:
    """Accept only column-zero ATX headings, with optional closing hashes."""
    match = ATX.fullmatch(line)
    if match is None:
        return None
    title = re.sub(r"[ \t]+#+[ \t]*$", "", match[2]).strip()
    return len(match[1]), "" if re.fullmatch(r"#+", title) else title


def strip_comments(line: str, in_comment: bool) -> tuple[str, bool]:
    """Remove HTML comments outside code spans; preserve literal inline code."""
    if not in_comment:
        # Protect code spans from being mistaken for comment delimiters.
        spans = list(INLINE_CODE.finditer(line))
    else:
        spans = []
    result = []
    pos = 0
    while pos < len(line):
        if in_comment:
            end = line.find("-->", pos)
            if end < 0:
                return "".join(result), True
            pos = end + 3
            in_comment = False
            continue
        start = line.find("<!--", pos)
        if start < 0:
            result.append(line[pos:])
            break
        if any(span.start() <= start < span.end() for span in spans):
            span = next(span for span in spans if span.start() <= start < span.end())
            result.append(line[pos:span.end()])
            pos = span.end()
            continue
        result.append(line[pos:start])
        pos = start + 4
        in_comment = True
    return "".join(result), in_comment


def substantive(line: str) -> bool:
    """A minimal non-empty check, not an assessment of prose quality."""
    text = line.strip()
    if not text or PLACEHOLDER.fullmatch(text):
        return False
    # Horizontal rules, empty list markers and table separators are not content.
    if re.fullmatch(r"[\s|:\-*_]+", text) or re.fullmatch(r"(?:[-+*]|\d+[.)])\s*", text):
        return False
    return True


def meaningful(line: str) -> bool:
    """S4: prose of at least three words that is not a placeholder, a lone mark or HTML only."""
    text = line.strip()
    if not substantive(text) or PLACEHOLDER_START.match(text) or PLACEHOLDER_LEAD.match(text) or PLACEHOLDER_MARK.search(text):
        return False
    text = INLINE_CODE.sub(" ", text)  # inline code is code, not prose
    visible = re.sub(r"\]\([^)]*\)", "]", re.sub(r"<[^>]*>", " ", text))  # link targets and tags are not words
    return len(re.findall(r"[^\W\d_]+", visible)) >= MIN_WORDS


def parse_page(text: str) -> Page:
    """Scan the project's restricted Markdown source convention.

    Fences (including indented fences), comments and common raw HTML containers
    cannot supply headings or the required guide link. Indented code and quoted
    headings are not top-level headings. This is not a full CommonMark parser.
    """
    page = Page(source=text.splitlines())
    current: Section | None = None
    fence: tuple[str, int, int] | None = None
    block: documentation_usage.Block | None = None
    comment = False
    comment_line = 0
    raw: tuple[str, int, int] | None = None
    html = False
    indent = 0
    previous = ""
    in_list = False
    indented_code = False
    quoted = 0
    for number, line in enumerate(text.splitlines(), 1):
        before, previous = previous, line
        if html:
            html = bool(line.strip())
            continue
        quote = QUOTE.match(line)
        level = quote[0].count(">") if quote else 0
        if fence is not None and quoted and level < quoted:
            # A fence inside a blockquote ends with the blockquote (the level that holds it).
            fence = None
            if block is not None:
                page.blocks.append(block)
            block = None
        if fence is not None:
            char, length, _ = fence
            if quoted:
                line = line[re.match(rf"^(?:[ ]{{0,3}}>[ ]?){{{quoted}}}", line).end():]
            if re.fullmatch(rf"[ \t]*{re.escape(char)}{{{length},}}[ \t]*", line):
                fence = None
                if block is not None:
                    page.blocks.append(block)
                block = None
            else:
                if block is not None:
                    # CommonMark: remove up to the opening fence's indentation from each content line.
                    block[2].append(line[min(indent, len(line) - len(line.lstrip(" "))):])
            continue
        if raw is not None:
            tag, start, depth = raw
            # Markdown inside <details>, <div>...: its fences are fences (S3, shell restriction), never prose.
            match = FENCE.fullmatch(line) if tag.lower() not in LITERAL_RAW else None
            if match and (match[1][0] == "~" or "`" not in match[2]):
                fence, quoted = (match[1][0], len(match[1]), number), 0
                indent = len(line) - len(line.lstrip(" "))
                language = match[2].strip().split(maxsplit=1)
                marked = before.strip() == documentation_usage.EXAMPLE_MARKER
                block = (current.title if current else "<page>", language[0].lower() if language else "", [], marked)
                continue
            depth += len(re.findall(rf"<{tag}\b[^>]*>", line, re.I))
            depth -= len(re.findall(rf"</{tag}\s*>", line, re.I))
            raw = (tag, start, depth) if depth > 0 else None
            # Raw HTML is not evidence that a required section has content.
            continue
        was_comment = comment
        clean, comment = strip_comments(line, comment)
        if comment and not was_comment:
            comment_line = number
        # Opening a fence inside a comment is not a fence.
        # A fence inside a blockquote (``> ```bash``) is a fence too (S3, shell restriction).
        quoted = level if quote is not None and not comment and not was_comment else 0
        match = FENCE.fullmatch(clean[quote.end():] if quoted else clean)
        if match and not comment:
            token, info = match.groups()
            if token[0] == "~" or "`" not in info:
                fence = token[0], len(token), number
                body = clean[quote.end():] if quoted else clean
                indent = len(body) - len(body.lstrip(" "))
                language = info.strip().split(maxsplit=1)
                marked = before.strip() == documentation_usage.EXAMPLE_MARKER
                block = (current.title if current else "<page>", language[0].lower() if language else "", [], marked)
                continue
        match = RAW_BLOCK.match(clean)
        if match:
            tag = match[1]
            depth = len(re.findall(rf"<{tag}\b[^>]*>", clean, re.I))
            depth -= len(re.findall(rf"</{tag}\s*>", clean, re.I))
            if depth > 0:
                raw = tag, number, depth
            continue
        if not comment and HTML_BLOCK.match(clean):
            html = True
            continue
        # A required heading must start at column zero in the original source,
        # not become a heading after stripping a preceding comment.
        found = heading_text(clean) if line.startswith("#") and not was_comment else None
        if found is not None:
            level, title = found
            in_list = indented_code = False
            if level == 1:
                page.titles.append((title, number))
                current = None
            elif level == 2:
                current = Section(title, number)
                page.sections.append(current)
            continue
        # S4: a line indented by four spaces (or a tab) after a blank line, outside a list, is indented code.
        if not clean.strip():
            pass
        elif LIST_ITEM.match(clean):
            in_list = True
        elif not clean.startswith((" ", "\t")):
            in_list = False
        code = (not in_list and clean.strip() != "" and re.match(r"^(?: {4}|\t)", clean) is not None
                and (indented_code or not before.strip()))
        indented_code = code or (indented_code and not clean.strip())
        if current is not None and substantive(clean):
            current.has_content = current.has_content or (not code and meaningful(clean))
            # Require the navigational link in visible, non-code Markdown.
            if not clean.startswith(("    ", "\t", ">")):
                current.prose.append(INLINE_CODE.sub("", clean))
    if fence is not None:
        page.unclosed.append(("fence", fence[2]))
    if comment:
        page.unclosed.append(("comment", comment_line))
    if raw is not None:
        page.unclosed.append(("raw HTML container", raw[1]))
    return page


def local_figure(root: Path, line: str) -> bool:
    """Recognise a portable Markdown image pointing to a non-empty local asset.

    This is a path and markup check, not an image decoder or a scientific review.
    """
    match = FIGURE.fullmatch(line)
    if not match or not match[1].strip():
        return False
    try:
        target = unquote(match[2], errors="strict")
        if any(c in target for c in (":", "?", "#", "\\", "\x00")):
            return False
        relative = PurePosixPath(target)
        if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() not in IMAGE_SUFFIXES:
            return False
        asset = (root / relative).resolve()
        return asset.is_relative_to(root) and asset.is_file() and asset.stat().st_size > 0
    except (OSError, UnicodeError, ValueError, RuntimeError):
        return False


def check_page(file: str, page: Page, root: Path, register: dict | None = None,
               upcoming: list[str] | None = None) -> list[Issue]:
    """Check required sections once, in order, and with actual content."""
    gate, required = GATES[file], REQUIRED[file]
    issues: list[Issue] = []

    def add(section: str, rule: str, detail: str, size: int = 1) -> None:
        issues.append(Issue(gate, file, section, rule, size, detail))

    for kind, line in page.unclosed:
        add("<page>", f"unclosed-{kind}", f"line {line}: unclosed {kind}")
    if len(page.titles) != 1 or not page.titles[0][0]:
        add("<page>", "title", "Expected exactly one non-empty top-level # title.", max(1, len(page.titles) - 1))
    elif page.sections and page.titles[0][1] > page.sections[0].line:
        add("<page>", "title-order", "The title must precede all level-2 sections.")
    positions: list[int] = []
    for title in required:
        matches = [section for section in page.sections if section.title == title]
        if not matches:
            add(title, "missing-section", f"Missing required heading: ## {title}")
            continue
        positions.append(matches[0].line)
        if len(matches) > 1:
            add(title, "duplicate-section", f"Required heading occurs {len(matches)} times.", len(matches) - 1)
        if not any(section.has_content for section in matches):
            add(title, "empty-section", "Required section has no content (or only a placeholder).")
    if positions != sorted(positions):
        add("<page>", "section-order", "Required sections must occur in this order: " + "; ".join(required))
    # Supplemental level-2 sections are permitted after the essential sections.
    if positions:
        last = max(positions)
        extras: dict[str, list[int]] = {}
        for section in page.sections:
            if section.line < last and section.title not in required:
                extras.setdefault(section.title, []).append(section.line)
        for title, lines in extras.items():
            add(title, "extra-section", f"line {lines[0]}: move optional level-2 sections after the essential sections or use a subsection.", len(lines))
    if file == README:
        applications = [section for section in page.sections if section.title == APPLICATIONS]
        if applications and not any(local_figure(root, line) for s in applications for line in s.prose):
            add(APPLICATIONS, "figure", "Include a standalone Markdown image with descriptive alt text and a non-empty local image file inside the repository.")
        if applications and not any(meaningful(line) and not FIGURE.fullmatch(line)
                                    for s in applications for line in s.prose):
            add(APPLICATIONS, "application-text", "Explain the scientific applications in text as well as a figure.")
        started = [section for section in page.sections if section.title == "Get started"]
        if started and not any(GUIDE_LINK.search(line) for s in started for line in s.prose):
            add("Get started", "guide-link", "Link directly to docs/usage.md with [link text](docs/usage.md).")
        documentation = [section for section in page.sections if section.title == "Documentation"]
        if documentation and (root / ADVANCED).is_file() and not any(
                ADVANCED_LINK.search(line) for s in documentation for line in s.prose):
            add("Documentation", "advanced-index", f"Link the advanced index with [link text]({ADVANCED}).")
    unlabelled: dict[str, int] = {}
    for block in page.blocks:
        if not block[1]:
            unlabelled[block[0]] = unlabelled.get(block[0], 0) + 1
    for section, count in sorted(unlabelled.items()):
        add(section, "unlabelled-fence", f"{count} fence(s) without a language label: label every fence (python, bash, toml, text...).", count)
    for section, problems in sorted(link_problems(root, root / file, page).items()):
        add(section, "broken-link", "; ".join(problems), len(problems))
    prose: dict[str, list[str]] = {}
    for section in page.sections:
        prose.setdefault(section.title, []).extend(section.prose)
    for section, rule, detail, size in documentation_usage.content_findings(root, file, page.blocks, prose, register,
                                                                       page.source, upcoming):
        add(section, rule, detail, size)
    return issues


def link_problems(root: Path, path: Path, page: Page) -> dict[str, list[str]]:
    """S5: every relative link and image of the page resolves, anchors included (``doc_links``, as check_doc_links)."""
    found: dict[str, list[str]] = {}
    cache: dict = {}
    for number, line in doc_links.lines(path):
        text = doc_links.CODE_SPAN.sub("", line)
        for raw in doc_links.targets(text, images=True):
            problem = doc_links.resolve(root, path, raw, cache)
            if problem is not None:
                owner = [s.title for s in page.sections if s.line <= number]
                found.setdefault(owner[-1] if owner else "<page>", []).append(f"line {number}: {problem}")
    return found


def findings(root: Path) -> list[Issue]:
    """Check both fixed paths; missing/unreadable files are reported, never skipped."""
    root = root.resolve()
    issues: list[Issue] = []
    register, problems = documentation_usage.read_register(root)
    for detail in problems:
        issues.append(Issue("D2", documentation_usage.REGISTER, "[documentation]", "register", 1, detail))
    for detail in documentation_usage.protected_anchors(root, register):
        issues.append(Issue("D2", documentation_usage.REGISTER, "[documentation]", "protected-anchor", 1, detail))
    pages: dict[str, Page] = {}
    for name in REQUIRED:
        path = root / name
        try:
            if not path.resolve().is_relative_to(root):
                raise OSError("path escapes the brick root")
            text = path.read_text(encoding="utf-8-sig")  # a BOM is valid UTF-8
        except (OSError, UnicodeError, RuntimeError) as exc:
            issues.append(Issue(GATES[name], name, "<page>", "unreadable", 1, str(exc)))
            continue
        pages[name] = parse_page(text)
    # S1: an upcoming release is marked only in the guide's Installation, for both pages.
    upcoming = [line for s in pages[GUIDE].sections if s.title == "Installation" for line in s.prose] if GUIDE in pages else []
    for name, page in pages.items():
        issues.extend(check_page(name, page, root, register, upcoming))
    # Same stable issue key convention as G2; no line numbers in keys.
    unique: dict[str, Issue] = {}
    for issue in issues:
        if issue.key not in unique or issue.size > unique[issue.key].size:
            unique[issue.key] = issue
    return sorted(unique.values(), key=lambda issue: issue.key)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd(), help="brick root (default: working directory)")
    parser.add_argument("--audit", action="store_true", help="check a brick whose register has not opted in")
    args = parser.parse_args(argv)
    register, problems = documentation_usage.read_register(args.root.resolve())
    if not args.audit and not problems and not documentation_usage.adopted(register):
        print("Documentation gates D1/D2 inactive: the brick's tools/gates_register.toml has no "
              "[documentation] adopted = true (ADR 0016 S10). Use --audit to check it anyway.")
        return 0
    issues = findings(args.root)
    for issue in issues:
        print(f"{issue.key}: {issue.detail}")
    if issues:
        print(f"Documentation draft gate: {len(issues)} finding(s).")
        return 1
    print("Documentation draft gate: D1/D2 passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
