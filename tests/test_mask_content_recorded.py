"""The run records each mask's content SHA-256 (manifest version 8, issue #609)."""

import json
import os
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import RunInputs, versions
from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.manifest import ManifestFormatError, RunManifest, read_manifest
from morphobricks_preprocessing.manifest_versions import MANIFEST_VERSION, check_mask_content
from morphobricks_preprocessing.mask_scan import MASK_REPORT_FILENAME
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.source_content import source_content_sha256
from morphobricks_preprocessing.versions import OLDEST_ROWS, ROW_PACKAGES
from older_manifests import as_version_6, as_version_7

YX = prefill_mapping("YX")


@pytest.fixture
def tree(tmp_path):
    root, masks = tmp_path / "exp", tmp_path / "masks"
    for name in ("a", "b"):
        for path in (root / f"ctrl/{name}.tif", masks / f"Cells/ctrl/{name}.tif"):
            path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(path, np.eye(8, dtype=np.uint16), metadata={"axes": "YX"})
    return root, masks


def _run(tree, out, verify=True):
    mode = RunMode(verify_content=verify)
    result = run_described(tree[0], YX, output_folder=out, masks_folder=tree[1], mode=mode)
    assert result.written
    return json.loads(result.manifest_path.read_text("utf-8"))


def _touch(path):
    os.utime(path, ns=(1, path.stat().st_mtime_ns + 10**9))


def _edit(path):
    tifffile.imwrite(path, np.ones((8, 8), np.uint16), metadata={"axes": "YX"})
    _touch(path)


def test_a_stale_mask_says_touched_or_content_as_an_image_does(tree, tmp_path):
    out = tmp_path / "out"
    data = _run(tree, out)
    one, two = (tree[1] / m["path"] for m in data["masks"]["files"])
    assert [m["content_sha256"] for m in data["masks"]["files"]] == [
        source_content_sha256(one),
        source_content_sha256(two),
    ]
    assert "content_sha256" not in json.dumps(data["experiment_description"])  # once
    _touch(one)
    _edit(two)
    with pytest.raises(RunFolderError) as raised:
        RunInputs.open(out)
    paths = [m["path"] for m in data["masks"]["files"]]
    assert raised.value.reasons == dict(zip(paths, ("touched", "content"), strict=True))
    with pytest.raises(RunFolderError) as raised:
        RunInputs.open(out, verify_content=False)
    assert set(raised.value.reasons.values()) == {"fingerprint"}  # nothing is hashed


def test_a_mask_that_is_gone_is_told_by_its_fingerprint(tree, tmp_path):
    out = tmp_path / "out"
    path = _run(tree, out)["masks"]["files"][0]["path"]
    (tree[1] / path).unlink()
    with pytest.raises(RunFolderError) as raised:
        RunInputs.open(out)
    assert raised.value.reasons == {path: "fingerprint"}


def test_a_run_without_content_checks_records_no_mask_content(tree, tmp_path):
    data = _run(tree, tmp_path / "out", verify=False)
    assert all("content_sha256" not in m for m in data["masks"]["files"])


@pytest.mark.parametrize("verify", [True, False])
def test_a_mask_content_other_than_the_run_says_is_refused(tree, tmp_path, verify):
    out = tmp_path / "out"
    data = _run(tree, out, verify=verify)
    entry = data["masks"]["files"][1]
    if verify:
        del entry["content_sha256"]
    else:
        entry["content_sha256"] = "0" * 64
    (out / "run_manifest.json").write_text(json.dumps(data), "utf-8")
    with pytest.raises(ManifestFormatError, match="content_sha256"):
        read_manifest(out / "run_manifest.json")
    with pytest.raises(ValueError, match="does not agree"):  # nor does the writer write it
        check_mask_content(data["masks"], "8", verify)


def test_a_version_7_run_opens_and_its_mask_report_is_kept(tree, tmp_path):
    out = tmp_path / "out"
    whole = _run(tree, out)
    data = as_version_7(json.loads(json.dumps(whole)))
    (out / "run_manifest.json").write_text(json.dumps(data, indent=2), "utf-8")
    assert RunInputs.open(out).manifest.manifest_version == "7"
    _touch(tree[1] / data["masks"]["files"][0]["path"])
    with pytest.raises(RunFolderError) as raised:
        RunInputs.open(out)
    assert set(raised.value.reasons.values()) == {"fingerprint"}  # it recorded no content
    again = _run(tree, out)
    data = as_version_7(again)
    (out / "run_manifest.json").write_text(json.dumps(data, indent=2), "utf-8")
    (out / MASK_REPORT_FILENAME).write_text("{}", "utf-8")
    assert _run(tree, out)["manifest_version"] == MANIFEST_VERSION
    assert (out / MASK_REPORT_FILENAME).exists()  # the masks are the same


@pytest.mark.parametrize("verify", [True, False])
@pytest.mark.parametrize(("release", "kept"), [("0.11.3", False), ("0.12.0", True)])
def test_a_version_7_run_updated_in_place_records_the_masks_content(
    tree, tmp_path, monkeypatch, release, kept, verify
):
    """Rows of v0.12.0 on are kept (#837), not those of v0.11.3; the masks are hashed anyway."""
    out, name = tmp_path / "out", ROW_PACKAGES[0]
    monkeypatch.setitem(versions.ROW_VALUES_SINCE, name, "0.12.0")
    monkeypatch.setitem(versions._LOADED, name, release)
    data = as_version_7(_run(tree, out, verify=verify))
    (out / "run_manifest.json").write_text(json.dumps(data, indent=2), "utf-8")
    monkeypatch.setitem(versions._LOADED, name, "0.12.1")
    mode = RunMode(verify_content=verify)
    again = run_described(tree[0], YX, output_folder=out, masks_folder=tree[1], mode=mode)
    assert again.written and again.read == (() if kept else ("ctrl/a.tif", "ctrl/b.tif"))
    assert (again.rebuild_reason is None) == kept
    manifest = RunInputs.open(out).manifest
    assert manifest.manifest_version == MANIFEST_VERSION
    assert manifest.versions.get(OLDEST_ROWS.format(name)) == ("0.12.0" if kept else None)
    found = {m["path"]: m.get("content_sha256") for m in manifest.masks["files"]}
    now = {path: source_content_sha256(tree[1] / path) if verify else None for path in found}
    assert found == now and len(found) == 2  # with verify_content off, none is claimed


def test_a_version_7_manifest_with_mask_content_is_refused(tree, tmp_path):
    out = tmp_path / "out"
    data = _run(tree, out)
    data["manifest_version"] = "7"
    (out / "run_manifest.json").write_text(json.dumps(data), "utf-8")
    with pytest.raises(ManifestFormatError, match="content_sha256"):
        read_manifest(out / "run_manifest.json")


def test_a_run_of_versions_8_7_and_6_gives_its_data_and_digest_as_read(tree, tmp_path):
    """A tool that compares the manifest of a run it opened: to_dict takes only version 8."""
    out = tmp_path / "out"
    digests = set()
    for older in (None, as_version_7, as_version_6):
        data = _run(tree, out)
        if older is not None:
            older(data)
            (out / "run_manifest.json").write_text(json.dumps(data), "utf-8")
        opened = RunInputs.open(out).manifest
        published = read_manifest(out / "run_manifest.json")
        assert opened.recorded_data() == published.recorded_data() == data
        assert opened.recorded_sha256() == published.recorded_sha256()
        digests.add(opened.recorded_sha256())
        if older is None:
            assert opened.to_dict() == data
        else:
            with pytest.raises(ValueError, match="only a version 8 manifest"):
                opened.to_dict()
    assert len(digests) == 3


def test_the_data_as_read_is_not_given_for_an_older_manifest_changed_since(tree, tmp_path):
    data = as_version_6(_run(tree, tmp_path / "out"))
    manifest = RunManifest.from_dict(data)
    manifest.recorded_data()["files"].clear()  # a copy: the manifest keeps its own
    assert manifest.recorded_data() == data
    with pytest.raises(ValueError, match="not one as read"):
        replace(manifest, written_at="").recorded_data()
