"""The image bank in a run (:mod:`..image_bank`): refused before any pixel is read, written last.

The bank is read through ``RunInputs``, which imports this package: it is imported when used.
"""

from __future__ import annotations

import logging
from pathlib import Path

from ..validation import ValidationIssue
from .preflight import Preflight
from .result import RunResult
from .state import RunOptions

logger = logging.getLogger(__name__)


def bank_refusals(
    options: RunOptions, pre: Preflight, image_type: str | None, output: Path
) -> list[ValidationIssue]:
    """Return why the image bank asked for cannot be written, from the headers and the disk."""
    if not options.image_bank:
        return []
    from ..image_bank import bank_refusal, bank_text, planned_bank

    need = planned_bank(pre, image_type, output)
    logger.info(bank_text(*need))
    found = bank_refusal(*need, output)
    return [] if found is None else [found]


def bank_step(result: RunResult, options: RunOptions) -> RunResult:
    """Write the image bank of a run that published its results, when it was asked for."""
    if not options.image_bank:
        return result
    from ..image_bank import with_bank

    return with_bank(result, options.memory_limit, options.checking)
