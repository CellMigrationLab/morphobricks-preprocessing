"""An image is listed once: files that open as the same image, or as another file's, are refused."""

import numpy as np
import pytest
import tifffile

from described_tree import main_described, run_described
from file_sets import position_images, write_micromanager, write_ome
from morphobricks_preprocessing import prefill_mapping, preflight
from morphobricks_preprocessing.check_record import read_check_record, write_check_record
from morphobricks_preprocessing.image_files import shared_image_issues
from morphobricks_preprocessing.metadata import TiffMetadata, inspect_image, inspect_images
from morphobricks_preprocessing.planes import read_plane
from morphobricks_preprocessing.testing_spy import decoder_spy

SHARED, FOREIGN = "same_image_listed_twice", "image_of_another_file"


def _found(root):
    """Return the codes and files of the two refusals, as the header check gives them."""
    names = [path.relative_to(root).as_posix() for path in root.rglob("*.tif")]
    with decoder_spy() as decoded:
        issues = inspect_images(root, names).issues
    assert not decoded.counts
    return {i.code: sorted(i.paths) for i in issues if i.code in (SHARED, FOREIGN)}


def _position(p, t, z, c):
    return f"p{p}.ome.tif"


SPLITS = {
    "channel": ({"c": 2}, lambda p, t, z, c: f"a_C{c}.ome.tif", 2),
    "time": ({"t": 4}, lambda p, t, z, c: f"a_T{t}.ome.tif", 4),
    "depth": ({"z": 3}, lambda p, t, z, c: f"a_Z{z}.ome.tif", 3),
    "size": ({"t": 3, "c": 2}, lambda p, t, z, c: f"a_{(2 * t + c) // 4}.ome.tif", 2),
}


@pytest.mark.parametrize("master", [False, True], ids=["each describes it", "the first does"])
@pytest.mark.parametrize("split", SPLITS)
def test_the_files_of_one_image_are_refused(tmp_path, split, master):
    lengths, name_of, number = SPLITS[split]
    write_ome(tmp_path / "ctrl", position_images(**lengths), name_of, master=master)
    files = sorted(f"ctrl/{path.name}" for path in (tmp_path / "ctrl").iterdir())
    assert len(files) == number
    assert _found(tmp_path) == {SHARED: files}


def test_a_micromanager_image_over_several_files_is_refused(tmp_path):
    write_micromanager(tmp_path / "ctrl", position_images(t=3, c=2), 4)
    files = ["ctrl/exp_MMStack_Pos0.ome.tif", "ctrl/exp_MMStack_Pos0_1.ome.tif"]
    assert inspect_image(tmp_path / files[1], files[1]).stored_in == tuple(files)
    assert _found(tmp_path) == {SHARED: files}


def test_the_files_may_be_in_two_condition_folders(tmp_path):
    write_ome(
        tmp_path / "ctrl",
        position_images(t=4),
        lambda p, t, z, c: ("../ctrl/a.ome.tif", "../drug/b.ome.tif")[t // 2],
    )
    assert _found(tmp_path) == {SHARED: ["ctrl/a.ome.tif", "drug/b.ome.tif"]}


def test_a_renamed_part_is_found(tmp_path):
    """The renamed file still holds the whole image, with the planes of the other one."""
    split = SPLITS["size"]
    write_ome(
        tmp_path, position_images(**split[0]), split[1], renamed={"a_0.ome.tif": "new.ome.tif"}
    )
    assert _found(tmp_path) == {SHARED: ["a_1.ome.tif", "new.ome.tif"]}


@pytest.mark.parametrize("selected", [["p0.ome.tif", "cell.ome.tif"], ["cell.ome.tif"]])
def test_a_file_that_opens_as_another_position_is_refused(tmp_path, selected):
    """Without a UUID of its own a renamed file is not recognised: it opens as position 0."""
    images = position_images(3, c=2)
    rest = {"renamed": {"p1.ome.tif": "cell.ome.tif"}, "skip": ["p2.ome.tif"]}
    write_ome(tmp_path, images, _position, uuids=False, **rest)
    plane = read_plane(tmp_path / "cell.ome.tif", prefill_mapping("CYX"), c=0).pixels
    np.testing.assert_array_equal(plane, images[0][0, 0, 0])  # not those it holds: images[1]
    (issue,) = [i for i in inspect_images(tmp_path, selected).issues if i.severity == "error"]
    assert (issue.code, issue.paths) == (FOREIGN, ("cell.ome.tif",))
    assert "cell.ome.tif opens as p0.ome.tif" in issue.message


def test_position_files_that_read_right_are_accepted(tmp_path):
    images = position_images(3, c=2)
    for folder, options in {
        "alone": {"skip": ["p0.ome.tif", "p2.ome.tif"]},
        "renamed": {"renamed": {f"p{p}.ome.tif": f"cell{p}.ome.tif" for p in range(3)}},
    }.items():
        write_ome(tmp_path / folder, images, _position, **options)
    assert _found(tmp_path) == {}
    for name, p in {"alone/p1": 1, "renamed/cell0": 0, "renamed/cell2": 2}.items():
        plane = read_plane(tmp_path / f"{name}.ome.tif", prefill_mapping("CYX"), c=1).pixels
        np.testing.assert_array_equal(plane, images[p][0, 0, 1])


def test_files_of_several_positions_keep_their_own_refusal(tmp_path):
    """They are no parts of one image, and saving them as one file would not help."""
    write_ome(tmp_path / "ome", position_images(3, c=2), _position)
    write_micromanager(tmp_path / "mm", position_images(3, c=2), 9)
    assert _found(tmp_path / "ome") == _found(tmp_path / "mm") == {}
    codes = {i.code for i in inspect_images(tmp_path, ["ome/p1.ome.tif"]).issues}
    assert codes == {"multiple_series"}
    assert inspect_image(tmp_path / "mm/exp_MMStack_Pos1.ome.tif").axes == "RCYX"


def test_check_and_run_refuse_the_set_and_accept_one_file(tmp_path, capsys):
    images, root = position_images(t=3, c=2), tmp_path / "exp"
    write_micromanager(root / "ctrl", images, 4)
    output = tmp_path / "out"
    assert main_described(["check", str(root), "--output", str(output)]) != 0
    text = " ".join(capsys.readouterr().out.split())
    assert "2 files are parts of 1 image stored over several files" in text
    assert "File > Save As > OME-TIFF" in text
    result = run_described(root, prefill_mapping("TCYX"), output_folder=output)
    assert [i.code for i in result.issues if i.severity == "error"] == [SHARED]
    assert not list(output.rglob("plane_histograms.parquet"))
    for path in (root / "ctrl").iterdir():
        path.unlink()
    tifffile.imwrite(root / "ctrl/a.ome.tif", images[0][:, 0], metadata={"axes": "TCYX"})
    result = run_described(root, prefill_mapping("TCYX"), output_folder=output)
    assert not [i for i in result.issues if i.severity == "error"]


def test_a_recorded_header_of_such_a_file_is_read_again(tmp_path):
    """It depends on the other files, which can change while this file does not."""
    root, output = tmp_path / "exp", tmp_path / "out"
    split = SPLITS["size"]
    write_ome(root / "ctrl", position_images(**split[0]), split[1])
    tifffile.imwrite(root / "ctrl/single.tif", position_images()[0][0, 0, 0])
    output.mkdir()
    pre = preflight(root, output, bind_headers=True)
    write_check_record(output, root, pre.header_fingerprints, pre.metadata.files)
    recorded = read_check_record(output).headers
    assert recorded["ctrl/a_0.ome.tif"][1].stored_in == ("ctrl/a_0.ome.tif", "ctrl/a_1.ome.tif")
    again = preflight(root, output, recorded=recorded)
    assert again.headers_reused == ("ctrl/single.tif",)
    assert again.metadata.files == pre.metadata.files


def _again(root, output):
    """Check a folder, keep its record, and return a function that checks it with that record."""
    output.mkdir()
    pre = preflight(root, output, bind_headers=True)
    write_check_record(output, root, pre.header_fingerprints, pre.metadata.files)
    recorded = read_check_record(output).headers
    return pre, lambda: preflight(root, output, recorded=recorded)


def test_a_recorded_header_is_read_again_when_the_file_it_names_is_added(tmp_path):
    """Alone, the renamed file opens as its own position; next to position 0, as position 0."""
    root = tmp_path / "exp"
    rest = {"renamed": {"p1.ome.tif": "cell.ome.tif"}, "skip": ["p2.ome.tif"]}
    write_ome(root / "ctrl", position_images(3, c=2), _position, uuids=False, **rest)
    (root / "ctrl/p0.ome.tif").rename(tmp_path / "p0.ome.tif")
    tifffile.imwrite(
        root / "ctrl/own.ome.tif", position_images(c=2)[0][0, 0], metadata={"axes": "CYX"}
    )
    pre, again = _again(root, tmp_path / "out")
    assert all(not f.stored_in for f in pre.metadata.files)
    (tmp_path / "p0.ome.tif").rename(root / "ctrl/p0.ome.tif")
    after = again()
    assert after.headers_reused == ("ctrl/own.ome.tif",)
    assert [i.paths for i in after.metadata.issues if i.code == FOREIGN] == [("ctrl/cell.ome.tif",)]


def test_a_recorded_micromanager_header_is_read_again_when_its_second_file_is_added(tmp_path):
    root = tmp_path / "exp"
    write_micromanager(root / "ctrl", position_images(t=4), 2)
    second = root / "ctrl/exp_MMStack_Pos0_1.ome.tif"
    second.rename(tmp_path / second.name)
    pre, again = _again(root, tmp_path / "out")
    assert pre.metadata.files[0].stored_in == ()
    (tmp_path / second.name).rename(second)
    after = again()
    assert after.headers_reused == ()
    assert SHARED in [i.code for i in after.metadata.issues]


def test_a_recorded_header_that_did_not_open_is_read_again(tmp_path):
    root = tmp_path / "exp"
    (root / "ctrl").mkdir(parents=True)
    (root / "ctrl/a.tif").write_bytes(b"not a TIFF file")
    _, again = _again(root, tmp_path / "out")
    assert again().headers_reused == ()


def test_a_header_that_names_only_its_own_file_is_reused(tmp_path):
    """As Bio-Formats writes it for one image in one file."""
    write_ome(tmp_path, position_images(c=2), lambda p, t, z, c: "a.ome.tif")
    assert not inspect_image(tmp_path / "a.ome.tif").read_with_others
    (tmp_path / "a.ome.tif").rename(tmp_path / "b.ome.tif")
    assert inspect_image(tmp_path / "b.ome.tif").read_with_others


def _header(path, *stored_in):
    return TiffMetadata(path, True, (8, 8), np.dtype("u2"), "YX", 1, 1, stored_in=stored_in)


def test_headers_are_grouped_by_the_files_they_share():
    """a and b share c, which nobody listed; D is written in another case; e stands alone."""
    files = [_header("a", "a", "c"), _header("e"), _header("b", "b", "c"), _header("é/D")]
    files.append(_header("é/f", "é/f", "é/d"))
    (issue,) = shared_image_issues(files)
    assert issue.paths == ("a", "b", "é/D", "é/f")
    assert "4 files are parts of 2 images" in issue.message


def test_a_header_can_join_two_groups():
    files = [
        _header("a", "a", "x"),
        _header("e"),
        _header("b", "b", "y"),
        _header("c", "x", "y", "c"),
    ]
    (issue,) = shared_image_issues(files)
    assert issue.paths == ("a", "b", "c") and "parts of 1 image " in issue.message


def test_the_message_names_the_first_images_and_the_issue_every_file():
    files = [_header(f"{n}{x}", f"{n}a", f"{n}b") for n in range(7) for x in "ab"]
    (issue,) = shared_image_issues(files)
    assert "4a + 4b; and 2 more." in issue.message and len(issue.paths) == 14
