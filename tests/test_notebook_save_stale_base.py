"""#401: a notebook whose answers belong to an earlier published file saves nothing."""

from __future__ import annotations

import pytest

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from morphobricks_preprocessing.description_file import (  # noqa: E402
    DESCRIPTION_FILENAME,
    DRAFT_FILENAME,
)
from test_notebook_check_save import exp, opened  # noqa: E402, F401

PUBLISHED_AGAIN = "was published again since this notebook read it"


def test_a_save_after_another_publication_is_refused_and_keeps_the_draft(exp):  # noqa: F811
    nb = opened(*exp)
    out = exp[2]
    nb.reference_boxes["drug"].value = "ctrl"  # saved: the base is the file published now
    draft = (out / DRAFT_FILENAME).read_bytes()
    (out / DESCRIPTION_FILENAME).write_text("published by another notebook\n")
    nb.reference_boxes["drug"].value = ""  # an answer of the file published before
    assert PUBLISHED_AGAIN in str(nb._refusal)
    assert PUBLISHED_AGAIN in nb.references_status.value
    assert (out / DRAFT_FILENAME).read_bytes() == draft


def test_another_refusal_of_the_save_is_not_called_a_new_publication(exp, monkeypatch):  # noqa: F811
    """Only R_PUBLISHED_FILE_CHANGED is shown as "published again"; other refusals keep theirs."""
    from morphobricks_preprocessing import notebook_description
    from morphobricks_preprocessing.description_report import DescriptionIssue
    from morphobricks_preprocessing.description_rules import Refusal
    from morphobricks_preprocessing.run.draft_file import PublicationRefused

    nb = opened(*exp)
    out = exp[2]
    draft = (out / DRAFT_FILENAME).read_bytes() if (out / DRAFT_FILENAME).exists() else None

    def refuse(*_a, **_k):
        raise PublicationRefused(
            (DescriptionIssue(Refusal.R_FILE_SYMLINK, DESCRIPTION_FILENAME, None),)
        )

    monkeypatch.setattr(notebook_description, "save_draft", refuse)
    nb.reference_boxes["drug"].value = "ctrl"
    assert PUBLISHED_AGAIN not in str(nb._refusal)
    assert "R_FILE_SYMLINK" in str(nb._refusal)
    after = (out / DRAFT_FILENAME).read_bytes() if (out / DRAFT_FILENAME).exists() else None
    assert after == draft
