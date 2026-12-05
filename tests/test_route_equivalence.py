"""MorphoBricks-Spec ADR 0014 S6/G10: every route gives the same outputs and the same refusals.

One described experiment is preprocessed through each documented route: Python
(``register_dataset``, ``preprocess_dataset``), the command line (``describe --publish``,
``run``) and the notebook (its folder check and run, after the description the command line
published, as its *Check and save* publishes the same file). The tables (values, dtypes,
missingness), the description, the records and the reports must be identical once the volatile
fields (timestamps, durations, absolute paths) are removed. An undescribed folder is refused
with the same code on each route. A new route is added here, or the gate refuses it.
"""

from __future__ import annotations

import json
import re
import shutil

import pandas as pd

import morphobricks_preprocessing as mp
from morphobricks_preprocessing.cli import main
from test_python_api import DAY, experiment, fast

VOLATILE = re.compile(r"time|written_at|created|duration|elapsed|seconds|_sha256$|^sha256$")
"""Keys whose values change from one run to the next (or hash such a value)."""
FILES = ("morphobricks.toml", "experiment_design.csv", "image_qc.csv")
DESCRIBE = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]


def _scrub(value: object, roots: tuple[str, ...]) -> object:
    """Return a JSON value with volatile keys removed and run-specific paths replaced."""
    if isinstance(value, dict):
        return {k: _scrub(v, roots) for k, v in value.items() if not VOLATILE.search(k)}
    if isinstance(value, list):
        return [_scrub(v, roots) for v in value]
    if isinstance(value, str):
        for root in roots:
            value = value.replace(root, "<ROOT>")
    return value


def _outputs(root, out) -> dict:
    """Return what a route wrote, comparable across routes."""
    roots = (str(out.resolve()), str(root.resolve()))
    found = {name: (out / name).read_bytes() for name in FILES}
    found["histograms"] = pd.read_parquet(out / "plane_histograms.parquet")
    for name in ("run_manifest.json", "discovery_report.json"):
        found[name] = _scrub(json.loads((out / name).read_text(encoding="utf-8")), roots)
    return found


def _python(root, out):
    assert mp.register_dataset(mp.scan_dataset(root, out), fast()).published
    assert mp.validate_dataset(root, out).ok  # the check every route makes before its run
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written


def _cli(root, out):
    assert main(["describe", str(root), "--output", str(out), *DESCRIBE,
                 "--confirmed-on", DAY, "--publish"]) == 0  # fmt: skip
    assert main(["check", str(root), "--output", str(out)]) == 0
    assert main(["run", str(root), "--output", str(out)]) == 0


def _notebook(root, out):
    from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook

    assert main(["describe", str(root), "--output", str(out), *DESCRIBE,
                 "--confirmed-on", DAY, "--publish"]) == 0  # fmt: skip
    nb = PreprocessingNotebook(str(root))
    nb.welcome()
    nb.folder_step()
    nb.output.value = str(out)
    nb.axis_step()
    nb.run_step()
    nb.check_button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.run().written


ROUTES = {"python": _python, "cli": _cli, "notebook": _notebook}


def test_every_route_writes_the_same_outputs(tmp_path):
    source = experiment(tmp_path / "source")
    written = {}
    for name, route in ROUTES.items():
        root = tmp_path / name / "experiment"
        shutil.copytree(source, root)
        out = tmp_path / name / "out"
        route(root, out)
        written[name] = _outputs(root, out)
    reference = written.pop("python")
    for name, found in written.items():
        # values, dtypes and missingness of the table; the rest compared as is
        pd.testing.assert_frame_equal(found.pop("histograms"), reference["histograms"])
        for key, value in found.items():
            assert value == reference[key], f"{name} differs from python in {key}"


def test_every_route_refuses_an_undescribed_folder_with_one_code(tmp_path, capsys):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    plan = mp.plan_preprocessing(root, out)
    assert plan.refusal.code == "A_DESCRIPTION_REQUIRED"  # Python
    assert main(["run", str(root), "--output", str(out)]) == 1  # the command line
    assert "A_DESCRIPTION_REQUIRED" in capsys.readouterr().out
    result = mp.run_experiment(root, None, output_folder=out)  # the run the notebook calls
    assert [i.code for i in result.issues] == ["A_DESCRIPTION_REQUIRED"]
