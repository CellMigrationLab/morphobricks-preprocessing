"""The vendored text scan is the pinned copy, and no module gains a sentence outside the text bank.

Copy this file to the brick's ``tests/`` unchanged. Regenerate ``tools/text_outside_bank.py`` with
the Spec's ``tools/vendor_changelog.py --tool text_outside_bank``; never edit it by hand (fix the
Spec, then re-pin). The tool's behaviour is tested once, in the Spec
(``tools/test_text_outside_bank.py``); this brick's part is its ``[tool.morphobricks.text-bank]``
table in ``pyproject.toml`` and its baseline. CI may also run
``python spec/tools/vendor_changelog.py --tool text_outside_bank --into . --check``.
"""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "text_outside_bank.py"


def _pin() -> dict[str, str]:
    """Return the ``key = "value"`` lines of ``tools/text_outside_bank.PIN``."""
    text = TOOL.with_suffix(".PIN").read_text(encoding="utf-8")
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#")
    return {key.strip(): value.strip().strip('"') for key, value in pairs}


def test_the_vendored_text_scan_is_the_pinned_copy() -> None:
    """Any changed byte fails; line endings are compared as committed (LF)."""
    data = TOOL.read_bytes().replace(b"\r\n", b"\n")
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    pin = _pin()
    assert len(pin["commit"]) == 40, "the PIN must record the full Spec commit SHA"
    assert blob == pin["blob"], f"tools/{TOOL.name} differs from its pin: re-vendor, never edit"


def test_no_module_gains_a_sentence_outside_the_text_bank() -> None:
    """New text goes to the text bank; after moving some, record the lower number."""
    spec = importlib.util.spec_from_file_location("brick_text_scan", TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    problems = tool.check(ROOT)
    assert not problems, "\n".join(problems)
