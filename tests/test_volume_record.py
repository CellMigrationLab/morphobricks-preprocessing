"""Spec ADR 0010: what a version 7 manifest records of planes and volumes (VC1-VC5), as data.

No run publishes a volume yet (the run refuses every Z-stack, ``z_stack_not_supported``), so a
volume is tested here as a manifest entry: the sizes from its shape and roles (VC2), the checks
field against field (VC3), the pixel size codec (VC4), the derived ``checks`` (VC5), the state
of the tables (VC1) and ``z_handling`` (VZ32). Real runs: ``test_volume_record_runs.py``.
"""

from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from morphobricks_preprocessing import FileEntry
from morphobricks_preprocessing.manifest_checks import CheckedImage, compute_checks
from morphobricks_preprocessing.manifest_files import file_dict, file_from_data
from morphobricks_preprocessing.manifest_volume import (
    acquisition,
    artifacts_state,
    check_run_record,
    z_handling,
)
from morphobricks_preprocessing.recorded_sizes import RecordedSize, sizes_to_data
from volume_tree import size

UM = "micrometer"
PATH = "ctrl/rep1/a.tif"
XY = (RecordedSize("X", 0.1, UM, "header"), RecordedSize("Y", 0.15, UM, "header"))
UNKNOWN_Z, UNKNOWN_T = RecordedSize("Z"), RecordedSize("T")
DONE, NOT_DONE = {"state": "computed"}, {"state": "not_computed", "reason": "all_volumes"}


def made(shape=(5, 6, 8), roles=("Z", "Y", "X"), z=UNKNOWN_Z, **changes):
    """Return one image's entry; by default five slices whose z-step nothing gives."""
    values = {
        "relative_path": PATH,
        "size": 10,
        "mtime_ns": 1,
        "labels": ("ctrl", "rep1", "single"),
        "axes": "".join(roles),
        "plane_count": 0,
        "roles": roles,
        "axes_from": "header",
        "pixel_sizes": (*XY, z, UNKNOWN_T),
        "position_id": "a",
        "channel_ids": ("DNA",),
        "shape": shape,
        **changes,
    }
    return FileEntry(**values).with_acquisition()


@pytest.mark.parametrize(
    ("shape", "roles", "counts", "kind"),
    [
        ((5, 6, 8), "ZYX", (5, 1, 1, 5, 0), ("volume", "not_computed_volume")),
        ((4, 5, 2, 6, 8), "TZCYX", (5, 4, 2, 20, 0), ("volume", "not_computed_volume")),
        ((10, 1, 6, 8), "TZYX", (1, 10, 1, 10, 10), ("plane", "computed")),
        ((3, 6, 8), "CYX", (1, 1, 3, 1, 1), ("plane", "computed")),
        ((6, 8), "YX", (1, 1, 1, 1, 1), ("plane", "computed")),
    ],
)
def test_vc2_the_sizes_come_from_the_shape_and_the_roles(shape, roles, counts, kind):
    ids = tuple(f"ch{i}" for i in range(counts[2]))
    data = file_dict(made(shape, tuple(roles), channel_ids=ids))
    keys = ("z_count", "t_count", "c_count", "plane_count", "statistics_rows")
    assert tuple(data[key] for key in keys) == counts
    assert file_from_data(data).rows_expected == counts[-1]  # none in the table for a volume
    assert (data["image_kind"], data["plane_statistics"]) == kind
    assert data["shape"] == list(shape)
    assert file_from_data(data) == made(shape, tuple(roles), channel_ids=ids)


@pytest.mark.parametrize("shape", [(5, 6), (5, 0, 8), (5, True, 8), (5, 6.0, 8), None, "568"])
def test_vc2_a_shape_that_is_not_one_positive_number_per_axis_is_refused(shape):
    with pytest.raises(ValueError, match="one positive whole number per axis"):
        acquisition(shape, ("Z", "Y", "X"))


@pytest.mark.parametrize(
    "change",
    [
        {"z_count": 4},
        {"z_count": True},
        {"z_count": 5.0},
        {"t_count": 0},
        {"c_count": 2},
        {"image_kind": "plane"},
        {"plane_statistics": "computed"},
        {"plane_count": 1},
        {"statistics_rows": 5},
        {"shape": [4, 6, 8]},
    ],
)
def test_p88_an_entry_that_contradicts_its_shape_is_refused(change):
    data = {**file_dict(made()), **change}
    with pytest.raises(ValueError, match="its shape and roles give"):
        file_from_data(data)
    changes = {k: tuple(v) if k == "shape" else v for k, v in change.items()}
    with pytest.raises(ValueError, match="its shape and roles give"):
        file_dict(replace(made(), **changes))  # never written either


def test_vc2_the_channels_of_the_shape_are_the_recorded_channel_ids():
    roles, two = ("C", "Y", "X"), ("DNA", "ACTIN")
    data = file_dict(made((2, 6, 8), roles, RecordedSize("Z"), channel_ids=two))
    false = {**data, "shape": [3, 6, 8], "c_count": 3}  # consistent, but not this image
    with pytest.raises(ValueError, match=r"has 3 channels .* 2 channel IDs \(DNA, ACTIN\)"):
        file_from_data(false)
    with pytest.raises(ValueError, match="has 3 channels"):
        file_dict(made((3, 6, 8), roles, RecordedSize("Z"), channel_ids=two))


@pytest.mark.parametrize("key", ["shape", "z_count", "image_kind", "statistics_rows"])
def test_p68_an_entry_without_a_version_7_field_is_incomplete(key):
    data = file_dict(made())
    del data[key]
    with pytest.raises(KeyError, match=key):
        file_from_data(data)


@pytest.mark.parametrize(
    ("z", "source", "reason"),
    [
        (RecordedSize("Z", 0.7, UM, "header"), "header", None),  # P59
        (RecordedSize("Z"), "unknown", "W_AXIS_UNCALIBRATED"),  # P60a
        (RecordedSize("Z", source="pixels"), "pixels", "W_AXIS_UNCALIBRATED"),  # P60b
        (RecordedSize("Z", 0.5, UM, "stated"), "stated", None),  # P60c
        (RecordedSize("Z", 1.0, UM, "header"), "header", None),  # P87: a real 1.0 is a size
    ],
)
def test_p59_p60_p87_the_z_step_of_a_volume_is_recorded_never_guessed(z, source, reason):
    data = file_dict(made(z=z))
    expected = {"role": "Z", "value": z.value, "unit": z.unit, "source": source, "reason": reason}
    assert size(data, "Z") == expected
    read = file_from_data(data)
    assert read.pixel_sizes == made(z=z).pixel_sizes  # in memory as before: None, not "unknown"
    view = read.sizes_by_role()["Z"]
    assert (view.source, view.reason) == (source, reason)


def test_p67_the_z_of_a_plane_image_never_has_a_reason():
    data = file_dict(made((1, 6, 8)))
    assert (size(data, "Z")["source"], size(data, "Z")["reason"]) == ("unknown", None)


@pytest.mark.parametrize(
    ("role", "change", "match"),
    [
        ("Z", {"unit": "second"}, "length unit"),  # P86
        ("X", {"unit": "second"}, "length unit"),
        ("X", {"unit": "furlong"}, "length unit"),
        ("X", {"value": 0}, "length unit"),
        ("X", {"value": float("nan")}, "length unit"),
        ("X", {"value": True}, "length unit"),
        ("X", {"source": None}, "unknown source"),  # the older codec's null
        ("X", {"source": "guessed"}, "unknown source"),
        ("X", {"source": "unknown"}, "has a value or a unit"),
        ("X", {"reason": "W_AXIS_UNCALIBRATED"}, "must have the reason None"),
        ("Z", {"value": None, "unit": None, "source": "unknown", "reason": None}, "must have"),
        ("T", {"value": 2.0, "unit": "second", "source": "header"}, "does not have"),
        ("X", {"extra": 1}, "does not hold exactly"),
    ],
)
def test_p86_each_pixel_size_is_exactly_one_row_of_the_codec(role, change, match):
    data = file_dict(made(z=RecordedSize("Z", 0.7, UM, "header")))
    size(data, role).update(change)
    with pytest.raises(ValueError, match=match):
        file_from_data(data)


@pytest.mark.parametrize(
    ("step", "match"),
    [
        (RecordedSize("T", 2.0, UM, "header"), "time unit"),
        (RecordedSize("T", 2.0, "second", "stated"), "never stated"),
        (RecordedSize("T", source="pixels"), "never stated"),
    ],
)
def test_vc4_a_time_step_is_a_time_from_the_header(step, match):
    good = made((4, 6, 8), ("T", "Y", "X"))
    second = RecordedSize("T", 2.0, "second", "header")
    data = file_dict(replace(good, pixel_sizes=(*good.pixel_sizes[:3], second)))
    assert size(data, "T")["reason"] is None
    with pytest.raises(ValueError, match=match):
        file_dict(replace(good, pixel_sizes=(*good.pixel_sizes[:3], step)))


@pytest.mark.parametrize("sizes", [None, [], [{"role": "X"}], "XYZT"])
def test_vc4_one_size_per_role_in_order(sizes):
    data = {**file_dict(made()), "pixel_sizes": sizes}
    with pytest.raises(ValueError, match="one size per role"):
        file_from_data(data)


def test_p97_the_conversion_record_keeps_its_own_codec():
    # VC4: no "unknown" and no "reason" outside the run manifest.
    view = file_from_data(file_dict(made())).sizes_by_role()
    assert view["Z"].reason == "W_AXIS_UNCALIBRATED"
    assert sizes_to_data(made().pixel_sizes)[2] == {
        "role": "Z",
        "value": None,
        "unit": None,
        "source": None,
    }


# VC5 ---------------------------------------------------------------------------------------


def image(name, z=1, sizes=None, condition="c1", repeat="r1", unit="u1"):
    known = (*XY, RecordedSize("Z", 0.7, UM, "header"), UNKNOWN_T)
    key = ("ctrl", "rep1", "single", name)
    return CheckedImage(key, f"{name}.tif", z, sizes or known, (condition, repeat, unit))


NOTHING = tuple(RecordedSize(role) for role in "XYZT")


def test_p60e_one_warning_for_the_run_naming_each_image_once():
    found = compute_checks([image("b", z=5, sizes=NOTHING), image("a", sizes=NOTHING)])
    (warning,) = [c for c in found if c["code"] == "W_AXIS_UNCALIBRATED"]
    assert warning["axis"] is None and warning["places"] == []
    assert warning["counts"] == {"x": 2, "y": 2, "z": 1}  # never z on a plane image
    assert warning["images"] == [
        {"fov_key": ["ctrl", "rep1", "single", "a"], "path": "a.tif", "z_count": 1, "source": None},
        {"fov_key": ["ctrl", "rep1", "single", "b"], "path": "b.tif", "z_count": 5, "source": None},
    ]


def test_vc5_a_calibrated_run_of_one_kind_has_no_warning():
    assert compute_checks([image("a"), image("b")]) == []
    assert compute_checks([image("a", z=3), image("b", z=5)]) == []


def test_p61_a_mixed_run_names_every_place_that_holds_both():
    images = [
        image("a", z=5),
        image("b"),  # the same imaging unit
        image("c", condition="c2", repeat="r2", unit="u2"),
    ]
    (mixed,) = compute_checks(images)
    assert mixed["code"] == "W_MIXED_PLANES_AND_VOLUMES" and mixed["axis"] is None
    assert mixed["counts"] == {"planes": 2, "volumes": 1}
    assert [i["path"] for i in mixed["images"]] == ["a.tif", "b.tif", "c.tif"]
    assert mixed["places"] == [
        {"level": "condition", "key": ["c1"]},
        {"level": "biological_repeat", "key": ["r1"]},
        {"level": "imaging_unit", "key": ["c1", "r1", "u1"]},
        {"level": "run", "key": []},
    ]


def test_p61_the_places_are_in_the_order_of_their_ids():
    second = {"condition": "c2", "repeat": "r2", "unit": "u2"}
    images = [image("a", z=5, **second), image("b", **second), image("c", z=5), image("d")]
    (mixed,) = compute_checks(images)
    assert [tuple(p["key"]) for p in mixed["places"]] == [
        *(("c1",), ("c2",)),
        *(("r1",), ("r2",)),
        *(("c1", "r1", "u1"), ("c2", "r2", "u2")),
        (),
    ]


# VC1, VZ32 ---------------------------------------------------------------------------------


def test_vc1_the_tables_are_not_computed_only_when_every_image_is_a_volume():
    assert artifacts_state(["plane", "volume"]) == artifacts_state(["plane"]) == DONE
    assert artifacts_state(["volume", "volume"]) == NOT_DONE


def test_vz32_z_handling_says_kept_projected_or_nothing_to_choose():
    assert z_handling(["plane"], None) is None
    assert z_handling(["plane", "volume"], None) == "kept"
    assert z_handling(["plane"], "max") == {"projected": "max"}


FULL, EMPTY = ("a" * 64, "b" * 64, {"file": "image_qc.csv"}), (None, None, None)


@pytest.mark.parametrize(
    ("shape", "recorded", "projection", "tables", "match"),
    [
        ((1, 6, 8), (NOT_DONE, None), None, EMPTY, "statistics_artifacts is"),
        ((1, 6, 8), (DONE, "kept"), None, FULL, "z_handling is"),
        ((1, 6, 8), (DONE, None), {"method": "max"}, FULL, "z_handling is"),
        ((1, 6, 8), (DONE, None), None, EMPTY, "must be recorded"),
        ((1, 6, 8), (DONE, None), None, (*FULL[:2], None), "must be recorded"),
        ((5, 6, 8), (NOT_DONE, "kept"), None, FULL, "must be null"),
        ((5, 6, 8), (NOT_DONE, "kept"), None, (None, None, FULL[2]), "must be null"),
        ((5, 6, 8), (NOT_DONE, None), None, EMPTY, "z_handling is"),
        ((5, 6, 8), (NOT_DONE, {"projected": "max"}), {"method": "max"}, EMPTY, "is a Z-stack"),
    ],
)
def test_vc3_the_run_record_agrees_with_its_images(shape, recorded, projection, tables, match):
    with pytest.raises(ValueError, match=match):
        check_run_record([made(shape)], recorded, projection, tables)


def test_vc3_the_two_consistent_run_records_are_accepted():
    check_run_record([made((1, 6, 8))], (DONE, None), None, FULL)
    check_run_record([made((1, 6, 8))], (DONE, {"projected": "max"}), {"method": "max"}, FULL)
    check_run_record([made()], (NOT_DONE, "kept"), None, EMPTY)


def test_the_data_of_an_entry_is_never_repaired():
    data = file_dict(made())
    before = copy.deepcopy(data)
    file_from_data(data)
    assert data == before
