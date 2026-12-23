"""The channel list and the header's names: the same names in another order are never silent."""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing.channel_order import CHANNEL_ORDER_DIFFERS, order_in_header
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.shell_words import quote_word
from volume_tree import write_ome
from zarr_tree import write_ngff

STATED = ["--image-type", "channels", "--accept-ids", "--comparable"]
PUBLISH = [*STATED, "--confirmed-on", "2026-12-01", "--publish"]


def experiment(tmp_path, names, kind="tiff"):
    pixels = np.arange(3 * 32 * 32, dtype=np.uint16).reshape(3, 32, 32)[: len(names or "ab")]
    for repeat in ("r1", "r2"):
        folder = tmp_path / "exp/c" / repeat
        if kind == "zarr":
            write_ngff(folder / "a.ome.zarr", pixels, "cyx", channel_names=names)
        else:
            extra = {"Channel": {"Name": names}} if names else {}
            write_ome(folder / "a.ome.tif", pixels, "CYX", **extra)
    return [str(tmp_path / "exp"), "--output", str(tmp_path / "out")]


@pytest.mark.parametrize("kind", ["tiff", "zarr"])
def test_the_same_names_in_another_order_are_said_on_every_route(tmp_path, capsys, kind):
    where = experiment(tmp_path, ["DNA", "ACTIN"], kind)
    given = [*where, "--channels", "ACTIN,DNA", "--image-type", "channels"]
    asked = ["--accept-ids", "--comparable", "--confirmed-on", "2026-12-01"]
    for command in (
        ["describe", *given, *asked],
        ["describe", *given, *asked, "--publish"],
        ["check", *where],
        ["run", *where, "--axes", "CYX"],
    ):
        assert main(command) == 0  # a warning: the user may know better than the header
        out = capsys.readouterr().out
        said = " ".join(out.split())
        assert "The channels may be swapped" in said, command
        assert "ACTIN, DNA" in said and f"--channels {quote_word('DNA,ACTIN')}" in said
        assert "channel list agrees" not in said


def test_the_headers_order_is_not_questioned(tmp_path, capsys):
    where = experiment(tmp_path, ["DNA", "ACTIN"])
    assert main(["describe", *where, "--channels", "DNA,ACTIN", *PUBLISH]) == 0
    assert "The channel list agrees with the image headers." in capsys.readouterr().out
    assert main(["check", *where]) == 0
    assert "swapped" not in capsys.readouterr().out


def test_other_names_are_allowed_and_shown(tmp_path, capsys):
    where = experiment(tmp_path, ["Ch1", "Ch2"])
    assert main(["describe", *where, "--channels", "DNA,ACTIN", *PUBLISH]) == 0
    out = capsys.readouterr().out
    assert "which name them Ch1, Ch2" in out and "swapped" not in out
    assert "channel list agrees" not in out


def test_headers_without_names_agree_with_nothing(tmp_path, capsys):
    where = experiment(tmp_path, None)
    assert main(["describe", *where, "--channels", "DNA,ACTIN", *PUBLISH]) == 0
    out = capsys.readouterr().out
    assert "The image headers name no channel" in out and "channel list agrees" not in out


@pytest.mark.parametrize(
    ("channels", "names", "order"),
    [
        (("A", "B"), ("B", "A"), ["B", "A"]),
        (("Alexa_488", "DAPI"), ("dapi", "Alexa 488"), ["DAPI", "Alexa_488"]),
        (("A", "B", "C"), ("B", None, "x"), ["B", "?", "?"]),
        (("A", "B"), ("A", "x"), None),
        (("A", "B"), (), None),
        (("CD4+", "CD4-"), ("CD4+", "CD4-"), None),
        (("CD4+", "CD4-"), ("CD4-", "CD4+"), ["CD4-", "CD4+"]),
        (("CD4", "DNA"), ("CD4-", "DNA"), None),
        (("DNA", "ACTIN"), ("DNA", "DNA"), ["DNA", "DNA"]),
        (("Alexa-488", "DNA"), ("DNA", "Alexa 488"), ["DNA", "Alexa-488"]),
    ],
)
def test_the_order_of_the_header(channels, names, order):
    assert order_in_header(channels, names) == order


def test_the_notebook_says_it_before_the_save(tmp_path):
    pytest.importorskip("ipywidgets")
    from morphobricks_preprocessing import preflight
    from morphobricks_preprocessing.dataset_describe import FastStatements, describe_dataset
    from morphobricks_preprocessing.dataset_scan import scan_dataset
    from morphobricks_preprocessing.description_service import review_candidate
    from morphobricks_preprocessing.notebook_check_view import checks_html

    experiment(tmp_path, ["DNA", "ACTIN"])
    stated = FastStatements(
        channels=["ACTIN", "DNA"],
        image_type="channels",
        comparable=True,
        confirmed_on="2026-12-01",
        accept_ids=True,
    )
    made = describe_dataset(scan_dataset(tmp_path / "exp", tmp_path / "out"), stated)
    assert [i.code for i in made.warnings] == [CHANNEL_ORDER_DIFFERS] and made.ready
    check = review_candidate(made.description, preflight(tmp_path / "exp"), None).check
    assert [i.code for i in check.warnings][0] == CHANNEL_ORDER_DIFFERS and check.can_save
    assert not check.run_refusals and "may be swapped" in checks_html(check)


def test_the_same_description_again_succeeds_and_changes_nothing(tmp_path, capsys):
    """An agent or a script may repeat its command; a real change is still refused."""
    where = experiment(tmp_path, ["DNA", "ACTIN"])
    given = ["describe", *where, "--channels", "DNA,ACTIN", *PUBLISH]
    assert main(given) == 0
    first = capsys.readouterr().out
    path = tmp_path / "out/morphobricks.toml"
    before = path.read_bytes()
    assert main(given) == 0
    again = capsys.readouterr().out
    assert "Nothing changed" in again and "would change" not in again
    commands = [line for line in first.splitlines() if line.startswith("  morphobricks-")]
    assert commands and all(line in again for line in commands)
    day = [*given[:-2], "2026-12-02", "--publish"]
    for changed in (
        ["describe", *where, "--channels", "DNA,TUB", *PUBLISH],
        day,
        [*given, "--id", "c=ctrl"],
        [*given, "--exclude", "c/r1/a.ome.tif"],
    ):
        assert main(changed) == 1, changed
        assert "would change" in capsys.readouterr().out
    assert path.read_bytes() == before


def test_the_same_description_again_after_masks_were_declared(tmp_path, capsys):
    where = experiment(tmp_path, ["DNA", "ACTIN"])
    given = ["describe", *where, "--channels", "DNA,ACTIN", *PUBLISH]
    assert main(given) == 0
    for repeat in ("r1", "r2"):
        write_ome(tmp_path / f"masks/Cells/c/{repeat}/a.ome.tif", np.ones((32, 32), np.uint8), "YX")
    declare = ["declare-masks", "--output", where[2], "--masks", str(tmp_path / "masks")]
    assert main([*declare, "--type", "Cells=instances"]) == 0, capsys.readouterr().out
    before = (tmp_path / "out/morphobricks.toml").read_bytes()
    assert main(given) == 0 and (tmp_path / "out/morphobricks.toml").read_bytes() == before


def test_only_printed_warnings_are_named(tmp_path):
    from morphobricks_preprocessing.cli_run import completed_text

    assert "warnings above" in completed_text(tmp_path, warned=True)
    assert "warnings above" not in completed_text(tmp_path, warned=False)


def test_a_header_that_repeats_a_name_gives_no_order_to_use(tmp_path, capsys):
    where = experiment(tmp_path, ["DNA", "DNA"])
    assert main(["describe", *where, "--channels", "DNA,ACTIN", *PUBLISH]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert "the headers of 2 images name the same channel more than once: DNA, DNA" in said
    assert "because it repeats a name" in said
    assert "use its order" not in said and "(--channels" not in said


@pytest.mark.parametrize("name", ["CD4-", "CD4+", "CD4\u2212"])
def test_the_sign_of_a_marker_is_part_of_its_name(tmp_path, capsys, name):
    where = experiment(tmp_path, [name, "DNA"])
    assert main(["describe", *where, "--channels", "CD4,DNA", *PUBLISH]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert "channel list agrees" not in said and f"which name them {name}, DNA" in said


def test_a_comma_list_is_quoted_on_windows(tmp_path, monkeypatch):
    """PowerShell reads ``DNA,ACTIN`` as two words."""
    from morphobricks_preprocessing import channel_order, shell_words

    monkeypatch.setattr(shell_words.os, "name", "nt")
    issue = channel_order._issue((("ACTIN", "DNA"), ("DNA", "ACTIN")), ["a.tif"])
    assert '--channels "DNA,ACTIN"' in issue.action
    assert "the header of 1 image names the same channels in another order" in issue.message
