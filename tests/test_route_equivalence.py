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

import re
import shutil
import sys
from pathlib import Path

import morphobricks_preprocessing as mp
from morphobricks_preprocessing.cli import main
from test_python_api import DAY, experiment, fast

# The Spec's shared helpers, vendored with the ADR 0014 gates (tools/gates.PIN).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "gates"))

from equivalence import (  # noqa: E402
    VOLATILE_KEYS,
    Refusal,
    Volatile,
    assert_routes_identical,
    assert_same_refusal,
    cli_refusal,
    read_output,
    value_differences,
)

VOLATILE = Volatile(
    # The report's hash of run_manifest.json: that file holds the run's own times and absolute
    # paths (masked when the manifest itself is compared). It is the only digest that differs
    # between routes (checked by removing the pattern); every other *_sha256 is compared.
    keys=(*VOLATILE_KEYS, r"^manifest_sha256$"),
    # The notebook's header cache (check_record.py, owner decision of 25 November 2026): no
    # brick reads it, and only the notebook route writes it.
    files=("check_headers.json",),
)
MANIFEST_HASH = re.compile(rb"Run manifest SHA-256: [0-9a-f]{64}")


def _report_text(first: bytes, second: bytes, name: str) -> list[str]:
    """Compare the text report byte for byte, but for the run manifest's hash (it holds the
    run's own times); every other line counts."""
    mask = b"Run manifest SHA-256: <volatile>"
    masked = [MANIFEST_HASH.sub(mask, text) for text in (first, second)]
    return value_differences(*masked, name)


DESCRIBE = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]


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
    """Every file each route wrote, compared by the Spec's rules (tables bit for bit)."""
    source = experiment(tmp_path / "source")
    written = {}
    for name, route in ROUTES.items():
        root = tmp_path / name / "experiment"
        shutil.copytree(source, root)
        out = tmp_path / name / "out"
        route(root, out)
        written[name] = read_output(out, VOLATILE.with_roots(root))
    assert_routes_identical(written, compare={"discovery_report.txt": _report_text})


def test_every_route_refuses_an_undescribed_folder_with_one_code(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"

    def notebook():  # the run the notebook calls
        return Refusal(mp.run_experiment(root, None, output_folder=out).issues[0].code)

    assert_same_refusal(
        {
            "python": lambda: Refusal(mp.plan_preprocessing(root, out).refusal.code),
            "cli": lambda: cli_refusal(main, ["run", str(root), "--output", str(out)]),
            "notebook": notebook,
        },
        code="A_DESCRIPTION_REQUIRED",
    )
