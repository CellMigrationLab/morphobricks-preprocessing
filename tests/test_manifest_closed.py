"""Version 7 of the run manifest is closed at every level (Spec ADR 0010 VC15, P68).

The manifests are those of real runs that between them write every key a run writes only when
it applies. In each, an unknown key put in any object is refused and so is any key taken away
that every run writes: a key forgotten here would refuse a good run, or let one through that
this version does not understand.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, RunInputs
from morphobricks_preprocessing.lab_links import LabLinks
from morphobricks_preprocessing.manifest import ManifestFormatError, RunManifest, parse_manifest
from morphobricks_preprocessing.manifest_closed import MASK_FILE, _differences
from morphobricks_preprocessing.mask_declare import ignore_masks
from morphobricks_preprocessing.run.modes import RunMode
from older_manifests import as_version_6
from test_run_projection import projected_run
from volume_tree import CALIBRATED, manifest_data, stack, write_manifest_data, write_ome
from zarr_tree import write_labels, write_ngff

CONTRACT = Path(__file__).parents[1] / "docs" / "advanced" / "contract.md"
OPEN_MAPS = (
    "versions",
    "image_qc.settings",
    "experiment_description.channel_coverage",
    "checks[0].counts",
)
"""Objects keyed by a name that is not a field: packages; the metric version's own settings; the
repeats and channels, and the axes, which ``RunInputs.open`` computes again and compares."""
WHEN_IT_APPLIES = {"masks", "projection", "lab_links", "ignored_masks"}
IN_AN_ENTRY = {"inventory_sha256", "content_sha256", "raw_channel_names"}
LINKS = {
    "repository_url": "https://example.org/lab/run",
    "commit": "a" * 40,
    "experiment_path": "day1",
}


RECORD = {
    "type": "reconfirmation",
    "id_kind": "repeats",
    "old_id": "Day1",
    "new_id": "R001",
    "confirmed_on": "2026-11-06",
    "old_sha256": "absent",
    "new_sha256": "9" * 64,
}


def zarr_run(tmp_path):
    """OME-Zarr images with named channels and labels, one label type skipped, and lab links."""
    root, out = tmp_path / "exp", tmp_path / "out"
    for repeat in ("rep1", "rep2"):
        image = root / "ctrl" / repeat / "a.ome.zarr"
        write_ngff(image, stack(c=2, y=8, x=8), "cyx", channel_names=["DNA ", "Actin"])
        write_labels(image, {n: np.eye(8, dtype=np.uint8) for n in ("Nuclei", "Old")}, "yx")
    out.mkdir()
    ignore_masks(out, ["Old"])
    mode = RunMode(lab_links=LabLinks.from_data(LINKS))
    result = run_described(root, AxisMapping("CYX", "CYX"), output_folder=out, mode=mode)
    assert result.written, [i.message for i in result.issues if i.is_error]
    return out


def plain_run(tmp_path):
    """Two plain images: none of the keys written only when they apply."""
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(), "YX", **CALIBRATED)
    write_ome(root / "drug/rep1/b.ome.tif", stack(start=7), "YX")
    mode = RunMode(verify_content=False)
    assert run_described(root, AxisMapping("YX", "YX"), output_folder=out, mode=mode).written
    return out


RUNS = {
    "plain": (plain_run, set(), set()),
    "zarr": (zarr_run, {"masks", "lab_links", "ignored_masks"}, IN_AN_ENTRY),
    "projected": (
        lambda folder: projected_run(folder, masks=True)[1],
        {"masks", "projection"},
        {"content_sha256"},
    ),
}


@pytest.fixture(scope="module", params=list(RUNS))
def real(request, tmp_path_factory):
    """Return a real run's output folder, its manifest and the optional keys it must hold."""
    build, top, entry = RUNS[request.param]
    out = build(tmp_path_factory.mktemp(request.param))
    return out, manifest_data(out), top, entry


def objects(value, where=""):
    """Yield every JSON object inside ``value`` with its place, ``files[0].roles``."""
    if isinstance(value, dict):
        yield where, value
        for key, item in value.items():
            yield from objects(item, f"{where}.{key}" if where else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from objects(item, f"{where}[{index}]")


def at(data, where):
    return next(found for place, found in objects(data) if place == where)


def closed(where):
    return not where.startswith(OPEN_MAPS)


def reads(data):
    try:
        RunManifest.from_dict(data)
    except ManifestFormatError:
        return False
    return True


def refusal(data):
    with pytest.raises(ManifestFormatError) as caught:
        RunManifest.from_dict(data)
    return str(caught.value)


def test_a_real_run_reads_and_holds_the_keys_that_apply(real):
    out, data, top, entry = real
    assert RunInputs.open(out).manifest.to_dict() == data
    assert set(data) & WHEN_IT_APPLIES == top
    assert set(data["files"][0]) & IN_AN_ENTRY == entry


def test_p68_an_unknown_key_is_refused_wherever_it_is(real):
    _, data, _, _ = real
    places = [where for where, _ in objects(data) if closed(where)]
    assert {"", "settings", "settings.histogram", "axis_mapping", "labels[0]", "files[0]",
            "files[0].pixel_sizes[0]", "consumer_check", "image_qc"} <= set(places)  # fmt: skip
    accepted = []
    for where in places:
        edited = copy.deepcopy(data)
        at(edited, where)["later"] = 1
        accepted += [where] if reads(edited) else []
    assert accepted == []


def test_p68_a_missing_key_is_refused_wherever_it_is(real):
    _, data, _, _ = real
    accepted = set()
    for where, key in [(w, k) for w, found in objects(data) if closed(w) for k in found]:
        edited = copy.deepcopy(data)
        del at(edited, where)[key]
        if reads(edited):
            accepted.add((re.sub(r"[0-9]+", "", where), key))
    when = {("", key) for key in WHEN_IT_APPLIES} | {("files[]", key) for key in IN_AN_ENTRY}
    inside = {
        ("masks.files[]", "inventory_sha256"),
        ("experiment_description.masks.Nuclei.files[]", "inventory_sha256"),
        ("experiment_description.masks", "Nuclei"),  # an ID, not a field
        ("experiment_description.units[]", "images_without_header_channel_names"),
    }
    assert accepted <= when | inside


def test_p68_a_key_of_a_later_version_says_so_and_what_to_do(real):
    _, data, _, _ = real
    for where in ("", "files[0]", "masks.files[0]", "experiment_description"):
        edited = copy.deepcopy(data)
        if where.startswith("masks") and "masks" not in data:
            continue
        at(edited, where)["later"] = {"a": 1}
        said = refusal(edited)
        if where == "experiment_description":
            continue  # its own strict reader refuses it
        name = f"{where}.later" if where else "later"
        assert f"holds {name}, which this version of preprocessing does not know" in said
        assert "made by a newer version of preprocessing, or the file was changed" in said
        assert "Update morphobricks-preprocessing" in said and "Run preprocessing again" in said


def test_p68_a_run_folder_with_an_unknown_key_is_not_opened(tmp_path):
    out = plain_run(tmp_path)
    write_manifest_data(out, {**manifest_data(out), "later": 1})
    with pytest.raises(ManifestFormatError, match="holds later, which"):
        RunInputs.open(out)


def test_a_key_that_applies_is_left_out_never_null(real):
    _, data, top, _ = real
    for key in WHEN_IT_APPLIES - top:
        assert f"holds {key}, which" in refusal({**data, key: None})


def test_a_value_of_another_json_type_is_refused(real):
    _, data, _, _ = real
    edited = copy.deepcopy(data)
    edited["settings"]["bin_count"] = float(edited["settings"]["bin_count"])
    assert "settings.bin_count = " in refusal(edited)


@pytest.mark.parametrize(
    ("where", "key", "value"),
    [
        ("masks", "folder", 1),
        ("masks", "types", "Nuclei"),
        ("masks.files[0]", "size", 1.0),
        ("masks.files[0]", "size", True),
        ("masks.files[0]", "shape", "8"),
        ("masks.files[0]", "axes", None),
        ("experiment_description.masks.Nuclei", "images", "2"),
        ("experiment_description.masks.Nuclei.files[0]", "status", None),
        ("experiment_description.masks", "Nuclei", []),
        ("masks", "types", [1]),
        ("masks.files[0]", "shape", ["a", None]),
        ("masks.files[0]", "shape", [6.0, 8.0]),
        ("masks.files[0]", "shape", [0, 8]),
        ("masks.files[0]", "shape", [8]),
        ("masks.files[0]", "roles", "QX"),
        ("masks.files[0]", "roles", "YY"),
        ("masks.files[0]", "roles", "ZT"),
        ("masks.files[0]", "axes_from", "confirmed"),
        ("masks.files[0]", "source", "elsewhere"),
        ("experiment_description.masks.Nuclei", "representation", "labels"),
        ("experiment_description.masks.Nuclei", "status", "done"),
        ("experiment_description.masks.Nuclei.files[0]", "status", "done"),
        ("experiment_description.masks.Nuclei.files[0]", "roles", "QX"),
    ],
)
def test_a_masks_entry_of_another_shape_is_refused(real, where, key, value):
    _, data, top, _ = real
    if "masks" not in top:
        pytest.skip("a run without masks")
    edited = copy.deepcopy(data)
    at(edited, where)[key] = value
    assert f"records {where}.{key} = " in refusal(edited)


def test_a_null_mask_file_is_refused_in_plain_words(real):
    _, data, top, _ = real
    if "masks" not in top:
        pytest.skip("a run without masks")
    edited = copy.deepcopy(data)
    edited["masks"]["files"].append(None)
    count = len(data["masks"]["files"])
    assert f"records masks.files[{count}] = null, which is not an object" in refusal(edited)


@pytest.mark.parametrize(
    "edit",
    [
        lambda settings: settings.clear(),
        lambda settings: settings.update(later=1),
        lambda settings: settings.update(tile_grid=[4, 4]),
    ],
)
def test_the_settings_of_this_qc_version_are_its_own(real, edit):
    _, data, _, _ = real
    edited = copy.deepcopy(data)
    edit(edited["image_qc"]["settings"])
    assert "image_qc.settings" in refusal(edited)
    edited["image_qc"]["qc_version"] = "3"  # another version's settings are not known here
    assert RunManifest.from_dict(edited).to_dict()["image_qc"] == edited["image_qc"]


def test_a_key_written_twice_is_refused(real):
    out, data, _, _ = real
    text = (out / "run_manifest.json").read_text(encoding="utf-8")
    for key in ("small_copies", "bin_count"):
        twice = text.replace(f'"{key}":', f'"{key}": 5, "{key}":', 1)
        with pytest.raises(ManifestFormatError, match=f"holds the key {key} twice"):
            parse_manifest(twice.encode("utf-8"), "run_manifest.json")
    older = json.dumps(as_version_6(copy.deepcopy(data)))
    twice = older.replace('"bin_count":', '"bin_count": 5, "bin_count":', 1)
    assert parse_manifest(twice.encode("utf-8"), "x").settings.bin_count == 65536


def test_the_records_of_a_description_are_checked(real):
    _, data, _, _ = real
    edited = copy.deepcopy(data)
    edited["experiment_description"]["records"] = [dict(RECORD)]
    assert RunManifest.from_dict(edited).to_dict() == edited
    edited["experiment_description"]["records"][0]["later"] = 1
    assert "experiment_description.records[0]" in refusal(edited)


def test_small_copies_is_required_and_null(real):
    _, data, _, _ = real
    assert data["small_copies"] is None
    assert "small_copies" in refusal({k: v for k, v in data.items() if k != "small_copies"})
    assert "small_copies is not null" in refusal({**data, "small_copies": {"file": "a"}})
    older = as_version_6(copy.deepcopy(data))
    RunManifest.from_dict(older)
    assert "version 6 but holds small_copies" in refusal({**older, "small_copies": None})


def test_a_version_6_manifest_is_read_as_written_whatever_else_it_holds(real):
    _, data, _, _ = real
    older = as_version_6(copy.deepcopy(data))
    assert RunManifest.from_dict({**older, "later": 1}).manifest_version == "6"


def test_the_contract_lists_every_key(real):
    _, data, _, _ = real
    text = CONTRACT.read_text(encoding="utf-8")
    row = r"^\| `([a-z0-9_.\[\]]+)` \| (always|always, may be null|only when it applies) \|"
    rows = dict(re.findall(row, text, re.M))
    for key, value in data.items():
        assert rows[key].startswith("only when") == (key in WHEN_IT_APPLIES), key
        if value is None:
            assert rows[key] == "always, may be null", key
    for key, value in data["files"][0].items():
        rule = rows[f"files[].{key}"]
        assert rule.startswith("only when") == (key in IN_AN_ENTRY), key
        if value is None:
            assert rule == "always, may be null", key
    assert {k.removeprefix("masks.files[].") for k in rows if k.startswith("masks.files[].")} == {
        *MASK_FILE,
        "inventory_sha256",
    }


def test_equal_values_of_two_json_types_are_told_apart():
    def places(found, known):
        return [where for where, _, _ in _differences({"a": [found]}, {"a": [known]}, "")]

    values = [
        "1",
        "",
        "\u00e9",
        "\ud800",
        0,
        1,
        True,
        False,
        None,
        1.0,
        0.0,
        -0.0,
        0.1,
        [],
        {},
        [1],
    ]
    for found in values:
        for known in values:
            same = json.dumps(found) == json.dumps(known)
            assert places(found, known) == ([] if same else ["a[0]"]), (found, known)
