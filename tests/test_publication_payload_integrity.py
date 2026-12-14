"""Recovery of a committed publication checks its files before it moves or deletes any (pa I1, I2).

Review pa of #661:

- I1: a committed publication whose record was lost has no staged manifest and no record,
  as a discard stopped halfway has; it was deleted with the only copy of the table the
  manifest in place names.
- I2: a readable record matching the manifest in place was finished without checking the
  staged files against it: a changed staged table was moved over the output, and a missing
  one was taken as moved when the table in place was another.
"""

import json

import pytest
from morphobricks_normalization.table_format import OUTPUT_FILENAME

import morphobricks_preprocessing.run.generation as generation_module
import morphobricks_preprocessing.run.outputs as outputs_module
from described_tree import run_described
from morphobricks_preprocessing import MANIFEST_FILENAME, read_manifest
from morphobricks_preprocessing.image_qc_record import IMAGE_QC_FILENAME
from morphobricks_preprocessing.manifest import file_sha256
from morphobricks_preprocessing.run.generation import (
    PUBLICATION_RECORD,
    PUBLISH_FOLDER,
    PublicationIncompleteError,
    finish_publication,
)
from test_publication import TYX, first_generation
from test_publication_record_damage import committed_unfinished, files


def _table_sha(out):
    return read_manifest(out / MANIFEST_FILENAME).histogram_table_sha256


# I1: no record, no staged manifest ------------------------------------------------------------


def test_a_lost_record_after_the_commit_keeps_the_only_copy_of_the_table(tmp_path, monkeypatch):
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    (staged / PUBLICATION_RECORD).unlink()
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match="is missing") as caught:
        finish_publication(out)
    assert str(staged) in str(caught.value)
    assert files(out) == before, "nothing moved, removed or discarded"
    assert file_sha256(staged / OUTPUT_FILENAME) == _table_sha(out)


def test_a_lost_record_with_an_unreadable_manifest_keeps_everything(tmp_path, monkeypatch):
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    (staged / PUBLICATION_RECORD).unlink()
    (out / MANIFEST_FILENAME).write_text("{trunc", encoding="utf-8")
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match="is missing"):
        finish_publication(out)
    assert files(out) == before


def test_a_lost_record_whose_table_is_also_in_place_is_discarded(tmp_path, monkeypatch):
    # The table was moved before the record was lost: the staged files are no only copy.
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    (staged / PUBLICATION_RECORD).unlink()
    (staged / OUTPUT_FILENAME).replace(out / OUTPUT_FILENAME)
    for name in (p.name for p in staged.iterdir()):
        (staged / name).unlink()
    (staged / OUTPUT_FILENAME).write_bytes((out / OUTPUT_FILENAME).read_bytes())
    assert finish_publication(out) == "discarded"
    assert not staged.exists() and file_sha256(out / OUTPUT_FILENAME) == _table_sha(out)


@pytest.mark.parametrize("change", ["qc_edited", "table_removed", "manifest_corrupt"])
def test_a_run_interrupted_before_its_manifest_is_still_discarded(tmp_path, monkeypatch, change):
    # Review of #677, F1: a Ctrl-C while a run stages its files, before its manifest, leaves
    # no record and no staged manifest either; it was never committed (no report page is
    # staged yet), so it is discarded and the next run works, whatever the output holds.
    root, out = first_generation(tmp_path)
    if change == "qc_edited":  # the staged QC table is then the manifest's, the one in place not
        (out / IMAGE_QC_FILENAME).write_text("edited\n", encoding="utf-8")
    elif change == "table_removed":
        (out / OUTPUT_FILENAME).unlink()
    else:  # a run to repair it: the manifest in place cannot be read
        (out / MANIFEST_FILENAME).write_text("{trunc", encoding="utf-8")
    mode = {"mode": "full"} if change == "manifest_corrupt" else {}

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(outputs_module, "write_manifest", interrupted)
        # Killed before its own clean-up: the folder is left for the next run to judge.
        patch.setattr(generation_module, "finish_publication", lambda output: None)
        with pytest.raises(KeyboardInterrupt):
            run_described(root, TYX, output_folder=out, **mode)
    staged = out / PUBLISH_FOLDER
    left = {p.name for p in staged.iterdir()}
    assert left and MANIFEST_FILENAME not in left and PUBLICATION_RECORD not in left
    assert finish_publication(out) == "discarded"
    assert not staged.exists()
    assert run_described(root, TYX, output_folder=out, **mode).written


# I2: a readable matching record, staged files that do not match it ---------------------------


def test_a_changed_staged_table_is_never_moved_over_the_output(tmp_path, monkeypatch):
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    (staged / OUTPUT_FILENAME).write_bytes(b"damaged")
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match=OUTPUT_FILENAME) as caught:
        finish_publication(out)
    assert "Nothing was moved or removed" in str(caught.value)
    assert files(out) == before


def test_a_missing_staged_table_needs_its_copy_in_place(tmp_path, monkeypatch):
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    (staged / OUTPUT_FILENAME).unlink()  # the table in place is generation A's, not B's
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match=OUTPUT_FILENAME):
        finish_publication(out)
    assert files(out) == before


def test_a_staged_file_the_record_does_not_name_is_refused(tmp_path, monkeypatch):
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    record = staged / PUBLICATION_RECORD
    data = json.loads(record.read_text(encoding="utf-8"))
    del data["files"][IMAGE_QC_FILENAME]
    record.write_text(json.dumps(data), encoding="utf-8")
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match=IMAGE_QC_FILENAME):
        finish_publication(out)
    assert files(out) == before


def test_a_partly_finished_move_is_finished(tmp_path, monkeypatch):
    # The table already in place with the recorded SHA-256: the rest is moved as before.
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    (staged / OUTPUT_FILENAME).replace(out / OUTPUT_FILENAME)
    assert finish_publication(out) == "finished"
    assert not staged.exists() and file_sha256(out / OUTPUT_FILENAME) == _table_sha(out)
