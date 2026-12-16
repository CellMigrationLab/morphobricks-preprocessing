"""What a request covers: its images, its Z planes and their record (resolver contract 5).

Spec ADR 0002 AR12 (``fov_subset``, ``fov_scope``) and ADR 0010 VZ11 and VC13 (``z_indices``).
The records, digests and messages are the golden cases of the Spec's
``tools/test_fov_scope_spec.py``. No run writes a Z-stack yet: these tests rename the time axis of
a real run to Z in its record (``volume_run``).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import pickle

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    Capabilities,
    FovNotInRunError,
    MaskRequest,
    Request,
    RunInputs,
    VolumeNotSupportedError,
    ZIndexNotInImageError,
)
from morphobricks_preprocessing.run_inputs_refusals import subset_refusal, z_index_refusals
from morphobricks_preprocessing.run_inputs_scope import check_subset, check_z_indices, fov_scope
from morphobricks_preprocessing.testing import described_images, make_described_run
from morphobricks_preprocessing.testing_described import description_of
from spec_pin import fixtures
from volume_run import as_volumes, open_volumes
from volume_tree import stack, write_ome

RUN = tuple(
    ((condition, source, "single", f"img{i}"), group)
    for group, source in (("R001", "rep1"), ("R002", "rep2"))
    for condition in ("CTRL", "DrugA")
    for i in (0, 1)
)
"""MorphoFeature's tree ``s07_missing_optional`` reduced to its keys, as the Spec has it."""
R001 = tuple(key for key, group in RUN if group == "R001")
R002 = tuple(key for key, group in RUN if group == "R002")
DIGESTS = {
    (None, None): "6abee0acfce069537439028c3c174b071836280a4c7d33be7cbcd800f6140266",
    (R001, None): "a9df10f08baac7adaeb40154f376dda74904c8ecc0190e35d9a7017f8ecea450",
    (R001 + R002, None): "b29634b05d981f8c1cf5186eada9f59e387733675359c8238a2547e8d58732b9",
    (None, (1, 3)): "8549fd210058471c88a562168fcee093d2f5828fec5c81b89f7dadbf2aa0214c",
    (R001, (1, 3)): "50a4852c0a2f1b8897dd0d9f6c8a824b0afc39a016000d955c218bc8cf2e7d82",
}
FIVE, SEVEN, FLAT = "ctrl/rep1/five.ome.tif", "ctrl/rep1/seven.ome.tif", "drug/rep1/flat.ome.tif"
"""Z-stacks of five and of seven slices, and a time-lapse of two frames."""
SEVEN_KEY = ("ctrl", "rep1", "single", "seven")
FLAT_KEY = ("drug", "rep1", "single", "flat")
ANY = Capabilities(volume_support=True)


@pytest.fixture(scope="module")
def stacks(tmp_path_factory):
    """An opened run of two Z-stacks and one time-lapse."""
    folder = tmp_path_factory.mktemp("stacks")
    for path, frames in ((FIVE, 5), (SEVEN, 7), (FLAT, 2)):
        write_ome(folder / "exp" / path, stack(t=frames), "TYX")
    out = folder / "out"
    assert run_described(folder / "exp", AxisMapping("TYX", "TYX"), output_folder=out).written
    as_volumes(out, {FIVE, SEVEN})
    with pytest.MonkeyPatch.context() as patch:
        return open_volumes(patch, out)


@pytest.fixture(scope="module")
def partial(tmp_path_factory):
    """A run whose ``PHASE`` channel is in some images of ``R002`` and in none of ``R001``."""
    (found,) = [item for item in fixtures("valid") if item.name.startswith("v06_")]
    run = make_described_run(tmp_path_factory.mktemp("partial") / "run", found.data)
    return RunInputs.open(run.output)


def refused(resolved):
    """The refusals as code, subject and image; a refused request selects nothing."""
    assert resolved.selections == ()
    return [(r.code, r.subject, *r.files) for r in resolved.refusals]


def planes(resolved):
    """The (t, z) of every selection, by image."""
    return {s.relative_path: [(p.t, z) for p in s.planes for z in p.z] for s in resolved.require()}


# AR12: the record --------------------------------------------------------------------------------


@pytest.mark.parametrize("subset, z_indices", list(DIGESTS))
def test_ar12_the_record_is_the_specs(subset, z_indices):
    record = fov_scope(RUN, subset, z_indices).as_record()
    chosen = R001 + R002 if subset is None else subset
    assert list(record.items()) == [
        ("fov_subset", "all" if subset is None else "explicit"),
        ("selected", len(chosen)),
        ("run_images", 8),
        (
            "repeats",
            [
                {"repeat_group": "R001", "selected": 4, "run_images": 4},
                {"repeat_group": "R002", "selected": len(chosen) - 4, "run_images": 4},
            ],
        ),
        ("selected_biological_repeats", len(chosen) // 4),
        ("fovs", sorted(list(key) for key in chosen)),
        ("excluded", sorted(list(key) for key in set(R001 + R002) - set(chosen))),
        ("z_indices", z_indices and list(z_indices)),
        ("scope_digest", DIGESTS[subset, z_indices]),
    ]
    assert json.loads(json.dumps(record)) == record
    again = fov_scope(reversed(RUN), subset and subset[::-1], z_indices)
    assert again.as_record() == record  # the order of the request does not matter


def test_ar12_the_digest_of_a_folder_name_with_an_accent_is_the_specs():
    key = ("contrôle", "rep1", "single", "img0")
    text = (
        '{"fov_subset":"explicit","fovs":[["contr\\u00f4le","rep1","single","img0"]],'
        '"z_indices":null}'
    )
    found = fov_scope([(key, "R001")], (key,), None).scope_digest
    assert found == hashlib.sha256(text.encode()).hexdigest()


# AR12: the images the request names --------------------------------------------------------------


def test_ar12_a_subset_without_the_images_that_lack_a_channel_is_complete(partial):
    fovs = partial.fovs()
    having = tuple(f.key for f in fovs if "PHASE" in f.channel_ids)
    lacking = [f for f in fovs if "PHASE" not in f.channel_ids]
    assert having and lacking
    whole = partial.resolve_request(Request(("PHASE",)))
    assert refused(whole)[0][:2] == ("A_SCOPE_INCOMPLETE", "PHASE")
    text = whole.refusals[0].message
    assert f"in {len(having)} of {len(fovs)} images; the images without it:" in text
    assert text.endswith(
        "\nNo subset is taken: name the images to use in the request's fov_subset (by FOV key), "
        "or complete the data (A_SCOPE_INCOMPLETE)."
    )
    assert whole.provenance.fov_scope.fov_subset == "all"  # recorded for a refused request too

    chosen = partial.resolve_request(Request(("PHASE",), fov_subset=having[::-1]))
    assert [s.key for s in chosen.require()] == list(having)  # in the order of fovs()
    assert [(c.repeat_group, c.status, c.total) for c in chosen.coverage] == [
        ("R002", "full", len(having))  # no row for a repeat without a chosen image
    ]
    record = chosen.provenance.fov_scope.as_record()
    assert record["fovs"] == sorted(list(key) for key in having)
    assert record["repeats"][0] == {
        "repeat_group": "R001",
        "selected": 0,
        "run_images": sum(f.repeat_group == "R001" for f in fovs),
    }

    short = partial.resolve_request(Request(("PHASE",), fov_subset=(*having, lacking[0].key)))
    (refusal,) = short.refusals
    assert refusal.files == (lacking[0].relative_path,)
    assert (
        f"in {len(having)} of {len(having) + 1} images of the requested FOV subset; the images "
        in refusal.message
    )
    assert refusal.message.endswith(
        "\nNo further subset is taken: change fov_subset, or complete the data "
        "(A_SCOPE_INCOMPLETE)."
    )
    mask = Request((), (MaskRequest("Nuclei"),), fov_subset=having)
    assert "of the requested FOV subset" in partial.resolve_request(mask).refusals[0].message


def test_ar12_a_mask_some_images_of_the_subset_lack_names_the_subset(tmp_path):
    (found,) = [item for item in fixtures("valid") if item.name.startswith("v09_")]
    images = described_images(description_of(found.data)[0])
    made = make_described_run(tmp_path, found.data, masks=("Nuclei",), mask_images=images[:1])
    run = RunInputs.open(made.output)
    keys = tuple(fov.key for fov in run.fovs() if fov.relative_path in images[:2])
    (refusal,) = run.resolve_request(
        Request((), (MaskRequest("Nuclei", "region"),), fov_subset=keys)
    ).refusals
    assert (refusal.code, refusal.files) == ("A_SCOPE_INCOMPLETE", (images[1],))
    assert "present in 1 of 2 images of the requested FOV subset; the" in refusal.message


def test_ar12_p80_a_fov_the_run_does_not_have_is_the_only_refusal(stacks):
    wrong = ("Ctrl", "rep1", "single", "seven")  # never matched without its case
    request = Request(("absent",), fov_subset=(SEVEN_KEY, wrong), z_indices=(99,))
    resolved = stacks.resolve_request(request)
    assert refused(resolved) == [("A_FOV_NOT_IN_RUN", "fov_subset")]
    assert resolved.coverage == () and resolved.provenance.fov_scope is None
    with pytest.raises(FovNotInRunError) as raised:
        resolved.require()
    assert raised.value.code == "A_FOV_NOT_IN_RUN"
    assert str(raised.value) == (
        "The requested FOV subset names 1 FOV(s) that this run does not have:\n"
        "  - ('Ctrl', 'rep1', 'single', 'seven')\n"
        "Nothing was selected or read. Name each FOV by its key (condition, biological_repeat, "
        "technical_repeat, position_id) exactly as RunInputs.fovs() lists it, or leave fov_subset "
        "unset to use all 3 images of the run (A_FOV_NOT_IN_RUN)."
    )


def test_ar12_at_most_ten_unknown_fovs_are_listed():
    unknown = [("CTRL", "rep9", "single", f"img{i:02d}") for i in range(12)]
    lines = subset_refusal(unknown[::-1], 8).message.splitlines()
    assert lines[1:11] == [f"  - {key!r}" for key in unknown[:10]]
    assert lines[11] == "  ... and 2 more"
    assert subset_refusal((), 8) is None


@pytest.mark.parametrize(
    "subset, message",
    [
        ((), "fov_subset is empty; name at least one FOV by its key, or leave it unset"),
        ((0, 1), "each a tuple of four str"),
        (("ctrl/rep1/five.ome.tif",), "each a tuple of four str"),
        ([SEVEN_KEY], "each a tuple of four str"),
        ((SEVEN_KEY[:3],), "each a tuple of four str"),
        (((1, "rep1", "single", "seven"),), "each a tuple of four str"),
        ((SEVEN_KEY, SEVEN_KEY), "is named twice in fov_subset"),
    ],
)
def test_ar12_a_malformed_subset_is_no_refusal(stacks, subset, message):
    with pytest.raises(ValueError, match=message):
        stacks.resolve_request(Request(fov_subset=subset))
    with pytest.raises(ValueError, match=message):
        check_subset(subset)


# ADR 0010: the Z planes the request names --------------------------------------------------------


def test_p63_a_request_for_planes_names_them(stacks):
    for capabilities in (Capabilities(), ANY):  # P62 (a), (b)
        resolved = stacks.resolve_request(Request(capabilities=capabilities))
        assert refused(resolved) == [
            ("A_VOLUME_NOT_SUPPORTED", "plane", FIVE),
            ("A_VOLUME_NOT_SUPPORTED", "plane", SEVEN),
        ]
        assert "five.ome.tif is a Z-stack (5 Z planes)" in resolved.refusals[0].message
        assert "z_indices, from 0 to 4 (A_VOLUME_NOT_SUPPORTED)." in resolved.refusals[0].message
        with pytest.raises(VolumeNotSupportedError):
            resolved.require()
    first = stacks.resolve_request(Request(z_indices=(0,)))
    assert planes(first) == {FIVE: [(0, 0)], SEVEN: [(0, 0)], FLAT: [(0, 0), (1, 0)]}
    assert first.provenance.fov_scope.as_record()["z_indices"] == [0]
    third = stacks.resolve_request(Request(z_indices=(3,), capabilities=ANY))
    assert refused(third) == [("A_Z_INDEX_NOT_IN_IMAGE", "z_indices", FLAT)]


def test_p62_whole_z_stacks_need_the_capability(stacks):
    resolved = stacks.resolve_request(Request(planes="volume"))
    assert refused(resolved) == [("A_VOLUME_NOT_SUPPORTED", "volume")]  # (c)
    whole = planes(stacks.resolve_request(Request(planes="volume", capabilities=ANY)))  # (d)
    assert whole == {
        FIVE: [(0, z) for z in range(5)],
        SEVEN: [(0, z) for z in range(7)],
        FLAT: [(0, 0), (1, 0)],
    }


def test_p62_p78_the_planes_named_are_the_planes_read(stacks):
    only = (("ctrl", "rep1", "single", "five"), SEVEN_KEY)
    some = stacks.resolve_request(Request(fov_subset=only, z_indices=(0, 2)))  # P62 (e)
    assert planes(some) == {FIVE: [(0, 0), (0, 2)], SEVEN: [(0, 0), (0, 2)]}
    beyond = stacks.resolve_request(Request(fov_subset=only, z_indices=(4, 5, 6)))  # P62 (f), P78
    assert refused(beyond) == [("A_Z_INDEX_NOT_IN_IMAGE", "z_indices", FIVE)]
    with pytest.raises(ZIndexNotInImageError) as raised:
        beyond.require()
    assert str(raised.value) == (
        f"{FIVE} has 5 Z plane(s) (0 to 4); the request names Z 5, 6, which it does not have. "
        "Nothing was selected or read. Name Z indices every covered image has, or narrow the "
        "request with fov_subset (A_Z_INDEX_NOT_IN_IMAGE)."
    )
    served = stacks.resolve_request(Request(fov_subset=(SEVEN_KEY,), z_indices=(4, 5, 6)))
    assert planes(served) == {SEVEN: [(0, 4), (0, 5), (0, 6)]}
    np.testing.assert_array_equal(stacks.read_plane(SEVEN, z=6)[0], stack(t=7)[6])


def test_p78_every_image_without_the_plane_is_refused_in_path_order(stacks):
    beyond = stacks.resolve_request(Request(z_indices=(9,)))
    code = "A_Z_INDEX_NOT_IN_IMAGE"
    assert refused(beyond) == [(code, "z_indices", path) for path in (FIVE, SEVEN, FLAT)]
    assert [r.files for r in z_index_refusals((9,), {SEVEN: 7, FIVE: 5})] == [(FIVE,), (SEVEN,)]


def test_p63_a_subset_of_plane_images_needs_no_z(stacks):
    flat = stacks.resolve_request(Request(fov_subset=(FLAT_KEY,)))
    assert planes(flat) == {FLAT: [(0, 0), (1, 0)]}
    assert flat.provenance.fov_scope.excluded == (
        ("ctrl", "rep1", "single", "five"),
        SEVEN_KEY,
    )


@pytest.mark.parametrize(
    "z_indices, kind, message",
    [
        ((), "plane", "z_indices is empty"),
        ([1], "plane", "type int exactly"),
        ((True,), "plane", "type int exactly"),
        ((1.0,), "plane", "type int exactly"),
        ((np.int64(1),), "plane", "type int exactly"),
        ((-1,), "plane", "must be 0 or more"),
        ((1, 1), "plane", "strictly increasing"),
        ((2, 0), "plane", "strictly increasing"),
        ((1,), "volume", "only valid with planes='plane'"),
    ],
)
def test_p79_malformed_z_indices_are_no_refusal(stacks, z_indices, kind, message):
    with pytest.raises(ValueError, match=message):
        stacks.resolve_request(Request(planes=kind, z_indices=z_indices, capabilities=ANY))
    with pytest.raises(ValueError, match=message):
        check_z_indices(z_indices, kind)


def test_p100_other_planes_or_images_are_another_identity(stacks):
    asked = [
        Request(z_indices=(0,)),
        Request(z_indices=(0,), fov_subset=tuple(f.key for f in stacks.fovs())),
        Request(z_indices=(1,), fov_subset=(SEVEN_KEY,)),
        Request(z_indices=(2,), fov_subset=(SEVEN_KEY,)),
    ]
    scopes = [stacks.resolve_request(request).provenance.fov_scope for request in asked]
    assert len({scope.scope_digest for scope in scopes}) == len(asked)
    assert scopes[0].fovs == scopes[1].fovs


def test_the_answer_stays_immutable_and_picklable(stacks):
    resolved = stacks.resolve_request(Request(fov_subset=(SEVEN_KEY,), z_indices=(1,)))
    assert pickle.loads(pickle.dumps(resolved)) == resolved
    assert hash(resolved) == hash(pickle.loads(pickle.dumps(resolved)))
    with pytest.raises(dataclasses.FrozenInstanceError):
        resolved.provenance.fov_scope.selected = 2
