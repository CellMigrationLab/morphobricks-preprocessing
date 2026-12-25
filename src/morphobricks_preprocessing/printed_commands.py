"""What the command line prints that the core knows: next commands, and why it stopped.

:func:`.shell_words.quote_word` lives in the core, which the core modules that write a command
into a fix import; the wrappers (``cli_*``) import the public API only (ADR 0014 G8), so they
take it from here. :func:`stop_sentence` is here for the same reason: it reads an error of
the core.
"""

from __future__ import annotations

import os

from .conversion_plan import WINDOWS_MAX_FOLDER, _windows
from .run.generation import PublicationIncompleteError
from .shell_words import (
    axes_option,
    by_hand_lines,
    by_hand_text,
    option_text,
    placeholder_refusal,
    quote_word,
)

__all__ = [
    "axes_option",
    "by_hand_lines",
    "by_hand_text",
    "option_text",
    "placeholder_refusal",
    "quote_word",
    "stop_sentence",
]


def stop_sentence(exc: BaseException) -> str | None:
    """Return what to print, instead of a traceback, for an error that stopped a command.

    Parameters
    ----------
    exc
        The error.

    Returns
    -------
    str or None
        For a result file another program holds, the publication's own message; for a file or
        folder Windows did not find because its path is too long, what to move; else None
        (the error is raised as it is).
    """
    if isinstance(exc, PublicationIncompleteError):
        return str(exc)
    if not isinstance(exc, FileNotFoundError):
        return None
    paths = [p for p in (exc.filename, exc.filename2) if isinstance(p, str)]
    longest = max((len(os.path.abspath(path)) for path in paths), default=0)
    if longest <= WINDOWS_MAX_FOLDER or not _windows():
        return None
    return (
        "A file the program writes would have a longer path than Windows allows: move the "
        "images and the output folder to a folder with a shorter path, then run again."
    )
