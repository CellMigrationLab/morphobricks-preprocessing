"""One new image of a described experiment, registered as a small run of its own.

``workflow.register_field`` composes the existing steps; these tests check what it adds: the small
run says about the image exactly what the run of the whole experiment says, a file that is not
finished is refused and nothing of it is kept, and the experiment is never written to.
"""

from __future__ import annotations

import json
import os
import tomllib
from dataclasses import replace

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from described_tree import run_described
from morphobricks_preprocessing import dataset_field, field_files
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.field_fit import experiment_issues
from morphobricks_preprocessing.field_source import read_source
from morphobricks_preprocessing.tiff_incomplete import header_values_lost

DAY = "2026-12-04"
NEW = "treated/repeat_1/image_03.tif"


def _image(path, seed, *, ome=True, channels=("DAPI", "Actin"), size=64, **options):
    path.parent.mkdir(parents=True, exist_ok=True)
    shape = (len(channels), size, size)
    data = np.random.default_rng(seed).integers(0, 200, shape, dtype=np.uint8)
    metadata = {"axes": "CYX", "Channel": {"Name": list(channels)}} if ome else None
    tifffile.imwrite(path, data, ome=ome, photometric="minisblack", metadata=metadata, **options)


def _run(root, out, *, axes=None, settings=None):
    plan = mp.plan_preprocessing(root, out, axes=axes)
    result = mp.preprocess_dataset(plan, settings=settings)
    assert result.written, result.issues


def _answers(scan, ome):
    """The user's answers: every ID and repeat confirmed, and treated compared with ctrl."""
    draft = scan.draft
    channels = {"DNA": "DAPI", "ACTIN": "Actin"}
    return wf.DraftAnswers(
        "absent",
        wf.SPEC_COMMIT,
        conditions={
            "ctrl": wf.ConditionAnswer("ctrl", reference=""),
            "treated": wf.ConditionAnswer("treated", reference="ctrl"),
        },
        technical_repeats={k: s.proposed for k, s in draft.technical_repeats.items()},
        repeats={k: wf.RepeatAnswer(r.id.proposed, DAY) for k, r in draft.repeats.items()},
        units={
            (r.condition, r.biological_repeat, r.technical_repeat): wf.UnitAnswer(
                tuple(channels), "channels"
            )
            for r in draft.unit_rows()
        },
        channels={
            c: wf.ChannelAnswer(header_names=(name,) if ome else None)
            for c, name in channels.items()
        },
    )


def _experiment(tmp_path, *, ome=True, settings=None):
    """Two conditions, two repeats, described and run before the new image is saved."""
    root, out = tmp_path / "experiment", tmp_path / "out"
    for i, folder in enumerate(("ctrl/repeat_1", "treated/repeat_1", "treated/repeat_2")):
        for j in (1, 2):
            _image(root / folder / f"image_0{j}.tif", 10 * i + j, ome=ome)
    scan = mp.scan_dataset(root, out)
    answers = _answers(scan, ome)
    letters = mp.describe_dataset(scan, answers).suggested_axes.axes
    made = mp.register_dataset(scan, answers, axes=mp.AxisMapping(letters, ("C", "Y", "X")))
    assert made.published, (made.blockers, made.issues)
    entries = [wf.calibration_entry("treated", axis, 0.5, "um") for axis in "XY"]
    entries += [wf.calibration_entry("ctrl", axis, 0.25, "um") for axis in "XY"]
    wf.write_calibration(wf.Calibration(tuple(entries)), out, experiment_root=root)
    _run(root, out, axes=None if ome else "CYX", settings=settings)
    return root, out


def _register(out, folder, image=NEW, **options):
    return wf.register_field(image, out, folder, **{"settle_seconds": 0, **options})


def _files(folder):
    return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()}


def _entry(output, image=NEW):
    manifest = mp.read_manifest(output / mp.MANIFEST_FILENAME)
    return next(entry for entry in manifest.files if entry.relative_path == image)


def _selection(output, image=NEW):
    resolved = mp.RunInputs.open(output).resolve_request(mp.Request(channel_ids=("ACTIN", "DNA")))
    assert not resolved.refusals
    return next(s for s in resolved.selections if s.relative_path == image)


def _refused(out, folder, image=NEW, **options):
    with pytest.raises(wf.FieldRefused) as refused:
        _register(out, folder, image, **options)
    assert refused.value.message and refused.value.action
    return refused.value


def test_a_field_says_what_the_whole_run_says_about_it(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    before = _files(root), _files(out)
    field = _register(out, tmp_path / "field")
    assert (_files(root), _files(out)) == before  # the experiment is only read
    assert field.image == NEW and field.output_folder == tmp_path / "field" / "preprocessing"

    _run(root, out)  # the whole experiment, once acquisition has ended
    small, whole = _entry(field.output_folder), _entry(out)
    assert small == whole  # identity, labels, axes, shape, pixel sizes and their source
    assert _selection(field.output_folder) == _selection(out)

    texts = [(o / "morphobricks.toml").read_text("utf-8") for o in (field.output_folder, out)]
    mine, full = map(tomllib.loads, texts)
    assert mine["channels"] == full["channels"]
    assert full["conditions"]["treated"]["reference"] == "ctrl"
    assert mine["conditions"] == {"treated": {"source_folder": "treated"}}  # ctrl is not there
    small, whole = (t["repeats"]["repeat_1"] for t in (mine, full))
    assert small["confirmed_on"] == whole["confirmed_on"] == DAY  # copied, never today
    assert small["members"].keys() == {"treated"}
    layouts = [r["members"]["treated"]["technical_repeats"] for r in (small, whole)]
    assert layouts[0] == layouts[1]


def test_the_record_names_the_answers_taken_over(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    field = _register(out, tmp_path / "field", root / NEW)  # a full path is taken too
    record = json.loads(field.record.read_text("utf-8"))
    assert record["image"] == NEW and record["size"] == (root / NEW).stat().st_size
    assert record["description_sha256"] == mp.file_sha256(out / "morphobricks.toml")
    assert record["run_manifest_sha256"] == mp.file_sha256(out / mp.MANIFEST_FILENAME)


def test_the_record_says_the_run_is_provisional(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    record = json.loads(_register(out, tmp_path / "field").record.read_text("utf-8"))
    assert record["provisional"] is True and "whole experiment" in record["provisional_because"]


def test_the_recorded_settings_are_taken_over(tmp_path):
    settings = {"common": {"bin_count": 64, "robust_quantiles": [0.02, 0.9]}}
    root, out = _experiment(tmp_path, settings=settings)
    _image(root / NEW, 99)
    field = _register(out, tmp_path / "field")
    manifests = [mp.read_manifest(o / mp.MANIFEST_FILENAME) for o in (field.output_folder, out)]
    small, whole = (m.settings for m in manifests)
    assert small.bin_count == whole.bin_count == 64
    assert small.histogram == whole.histogram


def test_a_plain_stack_needs_its_axes_stated(tmp_path):
    root, out = _experiment(tmp_path, ome=False)
    _image(root / NEW, 99, ome=False)
    assert _refused(out, tmp_path / "field").code == "axes_needed"
    assert _refused(out, tmp_path / "field", axes="YX").code == "axes_do_not_fit"
    field = _register(out, tmp_path / "field", axes="CYX")
    assert _entry(field.output_folder).roles == ("C", "Y", "X")


@pytest.mark.parametrize("axes", [None, "CYX"])
@pytest.mark.parametrize("compression", [None, "zlib"])
@pytest.mark.parametrize("lost", [1, 200, 5000, 80_000, 126_000])
def test_a_truncated_file_is_refused_and_nothing_is_kept(tmp_path, lost, compression, axes):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99, size=256, compression=compression)
    os.truncate(root / NEW, max((root / NEW).stat().st_size - lost, 0))
    refused = _refused(out, tmp_path / "field", axes=axes)
    assert refused.code == "field_not_readable" and "incomplete" in refused.message
    assert not (tmp_path / "field").exists()


@pytest.mark.parametrize("bigtiff", [False, True])
@pytest.mark.parametrize("byteorder", ["<", ">"])
def test_header_values_lost_reads_both_tiff_layouts(tmp_path, bigtiff, byteorder):
    _image(tmp_path / "a.tif", 1, bigtiff=bigtiff, byteorder=byteorder)
    assert not header_values_lost(tmp_path / "a.tif")
    os.truncate(tmp_path / "a.tif", (tmp_path / "a.tif").stat().st_size - 1)
    assert header_values_lost(tmp_path / "a.tif")


def test_a_growing_file_is_refused_until_it_is_finished(tmp_path, monkeypatch):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    whole = (root / NEW).read_bytes()
    (root / NEW).write_bytes(whole[:1000])
    waited = []

    def microscope(seconds):
        waited.append(seconds)
        (root / NEW).write_bytes(whole)

    monkeypatch.setattr(field_files.time, "sleep", microscope)
    refused = _refused(out, tmp_path / "field", settle_seconds=3)
    assert refused.code == "field_still_written" and waited == [3]
    assert not (tmp_path / "field").exists()
    monkeypatch.setattr(field_files.time, "sleep", waited.append)
    assert _register(out, tmp_path / "field", settle_seconds=3).run.written


def test_a_file_that_changes_after_it_was_copied_is_refused(tmp_path, monkeypatch):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    real = dataset_field.preprocess_dataset

    def saved_again(*args, **options):
        os.utime(root / NEW, ns=(1, 1))
        return real(*args, **options)

    monkeypatch.setattr(dataset_field, "preprocess_dataset", saved_again)
    assert _refused(out, tmp_path / "field").code == "field_still_written"
    assert not (tmp_path / "field").exists()


@pytest.mark.parametrize("folder", ["new/repeat_1", "treated/repeat_9", "ctrl/repeat_2"])
def test_a_folder_that_was_not_described_is_refused(tmp_path, folder):
    root, out = _experiment(tmp_path)
    _image(root / folder / "image_01.tif", 99)
    refused = _refused(out, tmp_path / "field", f"{folder}/image_01.tif")
    assert refused.code == "field_not_described" and folder.split("/")[0] in refused.message


def test_another_number_of_channels_is_refused(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99, channels=("DAPI", "Actin", "Tubulin"))
    refused = _refused(out, tmp_path / "field")
    assert refused.code == "field_does_not_fit" and (refused.issues or "channel" in refused.message)


def test_what_is_not_an_image_of_the_experiment_is_refused(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    _image(tmp_path / "elsewhere.tif", 1)
    codes = {
        _refused(out, tmp_path / "f", tmp_path / "elsewhere.tif").code: "outside",
        _refused(out, tmp_path / "f", "../elsewhere.tif").code: "outside",
        _refused(out, tmp_path / "f", "treated/repeat_1/none.tif").code: "missing",
        _refused(out, tmp_path / "f", "treated/repeat_1").code: "folder",
        _refused(out, root / "f").code: "inside",
        _refused(out, out / "f").code: "inside",
        _refused(tmp_path / "nothing", tmp_path / "f").code: "no run",
    }
    assert codes == {
        "field_outside_experiment": "outside",
        "field_missing": "missing",
        "field_not_a_file": "folder",
        "field_folder_inside_experiment": "inside",
        "experiment_not_preprocessed": "no run",
    }
    assert not (tmp_path / "f").exists()


def test_a_registered_field_is_never_replaced(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    _register(out, tmp_path / "field")
    before = _files(tmp_path / "field")
    assert _refused(out, tmp_path / "field").code == "field_folder_exists"
    assert _files(tmp_path / "field") == before


def test_a_description_gone_since_the_run_is_refused(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    (out / "morphobricks.toml").unlink()
    assert _refused(out, tmp_path / "field").code == "experiment_not_described"


def test_only_one_of_two_calls_gets_the_folder(tmp_path, monkeypatch):
    """The folder is made before the wait: a second call during it is refused and harms nothing."""
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    seen = []

    def meanwhile(_):
        seen.append(_refused(out, tmp_path / "field").code)

    monkeypatch.setattr(field_files.time, "sleep", meanwhile)
    field = _register(out, tmp_path / "field", settle_seconds=1)
    assert seen == ["field_folder_exists"] and field.record.is_file()
    assert mp.RunInputs.open(field.output_folder)


@pytest.mark.parametrize("theirs", ["notes.txt", "mine/notes.txt"])
def test_a_refused_call_leaves_what_others_put_in_the_folder(tmp_path, monkeypatch, theirs):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    note = tmp_path / "field" / theirs

    def meanwhile(_):
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("keep")
        os.utime(root / NEW, ns=(1, 1))

    monkeypatch.setattr(field_files.time, "sleep", meanwhile)
    assert _refused(out, tmp_path / "field", settle_seconds=1).code == "field_still_written"
    assert list(_files(tmp_path / "field")) == [note]


def test_an_excluded_image_is_refused(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, exclude=[NEW])).written
    assert _refused(out, tmp_path / "field").code == "field_excluded"


def _pixels(shape, dtype=np.uint8):
    return np.random.default_rng(5).integers(1, 200, shape).astype(dtype)


def _save(path, pixels, axes="CYX", names=("DAPI", "Actin")):
    metadata = {"axes": axes, **({"Channel": {"Name": list(names)}} if names else {})}
    tifffile.imwrite(path, pixels, ome=True, photometric="minisblack", metadata=metadata)


@pytest.mark.parametrize(
    ("name", "saved", "code"),
    [
        ("image_03.tif", {"pixels": _pixels((2, 64, 64), np.uint16)}, "mixed_dtypes"),
        ("image_03.tif", {"pixels": _pixels((3, 2, 64, 64)), "axes": "TCYX"}, None),
        ("image_03.tif", {"pixels": _pixels((3, 2, 64, 64)), "axes": "ZCYX"}, None),
        ("image_03.tif", {"pixels": _pixels((2, 64, 64)), "names": ()}, "R_UNIT_NOT_HOMOGENEOUS"),
        ("image_02.tiff", {"pixels": _pixels((2, 64, 64))}, "duplicate_position_id"),
    ],
)
def test_what_the_whole_run_would_refuse_is_refused(tmp_path, name, saved, code):
    root, out = _experiment(tmp_path)
    image = f"treated/repeat_1/{name}"
    _save(root / image, **saved)
    refused = _refused(out, tmp_path / "field", image)
    assert refused.code == "field_does_not_fit" and not (tmp_path / "field").exists()
    codes = {issue.code for issue in refused.issues}
    whole = mp.preprocess_dataset(mp.plan_preprocessing(root, out))
    assert not whole.written and codes <= {issue.code for issue in whole.issues}
    assert code is None or code in codes


def test_an_image_whose_mask_name_is_taken_is_refused(tmp_path):
    """The whole run refuses the image already there, once the one it is named after is saved."""
    root, out = _experiment(tmp_path)
    taken = NEW.replace(".tif", "_mask.tif")
    _image(root / taken, 98)
    _run(root, out)
    _image(root / NEW, 99)
    refused = _refused(out, tmp_path / "field")
    assert refused.code == "field_does_not_fit"
    assert [(i.code, i.paths) for i in refused.issues] == [("image_named_as_mask", (taken,))]
    whole = mp.preprocess_dataset(mp.plan_preprocessing(root, out))
    assert "image_named_as_mask" in {issue.code for issue in whole.issues}
    (root / NEW).rename(tmp_path / "aside.tif")
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, exclude=[taken])).written
    (tmp_path / "aside.tif").rename(root / NEW)
    assert _register(out, tmp_path / "field").record.is_file()  # you excluded the other one


def test_the_experiment_can_be_reached_through_a_link(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    link = tmp_path / "link"
    try:
        link.symlink_to(root, target_is_directory=True)
    except OSError:
        pytest.skip("symbolic links are not permitted here")
    assert _register(out, tmp_path / "field", link / NEW).image == NEW


@pytest.mark.parametrize("slices", [3, 5])
def test_a_z_stack_is_accepted_once_you_chose_to_keep_them(tmp_path, slices):
    root, out = tmp_path / "experiment", tmp_path / "out"
    for name in ("image_01.tif", "image_02.tif"):
        (root / "treated/repeat_1").mkdir(parents=True, exist_ok=True)
        _save(root / "treated/repeat_1" / name, _pixels((3, 2, 32, 32)), "ZCYX")
    roles = mp.prefill_mapping("ZCYX")
    assert not run_described(root, roles, output_folder=out).written  # nothing chosen yet
    plan = mp.plan_preprocessing(root, out, axes="ZCYX", keep_z_stacks=True)
    assert mp.preprocess_dataset(plan).written
    _save(root / NEW, _pixels((slices, 2, 32, 32)), "ZCYX")
    field = _register(out, tmp_path / "field")
    _run(root, out)
    assert _entry(field.output_folder) == _entry(out)


@pytest.mark.parametrize("size", range(9))
def test_a_file_of_a_few_bytes_is_refused(tmp_path, size):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    (root / NEW).write_bytes((root / NEW).read_bytes()[:size])
    assert _refused(out, tmp_path / "field").code == "field_not_readable"
    assert not (tmp_path / "field").exists()


def test_other_axis_roles_than_the_experiments_are_reported(tmp_path):
    """Time points given as Z slices, say: the whole run would read the image differently."""
    root, out = _experiment(tmp_path, ome=False)
    _image(root / NEW, 99, ome=False)
    source = read_source(out)
    mapping = source.recorded.mapping
    given = (root, out, source.recorded, source.described, NEW)
    assert experiment_issues(*given, mapping) == ()
    other = replace(mapping, roles=(*mapping.roles[:-2], "X", "Y"))
    assert [issue.code for issue in experiment_issues(*given, other)] == ["axes_differ"]


def test_an_experiment_that_changed_since_its_run_is_refused(tmp_path):
    root, out = _experiment(tmp_path)
    for path in root.rglob("*.tif"):
        os.utime(path, ns=(1, 1))
    _image(root / NEW, 99)
    assert _refused(out, tmp_path / "field").code == "experiment_changed"


def test_a_recorded_image_needs_no_other_to_be_registered(tmp_path):
    """The only unchanged image has nothing to be compared with, but it passed the run."""
    root, out = _experiment(tmp_path)
    image, *others = sorted(p.relative_to(root).as_posix() for p in root.rglob("*.tif"))
    for other in others:
        os.utime(root / other, ns=(1, 1))
    assert _register(out, tmp_path / "field", image).run.written
    os.utime(root / image, ns=(1, 1))  # not the image that passed
    assert _refused(out, tmp_path / "other", image).code == "experiment_changed"


@pytest.mark.parametrize("empty", [slice(None), 1])
def test_planes_of_only_zeros_need_your_statement(tmp_path, empty):
    root, out = _experiment(tmp_path)
    pixels = _pixels((2, 64, 64))
    pixels[empty] = 0
    _save(root / NEW, pixels)
    refused = _refused(out, tmp_path / "field")
    assert refused.code == "field_has_empty_planes" and "ACTIN" in refused.message
    assert ("DNA" in refused.message) == (empty != 1)
    assert not (tmp_path / "field").exists()
    assert _register(out, tmp_path / "field", allow_zero_planes=True).run.written


def test_a_damaged_calibration_is_a_refusal(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    (out / "calibration.csv").write_text("not, a statement\n")
    refused = _refused(out, tmp_path / "field")
    assert refused.code == "calibration_not_readable" and "calibration.csv" in refused.message
