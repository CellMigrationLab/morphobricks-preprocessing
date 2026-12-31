"""Which channel a mask follows, and the images in which it follows none (``mask_follow``).

What these tests hold: known answers of the separation, equal to the Mann-Whitney U; gain, offset
and direction do not matter; only an image unlike the mask's others is named; and a wrong mask file
does not change the channel a mask is drawn on.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing.mask_follow import (
    CROWDED,
    FOLLOWS,
    LEAST,
    NONE,
    Follows,
    ImageFollow,
    Separation,
    ranked,
    separation,
)

INSIDE = np.zeros((20, 20), bool)
INSIDE[:10] = True


def test_a_complete_difference_is_1_or_minus_1_and_none_is_0():
    bright = np.where(INSIDE, 9.0, 3.0)
    assert separation(bright, INSIDE) == Separation(1.0, 9.0, 3.0)
    assert separation(-bright, INSIDE).value == -1.0
    assert separation(np.full((20, 20), 5.0), INSIDE).value == 0.0
    assert [separation(v, INSIDE).pairs for v in (bright, -bright, 0 * bright)] == [100, 0, 50]


def test_a_known_answer_with_equal_values():
    # inside: half 1, half 2; outside: all 1. Of the pairs, half are above and half are equal.
    values = np.ones((20, 20))
    values[:5] = 2
    assert separation(values, INSIDE).value == pytest.approx(0.5)
    assert separation(values, INSIDE).pairs == 75


def test_it_is_the_mann_whitney_u_and_ignores_gain_and_offset():
    stats = pytest.importorskip("scipy.stats")
    values = np.random.default_rng(0).integers(0, 40, (20, 20)).astype(float) + 5 * INSIDE
    u = stats.mannwhitneyu(values[INSIDE], values[~INSIDE]).statistic
    found = separation(values, INSIDE).value
    assert found == pytest.approx(2 * u / (200 * 200) - 1)
    assert separation(1000 - 0 + 7 * values, INSIDE).value == pytest.approx(found)
    assert separation(values, INSIDE, ranked(values)).value == found


def test_values_that_are_no_number_are_left_out():
    values = np.where(INSIDE, 9.0, 3.0)
    values[0, :3] = np.nan, np.inf, -np.inf
    assert separation(values, INSIDE) == Separation(1.0, 9.0, 3.0)
    assert np.isnan(ranked(values)[0, :3]).all() and np.isnan(ranked(values)).sum() == 3
    assert separation(np.full((20, 20), np.nan), INSIDE) is None


def test_nothing_is_compared_with_few_pixels():
    few = np.zeros((20, 20), bool)
    few.flat[: LEAST - 1] = True
    assert separation(np.ones((20, 20)), few) is None
    assert separation(np.ones((20, 20)), ~few) is None
    few.flat[LEAST - 1] = True
    assert separation(np.ones((20, 20)), few) is not None


def image(path, mask="nuclei", **channels):
    found = {c: Separation(v, 2.0, 1.0) for c, v in channels.items()}
    return ImageFollow(mask, path, found, 0.1)


def test_an_image_whose_mask_follows_nothing_is_named_only_beside_images_that_do():
    good = [image(f"{i}.tif", dna=0.9, actin=0.1) for i in range(3)]
    bad = image("bad.tif", dna=-0.03, actin=0.05)
    assert Follows((*good, bad)).astray() == [bad]
    assert Follows((good[0], bad)).astray() == [bad]  # one other image is enough
    assert Follows((bad,)).astray() == []
    weak = [image(f"w{i}.tif", mask="cells", dna=0.2) for i in range(4)]
    assert Follows(tuple(weak)).astray() == []  # weak everywhere: it cannot be judged
    half = [image(f"m{i}.tif", dna=0.4) for i in range(4)]
    assert Follows((*good, *half, bad)).astray() == []  # 3 of 7 others follow a channel


def test_the_limits_of_the_rule():
    good = image("a.tif", dna=FOLLOWS)
    assert Follows((good, image("b.tif", dna=NONE))).astray() == []
    assert len(Follows((good, image("b.tif", dna=NONE - 0.01))).astray()) == 1
    assert Follows((image("a.tif", dna=FOLLOWS - 0.01), image("b.tif", dna=0.0))).astray() == []
    dark = image("a.tif", dna=-0.9)  # a mask of dim objects follows its channel too
    assert len(Follows((dark, image("b.tif", dna=0.1))).astray()) == 1


def test_outlines_over_almost_the_whole_image_are_noted_apart():
    good, crowded = image("a.tif", dna=0.9), replace(image("b.tif", dna=0.0), covered=CROWDED)
    found = Follows((good, crowded))
    assert found.astray() == [] and found.crowded() == [crowded]
    less = replace(crowded, covered=CROWDED - 0.01)
    assert Follows((good, less)).astray() == [less] and Follows((good, less)).crowded() == []


def test_another_strong_channel_is_not_called_nothing():
    """A failed stain, or another order of the channels, is not a wrong mask file."""
    found = Follows((image("a.tif", dna=0.9, actin=0.1), image("b.tif", dna=0.0, actin=0.8)))
    assert found.astray() == []


def test_the_channel_is_the_strongest_over_the_run_whatever_a_wrong_mask_says():
    good, bad = image("a.tif", dna=0.9, actin=0.3), image("b.tif", dna=0.0, actin=0.2)
    found = Follows((good, bad))
    assert found.channels("nuclei") == [("dna", 0.9), ("actin", 0.3)]
    assert found.channel("nuclei", ("actin",)) == "actin"
    assert found.channel("nuclei", ("mito",)) is None and found.channels("cells") == []
    assert [i.path for i in found.weakest("nuclei")] == ["b.tif", "a.tif"]
