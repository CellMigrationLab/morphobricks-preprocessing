"""What was already read of one new image, so that its next check does not read it again.

One new image passes several checks (:mod:`..dataset_field`), and with Cellpose it is run twice:
once to be segmented, once with its masks. Its header and the statistics of its pixels are kept
here between them, in memory only. They are used only for the very same file: the same size and
modification time, checked each time, as everywhere in this package. The checks just before a run
publishes read the file again, as in every run.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..fingerprint import Fingerprint, RowKey
from ..metadata import TiffMetadata

if TYPE_CHECKING:
    from .preflight import Preflight
    from .resume import FileRead


@dataclass
class ImageReads:
    """The headers and pixel statistics read so far (:attr:`.modes.RunMode.reads`).

    Attributes
    ----------
    headers
        ``{relative path: (fingerprint, header)}``, as :func:`.preflight.preflight` takes them.
    findings_later
        The mask step follows at once and writes ``report_findings.json`` with what it finds, so
        the run does not write one first.
    """

    headers: dict[str, tuple[Fingerprint, TiffMetadata]] = field(default_factory=dict)
    findings_later: bool = False
    _pixels: dict[str, tuple[RowKey, str, FileRead]] = field(default_factory=dict)

    def keep_headers(self, pre: Preflight) -> None:
        """Keep each header a folder check read between two equal fingerprints."""
        found = {meta.relative_path: meta for meta in pre.metadata.files}
        self.headers |= {
            rel: (bound, found[rel])
            for rel, bound in pre.header_fingerprints.items()
            if bound is not None and rel in found
        }

    def pixels(self, key: RowKey, dtype: str) -> FileRead | None:
        """Return what was read of an image under this key, wherever its copy was, else None."""
        kept = self._pixels.get(key.relative_path)
        return kept[2] if kept is not None and kept[:2] == (key, dtype) else None

    def keep_pixels(self, key: RowKey, dtype: str, read: FileRead) -> None:
        """Keep what was read of an image; ``key`` names its path below the experiment only."""
        self._pixels[key.relative_path] = (key, dtype, read)

    def perhaps_empty(self, image: str) -> bool:
        """Return whether a plane of the image may hold only zeros; True when it was not read."""
        kept = self._pixels.get(image)
        if kept is None:
            return True
        found = [histogram for row in kept[2].rows for histogram in row.histograms]
        return not found or any(
            not h.pixel_min and not h.pixel_max and not h.non_finite_pixel_count for h in found
        )


def known_headers(
    reads: ImageReads | None, more: Mapping[str, tuple[Fingerprint, TiffMetadata]]
) -> dict[str, tuple[Fingerprint, TiffMetadata]]:
    """Return the headers a check need not read again: those kept, then ``more``."""
    return {**({} if reads is None else reads.headers), **more}


__all__ = ["ImageReads", "known_headers"]
