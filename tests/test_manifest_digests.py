"""The route tests' digest check refuses a wrong or missing manifest SHA-256 (bm B1, L33)."""

from __future__ import annotations

import json

import pytest

import morphobricks_preprocessing as mp
from manifest_digests import checked_manifest_digest, manifest_references
from test_python_api import experiment, fast

FAKE = "0" * 64


@pytest.fixture
def out(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    assert mp.register_dataset(mp.scan_dataset(root, out), fast()).published
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    return out


def test_a_written_run_names_its_own_manifest_sha256(out):
    digest = checked_manifest_digest(out)
    found = manifest_references(out)
    assert found == {"discovery_report.json": [digest], "discovery_report.txt": [digest]}


def _report(out):
    return out / "discovery_report.json"


def test_a_fabricated_digest_in_the_record_is_refused(out):
    data = json.loads(_report(out).read_text(encoding="utf-8"))
    data["manifest_sha256"] = FAKE
    _report(out).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="discovery_report.json"):
        checked_manifest_digest(out)


def test_a_fabricated_digest_in_the_text_report_is_refused(out):
    text = out / "discovery_report.txt"
    digest = checked_manifest_digest(out)
    text.write_text(text.read_text(encoding="utf-8").replace(digest, FAKE), encoding="utf-8")
    with pytest.raises(AssertionError, match="discovery_report.txt"):
        checked_manifest_digest(out)


def test_a_missing_reference_is_refused(out):
    data = json.loads(_report(out).read_text(encoding="utf-8"))
    del data["manifest_sha256"]
    _report(out).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="discovery_report.json"):
        checked_manifest_digest(out)


def test_a_changed_manifest_no_longer_matches_its_references(out):
    manifest = out / "run_manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    with pytest.raises(AssertionError):
        checked_manifest_digest(out)
