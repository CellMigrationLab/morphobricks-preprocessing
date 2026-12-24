"""The opt-in H&E tissue mask helper (Spec ADR 0005 BM15; design ``he-tissue-mask.md``).

The design is ``docs/developer/design/he-tissue-mask.md``.

``RunInputs.he_tissue_mask(fov, output_mask_id=...)`` writes one ``uint8`` region mask of one RGB
position: ``1`` where the fixed rule (:mod:`.he_tissue_rule`, ``he_tissue_v3`` by default,
``he_tissue_v2`` and ``he_tissue_v1`` on request, all **provisional**) keeps the pixel, ``0``
where it leaves it out: empty space, and under v1 and v2 also nuclei and red blood cells.
``RunInputs.preview_he_tissue_mask(fov)`` computes the same in memory and writes nothing. Both
are reached through :class:`.run_inputs_tissue.TissueMaskInputs`, which imports this module only
when called: scikit-image, normalization's ``stain`` module and this module stay out of a core
import.
``he_tissue_mask_array(rgb)`` (:mod:`.he_tissue_array`) computes the same rule on an array with
no run, through the same :func:`rule_on_plane`, and writes nothing.

**The FOV is the run's.** Only the image path is taken from the argument; the position is the
:class:`.run_inputs.Fov` of ``RunInputs.fovs()`` with that path, and every check and lineage
value use it. A caller's ``image_type``, axes, counts or dtype are ignored. Before any pixel is
read, the helper refuses (``ValueError`` naming the position) an image that is not the run's, a
unit not declared ``rgb``, more than one Z plane or time point, a pixel type other than
``uint8`` or a C count other than 3, a run without a masks folder, an unknown rule, a missing
scikit-image (``ImportError`` naming the ``he-mask`` extra), and an output mask ID that breaks
experiment-v1 3.2, is declared, differs only in case from a declared mask ID or source type,
names a type folder holding files this helper did not write, or names an existing file whose
lineage line is not this same computation as far as it can be told without pixels.

**Colour maths: normalization's, never reimplemented.** ``E`` and ``H`` are
``stain.to_scalar(rgb, axes="CYX", preset="he_eosin")``'s ``image`` and ``exclusion``; the
per-channel optical density is ``optical_density(rgb_yxc(rgb, "CYX"), check_white((255, 255,
255)))``, unpacked as ``(od, od_floored)``; under v2 and v3, of the plane rescaled to its
white (:func:`.he_tissue_glass.plane_white`, :func:`.he_tissue_rule.measured_pixels`). The
HED matrix is only looked up by the preset's own name for it, to hash it into the rule record.

**Output and publication.** The file goes to ``<masks folder>/<output mask ID>/<the image's
folders>/<position ID>.tif`` with its line of ``mask_lineage.jsonl`` (the BM15 schema,
:mod:`.lineage_schema`), published by :func:`.mask_lineage.publish_output`. An all-zero mask is
written as computed (a valid empty region). The mask is a **region**: declare it
``representation = "binary"``, run preprocessing and the masks step again, and request it as a
region; in memory, never pass it as cell-mode labels (it would be one object, label 1).

**Retry (BM15's own comparator).** An existing output is the same computation, and the call is
a no-op returning it, only when both lines are ``reusable`` (both code identities verified),
they are equal in every key except ``output.content_sha256`` and ``fractions``, and the file
still has its digest. Anything else is refused, never overwritten: another source, code
identity, library version or rule record (a provisional and a frozen record included), and
every unverified line. Freezing a rule therefore needs a **new output mask ID**.
"""

from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType, ModuleType
from typing import TYPE_CHECKING, Any

import numpy as np
import scipy
from morphobricks_normalization import stain

from .code_identity import code_identity
from .he_tissue_compute import PRESET, PRESET_VERSION, SOURCE_AXES, colour_maths
from .he_tissue_file import check_written, publish_mask
from .he_tissue_glass import GlassFound, Warned, glass_share, plane_white
from .he_tissue_inspection import check_ready, published, stage, whole_plane_pictures
from .he_tissue_reuse import (
    BatchChecks,
    collision,
    differences,
    existing_line,
    refuse_earlier,
    refuse_other_rule,
)
from .he_tissue_rule import (
    DEFAULT_RULE,
    OPERATION,
    PROVISIONAL,
    RULES,
    TissueComponents,
    estimates_white,
    joint_histogram,
    measured_pixels,
    rule_record,
    tissue_components,
)
from .he_tissue_run_facts import override_record, pixel_size_record, whole_plane_plan
from .he_tissue_tiled import refuse_whole_plane
from .inspection_inventory import THUMBNAILS
from .lineage_schema import (
    BM15_LINE_KEYS,
    CODE_KEYS,
    EXPERIMENT_ROOT,
    PURPOSE_OF,
    rule_sha256,
)
from .mask_conversion import _digest_of, output_target
from .mask_lineage import (
    LineageLine,
    content_sha256,
    file_record,
    little_endian,
    published_lines,
    remove_staged,
    roll_back_pending,
)
from .planes import DEFAULT_MEMORY_LIMIT
from .run_inputs_error import RunInputsError
from .run_inputs_tissue import STACK, tissue_problem

if TYPE_CHECKING:
    from .run_inputs import Fov, RunInputs

INSTALL_HINT = 'pip install "morphobricks-preprocessing[he-mask]"'
"""The command that installs what the helper needs (scikit-image, through normalization)."""
HELPER = "morphobricks_preprocessing.RunInputs.he_tissue_mask"
OUTPUT_AXES = "YX"
DISTRIBUTIONS = {"preprocessing": "morphobricks-preprocessing", "normalization": (
    "morphobricks-normalization"
)}  # fmt: skip
REGION_ONLY = (
    "Use this mask as a region (declare it binary); in memory, never pass it as cell-mode labels."
)


@dataclass(frozen=True)
class TissueMaskResult(Warned):
    """What one call of ``RunInputs.he_tissue_mask`` wrote or found already written.

    Attributes
    ----------
    image
        The position's image, relative to the experiment folder.
    mask_id
        The output mask ID (declare it ``representation = "binary"``).
    path
        The output file, relative to the masks folder, with ``/``.
    line
        Its line of ``mask_lineage.jsonl``, as stored (with the newline).
    published
        True when this call wrote it; False for an idempotent retry.
    reusable
        False when a code identity is unverified: the mask is written but never reused.
    fractions
        The kept share, each component's share of all pixels, and ``od_floored``.
    execution
        How this call computed (or found) the mask, never part of its identity (Spec ADR 0005
        TM2): ``route`` (``"whole_plane"`` or ``"tiled"``), ``chosen_by``, the memory estimate
        and budget and, for the tiled route, the tile and per-pixel window sizes, the halos,
        the passes, the workers and the read cache used and asked for (``workers_asked``,
        ``reader_cache_asked``: :func:`.he_tissue_tiled.fitted_plan` lowers them to fit).
    inspection
        The folder of the pictures this call wrote, relative to the masks folder
        (Spec ADR 0015 I1; :mod:`.he_tissue_inspection`), or None (``"none"``, or a reused mask).
    inspection_note
        For a reused mask written with another ``inspection``: the sentence that says it keeps
        the inspection it was written with; else None.
    glass_found
        Whether the image shows bare glass (:func:`.he_tissue_glass.plane_white`); None for a
        rule that does not look for it (v1); ``"unsure"`` (v3) when exact white holds more
        pixels than the glass taken. Found again by each call, never recorded.
    """

    image: str
    mask_id: str
    path: str
    line: str
    published: bool
    reusable: bool
    fractions: Mapping[str, float]
    # a factory: mappingproxy has no hash before Python 3.12, which 3.11's dataclasses refuse
    execution: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    inspection: str | None = None
    inspection_note: str | None = None
    glass_found: GlassFound = None

    @property
    def record(self) -> dict:
        """The lineage line as a new dict (its keys in the stored order)."""
        return json.loads(self.line)


@dataclass(frozen=True)
class TissueMaskPreview(Warned):
    """The tissue mask of one position computed in memory (nothing written).

    Attributes
    ----------
    image
        The position's image, relative to the experiment folder.
    rgb
        The plane read, ``uint8`` ``(3, Y, X)`` R, G, B.
    E, H
        normalization's eosin and hematoxylin maps (``to_scalar(..., preset="he_eosin")``).
    od, od_floored
        normalization's optical density ``(Y, X, 3)`` and its floored fraction.
    components
        The excluded components after clean-up and ``keep``.
    fractions
        As :attr:`TissueMaskResult.fractions`, from the full-resolution mask.
    rule
        The rule's canonical record (``status`` ``"provisional"``).
    code
        The two code identities; ``reusable`` is True only when both are verified.
    white
        The white ``E``, ``H`` and ``od`` were measured against (v2, v3), or ``None`` (v1: 255).
    glass_found
        As :attr:`TissueMaskResult.glass_found`.
    """

    image: str
    rgb: np.ndarray
    E: np.ndarray
    H: np.ndarray
    od: np.ndarray
    od_floored: float
    components: TissueComponents
    fractions: Mapping[str, float]
    rule: Mapping[str, Any]
    code: Mapping[str, Mapping[str, object]]
    white: tuple[float, float, float] | None = None
    glass_found: GlassFound = None

    @property
    def reusable(self) -> bool:
        """True when both code identities are verified (the mask would be reused on retry)."""
        return all(self.code[name]["verified"] for name in CODE_KEYS)

    @property
    def provisional(self) -> bool:
        """True while the rule's status is ``"provisional"``."""
        return self.rule["status"] == PROVISIONAL


@dataclass(frozen=True)
class _Computed:
    """One position read and computed: everything a lineage record needs."""

    fov: Fov
    pixels: np.ndarray
    preview: TissueMaskPreview


def skimage_module() -> ModuleType:
    """Return scikit-image, or refuse naming the extra that installs it.

    Raises
    ------
    ImportError
        Naming ``pip install "morphobricks-preprocessing[he-mask]"``.
    """
    try:
        import skimage
        import skimage.color
    except ImportError as exc:
        raise ImportError(
            f"The H&E tissue mask needs scikit-image, which is not installed. Install it with "
            f"{INSTALL_HINT}"
        ) from exc
    return skimage


@functools.cache
def hed_matrix() -> tuple[str, str]:
    """Return the HED matrix's qualified name and SHA-256 (float64, little-endian, C order).

    The matrix is looked up only by the name normalization's ``he_eosin`` preset gives it.
    """
    name = stain.PRESETS[PRESET].matrix
    matrix = getattr(skimage_module().color, name)
    data = np.ascontiguousarray(matrix, dtype="<f8").tobytes()
    return f"skimage.color.{name}", hashlib.sha256(data).hexdigest()


def code_identities() -> Mapping[str, Mapping[str, object]]:
    """Return the code identities of preprocessing and normalization, for the code loaded.

    It is called after every module the helper uses is imported (this module's imports).
    """
    return MappingProxyType(
        {key: MappingProxyType(code_identity(name)) for key, name in DISTRIBUTIONS.items()}
    )


def current_rule(rule: str) -> dict:
    """Return a known rule's canonical record, refusing an unknown rule before scikit-image.

    Raises
    ------
    TypeError
        For a rule that is not one ID, a ``str`` (a list of IDs, say).
    ValueError
        For an unknown rule ID (listing the known ones), or a normalization whose ``he_eosin``
        preset is not the version the rule was defined on.
    ImportError
        When scikit-image is missing (:func:`skimage_module`).
    """
    if not isinstance(rule, str):
        known = ", ".join(sorted(RULES))
        raise TypeError(f"The rule is one ID, a str such as {known}; got {type(rule).__name__}")
    if rule not in RULES:
        raise ValueError(
            f"The rule {rule!r} is not known; the known rules are {', '.join(sorted(RULES))}"
        )
    skimage_module()  # refused here, before the output checks and any read
    found = stain.PRESETS[PRESET].version
    if found != PRESET_VERSION:
        raise ValueError(
            "The installed normalization version is incompatible with this tissue-mask rule "
            f"({rule} needs its {PRESET} preset at version {PRESET_VERSION}, found {found}). "
            "Reinstall this preprocessing release with its required dependencies and retry."
        )
    source, digest = hed_matrix()
    return rule_record(rule, hed_source=source, hed_sha256=digest)


def resolved_fov(run: RunInputs, fov: object, positions: Mapping[str, Fov] | None = None) -> Fov:
    """Return the run's own position for an image path, refusing one this helper cannot take.

    Only the path is taken from ``fov`` (a ``Fov``'s ``relative_path``, or the text); its other
    attributes are ignored. Nothing is read. ``positions`` are the run's by image path, for a
    caller that takes many (None: ``RunInputs.fovs()`` now).

    Raises
    ------
    RunInputsError
        An image that is not the run's.
    ValueError
        A unit not declared ``rgb``, a Z or T stack, a pixel type other than ``uint8``, or a C
        count other than 3.
    """
    relative = fov if isinstance(fov, str) else getattr(fov, "relative_path", None)
    if not isinstance(relative, str):
        raise ValueError("The position must be a Fov of the run or its image path (text)")
    if positions is None:
        positions = {item.relative_path: item for item in run.fovs()}
    found = positions.get(relative)
    if found is None:
        raise RunInputsError(f"{relative} is not an image of this run.")
    if found.image_type != "rgb":
        raise ValueError(
            f"{relative} was described as separate channels rather than RGB. If it is genuinely "
            "a colour image, correct the experiment description and run preprocessing again."
        )
    problem = tissue_problem(found)  # the one rule, shared with the notebook's card
    if problem == STACK:
        raise ValueError(
            f"{relative} has {found.z_count} Z planes and {found.t_count} time points. The H&E "
            "tissue mask does not accept Z-stacks or time-lapses. Use a supported single-plane "
            "RGB image, or create appropriate masks with another segmentation tool."
        )
    if problem is not None:  # not 8-bit, or not three channels
        raise ValueError(
            f"{relative} has the pixel type {found.dtype} and {found.c_count} channels. This "
            "helper requires 8-bit colour images containing red, green and blue (uint8). Export "
            "a suitable RGB copy (converting to 8-bit changes the intensities the rule's "
            "thresholds apply to) or create a region mask using another tool."
        )
    return found


def preview(
    run: RunInputs,
    fov: object,
    *,
    rule: str = DEFAULT_RULE,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> TissueMaskPreview:
    """Compute one position's tissue mask in memory (``RunInputs.preview_he_tissue_mask``).

    A preview returns whole-plane arrays, so it is whole-plane only (Spec ADR 0005 TM10): a
    plane whose whole-plane plan is over ``memory_limit`` is refused before any read.
    """
    found = resolved_fov(run, fov)
    record = current_rule(rule)
    estimate = whole_plane_plan(run, found.relative_path, white=estimates_white(record))
    if estimate > memory_limit:
        raise refuse_whole_plane(found.relative_path, estimate, memory_limit, preview=True)
    return _compute(run, found, record, memory_limit).preview


@dataclass(frozen=True)
class Prepared:
    """One call's checks done before any pixel is read: what both routes start from."""

    found: Fov
    record: Mapping[str, Any]
    relative: str
    planned: Mapping[str, Any]
    existing: LineageLine | None
    inspection: str = THUMBNAILS
    checks: BatchChecks | None = None


def prepared(
    run: RunInputs,
    fov: object,
    output_mask_id: str,
    rule: str,
    inspection: str = THUMBNAILS,
    checks: BatchChecks | None = None,
) -> Prepared:
    """Run every refusal of the module docstring that needs no pixel (both routes).

    ``checks`` holds what a batch of images checked once (:class:`.he_tissue_reuse.BatchChecks`);
    None for one image: everything is checked now.

    Raises
    ------
    ValueError, ImportError, RunInputsError
        As :func:`resolved_fov`, :func:`current_rule`, the output checks, a mask type holding
        masks of the earlier layout (:func:`.he_tissue_reuse.refuse_earlier`) or another rule's, an
        inspection that cannot be written (:func:`.he_tissue_inspection.check_ready`) and an
        existing output that is not this computation as far as can be told without pixels.
    """
    found = resolved_fov(run, fov, None if checks is None else checks.fovs())
    if run.masks_root is None:
        raise ValueError(
            f"{found.relative_path}: the run has no masks folder; the H&E tissue mask is written "
            "there only. Run preprocessing with a masks folder first (the command tissue-mask "
            "creates and records one)"
        )
    record = current_rule(rule)
    listed = None if checks is None else checks.type_files
    target = (found.relative_path, output_mask_id, OPERATION, "this helper", listed)
    relative = output_target(run, *target)
    refuse_earlier(run, output_mask_id)
    refuse_other_rule(run, output_mask_id, record)
    planned = _planned(run, found, relative, output_mask_id, record)
    existing = existing_line(run, relative, planned, before_read=True)
    check_ready(run, found, relative, inspection, new=existing is None, checks=checks)
    remove_staged(run.masks_root, relative)  # a stopped publication's (the mask may be kept)
    return Prepared(found, record, relative, planned, existing, inspection, checks)


def whole_plane_mask(run: RunInputs, ready: Prepared, memory_limit: int) -> TissueMaskResult:
    """Write one position's tissue mask on the whole-plane route (the canonical computation).

    Raises
    ------
    ValueError
        A collision found once the pixels are known (nothing is written then).
    RunInputsError
        An image that changed since the run or while it was read.
    """
    found, relative = ready.found, ready.relative
    computed = _compute(run, found, ready.record, memory_limit)
    glass = computed.preview.glass_found
    line = _lineage_record(ready.planned, computed)
    existing = ready.existing
    if existing is not None:
        found_differences = differences(existing.record, line)
        if not found_differences:
            target = run.masks_root / relative
            try:  # the written layout first, from the headers, before any whole read
                check_written(target, tuple(line["output"]["shape"]))
            except (OSError, ValueError) as exc:
                raise collision(relative, [f"the stored file ({exc})"]) from None
            if _digest_of(target, existing.record):
                return _result(found.relative_path, existing.text, published=False, glass=glass)
            found_differences = ["the stored file's pixels (output content_sha256)"]
        raise collision(relative, found_differences)
    keep = computed.preview.components.keep
    roll_back_pending(run.masks_root, relative)  # before staging: it removes staged leftovers
    staged = [stage(run, found, line, ready.inspection,
                    lambda: whole_plane_pictures(computed.preview))]  # fmt: skip
    output, mask_id = keep.astype(np.uint8), line["output"]["mask_id"]
    published(run, found, relative, staged,
              lambda: publish_mask(run.masks_root, relative, output, line,
                                   lambda: refuse_other_rule(run, mask_id, ready.record)),
              ready.checks)  # fmt: skip
    return published_result(run, found.relative_path, relative, glass)


def published_result(
    run: RunInputs, image: str, relative: str, glass: bool | None
) -> TissueMaskResult:
    """Return the result of an output this call published, from its line as stored."""
    folder = run.masks_root / relative.split("/", 1)[0]
    text = next(
        item.text
        for item in published_lines(run.masks_root, folder)
        if item.output_path == relative
    )
    return _result(image, text, published=True, glass=glass)


def _compute(run: RunInputs, found: Fov, record: Mapping[str, Any], memory_limit: int) -> _Computed:
    """Read the plane through the run and compute the rule on it."""
    skimage_module()
    pixels = run.read_plane(found.relative_path, memory_limit=memory_limit)
    if not run._unchanged(run._entry(found.relative_path)):
        raise RunInputsError(
            f"{found.relative_path} changed while it was read; nothing is written."
        )
    return _Computed(found, pixels, rule_on_plane(pixels, record, image=found.relative_path))


def rule_on_plane(
    pixels: np.ndarray, record: Mapping[str, Any], *, image: str
) -> TissueMaskPreview:
    """Compute a rule on one ``uint8`` ``(3, Y, X)`` R, G, B plane: the one computation.

    Every route calls it (the run route through :func:`_compute`, after its read, and
    ``he_tissue_mask_array`` on its array moved to ``(3, Y, X)``), so their masks are one
    computation, never a copy. The caller has checked the plane and the rule
    (:func:`current_rule`). ``image`` labels the plane in the result.
    """
    joint = joint_histogram(pixels) if estimates_white(record) else None
    white, glass_found = plane_white(joint, record)
    E, H, od, od_floored = colour_maths(measured_pixels(pixels, white))
    components = tissue_components(E, H, od, record, glass_share(pixels, white, record))
    fractions = {**components.fractions(), "od_floored": od_floored}
    return TissueMaskPreview(
        image=image,
        rgb=pixels,
        E=E,
        H=H,
        od=od,
        od_floored=od_floored,
        components=components,
        fractions=MappingProxyType(fractions),
        rule=MappingProxyType(record),
        code=code_identities(),
        white=white,
        glass_found=glass_found,
    )


def _planned(
    run: RunInputs, found: Fov, relative: str, output_id: str, record: Mapping[str, Any]
) -> dict:
    """Return this call's lineage record without what only the pixels give (pre-read check)."""
    from . import __version__

    code = code_identities()
    values = {
        "source": {"root": EXPERIMENT_ROOT, "image": found.relative_path, "axes": SOURCE_AXES},
        "output": {"root": "masks", "mask_id": output_id, "path": relative, "axes": OUTPUT_AXES},
        "operation": OPERATION,
        "rule": record,
        "rule_sha256": rule_sha256(record),
        "code": {key: dict(code[key]) for key in CODE_KEYS},
        "reusable": all(code[key]["verified"] for key in CODE_KEYS),
        "numpy_version": np.__version__,
        "scikit_image_version": skimage_module().__version__,
        "scipy_version": scipy.__version__,
        "image_type": found.image_type,
        "rgb_header_override": override_record(run, found),
        "pixel_size": pixel_size_record(run, found.relative_path),
        "fractions": None,
        "helper": HELPER,
        "helper_version": __version__,
        "purpose": PURPOSE_OF[OPERATION],
    }
    for side in ("source", "output"):
        values[side]["dtype"] = little_endian(np.uint8)
    return values


def _lineage_record(planned: Mapping[str, Any], computed: _Computed) -> dict:
    """Return the complete lineage record of one output, its keys in the BM15 order."""
    pixels = computed.pixels
    keep = computed.preview.components.keep.astype(np.uint8)
    output = planned["output"]
    found = {
        **planned,
        "source": {
            "root": EXPERIMENT_ROOT,
            "image": computed.preview.image,
            "axes": SOURCE_AXES,
            "shape": [int(n) for n in pixels.shape],
            "dtype": little_endian(pixels.dtype),
            "content_sha256": content_sha256(pixels, axes=SOURCE_AXES),
        },
        "output": file_record(output["mask_id"], output["path"], OUTPUT_AXES, keep),
        "fractions": dict(computed.preview.fractions),
    }
    return {key: found[key] for key in BM15_LINE_KEYS}


def _result(image: str, text: str, *, published: bool, glass: GlassFound) -> TissueMaskResult:
    """Return the result of one call from its lineage line as stored."""
    record = json.loads(text)
    return TissueMaskResult(
        image=image,
        mask_id=record["output"]["mask_id"],
        path=record["output"]["path"],
        line=text,
        published=published,
        reusable=record["reusable"],
        fractions=MappingProxyType(record["fractions"]),
        glass_found=glass,
    )
