"""New folders of an experiment that is already described: added, or planned before they exist.

An acquisition takes days. The experiment is described on its first images, then a well, a
condition or a day follows. Two steps, both on the ``describe`` command that made the
description (owner decision, 25 December 2026):

- **Added.** The same command given again publishes the folders that joined since
  (:func:`with_published`). Every published answer is kept, with its date. ``--comparable`` and
  ``--confirmed-on`` confirm only the repeats that a folder joined.
- **Planned.** ``--planned CONDITION/REPEAT/WELL`` names a folder that has no image yet
  (:func:`plan_folders`). It is not part of the description, which holds folders with images only.
  It is kept beside it, in :data:`PLAN_FILENAME`, and lets a new image be registered as soon as it
  is saved (:func:`.dataset_field.register_field`), provisionally. The folder is added to the
  description, and its repeat confirmed, once its images are there.

A new folder has the channels of those described, in the same order; one with other channels is
described in the notebook. Nothing here asks, guesses or reads the clock.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from ._io import write_text_atomic
from .describe_ids import LEVELS, apply_ids
from .description import Description
from .discovery import DiscoveryResult, LeafFolder
from .draft import Draft, draft_from_discovery
from .draft_answers import DraftAnswers, UnitAnswer
from .fast_answers import fast_answers
from .published_answers import published_answers, reopen
from .run.description_run import RunDescription

if TYPE_CHECKING:
    from .dataset_describe import FastStatements

PLAN_FILENAME = "planned_folders.json"
"""The planned folders, in the output folder beside the description."""
PLAN_FORMAT = 1
NOTEBOOK = "describe the new folders in the notebook (Check and save)"
OTHER_CHANNELS = (
    "the folders described so far do not all have the same channels, so a new folder's are not "
    f"known: {NOTEBOOK}"
)


class PlanError(ValueError):
    """Raised when the file of planned folders cannot be read."""


@dataclass(frozen=True)
class PlannedFolders:
    """The folders you plan: ``{folder: its IDs}``, and the day you said so.

    The IDs are the condition's, the biological repeat's and the technical repeat's.
    """

    stated_on: str
    folders: Mapping[str, tuple[str, str, str]]


def _channels(published: Description) -> UnitAnswer | None:
    """Return the channels and image type every described folder has, or None when they differ."""
    units = published_answers(published, "").units.values()
    found = {replace(unit, display_name=None) for unit in units}
    return found.pop() if len(found) == 1 else None


def with_published(
    stated: DraftAnswers, draft: Draft, described: RunDescription
) -> tuple[DraftAnswers | None, list[str]]:
    """Return the published answers with the new folders' as stated, or None and why not.

    Parameters
    ----------
    stated
        The answers the command states for every folder (:func:`.fast_answers.fast_answers`).
        They must agree with the published ones: a change is never made here.
    draft
        The draft of the folders now.
    described
        The published description, as the run reads it.
    """
    published = described.description
    like = _channels(published)
    if like is None:
        return None, [OTHER_CHANNELS]
    layout = stated.channel_layout
    if layout is None or (tuple(layout.channels), layout.image_type) != (
        tuple(like.channels),
        like.image_type,
    ):
        return None, [
            f"the published channels are {','.join(map(str, like.channels))} ({like.image_type}): "
            "give the same --channels and --image-type"
        ]
    old = reopen(draft, published, described.sha256).answers
    differ = [
        f"{folder} is published as {answer.id}: leave its ID out, or change it in the notebook"
        for folder, answer in old.conditions.items()
        if folder in stated.conditions and stated.conditions[folder].id != answer.id
    ]
    if differ:
        return None, differ
    now = draft.paired(old.pairing)
    days = {}
    for label in now.repeats:
        new, kept = stated.repeats.get(label), old.repeats.get(label)
        if kept is None:
            days[label] = new
        elif kept.confirmed_on is None:  # a folder joined it: confirmed again, by this command
            days[label] = replace(kept, confirmed_on=layout.confirmed_on)
        else:
            days[label] = kept
    keys = [(r.condition, r.biological_repeat, r.technical_repeat) for r in draft.unit_rows()]
    return (
        replace(
            old,
            conditions={**stated.conditions, **old.conditions},
            technical_repeats={**stated.technical_repeats, **old.technical_repeats},
            repeats=days,
            units={**dict.fromkeys(keys, like), **old.units},
        ),
        [],
    )


def differences(statements: FastStatements, draft: Draft, described: RunDescription) -> list[str]:
    """Return why a command's statements are not those of the published description.

    For a plan alone: the channels, the image type and the IDs must be the published ones. The day
    is that of the plan, so it may be later than every published one.
    """
    stated, missing = fast_answers(
        draft,
        tuple(statements.channels),
        statements.image_type or "",
        (),
        accept_ids=statements.accept_ids,
        comparable=statements.comparable,
        confirmed_on=statements.confirmed_on,
    )
    return missing if stated is None else with_published(stated, draft, described)[1]


def plan_folders(
    folders: Sequence[str],
    ids: Sequence[str],
    day: str,
    found: tuple[DiscoveryResult, Sequence[str], Draft],
) -> tuple[PlannedFolders, list[str]]:
    """Return the planned folders with their IDs, and every reason one cannot be planned.

    Parameters
    ----------
    folders
        Folders relative to the experiment, down to the one that will hold the images.
    ids
        The command's ``--id FOLDER=ID``, for a planned folder whose name cannot be its ID.
    day
        The day of this statement.
    found
        The folders there now, the excluded images, and their draft. A planned folder that has
        images by now is left out: it is described.
    """
    discovery, excluded, draft = found
    depths = {len(Path(leaf.relative_path).parts) for leaf in discovery.leaves}
    there = {leaf.relative_path for leaf in discovery.leaves}
    problems, planned = [], []
    for folder in dict.fromkeys(str(f).replace("\\", "/").strip("/") for f in folders):
        parts = folder.split("/")
        if folder in there:
            continue
        if len(parts) not in depths or not all(parts):
            example = min(there, default="control/day1")
            problems.append(f"--planned {folder}: write it like the folders there, {example}")
            continue
        labels = (*parts, *["single"] * (3 - len(parts)))
        planned.append(LeafFolder(folder, *labels, (f"{folder}/planned.tif",)))
    whole = replace(discovery, leaves=(*discovery.leaves, *planned))
    later = draft_from_discovery(
        whole, excluded, used_ids=draft.used_ids, listed_ids=draft.listed_ids
    )
    named, refused = apply_ids(later, ids)
    stated, missing = fast_answers(
        named, ("C",), "channels", (), accept_ids=True, comparable=True, confirmed_on=day
    )
    problems += [*refused, *missing]
    if stated is None or problems:
        return PlannedFolders(day, {}), problems
    kept = {
        leaf.relative_path: (
            stated.conditions[leaf.condition].id,
            stated.repeats[leaf.biological_repeat].id,
            stated.technical_repeats[leaf.technical_repeat],
        )
        for leaf in planned
    }
    return PlannedFolders(day, kept), []


def ids_there(ids: Sequence[str], planned: Sequence[str], draft: Draft) -> list[str]:
    """Return the ``--id`` items but those that name a level only a planned folder has."""
    there = {*draft.conditions, *draft.repeats, *draft.technical_repeats}
    later = {part for folder in planned for part in folder.replace("\\", "/").split("/")} - there
    return [i for i in ids if i.rpartition("=")[0].rpartition(":")[2] not in later]


def write_plan(output: Path, plan: PlannedFolders) -> Path:
    """Write the planned folders beside the description, instead of those planned before."""
    content = {
        "record": "morphobricks-preprocessing planned folders",
        "format": PLAN_FORMAT,
        "stated_on": plan.stated_on,
        "folders": {folder: list(ids) for folder, ids in sorted(plan.folders.items())},
    }
    text = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
    return write_text_atomic(output / PLAN_FILENAME, text)


def read_plan(output: Path) -> PlannedFolders | None:
    """Return the planned folders of an output folder; None without any.

    Raises
    ------
    PlanError
        When the file is not one this package writes.
    """
    path = output / PLAN_FILENAME
    if not path.exists():
        return None
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
        if content["format"] != PLAN_FORMAT:
            raise ValueError(f"format {content['format']}")
        folders = {str(f): tuple(map(str, ids)) for f, ids in content["folders"].items()}
        if any(len(ids) != len(LEVELS) for ids in folders.values()):
            raise ValueError("a folder without its three IDs")
        return PlannedFolders(str(content["stated_on"]), folders)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise PlanError(f"{path} cannot be read ({error}). Plan the folders again.") from error


def planned_answers(
    plan: PlannedFolders, leaf: LeafFolder, draft: Draft, described: RunDescription
) -> DraftAnswers | None:
    """Return the answers of one image in a planned folder, or None when it is not planned.

    ``leaf`` and ``draft`` are those of the image alone. The repeat has the day of the plan. A new
    condition is compared with none: its reference is not in the small run.
    """
    like = _channels(described.description)
    if leaf.relative_path not in plan.folders or like is None:
        return None
    given = zip(LEVELS, leaf.labels, plan.folders[leaf.relative_path], strict=True)
    named, _ = apply_ids(draft, [f"{level}:{label}={id_}" for level, label, id_ in given])
    stated, _ = fast_answers(
        named,
        tuple(map(str, like.channels)),
        str(like.image_type),
        (),
        accept_ids=True,
        comparable=True,
        confirmed_on=plan.stated_on,
    )
    if stated is None:
        return None
    alone = {folder: replace(c, reference="") for folder, c in stated.conditions.items()}
    return with_published(replace(stated, conditions=alone), draft, described)[0]


__all__ = [
    "PLAN_FILENAME",
    "PlanError",
    "PlannedFolders",
    "differences",
    "ids_there",
    "plan_folders",
    "planned_answers",
    "read_plan",
    "with_published",
    "write_plan",
]
