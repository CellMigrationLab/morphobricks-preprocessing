"""A brick's guard on an opened run, from the consumer manifest it ships (Spec ADR 0009, ADR 0010).

Every brick checks the run it opens against its own ``morphobricks_consumer.toml``, whatever the
run's consumer check says (ADR 0009, *The consumer's own runtime guards*). The bricks each kept a
copy of these lines; this is the one route (owner decision of 24 December 2026: shared functions
live in the Spec, preprocessing or normalization). The rules are decided by
:meth:`.run_inputs_consumer.ConsumerInputs.check_consumer`; this module only reads the file.
"""

from __future__ import annotations

from functools import cache
from importlib import resources
from typing import TYPE_CHECKING

from .consumer_manifest import FILENAME, ConsumerManifest, read_manifest_bytes

if TYPE_CHECKING:
    from .run_inputs import RunInputs


@cache
def shipped_consumer(package: str) -> ConsumerManifest:
    """Return the consumer manifest ``package`` ships beside its ``__init__.py`` (read once).

    Parameters
    ----------
    package
        The import name of the brick, for example ``"cellpatcher"``.

    Raises
    ------
    ValueError
        When the file breaks the rules of ADR 0009, with every error: a fault of the package.
    """
    reading = read_manifest_bytes(resources.files(package).joinpath(FILENAME).read_bytes())
    if reading.manifest is None:
        problems = "; ".join(issue.text() for issue in reading.errors)
        raise ValueError(f"{package}: {FILENAME} is not a valid consumer manifest: {problems}")
    return reading.manifest


def check_consumer_run(inputs: RunInputs, package: str) -> RunInputs:
    """Refuse a run that breaks what ``package``'s manifest declares; return it when it passes.

    Call it right after the run is opened, before settings, before an earlier output is reused
    and before any pixel or mask is read. Decided on the whole run from its recorded sizes.

    Parameters
    ----------
    inputs
        The opened run.
    package
        The import name of the brick.

    Raises
    ------
    ConsumerDimensionsNotAllowedError
        ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``, naming every offending image and the fix.
    ValueError
        For a manifest that is not valid (:func:`shipped_consumer`).
    """
    declared = shipped_consumer(package)
    rules = ("volume_support", "mixed_volume_support", "requires_calibration")
    inputs.check_consumer(declared.consumer, **{rule: declared.dimensions[rule] for rule in rules})
    return inputs
