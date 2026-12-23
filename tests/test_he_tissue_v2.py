"""The rule ``he_tissue_v2``: ``he_tissue_v1`` on the plane rescaled to its own white (v0.10.1).

``he_tissue_v1`` fixes the white at 255. On scans whose glass is grey (Zenodo 4550300's TMA
cores: glass near (127, 135, 145)) every pixel reads as stained, ``H >= 0.05`` everywhere, and
v1 keeps 0 % ("nothing kept: an empty region"). v2 estimates the white per channel as the median
of the brightest 0.1 % of pixels (by ``R + G + B``), rescales with normalization's
``rescale_to_white`` and applies v1's components unchanged.

- the record: v1's components, version 2, the white stated; v1's record unchanged;
- the estimate, against a plain re-statement of its definition;
- v2 is exactly v1 on the rescaled plane, and v1 itself when the brightest pixels are white;
- a crop of a real core (``tests/data/he_core_1B_D9_crop.npz``, CC-BY-4.0, see
  ``tests/data/make_he_core_crop.py``): v1 keeps 0 %, v2 a plausible tissue share, through the
  array route and through a run whose TIFF is tagged MINISBLACK with the RGB header override;
- blank slides, white or grey glass: nothing kept.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("skimage")

from morphobricks_normalization.optical_density import check_white, rescale_to_white  # noqa: E402

from he_tissue_tree import (  # noqa: E402
    IDENTITY_PATCH,
    UNIT,
    identities,
    pi_style,
    rgb_run,
    synthetic_he,
    threshold_image,
)
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask_array  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import (  # noqa: E402
    joint_histogram,
    rule_record,
    white_from_histogram,
)

CROP = Path(__file__).parent / "data" / "he_core_1B_D9_crop.npz"
CROP_SHA256 = "1d6f85da792938f00b9d64f61016e9a4fbc0cd5981240bf37d6de3f6353dfd14"


def record(rule):
    return rule_record(rule, hed_source="skimage.color.hed_from_rgb", hed_sha256="0" * 64)


def estimate_white(rgb):
    """The white of a ``(Y, X, 3)`` array through the one implementation (TM3)."""
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    return white_from_histogram(joint_histogram(pixels), rgb.shape[0] * rgb.shape[1])


def core_crop():
    rgb = np.load(CROP)["rgb"]
    assert hashlib.sha256(rgb.tobytes()).hexdigest() == CROP_SHA256
    return rgb


def blank(colour, noise, seed=0):
    rng = np.random.default_rng(seed)
    pixels = rng.normal(colour, noise, (256, 256, 3)) if noise else np.full((256, 256, 3), colour)
    return np.clip(np.rint(pixels), 0, 255).astype(np.uint8)


# The record -------------------------------------------------------------------------------------


def test_v2_is_v1s_components_with_the_white_estimated():
    v1, v2 = record("he_tissue_v1"), record("he_tissue_v2")
    assert (v2["id"], v2["version"], v2["status"]) == ("he_tissue", 2, "provisional")
    assert v2["components"] == v1["components"]  # no threshold or size changed
    assert v2["colour"] == v1["colour"] and v2["combine"] == v1["combine"]
    assert v2["input"] == {"image_type": "rgb", "dtype": "uint8", "white": "estimated"}
    assert "99.9" in v2["white"]["estimate"] and "median" in v2["white"]["estimate"]
    assert v2["white"]["rescale"]["function"] == (
        "morphobricks_normalization.optical_density.rescale_to_white"
    )
    # v1 is unchanged: its white fixed, no estimate.
    assert v1["version"] == 1 and v1["input"]["white"] == [255, 255, 255] and "white" not in v1


# The estimate -----------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_the_white_is_the_median_of_the_brightest_tenth_of_a_percent(seed):
    rgb = np.random.default_rng(seed).integers(0, 256, (97, 131, 3), dtype=np.uint8)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    sums = flat.sum(axis=1)
    ordered = np.sort(sums)
    position = 0.999 * (len(ordered) - 1)  # NumPy's "linear" percentile, written out
    below = int(np.floor(position))
    limit = ordered[below] + (position - below) * (ordered[below + 1] - ordered[below])
    expected = tuple(float(np.median(flat[sums >= limit][:, c])) for c in range(3))
    assert estimate_white(rgb) == expected


def test_the_white_is_at_least_1_and_a_uniform_plane_is_its_own_white():
    assert estimate_white(np.zeros((8, 8, 3), np.uint8)) == (1.0, 1.0, 1.0)
    assert estimate_white(np.full((8, 8, 3), (127, 135, 145), np.uint8)) == (127.0, 135.0, 145.0)


# v2 = v1 on the rescaled plane -------------------------------------------------------------------


@pytest.mark.parametrize(
    "image",
    ["crop", "threshold", "pi1", "pi3", "synthetic"],
)
def test_v2_is_v1_on_the_plane_rescaled_to_its_white(image):
    rgb = {
        "crop": core_crop,
        "threshold": lambda: threshold_image()[0],
        "pi1": lambda: pi_style("pi1"),
        "pi3": lambda: pi_style("pi3"),
        "synthetic": lambda: synthetic_he()[0],
    }[image]()
    rescaled, _ = rescale_to_white(rgb, check_white(estimate_white(rgb)))
    v2 = he_tissue_mask_array(rgb, rule="he_tissue_v2")
    v1 = he_tissue_mask_array(rescaled, rule="he_tissue_v1")
    assert np.array_equal(v2.mask, v1.mask)
    assert dict(v2.record.fractions) == dict(v1.record.fractions)


def test_v2_is_v1_itself_when_the_brightest_pixels_are_white():
    rgb = pi_style("pi2")
    rgb[:40, :40] = 255  # glass at full white
    assert estimate_white(rgb) == (255.0, 255.0, 255.0)
    v1 = he_tissue_mask_array(rgb, rule="he_tissue_v1")
    v2 = he_tissue_mask_array(rgb, rule="he_tissue_v2")
    assert np.array_equal(v1.mask, v2.mask)


def test_the_preview_states_the_white_it_rescaled_to():
    rgb = core_crop()
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    v2 = helper.rule_on_plane(pixels, helper.current_rule("he_tissue_v2"), image="crop")
    v1 = helper.rule_on_plane(pixels, helper.current_rule("he_tissue_v1"), image="crop")
    assert v2.white == estimate_white(rgb) and v1.white is None
    assert np.array_equal(v2.rgb, pixels)  # the plane read, not the rescaled one


# The regression: a real core --------------------------------------------------------------------


def test_v1_keeps_nothing_on_a_grey_glass_core_and_v2_keeps_its_tissue():
    rgb = core_crop()
    v1 = he_tissue_mask_array(rgb, rule="he_tissue_v1").record.fractions
    assert v1["kept"] == 0.0 and v1["nuclei"] == 1.0  # the reported failure
    v2 = he_tissue_mask_array(rgb, rule="he_tissue_v2").record.fractions
    assert 0.25 <= v2["kept"] <= 0.6  # 0.350: stroma kept
    assert 0.3 <= v2["background"] <= 0.7  # 0.515: the glass and the lumen
    assert 0.05 <= v2["nuclei"] <= 0.3  # 0.135
    assert v2["red_cells"] < 0.01


@pytest.mark.parametrize(
    ("colour", "noise"),
    [((255, 255, 255), 0), ((242, 242, 244), 2), ((127, 135, 145), 2), ((127, 135, 145), 0)],
)
def test_a_blank_slide_keeps_nothing(colour, noise):
    found = he_tissue_mask_array(blank(colour, noise), rule="he_tissue_v2")
    assert found.record.fractions["kept"] < 0.01


def test_the_run_route_with_the_header_override_keeps_the_cores_tissue(tmp_path, monkeypatch):
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    rgb = core_crop()
    # The scanner wrote MINISBLACK for its R, G, B samples: read with the RGB header override.
    run = rgb_run(tmp_path, {"a.tif": rgb}, override=True, scanner={"a.tif"})
    result = run.he_tissue_mask(f"{UNIT}/a.tif", output_mask_id="HETissue", rule="he_tissue_v2")
    assert result.record["rule"]["version"] == 2
    assert result.record["rgb_header_override"]["image"]["override"] == "used"
    assert 0.25 <= result.fractions["kept"] <= 0.6
    assert dict(result.fractions) == dict(
        he_tissue_mask_array(rgb, rule="he_tissue_v2").record.fractions
    )
