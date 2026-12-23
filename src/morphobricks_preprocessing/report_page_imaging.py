"""How each condition was imaged, from the recorded settings and brightness (design section 3c).

:func:`setting_facts` names the settings and the background that differ between the conditions and
:func:`imaging_table` lists them with the brightness of each condition. Descriptive only: the one
limit is the page's own for a difference it lists, no test is made, and whether a difference
comes from the microscope or from the condition is not said. Pure: everything comes from
:class:`.report_page_model.PageInputs`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from statistics import median

from morphobricks_normalization.summaries import ImageSummary

from .manifest_files import FileEntry
from .physical_sizes import pixel_size_groups
from .report_kit import table_html
from .report_page_design import named
from .report_page_findings import near_zero, recorded_value
from .report_page_listed import LISTED_FOLD
from .report_page_model import PageInputs
from .report_page_repeats import HIGH, LOW, MEDIAN
from .report_page_svg import number

NEGLIGIBLE = 0.01
"""A difference of background up to this part of the images' bright range is not named."""


def _sizes(files: Sequence[FileEntry], roles: str) -> dict[str, str]:
    """Return the known pixel sizes or Z steps by image, one text for the same size.

    Two sizes are the same by the rule every brick shares (:func:`.pixel_size_groups`), so
    rounding in the headers (0.1625 and 0.1624999) is no difference.
    """
    known = {}
    for f in files:
        size = {s.role: s.micrometers() for s in f.pixel_sizes if s.role in roles}
        if all(size.get(role) for role in roles):
            known[f.relative_path] = tuple(size[role] for role in roles)
    texts = {}
    for group in pixel_size_groups(known, roles=tuple(roles)):
        text = " x ".join(f"{side:.5g}" for side in known[min(group)]) + " µm"
        texts |= dict.fromkeys(group, text)
    return texts


def _planes(files: Sequence[FileEntry]) -> dict[str, str]:
    """Return the height and width of the images, where recorded."""
    found = {}
    for f in files:
        if f.shape is not None and f.roles is not None:
            size = dict(zip(f.roles, f.shape, strict=True))
            sides = [str(size[role]) for role in "YX" if role in size]
            found[f.relative_path] = " x ".join(sides) + " pixels"
    return found


_SETTINGS: tuple[tuple[str, Callable[[Sequence[FileEntry]], dict[str, str]]], ...] = (
    ("Image size", _planes),
    ("Pixel size", lambda files: _sizes(files, "YX")),
    ("Z step", lambda files: _sizes(files, "Z")),
    ("Slices", lambda files: {f.relative_path: str(f.z_count) for f in files}),
    ("Time points", lambda files: {f.relative_path: str(f.t_count) for f in files}),
)
"""Each setting's value by image, as text; an image without a known value is left out."""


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
    any image of another. Such a difference cannot be told from the effect of the condition. An
    unknown value is no difference: only recorded values are compared. The background is named
    by the same rule and a size (:func:`_backgrounds`).
    """
    conditions, found = _by_condition(inputs), []
    for name, read in _SETTINGS:
        known = read(inputs.manifest.files)
        values = {
            c: {known[f.relative_path] for f in files if f.relative_path in known}
            for c, files in conditions.items()
        }
        values = {c: v for c, v in values.items() if v}
        sets = list(values.values())
        if any(not a & b for i, a in enumerate(sets) for b in sets[i + 1 :]):
            found.append(f"{name}: {named([f'{c} {_few(v)}' for c, v in values.items()])}")
    found += _backgrounds(inputs)
    if not found:
        return []
    return [
        "Imaged differently between conditions, which can look like an effect of the condition. "
        + "; ".join(found)
        + "."
    ]


def _backgrounds(inputs: PageInputs) -> list[str]:
    """Return the channels whose background differs between conditions, with its values.

    The background is the image's recorded low percentile: an exposure, a camera setting or a
    haze changes it, and so can a sample that fills the image. Named when all the images of one
    condition are above all those of another, :data:`.report_page_listed.LISTED_FOLD` times in the
    middle image or more, by more than :data:`NEGLIGIBLE` of the bright range, and not both only a
    few grey levels. A value of 0 or below gives no ratio. The brightest pixels of such a channel
    are given beside it; alone they are not named: a condition can change them.
    Conditions with fewer images than the image check needs are not compared.
    """
    intensity = inputs.findings.intensity
    if intensity is None:
        return []
    found = []
    for channel in sorted({c for s in intensity.summaries for c in s.channels}):
        images: dict[str, list[tuple[float, ImageSummary]]] = {}
        for s in intensity.summaries:
            if (value := recorded_value(s, channel, LOW)) is not None:
                images.setdefault(s.condition, []).append((value, s))
        images = {c: v for c, v in images.items() if len(v) >= intensity.settings.min_images}
        values = {c: [value for value, _ in v] for c, v in sorted(images.items())}
        bright = {
            c: [b for _, s in images[c] if (b := recorded_value(s, channel, HIGH)) is not None]
            for c in values
        }
        ranges = [median(v) - median(values[c]) for c, v in bright.items() if v]
        least = NEGLIGIBLE * min(ranges, default=0.0)
        if any(
            min(high) > max(low)
            and 0 < LISTED_FOLD * median(low) <= median(high)
            and median(high) - median(low) > least
            and not near_zero(images[a][0][1], median(high), median(low))
            for a, high in values.items()
            for low in values.values()
        ):
            shown = named([f"{c} {number(median(v))}" for c, v in values.items()])
            most = named([f"{c} {number(median(v))}" for c, v in bright.items() if v])
            found.append(f"Background of {channel} (darkest pixels): {shown}; its brightest "
                         f"pixels: {most}")  # fmt: skip
    return found


def imaging_table(inputs: PageInputs, names: Mapping[str, str]) -> str:
    """Return how each condition was imaged and how bright it is; empty with one condition."""
    conditions = _by_condition(inputs)
    if len(conditions) < 2:
        return ""
    shown = []
    for name, read in _SETTINGS:
        known = read(inputs.manifest.files)
        texts = {f.relative_path: "not recorded" for f in inputs.manifest.files} | known
        if len(set(texts.values())) > 1:
            shown.append((name, texts))
    intensity = inputs.findings.intensity
    summaries = () if intensity is None else intensity.summaries
    channels = sorted({c for s in summaries for c in s.channels})
    rows = []
    for condition, files in conditions.items():
        row: list[str] = [names.get(condition, condition)]
        row += [_few({texts[f.relative_path] for f in files}) for _, texts in shown]
        for channel in channels:
            for statistic in (MEDIAN, HIGH):
                found = [
                    v
                    for s in summaries
                    if s.condition == condition
                    and (v := recorded_value(s, channel, statistic)) is not None
                ]
                row.append(number(median(found)) if found else "-")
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
