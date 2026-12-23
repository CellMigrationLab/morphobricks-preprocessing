"""A lineage file read again after a line was added parses that line only (#468)."""

import json

import pytest

from conversion_tree import CLASSES, run_with
from morphobricks_preprocessing import mask_lineage
from morphobricks_preprocessing.mask_lineage import LINEAGE_FILENAME, read_lineage


@pytest.fixture
def folder(tmp_path):
    """A mask-type folder with one published line."""
    run, image, masks = run_with(tmp_path, extra={"Classes": CLASSES})
    run.classes_to_binary(image, "Classes", output_prefix="Tissue")
    return masks / "Tissue_class1"


@pytest.fixture
def parsed(monkeypatch):
    """The line texts parsed, in order."""
    found, real = [], mask_lineage.parse_line
    monkeypatch.setattr(mask_lineage, "parse_line", lambda t: found.append(t) or real(t))
    return found


def _another(text, number):
    record = json.loads(text)
    record["output"]["path"] = f"Tissue_class1/other{number}.tif"
    return json.dumps(record, ensure_ascii=False) + "\n"


def test_only_the_added_lines_are_parsed(folder, parsed):
    path = folder / LINEAGE_FILENAME
    first = path.read_text(encoding="utf-8")
    read_lineage(folder)
    second = first + _another(first, 1)
    path.write_text(second, encoding="utf-8", newline="")
    parsed.clear()
    lines = read_lineage(folder)
    assert "".join(line.text for line in lines) == second and len(parsed) == 1
    assert [line.record for line in lines] == [json.loads(t) for t in second.splitlines()]


def test_a_changed_or_shortened_file_is_parsed_again(folder, parsed):
    path = folder / LINEAGE_FILENAME
    first = path.read_text(encoding="utf-8")
    path.write_text(first + _another(first, 1), encoding="utf-8", newline="")
    read_lineage(folder)
    changed = _another(first, 2) + _another(first, 3)
    path.write_text(changed, encoding="utf-8", newline="")
    parsed.clear()
    assert "".join(line.text for line in read_lineage(folder)) == changed and len(parsed) == 2
    path.write_text(first, encoding="utf-8", newline="")
    assert [line.text for line in read_lineage(folder)] == [first]


def test_a_bad_added_line_is_refused_with_its_own_number(folder):
    path = folder / LINEAGE_FILENAME
    first = path.read_text(encoding="utf-8")
    read_lineage(folder)
    path.write_text(first + "{}\n", encoding="utf-8", newline="")
    for _ in range(2):
        with pytest.raises(ValueError, match="line 2 is not a mask lineage record"):
            read_lineage(folder)


def test_an_edit_of_a_record_is_not_read_by_the_next_caller(folder, parsed):
    """The lines are kept between reads, never the records a caller was given."""
    expected = json.loads((folder / LINEAGE_FILENAME).read_text(encoding="utf-8"))
    for _ in range(2):  # the caller that had the line parsed, then one given the kept line
        (line,) = read_lineage(folder)
        assert line.record == expected and list(line.record) == list(expected)
        line.record["output"]["path"] = "elsewhere.tif"
        line.record["output"]["shape"].append(9)
        line.record["operation"] = "edited"
    (line,) = read_lineage(folder)
    assert line.record == expected and len(parsed) == 1
