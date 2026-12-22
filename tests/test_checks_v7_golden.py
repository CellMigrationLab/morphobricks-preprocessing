"""The version 7 ``checks`` algorithm is frozen (ChatGPT im-S1; Z-stack plan §11 A7).

``tests/data/checks_v7_golden.json`` holds cases of included images and the exact ``checks`` a
version 7 manifest records for them (counts, order of images and places, the mixed run's places).
A reader recomputes ``checks`` and refuses any difference (VC5), so a change of these bytes would
make every published version 7 run unreadable: a rule change needs a new version, never an edit
of this file. Improving the report's wording is safe (the words are not recorded).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from morphobricks_preprocessing.manifest_checks import CheckedImage, compute_checks
from morphobricks_preprocessing.recorded_sizes import RecordedSize

GOLDEN = Path(__file__).parent / "data" / "checks_v7_golden.json"


def _image(data: dict) -> CheckedImage:
    sizes = tuple(
        RecordedSize(s["role"], s["value"], s["unit"], s["source"]) for s in data["sizes"]
    )
    return CheckedImage(
        tuple(data["fov_key"]), data["path"], data["z_count"], sizes, tuple(data["unit"])
    )


CASES = json.loads(GOLDEN.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_v7_checks_are_the_golden_bytes(case):
    found = compute_checks([_image(image) for image in case["images"]])
    assert json.dumps(found, sort_keys=False) == json.dumps(case["checks"], sort_keys=False)


def test_the_golden_cases_cover_every_code_and_the_mixed_places():
    codes = {check["code"] for case in CASES for check in case["checks"]}
    assert codes == {"W_AXIS_UNCALIBRATED", "W_MIXED_PLANES_AND_VOLUMES"}
    levels = {p["level"] for case in CASES for c in case["checks"] for p in c["places"]}
    assert levels == {"condition", "biological_repeat", "imaging_unit", "run"}
