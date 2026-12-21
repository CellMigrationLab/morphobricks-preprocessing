#!/usr/bin/env python3
"""Assemble the changelog fragments of ``changelog.d/`` into CHANGELOG.md (standard library only).

Owned by MorphoBricks-Spec and vendored into each brick as ``tools/changelog.py`` by the Spec's
``tools/vendor_changelog.py``, pinned in ``tools/changelog.PIN``. Never edit a brick's copy:
fix the Spec, then re-vendor. What differs between bricks is configuration, in the brick's
``pyproject.toml``::

    [tool.morphobricks.changelog]
    heading = "## v{version} ({date})"   # the release heading; {version} and {date} only
    date_format = "%Y-%m-%d"             # strftime; %-d and %-m mean no leading zero
    file = "CHANGELOG.md"
    dir = "changelog.d"
    kinds = ["added", "changed", "fixed", "removed"]   # optional; their order in a section
    tag_suffix = ""                      # optional; text appended to the heading

Every key is optional; the values above are the defaults. An unknown key is refused.

A pull request adds ``changelog.d/<branch-or-PR>.<kind>.md`` and never edits CHANGELOG.md, so
concurrent pull requests do not conflict there. The release pull request runs::

    python tools/changelog.py assemble 0.11.2 2026-12-21 [--intro "Patch release: ..."]

which writes the release section (the heading, the optional intro paragraph, then one
``### <Kind>`` subsection per kind that has fragments, fragments in name order) above the newest
released section, below an ``## Unreleased`` section, which is kept, and deletes the fragments.
``python tools/changelog.py check`` lists the fragments and refuses a misnamed or empty one.
Exit codes: 0 success, 1 refused (the message says why), 2 usage error.
"""

from __future__ import annotations

import argparse
import datetime
import re
import string
import sys
import tomllib
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
"""The repository root: the vendored file sits in ``<root>/tools/``."""
KINDS = ("added", "changed", "fixed", "removed")
FRAGMENT = re.compile(r"(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)\.(?P<kind>[a-z]+)\.md")
RELEASED = re.compile(r"^## \[?v?\d", re.MULTILINE)
"""A released section's heading, whatever the brick's format; ``## Unreleased`` is not one."""
VERSION = re.compile(r"\d[0-9A-Za-z.+-]*")
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
NEW_FILE = "# Changelog\n\n"


class Config(NamedTuple):
    """A brick's ``[tool.morphobricks.changelog]`` table, defaults filled in."""

    heading: str = "## v{version} ({date})"
    date_format: str = "%Y-%m-%d"
    file: str = "CHANGELOG.md"
    dir: str = "changelog.d"
    kinds: tuple[str, ...] = KINDS
    tag_suffix: str = ""


def load_config(root: Path) -> Config:
    """Return the configuration in ``root/pyproject.toml`` (defaults without one); validate it."""
    path = root / "pyproject.toml"
    table = {}
    if path.is_file():
        with path.open("rb") as handle:
            tool = tomllib.load(handle).get("tool", {})
        table = tool.get("morphobricks", {}).get("changelog", {})
    unknown = sorted(set(table) - set(Config._fields))
    if unknown:
        raise ValueError(f"[tool.morphobricks.changelog] has unknown keys: {', '.join(unknown)}")
    if "kinds" in table:
        if not isinstance(table["kinds"], list):
            raise ValueError("[tool.morphobricks.changelog] kinds must be a list")
        table = {**table, "kinds": tuple(table["kinds"])}
    config = Config(**table)
    _validate(config)
    return config


def _validate(config: Config) -> None:
    """Raise ValueError for a configuration the tool cannot apply."""
    for key in ("heading", "date_format", "file", "dir", "tag_suffix"):
        if not isinstance(getattr(config, key), str):
            raise ValueError(f"[tool.morphobricks.changelog] {key} must be a string")
    fields = {field for _, field, _, _ in string.Formatter().parse(config.heading) if field}
    if not config.heading.startswith("## ") or "{version}" not in config.heading:
        raise ValueError("the heading starts with '## ' and holds {version}")
    if fields - {"version", "date"}:
        raise ValueError(f"the heading may use {{version}} and {{date}} only, not {sorted(fields)}")
    kinds = config.kinds
    if not kinds or len(set(kinds)) != len(kinds) or not all(
        isinstance(kind, str) and re.fullmatch(r"[a-z]+", kind) for kind in kinds
    ):
        raise ValueError("kinds is a non-empty list of distinct lower-case words")


def format_date(date: str, date_format: str) -> str:
    """Return the ``YYYY-MM-DD`` date in ``date_format``, the same on every platform and locale."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError(f"the date is YYYY-MM-DD, got {date!r}")
    day = datetime.date.fromisoformat(date)
    month = MONTHS[day.month - 1]
    own = {"%-d": str(day.day), "%-m": str(day.month), "%B": month, "%b": month[:3]}
    parts = re.split(r"(%-?.)", date_format)
    return "".join(own.get(part) or (day.strftime(part) if part else "") for part in parts)


def fragments(folder: Path, kinds: tuple[str, ...] = KINDS) -> dict[str, list[Path]]:
    """Return the fragments by kind, in name order; raise ValueError for a misnamed or empty one."""
    if not folder.is_dir():
        raise ValueError(f"no fragment folder {folder}")
    found: dict[str, list[Path]] = {kind: [] for kind in kinds}
    for path in sorted(folder.iterdir()):
        if path.name == "README.md" or path.name.startswith("."):
            continue
        match = FRAGMENT.fullmatch(path.name)
        if not path.is_file() or match is None or match["kind"] not in kinds:
            raise ValueError(f"{path.name}: a fragment is <branch-or-PR>.<{'|'.join(kinds)}>.md")
        if not path.read_text(encoding="utf-8").strip():
            raise ValueError(f"{path.name}: the fragment is empty")
        found[match["kind"]].append(path)
    return found


def section(
    version: str, date: str, found: dict[str, list[Path]], config: Config, intro: str = ""
) -> str:
    """Return the release section the fragments make."""
    heading = config.heading.format(version=version, date=format_date(date, config.date_format))
    parts = [heading + config.tag_suffix + "\n"]
    if intro.strip():
        parts.append(intro.strip() + "\n")
    for kind in config.kinds:
        if found[kind]:
            entries = [path.read_text(encoding="utf-8").strip() for path in found[kind]]
            parts.append(f"### {kind.capitalize()}\n\n" + "\n".join(entries) + "\n")
    return "\n".join(parts) + "\n"


def assemble(root: Path, version: str, date: str, intro: str = "") -> str:
    """Write the fragments into the changelog as a release section, delete them, return it."""
    config = load_config(root)
    version = version.removeprefix("v")
    if not VERSION.fullmatch(version):
        raise ValueError(f"the version starts with a digit, got {version!r}")
    folder, changelog = root / config.dir, root / config.file
    found = fragments(folder, config.kinds)
    if not any(found.values()):
        raise ValueError(f"no fragments in {folder}")
    text = changelog.read_text(encoding="utf-8") if changelog.exists() else NEW_FILE
    if re.search(rf"^## \[?v?{re.escape(version)}(?![\w.+-])", text, re.MULTILINE):
        raise ValueError(f"{changelog.name} already has a {version} section")
    new = section(version, date, found, config, intro)
    first = RELEASED.search(text)
    at = len(text) if first is None else first.start()
    head = text[:at] if text[:at].endswith("\n\n") or not at else text[:at].rstrip("\n") + "\n\n"
    changelog.write_text(head + new + text[at:], encoding="utf-8")
    for paths in found.values():
        for path in paths:
            path.unlink()
    return new


def check(root: Path) -> list[str]:
    """Return one ``kind: name`` line per fragment; raise ValueError for a refused one."""
    config = load_config(root)
    found = fragments(root / config.dir, config.kinds)
    return [f"{kind}: {path.name}" for kind, paths in found.items() for path in paths]


def main(argv: list[str] | None = None) -> int:
    """Run the ``assemble`` or ``check`` command; return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository root")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("assemble", help="merge the fragments into the changelog")
    run.add_argument("version")
    run.add_argument("date", help="YYYY-MM-DD")
    intro = run.add_mutually_exclusive_group()
    intro.add_argument("--intro", default="", help="a paragraph under the heading")
    intro.add_argument("--intro-file", type=Path, help="a file holding that paragraph")
    commands.add_parser("check", help="list the fragments, refusing a misnamed or empty one")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            lines = check(args.root)
            print("\n".join(lines) if lines else "no fragments")
        else:
            text = args.intro_file.read_text(encoding="utf-8") if args.intro_file else args.intro
            print(assemble(args.root, args.version, args.date, text), end="")
    except (ValueError, OSError, tomllib.TOMLDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
