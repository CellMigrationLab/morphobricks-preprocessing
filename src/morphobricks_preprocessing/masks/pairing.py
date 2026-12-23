"""Which image a file of the masks folder is a mask of, by its path (contract §15).

The one rule for both layouts, used to pair a whole masks folder (:mod:`.files`) and to find the
masks of one new image (:mod:`..field_masks`). Names are compared without upper and lower case.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import PurePath

from ..image_names import position_id


class ImageNames:
    """The images masks can belong to, looked up by the path of a mask.

    ``images`` are paths relative to the experiment folder, with ``/``.
    """

    def __init__(self, images: Iterable[str]) -> None:
        self._by_key: dict[str, str] = {}
        self._by_folder: dict[str, list[tuple[str, str]]] = {}
        for image in images:
            folder, slash, name = image.rpartition("/")
            stem = position_id(name)
            self._by_key[(folder + slash + stem).casefold()] = image
            self._by_folder.setdefault((folder + slash).casefold(), []).append((stem, image))

    def matches(self, relative: PurePath) -> list[tuple[str, str]]:
        """Return every ``(image, mask type)`` a path relative to the masks folder can mean.

        ``<image's folders>/<image name>_<type>`` first, then ``<type>/<image's folders>/<image
        name>``. More than one is ambiguous, none is not a mask of these images.
        """
        prefix = "" if len(relative.parts) == 1 else relative.parent.as_posix() + "/"
        stem = position_id(relative.name)
        found = []
        for image_stem, image in self._by_folder.get(prefix.casefold(), []):
            head = image_stem + "_"
            if len(stem) > len(head) and stem.casefold().startswith(head.casefold()):
                found.append((image, stem[len(head) :]))
        if len(relative.parts) > 1:
            key = PurePath(*relative.parts[1:]).with_name(stem).as_posix()
            if key.casefold() in self._by_key:
                found.append((self._by_key[key.casefold()], relative.parts[0]))
        return found


__all__ = ["ImageNames"]
