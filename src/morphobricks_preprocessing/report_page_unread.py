"""The report page's card on images and slide scans in a format that is not read.

The folder check names every file it leaves out (``non_tiff_file``), most of them no images. One
whose ending is that of an image, such as an ``.ndpi`` slide scan, can be a part of the experiment
that is missing from the run: it has a card of its own. Pure: no file is read.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import PurePosixPath

from .intensity import CHECK_TITLES
from .report_page_design import messages_html
from .report_page_model import About, Action, PageInputs
from .validation import plural

LEFT_OUT_FILES = "non_tiff_file"
"""The folder check's code of a file in no format that is read."""
IMAGE_ENDINGS = tuple(
    ".bif .bmp .czi .dv .gif .h5 .ims .jp2 .jpeg .jpg .lif .lsm .mrxs .nd2 .ndpi .oib .oif .png "
    ".scn .stk .svs .tif .tiff .vsi .zvi".split()
)
"""Endings of files that are probably images: left out of a run, they are worth a check."""


def unread_card(inputs: PageInputs) -> list[Action]:
    """Return the card on image files the run could not read; none when no file looks like one."""
    issues = (inputs.run_report or {}).get("issues", [])
    paths = [str(p) for i in issues if i.get("code") == LEFT_OUT_FILES for p in i.get("paths", ())]
    images = [p for p in dict.fromkeys(paths) if p.lower().endswith(IMAGE_ENDINGS)]
    if not images:
        return []
    count, others = plural(len(images), "image or slide file"), len(set(paths)) - len(images)
    endings = ", ".join(sorted({PurePosixPath(p).suffix.lower() for p in images}))
    verb = "is" if len(images) == 1 else "are"
    more = f" {plural(others, 'other file')} left out {'is' if others == 1 else 'are'} no image."
    return [
        Action(
            "check",
            f"{count} could not be read and {verb} missing from this run ({endings})",
            "Only TIFF, Aperio SVS and OME-Zarr are read. Nothing on this page is about "
            f"{'this file' if len(images) == 1 else 'these files'}.{more if others else ''}",
            (
                "If it belongs to the experiment, convert it to OME-TIFF or OME-Zarr, with the "
                "pixel size, and run preprocessing again.",
                "If it does not, for example a picture for a talk, nothing needs to be done.",
            ),
            messages_html(images, inputs.roots),
            ("data",),
            f"{count} not read",
            about=About(LEFT_OUT_FILES, paths=tuple(images)),
        )
    ]


_TITLES = {
    "axes_not_named": "The files do not name their axes",
    "different_sizes": "The images have different sizes",
    "different_z_steps": "The distance between slices (Z step) differs",
    "mask_outside_type_folder": "Extra files in the masks folder were left out",
    "empty_folder": "Folders without images were left out",
    LEFT_OUT_FILES: "Files that are not images were left out",
}
"""Titles that say what was found, for codes whose own words do not."""


def importance(code: str, paths: Iterable[str]) -> tuple[str, str]:
    """Return a warning's kind and title: files beside the images usually need no action.

    Those that may be images have their own card (:func:`unread_card`); in the masks folder they
    are worth a check, as they may be masks in the wrong place.
    """
    title = CHECK_TITLES.get(code) or _TITLES.get(code) or code.replace("_", " ").capitalize()
    beside = code in ("empty_folder", LEFT_OUT_FILES) or (
        code == "mask_outside_type_folder"
        and not any(str(p).lower().endswith(IMAGE_ENDINGS) for p in paths)
    )
    return "know" if beside else "check", title


def issues_about(inputs: PageInputs, code: str, issues: Iterable[Mapping]) -> About:
    """Return recorded warnings of one code as data: the images they name, else their files."""
    paths = {str(p) for i in issues for p in i["paths"]}
    images = paths & {f.relative_path for f in inputs.manifest.files}
    return About(code, images=tuple(images), paths=tuple(paths - images))


__all__ = ["IMAGE_ENDINGS", "LEFT_OUT_FILES", "importance", "issues_about", "unread_card"]
