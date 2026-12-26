"""The run side of the Z projection (issue #176): manifest, ``RunInputs``, warning, report.

The regression is ``test_a_run_on_projected_copies_records_and_exposes_the_projection``:
before, the manifest had no ``projection`` key and ``RunInputs`` had no ``projection``, so a
brick reading the run saw plain 2-D images with no trace of the method or the source.
"""

import json

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    Projection,
    RunInputs,
    convert_experiment,
)
from morphobricks_preprocessing.conversion_record import RECORD_FILENAME
from morphobricks_preprocessing.manifest import ManifestFormatError, read_manifest
from morphobricks_preprocessing.projection_run import MASKS_WARNING, RunProjection
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from morphobricks_preprocessing.workflow import FieldRefused, register_field
from test_projection_convert import (
    NAMES,
    ZCYX,
    codes,
    stack_experiment,
    write_mask,
    write_stack,
)

CYX = AxisMapping("CYX", tuple("CYX"))
pytestmark = pytest.mark.filterwarnings("ignore:No experiment description:UserWarning")


def projected_run(tmp_path, *, method="max", z_range=None, masks=False):
    """Project two stacks, run on the copies; return (copies, output, masks folder, result)."""
    exp, copies, out = tmp_path / "exp", tmp_path / "copies", tmp_path / "out"
    stack_experiment(exp)
    folder = tmp_path / "masks"
    if masks:
        for name in NAMES:
            write_mask(folder / "Nuclei" / name, (8, 9), "YX")
    done = convert_experiment(exp, ZCYX, copies, projection=Projection(method, z_range),
                              masks_folder=folder if masks else None)  # fmt: skip
    assert done.written, done.issues
    run = run_described(copies, CYX, output_folder=out,
                         masks_folder=folder if masks else None)  # fmt: skip
    assert run.written, run.issues
    return copies, out, folder, run


def manifest_of(out):
    return json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))


def test_a_run_on_projected_copies_records_and_exposes_the_projection(tmp_path):
    copies, out, _, run = projected_run(tmp_path, method="mean", z_range=(1, 4))
    record = json.loads((copies / RECORD_FILENAME).read_text(encoding="utf-8"))
    data = manifest_of(out)["projection"]
    assert data["method"] == "mean" and data["z_range"] == [1, 4]
    assert data["conversion_record"]["sha256"] == manifest_of(out)["conversion_record_sha256"]
    assert [i["relative_path"] for i in data["images"]] == sorted(NAMES)
    assert {tuple(i["z_range"]) for i in data["images"]} == {(1, 4)}
    entry = record["files"][0]["projection"]
    image = next(
        i for i in data["images"] if i["relative_path"] == record["files"][0]["relative_path"]
    )
    for key in ("source_content_sha256", "dtype_rule", "rounding", "source_dtype", "output_dtype"):
        assert image[key] == entry[key]
    assert data["masks_paired"] == [] and data["warnings"] == []
    inputs = RunInputs.open(out)
    assert isinstance(inputs.projection, RunProjection) and inputs.projection.method == "mean"
    assert inputs.projection.image(NAMES[0]).z_range == (1, 4)
    assert inputs.projection.to_dict() == data
    assert "mean projections of slices 1:4 (2 images)" in (out / "discovery_report.txt").read_text()
    assert "projection" in json.loads((out / "discovery_report.json").read_text())["conversion"]
    assert run.issues == () or MASKS_WARNING not in codes(run.issues)


def test_a_run_without_projection_has_no_projection_key(tmp_path):
    """Plain images, and named-axis copies that are not projections, record no projection."""
    exp = tmp_path / "exp"
    for name in NAMES:
        data = np.arange(3 * 8 * 9, dtype=np.uint16).reshape(3, 8, 9)
        write_stack(exp / name, data, "CYX")
    for label, root in (("plain", exp), ("copies", tmp_path / "copies")):
        if root != exp:
            done = convert_experiment(exp, AxisMapping("CYX", tuple("CYX")), root)
            assert done.written, done.issues
        out = tmp_path / f"out_{label}"
        run = run_described(root, CYX, output_folder=out)
        assert run.written, run.issues
        assert "projection" not in manifest_of(out)
        assert RunInputs.open(out).projection is None


def test_2d_masks_on_projected_images_record_the_warning(tmp_path):
    _, out, _, run = projected_run(tmp_path, masks=True)
    warned = [i for i in run.issues if i.code == MASKS_WARNING]
    assert len(warned) == 1 and not warned[0].is_error
    assert "max projections" in warned[0].message and len(warned[0].paths) == 2
    assert "2-D mask" not in warned[0].message  # also said of 3-D masks, which stop the run
    data = manifest_of(out)["projection"]
    assert data["warnings"] == [MASKS_WARNING] and len(data["masks_paired"]) == 2
    assert RunInputs.open(out).projection.warnings == (MASKS_WARNING,)
    text = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert MASKS_WARNING in text and "masks are never projected" in text


def test_3d_masks_next_to_projected_copies_stop_the_run(tmp_path):
    copies, out, masks, _ = projected_run(tmp_path)
    write_mask(masks / "Nuclei" / NAMES[0], (5, 8, 9), "ZYX")
    stopped = run_described(copies, CYX, output_folder=tmp_path / "out2", masks_folder=masks)
    assert not stopped.written and "mask_planes_mismatch" in codes(stopped.issues)


@pytest.mark.parametrize("masks", [(), ("Nuclei",)])
def test_a_projected_copy_is_registered_alone_with_its_record(tmp_path, masks):
    """Live refused every copy: the image was copied without the record of how it was made."""
    copies, out, _, _ = projected_run(tmp_path, masks=bool(masks))
    before = {p: p.read_bytes() for p in copies.rglob("*") if p.is_file()}
    field = register_field(NAMES[0], out, tmp_path / "field", masks=masks, settle_seconds=0)
    whole, alone = RunInputs.open(out).projection, RunInputs.open(field.output_folder).projection
    assert [i.relative_path for i in alone.images] == [NAMES[0]]
    assert alone.image(NAMES[0]) == whole.image(NAMES[0])
    assert (alone.method, alone.source_root) == (whole.method, whole.source_root)
    entries = [
        [f for f in read_manifest(o / "run_manifest.json").files if f.relative_path == NAMES[0]]
        for o in (out, field.output_folder)
    ]
    assert len(entries[0]) == 1 and entries[0] == entries[1]
    assert before == {p: p.read_bytes() for p in copies.rglob("*") if p.is_file()}


def test_a_projected_copy_without_its_record_is_still_refused(tmp_path):
    copies, out, _, _ = projected_run(tmp_path)
    (copies / RECORD_FILENAME).unlink()
    with pytest.raises(FieldRefused) as refused:
        register_field(NAMES[0], out, tmp_path / "field", settle_seconds=0)
    assert "projection_record_missing" in codes(refused.value.issues)


def edit(path, change):
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def test_a_manifest_that_disagrees_with_the_record_is_refused(tmp_path):
    _, out, _, _ = projected_run(tmp_path)
    manifest = out / "run_manifest.json"
    original = manifest.read_bytes()
    for change in (
        lambda d: d["projection"].__setitem__("method", "sum"),
        lambda d: d["projection"]["images"][0].__setitem__("z_range", [0, 4]),
        lambda d: d["projection"]["images"][0].__setitem__("source_content_sha256", "0" * 64),
        lambda d: d["projection"]["images"].pop(),
        lambda d: d.pop("projection"),  # projected copies read as plain images
    ):
        edit(manifest, change)
        # (the table is checked first: same file bytes); an image range other than the
        # projection's is refused already when the manifest is read (#445)
        with pytest.raises((RunInputsError, ManifestFormatError)):
            RunInputs.open(out)
        manifest.write_bytes(original)
    assert RunInputs.open(out).projection.method == "max"


def test_a_projection_without_its_record_is_refused(tmp_path):
    _, out, _, _ = projected_run(tmp_path)
    edit(out / "run_manifest.json", lambda d: d.__setitem__("conversion_record_sha256", None))
    with pytest.raises(RunInputsError, match="no conversion record"):
        RunInputs.open(out)


def test_a_missing_or_changed_record_is_refused(tmp_path):
    copies, out, _, _ = projected_run(tmp_path)
    record = copies / RECORD_FILENAME
    original = record.read_bytes()  # bytes: write_text would turn LF into CRLF on Windows
    edit(record, lambda d: d["projection"].__setitem__("method", "sum"))
    with pytest.raises(RunInputsError, match="RUN_FOLDER_STALE: .*.morphobricks-conversion.json"):
        RunInputs.open(out)
    record.unlink()
    with pytest.raises(RunInputsError, match="RUN_FOLDER_STALE: .*.morphobricks-conversion.json"):
        RunInputs.open(out)
    record.write_bytes(original)
    assert RunInputs.open(out).projection is not None


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["projection"].__setitem__("method", "median"),
        lambda d: d["projection"].__setitem__("extra", 1),
        lambda d: d["projection"].__setitem__("warnings", [MASKS_WARNING]),
        lambda d: d["projection"]["images"][0].__setitem__("source_content_sha256", "abc"),
    ],
)
def test_a_malformed_projection_in_the_manifest_is_a_format_error(tmp_path, change):
    _, out, _, _ = projected_run(tmp_path)
    edit(out / "run_manifest.json", change)
    with pytest.raises(ManifestFormatError):
        read_manifest(out / "run_manifest.json")


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["projection"]["images"].reverse(),
        lambda d: d["projection"]["images"].append(dict(d["projection"]["images"][-1])),
        lambda d: d["projection"]["images"].insert(0, dict(d["projection"]["images"][0])),
    ],
    ids=["reversed", "last twice", "first twice"],
)
def test_projection_images_must_be_unique_and_sorted_in_the_manifest(tmp_path, change):
    # Issue #445 remainder: the writers (v0.5.0 to v0.8.0) sort the entries by path, one per
    # image, so a duplicated or reversed list is an edit or a corruption.
    _, out, _, _ = projected_run(tmp_path)
    path = out / "run_manifest.json"
    assert len(json.loads(path.read_text(encoding="utf-8"))["projection"]["images"]) >= 2
    read_manifest(path)  # as written, it reads
    edit(path, change)
    with pytest.raises(ManifestFormatError, match="unique and sorted"):
        read_manifest(path)


def test_a_mask_only_recheck_pairs_the_projection_warning_again(tmp_path):
    # #560: remasked replaced the masks but kept the conversion review of the check before,
    # so the masks_on_projected_images warning stayed absent (or stale) after the masks changed.
    from morphobricks_preprocessing.run.preflight import preflight, remasked

    copies, out, masks, _ = projected_run(tmp_path, masks=True)
    before = preflight(copies, tmp_path / "o2", bind_headers=True)  # checked without masks
    assert MASKS_WARNING not in codes(before.issues)
    again = remasked(before, masks, None, tmp_path / "o2")
    fresh = preflight(copies, tmp_path / "o2", masks_folder=masks, bind_headers=True)
    assert again.conversion == fresh.conversion  # as a full check with the masks gives it
    assert MASKS_WARNING in codes(again.issues)
    dropped = remasked(again, None, None, tmp_path / "o2")  # the masks dropped again
    assert MASKS_WARNING not in codes(dropped.issues)
    assert dropped.conversion.projection.masks_paired == ()
    assert dropped.conversion.sha256 == before.conversion.sha256  # the same record, kept
