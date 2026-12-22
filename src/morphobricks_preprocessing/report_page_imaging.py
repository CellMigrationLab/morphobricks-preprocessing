"""How each condition was imaged, from the recorded settings and brightness (design section 3c).

:func:`setting_facts` names the settings that differ between the conditions and
:func:`imaging_table` lists them with the brightness of each condition. Descriptive only: no
limit is set, no test is made, and whether a difference comes from the microscope or from the
condition is not said. Pure: everything comes from :class:`.report_page_model.PageInputs`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from statistics import median

from .manifest_files import FileEntry
from .report_kit import table_html
from .report_page_design import named
from .report_page_findings import recorded_value
from .report_page_model import PageInputs
from .report_page_repeats import HIGH, MEDIAN
from .report_page_size import pixel_micrometres


def _z_step(entry: FileEntry) -> str:
    size = next((s for s in entry.pixel_sizes if s.role == "Z"), None)
    known = None if size is None else size.micrometers()
    return "not recorded" if known is None else f"{known:g} µm"


def _pixel(entry: FileEntry) -> str:
    size = pixel_micrometres(entry)
    return "not recorded" if size is None else " x ".join(f"{s:.3g}" for s in size) + " µm"


def _plane(entry: FileEntry) -> str:
    if entry.shape is None or entry.roles is None:
        return "not recorded"
    sides = [n for role in "YX" for n, r in zip(entry.shape, entry.roles, strict=True) if r == role]
    return " x ".join(map(str, sides)) + " pixels"


_SETTINGS: tuple[tuple[str, Callable[[FileEntry], str]], ...] = (
    ("Image size", _plane),
    ("Pixel size", _pixel),
    ("Z step", _z_step),
    ("Slices", lambda f: str(f.z_count)),
    ("Time points", lambda f: str(f.t_count)),
)


def _by_condition(inputs: PageInputs) -> dict[str, list[FileEntry]]:
    found: dict[str, list[FileEntry]] = {}
    for f in sorted(inputs.manifest.files, key=lambda f: f.relative_path):
        found.setdefault(f.labels[0], []).append(f)
    return dict(sorted(found.items()))


def _few(values: set[str]) -> str:
    """Return the values of one setting in a condition; only their number when many."""
    return ", ".join(sorted(values)) if len(values) <= 2 else f"{len(values)} different values"


def setting_facts(inputs: PageInputs) -> list[str]:
    """Return the settings with no value in common between two conditions, and their values.

    No limit is needed: a setting counts when no image of one condition shares its value with
    any image of another. Such a difference cannot be told from the effect of the condition.
    """
    conditions = _by_condition(inputs)
    found = []
    for name, value in _SETTINGS:
        values = {c: {value(f) for f in files} for c, files in conditions.items()}
        sets = list(values.values())
        if any(not a & b for i, a in enumerate(sets) for b in sets[i + 1 :]):
            found.append(f"{name}: {named([f'{c} {_few(v)}' for c, v in values.items()])}")
    if not found:
        return []
    return [
        "Imaged differently between conditions, which can look like an effect of the condition. "
        + "; ".join(found)
        + "."
    ]


def imaging_table(inputs: PageInputs, names: Mapping[str, str]) -> str:
    """Return how each condition was imaged and how bright it is; empty with one condition."""
    conditions = _by_condition(inputs)
    if len(conditions) < 2:
        return ""
    shown = [(n, v) for n, v in _SETTINGS if len({v(f) for f in inputs.manifest.files}) > 1]
    intensity = inputs.findings.intensity
    summaries = () if intensity is None else intensity.summaries
    channels = sorted({c for s in summaries for c in s.channels})
    rows = []
    for condition, files in conditions.items():
        row: list[str] = [names.get(condition, condition)]
        row += [_few({value(f) for f in files}) for _, value in shown]
        for channel in channels:
            for statistic in (MEDIAN, HIGH):
                found = [
                    v
                    for s in summaries
                    if s.condition == condition
                    and (v := recorded_value(s, channel, statistic)) is not None
                ]
                row.append(f"{median(found):,.4g}" if found else "-")
        rows.append(row)
    headers = ["condition", *(n.lower() for n, _ in shown)]
    for channel in channels:
        headers += [f"{channel}: middle brightness", f"{channel}: brightest pixels"]
    if len(headers) == 1:
        return ""
    return table_html(headers, rows, numeric=range(1 + len(shown), len(headers)))


def condition_names(inputs: PageInputs) -> dict[str, str]:
    """Return each condition's folder with its described name when that differs."""
    if inputs.description is None:
        return {}
    found = {}
    for key, condition in inputs.description.conditions.items():
        name, folder = condition.display_name or key, condition.source_folder
        found[folder] = folder if name == folder else f"{name} (folder {folder})"
    return found


__all__ = ["condition_names", "imaging_table", "setting_facts"]
