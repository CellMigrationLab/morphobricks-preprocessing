"""One value for each image: how unlike the other images of its repeat it is."""

from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace as Fake

import pytest
from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing.image_check_limits import UNLIKE_FEWEST, UNLIKE_LIMIT
from morphobricks_preprocessing.image_unlike import LEAST, Unlike, unlike_values, with_unlike
from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report

LEVELS = [100, 110, 121, 90, 105, 130, 95]


def images(levels, repeat="r1", dtype="uint16", channels=("A",)):
    """Summaries of images with these medians; the brightest pixels are five times as bright."""
    n = len(channels)
    return [
        ImageSummary(
            f"c/{repeat}/{i}.tif", "c", repeat, "s", dtype, (1.0, 99.8), channels,
            (float(v),) * n, (1.0,) * n, (5.0 * v,) * n, (0.0,) * n, (True,) * n,
        )
        for i, v in enumerate(levels)
    ]  # fmt: skip


def _median(values):
    values, half = sorted(values), len(values) // 2
    return values[half] if len(values) % 2 else (values[half - 1] + values[half]) / 2


def spreads(values, least):
    """Each image of one repeat against its others, written out from the definition."""
    n = len(values) - 1
    apart = [
        (v - _median([w for j, w in enumerate(values) if j != i])) / math.sqrt(1 + 1.57 / n)
        for i, v in enumerate(values)
    ]
    middle = _median(apart)
    spread = max(1.4826 * _median([abs(v - middle) for v in apart]), least)
    return [v / spread for v in apart]


def test_the_value_is_the_one_written_out_by_hand():
    found = unlike_values(images(LEVELS), ())
    each = spreads([math.log2(v) for v in LEVELS], LEAST["median"])  # the same for both measures
    usual = max(_median([abs(v) for v in each]), 0.5)
    place = list(LEAST).index("median")
    for i, distance in enumerate(each):
        own = found[f"c/r1/{i}.tif"]
        assert own.value == pytest.approx(abs(distance) / usual, rel=1e-5)
        assert own.spreads[place] == pytest.approx(distance, rel=1e-5)
        assert own.spreads.count(None) == len(LEAST) - 2


def test_an_image_is_named_above_the_limit_with_its_channel():
    far = images([*LEVELS, 900], channels=("A", "B"))
    far[-1] = replace(far[-1], median=(105.0, 900.0), p_high=(525.0, 4500.0))
    report = with_unlike(summaries_report(far, IntensityCheckSettings()), ())
    own = report.unlike["c/r1/7.tif"]
    assert own.named and own.channel == "B" and own.value > UNLIKE_LIMIT
    assert own.channels["B"] > own.channels["A"]
    (issue,) = [i for i in report.warnings if i.code == "image_unlike_others"]
    assert issue.items == ("c/r1/7.tif",) and issue.channel == "B"
    assert sum(v.named for v in report.unlike.values()) == 1


def test_an_image_has_no_part_in_what_it_is_compared_with():
    place = list(LEAST).index("median")
    near, far = (
        unlike_values(images([*LEVELS, v]), ())["c/r1/7.tif"].spreads[place] for v in (300, 30_000)
    )
    assert far / near == pytest.approx(math.log2(30_000 / 105) / math.log2(300 / 105), rel=1e-5)


def test_fewer_than_four_images_of_a_repeat_are_not_compared():
    few = [*images(LEVELS[: UNLIKE_FEWEST - 1], "r2"), *images(LEVELS)]
    judged = {p.split("/")[1] for p, v in unlike_values(few, ()).items() if v.value is not None}
    assert judged == {"r1"}
    assert all(v == Unlike() for v in unlike_values(images(LEVELS[:3]), ()).values())
    assert None not in {v.value for v in unlike_values(images(LEVELS[:4]), ()).values()}


def test_images_that_are_all_the_same_are_not_unlike():
    found = unlike_values(images([100] * 6), ())
    assert {v.value for v in found.values()} == {0.0}
    almost = unlike_values(images([100, 100, 100, 100, 100, 101]), ())
    assert not any(v.named for v in almost.values())


def test_a_measure_that_is_missing_is_left_out_and_not_replaced():
    def rows(missing):
        return [
            Fake(
                relative_path=s.source_relative_path,
                key=(s.source_relative_path, "A"),
                qc=Fake(**{m: missing if m in missed else 1.0 + i for m in LEAST}),
            )
            for i, s in enumerate(images(LEVELS))
        ]

    missed = ("entropy", "correlation_4")
    left, none = (unlike_values(images(LEVELS), rows(v)) for v in (math.nan, None))
    assert left == none
    for own in left.values():
        assert [m for m, v in zip(LEAST, own.spreads, strict=True) if v is None] == [*missed[::-1]]
        given = [v for v in own.spreads if v is not None]
        usual = math.sqrt(sum(v * v for v in given) / len(given)) / own.value
        assert usual == pytest.approx(_usual(left), rel=1e-9)


def _usual(found):
    """What the distances were divided by: the same number for every image of a run."""
    own = found["c/r1/0.tif"]
    given = [v for v in own.spreads if v is not None]
    return math.sqrt(sum(v * v for v in given) / len(given)) / own.value


def test_images_of_decimals_give_the_values_of_the_same_images_in_whole_numbers():
    whole = unlike_values(images([v * 100 for v in LEVELS]), ())
    decimals = unlike_values(images([v / 1000 for v in LEVELS], dtype="float32"), ())
    for path, own in whole.items():
        assert decimals[path].value == pytest.approx(own.value, rel=1e-6)
