"""The light check of a run (:mod:`..illumination`): its groups, and its place in the report.

A group is a biological repeat as the published description declares it (its repeat group, one
plate or one day when the user registered it so), one channel and one image size. Images taken
over from the earlier run were not read, so a repeat made only of them keeps the earlier run's
values, when that run's own report is still there.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from ..discovery_report import REPORT_FILENAME, WRITTEN, DiscoveryReport
from ..illumination import FIELD, LightImage, illumination_data
from ..image_type import RGB
from ..manifest_files import FileEntry
from ..manifest_volume import VOLUME
from .reuse import recorded_generation
from .state import RunState
from .steps import Rows


def earlier_light(output: Path) -> Mapping | None:
    """Return the published run's light check, None unless its own report still holds it.

    Called before the run writes its provisional report over the earlier one.
    """
    try:
        data = json.loads((output / REPORT_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("status") != WRITTEN:
        return None
    same = data.get("manifest_sha256") == recorded_generation(output)
    return data.get(FIELD) if same else None


def with_light(report: DiscoveryReport, run: RunState, rows: Rows) -> DiscoveryReport:
    """Return a completed run's report with its light check under ``illumination``."""
    design = run.checked.design
    if design is None:
        return report
    groups = {(row.condition, row.biological_repeat): row.repeat_group for row in design.rows}
    images = [
        _image(entry, groups[entry.labels[:2]], rows.light.get(path))
        for path, entry in rows.entries.items()
    ]
    colour = run.inputs.image_type == RGB
    light = illumination_data(images, colour=colour, earlier=run.earlier_light)
    return replace(report, data={**report.data, FIELD: light})


def _image(entry: FileEntry, group: str, light: Mapping | None) -> LightImage:
    """Return one analysed image as the check groups it."""
    sizes = dict(zip(entry.roles, entry.shape, strict=True))
    return LightImage(
        entry.relative_path,
        group,
        (int(sizes["Y"]), int(sizes["X"])),
        tuple(entry.channel_ids),
        volume=entry.image_kind == VOLUME,
        light=light,
    )


__all__ = ["earlier_light", "with_light"]
