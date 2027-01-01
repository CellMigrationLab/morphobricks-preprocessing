"""The API surface the other bricks use (PP-1, contract §9.1 and §16): names and types pinned.

The consuming bricks read a run only through ``RunInputs``, its ``Fov``s and the request
resolver, and build their test runs with ``make_described_run`` and ``make_clean_run``. An
accidental rename, a removed method, a changed field type or a changed signature fails here; a
deliberate change updates this test, the contract and the CHANGELOG together.
"""

from __future__ import annotations

import dataclasses
import inspect

import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing import (
    Capabilities,
    Fov,
    FovSelection,
    MaskConversion,
    MaskRequest,
    MaskSelection,
    ObjectsReadPlan,
    PlaneSelection,
    Provenance,
    Refusal,
    RepeatCoverage,
    Request,
    ResolvedRequest,
    RunInputs,
)
from morphobricks_preprocessing.run_inputs_request import COVERAGE, IMAGE_TYPES
from morphobricks_preprocessing.testing import (
    CleanRun,
    described_images,
    make_clean_run,
    make_described_run,
)

PATH = "str | os.PathLike"
RUN_INPUTS_METHODS = {
    "open": (
        f"(output_folder: '{PATH}', experiment_root: '{PATH} | None' = None, "
        f"masks_root: '{PATH} | None' = None, *, verify_content: 'bool | None' = None, "
        "progress: 'Checking | None' = None) -> 'RunInputs'"
    ),
    "fovs": "(self) -> 'tuple[Fov, ...]'",
    "pixel_sizes": "(self, fov: 'Fov | str') -> 'dict[str, RecordedSize]'",
    "read_plane": (
        "(self, fov: 'Fov | str', z: 'int | None' = None, t: 'int' = 0, *, "
        "memory_limit: 'int' = 1073741824) -> 'np.ndarray'"
    ),
    # Spec ADR 0010 B2: no slice of a Z-stack is chosen for the caller.
    "read_image": "(self, fov: 'Fov | str', *, volume: 'bool' = False) -> 'LazyImage'",
    "plane_shape": "(self, fov: 'Fov | str') -> 'tuple[int, int]'",
    "read_window": (
        "(self, fov: 'Fov | str', *, t: 'int', z: 'int', "
        "bounds: 'tuple[int, int, int, int]', channels: 'Sequence[str]', level: 'int' = 0, "
        "memory_limit: 'int' = 1073741824) -> 'np.ndarray'"
    ),
    "window_reader": (
        "(self, fov: 'Fov | str', *, cache_bytes: 'int', "
        "memory_limit: 'int' = 1073741824) -> 'RunWindowReader'"
    ),
    "window_cache_plan": (
        "(self, fov: 'Fov | str', *, window: 'tuple[int, int]', margin: 'tuple[int, int]', "
        "channels: 'Sequence[str]') -> 'CachePlan'"
    ),
    "report_findings": "(self) -> 'ReportFindings'",  # what the report page asks to solve first
    "mask_types": "(self) -> 'tuple[str, ...]'",
    "read_mask": (
        "(self, fov: 'Fov | str', mask_type: 'str', z: 'int | None' = None, "
        "t: 'int | None' = None, *, memory_limit: 'int | None' = None) -> 'np.ndarray'"
    ),
    "mask_read_memory": "(self, fov: 'Fov | str', mask_type: 'str') -> 'int'",  # #359
    "read_mask_window": (
        "(self, fov: 'Fov | str', mask_type: 'str', *, t: 'int', z: 'int', "
        "bounds: 'tuple[int, int, int, int]', level: 'int' = 0, "
        "memory_limit: 'int' = 1073741824) -> 'np.ndarray'"
    ),
    "mask_window_plan": (
        "(self, fov: 'Fov | str', mask_type: 'str', *, "
        "bounds: 'tuple[int, int, int, int]', level: 'int' = 0, "
        "memory_limit: 'int' = 1073741824) -> 'WindowPlan'"
    ),
    # Spec ADR 0010 VC9: the mask of a whole Z-stack.
    "read_mask_volume": (
        "(self, fov: 'Fov | str', mask_type: 'str', *, t: 'int | None' = None, "
        "memory_limit: 'int' = 1073741824) -> 'np.ndarray'"
    ),
    # Spec ADR 0010 VC6: the statistics, guarded, and a copy with one image's rows for a worker.
    "histograms": (
        "(self, fovs: 'Iterable[Fov | str] | None' = None) -> 'tuple[PlaneRecord, ...]'"
    ),
    "image_qc": "(self, fovs: 'Iterable[Fov | str] | None' = None) -> 'tuple[QcRow, ...]'",
    "require_plane_statistics": "(self, fovs: 'Iterable[Fov | str]') -> 'None'",
    "for_image": "(self: 'Opened', fov: 'Fov | str') -> 'Opened'",
    # Spec ADR 0005 BM15: the opt-in H&E tissue mask helper (imported lazily, he-mask extra).
    "he_tissue_mask": (
        "(self, fov: 'Fov | str', *, output_mask_id: 'str', rule: 'str' = 'he_tissue_v3', "
        "route: 'str' = 'auto', memory_limit: 'int' = 1073741824, workers: 'int' = 1, "
        "inspection: 'str' = 'thumbnails') -> 'TissueMaskResult'"
    ),
    "preview_he_tissue_mask": (
        "(self, fov: 'Fov | str', *, rule: 'str' = 'he_tissue_v3', "
        "memory_limit: 'int' = 1073741824) -> 'TissueMaskPreview'"
    ),
    "description": "(self) -> 'Description'",
    "section_digests": "(self) -> 'dict[str, str]'",
    "images_without_header_channel_names": "(self) -> 'dict[str, tuple[int, ...]]'",
    "channel_index": "(self, fov: 'object', channel_id: 'str') -> 'int'",
    "references": "(self) -> 'dict[str, str | None]'",
    "mask_semantics": "(self) -> 'dict[str, MaskSemantics]'",
    "mask_check_status": "(self, mask_id: 'str', fov: 'object') -> 'str'",
    "require_checked": "(self, recorded: 'Mapping', mask_type: 'str') -> 'None'",
    "resolve_request": "(self, request: 'Request') -> 'ResolvedRequest'",
    "repeat_groups": "(self) -> 'RepeatGroups'",
    # Spec ADR 0010 VC10: a consumer's own guard of what its manifest declares.
    "check_consumer": (
        "(self, consumer: 'str', *, volume_support: 'str', mixed_volume_support: 'bool', "
        "requires_calibration: 'Sequence[str]') -> 'None'"
    ),
    # Owner, 24 December 2026: the same guard, its values read from the brick's own file.
    "check_consumer_file": "(self, package: 'str') -> 'Self'",
    # Owner, 24 December 2026: a brick's last check before it publishes.
    "read_objects": (
        "(self, selection: 'FovSelection', mask_id: 'str', t: 'int', z: 'int', *, "
        "memory_limit: 'int | None' = None) -> 'np.ndarray'"
    ),
    "objects_read_plan": "(self, selection: 'FovSelection', mask_id: 'str') -> 'ObjectsReadPlan'",
    "binary_to_instances": (
        "(self, fov: 'Fov | str', mask_id: 'str', *, output_mask_id: 'str', "
        "memory_limit: 'int | None' = None) -> 'MaskConversionResult'"
    ),
    "tissue_to_cores": (
        "(self, fov: 'Fov | str', mask_id: 'str', *, output_mask_id: 'str', "
        "smallest_core_mm2: 'float' = 0.05, memory_limit: 'int | None' = None) "
        "-> 'MaskConversionResult'"
    ),
    "classes_to_binary": (
        "(self, fov: 'Fov | str', mask_id: 'str', *, output_prefix: 'str', "
        "memory_limit: 'int | None' = None) -> 'MaskConversionResult'"
    ),
}
RUN_INPUTS_PROPERTIES = {"files", "projection"}

FIELDS = {
    RunInputs: [
        ("output_folder", "Path"),
        ("experiment_root", "Path"),
        ("masks_root", "Path | None"),
        ("manifest", "RunManifest"),
        ("_records", "tuple[PlaneRecord, ...]"),  # internal since ADR 0010 VC6: histograms()
        ("manifest_sha256", "str | None"),  # review ar, B2: additive, defaults to None
        ("_only", "str | None"),  # internal: the one image of a for_image() copy
        ("content_verified", "bool"),  # #615: additive, defaults to False
    ],
    Fov: [
        ("key", "tuple[str, str, str, str]"),
        ("relative_path", "str"),
        ("plane_ids", "tuple[str, ...]"),
        ("axes", "str"),
        ("roles", "tuple[str | None, ...]"),
        ("axes_from", "str"),
        ("channel_names", "tuple[str | None, ...]"),
        ("dtype", "str"),
        ("significant_bits", "int | None"),
        ("z_count", "int"),
        ("t_count", "int"),
        ("c_count", "int"),
        ("repeat_group", "str | None"),
        ("condition_id", "str | None"),
        ("technical_repeat_id", "str | None"),
        ("channel_ids", "tuple[str, ...] | None"),
        ("image_type", "str | None"),
    ],
    Request: [
        ("channel_ids", "tuple[str, ...]"),
        ("masks", "tuple[MaskRequest, ...]"),
        ("planes", "str"),
        ("capabilities", "Capabilities"),
        ("device", "str"),
        ("fov_subset", "tuple[FovKey, ...] | None"),
        ("z_indices", "tuple[int, ...] | None"),
    ],
    MaskRequest: [("mask_id", "str"), ("role", "str"), ("binary_mask_policy", "str | None")],
    Capabilities: [
        ("rgb_support", "bool"),
        ("volume_support", "bool"),
        ("parent_labels_support", "bool"),
    ],
    ResolvedRequest: [
        ("selections", "tuple[FovSelection, ...]"),
        ("refusals", "tuple[Refusal, ...]"),
        ("coverage", "tuple[RepeatCoverage, ...]"),
        ("provenance", "Provenance"),
    ],
    FovSelection: [
        ("key", "tuple[str, str, str, str]"),
        ("relative_path", "str"),
        ("repeat_group", "str"),
        ("condition_id", "str"),
        ("technical_repeat_id", "str"),
        ("image_type", "str"),
        ("channel_ids", "tuple[str, ...]"),
        ("channel_indices", "tuple[int, ...]"),
        ("masks", "tuple[MaskSelection, ...]"),
        ("planes", "tuple[PlaneSelection, ...]"),
    ],
    MaskSelection: [
        ("mask_id", "str"),
        ("source_type", "str"),
        ("representation", "str"),
        ("role", "str"),
        ("check_status", "str"),
        ("conversion", "str | None"),
    ],
    PlaneSelection: [("t", "int"), ("z", "tuple[int, ...]")],
    ObjectsReadPlan: [
        ("shape", "tuple[int, int]"),
        ("stored_dtype", "np.dtype"),
        ("dtype", "np.dtype"),
        ("conversion", "str | None"),
        ("stored_bytes", "int"),
        ("result_bytes", "int"),
        ("conversion_bytes", "int"),
        ("memory_estimate", "int"),
        ("read_bytes", "int"),
    ],
    Provenance: [
        ("resolver_version", "int"),
        ("description_sha256", "str"),
        ("section_digests", "tuple[tuple[str, str], ...]"),
        ("request", "Request"),
        ("mask_conversions", "tuple[MaskConversion, ...]"),
        ("fov_scope", "FovScope | None"),
    ],
    MaskConversion: [
        ("mask_id", "str"),
        ("conversion", "str"),
        ("connectivity", "int | None"),
        ("labeller", "str | None"),
    ],
    Refusal: [
        ("code", "str"),
        ("subject", "str"),
        ("message", "str"),
        ("files", "tuple[str, ...]"),
    ],
    RepeatCoverage: [
        ("repeat_group", "str"),
        ("subject", "str"),
        ("status", "str"),
        ("present", "int"),
        ("total", "int"),
    ],
    CleanRun: [
        ("experiment", "Path"),
        ("output", "Path"),
        ("masks", "Path | None"),
        ("result", "RunResult"),
        ("description", "Description"),
    ],
}

HELPERS = {
    make_described_run: (
        f"(folder: '{PATH}', description: 'Description | bytes | str', *, "
        "masks: 'tuple[str, ...]' = (), mask_images: 'Iterable[str] | None' = None, "
        "mask_step: 'bool' = True) -> 'CleanRun'"
    ),
    make_clean_run: (
        f"(folder: '{PATH}', *, axes: 'str' = 'CYX', shape: 'tuple[int, ...]' = (2, 16, 20), "
        "mask_types: 'tuple[str, ...] | Mapping[str, str]' = (), "
        "pixel_size: 'float | None' = 0.5, "
        "design: 'bool' = False, seed: 'int' = 0, "
        "description: 'Description | bytes | str | None' = None) -> 'CleanRun'"
    ),
    described_images: "(description: 'Description') -> 'tuple[str, ...]'",
}


def test_run_inputs_has_exactly_the_public_methods_bricks_use():
    public = {name for name in dir(RunInputs) if not name.startswith("_")}
    fields = {f.name for f in dataclasses.fields(RunInputs)}
    assert public - fields == set(RUN_INPUTS_METHODS) | RUN_INPUTS_PROPERTIES
    for name in RUN_INPUTS_PROPERTIES:
        assert isinstance(inspect.getattr_static(RunInputs, name), property), name
    assert isinstance(inspect.getattr_static(RunInputs, "open"), classmethod)


@pytest.mark.parametrize("name", sorted(RUN_INPUTS_METHODS))
def test_run_inputs_method_signatures_are_pinned(name):
    assert str(inspect.signature(getattr(RunInputs, name))) == RUN_INPUTS_METHODS[name]


def test_the_run_wide_image_type_is_gone():
    # PP-1: the image type is each unit's declaration, on Fov and FovSelection only.
    assert not hasattr(RunInputs, "image_type")
    assert IMAGE_TYPES == ("channels", "rgb")


@pytest.mark.parametrize("cls", list(FIELDS), ids=lambda cls: cls.__name__)
def test_record_fields_and_types_are_pinned(cls):
    assert [(f.name, f.type) for f in dataclasses.fields(cls)] == FIELDS[cls]
    assert cls.__dataclass_params__.frozen


@pytest.mark.parametrize("helper", list(HELPERS), ids=lambda helper: helper.__name__)
def test_test_run_helper_signatures_are_pinned(helper):
    assert str(inspect.signature(helper)) == HELPERS[helper]


def test_the_resolver_names_are_exported_and_versioned():
    assert package.RESOLVER_VERSION == 5  # the images and Z planes covered (Spec ADR 0010)
    assert package.PARENT_LABELS_AS_AREA == "parent_labels_as_area"
    assert COVERAGE == ("full", "partial", "unavailable")
    for cls in [*FIELDS, Fov]:
        if cls is not CleanRun:
            assert getattr(package, cls.__name__) is cls, cls.__name__
    for name in (
        "ChannelNotFoundError",
        "DescriptionRequiredError",
        "MaskNotInstancesError",
        "MaskContradictsRepresentationError",
        "MaskUncheckedError",
        "RgbNotSupportedError",
        "VolumeNotSupportedError",
        "FovNotInRunError",
        "ZIndexNotInImageError",
        "RunInputsError",
        "RunStoppedError",
        "RunReportUnreadableError",
    ):
        assert name in package.__all__, name


ADR_0005_SIGNATURES = {
    "morphobricks_preprocessing.masks.binary.label_binary": (
        "(mask: 'np.ndarray', *, name: 'str' = 'the mask') -> 'np.ndarray'"
    ),
    "morphobricks_preprocessing.masks.check_object_set": (
        "(value: 'object', *, name: 'str') -> 'None'"
    ),
    "morphobricks_preprocessing.mask_rules.refuse_not_instances": (
        "(subject: 'str', *, declared: 'str | None' = None, value: 'object' = None) "
        "-> 'MaskNotInstancesError'"
    ),
    "morphobricks_preprocessing.mask_rules.refuse_binary_values": (
        "(path: 'str', *, values: 'Iterable[int] | None' = None, dtype: 'object' = None) "
        "-> 'MaskContradictsRepresentationError'"
    ),
    "morphobricks_preprocessing.mask_rules.check_binary_values": (
        "(values: 'Iterable[int]', *, dtype: 'object', path: 'str') -> 'None'"
    ),
    "morphobricks_preprocessing.mask_conversion.check_class_image": (
        "(pixels: 'np.ndarray', *, mask_id: 'str', path: 'str') -> 'None'"
    ),
    "morphobricks_preprocessing.mask_lineage.content_sha256": (
        "(pixels: 'np.ndarray', *, axes: 'str') -> 'str'"
    ),
    "morphobricks_preprocessing.run_inputs_request.volume_refusals": (
        "(request: 'Request', z_counts: 'Mapping[str, int]') -> 'tuple[Refusal, ...]'"
    ),
}


@pytest.mark.parametrize("dotted", sorted(ADR_0005_SIGNATURES))
def test_the_adr_0005_helpers_are_pinned(dotted):
    # Spec ADR 0005 step 2: the names other bricks import, with their signatures.
    import importlib

    module, name = dotted.rsplit(".", 1)
    function = getattr(importlib.import_module(module), name)
    assert str(inspect.signature(function)) == ADR_0005_SIGNATURES[dotted]


def test_the_adr_0005_names_are_exported():
    from morphobricks_preprocessing import masks
    from morphobricks_preprocessing.masks import binary

    assert package.label_binary is binary.label_binary and "label_binary" in package.__all__
    assert package.check_object_set is masks.check_object_set
    assert "check_object_set" in masks.__all__
    assert binary.CONNECTIVITY == 8
    assert binary.STRUCTURE.shape == (3, 3) and binary.STRUCTURE.all()
    assert issubclass(package.MaskContradictsRepresentationError, ValueError)
    assert package.MaskContradictsRepresentationError.code == "R_MASK_CONTRADICTS_REPRESENTATION"


def test_the_run_workers_are_a_run_mode_option():
    # Issue #107: how many images a run reads at once is a RunMode option, not a parameter
    # of run_experiment (its parameters are unchanged), and RunResult reports it.
    from morphobricks_preprocessing.run import RunMode, RunResult, run_experiment

    assert [(f.name, f.type, f.default) for f in dataclasses.fields(RunMode)] == [
        ("name", "str", "restart"),
        ("verify_content", "bool | None", None),
        ("lab_links", "LabLinks | None", None),
        # None: the default of every route, Auto memory-capped (owner decision of 7 Dec 2026)
        ("workers", "int | Literal['auto'] | None", None),
        ("max_ram", "int | None", None),
        ("checking", "Callable[[str, int, int, str], None] | None", None),
        ("memo", "ContentMemo | None", None),  # one notebook press's SHA-256s (v0.9.1)
        ("expected", "ExpectedSources | None", None),  # Register's segmented images (bc B2)
        ("recorded_manifest", "str | None", None),  # the earlier run resolved against (br B3)
        ("consumer", "ConsumerRequest | None", None),  # the user's pick (Spec ADR 0009, C1)
        ("keep_z_stacks", "bool | None", None),  # the 3-D stacks kept (Spec ADR 0010, VZ32)
        ("page", "bool", True),  # False: no report page, for the small run of one image
        ("reads", "ImageReads | None", None),  # what was already read of that image
        # From which size the report page names something; None: as recorded (26 Dec 2026)
        ("report_limits", "ReportLimits | None", None),
        ("image_bank", "bool", False),  # a second copy of the images, off by default (1 Jan 2027)
    ]
    assert package.RunMode is RunMode
    parameters = inspect.signature(run_experiment).parameters
    assert "workers" not in parameters and "max_ram" not in parameters
    assert len(parameters) == 14
    result = {f.name: (f.type, f.default) for f in dataclasses.fields(RunResult)}
    assert result["workers"] == ("int", 1)


def test_the_conversion_results_are_pinned():
    # Spec ADR 0005 step 2b (BM12): what the conversion helpers return.
    assert package.MaskConversionResult.__module__ == "morphobricks_preprocessing.mask_conversion"
    fields = [(f.name, f.type) for f in dataclasses.fields(package.MaskConversionResult)]
    assert fields == [
        ("operation", "str"),
        ("image", "str"),
        ("mask_id", "str"),
        ("source_path", "str"),
        ("representation", "str"),
        ("outputs", "tuple[ConvertedMask, ...]"),
        ("note", "str"),
    ]
    fields = [(f.name, f.type) for f in dataclasses.fields(package.ConvertedMask)]
    assert fields == [
        ("mask_id", "str"),
        ("path", "str"),
        ("class_value", "int | None"),
        ("line", "str"),
        ("published", "bool"),
    ]
    assert "MaskConversionResult" in package.__all__ and "ConvertedMask" in package.__all__


def test_histogram_metrics_is_importable_from_the_root():
    """The root re-exports the one Otsu implementation CellPatcher imports (ADR 0014 S8)."""
    from morphobricks_preprocessing import histogram_metrics
    from morphobricks_preprocessing.image_qc import histogram_metrics as home

    assert histogram_metrics is home
    assert "histogram_metrics" in package.__all__


INSPECTION_RENDER_SIGNATURES = {
    "thumbnail_grid": "(source_shape: 'tuple[int, int]') -> 'Grid'",
    "thumbnail_windows": (
        "(source_shape: 'tuple[int, int]', *, side: 'int' = 4096) -> 'tuple[Bounds, ...]'"
    ),
    "reduce_windows": (
        "(source_shape: 'tuple[int, int]', windows: 'Iterable[tuple[Bounds, np.ndarray]]', *, "
        "axes: 'str | None' = None, undefined: 'str' = 'refuse') -> 'tuple[Reduced, ...]'"
    ),
    "reduce_array": (
        "(pixels: 'np.ndarray', *, axes: 'str | None' = None, undefined: 'str' = 'refuse') "
        "-> 'tuple[Reduced, ...]'"
    ),
    "read_reduced": (
        "(read: 'Callable[[Bounds], np.ndarray]', source_shape: 'tuple[int, int]', *, "
        "axes: 'str | None' = None, undefined: 'str' = 'refuse', side: 'int' = 4096) "
        "-> 'tuple[Reduced, ...]'"
    ),
    "reduce_class_windows": (
        "(source_shape: 'tuple[int, int]', windows: 'Iterable[tuple[Bounds, np.ndarray]]', *, "
        "classes: 'Sequence[int]') -> 'ReducedClasses'"
    ),
    "reduce_class_array": (
        "(pixels: 'np.ndarray', *, classes: 'Sequence[int]') -> 'ReducedClasses'"
    ),
    "display_limits": "(values: 'np.ndarray') -> 'tuple[float, float]'",
    "colour_map": (
        "(reduced: 'Reduced', colour_scale: 'str', limits: 'tuple[float, float] | None' = None) "
        "-> 'tuple[np.ndarray, tuple[float, float] | None]'"
    ),
    "render_channel": (
        "(reduced: 'Reduced', colour_scale: 'str', limits: 'tuple[float, float] | None' = None) "
        "-> 'Thumbnail'"
    ),
    "render_overlay": (
        "(reduced: 'Reduced', regions: 'Sequence[Reduced]', colour_scale: 'str', "
        "limits: 'tuple[float, float] | None' = None) -> 'Thumbnail'"
    ),
    "class_colour": "(index: 'int') -> 'tuple[int, int, int]'",
    "render_classes": "(reduced: 'ReducedClasses') -> 'Thumbnail'",
    "png_bytes": "(pixels: 'np.ndarray') -> 'bytes'",
}

INSPECTION_RENDER_FIELDS = {
    "Grid": [("source_shape", "tuple[int, int]"), ("factor", "int"), ("shape", "tuple[int, int]")],
    "Reduced": [
        ("values", "np.ndarray"),
        ("grid", "Grid"),
        ("dtype", "str"),
        ("defined", "np.ndarray | None"),
    ],
    "ReducedClasses": [
        ("indices", "np.ndarray"),
        ("grid", "Grid"),
        ("classes", "tuple[int, ...]"),
    ],
    "Thumbnail": [
        ("png", "bytes"),
        ("colour_scale", "str"),
        ("limits", "tuple[float, float] | None"),
        ("grid", "Grid"),
        ("regions", "int"),
        ("undefined", "int"),
        ("classes", "tuple[int, ...] | None"),
    ],
}


@pytest.mark.parametrize("name", sorted(INSPECTION_RENDER_SIGNATURES))
def test_the_inspection_render_functions_are_pinned(name):
    # Spec ADR 0015 I1c: every brick renders its inspection thumbnails through these names.
    from morphobricks_preprocessing import inspection_render

    function = getattr(inspection_render, name)
    assert str(inspect.signature(function)) == INSPECTION_RENDER_SIGNATURES[name]
    assert name in inspection_render.__all__


def test_the_inspection_render_records_and_constants_are_pinned():
    from morphobricks_preprocessing import inspection_render as render

    for name, fields in INSPECTION_RENDER_FIELDS.items():
        cls = getattr(render, name)
        assert [(f.name, f.type) for f in dataclasses.fields(cls)] == fields, name
        assert cls.__dataclass_params__.frozen
    assert (render.MAX_SIDE, render.WINDOW_SIDE, render.ZLIB_LEVEL) == (1024, 4096, 3)
    assert render.COLOUR_SCALES == ("measured", "display_only")
    assert render.AXES == ("CYX", "YXC")
    assert render.UNDEFINED_MODES == ("refuse", "nan")
    assert render.UNDEFINED_COLOUR == (255, 0, 255)
    assert render.MAX_CLASSES == 256
    assert (render.CLASS_HUE_STEP, render.CLASS_SATURATION, render.CLASS_VALUE) == (
        0.618033988749895,
        0.65,
        0.9,
    )
    assert (render.OVERLAY_OPACITY, render.OUTLINE_COVERAGE, render.FLAT_GREY) == (0.4, 0.5, 128)
    assert (render.LOW_PERCENTILE, render.HIGH_PERCENTILE) == (0.5, 99.5)
    assert len(render.OVERLAY_PALETTE) == 7
    assert issubclass(render.RenderError, ValueError)
