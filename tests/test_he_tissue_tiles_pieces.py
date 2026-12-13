"""Piece removal, opening and dilation across tile borders are exact (Spec ADR 0005 TC2, TC3).

TC2: background pieces of exactly 999, 1000 and 1001 px, and nuclei and red-cell bars of 14, 15
and 16 px, (a) inside one tile, (b) across a vertical, (c) a horizontal border, (d) a tile corner,
(e) touching each plane edge, and (f) thin 8-connected lines longer than the halo. The tiled
mask equals the whole-plane mask, and the 999 and 14 px pieces are removed (their pixels kept),
the others kept (their pixels excluded), wherever they lie.

TC3: lumens split by tissue bridges one and two pixels wide across tile borders, and components
touching each plane edge and each corner: equal to the whole-plane route (the clipped-border
rule at the plane edge, nothing from a tile's edge).
"""

from __future__ import annotations

import io

import numpy as np
import pytest
import tifffile
from scipy import ndimage

pytest.importorskip("skimage")

from he_tissue_tiles_tree import (  # noqa: E402
    NUCLEUS,
    RED_CELL,
    WHITE,
    background_piece,
    bar,
    both_routes,
    column,
    diagonal,
    edge_piece,
    pink,
    place,
)
from morphobricks_preprocessing.he_tissue_route import TileGeometry  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import disk  # noqa: E402

TILE = 256
SHAPE = (2400, 2500)  # larger than TILE + 2 * 1003 each way: the background halo is clipped


def pieces_plane():
    """Return the TC2 plane and its pieces: name -> (mask, removed by the rule)."""
    rgb = pink(SHAPE)
    height, width = SHAPE
    pieces = {}
    # no piece near the long diagonal of (f), y = x - 260: tiles with j = i + 1 are left free
    tiles = iter([(i, j) for i in range(1, 9) for j in range(1, 9) if j != i + 1])
    offsets = {"inside": (100, 100), "vertical": (100, -16), "horizontal": (-16, 100)}
    offsets["corner"] = (-16, -16)
    for kind, (dy, dx) in offsets.items():
        for size in (999, 1000, 1001):
            i, j = next(tiles)
            part = background_piece(SHAPE, i * TILE + dy, j * TILE + dx, size)
            pieces[f"background {size} {kind}"] = (place(rgb, part, WHITE), size < 1000)
        for name, colour in (("nuclei", NUCLEUS), ("red_cells", RED_CELL)):
            for length in (14, 15, 16):
                i, j = next(tiles)
                y, x = i * TILE + dy // 2, j * TILE + dx // 2
                shape_of = {"vertical": bar, "horizontal": column, "inside": bar}.get(kind)
                part = (diagonal if shape_of is None else shape_of)(SHAPE, y, x, length)
                pieces[f"{name} {length} {kind}"] = (place(rgb, part, colour), length < 15)
    for index, size in enumerate((999, 1000, 1001)):  # (e) each plane edge
        left = 300 + 700 * index
        for edge in ("top", "bottom", "left", "right"):
            part = edge_piece(SHAPE, size, edge, left)
            pieces[f"background {size} {edge} edge"] = (place(rgb, part, WHITE), size < 1000)
        for length in (14, 15):
            part = bar(SHAPE, 0, left + 100 + 30 * (length - 14), length)
            pieces[f"nuclei {length} top edge {size}"] = (place(rgb, part, NUCLEUS), length < 15)
    # (f) lines longer than the halo: an 8-connected diagonal of nuclei, a background strip
    pieces["nuclei long diagonal"] = (place(rgb, diagonal(SHAPE, 40, 300, 1800), NUCLEUS), False)
    core = np.zeros(SHAPE, bool)
    core[2342:2344, 200:1900] = True
    strip = ndimage.binary_dilation(core, disk(2))  # a union of disks: the opening keeps it
    pieces["background long strip"] = (place(rgb, strip, WHITE), False)
    return rgb, pieces


@pytest.mark.parametrize("rule", ["he_tissue_v1", "he_tissue_v2"])
def test_tc2_pieces_on_tile_borders_are_removed_or_kept_as_on_the_whole_plane(tmp_path, rule):
    rgb, pieces = pieces_plane()
    found = both_routes(tmp_path, rgb, rule, TileGeometry(TILE, 300), workers=4)
    whole = tifffile.imread(io.BytesIO(found["whole_plane"][0])).astype(bool)
    tiled = tifffile.imread(io.BytesIO(found["tiled"][0])).astype(bool)
    assert np.array_equal(whole, tiled)
    assert found["whole_plane"][1] == found["tiled"][1]
    for name, (part, removed) in pieces.items():
        assert whole[part].all() if removed else not whole[part].any(), name


def bridges_plane():
    """Return the TC3 plane: lumens split by thin bridges on borders, parts on every edge."""
    rgb = pink((2300, 2400))
    height, width = 2300, 2400
    tile = 200
    for index, bridge in enumerate((1, 2, 1, 2)):
        cy, cx = tile * (3 + 2 * index), tile * (2 + 2 * index)  # a tile corner
        lumen = np.zeros((height, width), bool)
        lumen[cy - 40 : cy + 40, cx - 40 : cx + 40] = True
        lumen[cy - 40 : cy + 40, cx : cx + bridge] = False  # a bridge on the vertical border
        lumen[cy : cy + bridge, cx - 40 : cx + 40] = False  # and on the horizontal one
        place(rgb, lumen, WHITE)
    for top, left in ((0, 0), (0, width - 45), (height - 45, 0), (height - 45, width - 45)):
        corner = np.zeros((height, width), bool)
        corner[top : top + 45, left : left + 45] = True  # 2025 px of background in each corner
        place(rgb, corner, WHITE)
    edges = np.zeros((height, width), bool)
    edges[0:3, 400:1500] = True  # thin along the top: opened away from the plane edge only
    edges[height - 6 :, 600:1700] = True
    edges[700:1900, 0:4] = True
    edges[500:1600, width - 5 :] = True
    place(rgb, edges, WHITE)
    nuclei = np.zeros((height, width), bool)
    for y, x in ((0, 1000), (height - 1, 1300), (1000, 0), (1200, width - 1), (0, width - 1)):
        nuclei[max(0, y - 2) : y + 3, max(0, x - 2) : x + 3] = True
    place(rgb, nuclei, NUCLEUS)
    return rgb


@pytest.mark.parametrize("rule", ["he_tissue_v1", "he_tissue_v2"])
def test_tc3_bridges_and_plane_edges_are_as_on_the_whole_plane(tmp_path, rule):
    rgb = bridges_plane()
    found = both_routes(tmp_path, rgb, rule, TileGeometry(200, 333), workers=4)
    assert found["whole_plane"][0] == found["tiled"][0]
    assert found["whole_plane"][1] == found["tiled"][1]
    whole = tifffile.imread(io.BytesIO(found["whole_plane"][0]))
    # the plane's corners are background (the opening clips its disk at the plane edge)
    assert not whole[:40, :40].any() and not whole[-1, 0] and not whole[-1, -1]
