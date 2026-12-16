"""What a run gives other bricks of its Z-stacks (Spec ADR 0010 VC6, VC8, VC9, B2).

Plane statistics of a Z-stack are refused, no slice is chosen for the caller, a whole Z-stack is
read only when asked for, and a read made for a request stays inside it. ``RunInputs.open``
still refuses every run with a Z-stack; these tests open one without that check
(``volume_run.open_volumes``).
"""

from __future__ import annotations

import pickle
from dataclasses import replace

import numpy as np
import pytest

from described_tree import check_masks, describe_tree
from morphobricks_preprocessing import (
    AxisMapping,
    MaskRequest,
    Request,
    RunInputs,
    RunInputsError,
    VolumeStatisticsNotComputedError,
    plane_channels,
    run_experiment,
    run_inputs_mask,
    scaling_fit,
)
from morphobricks_preprocessing.mask_rules import MaskContradictsRepresentationError
from morphobricks_preprocessing.masks.read import OpenMask
from morphobricks_preprocessing.plane_errors import PlaneMemoryError
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.run_inputs_statistics import refuse_volume_statistics
from morphobricks_preprocessing.window_memory import header_bytes
from older_manifests import as_version_6
from volume_run import as_volumes, only, open_volumes
from volume_tree import manifest_data, stack, write_manifest_data, write_ome

VOLUME, PLANES, OTHER = "ctrl/rep1/v.ome.tif", "ctrl/rep1/p.ome.tif", "drug/rep1/q.ome.tif"
KEY = ("ctrl", "rep1", "single", "v")
TYX = AxisMapping("TYX", "TYX")
LABELS = (stack(t=5) % 7).astype(np.uint8)


def make(folder, *, labels=LABELS, representation="instances"):
    """Run three time-lapses with a mask each: five frames, then two of two."""
    root, out, masks = folder / "exp", folder / "out", folder / "masks"
    for path, frames in ((VOLUME, 5), (PLANES, 2), (OTHER, 2)):
        write_ome(root / path, stack(t=frames), "TYX")
        write_ome(masks / "Nuclei" / path, labels[:frames], "TYX")
    given = {"masks_folder": masks, "representation": representation}
    describe_tree(root, out, TYX, **given)
    assert run_experiment(root, TYX, output_folder=out, masks_folder=masks).written
    return check_masks(out)


@pytest.fixture(scope="module")
def mixed(tmp_path_factory):
    """A run of one Z-stack of five slices and two time-lapses, opened."""
    out = make(tmp_path_factory.mktemp("mixed"))
    as_volumes(out, {VOLUME})
    with pytest.MonkeyPatch.context() as patch:
        return open_volumes(patch, out)


@pytest.fixture(scope="module")
def flat(tmp_path_factory):
    """The same three images, all time-lapses: a run as every run is today."""
    return make(tmp_path_factory.mktemp("flat"))


def nothing_read(monkeypatch):
    """Make every pixel read of an image or a mask fail the test."""

    def read(*args, **kwargs):
        raise AssertionError("a pixel was read")

    monkeypatch.setattr("morphobricks_preprocessing.run_inputs_planes.read_xyc_plane", read)
    monkeypatch.setattr(run_inputs_mask, "read_mask_plane", read)
    monkeypatch.setattr(OpenMask, "read", read)
    assert plane_channels.read_xyc_plane is not read


def test_a_run_with_a_z_stack_is_still_not_opened(mixed):
    with pytest.raises(RunInputsError, match="records Z-stacks"):
        RunInputs.open(mixed.output_folder)


# VC6, P64: plane statistics ----------------------------------------------------------------------


def test_p64_the_rows_of_the_plane_images_named(mixed):
    assert {r.source_relative_path for r in mixed.histograms([PLANES, OTHER])} == {PLANES, OTHER}
    fov = next(f for f in mixed.fovs() if f.relative_path == OTHER)
    assert [(r.source_relative_path, r.t) for r in mixed.histograms([fov])] == [
        (OTHER, 0),
        (OTHER, 1),
    ]
    assert [r.identity[7] for r in mixed.image_qc(iter([fov]))] == [OTHER, OTHER]
    assert mixed.require_plane_statistics([PLANES, OTHER]) is None


@pytest.mark.parametrize(
    ("call", "what", "subject"),
    [
        (lambda run: run.histograms(), "histograms", "Plane histograms are"),
        (lambda run: run.histograms([PLANES, VOLUME]), "histograms", "Plane histograms are"),
        (lambda run: run.image_qc(), "qc", "QC metrics are"),
        (lambda run: run.image_qc([VOLUME]), "qc", "QC metrics are"),
        (
            lambda run: run.require_plane_statistics([VOLUME, OTHER]),
            "normalization",
            "Normalization is",
        ),
    ],
)
def test_p64_the_statistics_of_a_z_stack_are_refused(mixed, call, what, subject):
    with pytest.raises(VolumeStatisticsNotComputedError) as refused:
        call(mixed)
    assert (refused.value.code, refused.value.what) == ("VOLUME_STATISTICS_NOT_COMPUTED", what)
    assert refused.value.volumes == ((KEY, VOLUME, 5),)
    assert str(refused.value).startswith(
        f"{subject} not computed for volumes; this request names 1 volume(s):\n"
        f"  - {KEY!r}: v.ome.tif, 5 Z planes\nPer-volume statistics"
    )
    again = pickle.loads(pickle.dumps(refused.value))
    assert (str(again), again.what, again.volumes) == (
        str(refused.value),
        what,
        refused.value.volumes,
    )


def test_p73_every_statistics_call_is_refused_when_every_image_is_a_z_stack(mixed):
    volumes = only(mixed, VOLUME)
    calls = (
        volumes.histograms,
        volumes.image_qc,
        lambda: volumes.histograms([VOLUME]),
        lambda: volumes.image_qc([VOLUME]),
        lambda: volumes.require_plane_statistics(volumes.fovs()),
    )
    for call in calls:
        with pytest.raises(VolumeStatisticsNotComputedError):
            call()


@pytest.mark.parametrize("name", ["histograms", "image_qc", "require_plane_statistics"])
def test_vc6_the_images_asked_for_are_checked(mixed, name):
    call = getattr(mixed, name)
    with pytest.raises(ValueError, match="empty"):
        call([])
    with pytest.raises(ValueError, match=f"names {PLANES} twice"):
        call([PLANES, PLANES, OTHER])
    with pytest.raises(RunInputsError, match="nowhere.tif is not an image of this run"):
        call(["nowhere.tif"])
    with pytest.raises(TypeError, match="not one path"):
        call(PLANES)


def test_vc6_the_check_needs_the_images(mixed):
    with pytest.raises(ValueError, match="needs the images"):
        mixed.require_plane_statistics(None)


def test_vc6_the_refusal_lists_ten_z_stacks_in_order():
    many = [(("c", "r", "t", f"p{i:02}"), f"c/p{i:02}.tif", 3) for i in reversed(range(12))]
    error = refuse_volume_statistics(many, "qc")
    assert [key[3] for key, _, _ in error.volumes] == [f"p{i:02}" for i in range(12)]
    assert "12 volume(s)" in str(error) and "\n  ... and 2 more\n" in str(error)
    assert str(error).count("3 Z planes") == 10
    assert str(error).endswith("without QC metrics (VOLUME_STATISTICS_NOT_COMPUTED).")
    with pytest.raises(ValueError, match="at least one"):
        refuse_volume_statistics([], "qc")
    with pytest.raises(ValueError, match="one of"):
        refuse_volume_statistics(many, "entropy")


def test_p94_a_scaling_fit_of_a_z_stack_is_refused_before_anything_is_read(mixed, monkeypatch):
    from morphobricks_normalization import NormalizationSettings

    settings = NormalizationSettings(scope="fov")
    channel = mixed.fovs()[0].channel_ids
    fitted = scaling_fit.fit_scaling(
        mixed, settings, channel, fovs=[f.key for f in mixed.fovs() if f.z_count == 1]
    )
    assert len(fitted.groups) == 2
    for name in ("_table_records", "_image_records"):
        monkeypatch.setattr(scaling_fit, name, lambda *a: pytest.fail("rows were read"))
    nothing_read(monkeypatch)
    for source in scaling_fit.SOURCES:
        with pytest.raises(VolumeStatisticsNotComputedError, match="Normalization is"):
            scaling_fit.fit_scaling(mixed, settings, channel, source=source)


# VC6: the QC table, and records ------------------------------------------------------------------


def test_vc6_the_rows_of_a_run_without_a_z_stack_are_all_given(flat):
    run = RunInputs.open(flat)
    assert len(run.histograms()) == len(run.image_qc()) == 9
    assert run.histograms() == run._records
    assert not hasattr(run, "records")


def test_vc6_the_qc_table_is_checked_when_it_is_read(tmp_path):
    out = make(tmp_path)
    run, table = RunInputs.open(out), out / "image_qc.csv"
    written = table.read_bytes()
    table.write_bytes(written + b"\n")
    with pytest.raises(RunFolderError, match="not the one this run wrote"):
        run.image_qc([PLANES])
    table.unlink()
    with pytest.raises(RunFolderError, match="image_qc.csv is missing"):
        run.image_qc([PLANES])


def test_vc6_the_qc_rows_of_a_version_6_run_are_checked_when_asked_for(tmp_path):
    from morphobricks_preprocessing._io import file_sha256

    out = make(tmp_path)
    table = out / "image_qc.csv"
    kept = [line for line in table.read_text("utf-8").splitlines(True) if OTHER not in line]
    table.write_text("".join(kept), "utf-8")
    data = as_version_6(manifest_data(out))
    data["image_qc"]["sha256"] = file_sha256(table)
    write_manifest_data(out, data)
    run = RunInputs.open(out)
    assert len(run.image_qc([PLANES])) == 2
    with pytest.raises(RunInputsError, match=f"has no row for channel .* of {OTHER}"):
        run.image_qc()
    none = replace(run, manifest=replace(run.manifest, image_qc=None))
    with pytest.raises(RunInputsError, match="records no image QC table"):
        none.image_qc()


# The run with the rows of one image (what a worker receives) -------------------------------------


def test_a_copy_for_one_image_reads_it_as_the_whole_run_does(flat):
    run = RunInputs.open(flat)
    copy = run.for_image(OTHER)
    assert len(pickle.dumps(copy)) < len(pickle.dumps(run))
    sent = pickle.loads(pickle.dumps(copy))
    assert sent.manifest == run.manifest
    np.testing.assert_array_equal(sent.read_plane(OTHER, t=1), run.read_plane(OTHER, t=1))
    np.testing.assert_array_equal(sent.read_mask(OTHER, "Nuclei", t=1), LABELS[1])
    assert sent.pixel_sizes(OTHER) == run.pixel_sizes(OTHER)
    for found, expected in zip(sent.histograms([OTHER]), run.histograms([OTHER]), strict=True):
        assert found.plane_id == expected.plane_id
        for one, other in zip(found.histograms, expected.histograms, strict=True):
            np.testing.assert_array_equal(one.counts, other.counts)
    assert sent.image_qc([OTHER]) == run.image_qc([OTHER])
    (selection,) = [
        s
        for s in run.resolve_request(Request(masks=(MaskRequest("Nuclei"),))).require()
        if s.relative_path == OTHER
    ]
    np.testing.assert_array_equal(sent.read_objects(selection, "Nuclei", 1, 0), LABELS[1])
    assert len(sent.for_image(OTHER).histograms([OTHER])) == 2  # a copy of the copy is the same


def test_a_copy_for_one_image_never_passes_for_the_whole_run(flat):
    copy = RunInputs.open(flat).for_image(OTHER)
    calls = (
        copy.fovs,
        copy.repeat_groups,
        copy.histograms,
        copy.image_qc,
        lambda: copy.resolve_request(Request()),
        lambda: copy.histograms([PLANES]),
        lambda: copy.image_qc([PLANES, OTHER]),
        lambda: copy.for_image(PLANES),
    )
    for call in calls:
        with pytest.raises(RunInputsError, match=f"rows of {OTHER} only"):
            call()
    with pytest.raises(RunInputsError, match="not an image of this run"):
        copy.for_image("nowhere.tif")


# B2, P62 (h): direct reads -----------------------------------------------------------------------


def test_p62h_no_slice_of_a_z_stack_is_chosen_for_the_caller(mixed, monkeypatch):
    with monkeypatch.context() as patch:
        nothing_read(patch)
        with pytest.raises(
            RunInputsError, match=r"v.ome.tif is a Z-stack \(5 Z planes\).*0 to 4, or .* z_indices"
        ):
            mixed.read_plane(VOLUME)
        with pytest.raises(RunInputsError, match=r"\(5 Z planes\).*volume=True"):
            mixed.read_image(VOLUME)
        with pytest.raises(TypeError, match="True or False"):
            mixed.read_image(VOLUME, volume=1)
    np.testing.assert_array_equal(mixed.read_plane(VOLUME, z=2)[0], stack(t=5)[2])
    whole = mixed.read_image(VOLUME, volume=True)
    assert whole.shape == (1, 5, 1, 6, 8)
    np.testing.assert_array_equal(np.asarray(whole)[0, :, 0], stack(t=5))


def test_p62h_a_plane_image_is_read_as_before(mixed):
    np.testing.assert_array_equal(mixed.read_plane(PLANES), stack(t=2)[:1])
    np.testing.assert_array_equal(mixed.read_plane(PLANES, None, 1), stack(t=2)[1:])
    for image in (mixed.read_image(PLANES), mixed.read_image(PLANES, volume=True)):
        np.testing.assert_array_equal(np.asarray(image)[:, 0, 0], stack(t=2))


# VC9, P82: the whole mask ------------------------------------------------------------------------


def test_p82_a_mask_is_read_whole_as_stored(mixed):
    labels = mixed.read_mask_volume(VOLUME, "Nuclei")
    np.testing.assert_array_equal(labels, LABELS)
    assert labels.dtype == np.uint8
    np.testing.assert_array_equal(mixed.read_mask_volume(VOLUME, "Nuclei", t=0), LABELS)
    np.testing.assert_array_equal(mixed.read_mask_volume(PLANES, "Nuclei", t=1), LABELS[1:2])


def test_p82_the_refusals_of_a_whole_mask(mixed, monkeypatch):
    with pytest.raises(ValueError, match="say which one to read"):
        mixed.read_mask(VOLUME, "Nuclei")
    # The planes, one more, what opening one takes, and the header of five pages of one strip.
    need = (5 + 1 + 4) * 6 * 8 + header_bytes(5, 5)
    mixed.read_mask_volume(VOLUME, "Nuclei", memory_limit=need)
    nothing_read(monkeypatch)
    with pytest.raises(RunInputsError, match="has 2 time points: give t, from 0 to 1"):
        mixed.read_mask_volume(PLANES, "Nuclei")
    with pytest.raises(PlaneMemoryError, match=r"5 Z planes .* needs about .* limit of"):
        mixed.read_mask_volume(VOLUME, "Nuclei", memory_limit=need - 1)
    with pytest.raises(IndexError):
        mixed.read_mask_volume(VOLUME, "Nuclei", t=1)
    with pytest.raises(TypeError):
        mixed.read_mask_volume(VOLUME, "Nuclei", t="0")
    with pytest.raises(RunInputsError, match="no Cells mask"):
        mixed.read_mask_volume(VOLUME, "Cells")


def test_vc9_every_plane_is_checked(mixed, monkeypatch):
    real = OpenMask.read

    def last_is_negative(self, wanted, memory_limit):
        plane = real(self, wanted, memory_limit).astype(np.int16)
        return -plane if wanted["Z"] == 4 else plane

    monkeypatch.setattr(OpenMask, "read", last_is_negative)
    with pytest.raises(ValueError, match="Nuclei"):
        mixed.read_mask_volume(VOLUME, "Nuclei")


def test_vc9_the_planes_of_a_binary_mask_hold_one_value_together(tmp_path, monkeypatch):
    binary = (LABELS > 3).astype(np.uint8)
    out = make(tmp_path, labels=binary, representation="binary")
    as_volumes(out, {VOLUME})
    run = open_volumes(monkeypatch, out)
    np.testing.assert_array_equal(run.read_mask_volume(VOLUME, "Nuclei"), binary)
    real = OpenMask.read

    def last_is_doubled(self, wanted, memory_limit):
        return real(self, wanted, memory_limit) * (1 + (wanted["Z"] == 4))

    monkeypatch.setattr(OpenMask, "read", last_is_doubled)
    with pytest.raises(MaskContradictsRepresentationError, match=r"\[1, 2\]"):
        run.read_mask_volume(VOLUME, "Nuclei")


# VC8, P81: a read made for a request -------------------------------------------------------------


def test_p81_objects_are_read_only_on_the_planes_selected(mixed, monkeypatch):
    request = Request(masks=(MaskRequest("Nuclei"),))
    (whole,) = [s for s in only(mixed, PLANES).resolve_request(request).require()]
    np.testing.assert_array_equal(mixed.read_objects(whole, "Nuclei", t=1, z=0), LABELS[1])
    first = replace(whole, planes=whole.planes[:1])
    one = replace(whole, relative_path=VOLUME, planes=(replace(whole.planes[0], z=(1,)),))
    np.testing.assert_array_equal(mixed.read_objects(one, "Nuclei", t=0, z=1), LABELS[1])
    nothing_read(monkeypatch)
    with pytest.raises(RunInputsError, match=r"\(t=1, z=0\) of .*p.ome.tif .*: \(t=0, z=0\)\."):
        mixed.read_objects(first, "Nuclei", t=1, z=0)
    with pytest.raises(RunInputsError, match=r"\(t=0, z=4\) of .*v.ome.tif .*: \(t=0, z=1\)\."):
        mixed.read_objects(one, "Nuclei", t=0, z=4)
    other = replace(whole, relative_path="nowhere.tif")
    with pytest.raises(RunInputsError, match="not an image of this run"):
        mixed.read_objects(other, "Nuclei", t=0, z=0)
