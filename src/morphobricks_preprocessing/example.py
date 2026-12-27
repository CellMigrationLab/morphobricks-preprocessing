"""The example experiment that comes with the package: twelve small public images with masks.

:func:`write_example` writes it to a new folder; ``example_data/README.md`` says where the images
and masks come from, and ``tools/build_example.py`` how they were cut. The images are kept in the
package as TIFFs compressed with lossless JPEG XL and written as ordinary uncompressed TIFFs, which
every microscopy program opens; everything else is copied.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import tifffile

EXAMPLE_IMAGES = "my_experiment"
EXAMPLE_MASKS = "my_masks"
"""The names the user guide gives the images folder and the masks folder."""
EXAMPLE_CHANNELS = ("DNA", "AGP", "Mito")
_DATA = Path(__file__).with_name("example_data")


def write_example(folder: str | Path) -> Path:
    """Write the example experiment to a new or empty folder, with the same bytes every time.

    Parameters
    ----------
    folder
        Where to write it. It then holds ``my_experiment`` (2 conditions, 3 biological repeats,
        2 wells, one image each), ``my_masks`` (``Cells`` and ``Nuclei``), ``README.md`` (the
        source and the licence) and ``fields.csv`` (where each image was cut).

    Returns
    -------
    pathlib.Path
        The folder.

    Raises
    ------
    FileExistsError
        If the folder already holds something, or is a file. Nothing is written.
    """
    folder = Path(folder)
    if folder.exists() and not (folder.is_dir() and not any(folder.iterdir())):
        raise FileExistsError(f"{folder} already exists and is not an empty folder")
    for source in sorted(path for path in _DATA.rglob("*") if path.is_file()):
        relative = source.relative_to(_DATA)
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if relative.parts[0] == EXAMPLE_IMAGES:
            _write_image(source, target)
        else:
            shutil.copyfile(source, target)
    return folder


def _write_image(source: Path, target: Path) -> None:
    """Write one image uncompressed, with the pixels and the OME header it is stored with."""
    with tifffile.TiffFile(source) as stored:
        tifffile.imwrite(
            target,
            stored.asarray(),
            photometric="minisblack",
            description=stored.pages[0].description.encode(),
            metadata=None,
        )
