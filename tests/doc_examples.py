"""Find, run and compare the complete examples of the documentation (Spec ADR 0016 S2).

A complete example is the fenced block directly under ``<!-- example: NAME -->`` (Python) or
``<!-- example: NAME-cli -->`` (the command line), in whichever page holds it. Python blocks run
with ``exec`` in the current folder; command-line blocks run line by line through the console
script's ``main``, never through a shell. Each test starts in a fresh folder holding only the
inputs the page draws.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
from pathlib import Path

import tifffile

from manifest_digests import checked_manifest_digest
from morphobricks_preprocessing.cli import main
from test_python_api import _ome
from test_route_equivalence import COMPARE, VOLATILE

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ADVANCED = DOCS / "advanced"
COMMAND = "morphobricks-preprocessing"
MARKER = re.compile(r"<!-- example: ([a-z0-9-]+) -->\n```(\w+)\n(.*?)```", re.S)

sys.path.insert(0, str(ROOT / "tools" / "gates"))  # the vendored Spec helpers (tools/gates.PIN)

from equivalence import Volatile, assert_routes_identical, read_output  # noqa: E402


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
    """The documented experiment: each condition, repeat_01, field_01 and field_02."""
    for condition in conditions:
        for j in (1, 2):
            _ome(folder / name / condition / "repeat_01" / f"field_0{j}.tif", seed=j)
    return folder / name


def registered(folder: Path, monkeypatch) -> None:
    """``folder``, made current, with the quick start's experiment registered by the quick start.

    The starting point the advanced pages name: "the registered dataset of the first analysis".
    """
    experiment(folder)
    monkeypatch.chdir(folder)
    assert run_python(ADVANCED / "python.md", "quick-start")["result"].written


def layouts(folder: Path) -> Path:
    """The strict-answers example: ctrl stores DAPI, Actin; treated Actin, DAPI, FN."""
    for condition in ("ctrl", "treated"):
        names = ("DAPI", "Actin") if condition == "ctrl" else ("Actin", "DAPI", "FN")
        for j in (1, 2):
            _ome(folder / "layouts" / condition / "repeat_01" / f"field_0{j}.tif", names, seed=j)
    return folder / "layouts"


def copy(source: Path, folder: Path) -> Path:
    """A copy of ``source`` in ``folder``, so that two routes read the same bytes."""
    return Path(shutil.copytree(source, folder / source.name))


def written(output: Path, *roots: Path, run: bool = True, generated: bool = False) -> dict:
    """Every file of ``output``, volatile fields masked, as the route-equivalence tests read it.

    ``roots`` are the route's own folders (the experiment, a masks folder), replaced in paths.
    ``generated``: the routes wrote input files themselves (converted masks, image copies),
    each at its own time, so the recorded modification times differ, and so do the digests of an
    OME-TIFF copy (it holds its own UUID), of an OME-Zarr copy's inventory (it lists file times)
    and of a conversion record that lists them; the caller
    compares those files themselves (``same_conversion``, or their bytes).
    """
    if run:
        checked_manifest_digest(output)  # every reference is its own manifest's, then masked
    volatile = VOLATILE.with_roots(*roots)
    if not generated:
        return read_output(output, volatile)
    keys = (
        *volatile.keys,
        r"^mtime_ns$",
        r"^content_sha256$",
        r"^inventory_sha256$",
        r"^conversion_record(_sha256)?$",
    )
    found = read_output(output, Volatile(keys, volatile.roots, volatile.files, volatile.timestamps))
    conversion = found.get("discovery_report.json", {}).get("conversion")
    if isinstance(conversion, dict) and "sha256" in conversion:  # the conversion record's digest
        conversion["sha256"] = "<volatile>"
    return found


def _zarr_image(path: Path) -> tuple[str, bytes]:
    """The axes and full-resolution pixels of an OME-Zarr copy (needs the ``zarr`` extra)."""
    import zarr  # the caller's test skips without it

    group = zarr.open_group(str(path), mode="r")
    attributes = group.attrs.asdict()
    multiscales = (attributes.get("ome") or attributes)["multiscales"][0]
    axes = "".join(axis["name"].upper() for axis in multiscales["axes"])
    return axes, group[multiscales["datasets"][0]["path"]][...].tobytes()


def same_conversion(*copies: Path) -> None:
    """The conversion records of folders of copies agree but for their own times and roots."""

    # An OME-TIFF copy holds its own UUID; an OME-Zarr inventory digest covers file times.
    volatile = ("mtime_ns", "written_at", "copy_sha256", "inventory_sha256")

    def masked(value, root):
        if isinstance(value, dict):
            return {k: "<volatile>" if k in volatile else masked(v, root)
                    for k, v in value.items()}  # fmt: skip
        if isinstance(value, list):
            return [masked(item, root) for item in value]
        if not isinstance(value, str):
            return value
        # A record names a folder as a POSIX path (``source_root``), on Windows too.
        return value.replace(root, "<ROOT>").replace(Path(root).as_posix(), "<ROOT>")

    records, pixels = [], []
    for folder in copies:
        text = (folder / ".morphobricks-conversion.json").read_text(encoding="utf-8")
        records.append(masked(json.loads(text), str(folder.parent)))
        images = sorted(folder.rglob("*.tif"))
        found = [(p.relative_to(folder), tifffile.TiffFile(p).series[0].axes,
                  tifffile.imread(p).tobytes()) for p in images]  # fmt: skip
        stores = sorted(folder.rglob("*.ome.zarr"))
        found += [(p.relative_to(folder), *_zarr_image(p)) for p in stores]
        pixels.append(found)
    assert pixels[0] and all(found == pixels[0] for found in pixels[1:])  # the same copies
    for record in records[1:]:
        assert record == records[0]  # pytest shows the difference


def assert_same(routes: dict) -> None:
    assert_routes_identical(routes, compare=COMPARE)
