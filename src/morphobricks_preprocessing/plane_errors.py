"""The errors of the plane and window readers, and whose fault an error of reading is.

They live on their own so that the TIFF piece reader (:mod:`.tiff_pieces`), which
:mod:`.planes` uses, can raise them; :mod:`.planes` still exports them.
"""

from __future__ import annotations

import gzip
from pathlib import Path
from typing import ClassVar

from .run_inputs_error import RunInputsError

MASK_DAMAGED = "MASK_DAMAGED"
"""The code of a damaged or incomplete mask file (:class:`.masks.header.MaskDamagedError`)."""


class PlaneReadError(Exception):
    """Raised when a file's planes cannot be read under the given axis mapping."""

    of_the_image: ClassVar[bool] = True
    """False for a read refused for what was asked, or because the file changed."""


class PlaneMemoryError(PlaneReadError):
    """Raised when reading a plane would need more memory than the limit allows."""


class CompressionNotBoundedError(PlaneReadError):
    """Raised, before any pixel is read, for a TIFF codec whose read memory is not measured.

    The bounded readers (windows, every channel of a plane at once, blocks of planes over the
    memory limit) read only the codecs of :data:`.codec_bounds.TIFF_BOUNDED` (issue #356).
    """

    code = "compression_not_bounded"


def not_the_file(error: BaseException) -> bool:
    """Return whether an error, or one it was raised from, is of this computer, not of the file.

    Too little memory, a package or codec that is not installed, and a read the system refused
    (``OSError``: no permission, no file, a disk or network error) are not damage. A damaged gzip
    stream is, though Python raises it as an ``OSError``.
    """
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, MemoryError | ImportError | PlaneMemoryError):
            return True
        if isinstance(cause, OSError) and not isinstance(cause, gzip.BadGzipFile):
            return True
        if type(cause).__name__ == "UnknownCodecError":  # zarr's and numcodecs'
            return True
        cause = cause.__cause__
    return False


def copy_stopped(path: Path, error: BaseException) -> bool:
    """Return whether an OME-Zarr folder is there without a metadata file it needs.

    ``zarr`` says "not found", as for a folder that is gone or on a lost disk: the folder must
    still be there and be listed.
    """
    cause: BaseException | None = error
    while cause is not None and not isinstance(cause, FileNotFoundError):
        cause = cause.__cause__
    try:
        return cause is not None and any(path.iterdir())
    except OSError:
        return False


def image_at_fault(error: BaseException) -> bool:
    """Return whether an error raised while reading an image or its masks is the image's fault.

    For a brick that reads a run image by image (Spec ADR 0007): True, record the image as failed
    and go on with the next; False, let the error stop the run, as the next image would meet it
    too, or the run is not what was recorded.

    Give it only what a read of this package raised (``RunInputs.read_plane``, ``read_mask``,
    ``read_objects``, the window readers, :func:`.planes.read_plane`).

    Parameters
    ----------
    error
        The exception, as caught. The errors it was raised from (``__cause__``) are looked at too,
        because the readers raise every decoding error as a :class:`PlaneReadError`.

    Returns
    -------
    bool
        True for a file that is damaged or incomplete, stored in a way that cannot be read, or
        whose values cannot be used (a label out of range). False for too little memory, a missing
        permission or any other read the system refused, a package that is not installed, a refusal
        of the run or the request (``RUN_FOLDER_STALE``, a window outside the image) and a
        programming error (``TypeError``, ``IndexError``, ...).

    Examples
    --------
    >>> image_at_fault(PlaneReadError("Page 0 of a.tif cannot be decoded"))
    True
    >>> image_at_fault(MemoryError())
    False
    """
    if not_the_file(error) or isinstance(error, RunInputsError):
        return False
    if isinstance(error, PlaneReadError):  # a code there names the file's compression
        return error.of_the_image
    return isinstance(error, ValueError) and getattr(error, "code", None) in (None, MASK_DAMAGED)
