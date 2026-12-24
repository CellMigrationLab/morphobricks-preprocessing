"""What a next app needs of the pixel sizes: checked early and by its own guard.

Spec ADR 0009 (kind ``calibration``, P72, P115, P116, P130) and ADR 0010 (VC10, VZ14, VZ20,
VZ30, VZ35). Each test names the rows it covers.
"""

from __future__ import annotations

import importlib
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from consumer_tree import manifest_text, write_bundle
from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    ConsumerDimensionsNotAllowedError,
    FastStatements,
    RunInputs,
    RunInputsError,
    RunMode,
    capabilities_for,
    consumer_describe,
    dataset_describe,
    register_dataset,
    scan_dataset,
)
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.consumer_check import _spatial
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.consumer_rules import ImageFacts, offences
from morphobricks_preprocessing.manifest_checks import uncalibrated_text
from morphobricks_preprocessing.manifest_versions import MANIFEST_VERSION
from morphobricks_preprocessing.recorded_sizes import RecordedSize
from morphobricks_preprocessing.report import format_issues
from morphobricks_preprocessing.run import pipeline
from morphobricks_preprocessing.validation import error, warning
from older_manifests import as_version_6
from volume_tree import CALIBRATED, manifest_data, stack, write_manifest_data, write_ome

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
YX = AxisMapping("YX", "YX")
WARNING, REFUSED = "W_AXIS_UNCALIBRATED", "R_CONSUMER_DIMENSIONS_NOT_ALLOWED"
PLAIN = {"volume_support": "none", "mixed_volume_support": False, "requires_calibration": ()}


@pytest.fixture
def tree(tmp_path):
    """One calibrated plane image (a) and one without any size (b)."""
    root = tmp_path / "exp"
    write_ome(root / A, stack(), "YX", **CALIBRATED)
    write_ome(root / B, stack(start=7), "YX")
    return root, tmp_path / "out"


def run(tree, axes=None, **options):
    """Run; with ``axes``, checked for a consumer that requires them."""
    root, out = tree
    mode = RunMode("restart", consumer=ConsumerRequest(None, axes is None, ()))
    if axes is not None:
        text = manifest_text(
            requires_calibration=json.dumps(list(axes)), volume_support='"volumes"'
        )
        bundle = write_bundle(root.parent / "app", text)
        mode = RunMode("restart", consumer=ConsumerRequest("toolx", False, (("toolx", bundle),)))
    return run_described(root, YX, output_folder=out, mode=mode, **options)


def state_the_size(tree, size="0.2", unit="um"):
    """State b's X and Y in ``calibration.csv``, in the output folder."""
    tree[1].mkdir(exist_ok=True)
    lines = [f"{B},{axis},{size},{unit}" for axis in ("X", "Y")]
    text = "\n".join(["target,axis,size,unit", *lines, ""])
    (tree[1] / "calibration.csv").write_text(text, encoding="utf-8")


def test_p72a_a_plane_image_without_a_size_is_refused_early_by_name(tree):
    result = run(tree, "xyz")
    (issue,) = [i for i in result.issues if i.code == REFUSED]
    assert not result.written and result.read == ()
    assert "Tool X (toolx" in issue.message and issue.paths == (B,)
    assert f"x step unknown ({WARNING}, axis x), consumer requires x, y, z" in issue.message
    assert "y step unknown" in issue.message and "z step" not in issue.message
    assert "state the step in calibration.csv" in issue.action and "--exclude" in issue.action
    assert not (tree[1] / "run_manifest.json").exists()


def test_p130_the_z_step_concerns_no_plane_image_and_volumes_stay_refused(tree):
    assert run(tree, "z").written
    write_ome(tree[0] / "ctrl/rep1/v.ome.tif", stack(z=3), "ZYX", **CALIBRATED)
    result = run(tree, "z")
    assert not result.written
    assert "z_stacks_not_chosen" in {i.code for i in result.issues}


def test_p72c_p115_the_size_stated_in_calibration_csv_passes_and_is_fingerprinted(tree):
    prints = []
    for size in ("0.1", "0.2"):
        state_the_size(tree, size)
        assert run(tree, "xy").written
        prints.append(manifest_data(tree[1])["consumer_check"]["state_sha256"])
    assert prints[0] != prints[1]


def test_p115_a_size_changed_during_the_run_publishes_nothing(tree):
    state_the_size(tree, "0.1")
    result = run(tree, "x", progress=lambda *_: state_the_size(tree, "0.2"))
    (issue,) = [i for i in result.issues if i.code == "R_CONSUMER_MANIFEST_INVALID"]
    assert "E_CONSUMER_CHANGED_SINCE_CHECK: calibration.csv changed" in issue.message
    assert f"the pixel sizes of {B}" in issue.message and A not in issue.message
    assert not result.written and not (tree[1] / "run_manifest.json").exists()
    assert run(tree, "x").written  # checked again, for the file as it is now


def test_p72d_a_size_stated_in_pixels_is_no_length(tree):
    state_the_size(tree, "", "pixels")
    (issue,) = [i for i in run(tree, "x").issues if i.code == REFUSED]
    assert f"x step pixels ({WARNING}, axis x), consumer requires x" in issue.message


def test_p72e_vz20_vz30_without_a_check_the_run_is_published_with_one_warning(tree):
    result = run(tree)
    assert result.written
    (issue,) = [i for i in result.issues if i.code == WARNING]
    assert not issue.is_error and issue.paths == (B,)
    assert "1 image has no pixel size in a length unit such as micrometres along X and Y (X: 1" in (
        issue.message
    )
    assert "lengths and areas in these images can only be given in pixels" in issue.message
    assert "calibration.csv" in issue.action and "run preprocessing again" in issue.action
    report = json.loads((tree[1] / "discovery_report.json").read_text(encoding="utf-8"))
    assert [i["paths"] for i in report["issues"] if i["code"] == WARNING] == [[B]]
    with pytest.raises(ConsumerDimensionsNotAllowedError, match="x step unknown"):
        RunInputs.open(tree[1]).check_consumer("toolx", **{**PLAIN, "requires_calibration": ["x"]})


def test_vz30_a_run_stopped_by_a_changed_image_is_not_said_to_be_complete(tree, monkeypatch):
    real = pipeline.write_execution

    def then_changed(*args):
        real(*args)
        write_ome(tree[0] / A, stack(start=50), "YX", **CALIBRATED)  # while the run publishes

    monkeypatch.setattr(pipeline, "write_execution", then_changed)
    result = run(tree)
    found = {i.code: i.message for i in result.issues}
    assert not result.written and "Nothing was published" in found["source_changed_during_run"]
    assert "Intensities are not affected" in found[WARNING] and "complete" not in found[WARNING]


def test_vz30_an_image_that_lacks_one_axis_is_not_said_to_have_no_size(tree):
    tree[1].mkdir()
    line = f"target,axis,size,unit\n{B},X,0.5,um\n"
    (tree[1] / "calibration.csv").write_text(line, encoding="utf-8")
    (issue,) = [i for i in run(tree).issues if i.code == WARNING]
    assert issue.message.startswith(
        "1 image has no pixel size in a length unit such as micrometres along Y (Y: 1 image)."
    )


def test_vz30_the_counts_say_how_many_images_lack_each_axis():
    check = {"images": [{}, {}, {}], "counts": {"x": 3, "y": 2}}
    message, _ = uncalibrated_text(check)
    assert "along at least one of X and Y (X: 3 images, Y: 2 images)" in message


def test_the_terminal_names_a_few_images_first_and_keeps_the_serious_ones_in_view():
    paths = [f"c/r/i{n:02}.tif" for n in range(40)]
    missing = warning(WARNING, "40 images have no pixel size.", paths, "State it.")
    shown = format_issues([error("bad", "Stopped."), warning("odd", "Read this."), missing])
    first, *others = shown.split("\n\n")
    assert first.splitlines() == [
        "Warning: 40 images have no pixel size.",
        *(f"  - {path}" for path in paths[:3]),
        "  and 37 more: see the report",
        "  Suggested action: State it.",
    ]
    assert others == ["Error: Stopped.", "Warning: Read this."]
    assert format_issues([replace(missing, paths=missing.paths[:3])]).count("c/r/") == 3


def test_images_with_and_without_a_size_get_one_advice(tree):
    actions = {i.code: i.action for i in run(tree).issues}
    for code in (WARNING, "missing_pixel_size"):
        assert actions[code].startswith("If you know the size")
        assert actions[code].endswith("If pixels are enough, there is nothing to do.")


def test_check_says_how_many_images_have_no_pixel_size(tree, capsys):
    run(tree)  # described
    capsys.readouterr()
    main(["check", str(tree[0]), "--output", str(tree[1])])
    said = "Pixel size: 1 of 2 images has none in micrometres along X, Y or both."
    assert said in capsys.readouterr().out
    state_the_size(tree)
    main(["check", str(tree[0]), "--output", str(tree[1])])
    assert "Pixel size: " not in capsys.readouterr().out


def test_vz30_a_calibrated_run_has_no_warning(tree):
    state_the_size(tree)
    assert WARNING not in {i.code for i in run(tree).issues}


def test_vz30_the_report_page_says_it_once(tree):
    run(tree)
    page = (tree[1] / "report.html").read_text(encoding="utf-8")
    assert page.count("<h2>Give the pixel size") == 1
    assert f"of this kind ({WARNING})" not in page


def test_p116_an_invalid_record_never_passes_on_its_source():
    sizes = [RecordedSize("Z"), RecordedSize("Y", 0.1, "um", "header")]
    wrong = [*sizes, RecordedSize("X", 0.1, "s", "header"), RecordedSize("T")]
    with pytest.raises(ValueError, match="pixel size"):
        _spatial(wrong, ("Y", "X"), False)


def image(z=1, sizes=()):
    roles = {"Z": z, "Y": 6, "X": 8}
    return ImageFacts("c/b/t/v", "c/b/v.tif", roles, None, pixel_sizes=sizes)


def rules(**changes):
    open_rules = {"time_support": True, "volume_support": "volumes", "mixed_volume_support": True}
    return {**open_rules, "requires_calibration": ["z"], **changes}


def test_vz14_the_z_step_is_required_of_volumes_only():
    unknown = ({"role": "Z", "source": "unknown", "reason": WARNING},)
    ((offence,),) = offences(rules(), [image(5, unknown)])[0].values()
    assert (offence.kind, offence.text) == (
        "calibration",
        f"z step unknown ({WARNING}, axis z), consumer requires z",
    )
    assert offences(rules(), [image(5, ({"role": "Z", "source": "header", "reason": None},))])[
        0
    ] == ({})
    assert offences(rules(), [image(1)])[0] == {}


def test_a_required_axis_with_no_record_is_never_passed_over():
    assert offences(rules(requires_calibration=["x"]), [image(1)])[0]


def guard(tree):
    run(tree)
    return RunInputs.open(tree[1])


def test_vc10_the_guard_takes_a_run_that_fits(tree):
    inputs = guard(tree)
    for support in ("none", "planes", "volumes"):
        asked = {**PLAIN, "volume_support": support}
        assert inputs.check_consumer("toolx", **asked) is None
    assert inputs.check_consumer("toolx", **{**PLAIN, "requires_calibration": ["z"]}) is None


def test_vc10_the_guard_names_every_image_and_reads_no_pixel(tree):
    inputs = guard(tree)
    for path in (A, B):
        (tree[0] / path).unlink()
    with pytest.raises(RunInputsError) as found:
        inputs.check_consumer("toolx", **{**PLAIN, "requires_calibration": ["x", "y"]})
    assert found.value.code == REFUSED and "toolx" in str(found.value)
    assert B in str(found.value) and A not in str(found.value)


@pytest.mark.parametrize(
    ("support", "mixed", "refused"),
    [
        ("none", False, "Z = 5, consumer allows Z = 1"),
        ("planes", False, "v.tif"),
        ("planes", True, None),
        ("volumes", False, "v.tif"),
        ("volumes", True, None),
    ],
)
def test_vc10_the_guard_of_volumes_and_mixed_runs(support, mixed, refused):
    """On image sizes alone: no run holds a volume yet."""

    def fov(name, z):
        key = ("c", "b", "t", name)
        return SimpleNamespace(
            key=key, relative_path=f"{name}.tif", z_count=z, t_count=1, c_count=1
        )

    inputs = SimpleNamespace(
        manifest=SimpleNamespace(manifest_version=MANIFEST_VERSION),
        fovs=lambda: (fov("v", 5), fov("p", 1)),
        _facts=lambda fov: (),
    )
    asked = {**PLAIN, "volume_support": support, "mixed_volume_support": mixed}
    if refused is None:
        assert RunInputs.check_consumer(inputs, "toolx", **asked) is None
        return
    with pytest.raises(ConsumerDimensionsNotAllowedError, match=refused):
        RunInputs.check_consumer(inputs, "toolx", **asked)


@pytest.mark.parametrize(
    "change",
    [
        {"volume_support": True},
        {"volume_support": "some"},
        {"mixed_volume_support": 1},
        {"mixed_volume_support": 1, "volume_support": "volumes"},
        {"mixed_volume_support": True},
        {"requires_calibration": ["t"]},
        {"requires_calibration": ["x", "x"]},
        {"requires_calibration": None},
        {"requires_calibration": [["x"]]},
    ],
)
def test_vc10_rules_no_manifest_could_declare_are_an_argument_error(tree, change):
    with pytest.raises(ValueError, match="must|but") as found:
        guard(tree).check_consumer("toolx", **{**PLAIN, **change})
    assert not isinstance(found.value, RunInputsError)


def test_an_older_run_is_never_read_as_calibrated_or_not(tree):
    run(tree)
    write_manifest_data(tree[1], as_version_6(manifest_data(tree[1])))
    inputs = RunInputs.open(tree[1])
    assert inputs.check_consumer("toolx", **PLAIN) is None
    with pytest.raises(RunInputsError, match="Run preprocessing again"):
        inputs.check_consumer("toolx", **{**PLAIN, "requires_calibration": ["x"]})


def test_vz35_the_resolver_takes_whole_volumes_only_from_a_volumes_consumer():
    assert [capabilities_for(s).volume_support for s in ("none", "planes", "volumes")] == [
        False,
        False,
        True,
    ]
    assert capabilities_for("none", rgb_support=True).rgb_support
    with pytest.raises(ValueError, match="volume_support"):
        capabilities_for(False)


def describe(tree, monkeypatch=None):
    """Register a fast description for a consumer that requires X and Y."""
    root, out = tree
    text = manifest_text(requires_calibration='["x", "y"]')
    bundle = write_bundle(root.parent / "app", text)
    if monkeypatch is not None:
        first = consumer_describe.describe_gate

        def then_edited(*args, **options):
            gate = first(*args, **options)
            state_the_size(tree, "0.2")
            return gate

        monkeypatch.setattr(dataset_describe, "describe_gate", then_edited)
    statements = FastStatements(
        channels=("ch0",),
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-01-01",
    )
    return register_dataset(
        scan_dataset(root, out),
        statements,
        consumer="toolx",
        consumer_manifests=[("toolx", bundle)],
    )


def test_p72a_describe_refuses_before_the_description_is_written(tree):
    found = describe(tree)
    (issue,) = [i for i in found.issues if i.code == REFUSED]
    assert not found.published and "x step unknown" in issue.message and issue.paths == (B,)
    state_the_size(tree)
    assert describe(tree).published


def test_p115_a_size_changed_before_the_description_is_written(tree, monkeypatch):
    state_the_size(tree, "0.1")
    found = describe(tree, monkeypatch)
    assert not found.published and not (tree[1] / "morphobricks.toml").exists()
    assert "calibration.csv changed" in found.issues[-1].message


@pytest.fixture
def package(tmp_path, monkeypatch):
    """Return a function that writes an importable package shipping a consumer manifest."""
    monkeypatch.syspath_prepend(tmp_path / "site")

    def write(name, text):
        folder = tmp_path / "site" / name
        folder.mkdir(parents=True)
        (folder / "__init__.py").write_text("")
        (folder / "morphobricks_consumer.toml").write_text(text, encoding="utf-8")
        importlib.invalidate_caches()  # the folder is new since the last import
        return name

    return write


def test_the_guard_reads_the_rules_of_the_packages_own_file(tree, package):
    """``check_consumer_file`` passes and refuses as ``check_consumer`` does with those values."""
    assert run(tree).written
    inputs = RunInputs.open(tree[1])
    assert inputs.check_consumer_file(package("toolx_plain", manifest_text())) is inputs
    asks = package("toolx_asks", manifest_text(requires_calibration='["x"]'))
    with pytest.raises(ConsumerDimensionsNotAllowedError) as by_file:
        inputs.check_consumer_file(asks)
    with pytest.raises(ConsumerDimensionsNotAllowedError) as by_values:
        inputs.check_consumer("toolx", **{**PLAIN, "requires_calibration": ["x"]})
    assert str(by_file.value) == str(by_values.value) and B in str(by_file.value)
    broken = package("toolx_broken", manifest_text(volume_support='"some"'))
    with pytest.raises(ValueError, match=r"of toolx_broken is not valid: E_ENUM at .*'some'"):
        inputs.check_consumer_file(broken)
