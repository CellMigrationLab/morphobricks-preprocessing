"""Write the "before" values of Spec ADR 0012 T1, T2, T3 and T8 (``fit_references.json``).

Run once, in an environment holding MorphoFeature at ``863f62e`` with the pins it declares
(preprocessing v0.9.1, CellPatcher v0.9.1, normalization v0.8.0), never by the test suite:

    python -I tests/data/make_fit_references.py tests/data/fit_references.json

It builds described runs from the vendored Spec fixtures with ``make_described_run`` (the same
helper, byte for byte, in preprocessing v0.9.1 and here) and records, as canonical JSON (sorted
keys, UTF-8, ``repr`` floats):

- T1: the repeat groups of each run, as CellPatcher's ``repeat_groups`` and MorphoFeature's
  ``RepeatGroups.from_run(...).record()`` give them, and CellPatcher's two refusals on a run
  whose FOVs lack a group or put one folder pair in two groups;
- T2: MorphoFeature's ``fit_scaling_from_histograms`` for every method and scope, as the SHA-256
  of the value's canonical JSON (ADR 0012 "Acceptance tests": a SHA-256 list);
- T3: MorphoFeature's ``fit_repeat_scaling`` (the images) for the same cases;
- T8: CellPatcher's ``border_labels`` on small masks, and its refusals.

Absolute paths are replaced by ``<run>``; nothing else is changed.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

FIXTURES = Path(__file__).resolve().parents[1] / "spec_fixtures" / "fixtures" / "valid"
RUNS = {
    "v01": "v01_single_control.toml",
    "v03": "v03_paired_different_folder_names.toml",
    "v13": "v13_homogeneous_legacy.toml",
    "v30": "v30_same_source_label_different_repeats.toml",
}
METHODS = ("percentile", "minmax", "zscore", "robust_zscore")
SCOPES = ("biological_repeat", "fov")
UNCLIPPED = ("zscore", "robust_zscore")


def _fovs(folder: Path) -> list:
    """Return MorphoFeature's FOV planes of the run in ``folder/output``."""
    from morphofeature.run_config import parse_run_config, read_run_fovs

    data = {
        "preprocessing_run": "output",
        "masks": {},
        "requests": [{"provider": "p", "feature": "mean", "object_set": "Cells"}],
        "output": "features",
    }
    return read_run_fovs(parse_run_config(data, folder))


def canonical_sha256(value: object) -> str:
    """Return the SHA-256 of ``value``'s canonical JSON (sorted keys, UTF-8, ``repr`` floats)."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _attempt(call, digest: bool = False) -> object:
    """Return ``call()`` (or its canonical SHA-256), or the refusal's text and code."""
    try:
        value = call()
        return {"canonical_sha256": canonical_sha256(value)} if digest else {"value": value}
    except Exception as error:  # noqa: BLE001 - the refusal is the reference
        return {
            "error": type(error).__name__,
            "code": getattr(error, "code", None),
            "message": str(error),
        }


def _run_case(name: str, fixture: str) -> dict:
    """Return the T1, T2 and T3 values of one fixture's run."""
    from cellpatcher.normalization import repeat_groups
    from cellpatcher.run_open import statistics_of
    from morphofeature import RepeatGroups
    from morphofeature.histogram_fit import PlaneHistograms, fit_scaling_from_histograms
    from morphofeature.scaling import fit_repeat_scaling

    from morphobricks_preprocessing import RunInputs
    from morphobricks_preprocessing.testing import make_described_run

    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        make_described_run(folder, (FIXTURES / fixture).read_bytes())
        inputs = RunInputs.open(folder / "output")
        channels = list(inputs.fovs()[0].channel_ids)
        groups = repeat_groups(statistics_of(inputs))
        fovs = _fovs(folder)
        table = PlaneHistograms.from_run(fovs[0].run.inputs())
        fits = {}
        for scope in SCOPES:
            for method in METHODS:
                clip = None if method in UNCLIPPED else [0.0, 1.0]
                settings = {"method": method, "group": scope, "clip": clip}
                fits[f"{scope}/{method}"] = {
                    "plane_histograms": _attempt(
                        lambda s=settings: fit_scaling_from_histograms(fovs, channels, table, **s),
                        digest=True,
                    ),
                    "images": _attempt(
                        lambda s=settings: fit_repeat_scaling(fovs, channels, **s), digest=True
                    ),
                }
        return {
            "fixture": fixture,
            "csv_sha256": inputs.manifest.csv_sha256,
            "channels": channels,
            "cellpatcher_repeat_groups": {"/".join(k): v for k, v in sorted(groups.items())},
            "repeat_groups_record": RepeatGroups.from_run(inputs).record(),
            "fits": fits,
        }


class _Fov:
    """A FOV with only what CellPatcher's repeat_groups reads."""

    def __init__(self, key: tuple, group: str | None) -> None:
        self.key, self.repeat_group = key, group
        self.relative_path = "/".join(key[:3]) + f"/{key[3]}.tif"


class _Inputs:
    def __init__(self, fovs: list) -> None:
        self._fovs = fovs

    def fovs(self) -> list:
        return self._fovs


def _refusals() -> dict:
    """Return CellPatcher's two repeat-group refusals (T1), paths as written."""
    from cellpatcher.normalization import repeat_groups
    from cellpatcher.statistics import PreprocessingCheckError

    class _Statistics:
        manifest_path = Path("<run>/run_manifest.json")

        def __init__(self, fovs: list) -> None:
            self.inputs = _Inputs(fovs)

    cases = {
        "missing": [
            _Fov(("CTRL", "rep1", "single", "img_001"), "R1"),
            _Fov(("CTRL", "rep1", "single", "img_002"), None),
            _Fov(("DrugA", "rep1", "single", "img_001"), None),
        ],
        "conflict": [
            _Fov(("CTRL", "rep1", "tech1", "img_001"), "R1"),
            _Fov(("CTRL", "rep1", "tech2", "img_001"), "R2"),
            _Fov(("DrugA", "rep2", "single", "img_001"), "R1"),
            _Fov(("DrugA", "rep2", "single", "img_002"), "R3"),
        ],
    }
    found = {}
    for name, fovs in cases.items():
        try:
            repeat_groups(_Statistics(fovs))
        except PreprocessingCheckError as error:
            issue = error.issues[0]
            found[name] = {
                "code": issue.code,
                "message": issue.message,
                "paths": list(issue.paths),
                "action": issue.action,
            }
    return found


def _masks() -> dict:
    """Return the masks of T8 and CellPatcher's ``border_labels`` of each (or its refusal)."""
    from cellpatcher.object_geometry import border_labels

    corner = np.zeros((6, 7), np.int32)
    corner[0, 0], corner[0, 6], corner[5, 0], corner[5, 6] = 1, 2, 3, 4
    edges = np.zeros((6, 7), np.int32)
    edges[0, 3], edges[5, 2], edges[2, 0], edges[3, 6] = 5, 6, 7, 8
    edges[2:4, 2:4] = 9
    masks = {
        "corners": corner,
        "edges_and_interior": edges,
        "empty_labels": np.zeros((4, 5), np.int32),
        "one_row": np.array([[0, 3, 3, 0]], np.uint16),
        "uint8": np.pad(np.array([[0, 2], [2, 0]], np.uint8), 1),
        "bool": np.pad(np.ones((2, 2), bool), ((0, 1), (1, 1))),
        "above_int32": np.array([[0, 2**31]], np.uint32),
        "negative": np.array([[0, -1]], np.int32),
        "three_d": np.zeros((2, 2, 2), np.int32),
        "no_pixels": np.zeros((0, 3), np.int32),
        "float": np.array([[0.0, 1.0]], np.float32),
    }
    found = {}
    for name, mask in masks.items():
        found[name] = {
            "mask": {
                "dtype": str(mask.dtype),
                "shape": list(mask.shape),
                "values": mask.astype(np.int64).ravel().tolist(),
            },
            "result": _attempt(lambda m=mask: sorted(border_labels(m, "the mask"))),
        }
    return found


def main(target: str) -> None:
    """Write every reference to ``target``."""
    from importlib import metadata

    names = (
        "morphofeature",
        "cellpatcher",
        "morphobricks-preprocessing",
        "morphobricks-normalization",
        "numpy",
    )
    data = {
        "made_with": {name: metadata.version(name) for name in names},
        "morphofeature_commit": "863f62e2c8af146afb181f51b883b7f9e40cd172",
        "runs": {name: _run_case(name, fixture) for name, fixture in RUNS.items()},
        "repeat_group_refusals": _refusals(),
        "border_labels": _masks(),
    }
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
    Path(target).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(sys.argv[1])
