"""Piece removal and the opening across tile borders are exact (Spec ADR 0005 TC2, TC3).

TC2: gaps of exactly 799, 800 and 801 px in tissue, and islands of 199, 200 and 201 px on glass,
(a) inside one tile, (b) across a vertical, (c) a horizontal border, (d) a tile corner,
(e) touching each plane edge, and (f) thin 8-connected lines longer than the halo. The tiled
mask equals the whole-plane mask; the 799 px gaps are kept as tissue and the 199 px islands left
out, the others not, wherever they lie.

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
    WHITE,
    background_piece,
    both_routes,
    diagonal,
    edge_piece,
    grain,
    pink,
    place,
)
from morphobricks_preprocessing.he_tissue_route import TileGeometry  # noqa: E402
from morphobricks_preprocessing.he_tissue_rule import disk  # noqa: E402

TILE = 256
SHAPE = (2400, 2500)  # larger than TILE + 2 * 1002 each way: the background halo is clipped
OFFSETS = {
    "inside": (100, 100), "vertical": (100, -16), "horizontal": (-16, 100), "corner": (-16, -16),
}  # fmt: skip
EDGES = ("top", "bottom", "left", "right")


def tiles():
    """Tiles to put a piece in, none on the long diagonal of (f), ``y = x - 260``."""
    return iter([(i, j) for i in range(1, 9) for j in range(1, 9) if j != i + 1])


def gaps_plane():
    """Return tissue with gaps of glass: name -> (mask, answer: kept as tissue)."""
    rgb, free, pieces = pink(SHAPE), tiles(), {}
    grain(rgb, np.ones(SHAPE, bool))
    for size in (799, 800, 801):
        for kind, (dy, dx) in OFFSETS.items():
            i, j = next(free)
            part = background_piece(SHAPE, i * TILE + dy, j * TILE + dx, size)
            pieces[f"gap {size} {kind}"] = (place(rgb, part, WHITE), size < 800)
        for edge in EDGES:
            part = edge_piece(SHAPE, size, edge, 300 + 700 * (size - 799))
            pieces[f"gap {size} {edge} edge"] = (place(rgb, part, WHITE), size < 800)
    core = np.zeros(SHAPE, bool)
    core[2342:2344, 200:1900] = True
    strip = ndimage.binary_dilation(core, disk(2))  # a union of disks: the opening keeps it
    pieces["long strip"] = (place(rgb, strip, WHITE), False)
    return rgb, pieces


def islands_plane():
    """Return glass with islands of tissue: name -> (mask, answer: kept as tissue)."""
    rgb, free, pieces = np.full((*SHAPE, 3), 240, np.uint8), tiles(), {}
    height, width = SHAPE

    def island(name, size, top, left):  # 199 is 200 without a corner; 201 is 3 x 67
        rows, cols = (3, 67) if size == 201 else (10, 20)
        top, left = min(max(top, 0), height - rows), min(max(left, 0), width - cols)
        part = np.zeros(SHAPE, bool)
        part[top : top + rows, left : left + cols] = True
        part[top, left] = size != 199
        assert part.sum() == size
        pieces[f"island {size} {name}"] = (place(rgb, part, NUCLEUS), size >= 200)

    for size in (199, 200, 201):
        for kind, (dy, dx) in OFFSETS.items():
            i, j = next(free)
            y, x = (100 if dy > 0 else -1), (100 if dx > 0 else -9)
            island(kind, size, i * TILE + y, j * TILE + x)
        along = 300 + 700 * (size - 199)
        for edge in EDGES:
            island(f"{edge} edge", size, {"top": 0, "bottom": height}.get(edge, along),
                   {"left": 0, "right": width}.get(edge, along))  # fmt: skip
    pieces["long diagonal"] = (place(rgb, diagonal(SHAPE, 40, 300, 1800), NUCLEUS), True)
    return rgb, pieces


@pytest.mark.parametrize("made", [gaps_plane, islands_plane])
def test_tc2_pieces_on_tile_borders_are_removed_or_kept_as_on_the_whole_plane(tmp_path, made):
    rgb, pieces = made()
    found = both_routes(tmp_path, rgb, "he_tissue_v3", TileGeometry(TILE, 300), workers=4)
    whole = tifffile.imread(io.BytesIO(found["whole_plane"][0])).astype(bool)
    tiled = tifffile.imread(io.BytesIO(found["tiled"][0])).astype(bool)
    assert np.array_equal(whole, tiled)
    assert found["whole_plane"][1] == found["tiled"][1]
    for name, (part, kept) in pieces.items():
        assert whole[part].all() if kept else not whole[part].any(), name


def bridges_plane():
    """Return the TC3 plane: lumens split by thin bridges on borders, parts on every edge."""
    rgb = pink((2300, 2400))
    grain(rgb, np.ones((2300, 2400), bool))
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


def test_tc3_bridges_and_plane_edges_are_as_on_the_whole_plane(tmp_path):
    rgb = bridges_plane()
    found = both_routes(tmp_path, rgb, "he_tissue_v3", TileGeometry(200, 333), workers=4)
    assert found["whole_plane"][0] == found["tiled"][0]
    assert found["whole_plane"][1] == found["tiled"][1]
    whole = tifffile.imread(io.BytesIO(found["whole_plane"][0]))
    # the plane's corners are background (the opening clips its disk at the plane edge)
    assert not whole[:40, :40].any() and not whole[-1, 0] and not whole[-1, -1]
