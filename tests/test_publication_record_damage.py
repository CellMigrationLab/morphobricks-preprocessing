"""A damaged publication record never discards a committed generation (issue #399).

Once the manifest has left ``.publish`` the generation is committed, and ``.publish`` may hold
its only copy of the table. A record that is there but cannot be read used to make the
publication look uncommitted, and the folder was deleted with that table.
"""

import json
import os
from pathlib import Path

import pytest
from morphobricks_normalization.table_format import OUTPUT_FILENAME

from described_tree import run_described
from morphobricks_preprocessing import MANIFEST_FILENAME, read_manifest
from morphobricks_preprocessing.manifest import file_sha256
from morphobricks_preprocessing.run.generation import (
    PUBLICATION_RECORD,
    PUBLISH_FOLDER,
    PublicationIncompleteError,
    finish_publication,
)
from morphobricks_preprocessing.run.lock import output_lock
from test_publication import NEXT, first_generation


def files(folder):
    """Every file under ``folder`` with its bytes, the publication folder included."""
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def committed_unfinished(tmp_path, monkeypatch):
    """Commit generation B, its table left in ``.publish`` (a move refused after the commit)."""
    root, out = first_generation(tmp_path)
    original = os.replace

    def table_in_use(source, destination):
        if Path(destination) == out / OUTPUT_FILENAME:
            raise PermissionError("simulated table in use")
        return original(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", table_in_use)
        with pytest.raises(PublicationIncompleteError):
            run_described(root, output_folder=out, **NEXT)
    staged = out / PUBLISH_FOLDER
    assert not (staged / MANIFEST_FILENAME).exists(), "committed: the manifest left .publish"
    table_sha = read_manifest(out / MANIFEST_FILENAME).histogram_table_sha256
    assert file_sha256(staged / OUTPUT_FILENAME) == table_sha, "its only copy of the table"
    return out, staged


def damage(record, how):
    data = json.loads(record.read_text(encoding="utf-8"))
    if how == "truncated":
        record.write_text(record.read_text(encoding="utf-8")[:20], encoding="utf-8")
    elif how == "not_utf8":
        record.write_bytes(b"\xff\xfe\x00")
    elif how == "not_a_dict":
        record.write_text("[1, 2]\n", encoding="utf-8")
    elif how == "bad_files":
        record.write_text(json.dumps({**data, "files": ["x"]}), encoding="utf-8")
    elif how == "other_version":
        record.write_text(json.dumps({**data, "publication_version": "9"}), encoding="utf-8")
    elif how == "a_folder":
        record.unlink()
        record.mkdir()


DAMAGE = ["truncated", "not_utf8", "not_a_dict", "bad_files", "other_version", "a_folder"]


@pytest.mark.parametrize("how", DAMAGE)
def test_a_damaged_record_after_the_commit_is_refused_and_everything_kept(
    tmp_path, monkeypatch, how
):
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    record = staged / PUBLICATION_RECORD
    intact = record.read_bytes()
    damage(record, how)
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match="cannot be read") as caught:
        finish_publication(out)
    assert str(staged) in str(caught.value)
    assert files(out) == before, "nothing moved, removed or discarded"
    with pytest.raises(PublicationIncompleteError), output_lock(out):
        pass
    assert files(out) == before
    # Once the record is restored, the publication is finished as any other.
    if record.is_dir():
        record.rmdir()
    record.write_bytes(intact)
    assert finish_publication(out) == "finished"
    manifest = read_manifest(out / MANIFEST_FILENAME)
    assert file_sha256(out / OUTPUT_FILENAME) == manifest.histogram_table_sha256
    assert not staged.exists()


def test_a_damaged_record_beside_its_staged_manifest_is_still_discarded(tmp_path):
    # Not committed: the staged manifest is still there, so the earlier generation is current.
    root, out = first_generation(tmp_path)
    before = files(out)
    staged = out / PUBLISH_FOLDER
    staged.mkdir()
    (staged / MANIFEST_FILENAME).write_text("{}", encoding="utf-8")
    (staged / PUBLICATION_RECORD).write_text("{trunc", encoding="utf-8")
    assert finish_publication(out) == "discarded"
    assert files(out) == before


def test_a_missing_record_without_a_staged_manifest_is_still_discarded(tmp_path):
    # What a discard stopped after removing the record leaves (it is removed first).
    root, out = first_generation(tmp_path)
    before = files(out)
    staged = out / PUBLISH_FOLDER
    staged.mkdir()
    (staged / OUTPUT_FILENAME).write_text("not a table", encoding="utf-8")
    assert finish_publication(out) == "discarded"
    assert files(out) == before


@pytest.mark.parametrize("change", ["edited", "removed"])
def test_a_manifest_changed_after_the_commit_is_refused_and_everything_kept(
    tmp_path, monkeypatch, change
):
    # Review of #399: a well-formed record without its staged manifest exists only after
    # the commit, so a manifest in place that is not the record's (re-saved in an editor,
    # removed) leaves the publication uncertain; .publish holds the only copy of the table.
    out, staged = committed_unfinished(tmp_path, monkeypatch)
    manifest = out / MANIFEST_FILENAME
    if change == "edited":
        manifest.write_bytes(manifest.read_bytes() + b"\n")
    else:
        manifest.unlink()
    before = files(out)
    with pytest.raises(PublicationIncompleteError, match="not the one in") as caught:
        finish_publication(out)
    assert str(staged) in str(caught.value)
    with pytest.raises(PublicationIncompleteError), output_lock(out):
        pass
    assert files(out) == before, "nothing moved, removed or discarded"
