"""The **Advanced** section of the notebook's tissue-mask card (issue #680).

Five controls, closed by default: the fixed rule (``rule``), how each mask is computed
(``route``), the working-memory budget, the number of workers and the inspection pictures. They
are the command line's ``--rule``, ``--route``, ``--memory-limit``, ``--workers`` and
``--inspection``, and take their names, allowed values, defaults and refusals from the same places
(:class:`.he_tissue_tiled.RouteChoice`, :func:`.cli_run_options.parse_size`,
:func:`.cli_run_options.parse_threads`): there is no second list. With the section untouched the
card's call is the one it made before (the defaults).

A wrong value is named in plain words by :meth:`AdvancedControls.problems`, before anything is
read. A refusal that comes from the computation is shown with :func:`in_card_words`, which names
these controls instead of a command-line flag or a Python argument.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable

import ipywidgets as widgets

from . import notebook_style as ui
from .cli_run_options import parse_size, parse_threads
from .dataset_tissue import (
    AUTO,
    DEFAULT_MEMORY_LIMIT,
    DEFAULT_RULE,
    INSPECTION_MODES,
    ROUTES,
    RULES,
    THUMBNAILS,
    RouteChoice,
)

TITLE = "Advanced"
RULE = "Rule"
ROUTE = "Route"
BUDGET = "Memory budget"
WORKERS = "Workers"
PICTURES = "Inspection pictures"
DEFAULT_BUDGET_TEXT = f"{DEFAULT_MEMORY_LIMIT / 2**30:g} GiB"
"""The function's own budget, shown in GiB (the box's text is read like ``--memory-limit``)."""

_CARD_WORDS = (
    ('inspection = "none" (--inspection none)', f'{PICTURES} set to "none" (under {TITLE})'),
    ("memory_limit, or --memory-limit", f"the {BUDGET} under {TITLE}"),
    ("in Python, give a larger memory_limit", f"raise the {BUDGET} under {TITLE}"),
    ('inspection = "', f'{PICTURES} "'),
    ('route "', f'{ROUTE} "'),
    (
        "Ask for it, or allow more memory.",
        f"Choose it with {ROUTE} under {TITLE}, or raise the {BUDGET} there.",
    ),
)
"""Where a refusal names a flag or an argument: what the card's control is called instead."""


_SIZE_TO_TYPE = re.compile(r"Type --memory-limit (\d+)(MiB|GiB) \(memory_limit=\d+ in Python\)")
"""The memory a refusal says to type (:func:`.he_tissue_tiled.fitted_plan`)."""


def in_card_words(text: str) -> str:
    """Return a refusal's ``text`` naming the card's controls, not a flag or a Python argument."""
    text = _SIZE_TO_TYPE.sub(rf"Set the {BUDGET} under {TITLE} to \1 \2", text)
    for old, new in _CARD_WORDS:
        text = text.replace(old, new)
    return text


class AdvancedControls:
    """The closed **Advanced** section: its controls and the choice they make.

    Attributes
    ----------
    section
        The accordion, closed.
    rule, route, budget, workers, pictures
        The five controls (the budget and the workers are typed, so a wrong value can be named).
    """

    def __init__(self, on_change: Callable[[], None]) -> None:
        layout = widgets.Layout(width="99%")
        self.rule = widgets.Dropdown(options=tuple(RULES), value=DEFAULT_RULE, layout=layout)
        self.route = widgets.Dropdown(options=(AUTO, *ROUTES), value=AUTO, layout=layout)
        self.budget = widgets.Text(value=DEFAULT_BUDGET_TEXT, layout=layout)
        self.workers = widgets.Text(value=str(RouteChoice().workers), layout=layout)
        self.pictures = widgets.Dropdown(options=INSPECTION_MODES, value=THUMBNAILS, layout=layout)
        self.section = ui.accordion(TITLE, [widgets.VBox(self._children())])
        for control in (self.rule, self.route, self.budget, self.workers, self.pictures):
            control.observe(lambda _: on_change(), names="value")

    def _children(self) -> list[widgets.Widget]:
        """Return the section's widgets: each control with its label and its one line of help."""

        def label(text: str) -> widgets.HTML:
            return widgets.HTML(f"<b>{text}</b>")

        return [
            label(RULE),
            self.rule,
            ui.help_text(
                "What the mask keeps. <b>he_tissue_v3</b> (the default): every kind of "
                "tissue; only empty space is meant to be left out. It kept 98.7 % of the tissue "
                "outlined on the cores used for development. <b>he_tissue_v2</b>: the tissue "
                "between the nuclei, for fibre measurements; it leaves out nuclei and "
                "red blood cells too, so it does not give the tissue area. "
                "<b>he_tissue_v1</b>: the same with pure white as the glass. "
                "Never compare tissue areas of different rules."
            ),
            label(ROUTE),
            self.route,
            ui.help_text(
                "How each mask is computed; both routes write the same mask. Leave on "
                "<b>auto</b> unless a refusal asks you to choose: <b>tiled</b> for very large "
                "slides, <b>whole_plane</b> for images that fit in memory."
            ),
            label(BUDGET),
            self.budget,
            ui.help_text(
                "The memory one mask may use, with its unit, e.g. <b>2 GiB</b>. Raise it if a "
                "refusal says an image is over the budget and your computer has room."
            ),
            label(WORKERS),
            self.workers,
            ui.help_text(
                "Pieces of a large slide computed at once (whole slides only). Each needs about "
                "700 MiB more of the budget; fewer are used, and the result says so, when it does "
                "not hold them all. The masks are the same with any number."
            ),
            label(PICTURES),
            self.pictures,
            ui.help_text(
                "The pictures saved beside each mask: <b>thumbnails</b> (the default: nine small "
                "pictures an image, usually 3 to 6 MB: each colour channel, the mask over it, "
                "the two stain maps and what the mask leaves out), <b>none</b> (the mask only) or "
                "<b>full</b> (the same pictures as thumbnails here: the mask file is the "
                "full-resolution result). A mask already written "
                "keeps its pictures. The masks are the same."
            ),
        ]

    def problems(self) -> list[str]:
        """Return what is wrong with the typed values, in plain words (empty when none)."""
        return self._read()[1]

    def choice(self) -> RouteChoice | None:
        """Return the :class:`RouteChoice` the controls make; None while a value is wrong."""
        return self._read()[0]

    def budget_bytes(self) -> int | None:
        """Return the memory budget in bytes; None when its text is wrong."""
        return self._budget()[0]

    def _budget(self) -> tuple[int | None, str]:
        """Return the budget in bytes, or None with the plain-words problem."""
        try:
            return parse_size(self.budget.value), ""
        except argparse.ArgumentTypeError as exc:
            return None, f"{BUDGET} (under {TITLE}): {str(exc).rstrip('.')}"

    def _read(self) -> tuple[RouteChoice | None, list[str]]:
        """Return the choice the controls make, or None with every problem in plain words."""
        budget, problem = self._budget()
        found = [problem] if problem else []
        try:
            workers = parse_threads(self.workers.value.strip())
        except argparse.ArgumentTypeError as exc:
            workers = None
            why = str(exc).rstrip(".").replace(" or auto", "")  # the card has no auto
            found.append(f"{WORKERS} (under {TITLE}): {why}")
        if found:
            return None, found
        try:
            return RouteChoice(self.route.value, budget, workers, self.pictures.value), []
        except ValueError as exc:  # a value the options cannot give: refused by RouteChoice
            return None, [f"{TITLE}: {str(exc).rstrip('.')}"]
