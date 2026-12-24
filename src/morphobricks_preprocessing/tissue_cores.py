"""Numbered tissue cores: ``RunInputs.tissue_to_cores`` (Spec ADR 0005 BM12, proposed amendment).

An optional step for a slide with several separate pieces of tissue, such as a tissue microarray.
From a checked ``binary`` mask it writes a **new** ``int32`` mask in which each piece of at least
``smallest_core_mm2`` has its own number (:mod:`.core_pieces`); smaller pieces are 0. The source is
only read. The input rules, the output's place, the collisions, the record and the publication are
the other conversions' (:mod:`.mask_conversion`); the record's line has four keys more
(:data:`.lineage_schema.CORES_LINE_KEYS`).

The mask is read twice through bands of rows within ``memory_limit``
(:func:`.mask_scan_windows.plan_bands`) and written band by band, so a whole slide is never held
at once. The bands never change a number or a byte of the file.

It does not know what a core is: dirt above the limit gets a number, and cores that touch share
one. The user checks the number of cores, which the result and the report show.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .core_pieces import CorePieces, Cores
from .fingerprint import current_fingerprint
from .he_tissue_file import write_mask
from .lineage_schema import CORES_LINE_KEYS
from .mask_binding import MaskChangedError
from .mask_conversion import ConversionInputs, MaskConversionResult, _Source
from .mask_conversion_ids import TISSUE_TO_CORES
from .mask_lineage import digest_record, digest_start, little_endian, publish_file, published_lines
from .mask_scan_windows import plan_bands, windowed_masks
from .masks import FOLDER, MaskFile
from .masks.binary import CONNECTIVITY
from .masks.layout import _yx
from .planes import DEFAULT_MEMORY_LIMIT
from .validation import plural
from .versions import package_versions

if TYPE_CHECKING:
    from .description import Mask
    from .run_inputs import Fov

SMALLEST_CORE_MM2 = 0.05
"""The area from which a piece of tissue is a core (owner, 24 December 2026)."""


class CoreInputs(ConversionInputs):
    """``RunInputs.tissue_to_cores``, beside the other conversion helpers."""

    def tissue_to_cores(
        self,
        fov: Fov | str,
        mask_id: str,
        *,
        output_mask_id: str,
        smallest_core_mm2: float = SMALLEST_CORE_MM2,
        memory_limit: int | None = None,
    ) -> MaskConversionResult:
        """Write the separate pieces of a tissue mask as a new mask of numbered cores.

        Parameters
        ----------
        fov
            The position, as a :class:`.run_inputs.Fov` or its image path.
        mask_id
            The source mask ID, declared ``binary``; its file is one 2-D plane.
        output_mask_id
            The new mask ID, and its mask-type folder. Declare it ``instances``.
        smallest_core_mm2
            The smallest area of a core, in mm². Smaller pieces get no number.
        memory_limit
            The most memory the bands of rows read at once may take, in bytes (None: 1 GiB).

        Returns
        -------
        MaskConversionResult
            One ``int32`` output, numbered from the top left, row by row; its ``note`` says how
            many cores there are. Please check that number.

        Raises
        ------
        ValueError
            As :meth:`binary_to_instances`; also an image without a pixel size, a mask with
            several depth slices or time points, and a smallest area that is not above 0.
        MaskUncheckedError, MaskChangedError
            As :meth:`binary_to_instances`.
        """
        smallest = _checked_area(smallest_core_mm2)
        source = self._conversion_source(fov, mask_id, TISSUE_TO_CORES)
        if max(source.mask.planes.values()) > 1:
            raise ValueError(
                f"{mask_id!r} ({source.mask.path}) has several depth slices or time points; "
                "cores are numbered in a mask of one plane only"
            )
        size = self._pixel_um(source.image)
        relative = self._output_target(source, output_mask_id, TISSUE_TO_CORES)
        limit = DEFAULT_MEMORY_LIMIT if memory_limit is None else memory_limit
        cores, digest = self._found_cores(source, size, smallest, limit)
        record = self._cores_record(source, digest, (output_mask_id, relative), cores)
        record |= {"smallest_area_mm2": smallest, "pixel_size_um": size}

        def write(masks_root: Path, target: str, _: object, wanted: Mapping) -> None:
            self._write_cores(source, cores, limit, target, wanted)

        same = self._digest_checker(limit)
        planned = [(relative, lambda: None, {key: record[key] for key in CORES_LINE_KEYS})]
        outputs = self._publish(TISSUE_TO_CORES, planned, write, same)
        note = f"{plural(cores.count, 'core')}; please check this number on the image"
        return MaskConversionResult(
            TISSUE_TO_CORES, source.image, mask_id, source.mask.path, "instances", outputs, note
        )

    def _pixel_um(self, image: str) -> dict[str, float]:
        """Return the recorded pixel size in µm along Y and X; refuse an image without one."""
        sizes = self.pixel_sizes(image)
        found = {role: sizes[role].micrometers() if role in sizes else None for role in "YX"}
        if None in found.values():
            raise ValueError(
                f"{image} has no recorded pixel size in a unit of length, so the size of a core "
                "in mm² is not known and nothing is numbered. Give the pixel size in "
                "calibration.csv, run preprocessing and the masks step again, then number the cores"
            )
        return found

    def _bands(self, mask: MaskFile, limit: int) -> Iterator[np.ndarray]:
        """Yield a 2-D mask of the masks folder in full-width bands of rows, as stored."""
        masks, where = {mask.mask_type: mask}, (self.masks_root, self.experiment_root)
        plan = plan_bands(mask.image, masks, *where, limit)
        with windowed_masks(mask.image, masks, *where, plan) as planes:
            for band in planes.bands(None, None):
                yield band[mask.mask_type]

    def _found_cores(
        self, source: _Source, size: Mapping[str, float], smallest: float, limit: int
    ) -> tuple[Cores, str]:
        """Return the source's cores and its pixels' digest, from one read."""
        mask = source.mask
        pieces = CorePieces(_yx(mask.axes, mask.shape), size["Y"] * size["X"] / 1e6, smallest)
        digest = self._digest(mask, self._bands(mask, limit), pieces.add)
        self._unchanged_source(source)
        return pieces.cores(), digest

    @staticmethod
    def _digest(
        mask: MaskFile, bands: Iterator[np.ndarray], each: Callable = lambda band: None
    ) -> str:
        """Return the lineage digest of a mask given by its bands, calling ``each`` with them."""
        dtype = little_endian(mask.dtype)
        digest = digest_start(mask.axes, dtype, mask.shape)
        for band in bands:
            digest.update(np.ascontiguousarray(band, dtype=np.dtype(dtype)))
            each(band)
        return digest.hexdigest()

    def _unchanged_source(self, source: _Source) -> None:
        if current_fingerprint(self.masks_root / source.mask.path) != source.fingerprint:
            raise MaskChangedError([source.mask.path])

    def _cores_record(
        self, source: _Source, digest: str, output: tuple[str, str], cores: Cores
    ) -> dict:
        """Return the line's values that do not come from the call; the output has no digest yet."""
        mask, shape = source.mask, _yx(source.mask.axes, source.mask.shape)
        dtype = little_endian(mask.dtype)
        return {
            "source": digest_record(
                source.mask_id, mask.path, mask.axes, mask.shape, dtype, digest
            ),
            "output": digest_record(*output, "YX", shape, little_endian(np.int32), ""),
            "operation": TISSUE_TO_CORES,
            "connectivity": CONNECTIVITY,
            "class_value": None,
            "helper": f"morphobricks_preprocessing.RunInputs.{TISSUE_TO_CORES}",
            "helper_version": package_versions()["morphobricks-preprocessing"],
            "count": cores.count,
            "touching_border": list(cores.touching_border),
        }

    def _write_cores(
        self, source: _Source, cores: Cores, limit: int, relative: str, record: Mapping
    ) -> None:
        """Publish the numbered mask and its line, reading the source a second time."""
        output = record["output"]
        shape = tuple(output["shape"])
        written = MaskFile(source.image, output["mask_id"], relative, FOLDER, shape,
                           np.dtype(np.int32), "YX")  # fmt: skip
        digest = digest_start("YX", output["dtype"], shape)

        def numbered() -> Iterator[np.ndarray]:
            for index, band in enumerate(self._bands(source.mask, limit)):
                found = cores.numbered(index, band)
                digest.update(np.ascontiguousarray(found, dtype=np.dtype(output["dtype"])))
                yield found

        def write(temporary: Path) -> None:
            write_mask(temporary, shape, numbered(), np.int32)
            self._unchanged_source(source)

        def finish(temporary: Path) -> Mapping:
            stored = replace(written, path=temporary.relative_to(self.masks_root).as_posix())
            if self._digest(stored, self._bands(stored, limit)) != digest.hexdigest():
                raise ValueError(f"{relative} did not re-read as written; nothing was published")
            return {**record, "output": {**output, "content_sha256": digest.hexdigest()}}

        publish_file(self.masks_root, relative, write, finish)

    def _digest_checker(self, limit: int) -> Callable[[Path, Mapping], bool]:
        """Return whether an earlier output still has its line's digest, read by bands."""

        def same(path: Path, record: Mapping) -> bool:
            output = record["output"]
            stored = MaskFile("", output["mask_id"], output["path"], FOLDER,
                              tuple(output["shape"]), np.dtype(output["dtype"]), "YX")  # fmt: skip
            try:
                return self._digest(stored, self._bands(stored, limit)) == output["content_sha256"]
            except (OSError, ValueError):
                return False

        return same


def recorded_cores(
    masks_root: str | Path | None, declared: Mapping[str, Mask]
) -> dict[str, dict[str, Mapping]]:
    """Return the record of each file :meth:`CoreInputs.tissue_to_cores` wrote, by mask and path.

    Of the declared masks only; a lineage file that cannot be read gives none (for the report).
    """
    found = {}
    for mask_id, mask in declared.items():
        if masks_root is None or mask.representation != "instances":
            continue
        try:
            lines = published_lines(Path(masks_root), Path(masks_root) / mask.source_type)
        except (OSError, ValueError):
            continue
        records = {
            n.output_path: n.record for n in lines if n.record["operation"] == TISSUE_TO_CORES
        }
        found |= {mask_id: records} if records else {}
    return found


def _checked_area(value: object) -> float:
    """Return the smallest area of a core as a number above 0, else refuse it."""
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not number or not math.isfinite(value) or value <= 0:
        raise ValueError(
            f"The smallest area of a core must be a number of mm² above 0, not {value!r}"
        )
    return float(value)


__all__ = ["SMALLEST_CORE_MM2", "CoreInputs", "recorded_cores"]
