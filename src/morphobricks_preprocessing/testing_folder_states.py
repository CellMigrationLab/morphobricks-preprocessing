"""The folder states of Spec ADR 0007's conformance tests, derived from a clean run (J2-0).

Every brick's entry is tested on run folders built by :func:`.testing.make_described_run` from
the Spec fixtures, and on the states below, each refused by ``RunInputs.open`` with its code
before any pixel is decoded (ADR 0007 "Conformance tests", row E2). :func:`derive_state` puts a
clean run into one state **in place** (build one run per state) and returns what to open and
the code expected:

=========================  =====================================================
state                      code
=========================  =====================================================
``no_description``         ``A_DESCRIPTION_REQUIRED``
``draft``                  ``A_DRAFT_REFUSED``
``image_changed``          ``RUN_FOLDER_STALE``
``images_moved``           ``RUN_FOLDER_MOVED``
``image_added``            ``RUN_FOLDER_UNRECORDED``
``manifest_version``       ``RUN_FOLDER_VERSION``
``not_a_run``              ``RUN_FOLDER_NOT_A_RUN``
=========================  =====================================================

The states of a run that wrote no manifest are made from any folder: :func:`report_state`
writes a run report of another version (``RUN_FOLDER_VERSION``) or one that cannot be read
(``RUN_FOLDER_REPORT_UNREADABLE``). The stopped run (``RUN_FOLDER_STOPPED``) is preprocessing's
own run of Spec ``v29``, and a mask that is not checked (``A_MASK_UNCHECKED``, refused only when a
request uses it) is ``make_described_run(..., masks=..., mask_step=False)``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from .description_file import DESCRIPTION_FILENAME
from .discovery_report import REPORT_FILENAME
from .manifest import MANIFEST_FILENAME
from .testing_described import CleanRun

STATES = {
    "no_description": "A_DESCRIPTION_REQUIRED",
    "draft": "A_DRAFT_REFUSED",
    "image_changed": "RUN_FOLDER_STALE",
    "images_moved": "RUN_FOLDER_MOVED",
    "image_added": "RUN_FOLDER_UNRECORDED",
    "manifest_version": "RUN_FOLDER_VERSION",
    "not_a_run": "RUN_FOLDER_NOT_A_RUN",
}
"""Each state :func:`derive_state` makes, and the code ``RunInputs.open`` refuses it with."""
REPORT_STATES = {
    "report_version": "RUN_FOLDER_VERSION",
    "report_unreadable": "RUN_FOLDER_REPORT_UNREADABLE",
}
"""Each state :func:`report_state` makes, and its code."""


@dataclass(frozen=True)
class FolderState:
    """A run folder in one state: what to open, and the refusal expected.

    Attributes
    ----------
    output
        The folder to give ``RunInputs.open`` (or a brick's entry).
    code
        The code of the refusal expected.
    paths
        The files the state changed or added, as the run records them (empty when none).
    """

    output: Path
    code: str
    paths: tuple[str, ...] = ()


def _first_image(run: CleanRun) -> str:
    """Return the run's first recorded image, relative to the experiment."""
    manifest = json.loads((run.output / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    return sorted(entry["relative_path"] for entry in manifest["files"])[0]


def derive_state(run: CleanRun, state: str) -> FolderState:
    """Put ``run`` into ``state`` (a key of :data:`STATES`), in place, and say what to expect.

    Parameters
    ----------
    run
        A clean run (:func:`.testing.make_described_run`); it is changed.
    state
        The state.

    Returns
    -------
    FolderState
        What to open, the code expected and the files the state touched.

    Raises
    ------
    ValueError
        For an unknown state.
    """
    if state not in STATES:
        raise ValueError(f"{state!r} is not one of {sorted(STATES)}")
    code, output = STATES[state], run.output
    if state == "no_description":
        (output / DESCRIPTION_FILENAME).unlink()
        return FolderState(output, code, (DESCRIPTION_FILENAME,))
    if state == "draft":
        path = output / DESCRIPTION_FILENAME
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"confirmed = true", "confirmed = false", text), encoding="utf-8")
        return FolderState(output, code, (DESCRIPTION_FILENAME,))
    if state == "image_changed":
        image = _first_image(run)
        path = run.experiment / image
        path.write_bytes(path.read_bytes() + b"\0")
        return FolderState(output, code, (image,))
    if state == "images_moved":
        run.experiment.rename(run.experiment.with_name(run.experiment.name + "_moved"))
        return FolderState(output, code)
    if state == "image_added":
        image = _first_image(run)
        source = run.experiment / image
        added = source.with_name("added_" + source.name)
        shutil.copy2(source, added)
        return FolderState(output, code, (added.relative_to(run.experiment).as_posix(),))
    if state == "manifest_version":
        path = output / MANIFEST_FILENAME
        data = json.loads(path.read_text(encoding="utf-8"))
        data["manifest_version"] = "4"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return FolderState(output, code, (MANIFEST_FILENAME,))
    empty = output.with_name(output.name + "_not_a_run")
    empty.mkdir()
    return FolderState(empty, code)


def report_state(folder: str | os.PathLike, state: str) -> FolderState:
    """Write into ``folder`` (no manifest) a run report in ``state`` (:data:`REPORT_STATES`).

    ``report_version`` writes a report of version ``"2"``; ``report_unreadable`` writes bytes
    that are not JSON. The folder is created when missing; a manifest in it is refused.
    """
    if state not in REPORT_STATES:
        raise ValueError(f"{state!r} is not one of {sorted(REPORT_STATES)}")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / MANIFEST_FILENAME).exists():
        raise ValueError(f"{folder} holds a {MANIFEST_FILENAME}: a report state needs none")
    report = folder / REPORT_FILENAME
    if state == "report_version":
        data = {"report_version": "2", "step": "run", "status": "stopped", "issues": []}
        report.write_text(json.dumps(data) + "\n", encoding="utf-8")
    else:
        report.write_bytes(b'{"report_version": "1", ')
    return FolderState(folder, REPORT_STATES[state], (REPORT_FILENAME,))
