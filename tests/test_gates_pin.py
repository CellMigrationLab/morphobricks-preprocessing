"""The vendored ADR 0014 gates (``tools/gates/``) are the pinned copy, byte for byte.

Copy this file to the brick's ``tests/``. Regenerate the copy with the Spec's
``tools/vendor_gates.py``; never edit ``tools/gates/`` by hand (fix the Spec, then re-pin).
CI may also run ``python spec/tools/vendor_gates.py --into . --check`` against the Spec.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "tools"


def _pin() -> dict[str, str]:
    """Return the ``key = "value"`` lines of ``tools/gates.PIN``."""
    text = (ROOT / "gates.PIN").read_text(encoding="utf-8")
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#")
    return {key.strip(): value.strip().strip('"') for key, value in pairs}


def _tree_id(folder: Path) -> str | None:
    """Return the git tree ID of ``folder`` (plain files, ``__pycache__`` ignored, CRLF read as LF).

    A folder with no file (empty, or holding only ``__pycache__``) has no tree, as in git: None.
    """
    entries = []
    for path in folder.iterdir():
        if path.name == "__pycache__":
            continue
        if path.is_dir():
            inner = _tree_id(path)
            if inner is not None:
                name = path.name.encode()
                entries.append((name + b"/", b"40000 " + name, bytes.fromhex(inner)))
        else:
            data = path.read_bytes().replace(b"\r\n", b"\n")
            blob = hashlib.sha1(b"blob %d\0" % len(data) + data).digest()
            entries.append((path.name.encode(), b"100644 " + path.name.encode(), blob))
    if not entries:
        return None
    body = b"".join(head + b"\0" + sha for _, head, sha in sorted(entries))
    return hashlib.sha1(b"tree %d\0" % len(body) + body).hexdigest()


def test_the_vendored_gates_are_the_pinned_copy() -> None:
    """Any changed, added or missing byte fails."""
    pin = _pin()
    assert len(pin["commit"]) == 40, "the PIN must record the full Spec commit SHA"
    tree = _tree_id(ROOT / "gates")
    assert tree == pin["tree"], "tools/gates/ differs from its pin: re-vendor, never edit"
