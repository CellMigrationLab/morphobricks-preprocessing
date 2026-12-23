"""The kernel benchmarks (#106) and the description-reader benchmark (#505) still run.

Each tool runs once in its ``--quick`` smoke mode (small inputs, one timed call): every case
must give a SHA-256 digest that every call agreed on, and the read layouts of one plane must
give the same digest (they read the same pixels). No timing is checked.
"""

import importlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))  # as when they run: their own folder first
harness = importlib.import_module("benchmark_harness")
kernels = importlib.import_module("benchmark_kernels")
reads_module = importlib.import_module("benchmark_reads")
description_read = importlib.import_module("benchmark_description_read")

SHA256 = re.compile(r"[0-9a-f]{64}")


def _zarr_installed():
    return importlib.util.find_spec("zarr") is not None


def test_every_kernel_case_runs_in_quick_mode_and_gives_a_digest(tmp_path, capsys):
    report = kernels.main(["--quick", "--repeats", "1", "--folder", str(tmp_path)])
    assert json.loads(capsys.readouterr().out) == report
    assert report["mode"] == "quick" and report["machine"]["processor"]
    groups = {case["group"] for case in report["cases"]}
    assert groups == set(kernels.GROUPS)
    for case in report["cases"]:
        if "skipped" in case:
            assert case["name"].startswith("zarr") and not _zarr_installed(), case
            continue
        assert SHA256.fullmatch(case["digest"]) and case["digest_stable"], case
        assert case["wall_seconds"]["median"] >= 0 and case["peak_traced_bytes"] >= 0
    assert report["inputs"] and all(SHA256.fullmatch(v) for v in report["inputs"].values())
    labels = [c for c in report["cases"] if c["name"].startswith("check_labels_")]
    assert labels and all(c["digest"] != harness.digest(True) for c in labels)
    for kind in ("plane", "windows"):
        digests = {c["digest"] for c in report["cases"] if c["name"].startswith(f"{kind}_")}
        assert len(digests) == 1, kind  # every layout reads the same pixels
    reads = [c for c in report["cases"] if c["group"] == "reads" and "skipped" not in c]
    assert len(reads) == 2 * (len(reads_module.TIFF_LAYOUTS) + _zarr_installed())


def test_the_description_benchmark_runs_in_quick_mode_and_profiles(capsys):
    report = description_read.main(["--quick", "--top", "5"])
    assert json.loads(capsys.readouterr().out) == report
    assert [s["repeats_in_description"] for s in report["sizes"]] == [30, 100]
    for size in report["sizes"]:
        assert SHA256.fullmatch(size["digest"]) and size["digest_stable"]
        assert SHA256.fullmatch(size["input_digest"])
        # the private phases and checks the tool times by name must all still be found
        expected = {"1_decode", "warnings"} | {
            f"5.{name}" for name in description_read.SEMANTIC_CHECKS
        }
        assert expected <= set(size["phase_seconds"]), expected - set(size["phase_seconds"])
        numbered = {k[0] for k in size["phase_seconds"] if k[0].isdigit() and k[1] == "_"}
        assert numbered == {"1", "2", "3", "4", "5"}, size["phase_seconds"]
    assert len(report["growth"]) == 1
    assert len(report["profile"]["top"]) == 5


def test_check_labels_digest_is_of_its_verdicts_on_a_valid_and_a_bad_mask():
    cells, _ = kernels.inputs.label_masks(256, 64)
    case = next(c for c in kernels.mask_cases((256,)) if c.name == "check_labels_256")
    found = case.run()
    assert found["valid"] == "accepted" and found["bad"][0] == "ValueError"
    assert "negative" in found["bad"][1] and cells.min() == 0


def test_the_scan_case_counts_the_masks_as_the_mask_step_does():
    cells, _ = kernels.inputs.label_masks(256, 64)
    case = next(c for c in kernels.mask_cases((256,)) if c.name == "scan_position_256")
    found = case.run()
    assert set(found["pieces"]) == {"cells", "nuclei"} == {name for name, *_ in found["objects"]}
    assert sum(count for _, count in found["pieces"]["cells"]) == len(np.unique(cells)) - 1
    assert {(child, parent) for child, parent, _ in found["pairs"]} == {
        ("cells", "nuclei"),
        ("nuclei", "cells"),
    }


def test_the_description_digest_is_that_of_the_accepted_model():
    data = description_read.description_bytes(3)
    phase, issues, model = description_read.read(data)
    assert (phase, issues) == (5, ()) and model == data  # canonical bytes read back the same


def test_the_digest_tells_types_orders_and_values_apart():
    digest = harness.digest
    values = np.arange(6, dtype=np.uint16)
    assert digest(values) == digest(values.copy())
    assert digest(values) != digest(values.astype(np.int16))  # same bytes, other type
    assert digest(values) != digest(values.reshape(2, 3))
    assert digest({"a": 1, "b": 2}) != digest({"b": 2, "a": 1})
    assert digest((1.0,)) != digest((1.0000000000000002,))
    assert digest([1]) != digest([True]) and digest(None) != digest("None")


def test_measure_reports_a_call_that_does_not_repeat_itself():
    calls = iter(range(10))
    found = harness.measure(lambda: next(calls), 2, warmup=0, trace=False)
    assert not found["digest_stable"] and found["peak_traced_bytes"] is None
    assert len(found["wall_seconds"]["values"]) == 2


def test_the_mask_step_benchmark_scans_both_routes_to_the_same_report(tmp_path, capsys):
    # Roadmap B5: a tiny side, each route in its own process; the digests must agree.
    mask_step = importlib.import_module("benchmark_mask_step")
    folder = tmp_path / "bench"
    assert (
        mask_step.main(["--folder", str(folder), "--side", "1100", "--memory-limit", "4MiB"]) == 0
    )
    routes = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [r["route"] for r in routes] == ["whole_plane", "windowed"]
    assert routes[0]["memory_limit"] is None and routes[1]["memory_limit"] == 4 << 20
    assert {r["planned"]["route"] for r in routes} == {"windowed"}
    assert routes[0]["report_sha256"] == routes[1]["report_sha256"]
    assert SHA256.fullmatch(routes[0]["report_sha256"])
