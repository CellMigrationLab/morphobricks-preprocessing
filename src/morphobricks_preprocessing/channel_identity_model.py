"""The channel check's limits and results (``docs/advanced/contract.md`` §14.1).

:class:`ChannelIdentitySettings` (recorded in the run manifest beside ``intensity_checks``) and
the frozen results :func:`.channel_identity.check_channel_identity` returns. Pure: nothing here
computes a verdict or words a message.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any, NamedTuple

from .validation import ValidationIssue

CHANNEL_UNLIKE_OTHERS = "channel_unlike_others"
POSSIBLE_CHANNEL_SWAP = "possible_channel_swap"
CHANNEL_IDENTITY_CODES = (POSSIBLE_CHANNEL_SWAP, CHANNEL_UNLIKE_OTHERS)
REPEATS, WELLS = "repeats", "wells"
"""What an image is compared with: the images of the other repeats, or of the other wells."""


@dataclass(frozen=True)
class ChannelIdentitySettings:
    """Limits of the channel check (contract §14.1).

    Attributes
    ----------
    neighbours
        How many of the nearest images are looked at, or a few more so that each other repeat
        gives equally many; default 10. Fewer when there are few images to compare with.
    exchanged
        Two channels are named as exchanged when at least this share of the neighbours of each
        carries the other's name; default 0.7. Over 0.5, so a channel is in one pair at most.
    unlike
        A channel is named as unlike itself when at most this share of its neighbours carries its
        own name; default 0.1. Only where that many ``neighbours`` can be looked at.

    Raises
    ------
    ValueError
        For a limit outside its range.
    """

    neighbours: int = 10
    exchanged: float = 0.7
    unlike: float = 0.1

    def __post_init__(self) -> None:
        if type(self.neighbours) is not int or self.neighbours < 1:
            raise ValueError(f"neighbours must be a whole number from 1; got {self.neighbours!r}.")
        if type(self.exchanged) not in (int, float) or not 1 < 2 * self.exchanged <= 2:
            raise ValueError(f"exchanged must be over 0.5 and up to 1; got {self.exchanged!r}.")
        if type(self.unlike) not in (int, float) or not 0 <= 2 * self.unlike < 1:
            raise ValueError(f"unlike must be from 0 and below 0.5; got {self.unlike!r}.")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ChannelIdentitySettings:
        """Read recorded limits; every key is required, none is defaulted.

        Raises
        ------
        ValueError
            For a missing or unknown key, or a value outside its range.
        """
        keys = sorted(cls.__dataclass_fields__)
        found = sorted(data) if isinstance(data, Mapping) else data
        if found != keys:
            raise ValueError(f"Expected the channel check's limits {keys}; got {found!r}.")
        return cls(**data)


def settings_entry(settings: ChannelIdentitySettings | None) -> dict[str, Any] | None:
    """Return the manifest's ``channel_identity`` value: the limits, or None."""
    return None if settings is None else asdict(settings)


def recorded_settings(data: object) -> ChannelIdentitySettings | None:
    """Return the limits a manifest records, or None when it records none."""
    return None if data is None else ChannelIdentitySettings.from_dict(data)


class Unit(NamedTuple):
    """An imaging unit, by its folder labels."""

    condition: str
    biological_repeat: str
    technical_repeat: str

    @property
    def label(self) -> str:
        """``condition/biological repeat/technical repeat``, as the warnings name it."""
        return "/".join(self)


@dataclass(frozen=True)
class ChannelShares:
    """Which channels the nearest images of one unit's channel carry.

    Attributes
    ----------
    unit, channel
        Where.
    shares
        Share of the neighbours with each channel's name, 0 to 1, the mean over the unit's
        images; the shares add up to 1.
    can_be_unlike
        Whether the channel could be called unlike itself: there are ``neighbours`` images to look
        at, and the condition is elsewhere too, so that it is no effect of the condition.
    """

    unit: Unit
    channel: str
    shares: Mapping[str, float]
    can_be_unlike: bool

    @property
    def own(self) -> float:
        """The share of the neighbours with the channel's own name: how much it is like itself."""
        return self.shares[self.channel]


@dataclass(frozen=True)
class ChannelFinding:
    """A unit's channel that does not look like itself.

    Attributes
    ----------
    code
        ``possible_channel_swap`` (``nearest`` looks like ``channel`` too) or
        ``channel_unlike_others``.
    unit, channel
        Where.
    own
        The share of its neighbours with its own name.
    nearest, share
        The other channel most of its neighbours carry, and their share.
    """

    code: str
    unit: Unit
    channel: str
    own: float
    nearest: str
    share: float


class ExchangedImage(NamedTuple):
    """An image in which two channels look exchanged, by the neighbours of this image alone."""

    image: str
    unit: Unit
    channels: tuple[str, str]
    shares: tuple[float, float]
    """Of each of the two channels: the share of its neighbours with the other's name."""


class NotChecked(NamedTuple):
    """A unit's channel the check could not compare, and why (information, not a warning)."""

    unit: Unit
    channel: str
    reason: str


@dataclass(frozen=True)
class ChannelIdentityReport:
    """The channel check of one run.

    Attributes
    ----------
    compared
        What was compared, one for each unit and channel, sorted by unit and channel.
    findings
        One per unit and channel that does not look like itself, sorted the same way.
    images
        The single images in which two channels look exchanged, also those of a unit that is named.
    judged
        The paths of the images with two compared channels or more.
    not_checked
        The unit channels that could not be compared, with the reason.
    against
        :data:`REPEATS` or :data:`WELLS`: where the images compared with come from.
    issues
        The findings as warnings; an exchange is one warning.
    settings
        The limits used.
    """

    compared: tuple[ChannelShares, ...] = ()
    findings: tuple[ChannelFinding, ...] = ()
    images: tuple[ExchangedImage, ...] = ()
    judged: frozenset[str] = frozenset()
    not_checked: tuple[NotChecked, ...] = ()
    against: str = REPEATS
    issues: tuple[ValidationIssue, ...] = ()
    settings: ChannelIdentitySettings = field(default_factory=ChannelIdentitySettings)

    def validation_issues(self) -> list[ValidationIssue]:
        """Return the findings as warnings (:attr:`issues`)."""
        return list(self.issues)
