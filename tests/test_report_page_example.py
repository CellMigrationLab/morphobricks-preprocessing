"""The representative image of a condition, and the section "What did I image?" that shows it."""

from dataclasses import replace

import numpy as np
import pytest

from morphobricks_preprocessing import report_page_example as example
from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.image_groups import typical_of
from morphobricks_preprocessing.inspection_display import _mixed
from morphobricks_preprocessing.report_kit_save import SAVE_SCRIPT
from morphobricks_preprocessing.report_kit_style import CSS
from morphobricks_preprocessing.report_page_model import LARGE
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import row_of


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return make_clean_run(tmp_path_factory.mktemp("example"), axes="CYX", shape=(3, 32, 32))


@pytest.fixture(scope="module")
def inputs(run):
    return recorded_page_inputs(run.output, run.experiment, ((), (None, "")))


def chosen(inputs, monkeypatch, values, flagged=()):
    """The images of one condition in their order; ``values``: by image, one for each channel."""
    entry = inputs.manifest.files[0]
    files = tuple(
        replace(entry, relative_path=path, labels=("A", f"r{i}", "s"))
        for i, path in enumerate(values)
    )

    def measured(_inputs, _measure, _names):
        return {
            ("A", f"r{i}", str(c)): {path: value}
            for i, (path, of) in enumerate(values.items())
            for c, value in enumerate(of)
        }

    monkeypatch.setattr(example, "measured", measured)
    monkeypatch.setattr(example, "named_images", lambda _: set(flagged))
    page = replace(inputs, manifest=replace(inputs.manifest, files=files))
    return page, [f.relative_path for f in example.nearest_first(page)]


def test_the_example_lies_nearest_to_the_median_in_all_channels(inputs, monkeypatch):
    values = {"a": (1.0, 900.0), "b": (5.0, 100.0), "c": (6.0, 510.0), "d": (9.0, 500.0)}
    page, order = chosen(inputs, monkeypatch, values)
    assert order[0] == "c"  # over the repeats, and whatever the scale of a channel
    assert example.why_shown(page, "c") == example.REPRESENTATIVE
    large = {path: (x * 1000, y) for path, (x, y) in values.items()}
    assert chosen(inputs, monkeypatch, large)[1] == order


def test_of_two_images_the_first_is_shown_on_every_computer(inputs, monkeypatch):
    # Equally far from their median; as computed, 0.1 is farther by 1e-16.
    assert abs(0.1 - 0.4) != abs(0.7 - 0.4)
    assert chosen(inputs, monkeypatch, {"a": (0.1,), "b": (0.7,)})[1] == ["a", "b"]
    assert typical_of({"a": 0.1, "b": 0.7}) == "a"


def test_a_named_image_is_the_example_only_without_another(inputs, monkeypatch):
    values = {"a": (1.0,), "b": (5.0,), "c": (9.0,)}
    assert chosen(inputs, monkeypatch, values, {"b"})[1] == ["a", "c", "b"]  # equal: by name
    assert chosen(inputs, monkeypatch, values, set(values))[1][0] == "b"
    page, order = chosen(inputs, monkeypatch, dict.fromkeys("ba", ()))
    assert order == ["a", "b"] and example.why_shown(page, "a") == example.NOT_MEASURED
    page, _ = chosen(inputs, monkeypatch, {"a": (1.0,)})
    assert example.why_shown(page, "a") == example.ONLY


def test_what_was_imaged_is_a_list_of_facts(inputs):
    part = row_of(inputs, "imaged").part
    facts = [line for line in part.answer if line]
    assert facts[0].startswith(f"{len(inputs.manifest.files)} images: 2 conditions")
    assert facts[1].startswith("3 channels: ") and "control" in facts[-1].lower()
    described = inputs.description.conditions
    first, second = described
    marked = {**described, second: replace(described[second], reference=first)}
    page = replace(inputs, description=replace(inputs.description, conditions=marked))
    told = row_of(page, "imaged").part.answer
    assert f"Control: {inputs.condition(described[first].source_folder)}." in told


def test_the_example_is_one_figure_with_one_row_of_links(run):
    page = (run.output / REPORT_HTML_FILENAME).read_text(encoding="utf-8")
    section = page.split('id="imaged"')[1].split("<details><summary>Details")[0]
    assert section.count("figure-block") == 1 and section.count("<figure") == 4
    assert "[Sample, staining]" in section and "fields of view" in section
    assert "figure.closest('.figure-block')" in SAVE_SCRIPT  # no link of its own per picture


def test_merged_channels_are_never_red_beside_green():
    full, none = np.full((1, 1), 255, np.uint8), np.zeros((1, 1), np.uint8)

    def colour(*greys):
        return tuple(int(v) for v in _mixed(greys)[0, 0])

    assert colour(full, none, none) == (0, 255, 255)
    assert colour(none, full, none) == (255, 0, 255)
    assert colour(none, none, full) == (255, 255, 0)
    assert colour(full, full, full) == (255, 255, 255)
    pairs = {colour(full, full, none), colour(full, none, full), colour(none, full, full)}
    assert len(pairs) == 3 and all(max(pair) == 255 and min(pair) > 100 for pair in pairs)
    assert colour(full, none) == (0, 255, 255) and colour(none, full) == (255, 0, 255)


def test_an_enlarged_picture_takes_the_window():
    assert "width: min(95vw, calc(90vh * var(--ratio)))" in CSS and LARGE >= 1080
