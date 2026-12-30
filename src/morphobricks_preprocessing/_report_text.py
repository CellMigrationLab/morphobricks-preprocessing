"""The words of the report page (private): ``report_text/`` holds one TOML file for each part.

Python decides which text is shown and gives its values; the words are in the TOML files. A
text has places in braces:

- ``{n:,}``: a value from the caller, with Python's format codes;
- ``{n:image/images}``: the first word when the value (or the number of its items) is 1, else
  the second;
- ``{OTHER_TEXT}``, in capitals: the text ``other_text`` of the same file, or of ``common.toml``.

A text of ``common.toml`` is found from every part, unless the part has one of the same name.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping, Sequence
from functools import cache
from importlib.resources import files
from numbers import Integral
from string import Formatter

Words = str | tuple | dict
"""What a key gives: a text, a list of texts, or a table of them by name."""


class _Text(Formatter):
    """Fill the places of the texts of one file (the module's docstring lists them)."""

    def __init__(self, part: str) -> None:
        folder = files(__package__) / "report_text"
        self.texts = {}
        for name in dict.fromkeys(("common", part)):
            source = folder / f"{name}.toml"
            self.texts |= tomllib.loads(source.read_text(encoding="utf-8"))

    def say(self, key: str, /, **values: object) -> Words:
        """Return what ``key`` holds, its places filled (``table.name`` for a text of a table)."""
        found = self.texts
        for name in key.split("."):
            found = found[name]
        return self._fill(found, values)

    def _fill(self, found: str | list | dict, values: Mapping[str, object]) -> Words:
        if isinstance(found, dict):
            return {name: self._fill(text, values) for name, text in found.items()}
        if isinstance(found, list):
            return tuple(self._fill(text, values) for text in found)
        return self.vformat(found.replace("\n", " "), (), values)

    def get_value(self, key: int | str, args: Sequence, kwargs: Mapping[str, object]) -> object:
        """Return the caller's value for a place, or the text of that name."""
        name = str(key)
        return self._fill(self.texts[name.lower()], kwargs) if name.isupper() else kwargs[name]

    def format_field(self, value: object, format_spec: str) -> str:
        """Format a value; a code with ``/`` chooses between a singular and a plural."""
        if "/" not in format_spec:
            return str(super().format_field(value, format_spec))
        one, several = format_spec.split("/")
        return one if (value if isinstance(value, Integral) else len(value)) == 1 else several


@cache
def texts(part: str) -> Callable:
    """Return the function that gives the texts of ``report_text/<part>.toml`` by their key."""
    return _Text(part).say


__all__ = ["texts"]
