"""The HTML report's vignettes: verified previews of selected images (design section 7).

The existing preview reader (:func:`.preview.read_plane`, reduced and bounded in memory, through
the run's recorded per-file axis roles) and renderer (:func:`.preview_render.strip_png`); no
other image reader. Selection is deterministic and deduplicated: the images named by an
intensity warning, in the warnings' order, then the first image (by path) of each biological
repeat, while the fixed limits last. Each image's fingerprint is compared with the recorded one
before and after its reads, and under ``verify_content`` its content digest too: a changed,
unreadable or unverifiable image is not shown, and the page says why. A refused vignette is never
a validation error.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from morphobricks_normalization.issues import CHANNEL_WITHOUT_FINITE_PIXELS

from .axes import AxisMapping
from .fingerprint import Fingerprint
from .intensity import IMAGE_CODES, IntensityReport
from .manifest_files import FileEntry
from .preview import read_plane
from .preview_render import display_panel, strip_png
from .report_page_model import Vignette, Vignettes, scrub
from .source_content import current_content

MAX_IMAGES = 12
"""Images selected at most."""
MAX_READS = 36
"""Channel-plane reads at most (a content check of an image counts as one read)."""
SIDE = 256
"""Pixels on the long side of a preview at most."""
MAX_PNG = 120_000
"""Bytes of one vignette's PNG at most."""
MAX_TOTAL_PNG = 1_500_000
"""Bytes of all the vignettes' PNGs at most."""
LIMITS = (
    f"Limits: {MAX_IMAGES} images, {MAX_READS} channel-plane reads, {SIDE} pixels per side, "
    f"{MAX_PNG // 1000} kB per vignette and {MAX_TOTAL_PNG // 1000} kB in all."
)


def selected(
    entries: Sequence[FileEntry], intensity: IntensityReport | None
) -> list[tuple[str, str]]:
    """Return ``(image, why selected)`` in order: warned images first, then one per repeat."""
    known = {e.relative_path for e in entries}
    chosen: dict[str, str] = {}
    if intensity is not None:
        for issue in intensity.warnings:
            if issue.code not in (*IMAGE_CODES, CHANNEL_WITHOUT_FINITE_PIXELS):
                continue
            for item in issue.items:
                if item in known and item not in chosen:
                    chosen[item] = f"named by {issue.code} ({issue.channel})"
    first: dict[tuple[str, str], str] = {}
    for entry in sorted(entries, key=lambda e: e.relative_path):
        first.setdefault((entry.labels[0], entry.labels[1]), entry.relative_path)
    for (condition, repeat), path in sorted(first.items()):
        chosen.setdefault(path, f"a sample of {condition} / {repeat}")
    return list(chosen.items())


def _mapping(entry: FileEntry) -> AxisMapping:
    """Return the image's roles as the run recorded them."""
    return AxisMapping(entry.axes, tuple(entry.roles or ()), entry.singleton_roles)


def _plane(entry: FileEntry, mapping: AxisMapping, path: Path) -> tuple[int | None, int | None]:
    """Return the sample plane: the middle Z and the first T, as the previews choose."""
    from .planes import plane_layout

    layout = plane_layout(path, mapping)
    dim = mapping.index_of("Z")
    z = None if dim is None else layout.shape[dim] // 2
    return z, (0 if mapping.index_of("T") is not None else None)


def _vignette(entry: FileEntry, root: Path, why: str, verify: bool) -> tuple[Vignette, int]:
    """Return one image's vignette (or why not) and the reads it made."""
    path = root / entry.relative_path
    recorded = Fingerprint.recorded(entry)
    if Fingerprint.of(path) != recorded:
        return Vignette(entry.relative_path, why, reason="changed since the run read it"), 0
    reads = 0
    if verify:
        reads += 1
        if current_content(path) != entry.content_sha256:
            reason = "its content is not the one the run recorded"
            return Vignette(entry.relative_path, why, reason=reason), reads
    mapping = _mapping(entry)
    z, t = _plane(entry, mapping, path)
    channels = tuple(entry.channel_ids)
    planes = []
    for c in range(len(channels) if mapping.index_of("C") is not None else 1):
        reads += 1
        channel = c if mapping.index_of("C") is not None else None
        found = read_plane(path, mapping, max_side=SIDE, z=z, c=channel, t=t)
        planes.append(found.pixels)
    if Fingerprint.of(path) != recorded:
        return Vignette(entry.relative_path, why, reason="changed while it was read"), reads
    png, half = strip_png([display_panel(p) for p in planes]), ""
    if len(png) > MAX_PNG:  # once more at half the side, from the planes already read
        png, half = strip_png([display_panel(p[::2, ::2]) for p in planes]), " (half size)"
    if len(png) > MAX_PNG:
        reason = "its preview is over the size limit"
        return Vignette(entry.relative_path, why, reason=reason), reads
    where = [f"{axis} {i}" for axis, i in (("Z", z), ("T", t)) if i is not None]
    plane = ("sample plane " + ", ".join(where) if where else "the image's only plane") + half
    return Vignette(entry.relative_path, why, plane, channels, png), reads


def vignettes(
    entries: Sequence[FileEntry],
    root: Path,
    intensity: IntensityReport | None,
    verify: bool,
    roots: Sequence[str] = (),
) -> Vignettes:
    """Return the vignettes of the selected images within the fixed limits.

    ``verify`` is the run's recorded ``verify_content``. ``roots`` are scrubbed from any
    refusal's message.
    """
    by_path = {e.relative_path: e for e in entries}
    picks = selected(entries, intensity)
    items, reads, total = [], 0, 0
    for path, why in picks[:MAX_IMAGES]:
        entry = by_path[path]
        cost = len(entry.channel_ids) + (1 if verify else 0)
        if reads + cost > MAX_READS or total >= MAX_TOTAL_PNG:
            items.append(Vignette(path, why, reason="left out: over the page's read limits"))
            continue
        try:
            item, used = _vignette(entry, root, why, verify)
        except Exception as exc:  # noqa: BLE001 (any reader's error refuses one vignette)
            item, used = Vignette(path, why, reason=scrub(f"not readable: {exc}", roots)), cost
        reads += used
        if item.png is not None and total + len(item.png) > MAX_TOTAL_PNG:
            item = Vignette(path, why, reason="left out: over the page's size limit for images")
        total += len(item.png or b"")
        items.append(item)
    items += [
        Vignette(p, w, reason="left out: over the page's image limit")
        for p, w in picks[MAX_IMAGES:]
    ]
    shown = sum(1 for i in items if i.png is not None)
    omitted = sum(1 for i in items if i.reason.startswith("left out"))
    return Vignettes(tuple(items), len(picks), shown, omitted, len(items) - shown - omitted, LIMITS)


__all__ = ["LIMITS", "MAX_IMAGES", "MAX_READS", "MAX_TOTAL_PNG", "selected", "vignettes"]
