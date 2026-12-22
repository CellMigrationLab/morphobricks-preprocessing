"""The vendored changelog tool is the pinned copy, and this brick's fragments are well named.

Copy this file to the brick's ``tests/`` unchanged. Regenerate ``tools/changelog.py`` with the
Spec's ``tools/vendor_changelog.py``; never edit it by hand (fix the Spec, then re-pin). The
tool's behaviour is tested once, in the Spec (``tools/test_changelog.py``); this brick's part is
its ``[tool.morphobricks.changelog]`` table in ``pyproject.toml``. CI may also run
``python spec/tools/vendor_changelog.py --into . --check`` against the Spec.
"""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "changelog.py"


def _pin() -> dict[str, str]:
    """Return the ``key = "value"`` lines of ``tools/changelog.PIN``."""
    text = (ROOT / "tools" / "changelog.PIN").read_text(encoding="utf-8")
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#")
    return {key.strip(): value.strip().strip('"') for key, value in pairs}


def test_the_vendored_changelog_tool_is_the_pinned_copy() -> None:
    """Any changed byte fails; line endings are compared as committed (LF)."""
    data = TOOL.read_bytes().replace(b"\r\n", b"\n")
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    pin = _pin()
    assert len(pin["commit"]) == 40, "the PIN must record the full Spec commit SHA"
    assert blob == pin["blob"], "tools/changelog.py differs from its pin: re-vendor, never edit"


def test_the_configuration_and_the_fragments_are_accepted() -> None:
    """The brick's table loads and every file in its fragment folder is a well-named fragment."""
    spec = importlib.util.spec_from_file_location("brick_changelog_tool", TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    tool.check(ROOT)  # raises ValueError for a bad table or a misnamed or empty fragment
