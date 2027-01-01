"""``convert --store`` says that OME-Zarr copies need the zarr extra, with zarr 3."""

import pytest

from morphobricks_preprocessing.cli import build_parser


def test_the_store_help_says_that_the_copies_need_zarr_3(capsys):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["convert", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "This needs the zarr extra with zarr 3" in text
