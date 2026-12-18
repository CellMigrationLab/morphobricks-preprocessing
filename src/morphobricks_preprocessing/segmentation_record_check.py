"""The checks of a segmentation record as read or written (contract §15.5).

Split from :mod:`.segmentation_record`, which re-exports its public names: the record's
versions and closed lists, its refusal (:class:`SegmentationError`) and the strict checks of a
record, a batch, a model and an image entry, and of a mask type's name. Nothing is repaired or
defaulted; a version this release does not read is refused.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .discovery import IdentityError, check_identity_text
from .name_issues import is_nfc

RECORD_VERSION = 2
"""The version of the record this module writes (with ``purpose``, Spec ADR 0015 I3)."""
READ_VERSIONS = (1, 2)
"""The versions it reads: version 1 has no ``purpose``."""
PURPOSES = ("cells", "nuclei")
"""A Cellpose batch's ``purpose``: of Spec ADR 0015 I3's closed list, the two it makes."""
DEVICES = ("cuda", "cpu", "mps")
"""The device the tool ran on, always stated (no silent fallback)."""
STATUSES = ("written", "skipped", "failed")
"""What happened to one image."""
_SHA256 = re.compile(r"[0-9a-f]{64}")


class SegmentationError(ValueError):
    """A segmentation hand-off or record that is refused; the message says what to do."""


_KEYS = frozenset({"record_version", "mask_type", "batches"})
_BATCH_KEYS = frozenset(
    {
        "batch_id",
        "tool",
        "tool_version",
        "model",
        "parameters",
        "channel_ids",
        "device",
        "run_folder",
        "run_manifest_sha256",
        "images",
    }
)
_BATCH_KEYS_V2 = _BATCH_KEYS | {"purpose"}
_MODEL_KEYS = frozenset({"name", "file", "sha256"})
_IMAGE_KEYS = frozenset({"image", "status", "message", "mask_sha256"})


def check_record_data(data: object) -> dict[str, Any]:
    """Return ``data`` if it is a record of a version this reads, else refuse (module docstring)."""
    if not isinstance(data, dict):
        raise SegmentationError("The segmentation record is not a JSON object.")
    version = data.get("record_version")
    if version not in READ_VERSIONS or isinstance(version, bool):
        raise SegmentationError(
            f"The segmentation record has version {version!r}; this release reads versions "
            f"{' and '.join(map(str, READ_VERSIONS))} only. Segment again with this release, "
            "or use the release that wrote it."
        )
    _keys(data, _KEYS, "the record")
    check_mask_type(data["mask_type"])
    if not isinstance(data["batches"], (list, tuple)):
        raise SegmentationError("batches must be a list.")
    for batch in data["batches"]:
        check_batch(batch, version)
    ids = [b["batch_id"] for b in data["batches"]]
    if len(set(ids)) != len(ids):
        raise SegmentationError("The record names a batch ID twice.")
    return data


def check_batch(data: object, version: int = RECORD_VERSION) -> dict[str, Any]:
    """Return ``data`` if it is a valid batch of a record ``version``, else refuse."""
    data = _keys(data, _BATCH_KEYS if version == 1 else _BATCH_KEYS_V2, "a batch")
    if data.get("purpose") is not None and data["purpose"] not in PURPOSES:
        raise SegmentationError(
            f"purpose must be one of {', '.join(PURPOSES)} or null, not {data['purpose']!r}."
        )
    for key in ("batch_id", "tool", "tool_version", "run_folder"):
        _text(data[key], key)
    _hash(data["run_manifest_sha256"], "run_manifest_sha256")
    if data["device"] not in DEVICES:
        raise SegmentationError(
            f"device must be one of {', '.join(DEVICES)}, not {data['device']!r}."
        )
    if not isinstance(data["parameters"], dict):
        raise SegmentationError("parameters must be a JSON object.")
    try:
        json.dumps(data["parameters"], allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise SegmentationError(f"parameters must be plain JSON values ({exc}).") from None
    _model(data["model"])
    ids = data["channel_ids"]
    if not isinstance(ids, (list, tuple)) or not ids:
        raise SegmentationError("channel_ids must list at least one channel ID.")
    for channel_id in ids:
        _text(channel_id, "a channel ID")
    if len(set(ids)) != len(ids):
        raise SegmentationError("channel_ids names a channel twice.")
    if not isinstance(data["images"], (list, tuple)):
        raise SegmentationError("images must be a list.")
    for entry in data["images"]:
        _image(entry)
    seen: set[str] = set()
    repeated: set[str] = set()
    for entry in data["images"]:
        (repeated if entry["image"] in seen else seen).add(entry["image"])
    twice = sorted(repeated)
    if twice:
        raise SegmentationError(
            f"The batch {data['batch_id']!r} has more than one entry for {', '.join(twice)}; "
            "an image has one status in a batch."
        )
    return data


def _keys(data: object, expected: frozenset[str], what: str) -> dict[str, Any]:
    """Return ``data`` if it is an object with exactly the ``expected`` keys, else refuse."""
    if not isinstance(data, dict):
        raise SegmentationError(f"{what} must be a JSON object.")
    missing, extra = sorted(expected - data.keys()), sorted(data.keys() - expected)
    if missing or extra:
        found = [f"missing {', '.join(missing)}"] * bool(missing)
        found += [f"unknown {', '.join(map(str, extra))}"] * bool(extra)
        raise SegmentationError(f"{what} has the wrong keys: {'; '.join(found)}.")
    return data


def _text(value: object, what: str) -> None:
    """Refuse anything but a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise SegmentationError(f"{what} must be a non-empty text, not {value!r}.")


def _hash(value: object, what: str) -> None:
    """Refuse anything but 64 lowercase hexadecimal characters."""
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise SegmentationError(f"{what} must be a SHA-256 (64 lowercase hexadecimal digits).")


def _model(model: object) -> None:
    """Refuse a model entry without a name and a SHA-256 (a file or None)."""
    model = _keys(model, _MODEL_KEYS, "model")
    _text(model["name"], "the model name")
    _hash(model["sha256"], "the model sha256")
    if model["file"] is not None:
        _text(model["file"], "the model file")


def _image(entry: object) -> None:
    """Refuse an entry with an unknown status, a failure without a message, or a bad hash."""
    entry = _keys(entry, _IMAGE_KEYS, "an image entry")
    _text(entry["image"], "the image path")
    if entry["status"] not in STATUSES:
        raise SegmentationError(
            f"status must be one of {', '.join(STATUSES)}, not {entry['status']!r}."
        )
    if not isinstance(entry["message"], str):
        raise SegmentationError("an image entry's message must be a text.")
    if entry["status"] == "failed" and not entry["message"].strip():
        raise SegmentationError(f"{entry['image']} failed without a message; say why.")
    if entry["status"] == "written":
        _hash(entry["mask_sha256"], f"the mask_sha256 of {entry['image']}")
    elif entry["mask_sha256"] is not None:
        raise SegmentationError(
            f"{entry['image']} is {entry['status']}, so it has no mask_sha256 of its own."
        )


def check_mask_type(mask_type: str) -> None:
    """Refuse a mask type that preprocessing would refuse, or that is not one folder name.

    The rules are the ones the masks step applies to a discovered type: text with no leading
    or trailing whitespace that does not read as a missing value in tables (``NA``, ``nan``,
    ...) (:func:`.discovery.check_identity_text`), in Unicode NFC (never converted), and the
    name of one folder (no separator, not ``.`` or ``..``).

    Raises
    ------
    SegmentationError
        Naming what is wrong.
    """
    try:
        check_identity_text(mask_type, "mask type")
    except IdentityError as exc:
        raise SegmentationError(f"{exc}. Choose another mask type.") from None
    if not is_nfc(mask_type):
        raise SegmentationError(
            f"The mask type {mask_type!r} is not in Unicode NFC form (an accent stored as a "
            "separate character). Retype it, or choose another mask type."
        )
    if mask_type in {".", ".."} or Path(mask_type).name != mask_type or "\\" in mask_type:
        raise SegmentationError(f"{mask_type!r} is not a mask type: it names one folder.")
