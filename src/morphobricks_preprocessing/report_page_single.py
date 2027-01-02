"""The findings of the report page that name single images for what is in them. Pure.

The one home of that list: :func:`.report_page_actions.actions` puts these findings on the page, and
no image they name stands for its condition while another can (:mod:`.report_page_example`).
"""

from __future__ import annotations

from .image_checks import set_apart
from .intensity import IMAGE_CODES
from .report_page_film_checks import odd_card, steady_card
from .report_page_image_checks import image_cards, zero_card
from .report_page_model import Action, PageInputs
from .report_page_moves import moves_card, twice_card
from .report_page_saturation import camera_card
from .report_page_slices import slices_cards

CARDS = (
    *(camera_card, zero_card, image_cards, odd_card, steady_card, moves_card, twice_card),
    slices_cards,
)


def single_image_cards(inputs: PageInputs) -> list[Action]:
    """Return every finding of this brick's own checks of single images."""
    return [card for of in CARDS for card in of(inputs)]


def named_images(inputs: PageInputs) -> set[str]:
    """Return every image a check of single images names, those of the intensity checks too."""
    intensity = inputs.findings.intensity
    warnings = () if intensity is None else intensity.warnings
    return (
        set_apart(inputs)
        | {path for card in single_image_cards(inputs) for path in card.about.images}
        | {path for issue in warnings if issue.code in IMAGE_CODES for path in issue.items}
    )


__all__ = ["named_images", "single_image_cards"]
