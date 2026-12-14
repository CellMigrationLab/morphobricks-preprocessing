"""Inspection thumbnails (Spec ADR 0015 I1b, I1c, IC2, IC3): geometry, area average, colour,
overlays, deterministic PNG bytes and window assembly without a whole-plane read."""

import hashlib
import struct
import zlib

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import inspection_reduce, prefill_mapping, window_reader
from morphobricks_preprocessing.inspection_render import (
    FLAT_GREY,
    MAX_SIDE,
    OUTLINE_COVERAGE,
    OVERLAY_OPACITY,
    OVERLAY_PALETTE,
    UNDEFINED_COLOUR,
    ZLIB_LEVEL,
    RenderError,
    colour_map,
    display_limits,
    read_reduced,
    reduce_array,
    reduce_windows,
    render_channel,
    render_overlay,
    thumbnail_grid,
    thumbnail_windows,
)
from morphobricks_preprocessing.run_inputs import RunInputs
from tiff_tree import write_data

MIB = 1 << 20


def chunks(png):
    """Return the PNG's chunks as (type, data) pairs, checking each CRC."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos, found = 8, []
    while pos < len(png):
        (size,) = struct.unpack(">I", png[pos : pos + 4])
        kind, data = png[pos + 4 : pos + 8], png[pos + 8 : pos + 8 + size]
        (crc,) = struct.unpack(">I", png[pos + 8 + size : pos + 12 + size])
        assert crc == zlib.crc32(kind + data)
        found.append((kind, data))
        pos += 12 + size
    return found


def decode(png):
    """Decode an 8-bit grey or RGB PNG with unfiltered rows (the encoder's own)."""
    found = dict(chunks(png))
    width, height, depth, colour = struct.unpack(">IIBB", found[b"IHDR"][:10])
    assert depth == 8
    channels = 1 if colour == 0 else 3
    raw = np.frombuffer(zlib.decompress(found[b"IDAT"]), np.uint8)
    rows = raw.reshape(height, 1 + width * channels)
    assert not rows[:, 0].any()  # filter type 0 on every row
    shape = (height, width) if channels == 1 else (height, width, 3)
    return rows[:, 1:].reshape(shape)


def one(reduced):
    (channel,) = reduced
    return channel


# Geometry ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("shape", "factor", "size"),
    [
        ((1, 1), 1, (1, 1)),
        ((1024, 700), 1, (1024, 700)),
        ((1025, 10), 2, (513, 5)),
        ((4096, 3000), 4, (1024, 750)),
        ((4097, 3), 5, (820, 1)),
        ((5, 100_000), 98, (1, 1021)),
    ],
)
def test_the_size_rule_is_a_whole_factor_and_a_rounded_up_size(shape, factor, size):
    grid = thumbnail_grid(shape)
    assert (grid.factor, grid.shape, grid.source_shape) == (factor, size, shape)


def test_the_longest_side_is_never_over_the_limit():
    for side in [*range(1000, 1100), 2047, 2048, 2049, 3073, 99_999, 123_457]:
        grid = thumbnail_grid((side, 7))
        assert max(grid.shape) <= MAX_SIDE == 1024, side
        assert -(-side // grid.factor) == grid.shape[0]
        # the factor is the smallest whole one that fits
        assert grid.factor == 1 or -(-side // (grid.factor - 1)) > MAX_SIDE


@pytest.mark.parametrize("bad", [(0, 3), (3,), (2.0, 3), (True, 3), "ab", None])
def test_a_bad_plane_shape_is_refused(bad):
    with pytest.raises(RenderError, match="plane shape"):
        thumbnail_grid(bad)


def test_windows_tile_the_plane_on_whole_blocks():
    windows = thumbnail_windows((2100, 1300), side=500)  # factor 3: steps of 498
    assert windows[:3] == ((0, 498, 0, 498), (0, 498, 498, 996), (0, 498, 996, 1300))
    assert windows[-1] == (1992, 2100, 996, 1300)
    area = sum((y1 - y0) * (x1 - x0) for y0, y1, x0, x1 in windows)
    assert area == 2100 * 1300
    assert thumbnail_windows((2100, 1300), side=1)[0] == (0, 3, 0, 3)  # at least one block
    with pytest.raises(RenderError, match="window side"):
        thumbnail_windows((10, 10), side=0)


# Area average --------------------------------------------------------------------------------


def test_area_average_on_a_known_array(monkeypatch):
    monkeypatch.setattr(inspection_reduce, "MAX_SIDE", 2)
    pixels = np.arange(25, dtype=np.uint16).reshape(5, 5)  # factor 3: blocks 3 and 2 wide
    got = one(reduce_array(pixels))
    expected = [
        [pixels[:3, :3].mean(), pixels[:3, 3:].mean()],
        [pixels[3:, :3].mean(), pixels[3:, 3:].mean()],
    ]
    assert got.grid.factor == 3 and got.dtype == "uint16"
    assert got.values.tolist() == expected == [[6.0, 8.5], [18.5, 21.0]]
    assert not got.values.flags.writeable


def test_area_average_of_a_large_integer_plane_is_exact():
    pixels = np.random.default_rng(1).integers(0, 65536, (2050, 1100), dtype=np.uint16)
    got = one(reduce_array(pixels))
    assert got.grid.factor == 3 and got.values.shape == (684, 367)
    sums = np.add.reduceat(
        np.add.reduceat(pixels.astype(np.int64), np.arange(0, 2050, 3), 0), np.arange(0, 1100, 3), 1
    )
    counts = np.outer(
        np.minimum(3, 2050 - 3 * np.arange(684)), np.minimum(3, 1100 - 3 * np.arange(367))
    )
    assert np.array_equal(got.values, sums / counts)


def test_channels_are_reduced_one_by_one():
    pixels = np.stack([np.zeros((4, 4)), np.ones((4, 4))]).astype(np.float32)
    zero, ones = reduce_array(pixels, axes="CYX")
    assert zero.values.max() == 0 and ones.values.min() == 1
    last = reduce_array(np.moveaxis(pixels, 0, -1), axes="YXC")
    assert [r.values.tobytes() for r in last] == [zero.values.tobytes(), ones.values.tobytes()]


@pytest.mark.parametrize("axes", [None, "ZYX", "XYC", "YX"])
def test_a_3d_array_declares_its_axes_never_guessed(axes):
    # (900, 1200, 3) is never taken as 900 channels: the axes are the brick's statement.
    with pytest.raises(RenderError, match="3-D: declare its axes"):
        reduce_array(np.zeros((900, 1200, 3)), axes=axes)
    with pytest.raises(RenderError, match="3-D: declare its axes"):
        reduce_windows((4, 4), [((0, 4, 0, 4), np.zeros((4, 4, 3)))], axes=axes)


def test_a_2d_array_takes_no_channel_axes():
    with pytest.raises(RenderError, match="2-D: its axes are YX"):
        reduce_array(np.zeros((4, 4)), axes="CYX")
    assert reduce_array(np.zeros((4, 4)), axes="YX")[0].values.shape == (4, 4)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_non_finite_values_are_refused_never_drawn(value):
    pixels = np.ones((4, 4), np.float32)
    pixels[1, 2] = value
    with pytest.raises(RenderError, match="1 non-finite values"):
        reduce_array(pixels)


@pytest.mark.parametrize("bad", [np.ones((4, 4), complex), np.ones((2, 2, 2, 2)), np.ones((0, 3))])
def test_arrays_a_thumbnail_cannot_show_are_refused(bad):
    with pytest.raises(RenderError):
        reduce_array(bad)


# Window assembly -----------------------------------------------------------------------------


def test_windows_in_any_order_and_size_give_the_bytes_of_the_whole_array():
    rng = np.random.default_rng(7)
    pixels = (rng.standard_normal((2, 2100, 1300)) * 1e3).astype(np.float32)
    whole = reduce_array(pixels, axes="CYX")
    for side in (3, 500, 1024, 5000):
        windows = list(thumbnail_windows((2100, 1300), side=side))
        rng.shuffle(windows)
        pairs = [(b, pixels[:, b[0] : b[1], b[2] : b[3]]) for b in windows]
        parts = reduce_windows((2100, 1300), pairs, axes="CYX")
        for got, expected in zip(parts, whole, strict=True):
            assert got.values.tobytes() == expected.values.tobytes(), side
            assert (
                render_channel(got, "display_only").png
                == render_channel(expected, "display_only").png
            )


@pytest.mark.parametrize(
    ("windows", "match"),
    [
        ([(1, 2100, 0, 1300)], "splits a block"),
        ([(0, 2100, 0, 1000)], "splits a block"),
        ([(0, 2100, 0, 1300), (0, 3, 0, 3)], "overlaps"),
        ([(0, 1050, 0, 1300)], "blocks unread"),
        ([], "blocks unread"),
        ([(0, 2101, 0, 1300)], "not inside the plane"),
        ([(0.0, 3, 0, 3)], "whole numbers"),
    ],
)
def test_windows_that_split_overlap_or_miss_blocks_are_refused(windows, match):
    pixels = np.zeros((2100, 1300), np.uint8)
    pairs = [(b, pixels[int(b[0]) : b[1], b[2] : b[3]]) for b in windows]
    with pytest.raises(RenderError, match=match):
        reduce_windows((2100, 1300), pairs)


def test_windows_of_another_shape_dtype_or_channel_count_are_refused():
    with pytest.raises(RenderError, match="holds"):
        reduce_windows((3, 3), [((0, 3, 0, 3), np.zeros((3, 2)))])
    pairs = [((0, 1, 0, 3), np.zeros((1, 3), np.uint8)), ((1, 3, 0, 3), np.zeros((2, 3)))]
    with pytest.raises(RenderError, match="differs from the first"):
        reduce_windows((3, 3), pairs)


def test_a_windowed_source_is_never_read_whole():
    # IC3, with a plain reader: every read is a window of at most side x side pixels.
    pixels = np.random.default_rng(3).integers(0, 255, (3000, 2500), dtype=np.uint8)
    reads = []

    def read(bounds):
        reads.append(bounds)
        y0, y1, x0, x1 = bounds
        return pixels[y0:y1, x0:x1]

    got = one(read_reduced(read, (3000, 2500), side=1024))
    assert len(reads) == len(set(reads)) > 1
    assert all((y1 - y0) <= 1024 and (x1 - x0) <= 1024 for y0, y1, x0, x1 in reads)
    assert (0, 3000, 0, 2500) not in reads
    assert got.values.tobytes() == one(reduce_array(pixels)).values.tobytes()


def test_a_run_image_is_reduced_through_its_window_reader_never_read_whole(tmp_path, monkeypatch):
    # IC3 through RunInputs: the spy sees windows only; read_plane is never called.
    data = np.random.default_rng(4).integers(0, 4000, (2, 1100, 1300), dtype=np.uint16)
    write_data(tmp_path / "exp/ctrl/a.tif", data, "CYX", tile=(256, 256), compression="zlib")
    result = run_described(tmp_path / "exp", prefill_mapping("CYX"))
    assert result.written, result.issues
    inputs = RunInputs.open(result.output_folder)
    (fov,) = inputs.fovs()
    seen = []
    original = window_reader._read_source

    def spy(source, mapping, path, bounds, *rest):
        seen.append(tuple(bounds))
        return original(source, mapping, path, bounds, *rest)

    def refuse(*args, **kwargs):
        raise AssertionError("a thumbnail read a whole plane")

    monkeypatch.setattr(window_reader, "_read_source", spy)
    monkeypatch.setattr(RunInputs, "read_plane", refuse)
    shape = inputs.plane_shape(fov)
    with inputs.window_reader(fov, cache_bytes=MIB) as reader:
        reduced = read_reduced(
            lambda b: reader.read_window(t=0, z=0, bounds=b, channels=fov.channel_ids),
            shape,
            axes="CYX",
            side=512,
        )
    assert shape == (1100, 1300) and len(seen) == 9
    assert (0, 1100, 0, 1300) not in seen
    for got, expected in zip(reduced, reduce_array(data, axes="CYX"), strict=True):
        assert got.values.tobytes() == expected.values.tobytes()


# Colour mapping ------------------------------------------------------------------------------


def test_measured_limits_map_linearly_and_clip():
    reduced = one(reduce_array(np.array([[-5.0, 0.0, 2.5, 5.0, 10.0, 20.0]])))
    pixels, limits = colour_map(reduced, "measured", (0, 10))
    assert limits == (0.0, 10.0)
    assert pixels.tolist() == [[0, 0, 64, 128, 255, 255]]  # 63.75 and 127.5 round half to even


@pytest.mark.parametrize("limits", [None, (1, 1), (2, 1), (0, np.inf), (np.nan, 1), (0,), "ab"])
def test_measured_limits_must_be_given_finite_and_increasing(limits):
    reduced = one(reduce_array(np.zeros((2, 2))))
    with pytest.raises(RenderError, match="measured limits"):
        colour_map(reduced, "measured", limits)


def test_display_limits_are_values_of_the_thumbnail_at_the_outer_ranks():
    values = np.random.default_rng(5).permutation(1000).astype(np.float64)
    # n = 1000: ranks floor(999 * 0.005) = 4 and ceil(999 * 0.995) = 995
    assert display_limits(values) == (4.0, 995.0)
    mostly = np.zeros(1000)
    mostly[0] = 3.0
    assert display_limits(mostly) == (0.0, 3.0)  # equal ranks: minimum and maximum


def test_display_only_limits_are_computed_and_a_flat_image_is_grey():
    reduced = one(reduce_array(np.full((3, 4), 7, np.uint8)))
    pixels, limits = colour_map(reduced, "display_only")
    assert limits == (7.0, 7.0) and (pixels == FLAT_GREY).all()
    with pytest.raises(RenderError, match="computed"):
        colour_map(reduced, "display_only", (0, 1))
    with pytest.raises(RenderError, match="colour_scale"):
        colour_map(reduced, "auto")


# PNG bytes -----------------------------------------------------------------------------------


def sample(height=40, width=56):
    y, x = np.mgrid[0:height, 0:width]
    return ((y * 37 + x * 11) % 251).astype(np.uint16) * 200


def test_the_png_has_no_metadata_chunks_and_decodes_to_the_pixels():
    thumb = render_channel(one(reduce_array(sample())), "measured", (0, 50_000))
    assert [kind for kind, _ in chunks(thumb.png)] == [b"IHDR", b"IDAT", b"IEND"]
    expected, _ = colour_map(one(reduce_array(sample())), "measured", (0, 50_000))
    assert np.array_equal(decode(thumb.png), expected)
    assert thumb.record() == {
        "colour_scale": "measured",
        "limits": [0.0, 50000.0],
        "size": [40, 56],
        "source_size": [40, 56],
        "factor": 1,
        "regions": 0,
        "undefined": 0,
        "classes": None,
    }


def test_two_renders_are_byte_identical_and_match_the_golden_digest():
    # 1100 x 60 pixels: factor 2, so the golden bytes cover the area average too
    first = render_channel(one(reduce_array(sample(1100, 60))), "display_only")
    second = render_channel(one(reduce_array(sample(1100, 60).copy())), "display_only")
    assert first.png == second.png and first.grid.shape == (550, 30)
    region = one(reduce_array(sample(1100, 60) > 25_000))
    overlay = render_overlay(one(reduce_array(sample(1100, 60))), [region], "display_only")
    again = render_overlay(one(reduce_array(sample(1100, 60))), [region], "display_only")
    assert overlay.png == again.png
    # Golden pixels: a change of any rendering constant or rule changes them, on any zlib.
    assert hashlib.sha256(decode(first.png).tobytes()).hexdigest() == GOLDEN_CHANNEL_PIXELS
    assert hashlib.sha256(decode(overlay.png).tobytes()).hexdigest() == GOLDEN_OVERLAY_PIXELS


def test_the_golden_png_bytes_with_the_reference_zlib():
    # The bytes also depend on the deflate implementation: zlib-ng writes other, equally valid
    # bytes for the same pixels (contract §23), so the byte digest is checked on zlib only.
    versions = f"{zlib.ZLIB_VERSION} {zlib.ZLIB_RUNTIME_VERSION}".lower()
    if "ng" in versions:
        pytest.skip(f"zlib-ng ({versions}): the PNG bytes are pinned for the reference zlib")
    first = render_channel(one(reduce_array(sample(1100, 60))), "display_only")
    region = one(reduce_array(sample(1100, 60) > 25_000))
    overlay = render_overlay(one(reduce_array(sample(1100, 60))), [region], "display_only")
    assert hashlib.sha256(first.png).hexdigest() == GOLDEN_CHANNEL
    assert hashlib.sha256(overlay.png).hexdigest() == GOLDEN_OVERLAY


GOLDEN_CHANNEL_PIXELS = "ef44bcf71a859d66718a1cbcd822d195aa2ddc29dc7698d3724fcbade57e9947"
GOLDEN_OVERLAY_PIXELS = "acad0a403f9dea3e6143562f522f75f86e41c2efcab903bab06e22f4cad9b1c6"
GOLDEN_CHANNEL = "4af749b5d062193d4492fc247b66f64f1d09531c8529e9513d622f011aa54b26"
GOLDEN_OVERLAY = "8ba489133edf27bc609d7a2d38d78feecdd00de4ce48b8a34eea3221543fd99d"


# Overlays ------------------------------------------------------------------------------------


def test_regions_are_blended_by_coverage_outlined_and_drawn_in_order(monkeypatch):
    monkeypatch.setattr(inspection_reduce, "MAX_SIDE", 4)
    grey = np.full((8, 8), 100.0)
    first = np.zeros((8, 8), bool)
    first[:, :4] = True  # columns 0-1 of the thumbnail, whole
    second = np.zeros((8, 8), bool)
    second[0, ::2] = True  # one pixel in four of each block of the top row
    reduced = one(reduce_array(grey))
    regions = [one(reduce_array(first)), one(reduce_array(second))]
    thumb = render_overlay(reduced, regions, "measured", (0, 200))
    shown = decode(thumb.png)
    assert thumb.regions == 2 and thumb.record()["regions"] == 2
    base = 128.0  # rint(100 / 200 * 255) = 127.5 -> 128
    red = np.array(OVERLAY_PALETTE[0], float)
    blue = np.array(OVERLAY_PALETTE[1], float)
    # column 1 is inside the first region and next to its outline: the first colour is the edge
    assert shown[2, 1].tolist() == list(OVERLAY_PALETTE[0])
    inner = np.rint(base * (1 - OVERLAY_OPACITY) + red * OVERLAY_OPACITY)
    assert shown[2, 0].tolist() == inner.tolist()
    # the top row: the second region covers a quarter (no outline: under half), drawn on top
    weight = OVERLAY_OPACITY * 0.25
    top = np.rint(base * (1 - weight) + blue * weight)
    assert shown[0, 3].tolist() == top.tolist()
    # drawn in order: the second region over the first's outline
    assert shown[0, 1].tolist() == np.rint(red * (1 - weight) + blue * weight).tolist()
    assert shown[2, 3].tolist() == [128, 128, 128]


def test_overlays_refuse_labels_other_grids_and_too_many_regions():
    reduced = one(reduce_array(np.zeros((4, 4))))
    labels = one(reduce_array(np.ones((4, 4), np.int32)))
    with pytest.raises(RenderError, match="not a boolean mask"):
        render_overlay(reduced, [labels], "display_only")
    other = one(reduce_array(np.ones((4, 5), bool)))
    with pytest.raises(RenderError, match="another grid"):
        render_overlay(reduced, [other], "display_only")
    region = one(reduce_array(np.ones((4, 4), bool)))
    with pytest.raises(RenderError, match="at most 7"):
        render_overlay(reduced, [region] * (len(OVERLAY_PALETTE) + 1), "display_only")


def test_the_palette_and_overlay_constants_are_the_contracts():
    # contract §23: every brick draws a region in these colours, at this opacity and outline rule
    assert OVERLAY_PALETTE == (
        (230, 159, 0),
        (86, 180, 233),
        (0, 158, 115),
        (240, 228, 66),
        (0, 114, 178),
        (213, 94, 0),
        (204, 121, 167),
    )
    assert (OVERLAY_OPACITY, OUTLINE_COVERAGE, UNDEFINED_COLOUR) == (0.4, 0.5, (255, 0, 255))
    assert (FLAT_GREY, MAX_SIDE, ZLIB_LEVEL) == (128, 1024, 6)
