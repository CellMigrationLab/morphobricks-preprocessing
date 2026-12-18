"""A mask page that stores no pixels at all is refused: it would read as a mask without objects."""

import numpy as np
import pytest
import tifffile

from described_tree import main_described
from morphobricks_preprocessing import prefill_mapping, preflight
from morphobricks_preprocessing.mask_scan import scan_masks
from morphobricks_preprocessing.masks import read_mask_file
from morphobricks_preprocessing.masks.read import read_mask_planes
from morphobricks_preprocessing.masks.window import open_mask_windows, read_mask_window
from morphobricks_preprocessing.planes import read_plane
from morphobricks_preprocessing.windows import read_window

LABELS = np.arange(1, 1025, dtype=np.uint16).reshape(32, 32)
STORED = {
    "one strip": {},
    "strips": {"rowsperstrip": 8},
    "tiles": {"tile": (16, 16)},
    "deflate strips": {"rowsperstrip": 8, "compression": "zlib"},
    "deflate tiles": {"tile": (16, 16), "compression": "zlib"},
}
SAID = "stores no pixels.*Save the mask again in the program that made it"


def _write(path, *kept, **how):
    """Write a page for each of ``kept``: how many of its strips or tiles are stored (None: all)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header = f"ImageJ=1.53\nimages={len(kept)}\nslices={len(kept)}\n" if len(kept) > 1 else None
    with tifffile.TiffWriter(path) as tif:
        for number in range(len(kept)):
            description = None if number else header
            kind = {"photometric": "minisblack", "metadata": None, "contiguous": False}
            tif.write(LABELS, description=description, **kind, **how)
    with tifffile.TiffFile(path, mode="r+") as tif:
        for page, n in zip(tif.pages, kept, strict=True):
            if n is not None:
                kind = "Tile" if page.is_tiled else "Strip"
                for name in ("Offsets", "ByteCounts"):
                    tag = page.tags[f"{kind}{name}"]
                    values = np.atleast_1d(tag.value).tolist()
                    tag.overwrite([*values[:n], *[0] * (len(values) - n)])
    return path


def _mask(tmp_path, *kept, **how):
    """Return the mask of a one-image experiment, and the folders its readers take."""
    root, folder = tmp_path / "exp", tmp_path / "masks"
    _write(root / "ctrl/a.tif", *[None] * len(kept))
    _write(folder / "Cells/ctrl/a.tif", *kept, **how)
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    assert inventory.ok, inventory.issues
    return inventory, inventory.for_image("ctrl/a.tif")["Cells"], folder, root


@pytest.mark.parametrize("pages", [(0,), (None, 0, None)], ids=["one page", "stack"])
@pytest.mark.parametrize("how", STORED.values(), ids=STORED)
def test_it_is_refused_on_every_route(tmp_path, pages, how):
    inventory, *mask = _mask(tmp_path, *pages, **how)
    z = {"z": 1} if len(pages) > 1 else {}
    bounds = (3, 9, 2, 8)

    def open_window():
        with open_mask_windows(*mask, memory_limit=2**30) as windows:
            windows.read(bounds, **z)

    for read in (
        lambda: read_mask_file(tmp_path / "masks/Cells/ctrl/a.tif", **z),
        lambda: read_mask_planes(*mask, 2**30),
        lambda: scan_masks(inventory, tmp_path / "exp"),
        lambda: read_mask_window(*mask, bounds=bounds, **z),
        open_window,
    ):
        with pytest.raises(Exception, match=SAID) as error:
            read()
        assert "a.tif cannot be read" in str(error.value)
    if z:  # the other planes are read
        np.testing.assert_array_equal(read_mask_file(mask[1] / mask[0].path, z=2), LABELS)
        np.testing.assert_array_equal(read_mask_window(*mask, bounds=bounds, z=0), LABELS[3:9, 2:8])


@pytest.mark.parametrize("how", list(STORED.values())[1:], ids=list(STORED)[1:])
def test_a_page_with_some_of_its_pixels_stored_is_read(tmp_path, how):
    """TIFF allows it: the parts left out are background."""
    _, *mask = _mask(tmp_path, 1, **how)
    pixels = read_mask_file(mask[1] / mask[0].path)
    assert pixels[0, 0] == 1 and pixels[-1, -1] == 0
    np.testing.assert_array_equal(read_mask_window(*mask, bounds=(0, 32, 0, 32)), pixels)


@pytest.mark.parametrize("how", STORED.values(), ids=STORED)
def test_an_image_page_reads_as_zeros_on_every_route(tmp_path, how):
    path, mapping = _write(tmp_path / "a.tif", None, 0, **how), prefill_mapping("ZYX")
    assert not read_plane(path, mapping, z=1).pixels.any()
    assert not read_window(path, mapping, bounds=(0, 9, 0, 9), channels=(0,), z=1).any()


@pytest.mark.parametrize("damage", ["not stored", "strip cut short"])
@pytest.mark.parametrize("limit", ["1GiB", "64MiB"], ids=["whole planes", "band by band"])
def test_the_masks_command_says_what_to_do(tmp_path, capsys, monkeypatch, limit, damage):
    monkeypatch.setattr(f"{__name__}.LABELS", np.ones((2000, 2000), np.uint16))
    how = {"rowsperstrip": 50, "compression": "zlib"}
    root, folder = tmp_path / "exp", tmp_path / "masks"
    _write(root / "ctrl/a.tif", None)
    path = _write(folder / "Cells/ctrl/a.tif", 0 if damage == "not stored" else None, **how)
    if damage == "strip cut short":
        with tifffile.TiffFile(path, mode="r+") as tif:
            tag = tif.pages[0].tags["StripByteCounts"]
            tag.overwrite([tag.value[0] // 2, *tag.value[1:]])
    folders = [str(root), "--masks", str(folder), "--output", str(tmp_path / "out")]
    assert main_described(["masks", *folders, "--memory-limit", limit]) != 0
    said = " ".join("".join(capsys.readouterr()).split())
    assert "Cells/ctrl/a.tif" in said.replace("\\", "/")  # a full path on Windows too
    assert ("one of its pages stores no pixels" in said) == (damage == "not stored")


def test_a_volume_page_without_pixels_is_refused(tmp_path):
    """Its planes are read in parts (:mod:`.masks.parts`)."""
    path, kind = tmp_path / "a.tif", {"photometric": "minisblack", "metadata": {"axes": "ZYX"}}
    tifffile.imwrite(
        path, np.ones((16, 64, 64), np.uint16), tile=(16, 16, 16), volumetric=True, **kind
    )
    with tifffile.TiffFile(path, mode="r+") as tif:
        for name in ("TileOffsets", "TileByteCounts"):
            tif.pages[0].tags[name].overwrite([0] * 16)
    with pytest.raises(ValueError, match=SAID):
        read_mask_file(path, z=3)
