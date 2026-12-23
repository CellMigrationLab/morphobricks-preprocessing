"""Split a printed command into its arguments, as the shell of this system hands them over.

``shlex.split`` reads a command by the POSIX rules: on Windows it takes the backslashes out of
``C:\\data\\exp``, which no Windows shell does. The tests that run the commands a step prints
split them here, by the rules of the system the command was printed for.
"""

import os
import shlex


def split_command(line: str) -> list[str]:
    """Return the words of a printed command: the C runtime's split on Windows, else shlex's."""
    return crt_split(line) if os.name == "nt" else shlex.split(line)


def crt_split(line: str) -> list[str]:
    """Split a command line as the Microsoft C runtime does (the inverse of list2cmdline)."""
    words, word, quoted, backslashes, started = [], [], False, 0, False
    for char in line:
        if char == "\\":
            backslashes += 1
            continue
        if char == '"':
            word.append("\\" * (backslashes // 2))
            if backslashes % 2:
                word.append('"')
            else:
                quoted, started = not quoted, True
        elif char in " \t" and not quoted:
            word.append("\\" * backslashes)
            if word != [""] * len(word) or started:
                words.append("".join(word))
            word, started = [], False
        else:
            word.append("\\" * backslashes + char)
        backslashes = 0
    word.append("\\" * backslashes)
    if "".join(word) or started:
        words.append("".join(word))
    return words
