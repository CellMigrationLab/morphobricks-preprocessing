"""The light check of a run (:mod:`..illumination`): its groups, and its place in the report.

A group is a biological repeat as the published description declares it (its repeat group, one
plate or one day when the user registered it so), one channel and one image size. Images taken
over from the earlier run were not read, so a repeat made only of them keeps the earlier run's
values, when that run's own report is still there.
"""

from __future__ import annotations

from collections.abc import Mapping

from ..illumination import FIELD, LightImage, illumination_data
from ..image_type import RGB
from ..manifest_files import FileEntry
from ..manifest_volume import VOLUME
from ..small_copy import SmallCopy
from .spot_stain import image_size
from .state import RunState
from .steps import Rows


def light_step(run: RunState, rows: Rows) -> dict:
    """Return what a completed run's report says of its light; empty without a described design."""
    design = run.checked.design
    if design is None:
        return {}
    groups = {(row.condition, row.biological_repeat): row.repeat_group for row in design.rows}
    images = [
        light_image(entry, groups[entry.labels[:2]], rows.light.get(path))
        for path, entry in rows.entries.items()
    ]
    colour = run.inputs.image_type == RGB
    light = illumination_data(images, colour=colour, earlier=run.earlier.get(FIELD))
    return {FIELD: light}


def light_image(entry: FileEntry, group: str, copies: Mapping[str, SmallCopy] | None) -> LightImage:
    """Return one analysed image as the check groups it."""
    return LightImage(
        entry.relative_path,
        group,
        image_size(entry),
        tuple(entry.channel_ids),
        volume=entry.image_kind == VOLUME and not copies,  # else the sum of its slices
        light=None if copies is None else {name: c.tiles for name, c in copies.items()},
    )


__all__ = ["light_image", "light_step"]
