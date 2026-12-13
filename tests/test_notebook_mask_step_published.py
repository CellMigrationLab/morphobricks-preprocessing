"""#551, #550: the mask step's card shows the files refused and the declarations it used.

#551: a mask file declared ``binary`` that holds several labels is refused per file
(``R_MASK_CONTRADICTS_REPRESENTATION``) while the report is still written; the card said
"The masks are described" in green and named none. #550: the IDs and declared kinds of the
card came from the notebook's editable draft, not from the published description the scan
was checked against.
"""

from dataclasses import replace

import numpy as np
import pytest

from described_tree import describe_tree
from morphobricks_preprocessing.mask_answers import KIND_WORDS
from test_notebook_mask_step import IMAGES, experiment, nested_masks, output_of
from tiff_tree import write_data

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook  # noqa: E402

REFUSED = "R_MASK_CONTRADICTS_REPRESENTATION"


def ran(root, masks, representation):
    """A notebook run with every mask declared ``representation`` in the published file."""
    nb = PreprocessingNotebook(str(root))
    nb.welcome()
    nb.folder_step()
    nb.axis_step()
    nb.run_step()
    nb.masks_folder.value = str(masks)
    describe_tree(root, output_of(root), "YX", masks_folder=masks, representation=representation)
    nb.check_button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.run().written
    return nb


def regions_and_labelled_cells(tmp_path):
    """Write ``regions`` (one region: a valid binary mask) and ``cells`` (two labels)."""
    masks = tmp_path / "masks"
    region = np.zeros((16, 16), np.uint8)
    region[2:9, 2:9] = 1
    cells = np.zeros((16, 16), np.uint16)
    cells[1:7, 1:7], cells[9:15, 9:15] = 1, 2
    for rel in IMAGES:
        write_data(masks / "regions" / rel, region)
        write_data(masks / "cells" / rel, cells)
    return masks


def test_refused_binary_files_turn_the_card_amber_and_are_named(tmp_path):
    root = experiment(tmp_path)
    nb = ran(root, regions_and_labelled_cells(tmp_path), "binary")
    result = nb._on_describe_masks()
    assert result is not None and REFUSED in {issue.code for issue in result.issues}
    status, shown = nb.mask_step_status.value, nb.mask_step_result.value
    assert "mb-status mb-warn" in status and "mb-ok" not in status
    assert "4 mask files were refused" in status
    assert "not yet checked" in status
    assert REFUSED in shown
    assert "cells/ctrl/rep1/a.tif" in shown


def test_a_report_without_refusals_stays_green(tmp_path):
    root = experiment(tmp_path)
    nb = ran(root, nested_masks(tmp_path), "instances")
    result = nb._on_describe_masks()
    assert result is not None and not result.issues
    assert "mb-ok" in nb.mask_step_status.value
    assert REFUSED not in nb.mask_step_result.value


def test_the_card_shows_the_published_declarations_not_unsaved_edits(tmp_path):
    root = experiment(tmp_path)
    nb = ran(root, nested_masks(tmp_path), "instances")
    answers = nb.draft_answers
    other = next(r for r in KIND_WORDS if r != "instances")
    nb.draft_answers = replace(  # edited in memory, never published
        answers,
        masks={f"EDITED_{k}": replace(m, representation=other) for k, m in answers.masks.items()},
    )
    result = nb._on_describe_masks()
    assert set(result.description.masks) == {"cells", "nuclei"}
    shown = nb.mask_step_result.value
    assert "EDITED_" not in shown and KIND_WORDS[other] not in shown
    assert "<td>cells</td><td>objects</td>" in shown
    assert "<td>nuclei</td><td>objects</td>" in shown


def test_a_notebook_without_answers_still_shows_the_published_declarations(tmp_path):
    root = experiment(tmp_path)
    nb = ran(root, nested_masks(tmp_path), "instances")
    nb.draft_answers = None
    nb._on_describe_masks()
    assert "<td>cells</td><td>objects</td>" in nb.mask_step_result.value
