"""#401: answers based on another published file are never saved over the draft."""

import pytest

from draft_file_support import PATHS, complete, snapshot
from morphobricks_preprocessing import discover_experiment
from morphobricks_preprocessing.description_file import (
    DESCRIPTION_FILENAME,
    DRAFT_FILENAME,
    sha256_hex,
)
from morphobricks_preprocessing.description_rules import Refusal
from morphobricks_preprocessing.draft import draft_from_discovery
from morphobricks_preprocessing.draft_format import ABSENT
from morphobricks_preprocessing.run.description_file import PublicationRefused
from morphobricks_preprocessing.run.draft_file import draft_generation, load_draft, save_draft
from tiff_tree import make_tree


@pytest.fixture
def setup(tmp_path):
    make_tree(tmp_path / "exp", PATHS)
    base = draft_from_discovery(discover_experiment(tmp_path / "exp"))
    out = tmp_path / "out"
    out.mkdir()
    (out / DESCRIPTION_FILENAME).write_bytes(b"B")
    save_draft(out, base, complete(sha256_hex(b"B")))  # a valid draft of the published file
    return out, base


@pytest.mark.parametrize("stale", [sha256_hex(b"A"), ABSENT], ids=["other", "absent"])
@pytest.mark.parametrize("keep_previous", [False, True])
@pytest.mark.parametrize("generation", [False, True])
def test_a_stale_base_is_refused_and_every_byte_kept(setup, stale, keep_previous, generation):
    out, base = setup
    expected = draft_generation(out) if generation else None
    before = snapshot(out)
    with pytest.raises(PublicationRefused) as refusal:
        save_draft(out, base, complete(stale), expected=expected, keep_previous=keep_previous)
    assert refusal.value.codes == {Refusal.R_PUBLISHED_FILE_CHANGED}
    assert snapshot(out) == before  # no replacement, no unused copy, no temporary file
    assert load_draft(out, base) is not None  # the newer draft still resumes


def test_the_current_base_is_still_saved(setup):
    out, base = setup
    answers = complete(sha256_hex(b"B"))
    assert save_draft(out, base, answers, expected=draft_generation(out)).name == DRAFT_FILENAME
    assert load_draft(out, base).answers == answers


def test_absent_is_the_base_when_nothing_is_published(setup):
    out, base = setup
    (out / DESCRIPTION_FILENAME).unlink()
    (out / DRAFT_FILENAME).unlink()
    save_draft(out, base, complete(ABSENT))
    with pytest.raises(PublicationRefused):
        save_draft(out, base, complete(sha256_hex(b"B")))
