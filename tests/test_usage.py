"""``docs/usage.md`` works as written (Spec ADR 0016 S2, S3 amendment).

The page presents each example twice, Python first, each in its own collapsed ``<details>``
section: the first analysis (``<!-- usage: first-analysis -->`` and ``first-analysis-cli``) and
the settings workflow (``settings`` and ``settings-cli``).

The first-analysis Python block is a copy of the Python guide's quick start
(``docs/advanced/python.md``, the example marked ``quick-start``, which
``tests/test_python_docs.py`` runs too); this test keeps the two byte-identical, so the copy
cannot drift. Every block runs on the experiment the page draws (two conditions, one biological
repeat, two images each), in a fresh folder holding only those images. The command-line blocks
run each line through the console script's ``main``; the files the two routes write are
compared by the Spec's equivalence rules, as in ``tests/test_route_equivalence.py``.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest

import morphobricks_preprocessing as mp
from doc_examples import example
from manifest_digests import checked_manifest_digest
from morphobricks_preprocessing.cli import main
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import _ome
from test_route_equivalence import COMPARE, VOLATILE

# The Spec's shared helpers, vendored with the ADR 0014 gates (tools/gates.PIN).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "gates"))

from equivalence import assert_routes_identical, read_output  # noqa: E402

DOCS = Path(__file__).resolve().parents[1] / "docs"
USAGE = DOCS / "usage.md"
OUTPUT = "my_experiment_MorphoBricks_Preprocessing"
COMMAND = "morphobricks-preprocessing"


def block(name: str, language: str = "python") -> str:
    """Return the code of the ``language`` block directly under ``<!-- usage: name -->``."""
    text = USAGE.read_text(encoding="utf-8")
    found = re.search(rf"<!-- usage: {re.escape(name)} -->\n```{language}\n(.*?)```", text, re.S)
    assert found, f"no {language} block directly under <!-- usage: {name} -->"
    return found.group(1)


def first_analysis() -> str:
    """Return the code of the marked block of ``docs/usage.md``."""
    return block("first-analysis")


def commands(name: str) -> list[list[str]]:
    """The command lines of a marked ``bash`` block, continuations joined, as argument lists."""
    lines = block(name, "bash").replace("\\\n", " ").splitlines()
    return [shlex.split(line) for line in lines if line.strip()]


def run_python(name: str) -> dict:
    namespace: dict = {}
    exec(compile(block(name), f"docs/usage.md {name}", "exec"), namespace)
    return namespace


def run_cli(name: str) -> None:
    for words in commands(name):
        assert words[0] == COMMAND, words
        assert main(words[1:]) == 0, words


def documented_experiment(folder: Path, source: Path | None = None) -> Path:
    """The page's experiment: ctrl and treated, repeat_01, two images each.

    With ``source``, a copy of that experiment, so that two routes read the same bytes.
    """
    if source is not None:
        return Path(shutil.copytree(source, folder / "my_experiment"))
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            _ome(folder / "my_experiment" / condition / "repeat_01" / f"field_0{j}.tif", seed=j)
    return folder / "my_experiment"


def written(folder: Path) -> dict:
    out = folder / OUTPUT
    checked_manifest_digest(out)  # every reference is its own manifest's, then masked
    return read_output(out, VOLATILE.with_roots(folder / "my_experiment"))


def test_each_example_is_python_first_then_the_cli_each_collapsed():
    text = USAGE.read_text(encoding="utf-8")
    for name in ("first-analysis", "settings"):
        python = text.index(f"<!-- usage: {name} -->")
        cli = text.index(f"<!-- usage: {name}-cli -->")
        assert python < cli
        for marker, route in ((python, "Python"), (cli, "CLI")):
            opened = text.rfind("<details>", 0, marker)
            assert opened != -1 and text.rfind("</details>", 0, marker) < opened  # inside one
            assert "open" not in text[opened : text.index(">", opened)]  # collapsed by default
            summary = re.search(r"<summary>(.*?)</summary>", text[opened:marker], re.S)
            assert summary and summary.group(1).startswith(f"<strong>{route} — "), summary


def test_the_first_analysis_is_the_python_guide_s_tested_quick_start():
    assert first_analysis() == example(DOCS / "advanced" / "python.md", "quick-start")


def test_the_first_analysis_runs_on_the_experiment_the_guide_draws(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    documented_experiment(tmp_path)
    namespace: dict = {}
    exec(compile(first_analysis(), "docs/usage.md first analysis", "exec"), namespace)
    result = namespace["result"]
    output = tmp_path / OUTPUT
    assert Path(result.output_folder) == output
    assert result.written is True
    assert len(result.read) == 4
    assert (output / "morphobricks.toml").is_file()
    assert (output / "plane_histograms.parquet").is_file()
    assert mp.RunInputs.open(output).output_folder == output
    assert list(mp.scan_dataset("my_experiment").description.channels) == ["COL", "FN"]


def test_the_cli_first_analysis_writes_what_the_python_one_writes(tmp_path, monkeypatch):
    source = documented_experiment(tmp_path / "source")
    routes = {}
    for route, run in (("python", run_python), ("cli", run_cli)):
        folder = tmp_path / route
        documented_experiment(folder, source)
        monkeypatch.chdir(folder)
        run("first-analysis" if route == "python" else "first-analysis-cli")
        assert mp.RunInputs.open(folder / OUTPUT).output_folder == folder / OUTPUT
        routes[route] = written(folder)
    assert_routes_identical(routes, compare=COMPARE)


def test_the_settings_examples_save_the_same_file_and_run_the_same(tmp_path, monkeypatch):
    source = documented_experiment(tmp_path / "source")
    routes, saved = {}, {}
    for route in ("python", "cli"):
        folder = tmp_path / route
        documented_experiment(folder, source)
        monkeypatch.chdir(folder)
        if route == "python":
            run_python("first-analysis")
            namespace = run_python("settings")
            assert len(namespace["result"].read) == 4  # mode = "full": every image read again
        else:
            run_cli("first-analysis-cli")
            first, second = commands("settings-cli")
            assert main(first[1:]) == 0
            # The edit the page asks for, between the two commands.
            text = (folder / "run.toml").read_text(encoding="utf-8")
            assert text.count('mode = "restart"') == 1
            edited = text.replace('mode = "restart"', 'mode = "full"')
            (folder / "run.toml").write_text(edited, encoding="utf-8", newline="\n")  # as saved
            assert main(second[1:]) == 0
        saved[route] = (folder / "run.toml").read_bytes()
        execution = json.loads((folder / OUTPUT / "run_execution.json").read_text("utf-8"))
        assert execution["images_read"] == 4  # mode = "full": every image read again
        routes[route] = written(folder)
    assert saved["python"] == saved["cli"]
    assert_routes_identical(routes, compare=COMPARE)


def test_the_commands_run_on_the_example_data_in_the_folder_the_guide_names(tmp_path, monkeypatch):
    """The commands say ``my_experiment``; ``example`` writes it one folder further down."""
    text = USAGE.read_text(encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["example", "--output", "example"]) == 0
    (step,) = block("example-folder", "bash").split("\n")[:-1]
    assert step == "cd example"
    monkeypatch.chdir("example")
    assert "replace `COL,FN` with the channels of the example, `DNA,AGP,Mito`" in text
    assert "add `--type Nuclei=instances`" in text
    lines = commands("first-analysis-cli")[:2]
    masked = re.search(r"### If you have masks.*?```bash\n(.*?)```", text, re.S).group(1)
    lines += [shlex.split(line) for line in masked.splitlines()]
    for words in lines:
        words = ["DNA,AGP,Mito" if word == "COL,FN" else word for word in words[1:]]
        more = ["--type", "Nuclei=instances"] if words[0] == "declare-masks" else []
        assert main([*words, *more]) == 0, words


def test_the_guide_says_where_the_control_is_marked():
    text = USAGE.read_text(encoding="utf-8")
    section = text.split("### Mark the control", 1)[1].split("\n## ", 1)[0]
    assert "The command line has no option for this." in section
    from morphobricks_preprocessing.cli import build_parser

    with pytest.raises(SystemExit):  # when an option comes, the guide must name it
        build_parser().parse_args(["describe", "my_experiment", "--reference", "drug=ctrl"])
