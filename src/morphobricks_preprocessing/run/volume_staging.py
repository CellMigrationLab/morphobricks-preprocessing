"""Stage a volume's read check and pictures, bound to its input, so a run resumes (Z2).

Z-stack plan §5 and its amendment A2 (MorphoFeature ``docs/restart/PLAN-2026-12-17-ZSTACKS.md``).
A volume has no rows (no histogram, normalization or QC, ADR 0010 VZ2): what an interrupted run
keeps of it is the evidence that every plane was read (:class:`..volume_check.VolumeCheck`) and
its orientation pictures. They are staged in ``.staging/volumes/`` (a folder of their own, so the
rows' staging never reads them), one record per volume written last:

- the **staging key** (:func:`volume_key`): the file's row key (its fingerprint, with the file
  inventory of an OME-Zarr store, its labels, axes, roles, read path and settings), the check's
  algorithm :data:`..volume_check.CHECK_VERSION`, the memory limit (pictures that do not fit it are
  left out), and the fingerprint of every mask the plane choice read;
- what the check found (sizes, planes read, chunk inventory, the plane shown and why, the
  neighbouring planes that are alike, the values of each slice);
- each picture's PNG file and its SHA-256.

A record is reused only by a resumed run whose key for the volume is the same **and** whose file
still has the fingerprint the key names (:func:`..resume._resumed`); a picture whose bytes are not
the ones recorded, or any record that cannot be read, is discarded and the volume read again.
Every new run reads every plane again (owner, 16 December 2026): the staging folder is removed
once a run publishes.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from .._brick_settings import write_atomic
from .._io import write_text_atomic
from ..manifest import file_sha256
from ..plane_copies import copies_data
from ..small_copy import SmallCopy, unpacked
from ..volume_check import CHECK_VERSION, VolumeCheck
from .staging import STAGING_FOLDER, _stem

logger = logging.getLogger(__name__)

VOLUMES_FOLDER = "volumes"
"""The volumes' staging folder, inside :data:`.staging.STAGING_FOLDER`."""
VOLUME_STAGING_VERSION = "3"
"""2: with the grey range of each picture (``limits``); 3: with what the sum of the slices says."""


@dataclass(frozen=True)
class StagedPicture:
    """A staged picture: its kind, channel, label and PNG bytes (checked against its digest).

    ``limits`` are the values drawn black and white (:class:`..inspection_render.Thumbnail`).
    """

    kind: str
    channel: int
    label: str
    png: bytes
    limits: tuple[float, float] | None


@dataclass(frozen=True)
class StagedVolume:
    """One volume's staged check: ``evidence`` as recorded, its pictures and why none."""

    relative_path: str
    key: dict
    evidence: dict
    pictures: tuple[StagedPicture, ...]
    pictures_left_out: str | None

    @property
    def light(self) -> dict[str, SmallCopy]:
        """The small copies of the sum of its slices, as those of a plane image; none without."""
        return unpacked((self.evidence.get("sum") or {}).get("light", {}))


def volume_key(
    row_key: dict, masks: list[list[str]], memory_limit: int, summed: bool = False
) -> dict:
    """Return everything a volume's staged check depends on, as JSON data.

    ``row_key`` is the file's :func:`.staging.staging_key`; ``masks`` one ``[type, path,
    fingerprint]`` per mask the plane choice read, sorted; ``memory_limit`` the run's, which
    decides whether the pictures are made; ``summed`` whether its slices are added up, which depends
    on the other images of the run (:func:`..stack_sum.sums_compare`).
    """
    data = {
        "row_key": row_key,
        "volume_check": CHECK_VERSION,
        "masks": sorted(masks),
        "memory_limit": memory_limit,
        "summed": summed,
    }
    return json.loads(json.dumps(data, sort_keys=True))


def evidence(check: VolumeCheck) -> dict:
    """Return what a check found, as JSON data (no pixel, no path outside the experiment)."""
    chunks = None if check.chunks is None else asdict(check.chunks)
    choice = None if check.choice is None else asdict(check.choice)
    data = {
        "sizes": list(check.sizes),
        "planes_read": check.planes_read,
        "chunks": chunks,
        "choice": choice,
        "algorithm": check.algorithm,
        "copies": copies_data(check.copies),
        "series": check.series,
    }
    return json.loads(json.dumps(data, sort_keys=True))


def from_check(
    relative_path: str, key: dict, check: VolumeCheck, summed: dict | None = None
) -> StagedVolume:
    """Return the staged form of a check just made; ``summed``: what its sum says, as JSON data."""
    pictures = tuple(
        StagedPicture(p.kind, p.channel, p.label, p.thumbnail.png, _limits(p.thumbnail.limits))
        for p in check.pictures
    )
    found = {**evidence(check), "sum": json.loads(json.dumps(summed))}
    return StagedVolume(relative_path, key, found, pictures, check.pictures_left_out)


def _limits(limits: Sequence[float] | None) -> tuple[float, float] | None:
    """Return a picture's grey range as plain numbers, the same made or read back."""
    return None if limits is None else (float(limits[0]), float(limits[1]))


def stage_volume(output: Path, volume: StagedVolume) -> None:
    """Stage one volume: its pictures first, then the record naming them and their digests."""
    folder = output / STAGING_FOLDER / VOLUMES_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    stem = _stem(volume.relative_path)
    pictures = []
    for index, picture in enumerate(volume.pictures):
        path = folder / f"{stem}.{index}.png"
        write_atomic(path, picture.png)  # replaces a leftover, or a link, never its target
        pictures.append(
            {
                "kind": picture.kind,
                "channel": picture.channel,
                "label": picture.label,
                "limits": picture.limits,
                "sha256": file_sha256(path),
            }
        )
    record = {
        "staging_version": VOLUME_STAGING_VERSION,
        "relative_path": volume.relative_path,
        "key": volume.key,
        "evidence": volume.evidence,
        "pictures": pictures,
        "pictures_left_out": volume.pictures_left_out,
    }
    record["record_sha256"] = _digest(record)
    write_text_atomic(folder / f"{stem}.json", json.dumps(record, sort_keys=True) + "\n")


def _digest(record: dict) -> str:
    """Return the SHA-256 of a record's canonical JSON, its own digest left out."""
    content = {k: v for k, v in record.items() if k != "record_sha256"}
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()


def load_staged_volumes(output: Path) -> tuple[dict[str, StagedVolume], dict[str, str]]:
    """Read every staged volume; discard (and remove) a record that cannot be trusted.

    Returns ``({image: StagedVolume}, {image or record name: why it was discarded})``.
    """
    folder = output / STAGING_FOLDER / VOLUMES_FOLDER
    staged: dict[str, StagedVolume] = {}
    discarded: dict[str, str] = {}
    if not folder.is_dir():
        return staged, discarded
    for path in sorted(folder.glob("*.json")):
        try:
            found = _read(path)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Cannot read the staged volume %s", path, exc_info=True)
            discarded[path.name] = f"its staged read check could not be used ({exc})"
            _remove(path)
            continue
        staged[found.relative_path] = found
    return staged, discarded


def discard_staged_volume(output: Path, relative_path: str) -> None:
    """Remove one volume's staged check (record first)."""
    _remove(output / STAGING_FOLDER / VOLUMES_FOLDER / f"{_stem(relative_path)}.json")


def _read(path: Path) -> StagedVolume:
    """Read one record and its pictures, checking each picture is the one it names."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["staging_version"] != VOLUME_STAGING_VERSION:
        raise ValueError(f"staging version {data['staging_version']!r}")
    if data["record_sha256"] != _digest(data):
        raise ValueError("the record is not the one staged (its digest differs)")
    relative = str(data["relative_path"])
    if path.stem != _stem(relative):
        raise ValueError("the record is not its image's")
    pictures = []
    for index, picture in enumerate(data["pictures"]):
        png = path.with_name(f"{path.stem}.{index}.png")
        if file_sha256(png) != picture["sha256"]:
            raise ValueError(f"picture {index} is not the one recorded")
        pictures.append(
            StagedPicture(
                str(picture["kind"]),
                int(picture["channel"]),
                str(picture["label"]),
                png.read_bytes(),
                _limits(picture["limits"]),
            )
        )
    return StagedVolume(
        relative,
        dict(data["key"]),
        dict(data["evidence"]),
        tuple(pictures),
        data["pictures_left_out"],
    )


def _remove(record: Path) -> None:
    """Remove a staged record (first) and its pictures."""
    record.unlink(missing_ok=True)
    for png in record.parent.glob(f"{record.stem}.*.png"):
        png.unlink(missing_ok=True)
