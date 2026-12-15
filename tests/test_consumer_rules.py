"""The ``[dimensions]`` rules and the check's precedence (Spec ADR 0009).

Every rule is decided from the confirmed roles and image type (:func:`offences`); an RGB image
is judged by ``rgb_support`` alone. A refusal that leaves the image type unestablished keeps the
phase-2 rules uncomputed; a Z-stack refused for everyone or a heterogeneous layout leaves the
whole check uncomputed.
"""

from types import SimpleNamespace

import pytest

from consumer_tree import manifest_text, write_bundle
from morphobricks_preprocessing.consumer_check import first_check, run_state, type_unsettled
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.consumer_rules import (
    CHANNEL,
    RGB,
    ImageFacts,
    dimensions_issue,
    offences,
)
from morphobricks_preprocessing.fast_layout import (
    FAST_LAYOUT_CONTRADICTION,
    Contradiction,
    contradiction_message,
)
from morphobricks_preprocessing.physical_check import HETEROGENEOUS_LAYOUT
from morphobricks_preprocessing.run.consumer_step import check_state, consumer_outcome
from morphobricks_preprocessing.size_checks import Z_STACK_CODE
from morphobricks_preprocessing.validation import error

OPEN = {
    "multichannel_support": True,
    "rgb_support": True,
    "time_support": True,
    "volume_support": "volumes",
    "mixed_volume_support": True,
    "requires_calibration": [],
}


def _image(name, image_type=CHANNEL, **roles):
    return ImageFacts(f"c/b/t/{name}", f"c/{name}.tif", {"Y": 8, "X": 8, **roles}, image_type)


def _kinds(rules, *images):
    found, mixed = offences({**OPEN, **rules}, list(images))
    kinds = {path: [o.kind for o in items] for (_, path), items in found.items()}
    return kinds, mixed


def test_a_permissive_consumer_takes_everything():
    images = [_image("a", T=5, Z=3, C=4), _image("b"), _image("c", RGB)]
    assert _kinds({}, *images) == ({}, None)


def test_time():
    assert _kinds({"time_support": False}, _image("a", T=2), _image("b", T=1)) == (
        {"c/a.tif": ["time"]},
        None,
    )


def test_volume():
    kinds, _ = _kinds({"volume_support": "none"}, _image("a", Z=2), _image("b", Z=1))
    assert kinds == {"c/a.tif": ["volume"]}
    assert _kinds({"volume_support": "planes"}, _image("a", Z=2))[0] == {}


@pytest.mark.parametrize("support", ["planes", "volumes"])
def test_mixed_volumes_and_planes(support):
    volume, plane = _image("a", Z=4), _image("b")
    kinds, mixed = _kinds({"volume_support": support, "mixed_volume_support": False}, volume, plane)
    assert kinds == {} and mixed == ([volume], [plane])
    assert _kinds({"volume_support": support, "mixed_volume_support": False}, volume)[1] is None
    assert _kinds({"volume_support": support}, volume, plane)[1] is None  # mixed allowed
    issue = dimensions_issue(("toolx", "Tool X"), "a" * 64, {}, mixed)
    assert issue.paths == ("c/a.tif", "c/b.tif") and "1 volumes, 1 planes" in issue.message
    assert "project the stacks" in issue.action


def test_multichannel():
    rules = {"multichannel_support": False}
    assert _kinds(rules, _image("a", C=2), _image("b", C=1), _image("c")) == (
        {"c/a.tif": ["multichannel"]},
        None,
    )


@pytest.mark.parametrize(
    "rules, channels, refused",
    [
        ({"min_channels": 2}, 1, True),
        ({"min_channels": 2}, 2, False),
        ({"max_channels": 2}, 3, True),
        ({"max_channels": 2}, 2, False),
        ({"min_channels": 2, "max_channels": 3}, 4, True),
        ({"min_channels": 2, "max_channels": 3}, 3, False),
    ],
)
def test_channel_count(rules, channels, refused):
    kinds, _ = _kinds(rules, _image("a", C=channels))
    assert kinds == ({"c/a.tif": ["channel_count"]} if refused else {})


def test_an_rgb_image_is_judged_by_rgb_support_alone():
    rgb = _image("a", RGB, C=3)
    tight = {"multichannel_support": False, "max_channels": 1}
    assert _kinds(tight, rgb)[0] == {}  # its samples are not counted as channels
    assert _kinds({"rgb_support": False}, rgb)[0] == {"c/a.tif": ["rgb"]}
    assert _kinds({"rgb_support": False}, _image("b", C=3))[0] == {}


def test_every_kind_of_one_image_is_listed():
    rules = {"time_support": False, "volume_support": "none", "multichannel_support": False}
    assert _kinds(rules, _image("a", T=2, Z=2, C=2))[0] == {
        "c/a.tif": ["time", "volume", "multichannel"]
    }


def test_phase_two_is_pending_without_an_image_type():
    rules = {"rgb_support": False, "multichannel_support": False, "time_support": False}
    assert _kinds(rules, _image("a", None, C=3, T=2))[0] == {"c/a.tif": ["time"]}


# --- precedence --------------------------------------------------------------------------


def _fast_contradiction(kind):
    found = {("c/b/t/a", "c/a.tif"): [Contradiction(kind, (), "rgb", "not rgb")]}
    return error(FAST_LAYOUT_CONTRADICTION, contradiction_message(found), ["c/a.tif"])


@pytest.mark.parametrize(
    "issue, unsettled",
    [
        (error("R_IMAGE_TYPE_CONTRADICTS_HEADER", "x"), True),
        (error("R_RGB_OVERRIDE_NOT_THREE_SAMPLES", "x"), True),
        (_fast_contradiction("image_type"), True),
        (_fast_contradiction("channel_count"), False),
        (error("R_UNIT_NOT_HOMOGENEOUS", "image_type: expected"), False),
    ],
)
def test_which_refusals_leave_the_image_type_unestablished(issue, unsettled):
    assert type_unsettled([issue]) is unsettled


def _preflight():
    meta = SimpleNamespace(relative_path="c/a.tif", readable=True, shape=(3, 8, 8))
    return SimpleNamespace(
        metadata=SimpleNamespace(files=[meta]),
        calibration=SimpleNamespace(sizes={}, sha256=None),
        discovery=SimpleNamespace(labels_for=lambda path: ("c", "b", "t")),
        excluded=(),
        header_fingerprints={},
    )


def _review():
    mapping = SimpleNamespace(roles=("C", "Y", "X"), singleton_roles=("T",))
    return SimpleNamespace(ok=True, file_mappings={"c/a.tif": mapping})


@pytest.mark.parametrize(
    "image_type, issues, expected",
    [
        ("fluorescence", [], CHANNEL),
        ("rgb", [], RGB),
        (None, [], None),
        ("rgb", [error("R_IMAGE_TYPE_CONTRADICTS_HEADER", "x")], None),
        ("fluorescence", [_fast_contradiction("image_type")], None),
    ],
)
def test_the_state_takes_the_image_type_only_when_established(image_type, issues, expected):
    state = run_state(_preflight(), _review(), image_type, issues)
    (image,) = state.images
    assert image.image_type == expected
    assert dict(image.roles) == {"C": 3, "Y": 8, "X": 8, "T": 1}
    assert image.fov == "c/b/t/a"


def _refusing(tmp_path):
    bundle = write_bundle(tmp_path, manifest_text(multichannel_support=False))
    return ConsumerRequest("toolx", False, (("toolx", str(bundle)),))


def test_a_z_stack_refused_for_everyone_leaves_the_rules_uncomputed(tmp_path):
    checked = SimpleNamespace(review=_review(), issues=[error(Z_STACK_CODE, "a Z-stack")])
    assert check_state(_preflight(), checked, "fluorescence") is None
    outcome = consumer_outcome(_refusing(tmp_path), _preflight(), checked, "fluorescence")
    assert outcome.issues == () and outcome.pin is None
    computed = SimpleNamespace(review=_review(), issues=[])
    refused = consumer_outcome(_refusing(tmp_path), _preflight(), computed, "fluorescence")
    assert [i.code for i in refused.issues] == ["R_CONSUMER_DIMENSIONS_NOT_ALLOWED"]


def test_a_heterogeneous_layout_is_the_only_issue_reported(tmp_path):
    checked = SimpleNamespace(review=_review(), issues=[error(HETEROGENEOUS_LAYOUT, "x")])
    missing = ConsumerRequest("absent")
    outcome = consumer_outcome(missing, _preflight(), checked, "fluorescence")
    assert outcome.issues == () and outcome.pin is None
    assert [i.code for i in first_check(missing, None, path_entries=[]).issues] == [
        "R_CONSUMER_NOT_FOUND"
    ]
