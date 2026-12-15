"""The HTML report page (issue #573, docs/developer/design/html-report.md).

What these tests hold: the page belongs to one verified generation (B1), is published with it
(B2), shows the masks' states honestly (B3), reads its vignettes within fixed limits and never
from a changed image (B4), recomputes the run's findings exactly (B5), and is self-contained,
escaped and free of absolute paths (section 7).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import numpy as np
import pytest

from described_tree import check_masks, run_described
from morphobricks_preprocessing import prefill_mapping, report_kit
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.image_qc import METRICS
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.report_page import MAX_PAGE_BYTES, failure_page
from morphobricks_preprocessing.report_page_model import CHECKED, NO_LONGER, RECOMPUTED, scrub
from morphobricks_preprocessing.report_page_qc import QC_METRICS, metric_info
from morphobricks_preprocessing.report_page_source import (
    RUN_NOTE,
    ReportSourceError,
    recorded_page_inputs,
)
from morphobricks_preprocessing.report_page_vignettes import MAX_IMAGES, MAX_READS, vignettes
from morphobricks_preprocessing.run import pipeline, report_step
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run

ASSETS = Path(report_kit.__file__).parent / "report_assets"
BUNDLE_SHA256 = "79542150855a52c567260e3137095dbe2b744e6d702a5cabe67da246942fba7a"
SECTIONS = (
    "glance",
    "data",
    "identity",
    "repeats",
    "images",
    "qc",
    "masks",
    "conditions",
    "limits",
    "provenance",
)


def _no_vignettes(inputs, findings):
    return vignettes((), Path("."), None, False)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("report")
    return make_clean_run(folder, axes="CYX", shape=(2, 32, 32), mask_types=("Cells",))


def _page(out: Path) -> str:
    return (out / REPORT_HTML_FILENAME).read_text(encoding="utf-8")


def _before_scripts(page: str) -> str:
    return page.split("<script", 1)[0]


def test_the_plotly_bundle_is_morphocoverages_byte_for_byte():
    bundle = (ASSETS / "plotly-cartesian.min.js").read_bytes()
    assert hashlib.sha256(bundle).hexdigest() == BUNDLE_SHA256
    assert BUNDLE_SHA256 in (ASSETS / "README.md").read_text(encoding="utf-8")
    assert "MIT" in (ASSETS / "PLOTLY_LICENSE").read_text(encoding="utf-8")


def test_every_recorded_qc_metric_has_a_presentation():
    # Section 6: a metric without an entry would be shown as "No description yet.", never
    # dropped; every metric recorded today has its own entry.
    assert set(METRICS) <= set(QC_METRICS)
    assert metric_info("a_future_metric").name == "a_future_metric"


def test_a_run_writes_every_section_and_names_its_manifest(run):
    page = _page(run.output)
    digest = hashlib.sha256((run.output / "run_manifest.json").read_bytes()).hexdigest()
    assert f'<meta name="{report_kit.MANIFEST_META}" content="{digest}">' in page
    for key in SECTIONS:
        assert f'id="{key}"' in page, key
    assert "The full report is not available" not in page
    assert len(page.encode("utf-8")) <= MAX_PAGE_BYTES


def test_the_page_is_self_contained_and_leaks_no_absolute_path(run):
    page = _page(run.output)
    for root in (run.output, run.experiment, run.masks, run.output.parent):
        assert str(root) not in page
        assert str(root).replace(os.sep, "/") not in page
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|<img[^>]+src=\"(?!data:)", page)
    assert not re.search(r"https?://", _before_scripts(page))  # links only inside the bundle
    assert "anonymi" not in page.lower()


def test_the_findings_are_readable_without_javascript(run):
    text = _before_scripts(_page(run.output))
    assert "Images per technical repeat" in text
    assert "ctrl/rep1/a.ome.tif" in text  # the figures' values are in tables, not only in JS


def test_the_run_and_the_recomputed_findings_are_equal(tmp_path, monkeypatch):
    # B5: the findings a mask-step page recomputes from the recorded table are the run's.
    seen = {}
    real = pipeline.write_run_page

    def keep(run_state, staged, report, checks, *rest):
        seen["checks"] = checks
        return real(run_state, staged, report, checks, *rest)

    monkeypatch.setattr(pipeline, "write_run_page", keep)
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32))
    inputs = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")), _no_vignettes)
    assert inputs.findings.source == RECOMPUTED
    intensity, identity = seen["checks"]
    assert inputs.findings.intensity.issues == intensity.issues
    assert inputs.findings.intensity.summaries == intensity.summaries
    assert inputs.findings.identity.issues == identity.issues
    assert inputs.findings.identity.not_checked == identity.not_checked


def test_a_later_report_of_another_generation_is_not_shown(run, tmp_path):
    # B1: a check or a stopped run overwrites discovery_report.json; its findings are never
    # shown as the run's.
    out = tmp_path / "out"
    _copy(run.output, out)
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    report["manifest_sha256"] = "0" * 64
    (out / "discovery_report.json").write_text(json.dumps(report), encoding="utf-8")
    inputs = recorded_page_inputs(out, run.experiment, ((), (None, "")), _no_vignettes)
    assert inputs.run_report is None
    assert inputs.run_report_note == RUN_NOTE


def test_an_altered_qc_table_is_refused(run, tmp_path):
    out = tmp_path / "out"
    _copy(run.output, out)
    with (out / "image_qc.csv").open("a", encoding="utf-8") as table:
        table.write("\n")
    with pytest.raises(ReportSourceError):
        recorded_page_inputs(out, run.experiment, ((), (None, "")), _no_vignettes)


def test_a_mask_changed_after_validation_is_no_longer_checked(tmp_path):
    # B3: the state follows the validation record, never the file's presence.
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32), mask_types=("Cells",))
    inputs = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")), _no_vignettes)
    assert {f.state for f in inputs.masks.files} == {CHECKED}
    mask = sorted(clean.masks.rglob("*.tif"))[0]
    os.utime(mask, ns=(1, 1))
    inputs = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")), _no_vignettes)
    states = {f.path: f.state for f in inputs.masks.files}
    assert states.pop(mask.relative_to(clean.masks).as_posix()) == NO_LONGER
    assert set(states.values()) == {CHECKED}


def test_a_changed_representation_record_is_shown_as_no_longer_applying(tmp_path):
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32), mask_types=("Cells",))
    record = clean.output / "mask_representation.json"
    data = json.loads(record.read_text(encoding="utf-8"))
    data["masks"]["Cells"]["representation"] = "binary"  # another declaration than today's
    record.write_text(json.dumps(data), encoding="utf-8")
    inputs = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")), _no_vignettes)
    assert {f.state for f in inputs.masks.files} == {NO_LONGER}


def test_the_mask_step_writes_the_page_again(tmp_path):
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32), mask_types=("Cells",))
    (clean.output / REPORT_HTML_FILENAME).unlink()
    step = prepare_mask_step(clean.experiment, clean.output)
    describe_masks(step)
    page = _page(clean.output)
    assert "written by the mask step" in page
    assert "4 of 4 files checked and as declared in format" in page
    relationships = clean.output / "mask_relationships.json"
    digest = hashlib.sha256(relationships.read_bytes()).hexdigest()
    assert f"Written to mask_relationships.json, SHA-256 {digest}" in page
    assert report_kit.PENDING_MARK not in page


def test_an_interrupted_mask_step_leaves_a_page_marked_outdated(tmp_path, monkeypatch):
    # Review B2: a page left by an interrupted mask step never presents earlier checks as current.
    from morphobricks_preprocessing.run import mask_step

    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32), mask_types=("Cells",))

    def stop(*args, **kwargs):
        raise RuntimeError("stopped")

    monkeypatch.setattr(mask_step, "check_representation", stop)
    step = prepare_mask_step(clean.experiment, clean.output)
    with pytest.raises(RuntimeError, match="stopped"):
        describe_masks(step)
    page = _page(clean.output)
    assert report_kit.PENDING_MARK in page
    assert "Mask validation was started after this page was written" in page
    monkeypatch.undo()
    describe_masks(prepare_mask_step(clean.experiment, clean.output))
    assert report_kit.PENDING_MARK not in _page(clean.output)


def test_masks_of_another_inventory_give_no_relationships(tmp_path):
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32), mask_types=("Cells",))
    mask = sorted(clean.masks.rglob("*.tif"))[0]
    stat = mask.stat()
    os.utime(mask, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    describe_masks(prepare_mask_step(clean.experiment, clean.output))
    page = _page(clean.output)
    assert "Written to mask_relationships.json" not in page


def test_a_binary_refusal_concerns_only_masks_declared_binary():
    from morphobricks_preprocessing.mask_rules import MASK_CONTRADICTS_REPRESENTATION
    from morphobricks_preprocessing.report_page_source import _concerns
    from morphobricks_preprocessing.validation import Severity, ValidationIssue

    issue = ValidationIssue(Severity.ERROR, MASK_CONTRADICTS_REPRESENTATION, "not binary")
    assert _concerns(issue, "binary")
    assert not _concerns(issue, "instances")
    other = ValidationIssue(Severity.ERROR, "R_MASK_SHAPE", "shape")
    assert _concerns(other, "instances")


def test_a_changed_image_gives_no_vignette(run, tmp_path):
    manifest = read_manifest(run.output / "run_manifest.json")
    entry = manifest.files[0]
    image = run.experiment / entry.relative_path
    before = image.stat()
    try:
        os.utime(image, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
        shown = vignettes(manifest.files, run.experiment, None, False, (str(run.experiment),))
    finally:
        os.utime(image, ns=(before.st_atime_ns, before.st_mtime_ns))
    refused = {v.path: v for v in shown.items}.get(entry.relative_path)
    assert refused is not None, "the first image of a condition is always a sample"
    assert refused.png is None and refused.reason
    assert str(run.experiment) not in refused.reason


def test_vignettes_stay_within_their_limits(run):
    manifest = read_manifest(run.output / "run_manifest.json")
    shown = vignettes(manifest.files * 20, run.experiment, None, False)
    assert shown.shown <= MAX_IMAGES
    assert sum(len(v.png or b"") for v in shown.items) <= 1_500_000
    reads = sum(len(manifest.files[0].channel_ids) for v in shown.items if v.png is not None)
    assert reads <= MAX_READS


@pytest.mark.parametrize(
    "text", ["</script><script>alert(1)</script>", "a\"b'c<d>&e", "Ünïcødé ✓", "<!--x-->"]
)
def test_text_is_escaped_everywhere_it_is_written(text):
    page = failure_page(None, text)
    assert text not in page or text == "Ünïcødé ✓"
    island = report_kit.json_island({"names": [text]})
    assert "</script" not in island.lower() and "<!--" not in island
    assert json.loads(island) == {"names": [text]}
    table = report_kit.table_html(("h",), [(text,)])
    assert text not in table or text == "Ünïcødé ✓"


def test_a_failure_page_names_its_manifest_and_no_path():
    page = failure_page("a" * 64, "The histogram table cannot be read.")
    assert f'content="{"a" * 64}"' in page
    assert "The full report is not available" in page


def _copy(source: Path, target: Path) -> None:
    import shutil

    shutil.copytree(source, target, symlinks=True)


def test_scrub_leaves_relative_roots_and_word_parts_alone() -> None:
    """Only absolute roots are named, never a relative name inside other text; a folder that
    only starts like a root is not named as that root, and is hidden as an unknown path."""
    text = "data/ctrl and /lab/exp/ctrl/a.tif and /lab/expanded"
    out = scrub(text, ("data", "/lab/exp"))
    assert out == "data/ctrl and <exp>/ctrl/a.tif and <path>"


def test_the_file_list_names_only_files_this_package_writes(tmp_path: Path) -> None:
    """A user's own file in the output folder, or a removed file, is not listed."""
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32))
    (clean.output / "my_notes.txt").write_text("mine", encoding="utf-8")
    names = report_step._outputs(clean.output, removes=("discovery_report.txt",))
    assert "my_notes.txt" not in names
    assert "discovery_report.txt" not in names
    assert REPORT_HTML_FILENAME in names


def test_an_ome_zarr_label_changed_inside_its_image_is_no_longer_checked(tmp_path):
    # Review B1: an embedded label is checked with its own fingerprint, not its image's.
    pytest.importorskip("zarr")
    from zarr_tree import write_labels, write_ngff

    image = np.random.default_rng(2).integers(0, 99, (2, 8, 8)).astype(np.uint8)
    path = write_ngff(tmp_path / "exp/ctrl/a.ome.zarr", image, "tyx")
    labels = np.zeros((2, 8, 8), np.uint16)
    labels[:, 2:5, 2:5] = 1
    write_labels(path, {"cells": labels}, "tyx")
    result = run_described(tmp_path / "exp", prefill_mapping("TYX"))
    assert result.written, result.issues
    output = check_masks(result.output_folder)
    experiment = tmp_path / "exp"
    before = recorded_page_inputs(output, experiment, ((), (None, "")), _no_vignettes)
    assert {f.state for f in before.masks.files} == {CHECKED}
    labels[:, 5:7, 5:7] = 2
    write_labels(path, {"cells": labels}, "tyx")
    after = recorded_page_inputs(output, experiment, ((), (None, "")), _no_vignettes)
    assert {f.state for f in after.masks.files} == {NO_LONGER}


def test_a_content_change_during_the_read_gives_no_vignette(run, monkeypatch):
    # Review B3: under verify_content the content digest is checked after the reads too.
    from morphobricks_preprocessing import report_page_vignettes as module

    manifest = read_manifest(run.output / "run_manifest.json")
    entry = manifest.files[0]
    digests = iter([entry.content_sha256, "0" * 64])
    monkeypatch.setattr(module, "current_content", lambda path, memo=None: next(digests))
    item, reads = module._vignette(entry, run.experiment, "a sample", (True, 1 << 26))
    assert item.png is None and item.reason == "its content changed while it was read"
    assert reads == len(entry.channel_ids) + 2


def test_the_vignettes_use_the_recorded_memory_limit(run, monkeypatch):
    from morphobricks_preprocessing import report_page_vignettes as module

    seen = []
    real = module.read_plane

    def spy(*args, **kwargs):
        seen.append(kwargs["memory_limit"])
        return real(*args, **kwargs)

    monkeypatch.setattr(module, "read_plane", spy)
    manifest = read_manifest(run.output / "run_manifest.json")
    vignettes(manifest.files, run.experiment, None, False, memory_limit=12_345_678)
    assert seen and set(seen) == {12_345_678}


def test_the_point_budgets_are_never_exceeded():
    # Review B4: neither the figure's nor the page's budget is exceeded, flagged points first.
    from morphobricks_preprocessing.report_page_plots import MAX_POINTS, Cluster, Point
    from morphobricks_preprocessing.report_page_sections import Figures

    def clusters(n, flagged_every=0):
        return [
            Cluster(
                f"c{c}",
                f"r{r}",
                tuple(
                    Point(float(i), i, flagged=bool(flagged_every) and i % flagged_every == 0)
                    for i in range(n)
                ),
            )
            for c in range(3)
            for r in range(40)
        ]

    figures = Figures([], 10_000, [])
    drawn, total, _ = figures.add("a", "y", clusters(100, flagged_every=7))
    assert total == 12_000 and drawn == MAX_POINTS
    flags = figures.specs[0]["points"]["flag"]
    assert sum(flags) == sum(1 for i in range(100) if i % 7 == 0) * 120  # every flagged kept
    drawn, total, _ = figures.add("b", "y", clusters(100))
    assert drawn == 4000 and figures.budget == 2000
    drawn, total, _ = figures.add("c", "y", clusters(100))
    assert drawn == 2000 and figures.budget == 0
    drawn, total, _ = figures.add("d", "y", clusters(5))
    assert drawn == 0 and total == 600
    assert sum(len(s["points"]["x"]) for s in figures.specs) == 10_000


def test_flagged_points_past_the_budget_are_counted_as_left_out():
    from morphobricks_preprocessing.report_page_plots import Cluster, Point
    from morphobricks_preprocessing.report_page_sections import Figures, drawn_note

    many = [Cluster("c", "r", tuple(Point(float(i), i, flagged=True) for i in range(50)))]
    figures = Figures([], 20, [])
    drawn, total, left_out = figures.add("a", "y", many)
    assert (drawn, total, left_out) == (20, 50, 30)
    assert "30 flagged images not drawn" in drawn_note(drawn, total, left_out, "images")


def test_a_page_too_large_for_the_notebook_is_named_by_its_path(tmp_path, monkeypatch):
    from morphobricks_preprocessing import notebook_report_link as module

    page = tmp_path / REPORT_HTML_FILENAME
    page.write_text("<!doctype html><p>page</p>", encoding="utf-8")
    monkeypatch.setattr(module, "MAX_EMBEDDED", 10)
    markup = module.report_link_html(page, "Ready.")
    assert "base64" not in markup and str(page) in markup
