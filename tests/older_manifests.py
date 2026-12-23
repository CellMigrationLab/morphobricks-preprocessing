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


def as_version_7(data: dict) -> dict:
    """Return version 8 manifest data as version 7 recorded it: no mask's content SHA-256."""
    data["manifest_version"] = "7"
    for mask in (data.get("masks") or {}).get("files", ()):
        mask.pop("content_sha256", None)
    return data


def as_version_6(data: dict) -> dict:
    """Return version 8 manifest data as version 6 recorded the same run of plane images.

    Without the keys of versions 8 and 7, and with the older size codec: a null source where nothing
    gives a size, and no ``reason``. ``plane_count`` was the image's rows, the same number.
    """
    as_version_7(data)["manifest_version"] = "6"
    for key in RUN_KEYS:
        data.pop(key)
    for entry in data["files"]:
        for key in ENTRY_KEYS:
            entry.pop(key)
        for size in entry["pixel_sizes"]:
            size.pop("reason")
            size["source"] = None if size["source"] == "unknown" else size["source"]
    return data
