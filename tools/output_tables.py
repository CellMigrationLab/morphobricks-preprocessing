"""Write ``docs/output-tables.md``: every column of the tables a run writes.

The column names come from the code; the meaning and unit of each are written here. The columns of
``plane_histograms.parquet`` belong to the normalization library, whose own page is linked. A column
without a meaning or a unit stops the page, and ``tests/test_output_tables.py`` fails when the page
is out of date or a run writes a table that is not on it.

Usage: ``python tools/output_tables.py``.
"""

from __future__ import annotations

from pathlib import Path

from morphobricks_normalization import summaries

from morphobricks_preprocessing import design, image_qc_table

PAGE = Path(__file__).resolve().parents[1] / "docs" / "output-tables.md"

LABELS = {
    "position_id": ("Name of the image in its technical repeat", "text"),
    "image_file": ("File name of the image", "text"),
    "z": ("Z plane, from 0", "index"),
    "t": ("Time point, from 0", "index"),
    "condition": ("Condition (folder name; `single` if none)", "text"),
    "biological_repeat": ("Biological repeat (folder name; `single` if none)", "text"),
    "technical_repeat": ("Technical repeat (folder name; `single` if none)", "text"),
    "source_relative_path": ("Path of the image in the experiment folder", "text"),
    "plane_id": ("Path, Z and time point of the plane", "text"),
}
QC = {
    **LABELS,
    "channel": ("Channel ID", "text"),
    "read_in_blocks": ("Whether the plane was too large to read whole", "true/false"),
    "qc_status": (
        "`measured`, or why not: `non_finite_pixels` (some pixels are not numbers), "
        "`no_finite_pixels`",
        "text",
    ),
    "otsu_threshold": ("Otsu threshold between dark and bright pixels", "pixel value"),
    "otsu_separation": (
        "How clearly dark and bright pixels separate, 0 to 1. Noise alone gives about 0.64, and so "
        "can a dense field: the value does not show that an image is empty",
        "none",
    ),
    "foreground_fraction": ("Share of the pixels above the Otsu threshold", "fraction"),
    "entropy": ("How varied the pixel values are, 0 to 6", "bits"),
    "normalized_variance": ("Contrast: variance / mean²", "none"),
    "tenengrad": ("Sharpness: mean squared slope / mean²", "none"),
    "laplacian_variance": ("Sharpness of the finest detail / mean²", "none"),
    "correlation_1": (
        "Correlation of each pixel with its neighbour; about 0 in an empty image",
        "none",
    ),
    "correlation_4": ("The same, 4 pixels apart", "none"),
    "correlation_16": ("The same, 16 pixels apart", "none"),
    "local_focus_median": ("Contrast within 64 tiles of the image: the median tile", "none"),
    "local_focus_p10": (
        "The same, the 10th percentile: how much of the image holds content, not focus",
        "none",
    ),
    "tile_mean_cv": ("Unevenness: how much the mean of the 64 tiles varies (SD / mean)", "none"),
    "blank_reasons": ("Why a measure is empty, as `measure=reason`", "text"),
    "intensity_median": (
        "Median intensity. In colour images of stained tissue: of the image's stained pixels, "
        "as in `report.html`",
        "pixel value",
    ),
    "intensity_p99_8": (
        "Brightest pixels: the 99.8th percentile. Empty for stained tissue",
        "pixel value",
    ),
    "intensity_p1": ("Background: the 1st percentile. Empty for stained tissue", "pixel value"),
    "qc_version": ("Version of these measures", "number"),
}
DESIGN = {
    "condition": LABELS["condition"],
    "biological_repeat": LABELS["biological_repeat"],
    "repeat_group": ("Repeats with the same group are paired across conditions", "text"),
    "control": ("Whether another condition is compared against this one", "true/false"),
    "image_count": (
        "Images counted in the description; images left out later with `--exclude` are "
        "still counted",
        "count",
    ),
    "technical_repeat_count": ("Technical repeats; 0 if there are no such folders", "count"),
    "confirmed": ("Whether you confirmed that the repeat is comparable", "true/false"),
    "confirmed_on": ("Day of that confirmation", "date"),
    "schema_version": ("Version of this table layout", "number"),
}
SUMMARY = {
    **LABELS,
    "Intensity_MedianIntensity": ("Median of all pixels, background included", "pixel value"),
    "Intensity_LowPercentile": ("1st percentile of the pixels", "pixel value"),
    "Intensity_HighPercentile": ("99.8th percentile of the pixels", "pixel value"),
    "Intensity_SaturatedFraction": (
        "Share of the pixels at the highest value of the pixel type; empty for float images",
        "fraction",
    ),
    "Histogram_Exact": (
        "`False` if computed from binned values, so slightly rounded",
        "true/false",
    ),
}


def _row(column: str, meaning: str, unit: str) -> str:
    """Return one table row; a column without a meaning or a unit is refused."""
    if not meaning.strip() or not unit.strip():
        raise ValueError(f"Column {column} has no meaning or no unit.")
    return f"| `{column}` | {meaning} | {unit} |"


def _table(columns: list[str], meanings: dict[str, tuple[str, str]]) -> str:
    """Return the Markdown table of ``columns``; ``<ID>`` stands for a channel ID."""
    rows = [_row(name, *meanings[name.removesuffix("_<ID>")]) for name in columns]
    return "\n".join(["| Column | Meaning | Unit |", "|---|---|---|", *rows])


def page() -> str:
    """Return the text of the page."""
    summary = [*summaries.SHARED_COLUMNS, *(f"{n}_<ID>" for n in summaries.SUMMARY_FEATURES)]
    return f"""# Output tables

<!-- Made by tools/output_tables.py; do not edit by hand. -->

Every column of the tables in the output folder. `<ID>` is a channel ID, for example `DNA`. "Pixel
value" is the grey level stored in your image: compare it only between images taken with the same
settings and staining.

**Join two tables** by `plane_id` (one plane), `source_relative_path` (one image), or `condition`
and `biological_repeat` together. Names such as `01` are text, but Excel and a plain
`pandas.read_csv` turn them into 1: give `dtype={{"condition": str, "biological_repeat": str,
"technical_repeat": str, "position_id": str, "repeat_group": str, "channel": str}}`.

## `plane_histograms.parquet`

One row per plane (one image at one Z and time point), identified by `plane_id`: its labels and the
histogram of each channel.
[Every column](https://github.com/CellMigrationLab/morphobricks-normalization/blob/main/docs/output-tables.md).
For intensities, use the table [below](#one-row-per-image).

## `image_qc.csv`

One row per plane and channel, identified by `plane_id` and `channel`. For looking, not for
excluding. An empty cell means "not defined", never zero. A camera offset or more background lowers
the measures divided by the mean, so compare images with the same camera settings.
[Exact definitions](advanced/contract.md#19-image-qc-metrics-image_qccsv-qc_version-3).

{_table(list(image_qc_table.COLUMNS), QC)}

## `experiment_design.csv`

One row per `condition` and `biological_repeat`.

{_table(list(design.DESIGN_COLUMNS), DESIGN)}

## One row per image

Not a file: [a few lines of Python](advanced/histogram-table.md#read-the-table) make it from
`plane_histograms.parquet`. One row per image, identified by `source_relative_path`; all its slices
and time points are taken together.

{_table(summary, SUMMARY)}
"""


if __name__ == "__main__":
    PAGE.write_text(page(), encoding="utf-8", newline="\n")
