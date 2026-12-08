r"""Quote one word of a printed command for the shell it is pasted into.

The next command a step prints (``morphobricks-preprocessing run ...``) is copied into a
terminal: a POSIX shell on Linux and macOS, ``cmd.exe`` or PowerShell on Windows.
:func:`shlex.quote` writes POSIX single quotes, which ``cmd.exe`` keeps as part of the word
(``'C:\data'`` is not a folder), and it quotes every Windows path for its backslash. On
Windows a word is therefore left bare when it holds only characters no Windows shell treats
specially, and otherwise put in double quotes, with the backslash rules of the Microsoft C
runtime that splits a Python program's command line (:func:`subprocess.list2cmdline`'s).

What no quoting protects on Windows (review bw, blocker B3): ``cmd.exe`` expands ``%VAR%``
inside double quotes too (and ``!VAR!`` with delayed expansion), and PowerShell expands
``$name`` and reads a backtick as its escape inside them. No one spelling is literal in both
shells, so a word holding one of these characters (:data:`EXPANDED_ON_WINDOWS`) is never
printed as if it were safe: it is printed as :data:`BY_HAND` names it, ``"<type by hand:
WORD>"``. Pasted as it is, the angle brackets make it a path no Windows folder can have, so
the command stops (no such folder) instead of running on another folder the shell made of it;
the user types the word by hand, in the shell's own quoting.
"""

from __future__ import annotations

import os
import re
import shlex

# Characters a Windows shell (cmd.exe or PowerShell) never treats specially inside a word; not
# "," (a PowerShell array) nor "@" (PowerShell splatting).
_BARE_ON_WINDOWS = re.compile(r"[\w+=:./\\-]+")
EXPANDED_ON_WINDOWS = frozenset("%!$`")
"""Characters ``cmd.exe`` (``%``, ``!`` with delayed expansion) or PowerShell (``$``, the
backtick) expand or interpret even inside double quotes."""
BY_HAND = "<type by hand: {word}>"
"""How a word no Windows quoting keeps literal is printed (inside double quotes)."""


def expanded_on_windows(word: str) -> bool:
    """Return True when a Windows shell would change ``word`` inside double quotes."""
    return not EXPANDED_ON_WINDOWS.isdisjoint(word)


def quote_word(word: str) -> str:
    """Return ``word`` quoted for the shell of this system, if it needs quoting.

    Parameters
    ----------
    word
        One argument of a printed command, such as a folder path.

    Returns
    -------
    str
        :func:`shlex.quote`'s quoting on POSIX systems; on Windows the word bare, or in
        double quotes, or, when a Windows shell would expand it (:func:`expanded_on_windows`),
        :data:`BY_HAND`'s placeholder in double quotes (see the module docstring).
    """
    if os.name != "nt":
        return shlex.quote(word)
    if _BARE_ON_WINDOWS.fullmatch(word):
        return word
    if expanded_on_windows(word):
        return _double_quoted(BY_HAND.format(word=word))
    return _double_quoted(word)


def _double_quoted(word: str) -> str:
    """Return ``word`` in double quotes, as the Microsoft C runtime splits it back."""
    quoted, backslashes = [], 0
    for char in word:
        if char == "\\":
            backslashes += 1
            continue
        if char == '"':  # the backslashes before a double quote doubled, the quote escaped
            quoted.append("\\" * (backslashes * 2 + 1) + char)
        else:
            quoted.append("\\" * backslashes + char)
        backslashes = 0
    quoted.append("\\" * (backslashes * 2))  # before the closing quote, each one doubled
    return '"' + "".join(quoted) + '"'
