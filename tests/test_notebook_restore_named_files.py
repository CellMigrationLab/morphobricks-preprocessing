"""The notebook reads again a header that other files can change, and says so (#733)."""

import numpy as np
import tifffile

from test_notebook_restore import IMAGES, _text, checked, exp, press, stepper  # noqa: F401


def test_a_header_that_other_files_can_change_is_read_again_and_the_message_says_so(exp):  # noqa: F811
    """An OME-TIFF file that was renamed still names its old self, or another file."""
    root, out = exp
    pixels = '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint8" SizeX="16" SizeY="16"'
    pixels += ' SizeZ="1" SizeC="1" SizeT="2"><TiffData IFD="0" PlaneCount="2">'
    named = '<UUID FileName="old.ome.tif">urn:uuid:1</UUID></TiffData></Pixels>'
    text = f'<OME UUID="urn:uuid:1"><Image ID="Image:0">{pixels}{named}</Image></OME>'
    kind = {"metadata": None, "photometric": "minisblack"}
    tifffile.imwrite(root / IMAGES[1], np.ones((2, 16, 16), np.uint8), description=text, **kind)
    checked(root, out)
    nb = stepper()
    nb.output.value = str(out)
    press(nb)
    assert nb.preflight.headers_reused == (IMAGES[0],)
    assert (
        "Read again: 1 image header (new or changed since the recorded check, or read together "
        f"with other files): {IMAGES[1]}"
    ) in _text(nb.restore_status.value)
