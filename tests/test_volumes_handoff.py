"""Spec ADR 0010: the hand-off of volumes (P62-P65, P73, P75, P78-P83, P100, VC6, VC8, VC9).

The hand-off is the one Z gate (VZ1). The resolver (contract version 5) never expands Z into
planes implicitly: a ``plane`` request without ``z_indices`` on a volume is
``A_VOLUME_NOT_SUPPORTED`` (rule (b)), explicit ``z_indices`` are served and recorded in
``fov_scope`` and its ``scope_digest``, an index an image lacks is ``A_Z_INDEX_NOT_IN_IMAGE``.
Statistics of a volume are ``VOLUME_STATISTICS_NOT_COMPUTED``; direct reads choose no plane;
``read_mask_volume`` is the one whole-volume mask read; ``read_objects`` stays in its selection.
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.run_inputs import RunInputs, RunInputsError
from morphobricks_preprocessing.run_inputs_consumer import (
    ConsumerDimensionsNotAllowedError,
    capabilities_for,
)
from morphobricks_preprocessing.run_inputs_request import (
    Capabilities,
    MaskRequest,
    Request,
    z_index_refusals,
)
from morphobricks_preprocessing.run_inputs_statistics import (
    VolumeStatisticsNotComputedError,
    refuse_volume_statistics,
)
from volume_tree import TZYX, published, stack, volumes, write_ome

VOLUME_ON = Capabilities(volume_support=True)


@pytest.fixture(scope="module")
def volume_run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("volumes")
    root, out = tmp / "exp", tmp / "out"
    volumes(root)
    published(root, out)
    return RunInputs.open(out)


@pytest.fixture(scope="module")
def mixed_run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("mixed")
    root, out = tmp / "exp", tmp / "out"
    volumes(root, count=1)
    write_ome(root / "drug/rep1/p0.ome.tif", stack(z=1, start=7)[0], "YX")
    published(root, out, missing_as_singleton=True)
    return RunInputs.open(out)


def _codes(resolved):
    return [(r.code, r.subject, r.files) for r in resolved.refusals]


# P62: the resolver on a run of volumes ---------------------------------------------------------


@pytest.mark.parametrize("capabilities", [Capabilities(), VOLUME_ON], ids=["without", "with"])
def test_p62ab_a_plane_request_without_z_indices_is_refused_per_volume(volume_run, capabilities):
    resolved = volume_run.resolve_request(Request(capabilities=capabilities))
    assert _codes(resolved) == [
        ("A_VOLUME_NOT_SUPPORTED", "plane", ("ctrl/rep1/s0.ome.tif",)),
        ("A_VOLUME_NOT_SUPPORTED", "plane", ("ctrl/rep1/s1.ome.tif",)),
    ]
    assert resolved.selections == () and "never expanded" in resolved.refusals[0].message
    assert resolved.provenance.fov_scope["z_indices"] is None


def test_p62cd_a_volume_request_needs_volume_support(volume_run):
    refused = volume_run.resolve_request(Request(planes="volume"))
    assert _codes(refused) == [("A_VOLUME_NOT_SUPPORTED", "volume", ())]
    served = volume_run.resolve_request(Request(planes="volume", capabilities=VOLUME_ON))
    assert [s.planes for s in served.selections][0][0].z == (0, 1, 2, 3, 4)


def test_p62e_explicit_z_indices_are_served_and_recorded(volume_run):
    resolved = volume_run.resolve_request(Request(z_indices=(0, 2)))
    assert not resolved.refused
    assert [(p.t, p.z) for p in resolved.selections[0].planes] == [(0, (0,)), (0, (2,))]
    scope = resolved.provenance.fov_scope
    assert scope["z_indices"] == [0, 2] and list(scope)[-2:] == ["z_indices", "scope_digest"]
    one = volume_run.resolve_request(Request(z_indices=(0,))).provenance.fov_scope
    none = volume_run.resolve_request(Request()).provenance.fov_scope
    assert len({scope["scope_digest"], one["scope_digest"], none["scope_digest"]}) == 3  # P100


def test_p62f_an_index_the_image_lacks_is_refused_per_position(volume_run):
    resolved = volume_run.resolve_request(Request(z_indices=(5,)))
    assert [r.code for r in resolved.refusals] == ["A_Z_INDEX_NOT_IN_IMAGE"] * 2
    assert resolved.refusals[0].message == (
        "ctrl/rep1/s0.ome.tif has 5 Z plane(s) (0 to 4); the request names Z 5, which it does "
        "not have. Nothing was selected or read. Name Z indices every covered image has, or "
        "narrow the request with fov_subset (A_Z_INDEX_NOT_IN_IMAGE)."
    )
    assert resolved.selections == ()
    assert z_index_refusals((5,), {"b": 3, "a": 7}) == z_index_refusals((5,), {"b": 3})


@pytest.mark.parametrize(
    "request_",
    [
        lambda: Request(planes="volume", z_indices=(1,)),
        lambda: Request(z_indices=()),
        lambda: Request(z_indices=(2, 0)),
        lambda: Request(z_indices=(True,)),  # P79
        lambda: Request(z_indices=(1.0,)),
        lambda: Request(z_indices=(-1,)),
        lambda: Request(z_indices=(1, 1)),
        lambda: Request(z_indices=[1]),
        lambda: Request(z_indices=(np.int64(1),)),
    ],
)
def test_p62g_p79_a_malformed_z_indices_is_a_value_error(volume_run, request_):
    with pytest.raises(ValueError, match="z_indices"):
        volume_run.resolve_request(request_())


def test_p62h_direct_reads_choose_no_plane_of_a_volume(volume_run):
    fov = volume_run.fovs()[0]
    with pytest.raises(RunInputsError, match="5 Z planes"):
        volume_run.read_plane(fov)
    with pytest.raises(RunInputsError, match="volume=True"):
        volume_run.read_image(fov)
    np.testing.assert_array_equal(volume_run.read_plane(fov, z=2)[0], stack(z=5)[2])
    whole = volume_run.read_image(fov, volume=True)
    assert whole.shape == (1, 5, 1, 6, 8)


def test_p80_an_unknown_fov_is_the_only_refusal(volume_run):
    resolved = volume_run.resolve_request(
        Request(fov_subset=(("x", "y", "z", "w"),), z_indices=(9,))
    )
    assert [r.code for r in resolved.refusals] == ["A_FOV_NOT_IN_RUN"]
    assert resolved.provenance.fov_scope is None


def test_p78_a_subset_narrows_the_covered_positions(volume_run):
    key = volume_run.fovs()[1].key
    resolved = volume_run.resolve_request(Request(fov_subset=(key,), z_indices=(4,)))
    assert not resolved.refused and [s.key for s in resolved.selections] == [key]
    scope = resolved.provenance.fov_scope
    assert (scope["fov_subset"], scope["selected"], scope["run_images"]) == ("explicit", 1, 2)


# P63: the resolver on a mixed run --------------------------------------------------------------


def test_p63_a_mixed_run(mixed_run):
    whole = mixed_run.resolve_request(Request(planes="volume", capabilities=VOLUME_ON))
    assert [len(s.planes[0].z) for s in whole.selections] == [5, 1]  # ctrl volume, drug plane
    assert _codes(mixed_run.resolve_request(Request())) == [
        ("A_VOLUME_NOT_SUPPORTED", "plane", ("ctrl/rep1/s0.ome.tif",))
    ]
    zero = mixed_run.resolve_request(Request(z_indices=(0,)))
    assert [[(p.t, p.z) for p in s.planes] for s in zero.selections] == [[(0, (0,))]] * 2
    three = mixed_run.resolve_request(Request(z_indices=(3,)))
    assert _codes(three) == [("A_Z_INDEX_NOT_IN_IMAGE", "z_indices", ("drug/rep1/p0.ome.tif",))]


# P64, P73: statistics are refused for volumes ---------------------------------------------------


def test_p64_statistics_of_a_mixed_run(mixed_run):
    plane, volume = sorted(mixed_run.fovs(), key=lambda f: f.z_count)
    with pytest.raises(VolumeStatisticsNotComputedError) as refused:
        mixed_run.histograms()
    assert refused.value.code == "VOLUME_STATISTICS_NOT_COMPUTED"
    assert refused.value.volumes == ((volume.key, volume.relative_path, 5),)
    assert [r.source_relative_path for r in mixed_run.histograms([plane])] == [plane.relative_path]
    assert len(mixed_run.histograms([plane.relative_path])) == 1
    with pytest.raises(
        VolumeStatisticsNotComputedError, match="Plane histograms are not computed for volumes"
    ):
        mixed_run.histograms([volume])
    assert {row.relative_path for row in mixed_run.image_qc([plane])} == {plane.relative_path}
    with pytest.raises(
        VolumeStatisticsNotComputedError, match="QC metrics are not computed for volumes"
    ):
        mixed_run.image_qc()
    mixed_run.require_plane_statistics([plane])
    with pytest.raises(
        VolumeStatisticsNotComputedError, match="Normalization is not computed for volumes"
    ):
        mixed_run.require_plane_statistics([plane, volume])
    with pytest.raises(ValueError, match="empty"):
        mixed_run.histograms([])
    with pytest.raises(ValueError, match="twice"):
        mixed_run.histograms([plane, plane])
    with pytest.raises(RunInputsError, match="not an image of this run"):
        mixed_run.histograms(["nowhere.tif"])
    assert not hasattr(mixed_run, "records")  # internal (VC6)


def test_p73_every_statistics_call_on_a_run_of_volumes_is_refused(volume_run):
    for call in (
        volume_run.histograms,
        volume_run.image_qc,
        lambda: volume_run.histograms(volume_run.fovs()),
        lambda: volume_run.require_plane_statistics(volume_run.fovs()),
    ):
        with pytest.raises(VolumeStatisticsNotComputedError) as refused:
            call()
        assert len(refused.value.volumes) == 2


def test_the_refusal_message_lists_at_most_ten_volumes():
    many = [(("c", "r", "t", f"p{i:02}"), f"c/p{i:02}.tif", 3) for i in range(12)]
    error = refuse_volume_statistics(many, "histograms")
    assert "... and 2 more" in str(error) and str(error).count("3 Z planes") == 10
    assert str(error).endswith("(VOLUME_STATISTICS_NOT_COMPUTED).")


# P75: a T x Z volume; P81: reads stay inside a selection -----------------------------------------


@pytest.fixture(scope="module")
def tz_run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tz")
    root, out, masks = tmp / "exp", tmp / "out", tmp / "masks"
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(z=5, t=3), "TZYX")
    labels = (stack(z=5, t=3) % 7).astype(np.uint16)
    write_ome(masks / "Nuclei/ctrl/rep1/a.ome.tif", labels, "TZYX")
    published(root, out, TZYX, masks_folder=masks)
    from described_tree import check_masks

    return RunInputs.open(check_masks(out)), labels


def test_p75_explicit_planes_of_a_time_lapse_volume(tz_run):
    inputs, labels = tz_run
    whole = inputs.resolve_request(Request(planes="volume", capabilities=VOLUME_ON))
    assert [p.z for p in whole.selections[0].planes] == [(0, 1, 2, 3, 4)] * 3
    resolved = inputs.resolve_request(Request(z_indices=(1, 3)))
    planes = [(p.t, p.z[0]) for p in resolved.selections[0].planes]
    assert planes == [(t, z) for t in range(3) for z in (1, 3)]
    fov = inputs.fovs()[0]
    for t, z in planes:
        np.testing.assert_array_equal(inputs.read_plane(fov, z=z, t=t)[0], stack(z=5, t=3)[t, z])
        np.testing.assert_array_equal(inputs.read_mask(fov, "Nuclei", z=z, t=t), labels[t, z])


def test_p82_the_whole_volume_mask_read(tz_run):
    inputs, labels = tz_run
    fov = inputs.fovs()[0]
    np.testing.assert_array_equal(inputs.read_mask_volume(fov, "Nuclei", t=2), labels[2])
    with pytest.raises(RunInputsError, match="time points"):
        inputs.read_mask_volume(fov, "Nuclei")  # omitted t on a T > 1 mask
    with pytest.raises(ValueError, match="say which one to read"):
        inputs.read_mask(fov, "Nuclei", t=0)  # read_mask keeps refusing an omitted z
    from morphobricks_preprocessing.plane_errors import PlaneMemoryError

    with pytest.raises(PlaneMemoryError, match="limit"):
        inputs.read_mask_volume(fov, "Nuclei", t=0, memory_limit=10)


def test_p81_read_objects_refuses_a_plane_outside_its_selection(tz_run):
    inputs, labels = tz_run
    resolved = inputs.resolve_request(Request(masks=(MaskRequest("Nuclei"),), z_indices=(1,)))
    selection = resolved.require()[0]
    np.testing.assert_array_equal(inputs.read_objects(selection, "Nuclei", t=0, z=1), labels[0, 1])
    with pytest.raises(RunInputsError, match=r"\(t=0, z=4\) is not a plane of the selection"):
        inputs.read_objects(selection, "Nuclei", t=0, z=4)


def test_p65c_bm5_refuses_a_conversion_of_a_volume_for_explicit_planes_too(tz_run):
    inputs, _ = tz_run
    from morphobricks_preprocessing.run_inputs_volume import volume_refusals

    request = Request(masks=(MaskRequest("Nuclei", binary_mask_policy="connected_components"),))
    explicit = Request(request.channel_ids, request.masks, z_indices=(1,))
    found = volume_refusals(explicit, {inputs.fovs()[0].relative_path: 5})
    assert [(r.code, r.subject) for r in found] == [("A_VOLUME_NOT_SUPPORTED", "Nuclei")]


# The consumer's declared rules (Spec ADR 0009 O9, O10; the minimal hand-off part) ---------------


def test_volume_support_routes_to_the_resolvers_capability():
    assert capabilities_for("volumes").volume_support is True
    assert capabilities_for("planes").volume_support is False
    assert capabilities_for("none").volume_support is False
    with pytest.raises(ValueError):
        capabilities_for(True)


def test_a_consumer_check_lists_every_offending_image_and_kind(mixed_run, volume_run):
    rules = {"volume_support": "none", "mixed_volume_support": False, "requires_calibration": []}
    with pytest.raises(ConsumerDimensionsNotAllowedError, match="volume: Z = 5") as refused:
        mixed_run.check_consumer("morphofeature", **rules)
    assert refused.value.code == "R_CONSUMER_DIMENSIONS_NOT_ALLOWED"
    planes = {**rules, "volume_support": "planes"}
    with pytest.raises(ConsumerDimensionsNotAllowedError, match="mixed_volumes"):
        mixed_run.check_consumer("t", **planes)
    volume_run.check_consumer("t", **planes)  # one kind: passes
    needs_z = {**planes, "requires_calibration": ["z"]}
    with pytest.raises(ConsumerDimensionsNotAllowedError, match="calibration: z step unknown"):
        volume_run.check_consumer("t", **needs_z)
    with pytest.raises(ValueError, match="admits no mix"):
        volume_run.check_consumer("t", **{**rules, "mixed_volume_support": True})
