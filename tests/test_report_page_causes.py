"""One cause can give several cards: the cause comes first, and the others name it."""

from __future__ import annotations

import re
from graphlib import TopologicalSorter
from pathlib import Path

import morphobricks_preprocessing as mp
from morphobricks_preprocessing.report_page_actions import action_card, todo_card
from morphobricks_preprocessing.report_page_causes import (
    CAUSES,
    IMAGE_INTENSITY_OUTLIER,
    causes_first,
)
from morphobricks_preprocessing.report_page_model import About, Action

PACKAGE = Path(mp.__file__).parent
A, APART = ("a",), (("a", "repeat"),)


def _card(kind, title, code, **about):
    return Action(kind, title, "", ("Look.",), about=About(code, **about))


def test_a_cause_comes_first_and_every_other_card_stays_and_names_it():
    wrong = _card("observe", "Wrong <mask>", "outlines_may_not_match", images=("a", "b"))
    copied = _card("check", "Copied", "same_image_twice", images=("a", "c"), pairs=APART)
    odd = _card("check", "Odd", IMAGE_INTENSITY_OUTLIER, images=A, pairs=APART)
    other = Action("problem", "Other", "", ())
    found = causes_first([other, wrong, _card("check", "Light", "uneven_light"), copied, odd])
    assert [a.title for a in found] == ["Other", "Copied", "Odd", "Wrong <mask>", "Light"]
    assert [a.causes for a in found] == [(), (), ((2, A),), ((2, A), (3, A)), ()]
    assert found[3].kind == "check"  # no longer "Look here first": two cards come before it
    html = action_card(found[3], 4, found)
    assert (
        '<a href="#action-2">2. Copied</a> (a)</li><li><a href="#action-3">3. Odd</a> (a)' in html
    )
    assert "This may come from another card," in html
    assert "may come from" not in action_card(found[1], 2, found)
    listed = todo_card(found)
    assert "4. Wrong &lt;mask&gt;</strong><br>" in listed and "may come from 2, 3<" in listed
    assert listed.count("may come from") == 2


def test_cards_that_name_nothing_in_common_are_not_linked():
    wrong = _card("observe", "Wrong", "outlines_may_not_match", images=("a",))
    copied = _card("check", "Copied", "same_image_twice", images=("b", "c"))
    assert causes_first([wrong, copied]) == [wrong, copied]
    same_repeat = _card("check", "Copied", "same_image_twice", images=("a", "b"))
    odd = _card("check", "Odd", IMAGE_INTENSITY_OUTLIER, images=A, pairs=APART)
    assert causes_first([odd, same_repeat]) == [odd, same_repeat]  # a copy in its own repeat


def test_the_pairs_have_no_circle_and_only_codes_that_cards_have():
    code = "".join(
        p.read_text(encoding="utf-8")
        for p in PACKAGE.glob("*.py")
        if p.name != "report_page_causes.py"
    )
    after = {}
    for first, then, _ in CAUSES:
        after.setdefault(then, set()).add(first)
        assert all(f'"{c}"' in code for c in {first, then} - {IMAGE_INTENSITY_OUTLIER})
    assert list(TopologicalSorter(after).static_order())  # raises on a circle


def test_the_example_with_problems_puts_the_copied_image_before_its_wrong_outlines():
    page = (PACKAGE / "report_text/examples/one_repeat_with_problems.md").read_text("utf-8")
    titles = re.findall(r"^## (.+)$", page, flags=re.M)
    copied = titles.index("The same image is in two conditions")
    odd = titles.index("Look at 3 images that stand out")
    wrong = titles.index("The outlines of Cells, Nuclei may not match the image in 3 images")
    assert copied < odd < wrong
    assert page.count("This may come from another card,") == 1
    assert "- 1. The same image is in two conditions (drug/day1/field_7.ome.tif)" in page
    assert "- 2. Look at 3 images that stand out (DMSO/day1/field_2.ome.tif)" in page
