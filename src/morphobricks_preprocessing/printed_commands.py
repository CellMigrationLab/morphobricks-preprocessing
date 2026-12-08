"""The quoting of the next commands the command line prints, for the wrappers.

:func:`.shell_words.quote_word` lives in the core, which the core modules that write a command
into a fix import; the wrappers (``cli_*``) import the public API only (ADR 0014 G8), so they
take it from here.
"""

from __future__ import annotations

from .shell_words import quote_word

__all__ = ["quote_word"]
