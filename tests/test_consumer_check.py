"""The consumer check of a run and of a description (Spec ADR 0009): early, named, recorded.

No pick: nothing is checked and the run manifest records the available consumers (O1). A pick
is refused before any pixel is read, naming the consumer, and the run publishes nothing; a pass
is recorded as ``consumer_check`` and re-checked just before the commit.
"""

import json

import pytest

from consumer_tree import install_package, manifest_text, write_bundle
from described_tree import describe_tree, run_described
from morphobricks_preprocessing import RunMode
from morphobricks_preprocessing.consumer_record import recorded_consumer_check, state_sha256
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.manifest_versions import MANIFEST_VERSION
from strict_tree import IMAGES, TYX, write_experiment


@pytest.fixture
def experiment(tmp_path):
    return write_experiment(tmp_path)  # three 2 x 8 x 8 time-lapses (T = 2)


def _record(out):
    data = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    return data["manifest_version"], data["consumer_check"]


def _mode(consumer=None, bundles=(), no_consumer=False):
    return RunMode("restart", consumer=ConsumerRequest(consumer, no_consumer, tuple(bundles)))


def test_without_a_pick_nothing_is_checked_and_the_available_are_recorded(experiment, tmp_path):
    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text(time_support=False))
    result = run_described(root, TYX, output_folder=out, mode=_mode(bundles=[("toolx", bundle)]))
    assert result.written and not [i for i in result.issues if "CONSUMER" in i.code]
    assert _record(out) == (MANIFEST_VERSION, {"consumer": None, "available": ["toolx"]})


def test_the_default_run_records_no_consumer(experiment):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    assert _record(out) == (MANIFEST_VERSION, {"consumer": None, "available": []})


def test_a_refused_consumer_stops_the_run_before_any_pixel(experiment, tmp_path):
    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text(time_support=False))
    result = run_described(root, TYX, output_folder=out, mode=_mode("toolx", [("toolx", bundle)]))
    assert not result.written and result.read == ()
    refused = [i for i in result.issues if i.code == "R_CONSUMER_DIMENSIONS_NOT_ALLOWED"]
    assert len(refused) == 1 and set(refused[0].paths) == set(IMAGES)
    assert "Tool X (toolx" in refused[0].message and "T = 2, consumer allows T = 1" in (
        refused[0].message
    )
    assert "--exclude" in refused[0].action and "no time-point selection" in refused[0].action
    assert not (out / "run_manifest.json").exists()


def test_a_passed_check_is_recorded_in_the_checked_form(experiment, tmp_path):
    root, out = experiment
    text = manifest_text(multichannel_support=False, max_channels=1)
    bundle = write_bundle(tmp_path / "app", text)
    result = run_described(root, TYX, output_folder=out, mode=_mode("toolx", [("toolx", bundle)]))
    assert result.written
    version, record = _record(out)
    assert version == MANIFEST_VERSION and recorded_consumer_check(record) == record
    assert record["consumer"] == "toolx" and record["outcome"] == "passed"
    assert record["sources"] == [{"kind": "bundled", "path": str(bundle)}]
    assert record["dimensions"]["max_channels"] == 1 and "min_channels" not in record["dimensions"]
    assert record["snapshot_members_sha256"] is None
    assert len(record["state_sha256"]) == 64


def test_an_unknown_consumer_is_not_found_naming_the_available(experiment, tmp_path):
    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text())
    result = run_described(root, TYX, output_folder=out, mode=_mode("ToolX", [("toolx", bundle)]))
    refused = [i for i in result.issues if i.code == "R_CONSUMER_NOT_FOUND"]
    assert not result.written and len(refused) == 1
    assert "Available: toolx" in refused[0].message and "found: toolx" in refused[0].message


def test_a_conflict_is_refused_with_every_candidate(experiment, tmp_path, monkeypatch):
    root, out = experiment
    site = tmp_path / "site"
    install_package(site, manifest_text())
    monkeypatch.syspath_prepend(str(site))
    bundle = write_bundle(tmp_path / "app", manifest_text(time_support=True, rgb_support=False))
    result = run_described(root, TYX, output_folder=out, mode=_mode("toolx", [("toolx", bundle)]))
    refused = [i for i in result.issues if i.code == "R_CONSUMER_MANIFEST_CONFLICT"]
    assert not result.written and len(refused) == 1
    assert "package tool-x 1.0" in refused[0].message and str(bundle) in refused[0].message


def test_a_package_consumer_is_checked_from_its_installation(experiment, tmp_path, monkeypatch):
    root, out = experiment
    site = tmp_path / "site"
    install_package(site, manifest_text())
    monkeypatch.syspath_prepend(str(site))
    assert run_described(root, TYX, output_folder=out, mode=_mode("toolx")).written
    record = _record(out)[1]
    assert record["sources"] == [{"kind": "package", "distribution": "tool-x", "version": "1.0"}]


def test_a_manifest_changed_during_the_run_publishes_nothing(experiment, tmp_path):
    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text())

    def change(done, total, path):
        bundle.write_bytes(manifest_text(display_name="Tool X 2").encode())

    result = run_described(
        root,
        TYX,
        output_folder=out,
        mode=_mode("toolx", [("toolx", bundle)]),
        progress=change,
    )
    refused = [i for i in result.issues if i.code == "R_CONSUMER_MANIFEST_INVALID"]
    assert not result.written and len(refused) == 1
    assert "E_CONSUMER_CHANGED_SINCE_CHECK" in refused[0].message
    assert not (out / "run_manifest.json").exists()


def test_the_pick_is_never_taken_from_the_earlier_run(experiment, tmp_path):
    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text())
    assert run_described(root, TYX, output_folder=out, mode=_mode("toolx", [("toolx", bundle)]))
    assert _record(out)[1]["consumer"] == "toolx"
    assert run_described(root, output_folder=out).written
    assert _record(out)[1] == {"consumer": None, "available": []}


def test_the_fingerprint_binds_the_exact_state():
    from morphobricks_preprocessing.consumer_rules import ImageFacts

    image = ImageFacts("c/r/t/a", "c/r/t/a.tif", {"T": 2, "Y": 8, "X": 8}, "channel")
    args = ("toolx", "a" * 64, [{"kind": "bundled", "path": "b.toml"}])
    one = state_sha256(*args, [image], [], None)
    assert one == state_sha256(*args, [image], [], None)
    assert one != state_sha256(*args, [image], ["c/r/t/b.tif"], None)
    longer = ImageFacts("c/r/t/a", "c/r/t/a.tif", {"T": 3, "Y": 8, "X": 8}, "channel")
    assert one != state_sha256(*args, [longer], [], None)


def test_describe_with_a_consumer_is_refused_and_publishes_nothing(experiment, tmp_path):
    from morphobricks_preprocessing import FastStatements, register_dataset, scan_dataset

    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text(time_support=False))
    statements = FastStatements(
        channels=("ch0",),
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-01-01",
    )
    found = register_dataset(
        scan_dataset(root, out),
        statements,
        consumer="toolx",
        consumer_manifests=[("toolx", bundle)],
    )
    assert not found.published and not (out / "morphobricks.toml").exists()
    assert [i.code for i in found.issues] == ["R_CONSUMER_DIMENSIONS_NOT_ALLOWED"]
    passed = register_dataset(
        scan_dataset(root, out),
        statements,
        consumer="toolx",
        consumer_manifests=[("toolx", write_bundle(tmp_path / "ok", manifest_text()))],
    )
    assert passed.published, (passed.issues, passed.blockers)
    assert b"toolx" not in (out / "morphobricks.toml").read_bytes()  # no routing (O8, sec. 1)


def test_describe_tree_and_run_with_no_consumer_option(experiment):
    root, out = experiment
    describe_tree(root, out, TYX)
    mode = _mode(no_consumer=True)
    assert run_described(root, TYX, output_folder=out, mode=mode).written
    assert _record(out)[1] == {"consumer": None, "available": []}


@pytest.mark.parametrize(
    "options",
    [
        ["--consumer", "toolx", "--no-consumer"],
        ["--consumer", "toolx", "--consumer", "other"],
    ],
)
@pytest.mark.parametrize("command", ["run", "describe"])
def test_conflicting_picks_are_a_usage_error(experiment, command, options, capsys):
    from morphobricks_preprocessing.cli import main

    root, _ = experiment
    with pytest.raises(SystemExit) as stopped:
        main([command, str(root), *options])
    assert stopped.value.code == 2
    assert "--consumer" in capsys.readouterr().err


def test_a_malformed_bundle_option_is_a_usage_error(experiment, capsys):
    from morphobricks_preprocessing.cli import main

    root, _ = experiment
    with pytest.raises(SystemExit) as stopped:
        main(["run", str(root), "--consumer-manifest", "no-equals-sign"])
    assert stopped.value.code == 2


# --- the pinned re-check, each reason on its own (review of PR #684) -----------------------


def _pinned(tmp_path, text=None):
    from morphobricks_preprocessing.consumer_check import CheckState, first_check
    from morphobricks_preprocessing.consumer_rules import ImageFacts

    bundle = write_bundle(tmp_path / "app", text or manifest_text())
    request = ConsumerRequest("toolx", False, (("toolx", str(bundle)),))
    state = CheckState((ImageFacts("c/b/t/a", "c/a.tif", {"T": 2}, "channel"),))
    outcome = first_check(request, state, path_entries=[])
    assert outcome.pin is not None
    return bundle, request, state, outcome.pin


def _again(request, pin, state, entries=()):
    from morphobricks_preprocessing.consumer_check import recheck

    refused = recheck(request, pin, state, path_entries=list(entries))
    return [(i.code, i.message) for i in refused]


def test_an_unchanged_pin_passes_the_recheck(tmp_path):
    bundle, request, state, pin = _pinned(tmp_path)
    assert _again(request, pin, state) == []


def test_a_consumer_gone_at_the_recheck_is_not_found(tmp_path):
    _, _, state, pin = _pinned(tmp_path)
    ((code, message),) = _again(ConsumerRequest("toolx"), pin, state)
    assert code == "R_CONSUMER_NOT_FOUND" and pin.manifest_sha256 in message


def test_a_conflict_at_the_recheck_is_a_conflict(tmp_path):
    bundle, request, state, pin = _pinned(tmp_path)
    other = write_bundle(tmp_path / "other", manifest_text(display_name="Tool X 2"))
    two = ConsumerRequest("toolx", False, (*request.manifests, ("toolx", str(other))))
    ((code, message),) = _again(two, pin, state)
    assert code == "R_CONSUMER_MANIFEST_CONFLICT" and "E_CONSUMER_CHANGED_SINCE_CHECK" in message


def test_a_search_incomplete_at_the_recheck_is_invalid_for_that_reason_only(tmp_path):
    _, request, state, pin = _pinned(tmp_path)
    broken = tmp_path / "site/other-1.dist-info"
    broken.mkdir(parents=True)
    (broken / "METADATA").write_text("Name: other\nVersion: 1\n")
    (broken / "entry_points.txt").write_bytes(b"\xff\xfe")  # not text: it cannot be read
    ((code, message),) = _again(request, pin, state, [str(tmp_path / "site")])
    assert code == "R_CONSUMER_MANIFEST_INVALID"
    assert message.count("E_CONSUMER_CHANGED_SINCE_CHECK") == 1
    assert "no longer validates" in message and "candidate completeness unknown" in message


def test_other_valid_bytes_at_the_recheck_are_named(tmp_path):
    bundle, request, state, pin = _pinned(tmp_path)
    bundle.write_bytes(manifest_text(display_name="Tool X 2").encode())
    ((code, message),) = _again(request, pin, state)
    assert code == "R_CONSUMER_MANIFEST_INVALID"
    assert message.count("E_CONSUMER_CHANGED_SINCE_CHECK") == 1
    assert f"checked with SHA-256 {pin.manifest_sha256}, now" in message


def test_the_same_bytes_from_another_source_at_the_recheck_are_named(tmp_path):
    bundle, _, state, pin = _pinned(tmp_path)
    moved = write_bundle(tmp_path / "moved", bundle.read_text())
    ((code, message),) = _again(
        ConsumerRequest("toolx", False, (("toolx", str(moved)),)), pin, state
    )
    assert code == "R_CONSUMER_MANIFEST_INVALID"
    assert message.count("E_CONSUMER_CHANGED_SINCE_CHECK") == 1
    assert f"now bundled file {moved}" in message


def test_another_state_at_the_recheck_is_named(tmp_path):
    from dataclasses import replace

    _, request, state, pin = _pinned(tmp_path)
    ((code, message),) = _again(request, pin, replace(state, excluded=("c/b.tif",)))
    assert code == "R_CONSUMER_MANIFEST_INVALID"
    assert message.count("E_CONSUMER_CHANGED_SINCE_CHECK") == 1
    assert "exclusions or calibration changed" in message


def test_the_recheck_lists_every_reason_found(tmp_path):
    from dataclasses import replace

    bundle, request, state, pin = _pinned(tmp_path)
    bundle.write_bytes(manifest_text(display_name="Tool X 2").encode())
    ((code, message),) = _again(request, pin, replace(state, excluded=("c/b.tif",)))
    assert code == "R_CONSUMER_MANIFEST_INVALID"
    assert message.count("E_CONSUMER_CHANGED_SINCE_CHECK") == 2
    assert "now [" in message and "exclusions or calibration changed" in message


# --- the describe re-check, fast and strict ------------------------------------------------


def _changing_recheck(monkeypatch, bundle):
    """Change the bundle's bytes just before the describe re-check runs."""
    from morphobricks_preprocessing import consumer_describe

    real = consumer_describe.recheck

    def changed(*args, **kwargs):
        bundle.write_bytes(manifest_text(display_name="Tool X 2").encode())
        return real(*args, **kwargs)

    monkeypatch.setattr(consumer_describe, "recheck", changed)


def _refused_at_recheck(found, out):
    assert not found.published and not (out / "morphobricks.toml").exists()
    codes = [i.code for i in found.issues]
    assert codes == ["R_CONSUMER_MANIFEST_INVALID"], found.issues
    assert "E_CONSUMER_CHANGED_SINCE_CHECK" in found.issues[0].message


def test_a_fast_description_is_rechecked_before_it_is_written(experiment, tmp_path, monkeypatch):
    from morphobricks_preprocessing import FastStatements, register_dataset, scan_dataset

    root, out = experiment
    bundle = write_bundle(tmp_path / "app", manifest_text())
    _changing_recheck(monkeypatch, bundle)
    statements = FastStatements(
        channels=("ch0",),
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-01-01",
    )
    found = register_dataset(
        scan_dataset(root, out),
        statements,
        consumer="toolx",
        consumer_manifests=[("toolx", bundle)],
    )
    _refused_at_recheck(found, out)


def test_a_strict_description_is_rechecked_before_it_is_written(tmp_path, monkeypatch):
    import morphobricks_preprocessing as mp
    from test_python_api import _ome, _strict_answers

    root, out = tmp_path / "experiment", tmp_path / "out"
    for j in (1, 2):
        _ome(root / "ctrl" / "repeat_1" / f"i{j}.tif", ("DAPI", "Actin"), seed=j)
    scan = mp.scan_dataset(root, out)
    answers = _strict_answers(scan, {"ctrl": ("DNA", "ACTIN")})
    axes = mp.AxisMapping("CYX", ("C", "Y", "X"))
    bundle = write_bundle(tmp_path / "app", manifest_text())
    passed = mp.describe_dataset(
        scan, answers, axes=axes, consumer="toolx", consumer_manifests=[("toolx", bundle)]
    )
    assert passed.ready, (passed.blockers, passed.issues)
    _changing_recheck(monkeypatch, bundle)
    found = mp.register_dataset(
        scan, answers, axes=axes, consumer="toolx", consumer_manifests=[("toolx", bundle)]
    )
    _refused_at_recheck(found, out)


def test_describe_and_register_take_the_same_arguments_in_the_same_order():
    import inspect

    from morphobricks_preprocessing import describe_dataset, register_dataset

    assert list(inspect.signature(describe_dataset).parameters) == list(
        inspect.signature(register_dataset).parameters
    )
