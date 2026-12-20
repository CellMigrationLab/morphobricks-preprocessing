"""``tools/changelog.py``: fragments of changelog.d/ assembled into a release section."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "changelog_tool", Path(__file__).resolve().parents[1] / "tools" / "changelog.py"
)
changelog_tool = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(changelog_tool)


def _tree(tmp_path):
    folder = tmp_path / "changelog.d"
    folder.mkdir()
    (folder / "README.md").write_text("# fragments\n", encoding="utf-8")
    log = tmp_path / "CHANGELOG.md"
    log.write_text("# Changelog\n\nIntro.\n\n## v1.0.0 (2026-01-01)\n\n- old\n", encoding="utf-8")
    return folder, log


def test_fragments_become_a_release_section_above_the_last_and_are_deleted(tmp_path):
    folder, log = _tree(tmp_path)
    (folder / "b.fixed.md").write_text("- fix b\n", encoding="utf-8")
    (folder / "a.fixed.md").write_text("- fix a\n", encoding="utf-8")
    (folder / "c.added.md").write_text("- add c\n", encoding="utf-8")
    changelog_tool.assemble(log, folder, "1.0.1", "2026-12-21")
    assert log.read_text(encoding="utf-8") == (
        "# Changelog\n\nIntro.\n\n## v1.0.1 (2026-12-21)\n\n### Added\n\n- add c\n\n"
        "### Fixed\n\n- fix a\n- fix b\n\n## v1.0.0 (2026-01-01)\n\n- old\n"
    )
    assert [p.name for p in folder.iterdir()] == ["README.md"]


@pytest.mark.parametrize("name", ["x.fixes.md", "x.md", "x.fixed.txt"])
def test_a_misnamed_fragment_is_refused_and_nothing_written(tmp_path, name):
    folder, log = _tree(tmp_path)
    before = log.read_text(encoding="utf-8")
    (folder / name).write_text("- x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="a fragment is"):
        changelog_tool.assemble(log, folder, "1.0.1", "2026-12-21")
    assert log.read_text(encoding="utf-8") == before and (folder / name).exists()


def test_the_repository_fragments_are_well_named():
    folder = Path(__file__).resolve().parents[1] / "changelog.d"
    changelog_tool.fragments(folder)  # raises for a misnamed one
