"""Rewrite run manifest data as an older version wrote it (before Spec ADR 0009 and ADR 0010)."""

from __future__ import annotations

RUN_KEYS = ("consumer_check", "checks", "statistics_artifacts", "z_handling", "small_copies")
ENTRY_KEYS = (
    "shape",
    "z_count",
    "t_count",
    "c_count",
    "image_kind",
    "plane_statistics",
    "statistics_rows",
)


def as_version_6(data: dict) -> dict:
    """Return version 7 manifest data as version 6 recorded the same run of plane images.

    Without version 7's keys, and with the older size codec: a null source where nothing gives
    a size, and no ``reason``. ``plane_count`` was the image's rows, the same number.
    """
    data["manifest_version"] = "6"
    for key in RUN_KEYS:
        data.pop(key)
    for entry in data["files"]:
        for key in ENTRY_KEYS:
            entry.pop(key)
        for size in entry["pixel_sizes"]:
            size.pop("reason")
            size["source"] = None if size["source"] == "unknown" else size["source"]
    return data
