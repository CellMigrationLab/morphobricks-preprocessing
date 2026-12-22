"""Changes to the draft answers made by the *Your channels* cards, each returning new answers.

The label list (``channels``), the tags and the image type of each unit (``units``) are all in the
draft (:mod:`.draft_answers`); these functions change one slice and keep the rest exactly:

- :func:`with_labels` replaces the label list (the colour tokens ``R``, ``G``, ``B`` of declared
  colour units are kept) and takes back every tag of a label that is no longer in it;
- :func:`with_tags` and :func:`with_type` change one unit; a colour unit is tagged ``R``, ``G``,
  ``B`` and nothing else, an ordinary one starts untagged; one that was colour is held back
  until the user confirms its channels (:func:`_held_back`, issue #430);
- :func:`with_override` records or takes back one colour unit's RGB header override (Spec
  RH1), only on the user's click and only where the headers allow it;
- :func:`synced` recomputes what is derived from the tags: the header names each label is
  evidence for (the tag is the user's confirmation of the alias) and the declared colour tokens;
- :func:`tagged` is a click on the tag grid as a change of any answers: the units' whole tags
  set and synced, so the same click can be applied to the strict page's draft
  (:mod:`.strict_draft`).

Nothing is guessed: a position is tagged only by a tag the user gave.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace

from .channel_labels import RGB_IDS, UnitLayout, aliases, tags_of
from .draft_answers import ChannelAnswer, DraftAnswers, UnitAnswer, UnitKey
from .repeat_review import RefusedUnit, TagReview


def label_ids(answers: DraftAnswers) -> list[str]:
    """Return the declared labels, sorted: the channels that are not a colour token."""
    return sorted(k for k in answers.channels if k not in RGB_IDS)


def all_colour(layouts: Sequence[UnitLayout], units: Mapping[UnitKey, UnitAnswer]) -> bool:
    """Return True when the user declared every unit colour (``rgb``): no label is needed then.

    Only a saved answer counts (experiment-v1 section 4.4b): the header's pre-tick, a missing
    answer or a folder that cannot be read keeps this False, so the labels stay required.
    """
    return bool(layouts) and all(_declared_colour(lay, units.get(lay.key)) for lay in layouts)


def _declared_colour(layout: UnitLayout, answer: UnitAnswer | None) -> bool:
    """Return True for a readable unit with a saved ``rgb`` answer that still fits its image.

    The tags must be exactly ``R``, ``G``, ``B`` in this order (experiment-v1 section 4.4b): a
    stale or malformed answer (a resumed draft with other tokens) never counts.
    """
    return (
        layout.usable
        and answer is not None
        and answer.image_type == "rgb"
        and layout.channels == len(RGB_IDS)
        and tuple(answer.channels) == RGB_IDS
    )


def _unit(answers: DraftAnswers, layout: UnitLayout) -> UnitAnswer:
    saved = answers.units.get(layout.key)
    if saved is not None and len(saved.channels) == layout.channels:
        return saved
    if saved is not None:  # the type, display name and RGB header override stay
        return replace(saved, channels=(None,) * layout.channels)
    return UnitAnswer((None,) * layout.channels)


def _store(answers: DraftAnswers, key: UnitKey, unit: UnitAnswer) -> DraftAnswers:
    units = dict(answers.units)
    if all(t is None for t in unit.channels) and unit.image_type is None and not unit.display_name:
        units.pop(key, None)
    else:
        units[key] = unit
    return replace(answers, units=units)


def with_tags(
    answers: DraftAnswers, layout: UnitLayout, tags: Sequence[str | None]
) -> DraftAnswers:
    """Return the answers with the tags of one unit set (one entry per C index)."""
    if len(tags) != layout.channels:
        raise ValueError(f"{layout.key} has {layout.channels} channels, not {len(tags)} tags")
    return _store(answers, layout.key, replace(_unit(answers, layout), channels=tuple(tags)))


def with_type(answers: DraftAnswers, layout: UnitLayout, image_type: str | None) -> DraftAnswers:
    """Return the answers with one unit's image type set.

    A colour unit's channels are ``R``, ``G``, ``B``; going back to ordinary channels (or to no
    answer) clears them, since nothing says which label each position then is, and clears the
    unit's ``rgb_header_override``, which exists only on a colour unit (experiment-v1 4.4b).
    A unit that was colour is then held back until its channels are confirmed (:func:`_held_back`).
    """
    unit = _unit(answers, layout)
    if image_type == "rgb":
        if layout.channels != len(RGB_IDS):
            raise ValueError(f"a colour image has 3 channels, {layout.key} has {layout.channels}")
        tags: tuple[str | None, ...] = RGB_IDS
    elif unit.image_type == "rgb":
        tags = (None,) * layout.channels
    else:
        tags = tuple(unit.channels)
    override = unit.rgb_header_override if image_type == "rgb" else None
    changed = replace(unit, channels=tags, image_type=image_type, rgb_header_override=override)
    if unit.image_type == "rgb" and image_type != "rgb":
        answers = _held_back(answers, layout.key)
    return _store(answers, layout.key, changed)


def _held_back(answers: DraftAnswers, key: UnitKey) -> DraftAnswers:
    """Return the answers with a unit that is no longer colour waiting for a confirmation.

    Owner decision of 24 November 2026 (issue #430): any change from colour to separate channels
    needs a fresh confirmation of the unit's channels, whatever its history. A refusal of the
    unit may have been published away (the draft that held it is deleted), so nothing is looked
    up: the change itself is recorded as a refusal of *Tag channels* (``tag_review``), with no
    tags and no aliases, so that names saved for other units say nothing about this one. A
    refusal the draft still holds stays as it is; an earlier confirmation is dropped.
    """
    review = answers.tag_review or TagReview()
    refused = {key: RefusedUnit((), key), **review.refused}
    confirmed = {k: v for k, v in review.confirmed.items() if k != key}
    return replace(answers, tag_review=TagReview(refused, confirmed))


def with_override(answers: DraftAnswers, layout: UnitLayout, value: bool) -> DraftAnswers:
    """Return the answers with one colour unit's ``rgb_header_override`` ticked or not.

    Ticked records ``rgb_header_override = true`` (experiment-v1 4.4b, RH1); unticked removes
    the key, as a unit that never had it (absent is false). Refused with ``ValueError`` unless
    the unit's saved type is ``rgb`` and its headers do not say colour but store three
    interleaved samples per pixel (:attr:`.channel_labels.UnitLayout.three_samples`).
    """
    unit = answers.units.get(layout.key)
    if unit is None or unit.image_type != "rgb":
        raise ValueError(f"{layout.key} is not answered colour (RGB): choose colour first")
    if value and not layout.three_samples:
        raise ValueError(
            f"{layout.key}: the override is only for images with three interleaved samples "
            "whose header does not say colour"
        )
    return _store(answers, layout.key, replace(unit, rgb_header_override=True if value else None))


def with_labels(answers: DraftAnswers, labels: Mapping[str, str | None]) -> DraftAnswers:
    """Return the answers with exactly these labels (ID -> shown-as name or None).

    A tag of a label that is gone becomes untagged (never moved to another label).
    The colour tokens of declared colour units stay.
    """
    kept = {k: v for k, v in answers.channels.items() if k in RGB_IDS}
    channels = {
        label: replace(answers.channels.get(label, ChannelAnswer()), display_name=name or None)
        for label, name in labels.items()
    }
    units = {}
    for key, unit in answers.units.items():
        if unit.image_type == "rgb":
            units[key] = unit
            continue
        tags = tuple(t if t in labels else None for t in unit.channels)
        units[key] = replace(unit, channels=tags)
    return replace(answers, channels={**kept, **channels}, units=units)


def untagged_by(answers: DraftAnswers, labels: Collection[str]) -> int:
    """Return how many saved tags name a label that is not in ``labels``."""
    return sum(
        1
        for unit in answers.units.values()
        if unit.image_type != "rgb"
        for t in unit.channels
        if t and t not in labels
    )


def synced(
    answers: DraftAnswers,
    layouts: Sequence[UnitLayout],
    tagged: Collection[tuple[UnitKey, int]] = (),
) -> DraftAnswers:
    """Return the answers with the derived parts recomputed from the saved tags.

    ``tagged`` are the cells ``(unit key, C index)`` the user tagged with this answer. A label's
    ``header_names`` are the raw header names of the cells tagged with it that the user
    confirmed: the names of the cells of ``tagged``, and of the names the label already had,
    those some tagged cell still has (None when none is left). A tag saved while the cell's
    header had another name confirms nothing about the name it has now: that name is never
    added for the user, so the run's ``R_HEADER_CONTRADICTION`` stays until that cell is
    tagged again. ``R``, ``G``, ``B`` are declared exactly when some unit is a colour unit.
    """
    found = aliases(layouts, answers.units)
    fresh = aliases(layouts, answers.units, set(tagged))
    channels = {}
    for key, channel in answers.channels.items():
        if key in RGB_IDS:
            continue
        before = set(channel.header_names or ())
        names = {name for name in found.get(key, ()) if name in before} | set(fresh.get(key, ()))
        channels[key] = replace(channel, header_names=tuple(sorted(names)) or None)
    if any(u.image_type == "rgb" for u in answers.units.values()):
        channels.update({token: ChannelAnswer() for token in RGB_IDS})
    return replace(answers, channels=channels)


def tagged(
    layouts: Sequence[UnitLayout],
    tags: Mapping[UnitKey, Sequence[str | None]],
    cells: Collection[tuple[UnitKey, int]],
    then: Callable[[DraftAnswers], DraftAnswers] | None = None,
) -> Callable[[DraftAnswers], DraftAnswers]:
    """Return the user's click that saves ``tags`` (unit key -> whole tags) as a change.

    The change sets each unit's tags (:func:`with_tags`) and syncs the answers (:func:`synced`)
    with the cells the click confirmed: ``cells`` (the cells clicked) and every cell whose tag
    the click changes in the answers it is applied to. On the draft these are the cells
    clicked; on the strict page's draft, where a unit tagged with no click is not tagged, they
    are also the cells the click made the user's: a click on a unit makes its whole tags the
    user's (a hand tag is never taken back). A click that tags no cell (every unit of a row of
    tags refused, untagged as it was) confirms nothing and resyncs nothing: on the strict page
    there is no such click. ``then`` is applied after it, in the same change (one save).
    """
    by_key = {layout.key: layout for layout in layouts}
    clicked = set(cells)

    def change(answers: DraftAnswers) -> DraftAnswers:
        confirmed = set(clicked)
        for key, new in tags.items():
            layout = by_key[key]
            old = tags_of(layout, answers.units.get(key))
            pairs = enumerate(zip(old, new, strict=True))
            confirmed.update((key, i) for i, (a, b) in pairs if a != b)
            answers = with_tags(answers, layout, new)
        answers = synced(answers, layouts, confirmed) if confirmed else answers
        return answers if then is None else then(answers)

    return change


__all__ = [
    "all_colour",
    "label_ids",
    "synced",
    "tagged",
    "untagged_by",
    "with_labels",
    "with_override",
    "with_tags",
    "with_type",
]
