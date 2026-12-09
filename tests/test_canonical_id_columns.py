"""The canonical IDs a brick writes beside the FOV key (owner decision 114, 9 December 2026).

Every brick writes ``repeat_group``, ``condition_id`` and ``technical_repeat_id`` right after
``position_id`` in its FOV-level and object-level tables, so that one brick's table reaches
MorphoCoverage. ``canonical_ids`` gives them, from a ``Fov`` or a ``FovSelection``, as the
published description gives them: here on runs whose folder labels are not the IDs (``v03``:
repeats ``Day1``/``Day2`` in folders ``rep1``, ``experiment_23``, ...; ``v33``: condition
``ctrl`` in folder ``control``), so a value taken from a folder label would show.
"""

from __future__ import annotations

import warnings
from dataclasses import replace

import pytest

import morphobricks_preprocessing as package
from described_tree import run_described
from description_tree import MAPPING, build_experiment
from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.fov_identity import CANONICAL_ID_COLUMNS, canonical_ids
from morphobricks_preprocessing.run_inputs import RunInputs, RunInputsError
from morphobricks_preprocessing.run_inputs_request import Request
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}


def _open(tmp_path, name):
    data = VALID[name].data
    description = description_from_bytes(data)
    root, out = tmp_path / "exp", tmp_path / "out"
    out.mkdir()
    build_experiment(root, description)
    (out / "morphobricks.toml").write_bytes(data)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert run_described(root, MAPPING, output_folder=out).written
    return RunInputs.open(out), description


def _expected(description, key):
    """The IDs the description gives the folders of ``key``, looked up independently."""
    condition, repeat, technical = key[:3]
    for repeat_id, entry in description.repeats.items():
        for condition_id, member in entry.members.items():
            if (
                description.conditions[condition_id].source_folder == condition
                and member.source_repeat == repeat
            ):
                for unit_id, unit in member.technical_repeats.items():
                    if unit.source_folder == technical:
                        return {
                            "repeat_group": repeat_id,
                            "condition_id": condition_id,
                            "technical_repeat_id": unit_id,
                        }
    raise AssertionError(f"{key} is not in the description")


def test_the_names_are_the_specs_and_exported():
    assert CANONICAL_ID_COLUMNS == ("repeat_group", "condition_id", "technical_repeat_id")
    assert package.CANONICAL_ID_COLUMNS is CANONICAL_ID_COLUMNS
    assert package.canonical_ids is canonical_ids
    assert {"CANONICAL_ID_COLUMNS", "canonical_ids"} <= set(package.__all__)
    assert not set(CANONICAL_ID_COLUMNS) & set(package.FOV_KEY)


@pytest.mark.parametrize("name", ["v03", "v33"])
def test_each_fov_and_selection_gives_the_descriptions_ids_not_the_folder_labels(tmp_path, name):
    inputs, description = _open(tmp_path, name)
    fovs = inputs.fovs()
    selections = inputs.resolve_request(Request(("DNA",))).selections
    assert len(selections) == len(fovs) > 0
    differs = False
    for fov, selection in zip(fovs, selections, strict=True):
        assert selection.key == fov.key
        ids = canonical_ids(fov)
        assert tuple(ids) == CANONICAL_ID_COLUMNS
        assert ids == _expected(description, fov.key) == canonical_ids(selection)
        differs |= (ids["repeat_group"], ids["condition_id"]) != fov.key[:2]
    assert differs  # the fixture's labels are not its IDs, so a label taken would show


def test_a_fov_built_by_hand_without_ids_is_refused_naming_it(tmp_path):
    inputs, _ = _open(tmp_path, "v03")
    fov = inputs.fovs()[0]
    with pytest.raises(RunInputsError, match=f"{fov.relative_path} has no repeat_group"):
        canonical_ids(replace(fov, repeat_group=None))
    with pytest.raises(RunInputsError, match="has no condition_id, technical_repeat_id"):
        canonical_ids(replace(fov, condition_id="", technical_repeat_id=None))
