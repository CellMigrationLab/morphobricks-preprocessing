"""The OME metadata of a TIFF header: channel names (as read and trimmed) and significant bits.

Moved from ``metadata.py``; the names are read by :func:`.zarr_input.read_channel_names`
(trimmed, for the checks) and :func:`.zarr_input.raw_channel_names` (as the header gave them).
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from xml.etree import ElementTree

import tifffile

from .zarr_input import raw_channel_names, read_channel_names

logger = logging.getLogger(__name__)


def ome_details(tif: tifffile.TiffFile) -> dict:
    """Channel names and significant bits of the first OME image, if present."""
    if not tif.is_ome:
        return {}
    try:
        root = ElementTree.fromstring(tif.ome_metadata)
    except (ElementTree.ParseError, TypeError, ValueError):
        logger.debug("Cannot parse the OME metadata of %s", tif.filename, exc_info=True)
        return {}
    pixels = next((e for e in root.iter() if _local_name(e.tag) == "Pixels"), None)
    if pixels is None:
        return {}
    raw = [channel.get("Name") for channel in pixels if _local_name(channel.tag) == "Channel"]
    names, trimmed = read_channel_names(raw)
    bits = pixels.get("SignificantBits")
    return {
        "channel_names": names,
        "channel_names_trimmed": trimmed,
        "raw_channel_names": raw_channel_names(raw),
        "significant_bits": int(bits) if bits and bits.isdigit() else None,
    }


def acquired(tif: tifffile.TiffFile) -> str | None:
    """Return when the image was taken, as its header says it: ISO 8601, or None.

    The ``AcquisitionDate`` of its first OME image, else the ``DateTime`` of its first page, which
    a program that saves the file again may set to its own time.
    """
    page, found = tif.pages[0], None
    if tif.is_ome:
        found = re.search(r"<(?:\w+:)?AcquisitionDate>\s*([^<]+?)\s*<", tif.ome_metadata or "")
    tag = getattr(page, "tags", {}).get("DateTime")
    text = found[1] if found else str(tag.value) if tag else ""
    text = re.sub(r"^(\d{4}):(\d\d):(\d\d)", r"\1-\2-\3", text)
    try:
        return datetime.fromisoformat(text).replace(tzinfo=None).isoformat()
    except ValueError:
        return None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
