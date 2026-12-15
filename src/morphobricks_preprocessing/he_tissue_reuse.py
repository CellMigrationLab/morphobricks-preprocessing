"""When an H&E tissue mask already written is reused (Spec ADR 0005 BM15's comparator; ADR 0015 I3).

**BM15's own comparator** (:func:`differences`, :func:`same_computation`): an existing output is
the same computation only when both lines are ``reusable`` and equal in every key except
``output.content_sha256`` and ``fractions``; the caller then checks the stored file's layout
and digest. Anything else is a collision (:func:`collision`), never overwritten.

**Masks written before compression and ``purpose``** (preprocessing 0.10: uncompressed, a line
without ``purpose``; Spec ADR 0015 F3, I3). Neither ADR nor the contract says how such a mask is
migrated, so it is never reused under the new identity and never mixed with new masks: a mask
type whose ``mask_lineage.jsonl`` holds such a line is refused for every image, before any pixel
is read (:func:`refuse_earlier`), naming the rebuild (another output mask ID, or the old mask
type removed). Its lines are still read (ADR 0005, owner decision 13).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from .he_tissue_rule import OPERATION
from .lineage_schema import BM15_LINE_KEYS, is_earlier_bm15
from .mask_lineage import LineageLine, published_lines

if TYPE_CHECKING:
    from .run_inputs import RunInputs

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
