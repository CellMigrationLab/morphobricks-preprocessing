"""Assemble the changelog fragments of ``changelog.d/`` into CHANGELOG.md (standard library only).

A pull request adds ``changelog.d/<branch-or-PR>.<added|changed|fixed|removed>.md``, never
edits CHANGELOG.md, so concurrent pull requests do not conflict there. At a release::

    python tools/changelog.py assemble 0.11.2 2026-12-21

writes a ``## v0.11.2 (2026-12-21)`` section with ``### Added``, ``### Changed``, ``### Fixed``
and ``### Removed`` (each only when it has fragments; fragments in name order), above the
newest released section (below an ``## Unreleased`` section, which is kept), and deletes the
fragments. ``python tools/changelog.py check`` lists the fragments and refuses a misnamed one.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KINDS = ("added", "changed", "fixed", "removed")
FRAGMENT = re.compile(r"(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)\.(?P<kind>[a-z]+)\.md")
RELEASED = re.compile(r"^## v\d", re.MULTILINE)


def fragments(folder: Path) -> dict[str, list[Path]]:
    """Return the fragments by kind, in name order; raise ValueError for a misnamed file."""
    found: dict[str, list[Path]] = {kind: [] for kind in KINDS}
    for path in sorted(folder.iterdir()):
        if path.name == "README.md" or path.name.startswith("."):
            continue
        match = FRAGMENT.fullmatch(path.name)
        if not path.is_file() or match is None or match["kind"] not in KINDS:
            raise ValueError(f"{path.name}: a fragment is <branch-or-PR>.<{'|'.join(KINDS)}>.md")
        found[match["kind"]].append(path)
    return found


def section(version: str, date: str, found: dict[str, list[Path]]) -> str:
    """Return the release section the fragments make."""
    parts = [f"## v{version.removeprefix('v')} ({date})\n"]
    for kind in KINDS:
        if found[kind]:
            entries = [path.read_text(encoding="utf-8").strip() for path in found[kind]]
            parts.append(f"### {kind.capitalize()}\n\n" + "\n".join(entries) + "\n")
    return "\n".join(parts) + "\n"


def assemble(changelog: Path, folder: Path, version: str, date: str) -> str:
    """Write the fragments into ``changelog`` as a release section, delete them, return it."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError(f"the date is YYYY-MM-DD, got {date!r}")
    found = fragments(folder)
    if not any(found.values()):
        raise ValueError(f"no fragments in {folder}")
    text = changelog.read_text(encoding="utf-8")
    new = section(version, date, found)
    if f"## v{version.removeprefix('v')} (" in text:
        raise ValueError(f"{changelog.name} already has a v{version} section")
    first = RELEASED.search(text)
    at = len(text) if first is None else first.start()
    head = text[:at] if text[:at].endswith("\n\n") or not at else text[:at].rstrip("\n") + "\n\n"
    changelog.write_text(head + new + text[at:], encoding="utf-8")
    for paths in found.values():
        for path in paths:
            path.unlink()
    return new


def main(argv: list[str] | None = None) -> int:
    """Run the ``assemble`` or ``check`` command; return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("assemble", help="merge the fragments into CHANGELOG.md")
    run.add_argument("version")
    run.add_argument("date", help="YYYY-MM-DD")
    commands.add_parser("check", help="list the fragments, refusing a misnamed one")
    args = parser.parse_args(argv)
    folder, changelog = ROOT / "changelog.d", ROOT / "CHANGELOG.md"
    try:
        if args.command == "check":
            for kind, paths in fragments(folder).items():
                for path in paths:
                    print(f"{kind}: {path.name}")
        else:
            print(assemble(changelog, folder, args.version, args.date), end="")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
