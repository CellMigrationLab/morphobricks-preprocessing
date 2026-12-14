"""The copies a conversion moved into place, for its roll-back (review pa I3, of #661).

Moved out of :mod:`.conversion_write` for its length. A copy is listed right after its
rename; an interruption in between (``KeyboardInterrupt``) left it in place and listed
nowhere, so the roll-back kept a copy that no record names.
"""

from __future__ import annotations

import os
from pathlib import Path


class PlacedCopies(list):
    """The copies moved into place, and the one being moved when an interruption came.

    :meth:`claim_interrupted` lists that one only when its final path is the very file or
    OME-Zarr folder that was moved (device and inode, which a rename keeps), never for its
    name alone: a path that merely has the expected name is not the conversion's to remove.
    """

    _moving: tuple[Path, os.stat_result] | None = None

    def move(self, partial: Path, target: Path) -> None:
        """Move a copy from the work folder into place and list it."""
        self._moving = (target, os.lstat(partial))
        os.replace(partial, target)
        self.append(target)

    def claim_interrupted(self) -> None:
        """List the copy whose move was interrupted after its rename, if it is in place."""
        if self._moving is None or self._moving[0] in self:
            return
        try:
            moved = os.path.samestat(os.lstat(self._moving[0]), self._moving[1])
        except OSError:  # not moved (or gone): nothing to roll back
            moved = False
        if moved:
            self.append(self._moving[0])
