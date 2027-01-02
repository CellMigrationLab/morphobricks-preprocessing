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

from ._report_text import texts
from .manifest_checks import MIXED, mixed_issue
from .manifest_files import FileEntry
from .manifest_volume import AXIS_UNCALIBRATED, VOLUME
from .recorded_sizes import STATED
from .report_kit import esc, folded, json_island, list_html, note_html, table_html
from .report_page_data import calibrated, step_in_pixels
from .report_page_depth import copies_card, copies_text
from .report_page_design import named
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_model import LEFT_OUT, About, Action, PageInputs, Part
from .report_page_size import size_cells
from .report_page_slices import NOT_SEEN, slices_figure
from .report_page_volume_pictures import ISLAND, picture_data

say = texts("volumes")

OPEN_STACKS = 12
"""Z-stacks whose pictures are open; the others are folded."""


def volumes(inputs: PageInputs) -> list[FileEntry]:
    """Return the run's Z-stacks, by path."""
    found = [f for f in inputs.manifest.files if f.image_kind == VOLUME]
    return sorted(found, key=lambda f: f.relative_path)


def _z_step(entry: FileEntry) -> tuple[str, str]:
    """Return a Z-stack's Z step and where it is from, in words."""
    for size in entry.pixel_sizes:
        if size.role == "Z" and size.micrometers() is not None:
            source = say("stated_you") if size.source == STATED else say("image_file")
            return f"{size.micrometers():.4g} µm", source
    if step_in_pixels(entry):
        return say("pixels")
    return say("not_known")


# The section -------------------------------------------------------------------------------


def stacks_part(inputs: PageInputs, figures: object = None) -> Part:
    """Return the Z-stacks' numbers and pictures, and the pictures as data for the mask step."""
    stacks = volumes(inputs)
    details = note_html(copies_text(inputs))
    details += f"<h3>{say('stacks_title')}</h3>{note_html(say('every_plane'))}"
    details += note_html(_next_tool(inputs))
    details += table_html(
        say("columns"),
        [_row(inputs, f) for f in stacks],
        numeric=(3, 6, 8),
        where="run_manifest.json",
    )
    if inputs.stacks.parts:
        details += f"<h3>{say('parts_title')}</h3>"
        details += table_html(say("parts_columns"), sorted(inputs.stacks.parts.items()))
        details += note_html(say("parts_note"))
    details += _pictures(inputs, stacks)
    data = json_island(picture_data(inputs.stacks, inputs.pictures))
    details += f'<script type="application/json" id="{ISLAND}">{data}</script>'
    figure, more = slices_figure(inputs)
    more += note_html(NOT_SEEN) if more or figure else ""
    return Part((say("every_plane_read", n=len(stacks)),), figure, details=more + details)


def _row(inputs: PageInputs, entry: FileEntry) -> tuple:
    """Return one Z-stack's table row."""
    channels, path = len(entry.channel_ids), entry.relative_path
    step, source = _z_step(entry)
    mine = [p for p in inputs.stacks.pictures if p.path == path]
    shown = sum(inputs.pictures[p.key].png is not None for p in mine if p.key in inputs.pictures)
    why = inputs.stacks.left_out.get(path, "")
    pictures = f"{shown} shown" if shown else why or inputs.stacks.note or say("not_shown")
    planes = entry.plane_count * channels
    return (path, *size_cells(entry), entry.z_count, step, source, entry.t_count, channels, planes,
            pictures)  # fmt: skip


def _next_tool(inputs: PageInputs) -> str:
    """Return what was checked about the next tool, from the run's own record (Spec ADR 0009)."""
    record = inputs.manifest.consumer_check or {}
    if record.get("consumer") is None:
        return say("next_tool_not_named")
    return say("next_tool_checked", record=record["display_name"])


def _mixed(inputs: PageInputs) -> dict | None:
    """Return the run's recorded check of plane images and Z-stacks together, if it holds both."""
    return next((c for c in inputs.manifest.checks or () if c["code"] == MIXED), None)


# The pictures -------------------------------------------------------------------------------


def _pictures(inputs: PageInputs, stacks: Sequence[FileEntry]) -> str:
    """Return one slice and the maximum projection of each Z-stack, with their legend."""
    blocks = {}
    for item in inputs.stacks.pictures:
        if (made := inputs.pictures.get(item.key)) and made.reason == LEFT_OUT:
            continue  # counted below
        blocks.setdefault((item.path, item.channel), []).append(item)
    shown: dict[str, str] = {}
    every: list[Shown] = []
    for (path, channel), items in blocks.items():
        pair = [
            Shown(inputs.pictures.get(i.key), i.title, said=i.label.split(",")[0]) for i in items
        ]
        every += pair
        shown[path] = shown.get(path, "") + (
            f'<div class="pair"><p><strong>{esc(path)}</strong><br>{esc(channel)}</p>'
            f"{gallery(pair, 'two')}</div>"
        )
    markup = list(shown.values())
    body = f'<div class="pairs">{"".join(markup[:OPEN_STACKS])}</div>' if markup else ""
    if len(markup) > OPEN_STACKS:
        more = f'<div class="pairs">{"".join(markup[OPEN_STACKS:])}</div>'
        body += folded(say("more_z_stacks", n=len(markup) - OPEN_STACKS), more)
    if inputs.stacks.note:
        body += note_html(inputs.stacks.note)
    elif without := len(stacks) - len(shown):
        body += note_html(say("without_pictures", without=without, n=len(stacks)))
    first = say("first_time_point") if any(f.t_count > 1 for f in stacks) else ""
    how = say("pictures_how", first=first)
    if any(p.masks for p in inputs.stacks.pictures):
        how += say("pictures_masks")
    title = f"<h3>{say('pictures_title')}</h3>"
    order = say("z_order", n=len(shown))
    return title + body + pictures_legend(say("pictures_legend"), every, how, order=order)


# What to do ---------------------------------------------------------------------------------


def stacks_cards(inputs: PageInputs) -> tuple[list[Action], set[str]]:
    """Return the cards about Z-stacks, and the recorded warnings they answer for."""
    stacks = volumes(inputs)
    if not stacks:
        return [], set()
    found, told = copies_card(inputs), set()
    if lacking := [f for f in stacks if _z_step(f)[1] == "-"]:
        found.append(_z_step_card(lacking, len(stacks)))
        told.add(AXIS_UNCALIBRATED)  # missing X or Y sizes have their own card (report_page_size)
        # Z steps in pixels beside Z steps in µm keep the warning that they cannot be compared.
        pixels = sum(map(step_in_pixels, stacks))
        mixed = pixels and pixels + len(lacking) < len(stacks)
        if not mixed and calibrated(inputs.manifest.files) == len(inputs.manifest.files):
            told.add("missing_pixel_size")  # only a Z step is missing: this card asks for it
    if both := _mixed(inputs):
        said = mixed_issue(both)
        title = say("both_kinds")
        found.append(Action(title, said.message, (said.action,), About(MIXED)))
        told.add(MIXED)
    return found, told


def _z_step_card(lacking: Sequence[FileEntry], total: int) -> Action:
    """Return the card asking for the Z step."""
    return Action(
        **say("give_z_step", n=len(lacking), total=total),
        body=list_html([named([f.relative_path for f in lacking])]),
        compare=len(lacking) < total or len({f.z_count for f in lacking}) > 1,
        about=About("missing_z_step", images=tuple(f.relative_path for f in lacking)),
    )


__all__ = ["stacks_cards", "stacks_part", "volumes"]
