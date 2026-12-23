"""What the H&E tissue mask's lineage line records about the run (Spec ADR 0005 BM15).

Moved from :mod:`.he_tissue_mask` (v0.10.1, its 600-line limit): the unit's declared RGB header
override with this image's recorded item (copied unchanged, never decided again; design §2), and
the image's recorded X and Y pixel sizes, for information only (sizes in the rule are pixels).
Nothing here reads a pixel.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .he_tissue_tiled import whole_plane_estimate
from .manifest_volume import UNKNOWN
from .plane_channels import xyc_plane_memory
from .planes import PlaneReadError
from .run_inputs_error import RunInputsError
from .run_inputs_window import _mapping

if TYPE_CHECKING:
    from .recorded_sizes import RecordedSize
    from .run_inputs import Fov, RunInputs


def override_record(run: RunInputs, found: Fov) -> dict[str, object]:
    """Return the unit's declared RGB header override and this image's recorded item."""
    recorded = run.manifest.experiment_description or {}
    for unit in recorded.get("units", ()):
        key = (unit.get("repeat"), unit.get("condition"), unit.get("technical_repeat"))
        if key == (found.repeat_group, found.condition_id, found.technical_repeat_id):
            items = unit.get("rgb_header_override_images", ())
            image = next((i for i in items if i.get("image") == found.relative_path), None)
            return {"declared": unit.get("rgb_header_override") is True, "image": image}
    raise RunInputsError(f"The run records no unit for {found.relative_path}. Run it again.")


def whole_plane_plan(run: RunInputs, image: str, *, white: bool, inspection: bool = False) -> int:
    """Return the whole-plane route's peak: the larger of the read and of the computation.

    On a plane of a few thousand pixels the buffers of the reader are larger than the mask's
    arrays (:func:`.he_tissue_tiled.whole_plane_estimate`), so the route is chosen on what
    ``RunInputs.read_plane`` checks too (#679). A plane it cannot plan is refused by the read.
    """
    entry = run._entry(image)
    computed = whole_plane_estimate(run.plane_shape(image), white=white, inspection=inspection)
    try:
        read = xyc_plane_memory(run.experiment_root / entry.relative_path, _mapping(entry))
    except PlaneReadError:
        return computed
    return max(computed, read)


def pixel_size_record(run: RunInputs, image: str) -> dict | None:
    """Return the recorded X and Y sizes (information only), or None when neither has one."""
    sizes = run.pixel_sizes(image)
    found = {role: sizes.get(role) for role in ("X", "Y")}
    if all(size is None or size.value is None for size in found.values()):
        return None
    return {role: None if size is None else _size_record(size) for role, size in found.items()}


def _size_record(size: RecordedSize) -> dict:
    """Return one size as the mask's line writes it: a null source where nothing gives a size.

    Only the run manifest writes ``unknown`` (Spec ADR 0010 VC4).
    """
    source = None if size.source == UNKNOWN else size.source
    return {"value": size.value, "unit": size.unit, "source": source}
