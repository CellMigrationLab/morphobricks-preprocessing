"""The **Advanced** section of the tissue-mask card (issue #680).

Each control reaches ``generate_tissue_masks``, untouched it makes the call the card always made,
a wrong value is refused in the card before anything is read, and a refusal names the card's
controls. The names, values and defaults are the command line's (one list).
"""

from __future__ import annotations

import html
import importlib

import pytest

from he_tissue_tree import IDENTITY_PATCH, UNIT, identities, rgb_run, tree

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")
cards = importlib.import_module("morphobricks_preprocessing.notebook_tissue_mask")
advanced = importlib.import_module("morphobricks_preprocessing.notebook_tissue_advanced")
tissue = importlib.import_module("morphobricks_preprocessing.dataset_tissue")
IMAGE = f"{UNIT}/a.tif"


@pytest.fixture
def ready(tmp_path, monkeypatch):
    """A card on an RGB run with a position and a name chosen, and the calls it makes."""
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    run = rgb_run(tmp_path)
    card = cards.TissueMaskCard()
    card.refresh(run.output_folder)
    card.positions.value = (IMAGE,)
    card.name.value = "HETissue"
    calls = []
    real = cards.generate_tissue_masks

    def spy(*args, **kwargs):
        calls.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(cards, "generate_tissue_masks", spy)
    return card, run, calls


def test_the_section_is_closed_and_its_values_are_the_command_lines(ready):
    from morphobricks_preprocessing import cli_tissue_mask

    card, _, _ = ready
    assert card.advanced.section in card.card.children
    assert card.advanced.section.selected_index is None  # closed
    assert card.advanced.section.titles[0] == "Advanced"
    parser = cli_tissue_mask.argparse.ArgumentParser()
    cli_tissue_mask._with_route(parser)
    option = {a.dest: a for a in parser._actions}
    assert tuple(card.advanced.route.options) == option["route"].choices
    assert tuple(card.advanced.pictures.options) == tuple(option["inspection"].choices)
    assert card.advanced.route.value == option["route"].default == "auto"
    assert card.advanced.pictures.value == option["inspection"].default
    assert card.advanced.budget.value == "1 GiB"  # the function's own, in GiB
    assert card.advanced.budget_bytes() == option["memory_limit"].default
    assert card.advanced.workers.value == str(option["workers"].default)


def test_untouched_the_call_is_the_defaults(ready):
    card, run, calls = ready
    card.button.click()
    (kwargs,) = calls
    assert kwargs["route"] == tissue.RouteChoice()  # auto, the default budget, 1 worker
    assert f"HETissue/{IMAGE}" in tree(run.masks_root)


@pytest.mark.parametrize(
    ("control", "value", "expected"),
    [
        ("route", "tiled", {"route": "tiled"}),
        ("budget", "2 GiB", {"memory_limit": 2 * 2**30}),
        ("budget", "512MiB", {"memory_limit": 512 * 2**20}),
        ("workers", "3", {"workers": 3}),
        ("pictures", "none", {"inspection": "none"}),
    ],
)
def test_each_control_reaches_the_function(ready, control, value, expected):
    card, _, calls = ready
    getattr(card.advanced, control).value = value
    card.button.click()
    (kwargs,) = calls
    assert kwargs["route"] == tissue.RouteChoice(**expected)


def test_the_budget_reaches_the_preview(ready, monkeypatch):
    card, run, _ = ready
    seen = []
    real = type(card._run).preview_he_tissue_mask
    monkeypatch.setattr(
        type(card._run),
        "preview_he_tissue_mask",
        lambda self, fov, **kw: seen.append(kw["memory_limit"]) or real(self, fov, **kw),
    )
    card.preview_button.click()
    card.advanced.budget.value = "3 GiB"
    card.preview_button.click()
    assert seen == [2**30, 3 * 2**30]


@pytest.mark.parametrize(
    ("control", "value", "words"),
    [
        ("budget", "lots", "Memory budget (under Advanced): 'lots' is not a memory size"),
        ("budget", "1.5", "Memory budget (under Advanced): '1.5' is not a whole number of bytes"),
        ("budget", "0", "Memory budget (under Advanced): '0' is not a whole number of bytes"),
        ("workers", "0", "Workers (under Advanced): '0' is not a whole number of at least 1"),
        ("workers", "two", "Workers (under Advanced): 'two' is not a whole number"),
        ("workers", "-1", "Workers (under Advanced): '-1' is not a whole number of at least 1"),
        ("workers", "2.5", "Workers (under Advanced): '2.5' is not a whole number of at least 1"),
        ("workers", "", "Workers (under Advanced): '' is not a whole number of at least 1"),
        ("workers", "auto", "Workers (under Advanced): 'auto' is not offered here"),
    ],
)
def test_a_wrong_value_is_refused_in_the_card_before_anything_is_read(ready, control, value, words):
    card, run, calls = ready
    before = tree(run.masks_root)
    getattr(card.advanced, control).value = value
    blocker = html.unescape(card.blocker.value)
    assert card.button.disabled and words in blocker and "--" not in blocker
    assert ".." not in blocker and " or auto" not in blocker  # the card has no auto
    assert card.write() is None and calls == []  # the function is never reached
    assert tree(run.masks_root) == before
    if control == "budget":
        assert card.preview_button.disabled  # the preview reads nothing either
    getattr(card.advanced, control).value = "1"
    assert not card.button.disabled and card.blocker.value == ""


def test_a_refusal_names_the_cards_own_control_not_a_flag(ready):
    card, run, calls = ready
    card.advanced.route.value = "whole_plane"
    card.advanced.budget.value = "1 KiB"
    card.button.click()
    text = html.unescape(card.status.value)
    assert "over the memory budget" in text and "Choose it with Route under Advanced" in text
    assert "raise the Memory budget there" in text
    assert "--" not in text and "memory_limit" not in text
    assert "No tissue mask was written for" in text  # the card's own refusal uses the words
    card.advanced.route.value = "auto"
    card.preview_button.click()
    text = html.unescape(card.numbers.value)
    assert 'Route "tiled"' in text and "raise the Memory budget under Advanced" in text
    assert "--" not in text and "memory_limit" not in text


def test_words_for_the_other_refusals_that_name_a_flag_or_an_argument():
    words = advanced.in_card_words
    assert words('with inspection = "none" (--inspection none), or') == (
        'with Inspection pictures set to "none" (under Advanced), or'
    )
    assert words("Allow more memory (memory_limit, or --memory-limit), or") == (
        "Allow more memory (the Memory budget under Advanced), or"
    )


def test_a_preview_queued_before_the_budget_became_wrong_does_nothing(ready):
    card, _, _ = ready
    card.advanced.budget.value = "lots"
    card.preview()  # a click already on its way
    assert card.numbers.value == ""  # never "Computing the preview..." for good


def test_a_changed_picture_setting_over_a_written_mask_is_told_in_the_cards_words(ready):
    card, _, _ = ready
    card.button.click()
    card.advanced.pictures.value = "none"
    card.button.click()
    text = html.unescape(card.status.value)
    assert "was written with Inspection pictures" in text and "reused as it is" in text
    assert 'for Inspection pictures "none", write the mask under another output mask ID' in text
    assert "inspection = " not in text and "--inspection" not in text


def test_the_picture_help_is_true_of_this_command():
    controls = advanced.AdvancedControls(lambda: None)
    (box,) = controls.section.children  # one page holding every control
    text = " ".join(html.unescape(c.value) for c in box.children if hasattr(c, "value"))
    assert "same pictures as thumbnails" in text and "keeps its pictures" in text
    assert controls.route in box.children and controls.pictures in box.children


def test_a_refusal_before_anything_is_written_uses_the_cards_words(ready, monkeypatch):
    card, _, _ = ready

    def refuse(*args, **kwargs):
        raise tissue.TissueMasksRefused(tissue.PREREQUISITE, 'No tissue mask written. route "x"')

    monkeypatch.setattr(cards, "generate_tissue_masks", refuse)
    card.button.click()
    assert "Route &quot;x&quot;" in card.status.value or 'Route "x"' in card.status.value


def test_a_refusal_naming_the_python_argument_names_the_control_instead():
    words = advanced.in_card_words
    one = 'it was written with inspection = "thumbnails", not "full"'
    assert words(one) == 'it was written with Inspection pictures "thumbnails", not "full"'
    two = 'and inspection = "none" writes no new ones'
    assert words(two) == 'and Inspection pictures "none" writes no new ones'


def test_the_picture_warning_uses_the_cards_words(ready, monkeypatch):
    card, _, _ = ready
    card.advanced.route.value = "tiled"

    def refuse(run, result):
        raise ValueError("Allow more memory (memory_limit, or --memory-limit), or")

    monkeypatch.setattr(cards, "tissue_mask_picture", refuse)
    card.button.click()
    text = html.unescape(card.result.value)
    assert "No picture of the written mask." in text
    assert "the Memory budget under Advanced" in text and "--memory-limit" not in text
