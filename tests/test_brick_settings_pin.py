"""The vendored brick-settings module (Spec ADR 0011) is the pinned copy, byte for byte.

Copy this file to the brick's ``tests/`` and set ``PACKAGE``. Regenerate the copy with the
Spec's ``tools/vendor_settings.py``; never edit ``_brick_settings.py`` by hand. CI may also run
``python spec/tools/vendor_settings.py --into . --package <pkg> --check`` against the Spec.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

PACKAGE = "morphobricks_preprocessing"
"""The brick's package name under ``src/``."""
ROOT = Path(__file__).resolve().parents[1] / "src" / PACKAGE


def _pin() -> dict[str, str]:
    """Return the ``key = "value"`` lines of ``_brick_settings.PIN``."""
    text = (ROOT / "_brick_settings.PIN").read_text(encoding="utf-8")
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#")
    return {key.strip(): value.strip().strip('"') for key, value in pairs}


def test_the_vendored_settings_module_is_the_pinned_copy() -> None:
    """Any changed byte fails; line endings are compared as committed (LF)."""
    data = (ROOT / "_brick_settings.py").read_bytes().replace(b"\r\n", b"\n")
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    pin = _pin()
    assert len(pin["commit"]) == 40, "the PIN must record the full Spec commit SHA"
    assert blob == pin["blob"], "_brick_settings.py differs from its pin: re-vendor, never edit"
