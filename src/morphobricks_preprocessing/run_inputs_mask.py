"""The masks of a run for :class:`.run_inputs.RunInputs`: whole planes and exact windows.

:meth:`MaskInputs.read_mask` reads one mask plane by the recorded pairing (moved from
``run_inputs``, unchanged); :meth:`MaskInputs.read_mask_window` reads an exact window of it,
decoding only the stored pieces the window intersects (:mod:`.masks.window`), and
:meth:`MaskInputs.mask_window_plan` says, from the header only, what that read costs.
:meth:`MaskInputs.read_objects` reads the objects of a resolved selection's ``objects`` use,
applying its recorded conversion with the one labeller (:func:`.masks.binary.label_binary`,
Spec ADR 0005 BM6), and :meth:`MaskInputs.objects_read_plan` says, from the header only, what
that read costs (``int32`` labels, issue #316). :meth:`MaskInputs.read_mask_volume` reads every
Z plane of one time point (Spec ADR 0010 VC9). All refuse a mask as the whole read refuses
it: no recorded mask of that type, a mask the mask step has not checked (``A_MASK_UNCHECKED``),
a mask changed since the run or stored otherwise than recorded.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .manifest import RunManifest
from .mask_rules import check_binary_values
from .masks import FOLDER, MaskFile, check_labels
from .masks.binary import label_binary
from .masks.header import _mask_header
from .masks.layout import _yx
from .masks.objects import ObjectsReadPlan, objects_read_plan
from .masks.read import OpenMask, open_mask
from .masks.whole import limit_beside, open_within, read_plane_within, whole_plane_memory
from .masks.window import mask_window_plan, read_mask_window
from .plane_errors import PlaneMemoryError
from .planes import DEFAULT_MEMORY_LIMIT, format_bytes
from .run_folder_errors import run_folder_stale
from .run_inputs_error import (
    MasksFolderNotFoundError,
    MasksFolderUnreadableError,
    RunInputsError,
)
from .run_inputs_request import (
    BINARY,
    CONNECTED_COMPONENTS,
    INSTANCES,
    OBJECTS,
    FovSelection,
    MaskSelection,
)
from .run_inputs_window import _check_planes, _coordinate
from .windows import LEVEL, WindowPlan, check_level
from .zarr_input import NgffError

if TYPE_CHECKING:
    from .run_inputs import Fov


class MaskInputs:
    """The mask reads of ``RunInputs``.

    They use ``RunInputs``'s ``experiment_root``, ``masks_root``, ``manifest``, ``_checked``,
    ``_fov``, ``_mask_entry``, ``require_checked`` and ``_mask_unchanged``.
    """

    experiment_root: Path
    masks_root: Path | None
    manifest: RunManifest

    def mask_types(self) -> tuple[str, ...]:
        """Return the mask types the run recorded, sorted."""
        return tuple((self.manifest.masks or {}).get("types", ()))

    def read_mask(
        self,
        fov: Fov | str,
        mask_type: str,
        z: int | None = None,
        t: int | None = None,
        *,
        memory_limit: int | None = None,
    ) -> np.ndarray:
        """Read one mask plane by the recorded pairing, checking its labels.

        ``memory_limit`` is the most memory the read may hold, in bytes, the plane included.
        Without one (None) no mask is refused for its size.

        Raises
        ------
        PlaneMemoryError
            When the read could hold more than the ``memory_limit`` given, counted from the header
            (up to 4 times the plane); no pixel is read then (#359).
        TypeError
            If ``z`` or ``t`` is neither None nor a whole number.
        IndexError
            If ``z`` or ``t`` is outside the image (``Fov.z_count``, ``Fov.t_count``).
        RunInputsError
            If the image has no recorded mask of that type, or the mask changed since the run.
        ValueError
            For a label outside 0 to the int32 limit (:func:`.masks.check_labels`).
        """
        call = "read_mask(fov, mask_type, z, t)"
        z, t = (None if v is None else _coordinate(v, k, call) for k, v in (("z", z), ("t", t)))
        mask, folder = self._recorded_mask(fov, mask_type, z, t)
        return read_plane_within(mask, folder, self.experiment_root, memory_limit, z=z, t=t)

    def read_objects(
        self,
        selection: FovSelection,
        mask_id: str,
        t: int,
        z: int,
        *,
        memory_limit: int | None = None,
    ) -> np.ndarray:
        """Read one plane of a selection's ``objects`` use as int32 object labels.

        The one helper that applies a recorded conversion (Spec ADR 0005 BM2, BM6), whole
        planes only (there is no window argument):

        - an ``instances`` mask without a conversion: its stored labels, checked by
          :func:`.masks.check_labels`, never relabelled (an ``instances`` mask holding 0 and 1
          is one object);
        - ``conversion = "connected_components"`` (a ``binary`` mask): the stored plane labelled
          by :func:`.masks.binary.label_binary`, 8-connected, numbered 1 to n in row-major
          order of each component's first pixel. ``label_binary`` checks the plane first (the
          read guard, a per-plane repeat of the mask step's file-wide check): boolean or
          integers in {0, v} for one v > 0, else ``R_MASK_CONTRADICTS_REPRESENTATION``. A
          plane with no foreground gives zero objects, an all-foreground plane one object.

        Parameters
        ----------
        selection
            A :class:`.run_inputs_request.FovSelection` of :meth:`resolve_request` on this run.
        mask_id
            The mask ID of its ``objects`` use.
        t, z
            The plane's zero-based coordinates (0 for an axis the image lacks).
        memory_limit
            The most memory the read may hold, in bytes: what :meth:`objects_read_plan` counts.
            Without one (None) no mask is refused for its size.

        Returns
        -------
        numpy.ndarray
            A new ``int32`` array of the plane's shape.

        Raises
        ------
        ValueError
            A mask ID with no ``objects`` selection in ``selection`` (a mask used only as a
            region is read with :meth:`read_mask` or :meth:`read_mask_window`), a
            ``parent_labels`` mask, or a selection whose conversion does not fit its declared
            representation (a programming error: the resolver never gives one); a label
            outside 0 to the int32 limit (``check_labels``).
        PlaneMemoryError
            When the read could hold more than the ``memory_limit`` given; no pixel is read
            then (#359).
        MaskContradictsRepresentationError
            ``R_MASK_CONTRADICTS_REPRESENTATION`` from ``label_binary``.
        TypeError, IndexError, RunInputsError, MaskUncheckedError
            As :meth:`read_mask`. ``RunInputsError`` also for a plane that is not one of
            ``selection.planes`` (Spec ADR 0010 VC8), before any pixel is read.
        """
        call = "read_objects(selection, mask_id, t, z)"
        z, t = (_coordinate(v, k, call) for k, v in (("z", z), ("t", t)))
        use = _objects_use(selection, mask_id)
        mask, folder = self._recorded_mask(selection.relative_path, use.source_type, z, t)
        _refuse_outside(selection, t, z)
        shape = tuple(_yx(mask.axes, mask.shape))
        held = objects_read_plan(shape, mask.dtype, use.conversion).memory_estimate
        with open_within(
            mask, folder, self.experiment_root, memory_limit, held=held, advice=_OBJECTS_ADVICE
        ) as opened:
            pixels = opened.read({"Z": z, "T": t}, limit_beside(memory_limit))
        if use.conversion == CONNECTED_COMPONENTS:
            return label_binary(pixels, name=mask.path)
        check_labels(pixels, f"the mask {mask.path}")
        return pixels.astype(np.int32)

    def read_mask_volume(
        self,
        fov: Fov | str,
        mask_type: str,
        *,
        t: int | None = None,
        memory_limit: int = DEFAULT_MEMORY_LIMIT,
    ) -> np.ndarray:
        """Read every Z plane of a mask at one time point, as ``(Z, Y, X)`` labels as stored.

        ``Z`` is the image's ``z_count`` (1 for a plane image). The labels keep their values and
        their pixel type: nothing is relabelled, and a ``binary`` mask is not split into
        objects. :meth:`read_mask` still refuses a mask of several Z planes without ``z``.

        Parameters
        ----------
        fov, mask_type
            As :meth:`read_mask`.
        t
            The time point; it may be left out only when the mask has one.
        memory_limit
            Largest working memory allowed, in bytes, for all of it: also what is opened
            beside a plane when the file keeps several planes together (:mod:`.masks.parts`).

        Raises
        ------
        PlaneMemoryError
            When the Z planes, one more if there are several, what opening one plane takes (up
            to 4 times what its storage decodes for it) and the file's header need more than
            ``memory_limit``; nothing is read then.
        RunInputsError
            When ``t`` is left out and the mask has several time points; as :meth:`read_mask`,
            and when the mask changed or was deleted while it was read.
        MaskContradictsRepresentationError
            For a mask declared ``binary`` whose planes together hold two positive values.
        TypeError, IndexError, ValueError
            As :meth:`read_mask`.
        """
        t = None if t is None else _coordinate(t, "t", "read_mask_volume(fov, mask_type, t=)")
        mask, folder = self._recorded_mask(fov, mask_type, None, t)
        depth, times = mask.planes["Z"], mask.planes["T"]
        if t is None and times > 1:
            raise RunInputsError(
                f"The mask {mask.path} has {times} time points: give t, from 0 to {times - 1}."
            )
        recorded = self._mask_entry(mask.image, mask_type)
        try:
            with open_mask(mask, folder, self.experiment_root) as opened:
                left = _volume_memory(opened, memory_limit)
                declared = self.description().masks.values()
                binary = any(
                    m.representation == BINARY for m in declared if m.source_type == mask_type
                )
                shape = (depth, *_yx(mask.axes, mask.shape))
                volume, values = np.empty(shape, dtype=mask.dtype), set()
                for z in range(depth):
                    plane = opened.read({"Z": z, "T": t or 0}, left)
                    if binary:  # the file's values together, as the mask step checks them (BM11)
                        values.update(np.unique(plane).tolist())
                        check_binary_values(values, dtype=plane.dtype, path=mask.path)
                    check_labels(plane, f"the mask {mask.path}")
                    volume[z] = plane
        except (OSError, NgffError) as exc:
            if self._mask_unchanged(recorded):
                raise
            raise run_folder_stale([mask.path], "fingerprint", at_read=True) from exc
        if not self._mask_unchanged(recorded):
            raise run_folder_stale([mask.path], "fingerprint", at_read=True)
        return volume

    def objects_read_plan(self, selection: FovSelection, mask_id: str) -> ObjectsReadPlan:
        """Return what one :meth:`read_objects` plane costs, from the mask's header only.

        The estimate is the read's peak: the stored plane it holds, plus the ``int32`` result,
        4 bytes per pixel whatever the stored type (a ``uint8`` mask: 5 times its stored size in
        all), plus, for ``connected_components``, an upper bound of the labeller's own working
        memory (:func:`.masks.binary.labelling_bytes`). ``peak_bytes`` counts the decoding too,
        and is what a given ``memory_limit`` is compared with; see
        :class:`.masks.objects.ObjectsReadPlan`. The region-read estimate,
        :meth:`mask_window_plan`, is the stored type's. No pixel is read and no digest
        computed; the selection and the mask are refused as :meth:`read_objects` refuses them.

        Raises
        ------
        ValueError, RunInputsError, MaskUncheckedError
            As :meth:`read_objects`, before any pixel is read.
        """
        use = _objects_use(selection, mask_id)
        mask, folder = self._recorded_mask(selection.relative_path, use.source_type, None, None)
        reading = whole_plane_memory(mask, folder, self.experiment_root)
        shape = tuple(_yx(mask.axes, mask.shape))
        return objects_read_plan(shape, mask.dtype, use.conversion, reading)

    def mask_read_memory(self, fov: Fov | str, mask_type: str) -> int:
        """Return the most one :meth:`read_mask` plane may hold, in bytes, from the header only.

        What a ``memory_limit`` given to it is compared with: an upper bound that counts the
        plane, all it is decoded from and the file's header (issue #359). Refused as
        :meth:`read_mask`.
        """
        mask, folder = self._recorded_mask(fov, mask_type, None, None)
        return whole_plane_memory(mask, folder, self.experiment_root)

    def read_mask_window(
        self,
        fov: Fov | str,
        mask_type: str,
        *,
        t: int,
        z: int,
        bounds: tuple[int, int, int, int],
        level: int = LEVEL,
        memory_limit: int = DEFAULT_MEMORY_LIMIT,
    ) -> np.ndarray:
        """Read an exact window of one mask plane as a ``(h, w)`` array of its stored labels.

        The window holds the values of that slice of :meth:`read_mask`, in the mask's stored integer
        (or boolean) pixel type and native byte order (#359): nothing is relabelled, cast or made
        binary, whatever the declared representation. Only the stored pieces the window intersects
        are read (TIFF strips or tiles, OME-Zarr chunks), and only the window's labels are checked
        (:func:`.masks.check_labels`).

        Parameters
        ----------
        fov
            The position, as a :class:`.run_inputs.Fov` or its image path.
        mask_type
            The recorded mask type (:meth:`mask_types`), as :meth:`read_mask` takes it.
        t, z
            The plane's zero-based coordinates (0 for an axis the image lacks).
        bounds
            ``(y0, y1, x0, x1)``: half-open ``pixel_edge`` bounds in the plane frame (Spec
            ADR 0004), inside the plane. Nothing is padded or clipped.
        level
            The resolution level; only the full-resolution level 0 is read.
        memory_limit
            Largest working memory allowed for the read, in bytes.

        Returns
        -------
        numpy.ndarray
            ``(y1 - y0, x1 - x0)``. A caller records, with what it computes from it, the
            mask's fingerprint as the run recorded it (the manifest's ``masks`` entry),
            ``level``, ``bounds``, ``t`` and ``z``. No digest of the file's content is computed.

        Raises
        ------
        TypeError
            If ``t`` or ``z`` is not a whole number.
        IndexError
            If ``t`` or ``z`` is outside the image.
        RunInputsError
            As :meth:`read_mask`: no recorded mask of that type, the image or the mask changed
            since the run, or the mask stored otherwise than recorded.
        MaskUncheckedError
            ``A_MASK_UNCHECKED``: the mask step has not checked the mask.
        WindowBoundsError, WindowLevelError, WindowLayoutError, WindowMemoryError
            As :meth:`read_window`.
        ValueError
            For a label in the window outside 0 to the int32 limit.
        """
        call = "read_mask_window(fov, mask_type, t=, z=, ...)"
        z, t = (_coordinate(v, k, call) for k, v in (("z", z), ("t", t)))
        check_level(level)
        mask, folder = self._recorded_mask(fov, mask_type, z, t)
        return read_mask_window(
            mask,
            folder,
            self.experiment_root,
            bounds=bounds,
            z=z,
            t=t,
            level=level,
            memory_limit=memory_limit,
        )

    def mask_window_plan(
        self,
        fov: Fov | str,
        mask_type: str,
        *,
        bounds: tuple[int, int, int, int],
        level: int = LEVEL,
        memory_limit: int = DEFAULT_MEMORY_LIMIT,
    ) -> WindowPlan:
        """Return what :meth:`read_mask_window` would touch, from the header only.

        The plan's ``shape`` is the window's ``(h, w)``, its ``dtype`` the mask's stored pixel
        type and ``memory_estimate`` the working memory of the read in bytes, against
        ``memory_limit``; ``channels`` is empty. No pixel is read and no digest computed. The
        mask is refused as :meth:`read_mask_window` refuses it.
        """
        check_level(level)
        mask, folder = self._recorded_mask(fov, mask_type, None, None)
        return mask_window_plan(
            mask,
            folder,
            self.experiment_root,
            bounds=bounds,
            level=level,
            memory_limit=memory_limit,
        )

    def _recorded_mask(
        self,
        fov: Fov | str,
        mask_type: str,
        z: int | None,
        t: int | None,
        *,
        unchecked: bool = False,
    ) -> tuple[MaskFile, Path | None]:
        """Return a position's recorded mask of a type, checked, and the folder it is read from.

        The image must be unchanged and ``z``, ``t`` inside it; the mask must be checked by the
        mask step (a described run; ``unchecked``: not yet, for the image bank, which copies it
        as stored), unchanged since the run, and stored with the axes and
        shape the run recorded. Only headers and fingerprints are read.
        """
        entry = self._checked(fov)
        _check_planes(entry.relative_path, self._fov(entry), z, t)
        recorded = self._mask_entry(entry.relative_path, mask_type)
        if not unchecked:
            self.require_checked(recorded, mask_type)  # A_MASK_UNCHECKED (a described run)
        if not self._mask_unchanged(recorded):
            raise run_folder_stale([recorded["path"]], "fingerprint", at_read=True)
        mask = MaskFile(recorded["image"], recorded["type"], recorded["path"], recorded["source"])
        folder = self.masks_root if mask.source == FOLDER else None
        stored, shape, dtype = _mask_header(mask, folder, self.experiment_root)
        # The mask is read through the axes it is stored with, as the run recorded them.
        if stored != recorded["axes"] or list(shape) != list(recorded["shape"]):
            raise run_folder_stale([mask.path], "fingerprint", at_read=True)
        mask = MaskFile(
            mask.image,
            mask.mask_type,
            mask.path,
            mask.source,
            tuple(shape),
            dtype,
            str(recorded["roles"]),
            str(recorded["axes"]),
            str(recorded["axes_from"]),
        )
        return mask, folder


def _refuse_outside(selection: FovSelection, t: int, z: int) -> None:
    """Refuse a plane that the request did not select (Spec ADR 0010 VC8)."""
    allowed = [(planes.t, index) for planes in selection.planes for index in planes.z]
    if (t, z) not in allowed:
        shown = ", ".join(f"(t={a}, z={b})" for a, b in allowed[:10])
        more = f" and {len(allowed) - 10} more" if len(allowed) > 10 else ""
        raise RunInputsError(
            f"The plane (t={t}, z={z}) of {selection.relative_path} is not one this request "
            f"selected: {shown}{more}. Read only planes of selection.planes."
        )


def _objects_use(selection: FovSelection, mask_id: str) -> MaskSelection:
    """Return the selection's ``(mask_id, "objects")`` mask selection, as the resolver gave it.

    Raises
    ------
    ValueError
        When there is none, or its conversion does not fit its declared representation.
    """
    if not isinstance(selection, FovSelection):
        raise ValueError(
            f"read_objects takes a FovSelection of resolve_request, not {type(selection).__name__}"
        )
    for mask in selection.masks:
        if mask.mask_id == mask_id and mask.role == OBJECTS:
            break
    else:
        raise ValueError(
            f"{mask_id!r} has no objects use in this selection of {selection.relative_path}; "
            "a mask used only as a region is read with read_mask or read_mask_window"
        )
    fits = (mask.conversion is None and mask.representation == INSTANCES) or (
        mask.conversion == CONNECTED_COMPONENTS and mask.representation == BINARY
    )
    if not fits:
        raise ValueError(
            f"{mask_id!r} is declared {mask.representation} with the conversion "
            f"{mask.conversion!r}; read_objects reads an instances mask, or a binary mask "
            f"converted by {CONNECTED_COMPONENTS!r}, as resolve_request selects them"
        )
    return mask


_OBJECTS_ADVICE = "work on a smaller image: objects are read from whole planes only"
"""What else to do about an object set over the memory limit (:meth:`MaskInputs.read_objects`)."""


def _volume_memory(opened: OpenMask, limit: int) -> int:
    """Return how much of ``limit`` is left for what is opened beside each plane of a volume.

    Counted from the open file's header: the volume, the plane read before (of several), what
    opening one plane takes, and the header itself, which holds the tables of every page.

    Raises
    ------
    PlaneMemoryError
        If they need more than ``limit``.
    """
    mask, depth = opened.mask, opened.mask.planes["Z"]
    itemsize = np.dtype(mask.dtype).itemsize
    plane = math.prod(_yx(mask.axes, mask.shape)) * itemsize
    held = (depth + (depth > 1)) * plane + opened.header_memory()
    work = opened.read_work()
    if held + work > limit:
        raise _volume_refusal(mask, held + work, opened.memory_beside(), limit)
    return limit - held - plane


def _volume_refusal(mask: MaskFile, need: int, beside: int, limit: int) -> PlaneMemoryError:
    """Return the refusal of a whole mask that needs ``need`` bytes.

    ``beside`` of them are for opening the planes its file keeps together with the one read.
    """
    depth = mask.planes["Z"]
    what, other = f"{depth} Z planes", "read one plane at a time: read_mask(fov, type, z=, t=)"
    if depth == 1:
        what, other = "one plane", "read it with read_mask(fov, type, t=), which holds less"
    why = ""
    if beside:
        why = (
            f" The file keeps several planes together: {format_bytes(beside)} of this is for "
            "opening them to read one."
        )
    if beside > DEFAULT_MEMORY_LIMIT:  # read_mask refuses each plane too
        other = (
            "save the mask again with each plane stored apart, then run preprocessing and the "
            "mask step again"
        )
    return PlaneMemoryError(
        f"Reading the {what} of the mask {mask.path} needs about {format_bytes(need)} of "
        f"memory, over the limit of {format_bytes(limit)}; no pixel was read.{why} Raise "
        f"memory_limit, or {other}."
    )


def given_masks_root(masks_root: str | os.PathLike) -> Path:
    """Return the masks folder given as ``masks_root``, refused unless it can be listed (#487).

    A run without masks would otherwise read a mistyped, missing or unreadable folder as one
    with no masks, and the caller's masks would be left out without a word.
    """
    # "" and Path("") (which is ".") both mean no path was given; "." and Path(".") could mean
    # the current directory, but are indistinguishable from Path(""), so they are refused too.
    folder = None if Path(masks_root) == Path(".") else Path(masks_root).resolve()
    fix = (
        "Give masks_root= the folder that holds one subfolder per mask type (its path, not "
        '"" or "."), or leave it out to use the masks folder the run recorded.'
    )
    if folder is None or not folder.is_dir():
        what = 'An empty path or "."' if folder is None else f"{folder}"
        raise MasksFolderNotFoundError(
            f"masks_folder_not_found: {what} was given as masks_root=, and it is not an "
            f"existing folder, so no mask can be read from it. {fix}"
        )
    try:
        with os.scandir(folder):
            pass
    except OSError as exc:
        raise MasksFolderUnreadableError(
            f"masks_folder_unreadable: the masks folder {folder} given as masks_root= cannot "
            f"be listed ({exc.strerror or exc}), so its masks cannot be checked against the "
            f"run. Check its permissions. {fix}"
        ) from exc
    return folder
