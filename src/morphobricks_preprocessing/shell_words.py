r"""Quote one word of a printed command for the shell it is pasted into.

The next command a step prints (``morphobricks-preprocessing run ...``) is copied into a
terminal: a POSIX shell on Linux and macOS, ``cmd.exe`` or PowerShell on Windows.
:func:`shlex.quote` writes POSIX single quotes, which ``cmd.exe`` keeps as part of the word
(``'C:\data'`` is not a folder), and it quotes every Windows path for its backslash. On
Windows a word is therefore left bare when it holds only characters no Windows shell treats
specially, and otherwise put in double quotes, with the backslash rules of the Microsoft C
runtime that splits a Python program's command line (:func:`subprocess.list2cmdline`'s).

What no quoting protects on Windows: ``cmd.exe`` expands ``%VAR%`` inside double quotes too, and
PowerShell expands ``$name`` and reads a backtick as its escape inside them. A path holding one
of these has to be typed by hand there.
"""

from __future__ import annotations

import os
import re
import shlex

# Characters a Windows shell (cmd.exe or PowerShell) never treats specially inside a word; not
# "," (a PowerShell array) nor "@" (PowerShell splatting).
_BARE_ON_WINDOWS = re.compile(r"[\w+=:./\\-]+")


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
        double quotes (see the module docstring).
    """
    if os.name != "nt":
        return shlex.quote(word)
    if _BARE_ON_WINDOWS.fullmatch(word):
        return word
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
