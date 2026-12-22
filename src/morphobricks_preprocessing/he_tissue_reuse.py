"""When an H&E tissue mask already written is reused (Spec ADR 0005 BM15's comparator; ADR 0015 I3).

**BM15's own comparator** (:func:`differences`, :func:`same_computation`): an existing output is
the same computation only when both lines are ``reusable`` and equal in every key except
``output.content_sha256`` and ``fractions``; the caller then checks the stored file's layout
and digest. Anything else is a collision (:func:`collision`), never overwritten.

**Masks written before compression and ``purpose``** (preprocessing 0.10: uncompressed, a line
without ``purpose``; Spec ADR 0015 F3, I3). Such a mask is never reused, never migrated and never
mixed with new masks (ADR 0005, owner note of 15 December 2026): a mask
type whose ``mask_lineage.jsonl`` holds such a line is refused for every image, before any pixel
is read (:func:`refuse_earlier`), naming the rebuild (another output mask ID, or the old mask
type removed). Its lines are still read (ADR 0005, owner decision 13).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from .he_tissue_rule import OPERATION
from .inspection_append import HeldFolder, drop_pending
from .lineage_schema import BM15_LINE_KEYS, is_earlier_bm15
from .mask_lineage import LINEAGE_FILENAME, LineageLine, published_lines, without_line

if TYPE_CHECKING:
    from .run_inputs import Fov, RunInputs


@dataclass
class BatchChecks:
    """What one ``generate_tissue_masks`` call checked in the folders, for all its images (#468).

    Listing the experiment, the masks folder and the inspection folder again for every image
    grows with the square of their number. The owner decided (22 December 2026) that a batch
    lists them once, before its first image, and keeps up with what it writes itself: a file
    another program adds meanwhile is noticed after the last image
    (:func:`lost_lines`). One object serves one call, one
    run and one mask ID. Each image's own mask, pictures and lineage line are still checked, and
    so is whether another call wrote the ``inspection.json`` the batch adds to.
    """

    run: RunInputs
    positions: Mapping[str, Fov] | None = None
    files: list[str] | None = None
    held: HeldFolder | None = None

    def fovs(self) -> Mapping[str, Fov]:
        """Return the run's positions by image path."""
        if self.positions is None:
            self.positions = {item.relative_path: item for item in self.run.fovs()}
        return self.positions

    def type_files(self, mask_id: str) -> list[str]:
        """Return the masks of the type that were there before the batch wrote any."""
        if self.files is None:
            self.files = self.run._type_files(mask_id)
        return self.files

    def inspection(self, folder: Path, brick: str) -> HeldFolder | None:
        """Return what the inspection folder holds, read again only when it was changed.

        Another call for the same mask ID may have added its pictures since the last image: its
        entries are kept. A folder removed meanwhile is made again, for the images still to come.
        """
        if self.held is None or not self.held.unchanged(folder):
            self.held = drop_pending(folder, brick)
        return self.held


PRE_READ_IGNORED = MappingProxyType(
    {"source": ("shape", "content_sha256"), "output": ("shape", "content_sha256")}
)
"""What only the pixels decide: compared after the read."""


def same_computation(existing: Mapping[str, Any], wanted: Mapping[str, Any]) -> bool:
    """Return True when two BM15 lines record the same computation (BM15's own comparator).

    Both must be ``reusable``, and equal in every key except ``output.content_sha256`` and
    ``fractions``; the caller checks the existing file's digest.
    """
    return not differences(existing, wanted)


def differences(
    existing: Mapping[str, Any], wanted: Mapping[str, Any], ignored: Mapping = MappingProxyType({})
) -> list[str]:
    """Return what keeps two lines from being the same computation (empty when nothing)."""
    found = []
    if existing.get("reusable") is not True or wanted.get("reusable") is not True:
        found.append("an unverified code identity (never reused)")
    skipped = {"output": ("content_sha256",), **ignored}
    for key in BM15_LINE_KEYS:
        if key == "fractions" or key == "reusable":
            continue
        left, right = existing.get(key), wanted.get(key)
        if key in skipped and isinstance(left, dict) and isinstance(right, dict):
            left = {k: v for k, v in left.items() if k not in skipped[key]}
            right = {k: v for k, v in right.items() if k not in skipped[key]}
        if left != right:
            found.append(key)
    return found


def collision(relative: str, found: list[str]) -> ValueError:
    """Return the refusal of an existing output that is not this computation's."""
    text = (
        f"A different mask already exists at {relative} in the masks folder (it differs in: "
        f"{', '.join(found)}). It will not be overwritten. Choose another output mask ID "
        "(--to on the command line), for example HETissue_v2."
    )
    if "rule" in found or "rule_sha256" in found:
        text += (
            " A rule with another record (a frozen rule included) makes a new mask under a new "
            "output mask ID, declared binary, with the masks step run again."
        )
    return ValueError(text)


def refuse_earlier(run: RunInputs, mask_id: str) -> None:
    """Refuse a mask type holding a tissue mask written before compression and ``purpose``.

    Read before any pixel: the type folder's published lines only.

    Raises
    ------
    ValueError
        Naming the earlier mask and the rebuild; nothing is read or written.
    """
    lines = published_lines(run.masks_root, run.masks_root / mask_id)
    earlier = [
        line.output_path
        for line in lines
        if line.record["operation"] == OPERATION and is_earlier_bm15(line.record)
    ]
    if earlier:
        raise ValueError(
            f"The mask type {mask_id} holds tissue masks written by an earlier tissue-mask "
            f"({', '.join(earlier[:3])}{', ...' if len(earlier) > 3 else ''}): uncompressed and "
            "without a recorded purpose (Spec ADR 0015 I3). They are not reused, not overwritten "
            "and no new mask is added beside them. Rebuild the masks: run tissue-mask again with "
            f"another output mask ID (--to on the command line, for example {mask_id}_v2), "
            "declare it binary and run the masks step again; or remove the folder "
            f"{mask_id} from the masks folder (and its declaration) and run tissue-mask again. "
            "Nothing was read or written."
        )


def lost_lines(run: RunInputs, mask_id: str) -> tuple[str, str] | None:
    """Return the first mask of the type without its lineage line, and what to do; else None.

    Asked once, after the last image of a batch: two calls that write one mask ID at the same
    time each write the lineage file from the copy they read, so either can drop the other's
    line. Every mask of the type is looked at, not this batch's only, for the last to finish may
    have dropped the other's. The folder is listed before the lineage is read: a mask is put in
    place after its line, so one that another call is writing now is no false alarm.
    """
    lineage = f"{mask_id}/{LINEAGE_FILENAME}"
    try:
        found = without_line(
            run.masks_root, run.masks_root / mask_id, run._type_files(mask_id), OPERATION
        )
    except (ValueError, OSError) as exc:
        return lineage, f"The masks were written, but {lineage} could not be checked. {exc}"
    if not found:
        return None
    return found[0], (
        f"These masks have no line in {lineage}, so they cannot be used: {', '.join(found)}. "
        f"Another program probably wrote masks of {mask_id!r} at the same time. Move these files "
        "out of the masks folder, then run tissue-mask again, one at a time for a mask ID: it "
        "writes the masks that are missing and keeps the others."
    )


def existing_line(
    run: RunInputs, relative: str, planned: Mapping[str, Any], *, before_read: bool
) -> LineageLine | None:
    """Return the published line of an existing output, refusing one that cannot be reused.

    Before the read only what is known without pixels is compared (the digests and shapes are
    compared after it).
    """
    target = run.masks_root / relative
    if not target.exists():
        return None
    folder = run.masks_root / relative.split("/", 1)[0]
    lines = [
        line
        for line in published_lines(run.masks_root, folder)
        if line.output_path == relative and line.record["operation"] == OPERATION
    ]
    if not lines:
        raise collision(relative, ["no lineage line of this helper names it"])
    found = differences(lines[-1].record, planned, PRE_READ_IGNORED if before_read else {})
    if found:
        raise collision(relative, found)
    return lines[-1]
