"""#615: ``fit_scaling`` with a ``plane`` scope, partial channels and only the groups asked for."""

from __future__ import annotations

import os

import pytest
from morphobricks_normalization import NormalizationSettings, fit

from morphobricks_preprocessing import RunInputs, fit_scaling, source_content
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.testing import make_described_run
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}
SOURCES = ("plane_histograms", "images")
PARTIAL = "planes_with_channel"
SOME = ("DNA", "PHASE")  # in v05 every image has DNA and only some have PHASE


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    return make_described_run(tmp_path_factory.mktemp("v05"), VALID["v05"].data)


@pytest.fixture(scope="module")
def inputs(made):
    return RunInputs.open(made.output)


def with_channel(inputs, channel):
    return [fov for fov in inputs.fovs() if channel in fov.channel_ids]


@pytest.mark.parametrize("source", SOURCES)
def test_each_plane_is_fitted_alone_as_normalization_fits_it(inputs, source):
    settings = NormalizationSettings(scope="plane")
    found = fit_scaling(inputs, settings, ["DNA", "ACTIN"], source=source)
    rows = {record.plane_id: record for record in inputs.histograms(inputs.fovs())}
    scaling = found.by_plane([0.0, 1.0])
    assert set(scaling) == set(found.groups) == set(rows)
    for plane, record in rows.items():
        alone = fit([record], settings, group=plane, channels=["DNA", "ACTIN"])
        assert found.groups[plane].parameters == alone
        assert scaling[plane]["DNA"]["scale"] == alone.scale[alone.channels.index("DNA")]
        assert scaling[plane]["DNA"]["n_planes"] == 1 and "n_fovs" not in scaling[plane]["DNA"]
    with pytest.raises(ValueError, match="plane fit"):
        fit_scaling(inputs, NormalizationSettings(scope="fov"), ["DNA"]).by_plane(None)


@pytest.mark.parametrize("source", SOURCES)
def test_a_partial_channel_is_fitted_from_the_images_that_have_it(inputs, source):
    settings = NormalizationSettings(partial_channels=PARTIAL)
    found = fit_scaling(inputs, settings, SOME, source=source)
    strict = NormalizationSettings()
    having = [fov.key for fov in with_channel(inputs, "PHASE")]
    assert 0 < len(having) < len(inputs.fovs())
    alone = {
        "DNA": fit_scaling(inputs, strict, ["DNA"]).by_repeat_name(None),
        "PHASE": fit_scaling(inputs, strict, ["PHASE"], fovs=having).by_repeat_name(None),
    }
    scaling = found.by_repeat_name(None)
    for name, channels in scaling.items():
        for channel, entry in channels.items():
            assert entry == alone[channel][name][channel]  # counts included
    assert {n for n, channels in scaling.items() if "PHASE" in channels} == set(alone["PHASE"])
    codes = {i.code for group in found.groups.values() for i in group.parameters.issues}
    partly = any(
        0 < group.channel_counts.get("PHASE", (0, 0))[1] < group.n_planes
        for group in found.groups.values()
    )
    assert ("channel_partially_present" in codes) == partly


@pytest.mark.parametrize("source", SOURCES)
def test_a_group_without_the_channel_has_no_entry_for_it(inputs, source):
    settings = NormalizationSettings(scope="plane", partial_channels=PARTIAL)
    scaling = fit_scaling(inputs, settings, SOME, source=source).by_plane(None)
    for fov in inputs.fovs():
        for plane in fov.plane_ids:
            assert set(scaling[plane]) == set(SOME) & set(fov.channel_ids)
    only = fit_scaling(inputs, settings, ["PHASE"], source=source)
    assert set(only.fovs) == {fov.key for fov in with_channel(inputs, "PHASE")}


def test_a_partial_channel_stays_refused_by_default_and_an_absent_one_always(inputs):
    with pytest.raises(Exception, match="FIT_HISTOGRAM_MISSING"):
        fit_scaling(inputs, NormalizationSettings(), SOME)
    settings = NormalizationSettings(partial_channels=PARTIAL)
    with pytest.raises(ValueError, match="no image to fit has the channel GFP"):
        fit_scaling(inputs, settings, ["DNA", "GFP"])


@pytest.mark.parametrize("scope", ["biological_repeat", "fov", "plane"])
@pytest.mark.parametrize("source", SOURCES)
def test_only_the_groups_asked_for_are_read_and_their_fit_is_the_same(
    inputs, monkeypatch, scope, source
):
    settings = NormalizationSettings(scope=scope)
    whole = fit_scaling(inputs, settings, ["DNA"], source=source)
    name = list(whole.groups)[-1]
    checked, real = [], RunInputs._checked
    monkeypatch.setattr(
        RunInputs, "_checked", lambda self, fov: checked.append(fov) or real(self, fov)
    )
    found = fit_scaling(inputs, settings, ["DNA"], source=source, groups=[name])
    assert dict(found.groups) == {name: whole.groups[name]}
    assert found.fovs == tuple(k for k in whole.fovs if k in whole.groups[name].members)
    assert len(checked) == len(whole.groups[name].members)  # one plane per image here
    assert found.issues == whole.issues  # the warnings are about every group
    assert found.record()["groups"] == [name] and "groups" not in whole.record()
    assert found.record()["n_planes"] == whole.groups[name].n_planes


def test_groups_that_are_not_there_are_refused(inputs):
    settings = NormalizationSettings(scope="fov")
    path = inputs.fovs()[0].relative_path
    for groups, said in ((["x"], "'x' is not a group"), ([], "empty"), ([path, path], "twice")):
        with pytest.raises(ValueError, match=said):
            fit_scaling(inputs, settings, ["DNA"], groups=groups)


def _run(tmp_path):
    made = make_described_run(tmp_path / "run", VALID["v01"].data)
    opened, trusted = RunInputs.open(made.output), RunInputs.open(made.output, verify_content=False)
    if not opened.manifest.settings.verify_content:
        pytest.fail("the run of this test must verify content")
    assert opened.content_verified and not trusted.content_verified
    return opened, trusted, made.experiment / opened.fovs()[0].relative_path


def test_the_content_is_hashed_again_unless_the_caller_just_opened_the_run(tmp_path, monkeypatch):
    opened, trusted, image = _run(tmp_path)
    hashed, real = [], source_content.current_content
    monkeypatch.setattr(
        source_content, "current_content", lambda *a: hashed.append(a[0]) or real(*a)
    )
    settings = NormalizationSettings(scope="fov")
    same = fit_scaling(opened, settings, ["DNA"])
    assert len(hashed) == len(opened.fovs())  # the default
    hashed.clear()
    assert fit_scaling(opened, settings, ["DNA"], check_content=False) == same
    assert hashed == []
    assert fit_scaling(trusted, settings, ["DNA"], check_content=False) == same
    assert len(hashed) == len(trusted.fovs())  # opening did not hash them: never left out
    # A changed file is still found by its fingerprint.
    os.utime(image, ns=(1, 1))
    with pytest.raises(RunFolderError, match="RUN_FOLDER_STALE"):
        fit_scaling(opened, settings, ["DNA"], check_content=False)


def test_an_image_changed_with_its_size_and_time_kept_is_refused_by_default(tmp_path):
    opened, _, image = _run(tmp_path)
    before, data = image.stat(), bytearray(image.read_bytes())
    data[-1] ^= 1
    image.write_bytes(data)
    os.utime(image, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert (image.stat().st_size, image.stat().st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    settings = NormalizationSettings(scope="fov")
    with pytest.raises(RunFolderError, match="RUN_FOLDER_STALE") as refused:
        fit_scaling(opened, settings, ["DNA"])
    assert refused.value.reason == "content"
    fit_scaling(opened, settings, ["DNA"], check_content=False)  # as the caller asked
