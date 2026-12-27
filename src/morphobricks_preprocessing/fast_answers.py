"""The answers of the one-command fast path of ``describe`` (Spec ADR 0006, FC1; pure).

Fast mode is the default of the command line for a **new** description (owner decision FC1,
experiment-v1 4.3a): ``describe EXPERIMENT --channels DNA,ACTIN --image-type channels
--accept-ids --comparable --confirmed-on YYYY-MM-DD --publish``. Every answer is the user's,
stated in the command:

- ``--channels`` is the ordered channel list of the **one tagged unit**, the first imaging unit
  in folder order (named in the output); its header names are confirmed as the channels'
  ``header_names`` (FC3 evidence), never matched by similarity;
- ``--image-type`` is the list's image type, never inferred;
- ``--accept-ids`` accepts every proposed ID; ``--id FOLDER=ID`` names one folder's ID (applied
  to the draft before, :mod:`.describe_ids`), and a folder with neither stops publication;
- ``--comparable`` is the N35 answer for every biological repeat;
- ``--confirmed-on`` is the day of those statements, never the clock's;
- ``--rgb-header-override`` (with ``--image-type rgb`` only) is the user's statement that the
  named units' images, whose TIFF header does not say colour, store R, G and B as three
  interleaved samples per pixel: the unit records ``rgb_header_override = true``
  (experiment-v1 4.4b, RH1), exactly as the notebook's Image type card records it. The check
  at publication still refuses an image that is not three interleaved samples
  (``R_RGB_OVERRIDE_NOT_THREE_SAMPLES``).

Every unit is drafted with ``channels_from = "experiment"`` and the list materialised; a unit
that contradicts the list is refused at publication with ``R_FAST_LAYOUT_CONTRADICTION``, never
switched to ``unit`` here. Nothing here reads a file or the clock.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

from .describe_ids import needs_id
from .draft import Draft
from .draft_answers import (
    CHANNELS,
    EXPERIMENT,
    ChannelAnswer,
    ConditionAnswer,
    DraftAnswers,
    LayoutAnswer,
    RepeatAnswer,
    UnitAnswer,
    UnitKey,
    valid_day,
)
from .draft_format import SPEC_COMMIT

RGB_LIST = ("R", "G", "B")


def tagged_unit(draft: Draft, readable: Collection[UnitKey] = ()) -> UnitKey | None:
    """Return the one tagged unit: the first imaging unit in folder order (None when none).

    ``readable`` are the units with an image whose header can be read: the first of them is
    taken, so the names in a good header are confirmed when the first unit is damaged. Without
    any, the first unit.
    """
    rows = sorted(
        (row.condition, row.biological_repeat, row.technical_repeat) for row in draft.unit_rows()
    )
    return next((row for row in rows if row in readable), rows[0] if rows else None)


def _ids(draft: Draft) -> tuple[dict, dict, dict, list[str]]:
    """Return the IDs as answers (``--id``'s, else the proposal), and every folder with none."""
    missing: list[str] = []
    conditions = {}
    for folder, slot in sorted(draft.conditions.items()):
        chosen = slot.confirmed or slot.proposed
        if chosen is None:
            missing.append(needs_id("conditions", folder, draft.used_ids.get("conditions", ())))
        conditions[folder] = ConditionAnswer(chosen)
    technical = {}
    for folder, slot in sorted(draft.technical_repeats.items()):
        chosen = slot.confirmed or slot.proposed
        if chosen is None:
            used = draft.used_ids.get("technical_repeats", ())
            missing.append(needs_id("technical_repeats", folder, used))
        else:
            technical[folder] = chosen
    repeats = {}
    for label, repeat in sorted(draft.repeats.items()):
        chosen = repeat.id.confirmed or repeat.id.proposed
        if chosen is None:
            missing.append(needs_id("repeats", label, draft.used_ids.get("repeats", ())))
        repeats[label] = RepeatAnswer(chosen)
    return conditions, technical, repeats, missing


def _all_named(draft: Draft) -> bool:
    """Return whether every ID of the draft is already the user's (``--id``)."""
    slots = [*draft.conditions.values(), *draft.technical_repeats.values()]
    slots += [repeat.id for repeat in draft.repeats.values()]
    return all(slot.confirmed is not None for slot in slots)


def _statements(
    draft: Draft, accept_ids: bool, comparable: bool, confirmed_on: str | None
) -> list[str]:
    """Return the user's statements still missing: the IDs, the N35 answer and its day."""
    blockers = []
    if not accept_ids and not _all_named(draft):
        blockers.append(
            "accept the proposed IDs (--accept-ids), or name them (--id FOLDER=ID, or in the "
            "notebook)"
        )
    if not comparable:
        blockers.append(
            "Comparability has not been confirmed. Add --comparable only if the samples in each "
            "biological repeat were prepared and acquired comparably. If some repeats were not, "
            "do not add --comparable: answer for each biological repeat on the notebook's Check "
            "and save card (step 1), which records the repeats that are not comparable. Do not "
            "confirm an incorrect experimental design."
        )
    if confirmed_on is None or not valid_day(confirmed_on):
        blockers.append("give the day of your statements as YYYY-MM-DD (--confirmed-on)")
    return blockers


def fast_answers(
    draft: Draft,
    channels: Sequence[str],
    image_type: str,
    header_names: Sequence[str | None],
    *,
    accept_ids: bool,
    comparable: bool,
    confirmed_on: str | None,
    rgb_override: Collection[UnitKey] = (),
) -> tuple[DraftAnswers | None, list[str]]:
    """Return the fast-mode answers the command states, or None with everything missing.

    ``header_names`` are the tagged unit's header channel names as read (None or ``""`` where
    the header names none); a non-empty one is confirmed for the channel at its index.
    ``rgb_override`` are the units the user declares ``rgb_header_override = true`` on (a
    colour list only; every key must be a unit of the draft).
    """
    blockers = _statements(draft, accept_ids, comparable, confirmed_on)
    if image_type == "rgb" and tuple(channels) != RGB_LIST:
        blockers.append("a colour (RGB) list is exactly R,G,B (--channels R,G,B)")
    if rgb_override and image_type != "rgb":
        blockers.append(
            "--rgb-header-override is for a colour (RGB) list only (--image-type rgb "
            "--channels R,G,B)"
        )
    known = {(r.condition, r.biological_repeat, r.technical_repeat) for r in draft.unit_rows()}
    blockers += [
        f"--rgb-header-override names {' / '.join(key)}, which is not an imaging unit of "
        "this experiment"
        for key in sorted(set(rgb_override) - known)
    ]
    if len(set(channels)) != len(channels) or not channels:
        blockers.append("--channels lists each channel ID once")
    if len(header_names) not in (0, len(channels)):
        blockers.append(
            f"The first acquisition has {len(header_names)} named channels, but --channels lists "
            f"{len(channels)}. Check the number and stored order of the channels, then correct "
            "--channels. If acquisitions have different channel lists, describe their channels "
            "separately in the notebook."
        )
    conditions, technical, repeats, missing = _ids(draft)
    blockers += missing
    if blockers:
        return None, blockers
    day = str(confirmed_on)
    named = dict(zip(channels, header_names, strict=False)) if image_type != "rgb" else {}
    declared = {
        cid: ChannelAnswer(header_names=(named[cid],) if named.get(cid) else None)
        for cid in channels
    }
    return (
        DraftAnswers(
            "absent",
            SPEC_COMMIT,
            conditions=conditions,
            technical_repeats=technical,
            repeats={k: RepeatAnswer(v.id, day) for k, v in repeats.items()},
            units={
                key: UnitAnswer((), "rgb", channels_from=EXPERIMENT, rgb_header_override=True)
                for key in sorted(set(rgb_override))
            },
            channels=declared,
            channel_layout=LayoutAnswer(
                tuple(channels), "rgb" if image_type == "rgb" else CHANNELS, day
            ),
        ),
        [],
    )


__all__ = ["fast_answers", "tagged_unit"]
