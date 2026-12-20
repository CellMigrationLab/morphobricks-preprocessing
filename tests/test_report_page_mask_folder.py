"""A report picture draws a mask only from the masks folder the run recorded (ChatGPT fr F1).

A copy of the masks folder keeps each mask's relative path, size and modification time, so the
recorded path and fingerprint alone do not tell its mask from the run's: the picture reader
bound neither the folder nor the rest of the recorded identity, and could draw another folder's
labels over the run's image after the mask step was given that folder.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.fingerprint import Fingerprint
from morphobricks_preprocessing.report_page_shots import plan
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.testing import make_clean_run

OTHER = "another masks folder than the one the run recorded"


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("folders")
    return make_clean_run(folder, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))


@pytest.fixture(scope="module")
def inputs(run):
    found = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    return replace(found, description=None)


def same_fingerprint_other_labels(source, target):
    """Copy the masks folder, moving one mask's labels: same bytes long, same times."""
    shutil.copytree(source, target)  # copy2: modification times kept to the nanosecond
    path = next(p for p in sorted(target.rglob("*.tif")) if p.is_file())
    labels, before = tifffile.imread(path), path.stat()
    moved = np.roll(labels, labels.shape[-1] // 2, axis=-1)
    assert not np.array_equal(moved, labels)
    raw = path.read_bytes()
    assert raw.count(labels.tobytes()) == 1  # stored uncompressed, in one piece
    path.write_bytes(raw.replace(labels.tobytes(), moved.tobytes()))
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size
    return path


@pytest.mark.parametrize("verify", [False, True])
def test_a_mask_of_another_folder_with_the_same_fingerprint_is_not_drawn(
    run, inputs, tmp_path, verify
):
    other = tmp_path / "other_masks"
    changed = same_fingerprint_other_labels(run.masks, other)
    shot = next(s for s in plan(inputs) if any(other / m.path == changed for m in s.masks))
    found = prepare_mask_step(run.experiment, run.output, masks_folder=other).masks
    assert {(m.image, m.path): m.bound for m in found.files} == {
        (f["image"], f["path"]): Fingerprint.recorded(f) for f in inputs.manifest.masks["files"]
    }  # the fingerprints are the recorded ones: only the folder tells the masks apart
    shown = pictures.read_pictures(inputs, [shot], run.experiment, found, verify=verify)
    assert shown[shot.key].png is None and OTHER in shown[shot.key].reason
    recorded = prepare_mask_step(run.experiment, run.output).masks  # the run's own: drawn
    again = pictures.read_pictures(inputs, [shot], run.experiment, recorded, verify=verify)
    assert again[shot.key].png is not None, again[shot.key].reason


@pytest.mark.parametrize(
    "changed",
    [{"type": "Other"}, {"source": "ome-zarr"}, {"roles": "TYX"}],
    ids=["type", "source", "roles"],
)
def test_a_mask_recorded_with_another_identity_is_not_drawn(run, inputs, changed):
    """Type, source and roles are each bound, not only the type (#763 item 5)."""
    shot = next(s for s in plan(inputs) if s.masks)
    files = [{**f, **changed} for f in inputs.manifest.masks["files"]]
    manifest = replace(inputs.manifest, masks={**inputs.manifest.masks, "files": files})
    found = prepare_mask_step(run.experiment, run.output).masks
    other = replace(inputs, manifest=manifest)
    shown = pictures.read_pictures(other, [shot], run.experiment, found)[shot.key]
    assert shown.png is None and "its mask is not the one the run recorded" in shown.reason


def test_the_mask_step_on_another_folder_says_why_its_outline_is_not_drawn(tmp_path):
    """The refreshed page draws no outline from a masks folder the run did not record."""
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 64, 64), mask_types=("Cells",))
    other = tmp_path / "other_masks"
    same_fingerprint_other_labels(clean.masks, other)
    describe_masks(prepare_mask_step(clean.experiment, clean.output, masks_folder=other))
    page = (clean.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    assert OTHER in page
