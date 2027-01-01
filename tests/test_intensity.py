from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.checks import IntensityCheckSettings, intensity_checks
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.parquet_io import write_plane_histograms
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.summaries import image_summaries

from morphobricks_preprocessing.intensity import (
    GLASS_CODES,
    INTENSITY_CODES,
    NOTE_CODES,
    IntensityReport,
    check_intensities,
    check_table,
    cumulative_share,
    intensity_summary,
    intensity_text,
    repeat_boxes,
    repeat_distributions,
)


def record(path, condition, repeat, channels, z=0, ids=None):
    """One table row: ``channels`` are 2D arrays, one per channel, named ``C0``, ``C1``, ..."""
    return PlaneRecord(
        source_relative_path=path,
        condition=condition,
        biological_repeat=repeat,
        technical_repeat="single",
        histograms=[compute_plane_histogram(c) for c in channels],
        z=z,
        position_id=path.rsplit("/", 1)[-1].removesuffix(".tif"),
        channels=tuple(ids or (f"C{c}" for c in range(len(channels)))),
    )


def plane(level, rng, spread=10, shape=(16, 16)):
    return np.clip(rng.normal(level, spread, shape), 0, 254).astype(np.uint8)


def rows(levels_by_group, seed=0, saturated=(), blank=()):
    """Two channels per image: channel 0 at the given level, channel 1 the same in every image."""
    rng = np.random.default_rng(seed)
    second = plane(60, np.random.default_rng(99))
    records = []
    for (condition, repeat), levels in levels_by_group.items():
        for i, level in enumerate(levels):
            path = f"{condition}/{repeat}/img_{i}.tif"
            first = plane(level, rng)
            if path in saturated:
                first[:4] = 255
            if path in blank:
                first[:] = 7
            for z in range(2):
                records.append(record(path, condition, repeat, [first, second], z))
    return records


def codes(issues):
    return [issue.code for issue in issues]


@pytest.fixture
def table():
    # ctrl/rep1 has an outlier image in C0; drug is brighter overall (a treatment
    # effect, never reported); ctrl/rep3 is 1.5 times as bright as ctrl/rep2 and drug's two
    # repeats are alike; solo has one biological repeat, which gets a note instead.
    return rows(
        {
            ("ctrl", "rep1"): [100, 102, 98, 101, 99, 180],
            ("ctrl", "rep2"): [100, 103, 97, 101, 99],
            ("ctrl", "rep3"): [160, 162, 158, 161, 159],
            ("ctrl", "rep4"): [101, 99, 102, 98, 100],
            ("drug", "rep1"): [200, 202, 198, 201, 199],
            ("drug", "rep2"): [200, 203, 197, 201, 199],
            ("solo", "rep1"): [100, 102, 98, 101, 99],
        },
        saturated=("drug/rep1/img_0.tif",),
        blank=("drug/rep2/img_4.tif",),
    )


def test_the_checks_are_the_normalization_bricks(table):
    report = check_intensities(table)
    summaries = image_summaries(table)
    assert report.summaries == tuple(summaries)
    assert report.issues == tuple(intensity_checks(summaries))
    # Every channel has finite pixels, so the code of normalization #57 is absent; the others are
    # this brick's own (test_signal_checks.py).
    other = {
        "channel_without_finite_pixels",
        "saturated_signal",
        "tissue_mostly_lost",
        *GLASS_CODES,
    }
    assert set(codes(report.warnings)) == set(INTENSITY_CODES) - other
    # Normalization 0.11.0's info notes, checks that could not be made, are not warnings:
    # solo has one biological repeat, and C1 is the same in every image (zero spread).
    assert set(codes(report.notes)) == {
        "image_outlier_not_assessable",
        "repeat_shift_not_assessable",
    }
    assert set(report.warnings) | set(report.notes) == set(report.issues)
    assert all(i.severity == "info" for i in report.notes)
    assert all(i.severity == "warning" for i in report.warnings)
    assert report.channel_ids == ("C0", "C1") and report.high_percentile == 99.8


def test_each_finding_names_the_channel(table):
    report = check_intensities(table)
    outliers = [i for i in report.issues if i.code == "image_intensity_outlier"]
    assert {i.items for i in outliers} >= {("ctrl/rep1/img_5.tif",)}
    assert {i.channel for i in outliers} == {"C0"}
    assert all("channel C0" in i.message for i in outliers)
    shifts = [i for i in report.issues if i.code == "repeat_intensity_shift"]
    assert {i.items for i in shifts} == {("ctrl/rep2", "ctrl/rep3")}  # dimmest, brightest
    # Conditions are never compared with each other.
    assert not any(i.items[0].startswith("drug/") for i in shifts)


def test_settings_change_the_findings(table):
    loose = check_intensities(table, IntensityCheckSettings(outlier_limit=1000))
    assert "image_intensity_outlier" not in codes(loose.issues)
    assert "repeat_intensity_shift" in codes(loose.issues)  # it has a limit of its own
    far = check_intensities(table, IntensityCheckSettings(repeat_fold_limit=2))
    assert "repeat_intensity_shift" not in codes(far.issues)
    strict = check_intensities(table, IntensityCheckSettings(saturation_limit=0.5))
    assert "saturated_image" not in codes(strict.issues)
    few = check_intensities(table, IntensityCheckSettings(min_images=7))
    assert "image_intensity_outlier" not in codes(few.issues)
    assert few.settings.min_images == 7


def test_flagged_images_and_shifted_repeats_per_channel(table):
    report = check_intensities(table)
    flagged = report.flagged_images("C0")
    assert "image_intensity_outlier" in flagged["ctrl/rep1/img_5.tif"]
    assert "saturated_image" in flagged["drug/rep1/img_0.tif"]
    assert "no_intensity_spread" in flagged["drug/rep2/img_4.tif"]
    assert report.flagged_images("C1") == {}
    assert ("ctrl", "rep3") in report.shifted_repeats("C0")
    assert report.shifted_repeats("C1") == set()


def test_the_comparisons_named_are_those_the_warnings_name(table):
    for limit in (1.05, 1.5, 1.6, 3):
        report = check_intensities(table, IntensityCheckSettings(repeat_fold_limit=limit))
        named = [
            (c.channel, (f"{c.condition}/{c.lowest}", f"{c.condition}/{c.highest}"))
            for c in report.comparisons
            if report.is_named(c)
        ]
        warned = [(i.channel, i.items) for i in report.warnings if i.code.startswith("repeat_")]
        assert named == warned


def test_validation_issues_are_warnings_with_paths(table):
    report = check_intensities(table)
    converted = report.validation_issues()
    # Notes are not warnings, so they are not validation issues (owner decision 137).
    assert report.notes and len(converted) == len(report.warnings)
    assert not {i.code for i in converted} & set(NOTE_CODES)
    assert all(not issue.is_error for issue in converted)
    first = converted[0]
    assert first.code == report.issues[0].code and first.paths == report.issues[0].items
    assert first.action == report.issues[0].action


def test_repeat_boxes(table):
    report = check_intensities(table)
    boxes = repeat_boxes(report, "C0")
    assert [b.label for b in boxes] == [
        "ctrl / rep1",
        "ctrl / rep2",
        "ctrl / rep3",
        "ctrl / rep4",
        "drug / rep1",
        "drug / rep2",
        "solo / rep1",
    ]
    rep1 = boxes[0]
    assert len(rep1.paths) == len(rep1.medians) == len(rep1.highs) == 6
    assert rep1.flagged[5] and not any(rep1.flagged[:5])
    assert [b.shifted for b in boxes] == [False, True, True, False, False, False, False]
    assert not any(any(b.flagged) for b in repeat_boxes(report, "C1"))


def test_repeat_distributions_pool_one_channel_per_repeat(table):
    curves = repeat_distributions(table, "C0")
    assert list(curves) == ["ctrl", "drug", "solo"]
    assert list(curves["ctrl"]) == ["rep1", "rep2", "rep3", "rep4"]
    pooled = curves["ctrl"]["rep2"]
    # Five images, two planes each, 256 pixels per plane.
    assert pooled.pixel_count == 5 * 2 * 256
    share = cumulative_share(pooled)
    assert share[-1] == pytest.approx(1.0) and np.all(np.diff(share) >= 0)


def test_channels_without_finite_pixels_are_left_out():
    rng = np.random.default_rng(1)
    empty = np.full((8, 8), np.nan, np.float32)
    good = rng.normal(5, 1, (8, 8)).astype(np.float32)
    table = [
        record("a/r/x.tif", "a", "r", [empty, good]),
        record("a/r/y.tif", "a", "r", [good, good]),
    ]
    report = check_intensities(table)
    assert [b.paths for b in repeat_boxes(report, "C0")] == [("a/r/y.tif",)]
    assert list(repeat_distributions(table, "C0")["a"]) == ["r"]


def test_images_with_different_channels_are_checked_by_id():
    # Stage 3: an image without a channel is neither plotted nor pooled for it, never zero.
    rng = np.random.default_rng(2)
    good = rng.normal(50, 5, (8, 8)).clip(0, 254).astype(np.uint8)
    table = [
        record("a/r1/x.tif", "a", "r1", [good, good], ids=("DNA", "EXTRA")),
        record("a/r2/y.tif", "a", "r2", [good], ids=("DNA",)),
        record("a/r3/z.tif", "a", "r3", [good, good], ids=("EXTRA", "DNA")),
        record("a/r3/w.tif", "a", "r3", [good], ids=("DNA",)),
    ]
    report = check_intensities(table)
    assert report.channel_ids == ("DNA", "EXTRA")
    assert [b.paths for b in repeat_boxes(report, "EXTRA")] == [("a/r1/x.tif",), ("a/r3/z.tif",)]
    assert len(repeat_boxes(report, "DNA")) == 3
    # r3 has EXTRA in only one of its two images: its curve is not drawn (no silent subset).
    assert list(repeat_distributions(table, "EXTRA")["a"]) == ["r1"]
    assert list(repeat_distributions(table, "DNA")["a"]) == ["r1", "r2", "r3"]


def test_check_table_reads_the_csv(table, tmp_path):
    path = write_plane_histograms(
        table, tmp_path / "plane_histograms.parquet", channel_ids=("C0", "C1")
    )
    records, report = check_table(path)
    assert len(records) == len(table)
    assert report.issues == check_intensities(table).issues


def test_intensity_summary(table):
    assert intensity_summary(check_intensities(table)).startswith("36 images checked: ")
    quiet = check_intensities(rows({("a", "r"): [100, 100]}))
    # One biological repeat: normalization 0.11.0 notes, per channel, that repeats cannot
    # be compared. Notes are counted apart from warnings.
    assert codes(quiet.notes) == ["repeat_shift_not_assessable"] * 2 and not quiet.warnings
    assert intensity_summary(quiet) == "2 images checked: no intensity warnings, 2 notes."


def test_the_text_says_how_many_images_were_not_compared_with_others():
    # Issue #852: "12 images checked: no intensity warnings" when no image could be compared.
    folders = {(c, f"rep{r}"): [100, 100] for c in ("ctrl", "drug") for r in (1, 2, 3)}
    report = check_intensities(rows(folders))
    assert not report.warnings and report.not_compared() == (12, 0)
    first, second, limits = intensity_text(report).splitlines()[:3]
    assert first.startswith("Intensity checks: 12 images checked: no intensity warnings")
    assert second == (
        "  12 images not compared with others: fewer than 5 images in their condition and "
        "biological repeat. Only checks of each image on its own were made for them."
    )
    assert limits.startswith("  Limits: ")
    # the limit is the run's own, and nothing is said when every image was compared
    enough = check_intensities(rows(folders), IntensityCheckSettings(min_images=2))
    assert enough.not_compared() == (0, 0) and "not compared" not in intensity_text(enough)


def test_an_image_compared_in_only_some_channels_is_counted_apart():
    full = check_intensities(rows({("a", "r"): [100, 101, 102, 103, 104]}))
    blank = [replace(s, median=(s.median[0], None)) for s in full.summaries[:1]]
    report = IntensityReport((*blank, *full.summaries[1:]))
    assert report.not_compared() == (0, 4)  # C1 has 4 images with a value; the blank one has none
    assert report.not_compared_lines() == [
        "4 images compared with others in only some channels: fewer than 5 images in their "
        "condition and biological repeat have the other channels."
    ]
    nothing = [replace(s, median=(None, None)) for s in full.summaries]
    assert IntensityReport(tuple(nothing)).not_compared() == (0, 0)  # their own warning names them


def test_the_text_lists_the_notes_apart_from_the_warnings(table):
    # Normalization 0.11.0's info notes (checks that could not be made) follow the warnings in
    # their own section and are never counted as warnings (owner decision 137).
    report = check_intensities(table)
    text = intensity_text(report)
    warnings, notes = text.split("\nNotes (checks that could not be made; these are not warnings):")
    assert "(image_intensity_outlier, " in warnings and "(repeat_intensity_shift, " in warnings
    assert not any(code in warnings for code in NOTE_CODES)
    shifts = [i for i in report.notes if i.code == "repeat_shift_not_assessable"]
    title = "Biological repeats that could not be compared"
    assert f"  {title} (repeat_shift_not_assessable, {len(shifts)}):" in notes
    assert "Condition 'solo', channel C0: biological repeats cannot be compared " in notes
    assert "(fewer than 2 biological repeats)" in notes
    assert f", {len(report.notes)} notes." in text.splitlines()[0]
    assert f"{len(report.warnings)} intensity warnings" in text.splitlines()[0]
