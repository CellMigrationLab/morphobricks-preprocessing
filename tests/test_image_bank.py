"""The image bank: a run read through it gives the pixels and outlines of the originals."""

import json
import shutil
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import ImageBank, RunInputs, prefill_mapping
from morphobricks_preprocessing import image_bank as writer
from morphobricks_preprocessing.description import Channel, Member, Unit
from morphobricks_preprocessing.image_bank_read import ImageBankError
from morphobricks_preprocessing.image_bank_record import BANK_FOLDER, BANK_RECORD, expected_bytes
from morphobricks_preprocessing.masks.binary import label_binary
from morphobricks_preprocessing.object_places import object_places
from morphobricks_preprocessing.run import RunMode, run_experiment
from morphobricks_preprocessing.testing import clean_description
from morphobricks_preprocessing.testing_described import description_of, publish_and_run
from zarr_tree import write_labels, write_ngff, zarr_major

pytest.importorskip("zarr")
needs_zarr3 = pytest.mark.skipif(zarr_major() < 3, reason="the bank is OME-NGFF 0.5")
IMAGES = [f"{c}/rep1/{n}.ome.tif" for c in ("ctrl", "drug") for n in ("a", "b")]
BANK = RunMode(image_bank=True)


def write(path, data, axes, **sizes):
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"axes": axes, **sizes}
    tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata=meta)


def described_as_rgb():
    """Return a description of colour images."""
    described, colours = clean_description(3), ("R", "G", "B")
    unit = {"single": Unit("single", colours, image_type="rgb")}
    members = {c: Member("rep1", 2, unit) for c in ("ctrl", "drug")}
    return replace(
        described,
        channels={colour: Channel() for colour in colours},
        repeats={"rep1": replace(described.repeats["rep1"], members=members)},
        used_ids={**described.used_ids, "channels": colours},
    )


def outlines(kind, shape, dtype):
    """Return a mask plane by plane: objects of several sizes, one of them touching the border."""
    found = np.zeros(shape, dtype)
    for n, plane in enumerate(found.reshape(-1, *shape[-2:])):
        plane[0:9, 3:20] = 1
        plane[30 + n : 47, 21:60] = 1 if kind == "binary" else 7
        plane[60:61, 70:71] = 1 if kind == "binary" else 300 if dtype == np.uint16 else 9
    return found


def experiment(tmp_path, axes, shape, dtype, masks, **sizes):
    """Write, describe and run four images; ``masks`` is ``{type: (representation, dtype)}``."""
    rng = np.random.default_rng(0)
    plane_axes = [(a, n) for a, n in zip(axes, shape, strict=True) if a != "C"]
    for image in IMAGES:
        top = 250 if dtype == np.uint8 else 60_000
        write(tmp_path / "exp" / image, rng.integers(0, top, shape).astype(dtype), axes, **sizes)
        for name, (kind, stored) in masks.items():
            data = outlines(kind, tuple(n for _, n in plane_axes), stored)
            path = tmp_path / "masks" / name / image.replace(".ome.tif", ".tif")
            path.parent.mkdir(parents=True, exist_ok=True)
            named = "".join(a for a, _ in plane_axes)
            tifffile.imwrite(path, data, photometric="minisblack", metadata={"axes": named})
    kinds = {name: kind for name, (kind, _) in masks.items()}
    channels = shape[axes.index("C")] if "C" in axes else 1
    described = clean_description(channels, tuple(masks), representations=kinds)
    folder = tmp_path / "masks" if masks else None
    return publish_and_run(tmp_path, tmp_path / "exp", folder, prefill_mapping(axes), described)


CASES = {
    "8-bit, one channel, no outline": ("YX", (90, 131), np.uint8, {}, {}),
    "16-bit, channels, unequal pixels": (
        "CYX", (3, 300, 531), np.uint16,
        {"cells": ("instances", np.uint16), "tissue": ("binary", np.uint8)},
        {"PhysicalSizeX": 0.2, "PhysicalSizeY": 0.5},
    ),
    "float, grouped objects": (
        "CYX", (2, 80, 90), np.float32, {"spots": ("parent_labels", np.uint8)}, {},
    ),
    "film": ("TCYX", (3, 2, 80, 90), np.uint16, {"cells": ("instances", np.uint16)}, {}),
}  # fmt: skip


@needs_zarr3
@pytest.mark.parametrize("case", list(CASES))
def test_the_bank_gives_exactly_what_the_originals_give(tmp_path, case):
    axes, shape, dtype, masks, sizes = CASES[case]
    made = experiment(tmp_path, axes, shape, dtype, masks, **sizes)
    before = {p: p.read_bytes() for p in (tmp_path / "exp").rglob("*.tif")}
    result = run_experiment(output_folder=made.output, mode=BANK)
    assert result.written and result.image_bank == made.output / BANK_FOLDER, result.issues
    assert before == {p: p.read_bytes() for p in (tmp_path / "exp").rglob("*.tif")}
    inputs, bank = RunInputs.open(made.output), ImageBank.open(made.output)
    shutil.move(tmp_path / "exp", tmp_path / "away")  # the bank needs no original
    views = {}
    for fov in inputs.fovs():
        whole = bank.read(fov.key, t=fov.t_count - 1)
        views[fov.relative_path] = whole
        cut = bank.read(
            fov.relative_path, [fov.channel_ids[-1]], window=(5, 62, 2, 77), t=fov.t_count - 1
        )
        assert np.array_equal(cut.pixels[0], whole.pixels[-1, 5:62, 2:77])
        for name in masks:
            assert np.array_equal(cut.outlines[name], whole.outlines[name][5:62, 2:77])
    shutil.move(tmp_path / "away", tmp_path / "exp")
    for fov in inputs.fovs():
        whole, t = views[fov.relative_path], fov.t_count - 1
        plane = inputs.read_plane(fov, z=0, t=t)
        assert whole.pixels.dtype == plane.dtype and np.array_equal(whole.pixels, plane)
        assert set(whole.outlines) == set(masks)
        for name, (kind, _) in masks.items():
            stored = inputs.read_mask(fov, name, 0, t)
            if kind == "binary":
                stored = label_binary(stored)
            assert np.array_equal(whole.outlines[name], stored)


@needs_zarr3
def test_an_object_of_a_table_leads_to_its_place(tmp_path):
    masks = {"cells": ("instances", np.uint16), "tissue": ("binary", bool)}
    made = experiment(tmp_path, "CYX", (2, 90, 120), np.uint16, masks)
    (tmp_path / "masks" / "cells" / "drug" / "rep1" / "b.tif").unlink()
    result = run_experiment(output_folder=made.output, mode=BANK)
    bank = ImageBank.open(made.output)
    assert result.image_bank is not None and bank.read(IMAGES[3]).outlines.keys() == {"tissue"}
    rows = bank.objects.to_pylist()
    assert len(rows) == 3 * 3 + 4 * 3
    row = next(r for r in rows if r["mask_type"] == "cells" and r["label"] == 7)
    key = [row[k] for k in ("condition", "biological_repeat", "technical_repeat", "position_id")]
    view = bank.read(key, ["ch2"], object=("cells", 7), margin=4)
    assert view.bounds == (26, 51, 17, 64) and view.pixels.shape == (1, 25, 47)
    assert (row["center_y"], row["center_x"]) == (38.0, 40.0)
    assert np.array_equal(np.unique(view.outlines["cells"]), [0, 7])
    border = bank.read(key, object=("tissue", 1), margin=5)  # cut at the border, never padded
    assert border.bounds == (0, 14, 0, 25)
    with pytest.raises(ImageBankError, match="no object 99 of cells"):
        bank.read(key, object=("cells", 99))
    with pytest.raises(ImageBankError, match="no channel DNA"):
        bank.read(key, ["DNA"])


@needs_zarr3
def test_the_images_are_ordinary_ome_zarr_in_few_files(tmp_path):
    import zarr

    made = experiment(tmp_path, *CASES["16-bit, channels, unequal pixels"][:4], PhysicalSizeX=0.2)
    run_experiment(output_folder=made.output, mode=BANK)
    store = made.output / BANK_FOLDER / "ctrl" / "rep1" / "a.ome.zarr"
    group = zarr.open_group(store, mode="r")
    ome = group.attrs["ome"]
    assert ome["version"] == "0.5" and [a["name"] for a in ome["multiscales"][0]["axes"]] == [
        *"cyx"
    ]
    assert group["0"].metadata.dimension_names == ("c", "y", "x")
    assert group["0"].shards == (3, 300, 532) and group["0"].chunks == (1, 300, 266)
    assert group["labels"].attrs["ome"]["labels"] == ["cells", "tissue"]
    assert np.array_equal(group["0"][:], tifffile.imread(tmp_path / "exp" / IMAGES[0]))
    assert sum(p.is_file() for p in store.rglob("*")) == 3 + 1 + 2 * 3


@needs_zarr3
def test_an_interrupted_bank_is_not_taken_for_a_whole_one_and_goes_on(tmp_path, monkeypatch):
    made = experiment(tmp_path, *CASES["16-bit, channels, unequal pixels"][:4])
    real, seen = writer._write_image, []

    def stops(inputs, item, *rest):
        if len(seen) == 2:
            raise OSError("no space left on the disk.")
        seen.append(item["image"])
        real(inputs, item, *rest)

    monkeypatch.setattr(writer, "_write_image", stops)
    result = run_experiment(output_folder=made.output, mode=BANK)
    assert result.written and result.image_bank is None
    (issue,) = [i for i in result.issues if i.code == "image_bank_not_written"]
    assert "no space left" in issue.message and not issue.is_error
    with pytest.raises(ImageBankError, match="no complete image bank"):
        ImageBank.open(made.output)

    def counts(inputs, item, *rest):
        seen.append(item["image"])
        real(inputs, item, *rest)

    monkeypatch.setattr(writer, "_write_image", counts)
    run_experiment(output_folder=made.output, mode=BANK)
    assert len(seen) == len(set(seen)) == 4  # the two whole images were kept
    run_experiment(output_folder=made.output, mode=BANK)
    assert len(seen) == 4
    ImageBank.open(made.output)


@needs_zarr3
def test_a_bank_of_other_images_or_with_a_lost_file_is_refused(tmp_path):
    made = experiment(tmp_path, *CASES["16-bit, channels, unequal pixels"][:4])
    run_experiment(output_folder=made.output, mode=BANK)
    bank = ImageBank.open(made.output)
    shard = bank.folder / "ctrl" / "rep1" / "a.ome.zarr" / "labels" / "cells" / "0" / "c"
    shutil.rmtree(shard)
    with pytest.raises(ImageBankError, match="is missing"):
        bank.read(IMAGES[0])
    write(tmp_path / "exp" / IMAGES[1], np.ones((3, 300, 531), np.uint16), "CYX")
    assert run_experiment(output_folder=made.output).written  # without the option
    with pytest.raises(ImageBankError, match="other images or masks"):
        ImageBank.open(made.output)


def test_the_bank_is_off_by_default_and_refused_before_reading(tmp_path, monkeypatch, caplog):
    caplog.set_level("INFO")
    made = experiment(tmp_path, "YX", (40, 50), np.uint8, {})
    assert not (made.output / BANK_FOLDER).exists() and not (made.output / BANK_RECORD).exists()
    monkeypatch.setattr(writer, "free_space", lambda path: 10)
    monkeypatch.setattr(writer, "_zarr_major", lambda: 3)
    result = run_experiment(output_folder=made.output, mode=BANK)
    assert not result.written and not (made.output / BANK_FOLDER).exists()
    assert [i.code for i in result.issues] == ["image_bank_no_room"]
    assert "a second copy of your images" in caplog.text
    monkeypatch.setattr(writer, "_zarr_major", lambda: 2)
    result = run_experiment(output_folder=made.output, mode=BANK)
    assert [i.code for i in result.issues] == ["image_bank_needs_zarr"]


def test_the_space_said_is_about_the_size_of_the_images():
    images = [((5, 1000, 1000), np.dtype(np.uint16), 6_000_000, False)]
    assert expected_bytes(images, []) == 6_600_001 or expected_bytes(images, []) == 6_600_000
    colour = [((1000, 1000, 3), np.dtype(np.uint8), 200_000, True)]  # a JPEG slide grows
    assert expected_bytes(colour, []) == 3_000_000


def test_the_places_of_objects():
    labels = np.zeros((6, 8), np.int32)
    labels[1:3, 2:7] = 5
    labels[5, 0] = labels[5, 2] = 9
    found = object_places(labels)
    assert found.label.tolist() == [5, 9]
    assert found.center_y.tolist() == [1.5, 5.0] and found.center_x.tolist() == [4.0, 1.0]
    assert [*zip(*(c.tolist() for c in found[3:]), strict=True)] == [(1, 3, 2, 7), (5, 6, 0, 3)]
    assert object_places(np.zeros((3, 3), np.uint8)).label.size == 0


def test_the_command_line_says_the_space_first(tmp_path, capsys, monkeypatch):
    from morphobricks_preprocessing import cli_run
    from morphobricks_preprocessing.cli import main

    made = experiment(tmp_path, "YX", (40, 50), np.uint8, {})
    monkeypatch.setattr(cli_run, "planned_bank", lambda *given: (3 * 2**30, 9 * 2**30))
    if zarr_major() >= 3:
        assert main(["run", "--output", str(made.output), "--image-bank"]) == 0
        text = capsys.readouterr().out
        assert "about 3.0 GiB in the folder image_bank" in text and "(9.0 GiB are free)" in text
        assert text.index("about 3.0 GiB") < text.index("Writing the image bank (1 of 4)")
        assert json.loads((made.output / BANK_RECORD).read_text())["folder"] == BANK_FOLDER


@needs_zarr3
@pytest.mark.parametrize("stored", ["colour", "Z-stack", "OME-Zarr with its labels"])
def test_colour_stacks_and_ome_zarr_go_through_the_same_way(tmp_path, stored):
    rng, axes = np.random.default_rng(1), {"colour": "YXS", "Z-stack": "ZCYX"}.get(stored, "CYX")
    described = clean_description(3 if stored == "colour" else 2)
    if stored == "colour":
        described = described_as_rgb()
    elif stored != "Z-stack":
        described = clean_description(2, ("cells",))
    for image in IMAGES:
        path = tmp_path / "exp" / image
        if stored == "colour":
            path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imwrite(path, rng.integers(0, 250, (70, 90, 3), np.uint8), photometric="rgb")
        elif stored == "Z-stack":
            write(path, rng.integers(0, 9000, (4, 2, 70, 90), np.uint16), axes)
        else:
            path = path.with_name(path.name.replace(".ome.tif", ".ome.zarr"))
            write_ngff(path, rng.integers(0, 9000, (2, 70, 90), np.uint16), axes="cyx")
            write_labels(path, {"cells": outlines("instances", (70, 90), np.uint16)}, axes="yx")
    output = tmp_path / "output"
    output.mkdir()
    (output / "morphobricks.toml").write_bytes(description_of(described)[1])
    mode = RunMode(image_bank=True, keep_z_stacks=True if stored == "Z-stack" else None)
    result = run_experiment(
        tmp_path / "exp", prefill_mapping(axes), output_folder=output, mode=mode
    )
    assert result.image_bank is not None, result.issues
    inputs, bank = RunInputs.open(output), ImageBank.open(output)
    for fov in inputs.fovs():
        view = bank.read(fov.key, z=fov.z_count - 1)
        assert np.array_equal(view.pixels, inputs.read_plane(fov, z=fov.z_count - 1, t=0))
        assert view.outlines.keys() == ({"cells"} if "OME" in stored else set())


@needs_zarr3
def test_the_notebook_says_the_space_and_writes_the_bank_when_ticked(tmp_path):
    pytest.importorskip("ipywidgets")
    from test_notebook_ui import confirmed

    rng = np.random.default_rng(0)
    for name in ("a", "b"):
        for condition in ("ctrl", "drug"):
            path = tmp_path / "exp" / condition / "rep1" / f"{name}.ome.tif"
            write(path, rng.integers(0, 200, (2, 16, 16), np.uint8), "CYX")
    nb = confirmed(tmp_path / "exp", output_folder=str(tmp_path / "out"))
    assert not nb.image_bank.value and "image bank" not in nb.plan.value
    nb.image_bank.value = True
    assert "a second copy of your images" in nb.plan.value and "are free" in nb.plan.value
    nb.run_button.click()
    assert (tmp_path / "out" / BANK_RECORD).exists()
