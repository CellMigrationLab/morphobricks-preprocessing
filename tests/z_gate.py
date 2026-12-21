"""The test-only opening of the Z-stack gate (Z2; plan §11 A1: no public bypass).

``z_stack_not_supported`` refuses every Z-stack at the header check and the axis review until
step Z3. These tests run the real reader and writer on volumes behind that gate by silencing the
two places that report it, for the test only.
"""

from __future__ import annotations

from morphobricks_preprocessing import axis_review, metadata


def open_gate(monkeypatch):
    """Let the run reach the volumes, as it will once Z3 removes ``z_stack_not_supported``."""
    monkeypatch.setattr(metadata, "z_stack_issues", lambda *args, **kwargs: [])
    monkeypatch.setattr(axis_review, "z_stack_issues", lambda *args, **kwargs: [])
