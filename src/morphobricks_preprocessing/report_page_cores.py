"""The report page's card about numbered tissue cores (Spec ADR 0005 BM12).

One overview picture with the numbers for each of a few images, the number of cores in every
image, and the request to check it: the step that numbers them cannot know what a core is
(:mod:`.tissue_cores`). Pure: :mod:`.report_page_pictures` reads the pictures.
"""

from __future__ import annotations

from .report_kit import table_html
from .report_page_design import condition_text, picture_html
from .report_page_mask_shots import drawn_mask, mask_channel, mask_files
from .report_page_model import About, Action, PageInputs, Shot
from .validation import plural

OVERVIEWS = 4
"""Images shown with their numbers at most, per mask."""


def _images(inputs: PageInputs, mask_id: str) -> list[str]:
    """Return the plane images whose file of a cores mask may be drawn, by path."""
    files, recorded = mask_files(inputs), inputs.masks.cores[mask_id]
    return sorted(image for (m, image), path in files.items() if m == mask_id and path in recorded)


def core_shots(inputs: PageInputs) -> list[Shot]:
    """Return the overviews: whole images with the outline and the number of each core."""
    entries, found = {e.relative_path: e for e in inputs.manifest.files}, []
    for mask_id in sorted(inputs.masks.cores):
        for path in _images(inputs, mask_id)[:OVERVIEWS]:
            channels, _ = mask_channel(inputs, mask_id, entries[path])
            masks = (drawn_mask(inputs, mask_id, path),)
            found.append(
                Shot(f"cores-{mask_id}-{path}", path, channels, masks=masks, numbered=True)
            )
    return found


def _counts(inputs: PageInputs, mask_id: str) -> list[tuple[str, int, int]]:
    """Return ``(image, cores, cores on the border)``: as the mask step counted, else as recorded.

    The mask step's count is of the file as it is now, so also right after a correction by hand.
    """
    source = next(s for m, s, _ in inputs.masks.declared if m == mask_id)
    report, files = inputs.masks.relationships, mask_files(inputs)
    scanned = {
        o.image: (sum(p.objects for p in o.planes), sum(p.cut for p in o.planes))
        for o in (report.objects if report is not None else ())
        if o.mask_type == source and o.planes
    }
    found = []
    for image in _images(inputs, mask_id):
        line = inputs.masks.cores[mask_id][files[mask_id, image]]
        recorded = (line["count"], len(line["touching_border"]))
        found.append((image, *scanned.get(image, recorded)))
    return found


def core_cards(inputs: PageInputs) -> list[Action]:
    """Return a card per mask of numbered cores; none without one."""
    conditions = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    cards, shots = [], core_shots(inputs)
    for mask_id in sorted(inputs.masks.cores):
        counts = _counts(inputs, mask_id)
        if not counts:
            continue
        rows = [(i, condition_text(inputs, conditions[i]), n, cut) for i, n, cut in counts]
        pictures = "".join(
            picture_html(inputs.pictures.get(s.key), condition_text(inputs, conditions[s.path]))
            for s in shots
            if s.masks[0].mask_id == mask_id
        )
        total, lines = sum(n for _, n, _ in counts), inputs.masks.cores[mask_id].values()
        limits = " or ".join(f"{v:g}" for v in sorted({li["smallest_area_mm2"] for li in lines}))
        cards.append(
            Action(
                "check",
                f"Please check the number of cores: {total:,} in {plural(len(counts), 'image')}",
                f"{mask_id} gives a number to each separate piece of tissue of at least {limits} "
                "mm². It cannot know what a core is: large dirt gets a number too, cores that "
                "touch share one, and a core in several large parts gets several.",
                (
                    "Compare the number of cores in the table with the slide.",
                    "If dirt has a number, leave that number out of your results, or number the "
                    "cores again, as a new mask, with a larger limit.",
                    "If cores share a number, or one has several, correct the mask by hand, then "
                    "run preprocessing and the mask step again.",
                ),
                (f'<div class="pictures large">{pictures}</div>' if pictures else "")
                + table_html(
                    ("image", "condition", "cores", "cut by the image border"), rows, numeric=(2, 3)
                ),
                ("masks",),
                about=About(
                    "numbered_cores", images=tuple(i for i, *_ in counts), masks=(mask_id,)
                ),
            )
        )
    return cards


__all__ = ["core_cards", "core_shots"]
