"""Write the full examples of the text bank: whole report pages as plain text.

Each sentence of
``report_text/*.toml`` can so be read filled in and in its place.

    python tools/report_examples.py              # write them again (report_text/examples/)
    python tools/report_examples.py --html DIR   # the pages themselves, to look at

The images are the package's own example and drawn ones; ``tests/test_report_examples.py`` fails
when a page says something else than its example.
"""

from __future__ import annotations

import contextlib
import io
import re
import shutil
import sys
import tempfile
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import tifffile

from morphobricks_preprocessing import write_example
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.cli import main as command

FOLDER = Path(__file__).resolve().parents[1] / "src/morphobricks_preprocessing/report_text/examples"
SIDE = 160
_HEADINGS = {"h1": "# ", "h2": "## ", "h3": "### ", "summary": "**", "li": "- "}
_BLOCKS = {*_HEADINGS, "p", "tr", "figcaption", "div", "section", "details", "table", "ul", "ol"}
_SKIPPED = {"script", "style", "svg", "button", "select", "nav", "head"}


class _Text(HTMLParser):
    """The text of a page as Markdown: its headings, paragraphs, lists and table rows."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self.now, self.start, self.skipped = "", "", 0

    def end(self) -> None:
        """Keep the block read so far as one line."""
        if said := " ".join(self.now.split()).strip(" |"):
            self.lines.append(f"{self.start}{said}{'**' if self.start == '**' else ''}")
        self.now = self.start = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Start a block, or a cell of a table."""
        self.skipped += tag in _SKIPPED
        if tag in _BLOCKS:
            self.end()
            self.start = _HEADINGS.get(tag, "")
        elif tag in ("td", "th"):
            self.now += " | "
        elif tag == "br":
            self.now += " "

    def handle_endtag(self, tag: str) -> None:
        """End a block."""
        self.skipped -= tag in _SKIPPED
        if tag in _BLOCKS:
            self.end()

    def handle_data(self, data: str) -> None:
        """Keep the words that a reader sees."""
        if not self.skipped:
            self.now += data


def text(page: str) -> str:
    """Return the text of ``page`` (HTML), without the record of files and versions at its end."""
    reader = _Text()
    reader.feed(page)
    reader.end()
    title = texts("sections")("files")["title"]
    end = max(i for i, line in enumerate(reader.lines) if title in line)
    said = re.sub(r"\b[0-9a-f]{64}\b", "CHECKSUM", "\n\n".join(reader.lines[:end]))
    return re.sub(r"\d{4}-\d\d-\d\d(T[\d:]+\+00:00| \d\d:\d\d UTC)", "DATE", said) + "\n"


# The drawn images --------------------------------------------------------------------------------


def scene(seed: int, count: int = 9, side: int = SIDE) -> tuple[np.ndarray, np.ndarray]:
    """Return the labels of ``count`` cells or fewer, and of their nuclei, that do not touch."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:side, :side]
    cells, nuclei = np.zeros((2, side, side), np.uint16)
    number = 0
    for _ in range(40 * count):
        cy, cx = rng.uniform(6, side - 6, 2)
        disc = (y - cy) ** 2 + (x - cx) ** 2
        if number < count and not cells[disc < 20**2].any():
            number += 1
            cells[disc < rng.uniform(14, 17) ** 2] = number
            nuclei[disc < rng.uniform(6, 8) ** 2] = number
    return cells, nuclei


def stain(labels: np.ndarray, level: float, seed: int, background: float = 200) -> np.ndarray:
    """Return an image of ``labels`` with their own brightness and the noise of a camera."""
    rng = np.random.default_rng(seed)
    each = rng.normal(1, 0.08, int(labels.max()) + 1).clip(0.5)
    signal = background + np.where(labels > 0, level * each[labels], 0)
    return (signal + rng.normal(0, 6, labels.shape)).clip(0, 65535).astype(np.uint16)


def save(path: Path, pixels: np.ndarray, axes: str, size: float | None = 0.5) -> None:
    """Write one OME-TIFF with its axes and pixel size, or one mask."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = {} if size is None else {"PhysicalSizeX": size, "PhysicalSizeY": size}
    sizes |= {"PhysicalSizeZ": 1.0} if "Z" in axes and size else {}
    metadata = {"axes": axes, **sizes}
    tifffile.imwrite(path, pixels, ome=True, photometric="minisblack", metadata=metadata)


def shipped(folder: Path) -> tuple[str, dict[str, str], list[str]]:
    """Write the example of the package: two conditions, three repeats, two masks."""
    write_example(folder / "files")
    (folder / "files/my_experiment").rename(folder / "images")
    (folder / "files/my_masks").rename(folder / "masks")
    return "DNA,AGP,Mito", {"Cells": "instances", "Nuclei": "instances"}, []


def one_repeat(folder: Path) -> tuple[str, dict[str, str], list[str]]:
    """Draw one repeat with a problem of every kind: an empty image, a copy, a wrong mask..."""
    for c, condition in enumerate(("DMSO", "drug")):
        for i in range(8):
            seed = 100 * c + i
            cells, nuclei = scene(seed)
            dna, actin = stain(nuclei, 3000, seed), stain(cells, 900, seed + 50, 200 + 260 * c)
            name = f"{condition}/day1/field_{i}.ome.tif"
            if (c, i) == (0, 2):  # an empty field
                dna, actin = stain(nuclei * 0, 0, 1), stain(nuclei * 0, 0, 2)
            if (c, i) == (0, 3):  # overexposed
                dna = np.where(nuclei > 0, 65535, dna).astype(np.uint16)
            if (c, i) == (1, 4):  # the background cut off at 0
                actin = np.where(actin > 480, actin - 480, 0).astype(np.uint16)
            save(folder / "images" / name, np.stack([dna, actin]), "CYX", None if i == 5 else 0.5)
            wrong = scene(999)[1] if (c, i) == (0, 6) else nuclei
            save(folder / "masks/Nuclei" / name, wrong, "YX")
            missed = np.where(cells > 3, 0, cells) if c else cells
            save(folder / "masks/Cells" / name, missed.astype(np.uint16), "YX")
    folder = folder / "images"
    shutil.copy(folder / "DMSO/day1/field_1.ome.tif", folder / "drug/day1/field_7.ome.tif")
    (folder / "drug/day1/raw.czi").write_bytes(b"not read")
    return "DNA,Actin", {"Cells": "instances", "Nuclei": "instances"}, []


def films(folder: Path) -> tuple[str, dict[str, str], list[str]]:
    """Draw films of one channel in three repeats: one with a dark time point, one that fades."""
    for c, condition in enumerate(("DMSO", "drug")):
        for r in range(3):
            cells, _ = scene(10 * c + r)
            levels = np.full(12, 1500.0)
            if (c, r) == (0, 1):
                levels[6] = 60
            if (c, r) == (1, 2):
                levels *= np.linspace(1, 0.3, 12)
            frames = [stain(np.roll(cells, t, 1), n, 40 * r + t) for t, n in enumerate(levels)]
            path = folder / "images" / condition / f"day{r + 1}" / "film.ome.tif"
            save(path, np.stack(frames), "TYX")
    return "Tubulin", {}, []


EXAMPLES: dict[str, Callable[[Path], tuple[str, dict[str, str], list[str]]]] = {
    "example_experiment": shipped,
    "one_repeat_with_problems": one_repeat,
    "films": films,
}


def _run(*words: object) -> None:
    """Run one command of the package; what it prints is shown only when it fails."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        status = command([str(word) for word in words])
    if status:
        raise RuntimeError(f"{words[0]} failed:\n{said.getvalue()}")


def page(draw: Callable[[Path], tuple[str, dict[str, str], list[str]]]) -> str:
    """Return the report of the images that ``draw`` writes, as HTML, made as a user makes it."""
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        channels, masks, options = draw(folder)
        images, output = folder / "images", folder / "output"
        rgb = ["--image-type", "rgb" if channels == "R,G,B" else "channels"]
        said = ["--accept-ids", "--comparable", "--confirmed-on", "2026-01-01", "--publish"]
        _run("describe", images, "--output", output, "--channels", channels, *rgb, *said)
        if masks:
            types = [w for name, kind in masks.items() for w in ("--type", f"{name}={kind}")]
            _run("declare-masks", "--output", output, "--masks", folder / "masks", *types)
            options = [*options, "--masks", folder / "masks"]
        _run("run", images, "--output", output, *options)
        if masks:
            _run("masks", "--output", output)
        return (output / "report.html").read_text(encoding="utf-8")


def main(argv: list[str]) -> None:
    """Write the examples, or with ``--html DIR`` the pages."""
    target = Path(argv[1]) if argv[:1] == ["--html"] else FOLDER
    target.mkdir(parents=True, exist_ok=True)
    for name, draw in EXAMPLES.items():
        html = page(draw)
        kind, said = ("md", text(html)) if target == FOLDER else ("html", html)
        (target / f"{name}.{kind}").write_text(said, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(sys.argv[1:])
