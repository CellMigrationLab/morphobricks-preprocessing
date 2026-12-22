"""The ``A_MASK_UNCHECKED`` message names both fixes, in the resolver and a single read (#813)."""

from pathlib import Path

import pytest

from morphobricks_preprocessing.mask_rules import UNCHECKED_FIX, unchecked_message
from morphobricks_preprocessing.run_inputs_request import unchecked_refusal

GUIDE = Path(__file__).parents[1] / "docs/advanced"


def test_the_message_names_the_masks_step_and_the_moved_folder_fix():
    message = unchecked_message("TumorRegion", "(tumor_region/a.tif)")
    assert message.endswith(f"{UNCHECKED_FIX} (A_MASK_UNCHECKED).")
    # The masks step alone fails after a move, so the new run is named first.
    assert message.index("run preprocessing again") < message.index("run the masks step")


@pytest.mark.parametrize("page", ["user_guide.md", "troubleshooting.md"])
def test_the_documentation_gives_the_same_fix(page):
    text = (GUIDE / page).read_text("utf-8").replace("`--masks`", "--masks")
    assert UNCHECKED_FIX in text


def test_the_resolver_refusal_uses_the_same_message():
    refusal = unchecked_refusal("TumorRegion", ["tumor_region/a.tif"], 1)
    assert refusal.message == unchecked_message("TumorRegion", "for 1 of 1 files")
