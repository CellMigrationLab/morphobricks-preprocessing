"""Names an image viewer gives, made usable: a file name for the image, IDs for the rest (pure).

A layer of an image viewer may be called anything (``sample 3: DAPI/405``). The image's name becomes
a file name and an identity, a channel's and a mask's become IDs. A name that is allowed is kept
as it is; another is changed here, and the caller says so and records the name as given.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection, Iterable
from typing import Literal

from .channel_labels import usable_as_label
from .discovery import IdentityError, check_identity_text
from .draft_ids import free_id, id_problems
from .image_names import position_id
from .inspection_inventory import InventoryError, safe_part
from .validation import ValidationIssue, warning

LONGEST_NAME = 80
"""The longest image name kept, in characters: it is a folder and a file name in a longer path."""
NAME_CHANGED = "name_changed"
"""The warning of a name that could not be kept as it is."""


def _allowed(name: str) -> bool:
    """Return whether every tool can use ``name`` as a file name and as a position."""
    try:
        safe_part(name, "image name")
        check_identity_text(name, "image name")
    except (InventoryError, IdentityError):
        return False
    return len(name) <= LONGEST_NAME


def _without_extension(given: str) -> str:
    """Return a name without the spaces around it and without an image's extension."""
    text = given.strip()
    try:
        return text if re.search(r"[\\/]", text) else position_id(text)
    except ValueError:  # only an extension
        return ""


def kept_name(given: str, used: str) -> bool:
    """Return whether ``used`` is the name given, its extension aside."""
    return used == _without_extension(given)


def image_name(given: str) -> str:
    """Return the name an open image has in its run: ``given`` without its extension, if allowed.

    Otherwise accents are dropped and every other character that is not allowed becomes ``_``;
    a name that still is none (empty, or a word that tables read as missing) follows ``image_``.
    """
    text = _without_extension(given)
    if _allowed(text):
        return text
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    plain = re.sub(r"[^A-Za-z0-9._+() -]+", "_", plain).strip(" ._+-")[:LONGEST_NAME].rstrip(" .")
    return plain if _allowed(plain) else f"image_{plain}"[:LONGEST_NAME].rstrip(" ._")


def usable_id(kind: Literal["channels", "masks"], name: str, used: Collection[str] = ()) -> str:
    """Return ``name`` when it is a valid ID that ``used`` lacks, else one made from it."""
    valid = usable_as_label(name) if kind == "channels" else not id_problems(kind, name)
    taken = {other.casefold() for other in used}
    return name if valid and name.casefold() not in taken else free_id(kind, name, used)


def usable_ids(kind: Literal["channels", "masks"], names: Iterable[str]) -> dict[str, str]:
    """Return ``{name: ID}`` for the names in their order, each ID used once."""
    out: dict[str, str] = {}
    for name in names:
        out[name] = usable_id(kind, name, out.values())
    return out


def changed_names(what: str, names: dict[str, str]) -> list[ValidationIssue]:
    """Return one warning per name that was changed, saying both names."""
    return [
        warning(
            NAME_CHANGED,
            f"The {what} {given!r} is called {used!r} in the results: the name as given cannot be "
            "used there.",
            (),
            "Nothing to do; rename it before preparing if you prefer another name.",
        )
        for given, used in names.items()
        if given != used
    ]


__all__ = ["NAME_CHANGED", "changed_names", "image_name", "kept_name", "usable_id", "usable_ids"]
