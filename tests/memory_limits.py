"""Memory limits for tests that read a large plane in blocks beside a small plane read whole."""

from morphobricks_preprocessing.image_qc import qc_memory
from morphobricks_preprocessing.image_qc_seams import seam_memory

__all__ = ["block_limit", "qc_memory"]


def block_limit(
    small_estimate: int, small_shape: tuple[int, int], cols: int, itemsize: int = 2
) -> int:
    """Return the limit that fits the small plane whole and one row of ``cols`` pixels in blocks.

    The small plane's whole estimate, with the QC working memory of its (Y, X) shape swapped
    for that of the one-row block (the histogram and pixel terms of both are those of the same
    number of pixels) and the rows and columns the QC keeps around a block of a plane ``cols``
    pixels wide, so the large plane is read in blocks of one row and not refused.
    """
    block = qc_memory(1, cols, False) + seam_memory(1, cols, cols, itemsize)
    return small_estimate - qc_memory(*small_shape, False) + block
