"""``RUN_FOLDER_STALE`` tells a touched image from a changed one (owner, 1 December 2026).

An image whose fingerprint (size, modification time) is not the recorded one is still refused.
When the open verifies content (a run that recorded content SHA-256s, opened with
``verify_content`` None or True), only the mismatched images are hashed to give the reason:
``touched`` (the content is the recorded one), ``content`` (it differs) or ``fingerprint`` (gone,
or nothing to compare with). Several files with different reasons: ``reason`` is the strongest
and ``reasons`` names each. ``RunInputs.open(..., verify_content=...)`` turns the whole-image
pass on or off; the default follows the run, as before.
"""

import os
import pickle
from pathlib import Path

import pytest

from described_tree import run_described
from morphobricks_preprocessing import RunInputs, RunInputsError, RunMode, source_content
from morphobricks_preprocessing import run_folder_errors as family
from morphobricks_preprocessing.run_folder_errors import (
    STALE_REASONS,
    RunFolderError,
    strongest_reason,
)
from morphobricks_preprocessing.testing_spy import decoder_spy
from strict_tree import IMAGES, STRICT, TYX, rewrite_keeping_metadata, write_experiment


def _run(tmp_path, *, strict):
    root, out = write_experiment(tmp_path)
    mode = STRICT if strict else RunMode("restart", verify_content=False)
    assert run_described(root, TYX, output_folder=out, mode=mode).written
    return root, out


def _touch(path):
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))


def _grow(path):
    path.write_bytes(path.read_bytes() + b"\0")


def _refused(out, **kwargs):
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out, **kwargs)
    refusal = raised.value
    assert refusal.code == "RUN_FOLDER_STALE"
    return refusal


@pytest.fixture
def hashed(monkeypatch):
    """Record every image whose content SHA-256 is taken."""
    seen = []
    real = source_content.source_content_sha256

    def counting(path):
        seen.append(Path(path).as_posix())
        return real(path)

    monkeypatch.setattr(source_content, "source_content_sha256", counting)
    return seen


def test_touched_is_a_reason_of_its_own():
    assert "touched" in STALE_REASONS
    assert strongest_reason(["touched", "fingerprint", "content"]) == "content"
    assert strongest_reason(["touched", "fingerprint"]) == "fingerprint"
    assert strongest_reason(["touched"]) == "touched"


def test_a_touched_image_of_a_strict_run_is_refused_as_touched(tmp_path):
    root, out = _run(tmp_path, strict=True)
    _touch(root / IMAGES[0])
    refusal = _refused(out)
    assert (refusal.paths, refusal.reason) == ((IMAGES[0],), "touched")
    assert refusal.reasons == {IMAGES[0]: "touched"}
    # The ADR's text, unchanged: only reason carries the distinction.
    assert str(refusal) == str(family.run_folder_stale([IMAGES[0]], "fingerprint"))


def test_a_changed_image_of_a_strict_run_is_refused_as_content(tmp_path):
    root, out = _run(tmp_path, strict=True)
    _grow(root / IMAGES[1])
    refusal = _refused(out)
    assert (refusal.paths, refusal.reason, refusal.reasons) == (
        (IMAGES[1],),
        "content",
        {IMAGES[1]: "content"},
    )


def test_a_gone_image_of_a_strict_run_is_fingerprint(tmp_path):
    root, out = _run(tmp_path, strict=True)
    (root / IMAGES[2]).unlink()
    refusal = _refused(out)
    assert (refusal.paths, refusal.reason) == ((IMAGES[2],), "fingerprint")


def test_without_recorded_hashes_the_reason_stays_fingerprint(tmp_path, hashed):
    root, out = _run(tmp_path, strict=False)
    _touch(root / IMAGES[0])
    _grow(root / IMAGES[1])
    hashed.clear()
    refusal = _refused(out)
    assert refusal.reason == "fingerprint"
    assert refusal.reasons == {IMAGES[0]: "fingerprint", IMAGES[1]: "fingerprint"}
    assert hashed == []  # nothing to compare with: nothing is read whole


def test_mixed_reasons_give_the_strongest_and_each_file_its_own(tmp_path):
    root, out = _run(tmp_path, strict=True)
    _touch(root / IMAGES[0])
    _grow(root / IMAGES[1])
    (root / IMAGES[2]).unlink()
    refusal = _refused(out)
    assert refusal.paths == tuple(sorted(IMAGES))
    assert refusal.reasons == {
        IMAGES[0]: "touched",
        IMAGES[1]: "content",
        IMAGES[2]: "fingerprint",
    }
    assert refusal.reason == "content"
    again = pickle.loads(pickle.dumps(refusal))
    assert (str(again), again.code, again.paths, again.reason, again.reasons) == (
        str(refusal),
        refusal.code,
        refusal.paths,
        refusal.reason,
        refusal.reasons,
    )


def test_touched_and_gone_is_fingerprint_not_touched(tmp_path):
    root, out = _run(tmp_path, strict=True)
    _touch(root / IMAGES[0])
    (root / IMAGES[1]).unlink()
    refusal = _refused(out)
    assert refusal.reason == "fingerprint"  # touched only when every file was only touched
    assert refusal.reasons == {IMAGES[0]: "touched", IMAGES[1]: "fingerprint"}


def test_only_the_mismatched_images_are_hashed(tmp_path, hashed):
    root, out = _run(tmp_path, strict=True)
    _touch(root / IMAGES[0])
    hashed.clear()
    _refused(out)
    assert hashed == [(root / IMAGES[0]).as_posix()]  # it alone, never the whole run


def test_verify_content_false_hashes_nothing_and_says_fingerprint(tmp_path, hashed):
    root, out = _run(tmp_path, strict=True)
    rewrite_keeping_metadata(root / IMAGES[0])
    hashed.clear()
    RunInputs.open(out, verify_content=False)  # the fingerprints are kept: opened
    assert hashed == []
    _touch(root / IMAGES[1])
    refusal = _refused(out, verify_content=False)
    assert (refusal.paths, refusal.reason) == ((IMAGES[1],), "fingerprint")
    assert hashed == []


def test_verify_content_on_and_by_default_hash_every_image_of_a_strict_run(tmp_path, hashed):
    root, out = _run(tmp_path, strict=True)
    for given in ({}, {"verify_content": None}, {"verify_content": True}):
        hashed.clear()
        RunInputs.open(out, **given)
        assert len(hashed) == len(IMAGES)
    rewrite_keeping_metadata(root / IMAGES[0])
    for given in ({}, {"verify_content": True}):
        refusal = _refused(out, **given)
        assert (refusal.paths, refusal.reason) == ((IMAGES[0],), "content")


def test_verify_content_on_for_a_run_without_hashes_is_refused(tmp_path, hashed):
    root, out = _run(tmp_path, strict=False)
    hashed.clear()
    with decoder_spy() as calls, pytest.raises(RunInputsError) as raised:
        RunInputs.open(out, verify_content=True)
    refusal = raised.value
    assert isinstance(refusal, RunFolderError)
    assert refusal.code == "RUN_FOLDER_CONTENT_NOT_RECORDED" in family.RUN_FOLDER_CODES
    assert refusal.paths == (str(out.resolve()),)
    assert str(refusal) == str(family.run_folder_content_not_recorded(out.resolve()))
    assert str(refusal) == (
        f"RUN_FOLDER_CONTENT_NOT_RECORDED: {out.resolve()} recorded no content hashes (the run "
        "had verify_content off), so its images' content cannot be checked. Run preprocessing "
        "again with verify_content on, or open it without content verification "
        "(verify_content=False or None). Nothing was read or written."
    )
    again = pickle.loads(pickle.dumps(refusal))
    assert (again.code, again.paths, str(again)) == (refusal.code, refusal.paths, str(refusal))
    assert calls.total == 0 and hashed == []  # refused before any image is checked
    RunInputs.open(out)  # the default follows the run: fingerprints only
    RunInputs.open(out, verify_content=False)
    assert hashed == []


def test_verify_content_must_be_a_boolean_or_none(tmp_path):
    _, out = _run(tmp_path, strict=False)
    with pytest.raises(TypeError, match="verify_content"):
        RunInputs.open(out, verify_content="content")


def test_the_reasons_must_name_exactly_the_paths():
    with pytest.raises(ValueError, match="exactly the files"):
        family.run_folder_stale(["a", "b"], {"a": "touched"})
    with pytest.raises(ValueError, match="is not one of"):
        family.run_folder_stale(["a"], {"a": "guessed"})
    single = family.run_folder_stale(["a", "b"], "content")
    assert single.reasons == {"a": "content", "b": "content"}
    assert family.run_folder_busy("/x").reasons is None
