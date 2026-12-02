"""A consumer's declared Z and calibration rules, checked against a run (Spec ADR 0009, ADR 0010).

The minimal part of Spec ADR 0009's consumer manifest that the volume hand-off needs: the rules
``volume_support`` (``none``, ``planes`` or ``volumes``; O9, ADR 0010 VZ13),
``mixed_volume_support`` and ``requires_calibration`` (``x``, ``y``, ``z``; O10, VZ14), applied
to the run's recorded sizes and calibration (``Fov.z_count``, the version 7 ``pixel_sizes``).
The discovery of a consumer's ``morphobricks_consumer.toml``, its pinned check at ``describe``
and the run, and the ``consumer_check`` record are not implemented here: a consumer passes its
declared rules, as its own runtime guard (ADR 0009 "The consumer's own runtime guards").

- :func:`capabilities_for` maps a ``volume_support`` word to the resolver's boolean
  ``Capabilities.volume_support`` (CM5 routing): ``volumes`` is True, ``none`` and ``planes``
  False (so a whole ``volume`` request of a ``planes`` consumer is ``A_VOLUME_NOT_SUPPORTED``).
- :func:`dimension_refusal` returns the one ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED`` listing every
  offending image (FOV key, path) with every kind found in it (``volume``, ``calibration``),
  then the run-level kind ``mixed_volumes`` with both groups in full and their counts, or None.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from .manifest_volume import AXIS_UNCALIBRATED
from .run_inputs_error import RunInputsError
from .run_inputs_request import Capabilities

NONE = "none"
PLANES = "planes"
VOLUMES = "volumes"
VOLUME_SUPPORT = (NONE, PLANES, VOLUMES)
AXES = ("x", "y", "z")
CODE = "R_CONSUMER_DIMENSIONS_NOT_ALLOWED"


class ConsumerDimensionsNotAllowedError(RunInputsError):
    """``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``: the run breaks a consumer's declared rules."""

    code = CODE


def check_rules(
    volume_support: object, mixed_volume_support: object, requires_calibration: object
) -> tuple[str, bool, tuple[str, ...]]:
    """Refuse malformed rules (``ValueError``), as ADR 0009's file rules would.

    ``volume_support`` is one of ``none``, ``planes``, ``volumes`` (a boolean is refused, never
    mapped); ``mixed_volume_support`` a ``bool``, not ``True`` with ``none`` (a self-withdrawn
    permission); ``requires_calibration`` a tuple or list of distinct ``x``, ``y``, ``z``.
    """
    if not isinstance(volume_support, str) or volume_support not in VOLUME_SUPPORT:
        raise ValueError(f"volume_support must be one of {VOLUME_SUPPORT}, not {volume_support!r}")
    if not isinstance(mixed_volume_support, bool):
        raise ValueError(f"mixed_volume_support must be a bool, not {mixed_volume_support!r}")
    if mixed_volume_support and volume_support == NONE:
        raise ValueError("mixed_volume_support = true with volume_support = 'none' admits no mix")
    axes = tuple(requires_calibration) if isinstance(requires_calibration, list | tuple) else None
    if axes is None or any(a not in AXES for a in axes) or len(set(axes)) != len(axes):
        raise ValueError(
            f"requires_calibration must list distinct x, y, z, not {requires_calibration!r}"
        )
    return volume_support, mixed_volume_support, axes


def capabilities_for(volume_support: str, **others: bool) -> Capabilities:
    """Return the resolver's ``Capabilities`` of a consumer declaring ``volume_support`` (CM5)."""
    check_rules(volume_support, False, ())
    return Capabilities(volume_support=volume_support == VOLUMES, **others)


def dimension_refusal(
    consumer: str,
    images: Sequence[tuple[tuple[str, ...], str, int, Mapping[str, object]]],
    rules: tuple[str, bool, tuple[str, ...]],
) -> ConsumerDimensionsNotAllowedError | None:
    """Return the one refusal of a run for a consumer's declared rules, or None.

    Parameters
    ----------
    consumer
        The consumer's ID, named in the message.
    images
        Each included image as ``(fov_key, path, z_count, pixel_sizes)`` with the sizes as
        ``RunInputs.pixel_sizes`` gives them (``source`` and ``reason``).
    rules
        :func:`check_rules`' answer.
    """
    volume_support, mixed, axes = rules
    ordered = sorted(images, key=lambda i: (tuple(i[0]), i[1]))
    lines = []
    for key, path, z_count, sizes in ordered:
        kinds = []
        if volume_support == NONE and z_count > 1:
            kinds.append(f"volume: Z = {z_count}, consumer allows Z = 1")
        for axis in axes:
            size = sizes.get(axis.upper())
            if getattr(size, "reason", None) == AXIS_UNCALIBRATED:
                kinds.append(
                    f"calibration: {axis} step {size.source} ({AXIS_UNCALIBRATED}, axis "
                    f"{axis}), consumer requires {', '.join(axes)}"
                )
        if kinds:
            lines.append(f"  - {tuple(key)!r} {path}: {'; '.join(kinds)}")
    lines.extend(_mixed(ordered, volume_support, mixed))
    if not lines:
        return None
    return ConsumerDimensionsNotAllowedError(
        f"The run breaks the declared rules of the consumer {consumer!r}:\n"
        + "\n".join(lines)
        + "\nNothing is dropped, sliced, projected or converted. Choose another consumer, "
        "project the stacks, split the experiment, or state the missing steps in "
        f"calibration.csv and run again ({CODE})."
    )


def _mixed(images: Iterable[tuple], volume_support: str, mixed: bool) -> list[str]:
    """Return the ``mixed_volumes`` lines: both groups in full, then the counts (ADR 0009 B7)."""
    images = list(images)
    volumes = [i for i in images if i[2] > 1]
    planes = [i for i in images if i[2] <= 1]
    if mixed or volume_support == NONE or not volumes or not planes:
        return []  # with none, each volume is refused as kind volume, the mix not again
    return [
        "  mixed_volumes: the run holds plane images and volumes, and the consumer takes one "
        "kind per run; volumes:",
        *(f"    - {tuple(k)!r} {p}: Z = {z}" for k, p, z, _ in volumes),
        "    plane images:",
        *(f"    - {tuple(k)!r} {p}" for k, p, _, _ in planes),
        f"    {len(volumes)} volume(s), {len(planes)} plane image(s)",
    ]


class ConsumerInputs:
    """``RunInputs.check_consumer``: a consumer's declared rules against this run."""

    def check_consumer(
        self,
        consumer: str,
        *,
        volume_support: str,
        mixed_volume_support: bool,
        requires_calibration: Sequence[str],
    ) -> None:
        """Refuse this run for a consumer whose declared rules it breaks; None when it passes.

        The consumer's own runtime guard (Spec ADR 0009, every route): call it before any
        read, with the rules of its consumer manifest.

        Raises
        ------
        ValueError
            For malformed rules (:func:`check_rules`).
        ConsumerDimensionsNotAllowedError
            ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``, listing every offending image and kind.
        """
        rules = check_rules(volume_support, mixed_volume_support, requires_calibration)
        images = [(f.key, f.relative_path, f.z_count, self.pixel_sizes(f)) for f in self.fovs()]
        refusal = dimension_refusal(consumer, images, rules)
        if refusal is not None:
            raise refusal
