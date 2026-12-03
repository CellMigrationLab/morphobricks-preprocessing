"""Rewrite run manifest data as an older version wrote it (before Spec ADR 0010, version 7)."""

from __future__ import annotations

VOLUME_KEYS = (
    "shape",
    "z_count",
    "t_count",
    "c_count",
    "image_kind",
    "plane_statistics",
    "statistics_rows",
)


def as_version_6(data: dict) -> dict:
    """Return manifest data as version 6 records it: no volume fields, the older size codec.

    Each entry's ``plane_count`` becomes its rows in the table (version 6's meaning), its
    ``pixel_sizes`` lose ``reason`` and write a null source for ``unknown``; ``checks`` and
    ``statistics_artifacts`` are removed.
    """
    data["manifest_version"] = "6"
    for key in ("checks", "statistics_artifacts", "z_handling"):
        data.pop(key, None)
    for entry in data["files"]:
        entry["plane_count"] = entry.get("statistics_rows", entry["plane_count"])
        for key in VOLUME_KEYS:
            entry.pop(key, None)
        for size in entry["pixel_sizes"]:
            size.pop("reason", None)
            if size["source"] == "unknown":
                size["source"] = None
    return data
