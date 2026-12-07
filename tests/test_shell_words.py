"""The next command printed is quoted for the shell of the system (Windows CI).

``shlex.quote`` wrote POSIX single quotes, which ``cmd.exe`` keeps as part of the word, around
every Windows path (for its backslashes): the printed ``run 'C:\\data\\exp'`` named no folder.
On Windows a word is now bare when no Windows shell treats it specially, else double-quoted as
:func:`subprocess.list2cmdline` does; elsewhere it is still :func:`shlex.quote`'s.
"""

import argparse
import os
import shlex
import subprocess
import types
from pathlib import Path

import pytest

from morphobricks_preprocessing import shell_words
from morphobricks_preprocessing.cli import check_status
from morphobricks_preprocessing.cli_run import completed_text
from morphobricks_preprocessing.shell_words import quote_word

WINDOWS = {
    r"C:\data\exp": r"C:\data\exp",  # bare: no Windows shell treats these specially
    "D:/runs/exp_MorphoBricks_Preprocessing": "D:/runs/exp_MorphoBricks_Preprocessing",
    "Cells=instances": "Cells=instances",
    r"C:\Users\Jane Doe\exp": r'"C:\Users\Jane Doe\exp"',
    "C:\\my folder\\": '"C:\\my folder\\\\"',  # a backslash before the closing quote doubled
    'say "hi"': '"say \\"hi\\""',
    "": '""',
    "a&b": '"a&b"',  # cmd.exe would run b
    "a,b": '"a,b"',  # PowerShell: an array of two words
    "@args": '"@args"',  # PowerShell: splatting
}


@pytest.fixture
def windows(monkeypatch):
    """Quote as on Windows (only ``os.name`` of the module: pathlib stays this system's)."""
    monkeypatch.setattr(shell_words, "os", types.SimpleNamespace(name="nt"))


@pytest.mark.skipif(os.name == "nt", reason="the POSIX quoting")
@pytest.mark.parametrize("word", WINDOWS)
def test_elsewhere_a_word_is_quoted_as_shlex_does(word):
    assert quote_word(word) == shlex.quote(word)


@pytest.mark.parametrize(("word", "quoted"), WINDOWS.items())
def test_on_windows_a_word_is_bare_or_in_double_quotes(windows, word, quoted):
    assert quote_word(word) == quoted
    if " " in word or '"' in word or not word:  # list2cmdline: the C runtime split's inverse
        assert quoted == subprocess.list2cmdline([word])


def test_on_windows_the_printed_commands_name_the_folders_in_double_quotes(windows):
    folder = r"C:\Users\Jane Doe\exp"
    run = Path("runs") / "my run"
    assert f'masks --output "{run}"' in completed_text(run)
    args = argparse.Namespace(
        experiment=folder, output=r"C:\out", exclude=["a b.tif"], masks=None, mask_axes=None
    )
    line = check_status(args, None, blocked=False, roles="YX", missing=False)
    assert f'run "{folder}" --output C:\\out --exclude "a b.tif" --axes YX' in line
