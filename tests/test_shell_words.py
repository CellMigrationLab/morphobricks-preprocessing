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
from pathlib import Path, PureWindowsPath

import pytest

from morphobricks_preprocessing import shell_words
from morphobricks_preprocessing.cli import build_parser, check_status
from morphobricks_preprocessing.cli_run import completed_text
from morphobricks_preprocessing.describe_ids import id_option
from morphobricks_preprocessing.required_description import fix_text
from morphobricks_preprocessing.shell_words import quote_word
from shell_split import crt_split

WINDOWS = {
    r"C:\data\exp": r"C:\data\exp",  # bare: no Windows shell treats these specially
    "D:/runs/exp_MorphoBricks_Preprocessing": "D:/runs/exp_MorphoBricks_Preprocessing",
    "Cells=instances": "Cells=instances",
    r"C:\Users\Jane Doe\exp": r'"C:\Users\Jane Doe\exp"',
    "C:\\my folder\\": '"C:\\my folder\\\\"',  # a backslash before the closing quote doubled
    'say "hi"': '"<type the path by hand>"',  # cmd.exe: a " ends its quoting (review bw B3)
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
    if " " in word and '"' not in word or not word:  # list2cmdline: the C runtime split's inverse
        assert quoted == subprocess.list2cmdline([word])


def test_on_windows_the_printed_commands_name_the_folders_in_double_quotes(windows):
    folder = r"C:\Users\Jane Doe\exp"
    run = Path("runs") / "my run"
    assert f'masks --output "{run}"' in completed_text(run, warned=True)
    args = argparse.Namespace(
        experiment=folder, output=r"C:\out", exclude=["a b.tif"], masks=None, mask_axes=None
    )
    line = check_status(args, None, blocked=False, roles="YX", missing=False)
    assert f'run "{folder}" --output C:\\out --exclude "a b.tif" --axes YX' in line


# Review bw, blocker B3: a word a Windows shell expands is never printed as a safe literal ------

EXPANDED = [
    r"C:\data\%USERNAME%",  # cmd.exe: another folder, the user's name
    r"C:\data\%USERNAME%\exp",
    r"C:\data\run!TAG!",  # cmd.exe with delayed expansion
    r"C:\data\$HOME",  # PowerShell
    r"C:\data\costs$x y",
    r"C:\data\a`tb",  # PowerShell: the backtick escape, here a tab
    r"C:\x\$(calc)",  # PowerShell runs $( ... ) inside double quotes (review of #643)
    "C:\\x\\\u201c;calc;\u201c",  # PowerShell reads typographic quotes as double quotes
]
SHELL_SPECIAL = set('%!$`"\u201c\u201d\u201e') - {'"'}
_ENV = {"USERNAME": "jane", "TAG": "2", "HOME": r"C:\Users\jane", "x": "1"}


def _cmd(line: str, delayed: bool) -> str:
    """Expand a line as cmd.exe does: %VAR% (inside double quotes too), !VAR! when delayed."""
    import re

    line = re.sub(r"%(\w+)%", lambda m: _ENV.get(m[1], m[0]), line)
    if delayed:
        line = re.sub(r"!(\w+)!", lambda m: _ENV.get(m[1], ""), line)
    return line


def _powershell(line: str) -> str:
    """Expand a double-quoted PowerShell string: $name, and the backtick escape."""
    import re

    escapes = {"t": "\t", "n": "\n", "0": "\0"}
    line = re.sub(r"`(.)", lambda m: escapes.get(m[1], m[1]), line)
    return re.sub(r"\$(\w+)", lambda m: _ENV.get(m[1], ""), line)


@pytest.mark.parametrize("word", EXPANDED)
@pytest.mark.parametrize(
    "shell",
    [lambda s: _cmd(s, False), lambda s: _cmd(s, True), _powershell],
    ids=["cmd", "cmd /v:on", "powershell"],
)
def test_on_windows_a_pasted_word_is_the_word_or_names_no_folder(windows, word, shell):
    """The printed word, pasted, is the word itself or no legal Windows path, never another."""
    printed = quote_word(word)
    (received,) = crt_split(shell(printed))
    assert received == word or "<" in received  # "<" is in no Windows file or folder name
    assert not SHELL_SPECIAL & set(printed)  # nothing any shell expands is pasted


@pytest.mark.parametrize("word", EXPANDED)
def test_on_windows_an_expanded_word_says_to_type_it_by_hand(windows, word):
    assert quote_word(word) == '"<type the path by hand>"'
    assert shell_words.by_hand_lines(word) == [
        f"Path to type by hand where a command says <type the path by hand> (not a command): {word}"
    ]


@pytest.mark.parametrize("word", EXPANDED)
@pytest.mark.skipif(os.name == "nt", reason="the POSIX quoting")
def test_elsewhere_an_expanded_word_is_still_quoted_as_shlex_does(word):
    assert quote_word(word) == shlex.quote(word)


def _commands(text: str) -> list[str]:
    return [line for line in text.splitlines() if "morphobricks-preprocessing " in line]


@pytest.mark.parametrize("folder", EXPANDED)
def test_on_windows_a_printed_command_holds_nothing_a_shell_expands(windows, folder):
    """Review of #643: C:\\x\\$(calc) in double quotes ran calc when pasted in PowerShell.

    The command says "<type the path by hand>"; the folder is on its own line, not a command.
    """
    args = argparse.Namespace(
        experiment=folder, output=None, exclude=[], masks=None, mask_axes=None
    )
    texts = [
        check_status(args, None, blocked=False, roles="YX", missing=False),
        completed_text(Path(folder), warned=True),
        fix_text(folder),
    ]
    for text in texts:
        commands = _commands(text)
        assert commands and all("<type the path by hand>" in line for line in commands)
        assert not any(SHELL_SPECIAL & set(line) for line in commands)
        (note,) = [line for line in text.splitlines() if "(not a command)" in line]
        # The note names the whole folder; on Windows the CLI prints it with forward slashes
        # (C:/data/%USERNAME%), which names the same folder, so compare them as Windows paths.
        named = note.split("(not a command): ", 1)[1]
        assert PureWindowsPath(named) == PureWindowsPath(folder)
        assert "morphobricks-preprocessing" not in note


@pytest.mark.skipif(os.name == "nt", reason="the POSIX quoting")
def test_elsewhere_no_line_is_added():
    assert shell_words.by_hand_lines(r"/data/$(calc)") == []
    assert completed_text(Path("/data/$x"), warned=False).count("\n") == 2


_RECORD = "import json, sys; print(json.dumps(sys.argv[1:]))"


@pytest.mark.skipif(os.name != "nt", reason="native cmd.exe and PowerShell")
@pytest.mark.parametrize(
    "word", [*EXPANDED, r"C:\Users\Jane Doe\exp", "C:\\my folder\\", "a,b", "a&b", "@args"]
)
def test_native_windows_shells_receive_the_word_or_no_folder(tmp_path, monkeypatch, word):
    """Each Windows shell, as installed, given the printed word: the argv the program records."""
    import base64
    import json
    import shutil
    import sys

    for name, value in _ENV.items():
        monkeypatch.setenv(name, value)
    script = tmp_path / "record.py"
    script.write_text(_RECORD, encoding="utf-8")
    printed = quote_word(word)
    python = subprocess.list2cmdline([sys.executable, str(script)])
    # /s: cmd.exe strips the outer quotes and runs the rest as typed at its prompt.
    runs = [
        f'cmd.exe /d /s /c "{python} {printed}"',
        f'cmd.exe /d /v:on /s /c "{python} {printed}"',
    ]
    for shell in ("powershell", "pwsh"):
        if shutil.which(shell):
            command = f"& '{sys.executable}' '{script}' {printed}"
            encoded = base64.b64encode(command.encode("utf-16-le")).decode("ascii")
            runs.append([shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded])
    for argv in runs:
        out = subprocess.run(argv, capture_output=True, text=True, check=True).stdout
        (received,) = json.loads(out.strip().splitlines()[-1])
        same = os.path.normpath(received) == os.path.normpath(word)
        assert same or "<" in received, (argv, received)


def _three_images(tmp_path):
    """A described experiment of three OME-TIFF images, two in condition a."""
    import numpy as np
    import tifffile

    from morphobricks_preprocessing.cli import main

    root, out = tmp_path / "exp", tmp_path / "out"
    for name in ("a/rep1/img1", "a/rep1/img2", "b/rep1/img1"):
        path = root / f"{name}.ome.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(
            path,
            np.zeros((2, 8, 8), np.uint8),
            ome=True,
            photometric="minisblack",
            metadata={"axes": "CYX", "Channel": {"Name": ["DAPI", "Phalloidin"]}},
        )
    yes = ["--accept-ids", "--comparable", "--confirmed-on", "2026-12-03"]
    described = ["describe", str(root), "--output", str(out), "--channels", "DNA,ACTIN"]
    assert main([*described, "--image-type", "channels", *yes, "--publish"]) == 0
    return root, out


@pytest.mark.parametrize("command", ["check", "run"])
@pytest.mark.parametrize(
    "option",
    [
        ["--exclude", shell_words.BY_HAND],  # optional: no folder needs to exist (review cb B1)
        ["--exclude", "a/rep1/img1.ome.tif", "--exclude", shell_words.BY_HAND],
        ["--mask-axes", f"Cells={shell_words.BY_HAND}"],
    ],
    ids=["exclude", "second-exclude", "inside-a-word"],
)
def test_a_pasted_by_hand_placeholder_is_refused_before_anything_runs(
    tmp_path, capsys, command, option
):
    """Review cb B1: ``--exclude "<type the path by hand>"`` pasted from a Windows command.

    An exclusion need not name an existing image, so the placeholder only warned
    (``excluded_path_not_found``) and the run analysed the image the user had excluded. Every
    command now refuses a word holding the placeholder, before it reads or writes anything.
    """
    from morphobricks_preprocessing.cli import main

    root, out = _three_images(tmp_path)
    before = sorted(p.relative_to(out) for p in out.rglob("*"))
    capsys.readouterr()
    assert main([command, str(root), "--output", str(out), *option]) == 1
    said = capsys.readouterr().out
    assert "(typed_by_hand_placeholder)" in said
    assert option[-2] in said  # names the option to correct
    assert sorted(p.relative_to(out) for p in out.rglob("*")) == before  # nothing written


@pytest.mark.parametrize("command", ["check", "run"])
def test_the_same_command_with_the_word_typed_runs(tmp_path, capsys, command):
    """The positive: the literal word the note gives is accepted (here an ordinary exclusion)."""
    from morphobricks_preprocessing.cli import main

    root, out = _three_images(tmp_path)
    capsys.readouterr()
    excluded = ["--exclude", "a/rep1/img1.ome.tif"]
    assert main([command, str(root), "--output", str(out), *excluded]) == 0
    assert "typed_by_hand_placeholder" not in capsys.readouterr().out


def test_on_windows_check_names_every_word_to_type_by_hand_mask_axes_included(windows):
    """Review cb B1: the ``--mask-axes`` word was quoted as by hand but not listed to type."""
    args = argparse.Namespace(
        experiment=r"C:\data\exp",
        output=None,
        exclude=["a/%TAG%.tif"],
        masks=None,
        mask_axes={"Cells$": "YX"},
    )
    text = check_status(args, None, blocked=False, roles="YX", missing=False)
    notes = [line.split(": ", 1)[1] for line in text.splitlines() if "(not a command)" in line]
    assert notes == ["a/%TAG%.tif", "Cells$=YX"]


def test_a_printed_value_that_starts_with_a_dash_stays_with_its_option():
    """A condition folder may be named ``-dox``: ``--exclude -dox/r1/a.tif`` is not read back."""
    image = "-dox/r1/a.tif"
    args = argparse.Namespace(
        experiment="exp", output="-out", exclude=[image], masks="-masks", mask_axes={"-Cells": "YX"}
    )
    text = check_status(args, None, blocked=False, roles="YX", missing=False)
    (line,) = [line for line in text.splitlines() if "preprocessing run" in line]
    read = build_parser().parse_args(shlex.split(line)[1:])
    assert (read.output, read.exclude, read.masks) == ("-out", [image], "-masks")
    assert read.mask_axes == ["-Cells=YX"]
    assert id_option("-dox", "minus_dox") == "--id=-dox=minus_dox"
    assert id_option("control", "ctrl") == "--id control=ctrl"
