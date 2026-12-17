"""The blocks of a plane too large to hold whole, as :mod:`.planes` reads them."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Block:
    """A rectangle of a plane.

    Attributes
    ----------
    y, x
        Plane row and column of the block's first pixel.
    pixels
        The block as a (Y, X) array in native byte order.
    """

    y: int
    x: int
    pixels: np.ndarray


@dataclass(frozen=True)
class BlockReader:
    """Reads a plane that is too large to hold whole, block by block.

    Attributes
    ----------
    shape
        (Y, X) shape of the whole plane.
    dtype
        Pixel type, in native byte order.
    read
        Called to read the blocks; each call reads them again from the file.
    transposed
        True when the stored rows are the plane's columns: the blocks then come as bands of
        columns from the left, each band from the top (else bands of rows from the top, each
        from the left), as the image QC sums need to know (:class:`.image_qc.PlaneQc`).
    """

    shape: tuple[int, int]
    dtype: np.dtype
    read: Callable[[], Iterator[Block]] = field(repr=False, compare=False)
    transposed: bool = False
