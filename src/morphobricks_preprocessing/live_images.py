"""The images so far of a running acquisition, as the files on disk record them.

**Experimental**, for :class:`.field_session.FieldSession`. The images are those of the run of the
first images, and those registered since: one small run each, anywhere in the *fields folder*.
Everything the messages (:mod:`.live_checks`) need is read from these runs, also right after an
image was registered, so a session opened again after a stop has the same images and gives the
same messages. An image saved again, changed or removed since it was measured is not among them.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator, Mapping
from dataclasses import asdict, replace
from pathlib import Path

from morphobricks_normalization.parquet_io import read_plane_histograms
from morphobricks_normalization.summaries import (
    ImageSummary,
    image_summaries,
    iter_image_summaries,
)
from morphobricks_normalization.table_format import OUTPUT_FILENAME

from ._io import write_text_atomic
from .dataset_field import FIELD_FILENAME, OUTPUT, RegisteredField
from .field_files import FieldRefused
from .field_source import FieldSource
from .histogram_parts import PartsUnusable, record_parts
from .image_qc_record import IMAGE_QC_FILENAME, same_metrics
from .image_qc_table import QcRow, read_image_qc
from .image_type import RGB
from .live_checks import LiveChecks, LiveLimits, LiveMessage, SeenImage
from .live_limits import NOT_FOR_STACKS, LeftOut, LiveQualityLimits
from .manifest import RunManifest
from .manifest_volume import AXIS_UNCALIBRATED, VOLUME
from .report_limits import ReportLimits
from .run.generation import published_path
from .run.mask_records import recorded_sums
from .run.reuse import earlier_report, read_previous
from .run_inputs_checks import check_sha, recorded_channels
from .signal_checks import FIELD
from .validation import plural
from .versions import recompute_reason

LIVE_FILENAME = "live_messages.json"
"""The record in a field's folder: what was said when it was registered, and why it is left out."""
LIVE_FORMAT = 1
LEFT_OUT, OTHER_VERSION, MASKS_NOT_COUNTED = (
    "left_out",
    "first_images_not_compared",
    "first_masks_not_counted",
)
NO_LIMIT, STACKS_KEPT = "no_limit_set", "limits_not_for_z_stacks"


def _summaries(table: Path) -> list[ImageSummary]:
    """Return the summary of every image of a histogram table, read in parts where it can be."""
    try:
        parts = (record for _, records in record_parts(table) for record in records)
        return list(iter_image_summaries(parts))
    except (PartsUnusable, ValueError):  # the whole read says what is wrong with it, if anything
        return image_summaries(read_plane_histograms(table))


def _measured_otherwise(recorded: RunManifest) -> str | None:
    """Say that a run's measures of its images are not those of this version; None when they are."""
    if recorded.image_qc is None or same_metrics(recorded.image_qc):
        return None
    return "the quality measures are of another version of preprocessing"


def _seen(output: Path, recorded: RunManifest) -> dict[str, SeenImage]:
    """Return every image of a run, as its files record it; no image is read."""
    summaries = {}
    if recorded.histogram_table_sha256 is not None:
        table = published_path(output, OUTPUT_FILENAME, recorded.histogram_table_sha256)
        check_sha(table, recorded.histogram_table_sha256)
        summaries = {s.source_relative_path: s for s in _summaries(table)}
    qc: dict[str, list[QcRow]] = {}
    if recorded.image_qc is not None:
        table = published_path(output, IMAGE_QC_FILENAME, recorded.image_qc["sha256"])
        check_sha(table, recorded.image_qc["sha256"])
        for row in read_image_qc(table):
            qc.setdefault(row.relative_path, []).append(row)
    signal = earlier_report(output).get(FIELD) or {}
    saturated: dict[str, list[Mapping]] = {}
    for entry in (signal.get("saturation") or {}).get("images", ()):
        saturated.setdefault(entry["image"], []).append(entry)
    tissue = {i["image"]: i for i in (signal.get("tissue") or {}).get("images", ())}
    found = {}
    for entry in recorded.files:
        path = entry.relative_path
        found[path] = SeenImage(
            *entry.labels[:2],
            summaries.get(path),
            recorded.image_type == RGB,
            tuple(saturated.get(path, ())),
            tissue.get(path),
            recorded_sums(output, path) if recorded.masks else None,
            tuple(qc.get(path, ())),
        )
    return found


def _field_records(folder: Path) -> Iterator[tuple[Path, Mapping]]:
    """Yield the folder and the record of every small run in the fields folder, in order."""
    for here, folders, files in os.walk(folder):
        folders.sort()
        if FIELD_FILENAME in files:
            folders.clear()  # a small run holds no other
            try:
                yield (
                    Path(here),
                    json.loads((Path(here) / FIELD_FILENAME).read_text(encoding="utf-8")),
                )
            except ValueError as error:
                raise FieldRefused(
                    "field_record_not_readable",
                    f"{Path(here) / FIELD_FILENAME} cannot be read: {error}",
                    "Delete that small run's folder and register its image again.",
                ) from error


_Measured = tuple[int, int | None]
"""The size and modification time an image had; no time for an OME-Zarr folder."""


def _unchanged(path: Path, measured: _Measured) -> bool:
    """Return whether an image is there as it was measured."""
    try:
        now = path.stat()
    except OSError:
        return False
    return measured[1] is None or (now.st_size, now.st_mtime_ns) == measured


class LiveImages:
    """The images so far, and the messages about each (see the module docstring).

    Parameters
    ----------
    folder
        The fields folder: the small runs of the session are in it, at any depth.
    masks
        The mask IDs the session registers.
    leave_out
        The limits that leave an image out; None leaves out none.
    """

    def __init__(
        self, folder: Path, masks: tuple[str, ...], leave_out: LiveQualityLimits | None
    ) -> None:
        self.folder = folder
        self._masks = masks
        self._leave_out = LiveQualityLimits() if leave_out is None else leave_out
        self._source: FieldSource | None = None
        self._first: dict[str, SeenImage] = {}
        self._new: dict[str, SeenImage] | None = None
        self._left_out: dict[str, tuple[LeftOut, ...]] = {}
        self._measured: dict[str, _Measured] = {}
        self._limits = LiveLimits()
        self.at_start: tuple[LiveMessage, ...] = ()

    def use(self, source: FieldSource) -> None:
        """Take the first images from ``source``, and at the start those registered before."""
        if source is self._source:
            return
        recorded, declared = source.recorded, source.described.description.masks
        self._check_channels(source)
        self._limits = LiveLimits(
            recorded.intensity_checks or LiveLimits().intensity,
            recorded.channel_identity or LiveLimits().identity,
            source.limits or ReportLimits(),
            tuple((m, declared[m].source_type, declared[m].representation) for m in self._masks),
        )
        self._first = {}
        other = recompute_reason(recorded.versions) or _measured_otherwise(recorded)
        if other is None:
            self._first = _seen(source.output, recorded)
            self._measured |= {e.relative_path: (e.size, e.mtime_ns) for e in recorded.files
                               if e.relative_path not in (self._new or {})}  # fmt: skip
        self.at_start = tuple(self._start(recorded, other))
        if self._new is None:
            self._new = {}
            self._read_again(source)
        self._source = source

    def _check_channels(self, source: FieldSource) -> None:
        """Refuse a limit on a channel that no image of the experiment has."""
        known = {c for ids in recorded_channels(source.recorded).values() for c in ids}
        if unknown := sorted(set(self._leave_out.channels) - known):
            raise FieldRefused(
                "live_channel_unknown",
                f"The limits that leave images out name {', '.join(unknown)}, which is no channel "
                f"of the experiment ({', '.join(sorted(known))}).",
                "Correct channels in the [live] section of your settings.",
            )

    def _start(self, recorded: RunManifest, other: str | None) -> Iterator[LiveMessage]:
        """Yield what is worth knowing before the first new image."""
        if other is not None:
            yield LiveMessage(
                OTHER_VERSION,
                f"New images are not compared with the first ones: {other}. Preprocess the first "
                "images again, then start again.",
            )
        if self._leave_out.channels and not self._leave_out:
            yield LiveMessage(
                NO_LIMIT,
                "Your [live] settings name channels but set no limit, so no image will be left "
                "out. To leave out poor images, set a limit such as max_saturated_fraction.",
                about=self._leave_out.channels,
            )
        if self._leave_out and any(entry.image_kind == VOLUME for entry in recorded.files):
            yield LiveMessage(
                STACKS_KEPT,
                f"{NOT_FOR_STACKS}: your limits are not used for them. Look at them yourself.",
                warning=False,
            )
        for check in recorded.checks or ():
            if check["code"] == AXIS_UNCALIBRATED:
                count = plural(len(check["images"]), "image")
                yield LiveMessage(
                    AXIS_UNCALIBRATED,
                    f"{count} of the first run without a pixel size in micrometres: sizes can "
                    "only be given in pixels. State the pixel size now if you know it.",
                )
        if self._masks and any(image.sums is None for image in self._first.values()):
            yield LiveMessage(
                MASKS_NOT_COUNTED,
                "The outlines of the first images are not all counted, so new images are compared "
                "with fewer. Describe the masks of the first images again, then start again.",
                about=self._masks,
            )

    def _read_again(self, source: FieldSource) -> None:
        """Take over the small runs of this experiment that an earlier session left."""
        for folder, record in _field_records(self.folder):
            measured = record["size"], record["mtime_ns"]
            if record["experiment_run"] != source.output.as_posix():
                continue
            if _unchanged(source.root / record["image"], measured):
                self._take(folder, record)

    def _take(self, folder: Path, record: Mapping) -> None:
        """Read one small run; its image takes the place of an earlier one of the same path."""
        image, output = record["image"], folder / OUTPUT
        recorded, missing = read_previous(output)
        if recorded is not None:
            missing = _measured_otherwise(recorded)
        if recorded is None or missing:
            raise FieldRefused(
                "field_record_not_readable",
                f"The small run in {output} cannot be read: {missing}.",
                "Delete that small run's folder and register its image again.",
            )
        seen = _seen(output, recorded)[image]
        left, said = (), folder / LIVE_FILENAME
        if said.is_file():  # as it was decided then
            kept = json.loads(said.read_text(encoding="utf-8"))["left_out"]
            left = tuple(LeftOut(**entry) for entry in kept)
        elif self._leave_out and seen.summary is not None:
            left = self._leave_out.beyond(seen.summary, read_image_qc(output / IMAGE_QC_FILENAME))
        self._new[image], self._left_out[image] = seen, left
        self._measured[image] = record["size"], record["mtime_ns"]

    def add(self, made: RegisteredField) -> RegisteredField:
        """Return a field just registered with its messages, which are also written beside it."""
        self._take(made.record.parent, json.loads(made.record.read_text(encoding="utf-8")))
        found = self._about(made.image, self._now())
        made = replace(made, messages=found, left_out=self._left_out[made.image])
        content = {
            "record": "morphobricks-preprocessing live messages",
            "format": LIVE_FORMAT,
            "image": made.image,
            "messages": [asdict(message) for message in made.messages],
            "left_out": [asdict(entry) for entry in made.left_out],
        }
        text = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
        write_text_atomic(made.record.parent / LIVE_FILENAME, text)
        return made

    def _now(self) -> dict[str, SeenImage]:
        """Return the images that are still there as they were measured."""
        every, root = {**self._first, **self._new}, self._source.root
        return {p: seen for p, seen in every.items() if _unchanged(root / p, self._measured[p])}

    def _about(
        self, image: str, now: Mapping[str, SeenImage], checks: LiveChecks | None = None
    ) -> tuple[LiveMessage, ...]:
        """Return the messages about one image registered, compared with the images ``now``.

        An image left out is compared with the others, and no other is compared with it.
        ``checks`` are those on every image but the ones left out, when they are made already.
        """
        if checks is None or self._left_out[image]:
            others = {path: seen for path, seen in now.items() if not self._left_out.get(path)}
            checks = LiveChecks({**others, image: self._new[image]}, self._limits)
        found = checks.about(image)
        if left := self._left_out[image]:
            why = "; ".join(
                f"{e.channel}: {e.setting[4:]} is {e.value:.3g}, your limit is {e.limit:g}"
                for e in left
            )
            channels = tuple(sorted({e.channel for e in left}))
            text = f"Left out, as your limits ask. {why}. Take the image again if you need it."
            found = (LiveMessage(LEFT_OUT, text, image, channels), *found)
        return found

    def messages(self) -> dict[str, tuple[LiveMessage, ...]]:
        """Return the messages about every image registered, compared with the images so far."""
        now = self._now()
        kept = {path: seen for path, seen in now.items() if not self._left_out.get(path)}
        checks = LiveChecks(kept, self._limits)
        there = sorted(path for path in self._new if path in now)
        return {image: self._about(image, now, checks) for image in there}


__all__ = [
    "LEFT_OUT",
    "LIVE_FILENAME",
    "MASKS_NOT_COUNTED",
    "NO_LIMIT",
    "OTHER_VERSION",
    "STACKS_KEPT",
    "LiveImages",
]
