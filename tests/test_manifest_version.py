"""Manifest version "8" is written; "8", "7", "6" and "5" are read (Spec ADR 0008-0010; #609).

Version 8 is version 7 with each mask's content SHA-256 (``test_mask_content_recorded.py``).
Version 7 is version 6 with the required ``consumer_check`` record (Spec ADR 0009) and the
fields of planes and volumes (Spec ADR 0010: ``test_volume_record_runs.py``); a version 6
manifest is read as written, without them, and never holds one. Version 6 records the histogram
table's two digests, ``histogram_table_sha256`` (file bytes) and
``histogram_table_content_sha256`` (content, PQ6), both mandatory, and never ``csv_sha256``.
Version 5 (a ``plane_histograms.csv`` schema version 5 run) stays readable; its table is refused
where it would be read (``RunInputs.open``: ``RUN_FOLDER_VERSION`` with the fix), and the next run
recomputes every row and removes the old table. Every run is described, so its manifest carries
``experiment_description``; content verification is ``settings.verify_content`` with a
``content_sha256`` in every entry exactly when it is true. An older manifest ("1" before
v0.4.0, "2" and "3" of the undescribed runs, "4" of v0.5.1 with its schema version 4 table) is
refused with "run preprocessing again", never converted; a later one too. A refused manifest is
replaced by the next run, which reads every image again.
"""

import json
from dataclasses import replace

import pytest
from morphobricks_normalization import content_sha256

from described_tree import run_described
from histogram_goldens import DATA
from morphobricks_preprocessing import (
    RunInputs,
    RunInputsError,
    RunMode,
    read_manifest,
    write_manifest,
)
from morphobricks_preprocessing.manifest import ManifestFormatError, file_sha256
from morphobricks_preprocessing.manifest_versions import MANIFEST_VERSION, check_version
from older_manifests import as_version_6
from strict_tree import IMAGES, STRICT, TYX, write_experiment


@pytest.fixture
def experiment(tmp_path):
    return write_experiment(tmp_path)


def _data(out):
    return json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))


def _write(out, data):
    (out / "run_manifest.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("verify_content", [True, False])
def test_every_run_writes_version_7_with_its_description(experiment, verify_content):
    root, out = experiment
    mode = RunMode("restart", verify_content=verify_content)
    assert run_described(root, TYX, output_folder=out, mode=mode).written
    data = _data(out)
    assert data["manifest_version"] == MANIFEST_VERSION == "8"
    assert data["schema_version"] == "6" and "csv_sha256" not in data
    table = out / "plane_histograms.parquet"
    assert data["histogram_table_sha256"] == file_sha256(table)
    assert data["histogram_table_content_sha256"] == content_sha256(table)
    assert "pyarrow" in data["versions"]
    assert data["experiment_description"]["sha256"]
    assert data["settings"]["verify_content"] is verify_content
    assert all(bool(e.get("content_sha256")) is verify_content for e in data["files"])
    assert RunInputs.open(out).manifest.manifest_version == MANIFEST_VERSION


def test_turning_content_verification_off_recomputes_every_row(experiment):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out, mode=STRICT).written
    again = run_described(root, output_folder=out)
    assert again.written and again.read == () and again.unchanged == tuple(IMAGES)
    off = run_described(root, output_folder=out, mode=RunMode("restart", verify_content=False))
    assert off.written and off.read == tuple(IMAGES)
    assert off.rebuild_reason == "content verification (verify_content) was turned off"
    assert _data(out)["manifest_version"] == MANIFEST_VERSION


@pytest.mark.parametrize("version", ["1", "2", "3", "4", "9", "²"])
def test_any_other_version_is_refused_naming_the_fix(experiment, version):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    data = _data(out)
    data["manifest_version"] = version
    _write(out, data)
    with pytest.raises(ManifestFormatError, match=f"run manifest version {version};") as refused:
        read_manifest(out / "run_manifest.json")
    # A later version's run is never to be replaced by this one: update first (Spec A14).
    fix = "Update first" if version == "9" else "again into the same output folder"
    assert fix in str(refused.value)
    with pytest.raises(RunInputsError, match=f"run manifest version {version};") as raised:
        RunInputs.open(out)
    assert raised.value.code == "RUN_FOLDER_VERSION"  # Spec ADR 0007


def test_a_refused_older_manifest_is_replaced_by_the_next_run(experiment):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    data = _data(out)
    data["manifest_version"] = "2"
    del data["experiment_description"]
    _write(out, data)
    again = run_described(root, TYX, output_folder=out)
    assert again.written and again.read == tuple(IMAGES)  # nothing reused from it
    assert _data(out)["manifest_version"] == MANIFEST_VERSION


@pytest.mark.parametrize(
    "change, match",
    [
        ({"csv_sha256": "0" * 64}, "holds csv_sha256"),  # no alias in version 6 or 7
        ({"histogram_table_content_sha256": None}, "must be SHA-256 digests"),
        ({"histogram_table_content_sha256": ...}, "has no 'histogram_table_content_sha256'"),
        ({"histogram_table_sha256": ...}, "has no 'histogram_table_sha256'"),
    ],
)
def test_a_version_7_manifest_needs_both_digests_and_no_csv_sha256(experiment, change, match):
    _refused_when_changed(experiment, change, match)


def _refused_when_changed(experiment, change, match):
    """Run, change the manifest's keys (``...`` deletes one), and expect ``match`` on read."""
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    data = _data(out)
    for key, value in change.items():
        if value is ...:
            del data[key]
        else:
            data[key] = value
    _write(out, data)
    with pytest.raises(ManifestFormatError, match=match):
        read_manifest(out / "run_manifest.json")


def as_version_5(out):
    """Rewrite a run folder as a version 5 run: its manifest and a plane_histograms.csv."""
    data = as_version_6(_data(out))
    table = out / "plane_histograms.parquet"
    old = out / "plane_histograms.csv"
    old.write_bytes((DATA / "golden_float32.csv").read_bytes())
    table.unlink()
    data["manifest_version"] = data["schema_version"] = "5"
    del data["histogram_table_sha256"], data["histogram_table_content_sha256"]
    data["csv_sha256"] = file_sha256(old)
    _write(out, data)
    return old


def test_a_version_5_run_is_read_and_refused_with_the_fix_then_recomputed(experiment):
    # Owner decision 10: older manifests stay readable; the version 5 table is not (PQ7).
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    old = as_version_5(out)
    manifest = read_manifest(out / "run_manifest.json")
    assert (manifest.manifest_version, manifest.schema_version) == ("5", "5")
    assert manifest.histogram_table_sha256 == file_sha256(old)
    assert manifest.histogram_table_content_sha256 is None
    with pytest.raises(RunInputsError) as refused:
        RunInputs.open(out)
    assert refused.value.code == "RUN_FOLDER_VERSION"
    message = str(refused.value)
    assert str(old) in message and "histogram table version 5; this one reads 6" in message
    assert "again into the same output folder; nothing is converted" in message
    again = run_described(root, TYX, output_folder=out)
    assert again.written and again.read == tuple(IMAGES)  # every row recomputed
    assert again.rebuild_reason == "the earlier table uses a different format version"
    assert not old.exists() and (out / "plane_histograms.parquet").exists()
    assert any(r.startswith("plane_histograms.csv") for r in again.replaced), again.replaced
    assert RunInputs.open(out).manifest.manifest_version == MANIFEST_VERSION


def test_a_version_5_manifest_is_never_written(experiment, tmp_path):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    as_version_5(out)
    manifest = read_manifest(out / "run_manifest.json")
    with pytest.raises(ValueError, match="only a version 8 manifest"):
        write_manifest(manifest, tmp_path / "m.json")


def test_a_manifest_without_its_description_is_refused(experiment):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    data = _data(out)
    del data["experiment_description"]
    _write(out, data)
    with pytest.raises(ManifestFormatError, match="lacks it"):
        read_manifest(out / "run_manifest.json")


def test_the_content_hashes_must_match_verify_content(experiment, tmp_path):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out, mode=STRICT).written
    data = _data(out)
    data["files"][1]["content_sha256"] = None
    _write(out, data)
    with pytest.raises(ManifestFormatError, match=repr(IMAGES[1])):
        read_manifest(out / "run_manifest.json")
    assert run_described(root, TYX, output_folder=out, mode=STRICT).written
    strict = read_manifest(out / "run_manifest.json")
    unhashed = replace(strict, files=(replace(strict.files[0], content_sha256=None),))
    with pytest.raises(ValueError, match="exactly when verify_content is true"):
        write_manifest(unhashed, tmp_path / "m.json")
    assert not (tmp_path / "m.json").exists()


def test_check_version():
    for version in ("8", "7", "6", "5"):
        check_version(version, True, [("a.tif", "0" * 64)])
        check_version(version, False, [("a.tif", None)])
        with pytest.raises(ValueError, match="'a.tif'"):
            check_version(version, False, [("a.tif", "0" * 64)])
        with pytest.raises(ValueError, match="lacks it"):
            check_version(version, False, [], described=False)
    with pytest.raises(ValueError, match="'4' is not supported"):  # v0.5.1, table version 4
        check_version("4", True, [("a.tif", "0" * 64)])
    with pytest.raises(ValueError, match="'3' is not supported"):
        check_version("3", True, [("a.tif", "0" * 64)])


def test_a_version_6_manifest_is_read_as_written_without_a_consumer_check(experiment):
    # Spec ADR 0009: version 6 stays readable; nothing adds a consumer_check to it.
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    data = as_version_6(_data(out))
    _write(out, data)
    manifest = read_manifest(out / "run_manifest.json")
    assert (manifest.manifest_version, manifest.consumer_check) == ("6", None)
    assert RunInputs.open(out).manifest.manifest_version == "6"
    again = run_described(root, TYX, output_folder=out)
    assert again.written and again.read == ()  # its rows are reused: the same table version
    assert _data(out)["manifest_version"] == MANIFEST_VERSION


@pytest.mark.parametrize(
    "change, match",
    [
        ({"manifest_version": "6"}, "holds consumer_check"),  # version 6 never holds it
        ({"consumer_check": ...}, "has no 'consumer_check'"),  # required in version 7
        ({"consumer_check": {"consumer": None}}, "consumer_check is malformed"),
        ({"consumer_check": {"consumer": None, "available": ["b", "a"]}}, "unique and sorted"),
        ({"consumer_check": {"consumer": "toolx"}}, "exactly the keys"),
    ],
)
def test_the_consumer_check_is_read_strictly(experiment, change, match):
    _refused_when_changed(experiment, change, match)


def test_a_version_5_manifest_never_holds_a_consumer_check(experiment):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    as_version_5(out)
    data = _data(out)
    data["consumer_check"] = {"consumer": None, "available": []}
    _write(out, data)
    with pytest.raises(ManifestFormatError, match="version 5 but holds consumer_check"):
        read_manifest(out / "run_manifest.json")


def test_a_version_7_manifest_is_never_written_without_its_consumer_check(experiment, tmp_path):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    manifest = read_manifest(out / "run_manifest.json")
    with pytest.raises(ValueError, match="and its consumer_check is written"):
        write_manifest(replace(manifest, consumer_check=None), tmp_path / "m.json")
    assert not (tmp_path / "m.json").exists()


@pytest.mark.parametrize("digest", ["histogram_table_sha256", "histogram_table_content_sha256"])
def test_a_version_6_manifest_needs_both_digests(experiment, digest):
    root, out = experiment
    assert run_described(root, TYX, output_folder=out).written
    data = as_version_6(_data(out))
    del data[digest]
    _write(out, data)
    with pytest.raises(ManifestFormatError, match=f"has no '{digest}'"):
        read_manifest(out / "run_manifest.json")
