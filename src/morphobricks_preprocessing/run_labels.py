"""The names a run's plots use: replicate IDs of the biological repeats.

A histogram table (schema version 5) names its channels by canonical ID and its images by the
folder labels (condition, biological repeat). :class:`RunLabels` maps a repeat folder to the ID
it is shown with; :data:`NO_LABELS` keeps the folder labels.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .notebook_values import natural_key


@dataclass(frozen=True)
class RunLabels:
    """The IDs a described run gives its biological repeats.

    Attributes
    ----------
    repeats
        ``(condition folder, biological-repeat folder)`` -> the replicate ID.
    """

    repeats: Mapping[tuple[str, str], str] = field(default_factory=dict)

    def channel(self, channel: str) -> str:
        """Return how a channel is shown: its canonical ID, as the table names it."""
        return channel

    def repeat(self, condition: str, repeat: str) -> str:
        """Return the replicate ID of a biological-repeat folder, or the folder label."""
        return self.repeats.get((condition, repeat), repeat)

    def order(self, condition: str, repeat: str) -> tuple:
        """Return the sort key of a biological-repeat folder: condition, replicate ID, folder.

        Within a condition the plots list the replicates by the ID they are shown with, in
        natural order (``rep2`` before ``rep10``, :func:`.notebook_values.natural_key`), not by
        folder name; the folder breaks a tie. Display only.
        """
        return (condition, natural_key(self.repeat(condition, repeat)), repeat)


NO_LABELS = RunLabels()
"""The labels when the run's description cannot be used (edited since): the table's names."""


__all__ = ["NO_LABELS", "RunLabels"]
