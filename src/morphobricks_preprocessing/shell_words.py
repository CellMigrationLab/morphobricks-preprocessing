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
``$name`` and runs ``$(...)`` and reads a backtick as its escape inside them; it also reads the
typographic quotes (U+201C, U+201D, U+201E) as double quotes, and a ``"`` inside the word ends
``cmd.exe``'s quoting. No one spelling is literal in both shells, so a word holding one of these
characters (:data:`TYPED_BY_HAND`) is never put in a command: the command says :data:`BY_HAND`
instead (no character any shell expands), and :func:`by_hand_lines` gives the word itself on a
separate line that is not a command, for the user to type in the shell's own quoting.

A command pasted as it is must then stop: an experiment or output folder named :data:`BY_HAND`
does not exist, but an optional word, such as an ``--exclude`` path, need not name anything
(review cb, blocker B1: the run warned ``excluded_path_not_found`` and analysed the image the user
had excluded). The command line therefore refuses every word holding :data:`BY_HAND`
(:func:`placeholder_refusal`) before it reads or writes anything.
"""

from __future__ import annotations

import os
import re
import shlex
from collections.abc import Sequence

# Characters a Windows shell (cmd.exe or PowerShell) never treats specially inside a word; not
# "," (a PowerShell array) nor "@" (PowerShell splatting).
_BARE_ON_WINDOWS = re.compile(r"[\w+=:./\\-]+")
TYPED_BY_HAND = frozenset('%!$`"\u201c\u201d\u201e')
"""Characters ``cmd.exe`` (``%``, ``!`` with delayed expansion, ``"``) or PowerShell (``$``, the
backtick, the double quotes) expand or interpret even inside double quotes."""
BY_HAND = "<type the path by hand>"
"""What a command says, in double quotes, for a word no Windows quoting keeps literal."""


def typed_by_hand(word: str) -> bool:
    """Return True when the printed commands say :data:`BY_HAND` for ``word`` (Windows only)."""
    return os.name == "nt" and not TYPED_BY_HAND.isdisjoint(word)


def by_hand_lines(*words: str) -> list[str]:
    """Return one line per word a command printed as :data:`BY_HAND`: the word to type.

    Empty on POSIX systems and when no word needs it. Each line is text, not a command: it
    names the word to type, in the shell's own quoting, where the command says
    ``"<type the path by hand>"``.
    """
    seen = dict.fromkeys(word for word in words if typed_by_hand(word))
    said = f"Path to type by hand where a command says {BY_HAND} (not a command): "
    return [said + word for word in seen]


def by_hand_text(*words: str) -> str:
    """Return :func:`by_hand_lines` as text to add after a message, or "" when there is none."""
    return "".join(f"\n{line}" for line in by_hand_lines(*words))


def placeholder_refusal(argv: Sequence[str]) -> str | None:
    """Return the refusal of a command line holding :data:`BY_HAND`, or None (review cb B1).

    The message names the option whose word was pasted as the placeholder (``--exclude``), or
    "a folder" for a positional word, and says to type the word the note gives instead.
    """
    for index, word in enumerate(argv):
        if BY_HAND not in word:
            continue
        option, _, _ = word.partition("=")
        if not option.startswith("-") or BY_HAND in option:
            before = argv[index - 1] if index else ""
            option = before if before.startswith("-") else "a folder"
        return (
            f"The command still says {BY_HAND} (for {option}): type the word the line "
            "'Path to type by hand' gives in its place, in your shell's own quoting, then run "
            "the command again. Nothing was read or written (typed_by_hand_placeholder)."
        )
    return None


def option_text(option: str, word: str) -> str:
    """Return ``option`` and its value, quoted, so that the command line reads them back.

    A value that starts with ``-`` (a condition folder named ``-dox``) would be read as another
    option, so it is joined to its own: ``--exclude=-dox/r1/a.tif``.
    """
    return f"{option}{'=' if word.startswith('-') else ' '}{quote_word(word)}"


def axes_option(roles: str) -> str:
    """Return ``--axes ROLES`` so that the command line reads it: ``--axes=-YX`` for ``-YX``."""
    return option_text("--axes", roles)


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
        double quotes, or, when a Windows shell would expand it (:func:`typed_by_hand`),
        :data:`BY_HAND` in double quotes (see the module docstring).
    """
    if os.name != "nt":
        return shlex.quote(word)
    if _BARE_ON_WINDOWS.fullmatch(word):
        return word
    if typed_by_hand(word):
        return f'"{BY_HAND}"'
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
