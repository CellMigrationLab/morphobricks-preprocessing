"""The rule ``he_tissue_v3`` (design he-tissue-mask §1, §7; Spec ADR 0005 BM15).

- the colour maths is normalization's, reused exactly: ``E``, ``H`` and ``OD`` are
  ``np.array_equal`` to calling ``stain.to_scalar`` and ``optical_density`` directly, and the
  modules make no ``log10``, ``log``, ``separate_stains`` or ``rgb2hed`` call;
- the comparison is made in float64;
- the clean-up boundaries (review w F5): 8-connected pieces, the image border, pieces of exactly
  799/800/801 and 199/200/201 px, the disks, and the order of the clean-up steps.

The morphology is checked against small reference implementations written here with plain
loops (``_ref_*``), not against SciPy.
"""

from __future__ import annotations

import ast
import math
from collections import deque
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("skimage")

from morphobricks_normalization import stain  # noqa: E402
from morphobricks_normalization.optical_density import check_white, optical_density  # noqa: E402
from morphobricks_normalization.scalar_inputs import rgb_yxc  # noqa: E402

from he_tissue_tree import _region, synthetic_he  # noqa: E402
from morphobricks_preprocessing import he_tissue_rule as rule_module  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import (  # noqa: E402
    BRIGHTNESS,
    background_pixels,
    clean_up,
    disk,
    open_disk,
    rule_record,
    tissue_components,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "morphobricks_preprocessing"
RULE = rule_record("he_tissue_v3", hed_source="skimage.color.hed_from_rgb", hed_sha256="0" * 64)


CLEANUP = RULE["components"][0]["cleanup"]


# Reference morphology (plain loops) -------------------------------------------------------------


def _ref_disk(r):
    return [
        (dy, dx) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if dy * dy + dx * dx <= r * r
    ]


def _ref_dilate(mask, r):
    out = np.zeros_like(mask)
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys, xs, strict=True):
        for dy, dx in _ref_disk(r):
            if 0 <= y + dy < mask.shape[0] and 0 <= x + dx < mask.shape[1]:
                out[y + dy, x + dx] = True
    return out


def _ref_erode_clipped(mask, r):
    out = np.zeros_like(mask)
    for y in range(mask.shape[0]):
        for x in range(mask.shape[1]):
            inside = [
                mask[y + dy, x + dx]
                for dy, dx in _ref_disk(r)
                if 0 <= y + dy < mask.shape[0] and 0 <= x + dx < mask.shape[1]
            ]
            out[y, x] = all(inside)
    return out


def _ref_open(mask, r):
    return _ref_dilate(_ref_erode_clipped(mask, r), r)


def _ref_pieces(mask):
    seen, pieces = np.zeros_like(mask), []
    for y, x in zip(*np.nonzero(mask), strict=True):
        if seen[y, x]:
            continue
        piece, queue = [], deque([(y, x)])
        seen[y, x] = True
        while queue:
            cy, cx = queue.popleft()
            piece.append((cy, cx))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1]:
                        if mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            queue.append((ny, nx))
        pieces.append(piece)
    return pieces


def _ref_remove(mask, size):
    out = np.zeros_like(mask)
    for piece in _ref_pieces(mask):
        if len(piece) >= size:
            for y, x in piece:
                out[y, x] = True
    return out


def _ref_clean_up(mask):
    """Opened, gaps under 800 px filled, islands under 200 px absorbed."""
    opened = _ref_open(mask, 2)
    filled = opened if opened.all() else _ref_remove(opened, 800)
    return ~_ref_remove(~filled, 200)


def _background(mask):
    """The background of a plane as bright as its glass where ``mask``, else half as bright."""
    return tissue_components(np.where(mask, 1.0, 0.5), RULE).background


def _open_region(n):
    """A region of exactly ``n`` px (794 to 815) that an opening by disk(2) leaves unchanged."""
    return _region((60, 60), 10, 10, n)


# Colour maths: normalization's, exactly --------------------------------------------------------


def test_e_h_and_od_are_normalizations_arrays_exactly():
    rgb, _ = synthetic_he()
    pixels = np.ascontiguousarray(np.moveaxis(rgb, -1, 0))
    pixels[0, 0, 0] = 0  # a channel at 0: floored
    from morphobricks_preprocessing.he_tissue_compute import optical_density_pair

    od, floored = optical_density_pair(pixels)
    expected_od, expected_floored = optical_density(
        rgb_yxc(pixels, "CYX"), check_white((255, 255, 255))
    )
    assert np.array_equal(od, expected_od)  # only the array
    assert floored == expected_floored and floored > 0
    assert od[0, 0, 0] == math.log10(255)
    scalar = stain.to_scalar(pixels, axes="CYX", preset="he_eosin")
    assert scalar.image.dtype == np.float32 and scalar.exclusion.dtype == np.float32


def test_optical_density_must_return_the_pair(monkeypatch):
    from morphobricks_preprocessing import he_tissue_compute

    pixels = np.full((3, 4, 4), 200, np.uint8)
    monkeypatch.setattr(he_tissue_compute, "optical_density", lambda rgb, white: rgb.astype(float))
    with pytest.raises(TypeError, match="pair"):
        he_tissue_compute.optical_density_pair(pixels)
    monkeypatch.setattr(
        he_tissue_compute, "optical_density", lambda rgb, white: (rgb.astype(np.float32), 0.0)
    )
    with pytest.raises(TypeError, match="float64"):
        he_tissue_compute.optical_density_pair(pixels)


@pytest.mark.parametrize("name", ["he_tissue_mask.py", "he_tissue_rule.py"])
def test_the_modules_compute_no_colour_maths_of_their_own(name):
    tree = ast.parse((SRC / name).read_text(encoding="utf-8"))
    used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    used |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert not used & {"log10", "log", "log2", "separate_stains", "rgb2hed", "hed_from_rgb"}
    strings = {
        node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and node.value
    }
    assert "hed_from_rgb" not in strings  # looked up only by the preset's own name for it


def test_the_hed_matrix_is_hashed_from_the_presets_name_for_it():
    import hashlib

    from skimage import color

    from morphobricks_preprocessing.he_tissue_mask import hed_matrix

    source, digest = hed_matrix()
    assert source == f"skimage.color.{stain.PRESETS['he_eosin'].matrix}"
    expected = np.ascontiguousarray(color.hed_from_rgb, dtype="<f8").tobytes()
    assert digest == hashlib.sha256(expected).hexdigest()


# The rule record ------------------------------------------------------------------------------


def test_only_the_known_rule_has_a_record():
    for unknown in ("he_tissue_v1", "he_tissue_v2", "he_tissue_v4"):
        with pytest.raises(ValueError, match="is not known; the known rules are he_tissue_v3$"):
            rule_record(unknown, hed_source="x", hed_sha256="0" * 64)
    assert RULE["connectivity"] == 8 and RULE["disk"] == "x*x + y*y <= r*r"


# The comparison ---------------------------------------------------------------------------------


def test_the_comparison_is_made_in_float64_and_includes_the_limit():
    values = [0.965, np.nextafter(0.965, 0), float(np.float32(0.965)), 1.0, 0.0]
    found = background_pixels(np.array([values]), RULE)
    assert found.tolist() == [[value >= 0.965 for value in values]]
    with pytest.raises(ValueError, match="float64"):
        background_pixels(np.ones((2, 2), np.float32), RULE)


@pytest.mark.parametrize("pixel", [[BRIGHTNESS, "<", 0.965], ["H", ">=", 0.965]])
def test_another_comparison_in_the_record_is_refused(pixel):
    record = {**RULE, "components": [{**RULE["components"][0], "pixel": [pixel]}]}
    with pytest.raises(ValueError, match="unknown comparison"):
        background_pixels(np.ones((2, 2)), record)


# F5: the clean-up boundaries ------------------------------------------------------------------


def test_the_disks_are_x2_plus_y2_at_most_r2():
    for r in (1, 2):
        expected = np.zeros((2 * r + 1, 2 * r + 1), bool)
        for dy, dx in _ref_disk(r):
            expected[dy + r, dx + r] = True
        assert np.array_equal(disk(r), expected)
    assert disk(1).sum() == 5 and disk(2).sum() == 13


def test_two_pieces_touching_only_diagonally_are_one_8_connected_piece():
    island = np.ones((60, 60), bool)
    island[10:20, 10:20] = False  # 100 px of tissue
    island[20:30, 20:30] = False  # 100 px more, touching only diagonally
    assert len(_ref_pieces(~island)) == 1
    assert np.array_equal(clean_up(island, CLEANUP[2:]), island)  # 200 px: kept together
    island[20:30, 20:30], island[20:30, 21:31] = True, False
    assert clean_up(island, CLEANUP[2:]).all()  # two pieces of 100: both absorbed


@pytest.mark.parametrize(("size", "kept"), [(799, False), (800, True), (801, True)])
def test_background_fewer_than_800_px_after_the_opening_is_kept_as_tissue(size, kept):
    region = _open_region(size)
    assert region.sum() == size and np.array_equal(_ref_open(region, 2), region)
    found = _background(region)
    assert np.array_equal(found, region if kept else np.zeros_like(region))


@pytest.mark.parametrize(("size", "kept"), [(199, False), (200, True), (201, True)])
def test_tissue_of_fewer_than_200_px_is_background(size, kept):
    tissue = np.zeros((60, 60), bool)
    tissue[0:10, 0:20] = True  # on the border: measured inside the image only
    tissue[9, 0], tissue[10, 0] = size >= 200, size > 200
    assert tissue.sum() == size
    found = clean_up(~tissue, CLEANUP[2:])
    assert np.array_equal(found, ~tissue) if kept else found.all()


@pytest.mark.parametrize("seed", range(4))
def test_the_clean_up_is_the_reference_on_random_shapes(seed):
    rng = np.random.default_rng(seed)
    mask = np.zeros((70, 90), bool)
    for _ in range(60):  # discs of glass and of tissue over each other
        y, x, r = rng.integers(0, 70), rng.integers(0, 90), rng.integers(1, 20)
        yy, xx = np.mgrid[:70, :90]
        mask[(yy - y) ** 2 + (xx - x) ** 2 <= r * r] = rng.random() < 0.6
    found = _background(mask)
    assert 0 < found.mean() < 1
    assert np.array_equal(found, _ref_clean_up(mask))


def test_the_opening_is_the_disk_clipped_by_the_border():
    mask = np.zeros((30, 30), bool)
    mask[0:12, 0:12] = True  # in the corner
    mask[20:24, 20:24] = True  # 4 x 4: the opening by disk(2) keeps only its open part
    mask[15, 0:30] = True  # one pixel wide: removed by the opening
    assert np.array_equal(open_disk(mask, 2), _ref_open(mask, 2))
    opened = open_disk(mask, 2)
    assert opened[0, 0:10].all() and opened[0:10, 0].all()  # not eaten from outside the image
    assert not opened[11, 11]  # the inner corner is
    assert not open_disk(mask, 2)[15].any()


def test_swapping_two_clean_up_steps_changes_the_result():
    region = _open_region(795)  # unchanged by the opening
    region[25, 41:58] = True  # a one-pixel line of 17 px: over 800 px before the opening
    assert region.sum() >= 800 and _ref_open(region, 2).sum() < 800
    assert not clean_up(region, CLEANUP).any()  # opened, then filled
    swapped = [CLEANUP[1], CLEANUP[0], CLEANUP[2]]
    assert np.array_equal(clean_up(region, swapped), _ref_open(region, 2))


def test_a_mask_that_is_glass_everywhere_has_no_gap():
    assert _background(np.ones((5, 5), bool)).all()


def test_the_module_reads_no_pixel_size():
    text = (SRC / "he_tissue_rule.py").read_text(encoding="utf-8")
    assert "pixel_sizes" not in text and "micrometer" not in text.lower()
    assert rule_module.CONNECTIVITY == 8
