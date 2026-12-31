"""Write the full examples of the text bank: whole report pages as plain text.

The sentences of ``report_text/*.toml`` can so be read filled in and in their place;
``other_texts.md`` holds, by part, those that none of the pages shows.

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
import tomllib
from collections.abc import Callable, Iterator, Mapping, Sequence
from html.parser import HTMLParser
from pathlib import Path
from string import Formatter

import numpy as np
import tifffile

from morphobricks_preprocessing import write_example
from morphobricks_preprocessing._report_text import _Text as Bank
from morphobricks_preprocessing._report_text import texts
from morphobricks_preprocessing.cli import main as command

FOLDER = Path(__file__).resolve().parents[1] / "src/morphobricks_preprocessing/report_text/examples"
OTHERS = """# The other texts of the bank

Each text that stands on none of the example pages, or only in a plot, filled: 3 and 12% stand for a
number, and [image] for the value of that name."""
SIDE = 160
DAMAGED = 3
"""The exit code of a run that is written without its damaged images."""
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
    cells, nuclei = np.zeros((2, side, side), np.uint16)
    number = 0
    for _ in range(40 * count):
        cy, cx = rng.uniform(6, side - 6, 2)
        near = tuple(slice(max(0, int(c) - 20), int(c) + 22) for c in (cy, cx))
        y, x = (np.arange(side)[n] for n in near)
        disc = (y[:, None] - cy) ** 2 + (x - cx) ** 2
        if number < count and not cells[near][disc < 20**2].any():
            number += 1
            cells[near][disc < rng.uniform(14, 17) ** 2] = number
            nuclei[near][disc < rng.uniform(6, 8) ** 2] = number
    return cells, nuclei


def blurred(pixels: np.ndarray, times: int) -> np.ndarray:
    """Return the mean of each pixel and its neighbours, taken again and again."""
    for _ in range(times):
        pixels = sum(np.roll(pixels, step, axis) for axis in (0, 1) for step in (-1, 0, 0, 1)) / 8
    return pixels


def stain(
    labels: np.ndarray, level: float, seed: int, background: float = 200, soft: int = 0
) -> np.ndarray:
    """Return an image of ``labels`` with their own brightness, soft edges and a camera's noise."""
    rng = np.random.default_rng(seed)
    each = rng.normal(1, 0.08, int(labels.max()) + 1).clip(0.5)
    signal = blurred(background + np.where(labels > 0, level * each[labels], 0), soft)
    return (signal + rng.normal(0, 6, labels.shape)).clip(0, 65535).astype(np.uint16)


def save(
    path: Path, pixels: np.ndarray, axes: str, size: float | None = 0.5, z_step: float = 1.0
) -> None:
    """Write one OME-TIFF with its axes and pixel size (none: not known), or one mask."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = {} if size is None else {"PhysicalSizeX": size, "PhysicalSizeY": size}
    sizes |= {"PhysicalSizeZ": z_step} if "Z" in axes and size else {}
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


def stacks(folder: Path) -> tuple[str, dict[str, str], list[str]]:
    """Draw Z-stacks kept in 3-D: a slice stored twice, cut cells, uneven and unknown Z steps."""
    away = np.abs(np.arange(9) - 4)[:, None, None]
    for c, condition in enumerate(("DMSO", "drug")):
        for i in range(6):
            cells = scene(200 + 10 * c + i)[0]
            solid = np.where((away < 4) | ((c, i) == (1, 2)), cells, 0).astype(np.uint16)
            pixels = np.stack([stain(z, 1500 - 250 * n, i) for n, z in enumerate(solid)])
            if (c, i) == (0, 1):
                pixels[5] = pixels[4]
            name = f"{condition}/day{i % 3 + 1}/stack_{i}.ome.tif"
            size = None if (c, i) == (0, 0) else 0.5
            save(folder / "images" / name, pixels, "ZYX", size, 2.0 if i % 3 == 2 else 1.0)
            save(folder / "masks/Cells" / name, solid * ((c, i) != (0, 3)), "ZYX")
    return "Tubulin", {"Cells": "instances"}, ["--keep-z-stacks"]


def colour(folder: Path) -> tuple[str, dict[str, str], list[str]]:
    """Draw stained tissue on glass: a core almost lost, one cut off by the image, dark glass."""
    y, x = np.mgrid[:320, :320]
    for c, condition in enumerate(("healthy", "tumour")):
        for i in range(6):
            rng = np.random.default_rng(300 + 10 * c + i)
            middle, radius = (300 if (c, i) == (1, 3) else 160), (25 if (c, i) == (0, 4) else 110)
            tissue = (y - 160) ** 2 + (x - middle) ** 2 < radius**2
            nuclei = tissue & (rng.random(tissue.shape) < 0.2)
            glass = 215 if (c, i) == (1, 5) else 242
            pixels = np.full((320, 320, 3), glass, float)
            pixels[tissue], pixels[nuclei] = (222, 160, 190), (110, 70, 140)
            pixels = (pixels + rng.normal(0, 3, pixels.shape)).clip(0, 255).astype(np.uint8)
            path = folder / "images" / condition / f"patient{i % 3 + 1}" / f"core_{i}.tif"
            path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(
                path, pixels, photometric="rgb", resolution=(5000, 5000), resolutionunit=3
            )
            save(folder / "masks/Tissue" / condition / path.parent.name / path.name, tissue, "YX")
    return "R,G,B", {"Tissue": "binary"}, []


def faults(folder: Path) -> tuple[str, dict[str, str], list[str]]:
    """Draw three repeats with a fault for each check: copies, exchanged channels, blur..."""
    kept = []
    for c, condition in enumerate(("DMSO", "drug")):
        for i in range(18):
            seed, day, dim = 400 + 20 * c + i, i % 3 + 1, 200 + 7 * (i % 5)
            cells, nuclei = scene(seed, 80, 400)
            if (c, i) == (0, 3):  # the field of the first image, moved
                cells, nuclei = (np.roll(a, 60, 1) for a in scene(400, 80, 400))
            soft = 60 if (c, i) == (0, 4) else 6
            channels = [
                stain(nuclei, 3000, seed, dim, soft),
                stain(cells, 1800 if day == 3 else 900, seed, dim, soft),
                stain(cells, 300, seed + 7, 2 * dim, soft),
            ]
            if (c, i) == (1, 5):
                channels.reverse()
            if (c, i) == (1, 7):  # over the camera's limit
                channels[1] = (channels[1] * 60.0).clip(0, 65535).astype(np.uint16)
            kept.append(np.stack(channels))
            if (c, i) == (0, 9):  # the seventh image again, mirrored
                kept[9] = kept[6][:, :, ::-1]
            name = f"{condition}/day{day}/field_{i:02}.ome.tif"
            save(folder / "images" / name, kept[-1], "CYX", 0.8 if day == 3 else 0.5)
            outlined = scene(seed, 5, 400)[0] if (c, i) == (1, 10) else cells
            save(folder / "masks/Cells" / name, outlined, "YX")
            save(folder / "masks/Nuclei" / name, nuclei * ((c, i) != (1, 9)), "YX")
    cut = folder / "images/drug/day1/field_12.ome.tif"
    cut.write_bytes(cut.read_bytes()[:9000])
    return "DNA,Actin,Tubulin", {"Cells": "instances", "Nuclei": "instances"}, []


EXAMPLES: dict[str, Callable[[Path], tuple[str, dict[str, str], list[str]]]] = {
    "example_experiment": shipped,
    "one_repeat_with_problems": one_repeat,
    "films": films,
    "stacks": stacks,
    "colour": colour,
    "faults": faults,
}


def _run(*words: object, allowed: tuple[int, ...] = ()) -> None:
    """Run one command of the package; what it prints is shown only when it fails."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        status = command([str(word) for word in words])
    if status not in (0, *allowed):
        raise RuntimeError(f"{words[0]} failed:\n{said.getvalue()}")


def page(
    draw: Callable[[Path], tuple[str, dict[str, str], list[str]]], made: Path | None = None
) -> str:
    """Return the report of the images that ``draw`` writes, as HTML, made as a user makes it.

    The run stays in ``made`` (``images`` and ``output``) when this empty folder is given.
    """
    with contextlib.nullcontext(made) if made else tempfile.TemporaryDirectory() as given:
        folder = Path(given)
        channels, masks, options = draw(folder)
        images, output = folder / "images", folder / "output"
        rgb = ["--image-type", "rgb" if channels == "R,G,B" else "channels"]
        said = ["--accept-ids", "--comparable", "--confirmed-on", "2026-01-01", "--publish"]
        _run("describe", images, "--output", output, "--channels", channels, *rgb, *said)
        if masks:
            types = [w for name, kind in masks.items() for w in ("--type", f"{name}={kind}")]
            _run("declare-masks", "--output", output, "--masks", folder / "masks", *types)
            options = [*options, "--masks", folder / "masks"]
        _run("run", images, "--output", output, *options, allowed=(DAMAGED,))
        if masks:
            _run("masks", "--output", output)
        return (output / "report.html").read_text(encoding="utf-8")


# The texts that no example shows ---------------------------------------------------------------


class _Example:
    """What stands in the place of a value: a number where the text wants one, else its name."""

    def __init__(self, said: str) -> None:
        self.said = said

    def __len__(self) -> int:
        return 3  # several: the plural is written

    def __format__(self, code: str) -> str:
        return "12%" if "%" in code else self.said


class _Filled(Bank):
    """The texts of one part, filled without a run."""

    def get_value(self, key: int | str, args: Sequence, kwargs: Mapping[str, object]) -> object:
        """Return the text a place names, or an example of its value."""
        if str(key).isupper():
            return super().get_value(key, args, kwargs)
        return _Example("3" if key in kwargs["numbers"] else f"[{key}]")


def _pieces(name: str, found: object) -> Iterator[tuple[str, str]]:
    """Yield the name and the words of each text under ``name``."""
    if isinstance(found, str):
        yield name, " ".join(found.split())
        return
    for key, text_ in found.items() if isinstance(found, dict) else enumerate(found, 1):
        yield from _pieces(f"{name}.{key}" if name else str(key), text_)


def other_texts(shown: str) -> str:
    """Return each text that stands on no page of ``shown``, filled, under its part of the bank."""
    shown, lines = " ".join(shown.split()), [OTHERS]
    for path in sorted(FOLDER.parent.glob("*.toml")):
        source = path.read_text(encoding="utf-8")
        bank, lines_here = _Filled(path.stem), []
        for name, said in _pieces("", tomllib.loads(source)):
            places = list(Formatter().parse(said))
            words = [w.strip() for w, *_ in places if re.search("[A-Za-z]", w)]
            if not all(word in shown for word in words):
                numbers = {"n", *(place for _, place, code, _ in places if code)}
                filled = bank.vformat(said, (), {"numbers": numbers})
                lines_here.append(f"- `{name}`: {filled}")
        if lines_here:
            about = re.match(r"# (.*(?:\n# .*)*)", source)[1].replace("\n# ", " ")
            lines += [f"## {path.stem}.toml", about, "\n".join(lines_here)]
    return "\n\n".join(lines) + "\n"


def main(argv: list[str]) -> None:
    """Write the examples, or with ``--html DIR`` the pages."""
    target = Path(argv[1]) if argv[:1] == ["--html"] else FOLDER
    target.mkdir(parents=True, exist_ok=True)
    for name, draw in EXAMPLES.items():
        html = page(draw)
        kind, said = ("md", text(html)) if target == FOLDER else ("html", html)
        (target / f"{name}.{kind}").write_text(said, encoding="utf-8", newline="\n")
    if target == FOLDER:
        shown = "".join((FOLDER / f"{name}.md").read_text(encoding="utf-8") for name in EXAMPLES)
        (FOLDER / "other_texts.md").write_text(other_texts(shown), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(sys.argv[1:])
