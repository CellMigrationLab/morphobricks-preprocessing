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
    assert _record(out) == ("7", {"consumer": None, "available": ["toolx"]})


def test_the_default_run_records_no_consumer(experiment):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    assert _record(out) == ("7", {"consumer": None, "available": []})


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
    assert version == "7" and recorded_consumer_check(record) == record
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
