"""The channel check (contract §14.1): made-up measures of each image, no image read."""

from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing import channel_identity
from morphobricks_preprocessing.channel_identity import TEXTURE, check_channel_identity
from morphobricks_preprocessing.channel_identity_model import (
    CHANNEL_UNLIKE_OTHERS,
    POSSIBLE_CHANNEL_SWAP,
    REPEATS,
    WELLS,
    ChannelIdentitySettings,
    Unit,
    recorded_settings,
    settings_entry,
)
from morphobricks_preprocessing.channel_identity_text import channel_identity_text
from morphobricks_preprocessing.image_qc import MEASURED, METRICS, QC_VERSION, ImageQc
from morphobricks_preprocessing.image_qc_table import QcRow

UNITS = [Unit(c, r, t) for c in ("ctrl", "drug") for r in ("r1", "r2", "r3") for t in ("t1", "t2")]
ONE = UNITS[2]  # ctrl/r2/t1
# Each stain: its median, low and high percentile, and one number for its texture.
STAINS = {"Actin": (300, 50, 1500, 0.3), "DAPI": (800, 100, 4000, 0.05), "GFP": (150, 80, 600, 0.6)}


def image(unit, i, stains, rng, dtype="uint16"):
    """Return the summary and the QC rows of one image; each value varies by about 10 %."""
    path, names = f"{'/'.join(unit)}/{i}.tif", tuple(sorted(stains))
    values = {c: np.array(stains[c]) * rng.lognormal(0, 0.1) for c in names}
    median, low, high = (tuple(float(values[c][k]) for c in names) for k in range(3))
    none = (0.0,) * len(names)
    summary = ImageSummary(
        path, *unit, np.dtype(dtype), (1.0, 99.8), names, median, low, high, none,
        (True,) * len(names),
    )  # fmt: skip
    rows = []
    for c in names:
        texture = {name: min(0.99, float(values[c][3])) for name in METRICS}
        qc = ImageQc(status=MEASURED, reasons=(), **texture)
        rows.append(QcRow(("p", "f", "0", "0", *unit, path, "id", c), False, qc))
    return summary, rows


def experiment(edit=lambda unit, i, stains: stains, units=UNITS, images=6, dtype=None, seed=0):
    """Return the summaries and QC rows; ``edit`` may change the stains of an image."""
    rng = np.random.default_rng(seed)
    made = [
        image(u, i, edit(u, i, dict(STAINS)), rng, dtype(u) if dtype else "uint16")
        for u in units
        for i in range(images)
    ]
    return [s for s, _ in made], [row for _, rows in made for row in rows]


def exchanged(stains, a="DAPI", b="GFP"):
    return {**stains, a: stains[b], b: stains[a]}


def in_one_unit(unit, i, stains):
    return exchanged(stains) if unit == ONE else stains


def told(report):
    return {(f.code, f.unit, f.channel, f.nearest) for f in report.findings}


def test_channels_like_themselves_give_no_finding():
    report = check_channel_identity(*experiment())
    assert report.findings == report.images == report.not_checked == report.issues == ()
    assert len(report.compared) == 36 and min(c.own for c in report.compared) == 1
    assert report.against == REPEATS and len(report.judged) == 72
    assert all(sum(c.shares.values()) == pytest.approx(1) for c in report.compared)
    assert "36 channels of single wells or dishes compared with the other biological repeats" in (
        channel_identity_text(report)
    )


def test_two_exchanged_channels_are_one_warning_that_names_the_well():
    report = check_channel_identity(*experiment(in_one_unit))
    assert told(report) == {
        (POSSIBLE_CHANNEL_SWAP, ONE, "DAPI", "GFP"),
        (POSSIBLE_CHANNEL_SWAP, ONE, "GFP", "DAPI"),
    }
    (issue,) = report.validation_issues()
    assert (
        issue.paths == ("ctrl/r2/t1",) and "channels DAPI and GFP look exchanged" in issue.message
    )
    assert "100% of the images most like its DAPI are GFP" in issue.message
    text = channel_identity_text(report)
    text.encode("ascii")
    assert "(possible_channel_swap, 1):" in text and "Single images" not in text


def test_an_exchange_in_one_image_names_the_image_and_not_its_well():
    def one(unit, i, stains):
        return exchanged(stains) if (unit, i) == (ONE, 3) else stains

    report = check_channel_identity(*experiment(one))
    assert report.findings == ()
    (found,) = report.images
    assert found.image == "ctrl/r2/t1/3.tif" and found.channels == ("DAPI", "GFP")
    assert "- ctrl/r2/t1/3.tif: DAPI and GFP" in channel_identity_text(report)


def test_a_whole_repeat_of_three_is_named_and_no_other():
    report = check_channel_identity(
        *experiment(lambda u, i, s: exchanged(s) if u.biological_repeat == "r2" else s)
    )
    assert {f.unit for f in report.findings} == {u for u in UNITS if u.biological_repeat == "r2"}
    assert {f.code for f in report.findings} == {POSSIBLE_CHANNEL_SWAP}


def test_a_cycle_of_three_channels_has_no_pair():
    def cycle(unit, i, s):
        return dict(Actin=s["DAPI"], DAPI=s["GFP"], GFP=s["Actin"]) if unit == ONE else s

    assert told(check_channel_identity(*experiment(cycle))) == {
        (CHANNEL_UNLIKE_OTHERS, ONE, "Actin", "DAPI"),
        (CHANNEL_UNLIKE_OTHERS, ONE, "DAPI", "GFP"),
        (CHANNEL_UNLIKE_OTHERS, ONE, "GFP", "Actin"),
    }


def test_stains_of_one_intensity_are_told_apart_by_their_texture():
    def same(unit, i, s):
        s = {c: (*STAINS["DAPI"][:3], texture) for c, (*_, texture) in s.items()}
        return exchanged(s) if unit == ONE else s

    assert {f.unit for f in check_channel_identity(*experiment(same)).findings} == {ONE}


def test_a_channel_in_one_repeat_only_is_not_judged():
    def only(unit, i, s):
        return s if unit.biological_repeat == "r1" else {c: s[c] for c in ("Actin", "DAPI")}

    report = check_channel_identity(*experiment(only))
    assert report.findings == ()
    assert {(n.unit.biological_repeat, n.channel) for n in report.not_checked} == {("r1", "GFP")}
    assert "no image of this channel elsewhere" in report.not_checked[0].reason


def test_one_repeat_is_compared_with_its_other_wells():
    units = [u for u in UNITS if u.biological_repeat == "r2"]
    report = check_channel_identity(*experiment(in_one_unit, units))
    assert report.against == WELLS
    assert {f.unit for f in report.findings} == {ONE}
    assert "in the other wells or dishes" in report.issues[0].message


@pytest.mark.parametrize(("images", "compared"), [(1, 0), (2, 36)])
def test_a_few_images_are_too_few(images, compared):
    units = [u for u in UNITS if u.condition == "ctrl"][::2] if images == 1 else UNITS
    report = check_channel_identity(*experiment(units=units, images=images))
    assert len(report.compared) == compared
    if not compared:
        assert {n.reason for n in report.not_checked} == {
            "only 2 images of this channel elsewhere (at least 4 are needed)"
        }
        assert "no channel could be checked" in channel_identity_text(report)


def test_unlike_itself_is_only_said_where_all_neighbours_can_be_looked_at():
    def dim(unit, i, s):
        return {**s, "GFP": s["Actin"]} if unit == ONE else s

    many = check_channel_identity(*experiment(dim))
    assert told(many) == {(CHANNEL_UNLIKE_OTHERS, ONE, "GFP", "Actin")}
    few = check_channel_identity(*experiment(dim, images=2))
    assert few.findings == () and not any(c.can_be_unlike for c in few.compared)
    alone = experiment(dim, [u for u in UNITS if u.condition == "drug" or u == ONE])
    assert check_channel_identity(*alone).findings == ()  # the condition is in one repeat only


def test_what_cannot_be_measured_is_said_and_never_filled_in():
    summaries, rows = experiment(images=3)
    first, second, third = (s.source_relative_path for s in summaries[:3])
    flat = replace(summaries[0], p_high=(50.0, *summaries[0].p_high[1:]), p_low=(50.0, 100.0, 80.0))
    minus = replace(summaries[1], median=(-5.0, *summaries[1].median[1:]))
    rows = [
        replace(r, qc=replace(r.qc, tenengrad=None))
        if r.identity[7] == third and r.identity[9] == "Actin"
        else r
        for r in rows
    ]
    report = check_channel_identity([flat, minus, *summaries[2:]], rows)
    (left,) = report.not_checked  # the three images of Actin in this well
    assert (left.unit, left.channel) == (UNITS[0], "Actin")
    assert {first, second, third} <= report.judged  # by their other channels


def test_another_pixel_type_is_never_compared():
    def kind(unit):
        return "uint8" if unit.biological_repeat == "r1" else "uint16"

    report = check_channel_identity(*experiment(dtype=kind))
    assert {n.unit.biological_repeat for n in report.not_checked} == {"r1"}
    assert {c.unit.biological_repeat for c in report.compared} == {"r2", "r3"}


def test_one_channel_or_colour_has_nothing_to_compare():
    one = check_channel_identity(*experiment(lambda u, i, s: {"DAPI": s["DAPI"]}))
    assert not one.compared and "no other channel" in one.not_checked[0].reason
    colour = check_channel_identity(*experiment(), colour=True)
    assert not colour.compared and not colour.not_checked


def test_the_order_of_the_rows_and_the_batches_change_nothing(monkeypatch):
    summaries, rows = experiment(in_one_unit)
    found = check_channel_identity(summaries, rows)
    assert check_channel_identity(summaries[::-1], rows[::-1]) == found
    monkeypatch.setattr(channel_identity, "AT_ONCE", 7)
    assert check_channel_identity(summaries, rows) == found


def test_every_channel_has_equally_many_images_to_compare_with(monkeypatch):
    """A channel in few images is found among as many of the others, spread over the repeats."""
    seen = []
    nearest = channel_identity._nearest
    monkeypatch.setattr(channel_identity, "LARGEST", 15)
    monkeypatch.setattr(
        channel_identity, "_nearest", lambda v, o, k: seen.append((len(o), k)) or nearest(v, o, k)
    )
    check_channel_identity(*experiment())
    assert set(seen) == {(21, 3)}


def test_the_limits_are_recorded_whole_and_checked():
    limits = ChannelIdentitySettings(neighbours=5, exchanged=0.8, unlike=0)
    assert recorded_settings(settings_entry(limits)) == limits
    assert recorded_settings(None) is None and settings_entry(None) is None
    for bad in ({"neighbours": 5}, {**settings_entry(limits), "swap_limit": 1}, 3):
        with pytest.raises(ValueError, match="channel check's limits"):
            recorded_settings(bad)
    for name, bad in (("neighbours", 0), ("neighbours", 2.5), ("exchanged", 0.5), ("exchanged", 2),
                      ("unlike", -1), ("unlike", 0.5), ("unlike", None)):  # fmt: skip
        with pytest.raises(ValueError, match=name):
            ChannelIdentitySettings(**{name: bad})
    strict = check_channel_identity(*experiment(), ChannelIdentitySettings(unlike=0.0))
    assert strict.findings == ()


def test_the_intensity_measure_of_the_table_is_not_compared_twice():
    assert "otsu_threshold" not in TEXTURE and len(TEXTURE) == len(METRICS) - 1 and QC_VERSION
