"""The ``A_MASK_UNCHECKED`` message names both fixes, in the resolver and in a single read (#813)."""

from morphobricks_preprocessing.mask_rules import unchecked_message
from morphobricks_preprocessing.run_inputs_request import unchecked_refusal

MOVED = (
    "If the masks folder was moved without the experiment, run preprocessing again with --masks "
    "naming the new folder, then the masks step (A_MASK_UNCHECKED)."
)


def test_the_message_names_the_masks_step_and_the_moved_folder_fix():
    message = unchecked_message("TumorRegion", "(tumor_region/a.tif)")
    assert "Run the masks step on this output folder first." in message
    assert message.endswith(MOVED)


def test_the_resolver_refusal_uses_the_same_message():
    refusal = unchecked_refusal("TumorRegion", ["tumor_region/a.tif"], 1)
    assert refusal.message == unchecked_message("TumorRegion", "for 1 of 1 files")
