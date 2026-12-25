"""The report page's part on Z-stacks kept as volumes (design ``html-report.md`` section 7a).

Z-stack plan step Z4. A page whose run holds a volume says what was and was not done with it:

- :func:`stacks_section`: per Z-stack its planes, Z step and source, the read check and its
  pictures; that nothing else was computed; the next tool's check; plane images in the same run;
- :func:`stacks_overview`: the orientation pictures (:mod:`.report_page_volume_pictures`);
- :func:`stacks_cards`: a Z step to give, and the masks to look at;
- :func:`without_statistics`: the sections about intensity and image quality say that they leave
  the Z-stacks out, instead of "no warning" for images nothing was computed for.

A page without a volume has none of it, byte for byte. Pure: everything comes from
:class:`.report_page_model.PageInputs`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from .manifest_checks import MIXED, mixed_text
from .manifest_files import FileEntry
from .manifest_volume import AXIS_UNCALIBRATED, VOLUME
from .recorded_sizes import STATED
from .report_kit import esc, json_island, table_html
from .report_page_data import calibrated, declared_channels_html, step_in_pixels
from .report_page_depth import copies_card, copies_text
from .report_page_design import NOT_COMPUTED, left_out_note, named, picture_html
from .report_page_model import About, Action, PageInputs
from .report_page_sections import Section, counts_line
from .report_page_size import size_cells
from .report_page_volume_pictures import ISLAND, picture_data
from .validation import plural

SECTION, OVERVIEW = "stacks", "stack-pictures"
"""The anchors of the details section and of the pictures' card."""
LOOK = "See whether the masks follow the Z-stacks"
"""The title of the card on the masks drawn on the Z-stacks."""
OPEN_STACKS = 12
"""Z-stacks whose pictures are open; the others are folded."""
STATISTICS = ("identity", "repeats", "images", "qc")
"""The sections made from the histogram and image quality tables."""


def volumes(inputs: PageInputs) -> list[FileEntry]:
    """Return the run's Z-stacks, by path."""
    found = [f for f in inputs.manifest.files if f.image_kind == VOLUME]
    return sorted(found, key=lambda f: f.relative_path)


def _note(text: str) -> str:
    return f'<p class="note">{esc(text)}</p>'


def _z_step(entry: FileEntry) -> tuple[str, str]:
    """Return a Z-stack's Z step and where it is from, in words."""
    for size in entry.pixel_sizes:
        if size.role == "Z" and size.micrometers() is not None:
            source = "stated by you" if size.source == STATED else "image file"
            return f"{size.value:g} {size.unit}", source
    if step_in_pixels(entry):
        return "in pixels", "stated by you"
    return "not known", "-"


def _without_z_step(stacks: Sequence[FileEntry]) -> list[FileEntry]:
    return [f for f in stacks if _z_step(f)[1] == "-"]


# The details section ------------------------------------------------------------------------


def stacks_section(inputs: PageInputs) -> Section | None:
    """Return "Z-stacks"; None when the run has none."""
    stacks = volumes(inputs)
    if not stacks:
        return None
    planes = sum(f.plane_count * len(f.channel_ids) for f in stacks)
    flat = len(inputs.manifest.files) - len(stacks)
    lacking = _without_z_step(stacks)
    counts = [("Z-stacks", len(stacks)), ("planes read", f"{planes:,}")]
    body = counts_line([*counts, ("plane images", flat)] if flat else counts)
    body += f"<p><strong>{esc(NOT_COMPUTED)}</strong></p>"
    body += _note(
        "Every plane of every Z-stack was opened in this run, in every channel and at every "
        "time point, and all of them could be read. This says that the files open, not that the "
        "recording is complete or good."
    )
    body += _note(copies_text(inputs))
    if both := _mixed(inputs):
        body += _note(" ".join(mixed_text(both)))
    body += _note(_next_tool(inputs))
    body += table_html(
        ("Z-stack", "height × width (pixels)", "size of a pixel", "Z planes", "Z step",
         "Z step from", "time points", "channels", "planes read", "pictures"),
        [_row(inputs, f) for f in stacks],
        numeric=(3, 6, 8),
        where="run_manifest.json",
    )  # fmt: skip
    if inputs.stacks.parts:
        body += "<h3>Stored parts of the OME-Zarr images</h3>"
        body += table_html(("Z-stack", "stored parts"), sorted(inputs.stacks.parts.items()))
        body += _note(
            "A part that is not stored reads as one fixed value. Writers usually leave out empty "
            "regions this way, but a part lost in a copy looks the same."
        )
    if lacking:
        body += _note(
            "A Z step that is not known is never guessed: without it, depths and volumes can be "
            "given in planes only, not in micrometres."
        )
    body += _picture_list(inputs)
    headline = f"{plural(len(stacks), 'Z-stack')}, every plane read; {NOT_COMPUTED[0].lower()}"
    headline += NOT_COMPUTED[1:]
    if lacking:
        headline += f" Z step missing for {plural(len(lacking), 'Z-stack')}."
    intro = (
        "The images kept as Z-stacks (3-D): their planes, the distance between planes, and the "
        "check that every plane can be read. Check that the number of planes and the Z step are "
        "those you acquired."
    )
    chips = ("check", "partial") if lacking else ("partial",)
    return Section(SECTION, "Z-stacks", chips, headline, intro, body)


def _row(inputs: PageInputs, entry: FileEntry) -> tuple:
    """Return one Z-stack's table row."""
    channels, path = len(entry.channel_ids), entry.relative_path
    step, source = _z_step(entry)
    mine = [p for p in inputs.stacks.pictures if p.path == path]
    shown = sum(inputs.pictures[p.key].png is not None for p in mine if p.key in inputs.pictures)
    why = inputs.stacks.left_out.get(path, "")
    pictures = f"{shown} shown" if shown else why or inputs.stacks.note or "not shown"
    planes = entry.plane_count * channels
    return (path, *size_cells(entry), entry.z_count, step, source, entry.t_count, channels, planes,
            pictures)  # fmt: skip


def _next_tool(inputs: PageInputs) -> str:
    """Return what was checked about the next tool, from the run's own record (Spec ADR 0009)."""
    record = inputs.manifest.consumer_check or {}
    if record.get("consumer") is None:
        return (
            "No next tool was named for this run, so whether it takes Z-stacks was not checked. "
            "Few MorphoBricks tools take Z-stacks; the others refuse a run that holds them."
        )
    return (
        f"Checked for {record['display_name']} before any pixel was read: it takes the images of "
        "this run, Z-stacks included."
    )


def _mixed(inputs: PageInputs) -> dict | None:
    """Return the run's recorded check of plane images and Z-stacks together, if it holds both."""
    return next((c for c in inputs.manifest.checks or () if c["code"] == MIXED), None)


def _picture_list(inputs: PageInputs) -> str:
    """Return the list of the pictures the page holds, each with its PNG's SHA-256."""
    data = json_island(picture_data(inputs.stacks, inputs.pictures))
    return f'<script type="application/json" id="{ISLAND}">{data}</script>'


# The pictures -------------------------------------------------------------------------------


def stacks_overview(inputs: PageInputs) -> tuple[str, str, str, str] | None:
    """Return ``(anchor, title, intro, body)`` of the pictures' card; None without a Z-stack."""
    stacks = volumes(inputs)
    if not stacks:
        return None
    blocks = {}
    for item in inputs.stacks.pictures:
        blocks.setdefault((item.path, item.channel), []).append(item)
    shown: dict[str, str] = {}
    for (path, channel), items in blocks.items():
        pictures = "".join(picture_html(inputs.pictures.get(i.key), i.title) for i in items)
        shown[path] = shown.get(path, "") + (
            f'<div class="pair"><p><strong>{esc(path)}</strong><br>{esc(channel)}</p>'
            f'<div class="pictures two">{pictures}</div></div>'
        )
    markup = list(shown.values())
    body = f'<div class="pairs">{"".join(markup[:OPEN_STACKS])}</div>' if markup else ""
    if len(markup) > OPEN_STACKS:
        body += (
            f"<details><summary>{len(markup) - OPEN_STACKS} more Z-stacks</summary>"
            f'<div class="pairs">{"".join(markup[OPEN_STACKS:])}</div></details>'
        )
    if inputs.stacks.note:
        body += _note(inputs.stacks.note)
    elif without := len(stacks) - len(shown):
        body += _note(
            f"{plural(without, 'Z-stack')} of {len(stacks)} without pictures here; the reason is "
            "in the table under Z-stacks, in All the details."
        )
    first = ", at its first time point" if any(f.t_count > 1 for f in stacks) else ""
    intro = (
        f"To recognise each Z-stack{first}: one plane, and the maximum "
        "projection (the brightest value through all its planes). For orientation only: nothing "
        "was measured on them, and each picture has its own display range."
    )
    if any(p.masks for p in inputs.stacks.pictures):
        intro += " Masks are drawn in colour on the plane, not on the maximum projection."
    return OVERVIEW, "Z-stacks: one plane and the maximum projection", intro, body


# What to do ---------------------------------------------------------------------------------


def stacks_cards(inputs: PageInputs) -> tuple[list[Action], set[str]]:
    """Return the cards about Z-stacks, and the recorded warnings they answer for."""
    stacks = volumes(inputs)
    if not stacks:
        return [], set()
    found, told = copies_card(inputs), set()
    if lacking := _without_z_step(stacks):
        found.append(_z_step_card(lacking, len(stacks)))
        told.add(AXIS_UNCALIBRATED)  # missing X or Y sizes have their own card (report_page_size)
        # Z steps in pixels beside Z steps in µm keep the warning that they cannot be compared.
        pixels = sum(map(step_in_pixels, stacks))
        mixed = pixels and pixels + len(lacking) < len(stacks)
        if not mixed and calibrated(inputs.manifest.files) == len(inputs.manifest.files):
            told.add("missing_pixel_size")  # only a Z step is missing: this card asks for it
    if both := _mixed(inputs):
        said, step = mixed_text(both)
        title = "This run holds both Z-stacks and plane images"
        sections, about = (SECTION, "data"), About(MIXED)
        found.append(Action("check", title, said, (step,), "", sections, about=about))
        told.add(MIXED)
    outlined = [
        p.key
        for p in inputs.stacks.pictures
        if p.masks and getattr(inputs.pictures.get(p.key), "png", None) is not None
    ]
    if outlined:
        found.append(_look_card())
    return found, told


def _z_step_card(lacking: Sequence[FileEntry], total: int) -> Action:
    """Return the card asking for the Z step."""
    return Action(
        "check",
        f"Give the Z step: {len(lacking)} of {plural(total, 'Z-stack')} "
        f"{'has' if len(lacking) == 1 else 'have'} none",
        "The Z step is the distance between two planes. It is not recorded in "
        f"{'this file' if len(lacking) == 1 else 'these files'}, and it is never guessed. Without "
        "it, depths and volumes cannot be measured in micrometres, and a tool that measures in "
        "3-D may refuse the run.",
        (
            "Find it in the microscope's settings or in the original files.",
            "State it (axis Z) on the notebook's pixel size card, or with the calibrate command.",
            "Run preprocessing again. No pixel value changes.",
        ),
        "<ul>" + f"<li>{esc(named([f.relative_path for f in lacking]))}</li>" + "</ul>",
        (SECTION, "data"),
        compare=len(lacking) < total or len({f.z_count for f in lacking}) > 1,
        about=About(AXIS_UNCALIBRATED, images=tuple(f.relative_path for f in lacking)),
    )


def _look_card() -> Action:
    """Return the card asking to look at the masks drawn on the Z-stacks."""
    return Action(
        "look",
        LOOK,
        "The format of the mask files can be checked; whether they fit the images cannot, so look "
        "at them. Each picture shows one plane only.",
        (
            "Look for objects that are merged, split, missed or drawn on the background.",
            "Open a few Z-stacks with their masks in an image viewer and go through the planes: "
            "one plane does not show an error in the others.",
        ),
        f'<p><a href="#{OVERVIEW}">Go to the pictures of the Z-stacks</a></p>',
        ("masks",),
    )


# The sections made from the tables ----------------------------------------------------------


def without_statistics(inputs: PageInputs, sections: Sequence[Section]) -> list[Section]:
    """Return the sections, those about intensity and quality saying what they leave out."""
    stacks, total = len(volumes(inputs)), len(inputs.manifest.files)
    if not stacks:
        return list(sections)
    change = _nothing_computed if stacks == total else _planes_only
    return [change(inputs, s, stacks) if s.key in STATISTICS else s for s in sections]


def _nothing_computed(inputs: PageInputs, section: Section, stacks: int) -> Section:
    """Return a section of a run of Z-stacks only: not assessed, and why."""
    body = _note(left_out_note(inputs))
    if section.key == "identity":
        body = declared_channels_html(inputs) + body
    headline = "not computed for Z-stacks"
    return replace(section, chips=("none",), headline=headline, body=body)


def _planes_only(inputs: PageInputs, section: Section, stacks: int) -> Section:
    """Return a section of a run with both kinds: never "no warnings" for all the images."""
    left = f"{plural(stacks, 'Z-stack')} not included"
    chips = section.chips
    if chips == ("ok",):
        chips = ("partial",)
    elif chips and not {"partial", "none"} & set(chips):
        chips = (*chips, "partial")
    body = _note(left_out_note(inputs)) + section.body
    headline = f"{section.headline} (plane images only; {left})"
    return replace(section, chips=chips, headline=headline, body=body)


__all__ = [
    "LOOK",
    "NOT_COMPUTED",
    "OVERVIEW",
    "SECTION",
    "stacks_cards",
    "stacks_overview",
    "stacks_section",
    "volumes",
    "without_statistics",
]
