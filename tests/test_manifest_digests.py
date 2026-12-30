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
    assert found == {
        "discovery_report.json": [digest],
        "discovery_report.txt": [digest],
        "run_execution.json": [digest],  # the execution record names its generation (decision 51)
        "report_findings.json": [digest],
        "report.html": [digest] * 2,  # the page's <meta> and its provenance table
    }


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


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d + "junk",  # a correct digest followed by more text
        lambda d: d[:-1],  # truncated
        lambda d: d.upper(),  # another case
        lambda d: d + "\nRun manifest SHA-256: " + d,  # named twice
        lambda d: d + " ",  # padded
    ],
)
def test_a_digest_line_must_be_exactly_the_digest(out, change):
    # Review br FILE: the text reference is anchored and exactly 64 lower-case hex characters.
    text = out / "discovery_report.txt"
    digest = checked_manifest_digest(out)
    line = f"Run manifest SHA-256: {digest}"
    changed = text.read_text(encoding="utf-8").replace(
        line, f"Run manifest SHA-256: {change(digest)}"
    )
    text.write_text(changed, encoding="utf-8")
    with pytest.raises(AssertionError, match="discovery_report.txt"):
        checked_manifest_digest(out)


def test_the_execution_record_must_name_its_own_manifest(out):
    # Decision 51: the execution record names the manifest of its generation; a stale or
    # missing reference fails like the report's.
    record = out / "run_execution.json"
    data = json.loads(record.read_text(encoding="utf-8"))
    data["manifest_sha256"] = FAKE
    record.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="run_execution.json"):
        checked_manifest_digest(out)


def _page(out):
    return out / "report.html"


@pytest.mark.parametrize("where", ["meta", "text"])
def test_a_fabricated_digest_in_the_report_page_is_refused(out, where):
    # Review B5: the page's manifest reference is checked before any masking, in its <meta>
    # and wherever its text names it.
    digest = checked_manifest_digest(out)
    page = _page(out).read_text(encoding="utf-8")
    if where == "meta":
        page = page.replace(f'content="{digest}"', f'content="{FAKE}"', 1)
    else:
        row = '>Run manifest SHA-256</td><td class="long">'
        assert f"{row}{digest}" in page
        page = page.replace(f"{row}{digest}", f"{row}{FAKE}", 1)
    assert digest in page
    _page(out).write_text(page, encoding="utf-8")
    with pytest.raises(AssertionError, match="report.html"):
        checked_manifest_digest(out)


def test_a_report_page_without_its_reference_is_refused(out):
    page = _page(out).read_text(encoding="utf-8")
    digest = checked_manifest_digest(out)
    _page(out).write_text(page.replace(digest, ""), encoding="utf-8")
    with pytest.raises(AssertionError, match="report.html"):
        checked_manifest_digest(out)
