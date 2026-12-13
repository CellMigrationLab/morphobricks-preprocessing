"""#667: ``convert --store`` says writing OME-Zarr needs no extra (only reading does)."""

from morphobricks_preprocessing.cli import build_parser


def test_the_store_help_says_only_reading_needs_the_zarr_extra(capsys):
    parser = build_parser()
    try:
        parser.parse_args(["convert", "--help"])
    except SystemExit:
        pass
    text = " ".join(capsys.readouterr().out.split())
    assert "Writing and reading OME-Zarr needs the zarr extra" not in text
    assert "Writing the copies needs no extra package" in text
    assert "needs the zarr extra" in text
