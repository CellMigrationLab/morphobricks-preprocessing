"""Find, run and compare the complete examples of the documentation (Spec ADR 0016 S2).

A complete example is the fenced block directly under ``<!-- example: NAME -->`` (Python) or
``<!-- example: NAME-cli -->`` (the command line), in whichever page holds it. Python blocks run
with ``exec`` in the current folder; command-line blocks run line by line through the console
script's ``main``, never through a shell. Each test starts in a fresh folder holding only the
inputs the page draws.
"""

from __future__ import annotations

import re
import shlex
import shutil
import sys
from pathlib import Path

from manifest_digests import checked_manifest_digest
from morphobricks_preprocessing.cli import main
from test_python_api import _ome
from test_route_equivalence import VOLATILE, _report_text

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ADVANCED = DOCS / "advanced"
COMMAND = "morphobricks-preprocessing"
MARKER = re.compile(r"<!-- example: ([a-z0-9-]+) -->\n```(\w+)\n(.*?)```", re.S)

sys.path.insert(0, str(ROOT / "tools" / "gates"))  # the vendored Spec helpers (tools/gates.PIN)

from equivalence import assert_routes_identical, read_output  # noqa: E402


def examples(page: Path) -> dict[str, tuple[str, str]]:
    """Every marked example of ``page``: name -> (language, code)."""
    text = page.read_text(encoding="utf-8")
    found = {name: (language, code) for name, language, code in MARKER.findall(text)}
    assert len(found) == text.count("<!-- example: "), f"a marker of {page.name} has no fence"
    return found


def example(page: Path, name: str, language: str = "python") -> str:
    found = examples(page)
    assert name in found, f"no example {name} in {page.name}"
    assert found[name][0] == language, (name, found[name][0])
    return found[name][1]


def run_python(page: Path, name: str) -> dict:
    namespace: dict = {}
    exec(compile(example(page, name), f"{page.name} {name}", "exec"), namespace)
    return namespace


def commands(page: Path, name: str) -> list[list[str]]:
    """The command lines of a ``bash`` example, continuations joined, as argument lists."""
    lines = example(page, name, "bash").replace("\\\n", " ").splitlines()
    return [shlex.split(line) for line in lines if line.strip()]


def run_command(words: list[str]) -> None:
    assert words[0] == COMMAND, words
    assert main(words[1:]) == 0, words


def run_cli(page: Path, name: str) -> None:
    for words in commands(page, name):
        run_command(words)


def experiment(folder: Path, name: str = "my_experiment", conditions=("ctrl", "treated")) -> Path:
    """The documented experiment: each condition, repeat_1, image_01 and image_02."""
    for condition in conditions:
        for j in (1, 2):
            _ome(folder / name / condition / "repeat_1" / f"image_0{j}.tif", seed=j)
    return folder / name


def copy(source: Path, folder: Path) -> Path:
    """A copy of ``source`` in ``folder``, so that two routes read the same bytes."""
    return Path(shutil.copytree(source, folder / source.name))


def written(output: Path, experiment_root: Path, run: bool = True) -> dict:
    """Every file of ``output``, volatile fields masked, as the route-equivalence tests read it."""
    if run:
        checked_manifest_digest(output)  # every reference is its own manifest's, then masked
    return read_output(output, VOLATILE.with_roots(experiment_root))


def assert_same(routes: dict) -> None:
    assert_routes_identical(routes, compare={"discovery_report.txt": _report_text})
