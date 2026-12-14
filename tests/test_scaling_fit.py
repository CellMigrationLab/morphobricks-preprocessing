"""The run-level fits moved to preprocessing equal MorphoFeature's before (Spec ADR 0012 T1-T3, T8).

``tests/data/fit_references.json`` was written once by ``tests/data/make_fit_references.py`` with
MorphoFeature ``863f62e`` on preprocessing v0.9.1, CellPatcher v0.9.1 and normalization v0.8.0
(the "before" commits of ADR 0012). The runs are rebuilt here from the same Spec fixtures with
``make_described_run``; their histogram tables held the same bytes (``csv_sha256``, schema
version 5), so the fits read the same histograms. Since schema version 6 (Spec ADR 0008) the
table is ``plane_histograms.parquet``: its content digest
(``histogram_table_content_sha256``), recorded beside ``csv_sha256`` when the runs moved to
version 6 with every fit below still bit-identical, is the guard. Every fitted value must be
bit-identical (canonical JSON SHA-256): the fits admit no tolerance (ADR 0012 answer 1).
"""

from __future__ import annotations

import hashlib
import json
import pickle
from pathlib import Path, PureWindowsPath

import numpy as np
import pytest
from morphobricks_normalization import NormalizationSettings

from morphobricks_preprocessing import (
    FitError,
    RepeatGroups,
    RunInputs,
    border_labels,
    fit_scaling,
)
from morphobricks_preprocessing.run_inputs_groups import GroupInputs
from morphobricks_preprocessing.testing import make_described_run
from spec_pin import fixtures

REFERENCES = json.loads(
    (Path(__file__).parent / "data" / "fit_references.json").read_text(encoding="utf-8")
)
VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}
UNCLIPPED = ("zscore", "robust_zscore")


def canonical_sha256(value):
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture(scope="module", params=sorted(REFERENCES["runs"]))
def run(request, tmp_path_factory):
    name = request.param
    reference = REFERENCES["runs"][name]
    folder = tmp_path_factory.mktemp(name)
    made = make_described_run(folder, VALID[name].data)
    inputs = RunInputs.open(made.output)
    recorded = reference["histogram_table_content_sha256"]  # the same histograms (schema 6)
    assert inputs.manifest.histogram_table_content_sha256 == recorded
    return name, inputs, reference


def test_t1_the_repeat_groups_are_the_ones_of_before(run):
    _, inputs, reference = run
    groups = inputs.repeat_groups()
    assert {f"{c}/{r}": g for (c, r), g in groups.groups.items()} == reference[
        "cellpatcher_repeat_groups"
    ]
    assert canonical_sha256(groups.record()) == canonical_sha256(reference["repeat_groups_record"])


def _fitted(inputs, channels, scope, method, source):
    settings = NormalizationSettings(method=method, scope=scope)
    clip = None if method in UNCLIPPED else [0.0, 1.0]
    found = fit_scaling(inputs, settings, channels, source=source)
    return found.by_repeat_name(clip) if scope == "biological_repeat" else found.by_fov(clip)


@pytest.mark.parametrize("source", ["plane_histograms", "images"])
def test_t2_t3_every_fit_is_bit_identical_to_before(run, source):
    name, inputs, reference = run
    channels = reference["channels"]
    compared = 0
    for case, before in reference["fits"].items():
        scope, method = case.split("/")
        expected = before[source]
        if "error" in expected:  # v30: one repeat name in two groups, refused before too
            with pytest.raises(FitError) as raised:
                _fitted(inputs, channels, scope, method, source)
            assert raised.value.code == "FIT_REPEAT_NAME_AMBIGUOUS"
            assert "'rep1' in two repeat groups ('Day1', 'Day2')" in str(raised.value)
            continue
        found = _fitted(inputs, channels, scope, method, source)
        assert canonical_sha256(found) == expected["canonical_sha256"], (name, case, source)
        compared += 1
    assert compared >= 4


def test_the_record_names_the_table_and_the_groups(run):
    _, inputs, reference = run
    found = fit_scaling(inputs, NormalizationSettings(scope="fov"), reference["channels"])
    record = found.record()
    assert record["fit"] == "repeat_scaling" and record["histogram_source"] == "plane_histograms"
    table = record["plane_histograms"]
    assert table["content_sha256"] == inputs.manifest.histogram_table_content_sha256
    assert table["file_sha256"] == inputs.manifest.histogram_table_sha256
    assert record["n_fovs"] == len(inputs.fovs()) and "repeat_groups" not in record
    assert record["settings"]["scope"] == "fov"
    # #665: the record's settings are normalization's to_settings()["common"], which
    # MorphoFeature's own record and CellPatcher's run_config.json write too, and it holds no
    # scope_digest (the fit is not given the request's fov_subset mode or z_indices).
    settings = NormalizationSettings(scope="fov")
    assert record["settings"] == dict(settings.to_settings()["common"])
    assert set(record) == {
        "fit",
        "settings",
        "inputs",
        "n_fovs",
        "n_planes",
        "histogram_source",
        "plane_histograms",
    }
    grouped = fit_scaling(inputs, NormalizationSettings(), reference["channels"], source="images")
    assert grouped.record()["repeat_groups"] == inputs.repeat_groups().record()
    assert "plane_histograms" not in grouped.record()


class _Fov:
    def __init__(self, key, group):
        self.key, self.repeat_group = key, group
        self.relative_path = "/".join(key[:3]) + f"/{key[3]}.tif"


class _Run(GroupInputs):
    output_folder = Path("<run>")

    def __init__(self, fovs):
        self._fovs = fovs

    def fovs(self):
        return self._fovs

    def section_digests(self):
        return {"repeats": "0" * 64}


@pytest.mark.parametrize("case", ["missing", "conflict"])
def test_t1_the_repeat_group_refusals_keep_their_codes_paths_and_texts(case):
    before = REFERENCES["repeat_group_refusals"][case]
    fovs = {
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
    }[case]
    with pytest.raises(FitError) as raised:
        _Run(fovs).repeat_groups()
    refusal = raised.value
    assert refusal.code == before["code"]
    assert list(refusal.paths) == [p.replace("\\", "/") for p in before["paths"]]
    assert str(refusal).startswith(before["message"])  # CellPatcher's text, then the fix
    again = pickle.loads(pickle.dumps(refusal))
    assert (str(again), again.code, again.paths) == (str(refusal), refusal.code, refusal.paths)
    tagged = refusal.with_subjects("morphoembed")
    assert str(tagged) == str(refusal) and tagged.subjects[-1] == "morphoembed"


def test_the_repeat_group_conflict_names_the_manifest_with_slashes_on_windows():
    # Windows CI: the path was built with str(), so it read "<run>\\run_manifest.json".
    run = _Run([_Fov(("CTRL", "rep1", "t1", "a"), "R1"), _Fov(("CTRL", "rep1", "t2", "a"), "R2")])
    run.output_folder = PureWindowsPath("C:/runs/exp")
    with pytest.raises(FitError) as raised:
        run.repeat_groups()
    assert raised.value.paths[-1] == "C:/runs/exp/run_manifest.json"


def test_t8_the_border_rule_is_cellpatchers(subtests=None):
    for name, case in REFERENCES["border_labels"].items():
        mask = case["mask"]
        pixels = np.array(mask["values"], dtype=np.int64)
        if mask["dtype"] == "bool":
            pixels = pixels.astype(bool)
        elif mask["dtype"] == "float32":
            pixels = pixels.astype(np.float32)
        else:
            pixels = pixels.astype(mask["dtype"])
        pixels = pixels.reshape(mask["shape"])
        expected = case["result"]
        if "value" in expected:
            assert sorted(border_labels(pixels, "the mask")) == expected["value"], name
        else:
            with pytest.raises(ValueError) as raised:
                border_labels(pixels, "the mask")
            assert str(raised.value) == expected["message"], name


def test_the_fit_refuses_what_it_cannot_fit(run):
    name, inputs, reference = run
    channels = reference["channels"]
    with pytest.raises(ValueError, match="not fitted on a run"):
        fit_scaling(inputs, NormalizationSettings(scope="plane"), channels)
    with pytest.raises(ValueError, match="source"):
        fit_scaling(inputs, NormalizationSettings(scope="fov"), channels, source="disk")
    with pytest.raises(ValueError, match="is not a FOV of this run"):
        fit_scaling(
            inputs, NormalizationSettings(scope="fov"), channels, fovs=[("a", "b", "c", "d")]
        )
    with pytest.raises(FitError, match="FIT_HISTOGRAM_MISSING") as raised:
        fit_scaling(inputs, NormalizationSettings(scope="fov"), ["GFP"])
    assert raised.value.code == "FIT_HISTOGRAM_MISSING"
    one = inputs.fovs()[0].key
    subset = fit_scaling(inputs, NormalizationSettings(scope="fov"), channels, fovs=[one])
    assert subset.fovs == (one,) and len(subset.groups) == 1


def test_every_fit_refusal_has_its_code_and_ends_with_its_fix():
    from morphobricks_preprocessing import fit_errors

    built = [
        fit_errors.fit_histogram_binning("img.tif::z=0,t=0 (DNA)", "100 bins, not 65536"),
        fit_errors.fit_histogram_missing("img.tif::z=0,t=0 (DNA)", "no histogram"),
        fit_errors.fit_group_undefined("Day1", "no finite pixel"),
        fit_errors.fit_repeat_name_ambiguous("rep1", ["Day1", "Day2"]),
        fit_errors.fit_no_object("Nuclei"),
    ]
    for error in built:
        assert str(error).startswith(f"{error.code}: ") and str(error).endswith(error.fix)
        assert error.code in fit_errors.FIT_CODES
    with pytest.raises(ValueError):
        FitError("OTHER", "x", "y")


def test_repeat_groups_is_one_public_type():
    groups = RepeatGroups({("b", "r"): "R1", ("a", "r"): "R1"}, "f" * 64)
    assert list(groups.groups) == [("a", "r"), ("b", "r")]
    assert groups.record() == {
        "source": "experiment_description",
        "repeats_digest": "f" * 64,
        "groups": {"a/r": "R1", "b/r": "R1"},
    }
    with pytest.raises(FitError, match="missing_repeat_group|no repeat group"):
        groups.require([("c", "r")])


def test_an_image_changed_since_the_run_is_never_fitted(tmp_path):
    made = make_described_run(tmp_path / "run", VALID["v01"].data)
    inputs = RunInputs.open(made.output)
    first = inputs.fovs()[0]
    image = made.experiment / first.relative_path
    image.write_bytes(image.read_bytes() + b"\0")
    settings = NormalizationSettings(scope="fov")
    with pytest.raises(Exception) as raised:
        fit_scaling(inputs, settings, ["DNA"], fovs=[first.key])
    assert getattr(raised.value, "code", None) == "RUN_FOLDER_STALE"
