"""#554: an ImageJ unit no reader supports is reported, never read as another unit."""

import numpy as np
import tifffile

from morphobricks_preprocessing import inspect_images


def test_imagej_megametres_are_named_as_unsupported_not_read_as_millimetres(tmp_path):
    """The unit is kept as written and reported, never converted."""
    tifffile.imwrite(
        tmp_path / "a.tif",
        np.zeros((8, 8), np.uint16),
        imagej=True,
        resolution=(2.0, 2.0),
        metadata={"unit": "Mm"},
    )
    report = inspect_images(tmp_path, ["a.tif"])
    sizes = report.files[0].physical_sizes
    assert (sizes.x, sizes.y) == (None, None)
    (found,) = [i for i in report.issues if i.code == "unsupported_pixel_size_unit"]
    assert found.paths == ("a.tif",)
    assert "Mm" in found.message
