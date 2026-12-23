"""``publish_draft`` itself refuses a unit that *Tag channels* refused and nobody confirmed (#531).

The notebook's save gate asks for the confirmation; a program calling ``publish_draft`` does not
pass through it.
"""

from dataclasses import replace

import pytest

from draft_file_support import COUNTS, DAY, UNITS, complete, snapshot
from morphobricks_preprocessing.draft import draft_from_discovery
from morphobricks_preprocessing.draft_answers import DraftIncomplete, LayoutAnswer
from morphobricks_preprocessing.repeat_review import Override, RefusedUnit, TagReview
from morphobricks_preprocessing.run.draft_file import publish_draft, save_draft
from test_draft_file import exp, out  # noqa: F401

KEY, LEAD = UNITS[1], UNITS[0]
TAGS = ("DNA", "ACTIN")
REFUSED = {KEY: RefusedUnit(TAGS, LEAD)}


def _publish(exp, out, answers):  # noqa: F811
    draft = draft_from_discovery(exp)
    save_draft(out, draft, answers)
    return publish_draft(out, draft, channel_counts=COUNTS)


@pytest.mark.parametrize("confirmed", [{}, {KEY: Override(("ACTIN", "DNA"), (None, None))}])
@pytest.mark.parametrize("fast", [False, True], ids=["strict", "fast"])
def test_a_refused_unit_without_a_confirmation_of_its_tags_is_not_published(
    exp,  # noqa: F811
    out,  # noqa: F811
    confirmed,
    fast,
):
    answers = replace(complete(), tag_review=TagReview(REFUSED, confirmed))
    if fast:  # the unit has no answer of its own: publication would fill it from the list
        others = {
            key: replace(unit, channels_from="experiment")
            for key, unit in answers.units.items()
            if key != KEY
        }
        layout = LayoutAnswer(TAGS, "channels", DAY)
        answers = replace(answers, units=others, channel_layout=layout)
    with pytest.raises(DraftIncomplete) as refusal:
        _publish(exp, out, answers)
    assert refusal.value.codes == ("unit_review_unconfirmed",)
    assert [q.subject for q in refusal.value.questions] == [" / ".join(KEY)]
    assert "confirm each folder on the notebook's Channels step" in str(refusal.value)
    assert not (out / "morphobricks.toml").exists()
    assert "morphobricks.draft.json" in snapshot(out)


def test_a_confirmed_unit_a_colour_unit_and_a_folder_no_longer_there_are_published(exp, out):  # noqa: F811
    gone = ("DrugA", "rep9", "single")
    review = TagReview(
        {**REFUSED, gone: RefusedUnit(TAGS, LEAD)}, {KEY: Override(TAGS, ("DAPI", None))}
    )
    assert _publish(exp, out, replace(complete(), tag_review=review)).path.exists()
