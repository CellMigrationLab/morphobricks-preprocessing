"""``RunInputs.check_consumer``: a brick's own guard of what it declares (Spec ADR 0010 VC10).

A consumer manifest's rules are checked early when the user picks the consumer
(:mod:`.consumer_check`); a run made without a pick was checked for none. So every brick also
guards itself, on every route and before any read (Spec ADR 0009, *The consumer's own runtime
guards*): it passes its declared ``volume_support``, ``mixed_volume_support`` and
``requires_calibration``, and a run breaking them is refused with every offending image. The
rules are the early check's own (:func:`.consumer_rules.offences`), read from the recorded
sizes and calibration; no pixel is read. :meth:`ConsumerInputs.check_consumer_file` takes the
values from the file the brick ships, so that the brick repeats neither them nor the reading.
"""

from __future__ import annotations

from collections.abc import Sequence
from importlib import resources
from typing import TYPE_CHECKING, Self

from .consumer_manifest import FILENAME, read_manifest_bytes
from .consumer_rules import DIMENSIONS_NOT_ALLOWED, ImageFacts, offence_lines, offences
from .manifest_versions import CLOSED_VERSIONS
from .recorded_sizes import PIXELS
from .run_inputs_error import RunInputsError
from .run_inputs_request import Capabilities
from .shell_words import by_hand_text, quote_word
from .validation import plural

if TYPE_CHECKING:
    from .run_inputs import RunInputs

NONE, PLANES, VOLUMES = "none", "planes", "volumes"
VOLUME_SUPPORT = (NONE, PLANES, VOLUMES)
AXES = ("x", "y", "z")
_NOT_ASKED = {"time_support": True, "rgb_support": True, "multichannel_support": True}
"""The rules :meth:`ConsumerInputs.check_consumer` does not take: never an offence here."""


class ConsumerDimensionsNotAllowedError(RunInputsError):
    """``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``: the run breaks a consumer's declared rules."""

    code = DIMENSIONS_NOT_ALLOWED


def capabilities_for(volume_support: str, **others: bool) -> Capabilities:
    """Return the resolver's :class:`.Capabilities` of a consumer declaring ``volume_support``.

    ``"volumes"`` takes a whole volume as one selection; ``"none"`` and ``"planes"`` do not (the
    resolver cannot tell those two apart: :meth:`ConsumerInputs.check_consumer` does).

    Parameters
    ----------
    volume_support
        ``"none"``, ``"planes"`` or ``"volumes"``, as the consumer's manifest declares it.
    others
        The other capabilities, by name.
    """
    _volume_word(volume_support)
    return Capabilities(volume_support=volume_support == VOLUMES, **others)


def _volume_word(value: object) -> None:
    """Refuse anything but the three words (a boolean is never read as one of them)."""
    if not isinstance(value, str) or value not in VOLUME_SUPPORT:
        raise ValueError(f"volume_support must be one of {VOLUME_SUPPORT}, not {value!r}")


def _rules(
    volume_support: object, mixed_volume_support: object, requires_calibration: object
) -> dict[str, object]:
    """Return the rules as ``[dimensions]`` holds them, refusing what its file rules refuse."""
    _volume_word(volume_support)
    if not isinstance(mixed_volume_support, bool):
        raise ValueError(f"mixed_volume_support must be a bool, not {mixed_volume_support!r}")
    if mixed_volume_support and volume_support == NONE:
        raise ValueError("mixed_volume_support is true, but volume_support 'none' takes no mix")
    axes = requires_calibration if isinstance(requires_calibration, list | tuple) else (None,)
    if any(axis not in AXES for axis in axes) or len(set(axes)) != len(axes):
        raise ValueError(
            f"requires_calibration must list distinct x, y, z, not {requires_calibration!r}"
        )
    return {
        **_NOT_ASKED,
        "volume_support": volume_support,
        "mixed_volume_support": mixed_volume_support,
        "requires_calibration": list(axes),
    }


class ConsumerInputs:
    """``RunInputs.check_consumer``, mixed into ``RunInputs``."""

    def check_consumer(
        self,
        consumer: str,
        *,
        volume_support: str,
        mixed_volume_support: bool,
        requires_calibration: Sequence[str],
    ) -> None:
        """Refuse this run when it breaks what the consumer declares; return None when it passes.

        Call it before any read, and before reusing an earlier result, with the values of the
        consumer's own manifest.

        Parameters
        ----------
        consumer
            The consumer's ID, for the message.
        volume_support
            ``"none"``, ``"planes"`` or ``"volumes"``.
        mixed_volume_support
            Whether one run may hold both plane images and volumes.
        requires_calibration
            The axes (``"x"``, ``"y"``, ``"z"``) that need a step in a length unit; ``"z"``
            concerns volumes only.

        Raises
        ------
        ValueError
            For rules a consumer manifest could not declare.
        ConsumerDimensionsNotAllowedError
            ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``, naming every offending image and why.
        RunInputsError
            When a calibration is needed and the run's manifest is of an earlier version: its
            null source is never read as ``unknown`` (ADR 0010).
        """
        rules = _rules(volume_support, mixed_volume_support, requires_calibration)
        if rules["requires_calibration"] and self.manifest.manifest_version not in CLOSED_VERSIONS:
            raise RunInputsError(
                f"{consumer} needs to know which images have a pixel size, and this run was made "
                "by an earlier version of preprocessing, which did not record the images that "
                "have none. Run preprocessing again into the same output folder."
            )
        images = [
            ImageFacts(
                "/".join(fov.key),
                fov.relative_path,
                {"Z": fov.z_count, "T": fov.t_count, "C": fov.c_count},
                None,
                pixel_sizes=self._facts(fov),
            )
            for fov in self.fovs()
        ]
        found, mixed = offences(rules, images)
        if found or mixed is not None:
            raise ConsumerDimensionsNotAllowedError(
                f"{consumer} cannot use this run: {' | '.join(offence_lines(found, mixed))}. "
                "Nothing was dropped, sliced, projected or converted. Use another tool, or "
                "leave those images out, project the stacks or state the pixel sizes in "
                f"calibration.csv, and run preprocessing again ({DIMENSIONS_NOT_ALLOWED})."
            )

    def check_consumer_file(self, package: str) -> Self:
        """Return this run, or refuse it when it breaks the package's own consumer manifest.

        :meth:`check_consumer` with the consumer's ID and rules read from the
        ``morphobricks_consumer.toml`` beside the ``__init__.py`` of ``package`` (its import name).

        Raises
        ------
        ValueError
            For a file that is no valid consumer manifest, naming its errors.
        ConsumerDimensionsNotAllowedError, RunInputsError
            As :meth:`check_consumer`.
        """
        reading = read_manifest_bytes(resources.files(package).joinpath(FILENAME).read_bytes())
        if reading.manifest is None:
            errors = "; ".join(issue.text() for issue in reading.errors)
            raise ValueError(f"{FILENAME} of {package} is not valid: {errors}")
        rules = reading.manifest.dimensions
        self.check_consumer(
            reading.manifest.consumer,
            volume_support=rules["volume_support"],
            mixed_volume_support=rules["mixed_volume_support"],
            requires_calibration=rules["requires_calibration"],
        )
        return self

    def _facts(self, fov: object) -> tuple[dict[str, object], ...]:
        """Return an image's recorded calibration as :func:`.consumer_rules.offences` reads it."""
        sizes = self.pixel_sizes(fov).values()
        return tuple({**size.to_dict(), "reason": size.reason} for size in sizes)


__all__ = ["ConsumerDimensionsNotAllowedError", "ConsumerInputs", "capabilities_for"]

MOST_TARGETS = 10
"""The most folders and images one printed ``calibrate`` command names."""


def missing_pixel_size_message(inputs: RunInputs, brick: str) -> str | None:
    """Return the one warning a brick gives about images whose pixel size is not known (#815).

    MorphoRelate and MorphoObjects each kept a copy of this text. The brick decides when to say
    it, and says it on every run: Python's default filter shows a repeated ``warnings.warn``
    from one place only once.

    Parameters
    ----------
    inputs
        The opened run.
    brick
        The brick's name, as the text shows it (``"MorphoRelate"``).

    Returns
    -------
    str or None
        How many images have no size, what that means for the brick's numbers, and the commands
        that state it for these images only, with the run's own paths. None when every image
        has an X and a Y size in a length unit or is stated in pixels.
    """
    fovs = inputs.fovs()
    without: dict[bool, list[str]] = {True: [], False: []}
    for fov in fovs:
        sizes = inputs.pixel_sizes(fov).items()
        unknown = (
            s.source != PIXELS and s.micrometers() is None for r, s in sizes if r in ("X", "Y")
        )
        without[any(unknown)].append(fov.relative_path)
    if not without[True]:
        return None
    lacking, targets = len(without[True]), _size_targets(without[True], without[False])
    command = "morphobricks-preprocessing"
    experiment = quote_word(str(inputs.experiment_root))
    output = f"--output {quote_word(str(inputs.output_folder))}"
    shown = targets[:MOST_TARGETS]
    stated = " ".join(f"--size {quote_word(t)} XY SIZE um" for t in shown)
    lines = [f"{command} calibrate {experiment} {output} {stated}"]
    lines.append(f"{command} run {experiment} {output}")
    if inputs.masks_root is not None:
        lines[1] += f" --masks {quote_word(str(inputs.masks_root))}"
        lines.append(f"{command} masks {experiment} {output}")
    have = "has" if lacking == 1 else "have"
    more = ""
    if len(targets) > len(shown):
        more = (
            f"The command names the first {len(shown)} of {len(targets):,} folders and images; "
            "this message then names the next ones.\n"
        )
    return (
        f"{lacking:,} of {plural(len(fovs), 'image')} {have} no pixel size in micrometres along "
        f"X, Y or both. {brick}'s lengths and areas for them are in pixels and cannot be compared "
        "with those of a run in micrometres. If you know the size, state it (SIZE is the length "
        f"of one pixel), then run preprocessing and {brick} again, {brick} with a new --output:\n"
        + more
        + "\n".join(f"  {line}" for line in lines)
        + by_hand_text(str(inputs.experiment_root), str(inputs.output_folder), *shown)
    )


def _size_targets(lacking: list[str], others: list[str]) -> list[str]:
    """Return the fewest ``calibrate`` targets that hold every image of ``lacking`` and no other.

    ``.`` only when no image has a size: a statement replaces the size an image's header gives.
    """
    if not others:
        return ["."]
    kept = {parent for path in others for parent in _folders(path)}
    return list(
        dict.fromkeys(
            next((folder for folder in _folders(path) if folder not in kept), path)
            for path in lacking
        )
    )


def _folders(path: str) -> list[str]:
    """Return the folders holding a relative path, the outermost first."""
    parts = path.split("/")
    return ["/".join(parts[:n]) for n in range(1, len(parts))]
