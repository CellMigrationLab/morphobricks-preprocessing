"""The biological-repeat groups of a run, from one source: ``RunInputs`` (Spec ADR 0012 FP1).

A biological repeat is pooled across conditions as the run's published description pairs it:
``Fov.repeat_group``, the repeat ID the description gives each FOV (Spec ADR 0002 AR11 (3)).
:meth:`GroupInputs.repeat_groups` is the one implementation for every brick; CellPatcher's
``normalization.repeat_groups`` and MorphoFeature's ``RepeatGroups.from_run`` (which called it and
reworded its refusals) are removed in their own pull requests. Groups are never read from the
derived ``experiment_design.csv`` nor from a folder name, and nothing falls back to either: a FOV
without a group is ``missing_repeat_group``, the images of one condition and repeat folder in
two groups ``repeat_group_conflict`` (:mod:`.fit_errors`).

:mod:`.repeat_tags`' ``repeat_groups`` is not a pairing (it groups units for channel tagging) and
stays as it is (ADR 0012 modelling choice 6); :mod:`.design` stays the writer of the pairing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from .fit_errors import missing_repeat_group, repeat_group_conflict

SOURCE = "experiment_description"
"""The source of a run's repeat groups: its published description."""


@dataclass(frozen=True)
class RepeatGroups:
    """The repeat group of every ``(condition, biological_repeat)`` folder pair of a run.

    Attributes
    ----------
    groups
        ``(condition, biological_repeat)`` folder labels -> the repeat group, sorted, as
        normalization's ``scope_groups`` takes them.
    repeats_digest
        The description's ``repeats`` section digest (SHA-256 hex): a memo of a fit keys on it.
    """

    groups: Mapping[tuple[str, str], str]
    repeats_digest: str
    source: str = field(default=SOURCE)

    def __post_init__(self) -> None:
        object.__setattr__(self, "groups", MappingProxyType(dict(sorted(self.groups.items()))))

    def record(self) -> dict[str, object]:
        """Return how a fit grouped the repeats (MorphoFeature's record keys, unchanged).

        ``{"source": "experiment_description", "repeats_digest": ..., "groups":
        {"<condition>/<repeat>": group, ...}}``, the groups sorted.
        """
        groups = {f"{condition}/{repeat}": g for (condition, repeat), g in self.groups.items()}
        return {
            "source": self.source,
            "repeats_digest": self.repeats_digest,
            "groups": dict(sorted(groups.items())),
        }

    def require(self, pairs: Sequence[tuple[str, str]], paths: Sequence[str] = ()) -> None:
        """Refuse a ``(condition, repeat)`` pair the groups do not hold (``missing_repeat_group``).

        ``paths`` name the images of those pairs, in the refusal; the pairs when none is given.
        """
        missing = sorted({pair for pair in pairs if pair not in self.groups})
        if missing:
            raise missing_repeat_group(list(paths) or ["/".join(pair) for pair in missing])


class GroupInputs:
    """The method of ``RunInputs`` that gives its repeat groups (a mixin, like the others)."""

    def repeat_groups(self) -> RepeatGroups:
        """Return the repeat group of every condition and biological-repeat folder of the run.

        From the published description (``Fov.repeat_group``); no pixel is read.

        Raises
        ------
        FitError
            ``missing_repeat_group`` naming the images of the run that have no repeat group, or
            ``repeat_group_conflict`` when the images of one condition and repeat folder have
            several (naming the run manifest).
        """
        from .manifest import MANIFEST_FILENAME

        found: dict[tuple[str, str], set[str]] = {}
        missing = []
        for fov in self.fovs():
            if not fov.repeat_group:
                missing.append(fov.relative_path)
                continue
            found.setdefault((fov.key[0], fov.key[1]), set()).add(fov.repeat_group)
        if missing:
            raise missing_repeat_group(missing)
        conflicts = [
            ("/".join(pair), found[pair]) for pair in sorted(found) if len(found[pair]) > 1
        ]
        if conflicts:
            # With "/" on every system, as the other report paths (Windows CI).
            manifest = (self.output_folder / MANIFEST_FILENAME).as_posix()
            raise repeat_group_conflict(conflicts, manifest)
        digests = self.section_digests()
        groups = {pair: next(iter(names)) for pair, names in sorted(found.items())}
        return RepeatGroups(groups, digests["repeats"])
