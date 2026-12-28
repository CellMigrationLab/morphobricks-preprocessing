"""Declare masks in a published experiment description without the notebook (#587).

Masks added after preprocessing (a segmentation run on the output, for example) must be declared
in ``morphobricks.toml`` before ``run --masks`` accepts them (``R_MASK_TYPE_NOT_DECLARED``). The
notebook declares them through its *Masks* question; :func:`declare_masks` is the same
declaration for the command line (``declare-masks``), a LabConstrictor tool or a script.

Each mask type is declared with the representation the caller states: ``instances``, ``binary``
or ``parent_labels`` (experiment-v1 section 4.5). There is no default and nothing is inferred
from the files, the dtype or the name, as in the notebook. The mask ID is the one given, or the
mask type's folder name when that is a valid mask ID (:func:`.draft_ids.propose_id`, the
notebook's proposal); otherwise the caller must give one (nothing is repaired).

The declaration is published by :func:`.run.description_file.publish_description`: under the
output folder's lock, against the SHA-256 of the description it was derived from, with the
reader's checks of the whole file, so a description changed meanwhile is refused and nothing is
written. A mask type already declared with the same ID and representation is kept as it is (a
retry changes nothing); one declared otherwise is refused, unless ``change_type`` says that the
representation is changed on purpose: the mask then keeps its ID, as when the notebook's *Masks*
answer is replaced. A changed description makes an earlier run stale (``RUN_FOLDER_STALE``) and
an earlier mask check "not yet checked" (:func:`.mask_representation.file_status`), so nothing
made with the old representation is used until ``run`` and ``masks`` ran again.

Declaring is one step. The run (``run --masks``) and the mask step (``masks``) follow, as after
the notebook's *Masks* answer.
"""

from __future__ import annotations

import os
import re
import unicodedata
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from ._io import write_text_atomic
from .describe_ids import reasons
from .description import Description, DescriptionError, Mask
from .description_rules import REPRESENTATIONS
from .draft_ids import id_problems, propose_id
from .ignored_masks import (
    IGNORED_FILENAME,
    IgnoredMasksError,
    ignored_text,
    name_problem,
    read_ignored,
    unreadable_fix,
)
from .mask_type_folders import missing_type_text
from .run.description_file import Publication, PublicationRefused, publish_description
from .run.description_run import load_description
from .run.lock import OutputLockedError, output_lock
from .segmentation_record import SegmentationError, check_mask_type_folder
from .shell_words import by_hand_text, quote_word


@dataclass(frozen=True)
class MaskDeclaration:
    """One mask type to declare: its folder name, what it is and, optionally, its ID."""

    source_type: str
    representation: str
    mask_id: str | None = None


class MaskDeclarationRefused(ValueError):
    """Raised when the masks are not declared; ``codes`` are the reasons, nothing was written.

    ``changeable``: only the representation differs, so ``change_type`` would accept it.
    """

    def __init__(
        self, message: str, codes: tuple[str, ...] = (), *, changeable: bool = False
    ) -> None:
        self.codes = codes
        self.changeable = changeable
        super().__init__(message)


def _fold(text: str) -> str:
    """Return ``text`` as the ID rules compare it ignoring case (NFC, casefold)."""
    return unicodedata.normalize("NFC", text).casefold()


def _free_id(source_type: str, used: Collection[str]) -> str:
    """Return a valid example ID made from the mask type's own name that no mask type uses."""
    base = re.sub(r"[^A-Za-z0-9]+", "_", source_type).strip("_")[:30]
    folded = {_fold(name) for name in used}
    stems = [f"{base}_mask", f"Mask_{base}", "Mask"]  # Mask_2, Mask_3, ... are valid
    names = [*stems[:2], *(f"{s}_{n}" for n in range(2, len(folded) + 3) for s in stems)]
    return next(n for n in names if _fold(n) not in folded and not id_problems("masks", n))


def _mask_id(item: MaskDeclaration, used: Collection[str] = ()) -> str:
    """Return the ID of ``item``: the one given, else the folder name when it is a valid ID.

    ``used``: the IDs and types of the other masks, which the example never proposes.
    """
    if item.mask_id is not None:
        codes = id_problems("masks", item.mask_id)
        if codes:
            raise MaskDeclarationRefused(
                f"{item.mask_id!r} cannot be a mask ID. {reasons(codes)}", tuple(codes)
            )
        return item.mask_id
    proposal = propose_id("masks", item.source_type)
    if proposal is None:
        codes = id_problems("masks", item.source_type)
        free = _free_id(item.source_type, used)
        example = quote_word(f"{item.source_type}={item.representation}:{free}")
        raise MaskDeclarationRefused(
            f"The mask type {item.source_type!r} needs a different ID ({', '.join(codes)}). "
            "Check that it is the exact name of the masks' folder, then keep it and add an ID of "
            f"your own, for example --type {example}." + by_hand_text(item.source_type),
            ("mask_id_needed",),
        )
    return proposal


def _already_declared(
    item: MaskDeclaration, key: str, mask: Mask, change_type: bool
) -> Mask | None:
    """Return the mask with its new representation, None when it is declared as asked, or refuse."""
    same_id = key == (item.source_type if item.mask_id is None else item.mask_id)
    if same_id and mask.representation == item.representation:
        return None
    changeable = mask.representation != item.representation and item.mask_id in (None, key)
    if changeable and change_type:
        return replace(mask, representation=item.representation)
    fix = "Changing its ID is a change of the description: make it in the notebook (Masks)."
    if changeable:
        fix = (
            f"If {mask.representation} was wrong, change it on purpose with --change-type "
            "(change_type=True in Python), then run preprocessing and the mask check again."
        )
    raise MaskDeclarationRefused(
        f"The mask type {item.source_type!r} is already declared as {key!r} "
        f"({mask.representation}). {fix}",
        ("mask_already_declared",),
        changeable=changeable,
    )


def with_declared_masks(
    description: Description,
    declarations: Iterable[MaskDeclaration],
    *,
    change_type: bool = False,
) -> tuple[Description, tuple[str, ...]]:
    """Return ``description`` with the masks declared, and the mask IDs it added (pure).

    ``change_type``: a mask type declared with another representation takes the one given and
    keeps its ID (it is not among the IDs added); without it that is refused.

    Raises
    ------
    MaskDeclarationRefused
        ``E_ENUM`` for another representation; ``mask_declared_twice`` for a mask type given
        twice; the ID's codes (``E_ID_SYNTAX``, ``E_ID_RESERVED``, ...) or ``mask_id_needed``;
        ``mask_already_declared`` for a mask type the description declares otherwise;
        ``E_ID_CASE_COLLISION`` or ``id_in_use`` for an ID another mask type has.
    """
    items = tuple(declarations)
    if not items:
        raise MaskDeclarationRefused("No mask type to declare was given.", ("no_mask_type",))
    seen: set[str] = set()
    for item in items:
        if item.representation not in REPRESENTATIONS:
            raise MaskDeclarationRefused(
                f"{item.source_type}: a mask is {', '.join(REPRESENTATIONS)}, not "
                f"{item.representation!r} (there is no default: say what the mask is).",
                ("E_ENUM",),
            )
        if item.source_type in seen:
            raise MaskDeclarationRefused(
                f"The mask type {item.source_type!r} is given twice.", ("mask_declared_twice",)
            )
        seen.add(item.source_type)
    masks = dict(description.masks)
    added: list[str] = []
    for item in items:
        earlier = next(
            ((k, m) for k, m in masks.items() if m.source_type == item.source_type), None
        )
        if earlier is not None:
            changed = _already_declared(item, *earlier, change_type)
            if changed is not None:
                masks[earlier[0]] = changed
            continue  # declared as asked already: kept as it is
        mask_id = _mask_id(item, {*masks, *(m.source_type for m in masks.values()), *seen})
        for key, mask in masks.items():
            if key == mask_id:
                raise MaskDeclarationRefused(
                    f"The mask ID {mask_id!r} is already the ID of the mask type "
                    f"{mask.source_type!r}: give another ID.",
                    ("id_in_use",),
                )
            if _fold(key) == _fold(mask_id):
                raise MaskDeclarationRefused(
                    f"The mask ID {mask_id!r} differs from the mask ID {key!r} only in "
                    "upper/lower case: give another ID.",
                    ("E_ID_CASE_COLLISION",),
                )
        masks[mask_id] = Mask(item.source_type, item.representation)
        added.append(mask_id)
    return replace(description, masks=dict(sorted(masks.items()))), tuple(added)


def _check_named_folders(
    masks_folder: str | os.PathLike,
    declarations: Iterable[MaskDeclaration],
    description: Description,
) -> None:
    """Refuse a type that needs an ID while the masks folder holds no such type: a misspelling.

    An ID for it would be accepted, and would then stand in the way of the type that was meant.
    A type that needs no ID is declared (it may be a label image of an OME-Zarr image), and
    ``declare-masks`` warns.
    """
    known = {mask.source_type for mask in description.masks.values()}
    for item in declarations:
        if item.mask_id is not None or item.source_type in known:
            continue
        missing = missing_type_text(masks_folder, item.source_type)
        if missing is not None and propose_id("masks", item.source_type) is None:
            raise MaskDeclarationRefused(
                f"{missing} Give the exact name of a folder there with --type.",
                ("mask_type_not_found",),
            )


@dataclass(frozen=True)
class DeclaredMasks:
    """What :func:`declare_masks` did: the IDs it added, and the publication (None: no change).

    ``changed`` holds ``(ID, old, new representation)`` of each mask changed on purpose.
    """

    added: tuple[str, ...]
    publication: Publication | None
    changed: tuple[tuple[str, str, str], ...] = ()

    @property
    def written(self) -> tuple[str, ...]:
        """The IDs whose declaration the publication wrote: the added and the changed ones."""
        return (*self.added, *(key for key, _, _ in self.changed))


def declare_masks(
    output_folder: str | os.PathLike,
    declarations: Iterable[MaskDeclaration] | Mapping[str, str],
    *,
    masks_folder: str | os.PathLike | None = None,
    change_type: bool = False,
) -> DeclaredMasks:
    """Declare mask types in the output folder's published description (module docstring).

    Parameters
    ----------
    output_folder
        The output folder holding the published ``morphobricks.toml``.
    declarations
        The mask types to declare, or a mapping ``{mask type: representation}`` (each ID is
        then the mask type's folder name, which must be a valid mask ID).
    masks_folder
        The masks folder, optional: each mask type must then be a folder name it may hold
        (no other folder there differs from it only in case, #459).
    change_type
        Change the representation of a mask type that is declared with another one, on purpose
        (its ID stays). Without it such a declaration is refused.

    Returns
    -------
    DeclaredMasks
        The IDs added; ``publication`` is None when every mask type was declared as asked
        already (nothing is written).

    Raises
    ------
    MaskDeclarationRefused
        No published description (``A_DESCRIPTION_REQUIRED``), one that cannot be read, a
        refused declaration (:func:`with_declared_masks`), a mask type the masks folder cannot
        hold, or a publication refused (its codes; the description changed meanwhile, a run
        holding the lock, a saved notebook draft). Nothing is written then.
    """
    folder = Path(output_folder)
    if isinstance(declarations, Mapping):
        declarations = [MaskDeclaration(t, r) for t, r in declarations.items()]
    declarations = tuple(declarations)
    found, problems = load_description(folder)
    if problems:
        raise MaskDeclarationRefused(
            "The published description cannot be used: "
            + " ".join(issue.message for issue in problems),
            tuple(issue.code for issue in problems),
        )
    if found is None:
        raise MaskDeclarationRefused(
            f"The output folder {folder} has no published experiment description "
            "(morphobricks.toml): describe the experiment first (describe --publish, or the "
            "notebook), then declare its masks.",
            ("A_DESCRIPTION_REQUIRED",),
        )
    if masks_folder is not None:
        for item in declarations:
            try:
                check_mask_type_folder(masks_folder, item.source_type)
            except SegmentationError as exc:
                raise MaskDeclarationRefused(str(exc), ("mask_type_folder",)) from exc
        _check_named_folders(masks_folder, declarations, found.description)
    before = found.description.masks
    candidate, added = with_declared_masks(found.description, declarations, change_type=change_type)
    changed = tuple(
        (key, before[key].representation, mask.representation)
        for key, mask in candidate.masks.items()
        if key in before and before[key] != mask
    )
    if not added and not changed:
        return DeclaredMasks((), None)
    try:
        publication = publish_description(folder, candidate, base_sha256=found.sha256)
    # The publication's refusals (PublicationRefused, DraftExists, a held lock, ...) and a
    # failed write: nothing published changes (publish_description).
    except (PublicationRefused, DescriptionError, OutputLockedError, ValueError, OSError) as exc:
        codes = tuple(str(issue.code) for issue in getattr(exc, "issues", ()))
        raise MaskDeclarationRefused(f"The masks were not declared: {exc}", codes) from exc
    return DeclaredMasks(added, publication, changed)


def declared_types(output_folder: str | os.PathLike) -> tuple[str, ...]:
    """Return the ``source_type`` of every mask the published description declares (none: ())."""
    found, problems = load_description(Path(output_folder))
    if problems or found is None:
        return ()
    return tuple(sorted({mask.source_type for mask in found.description.masks.values()}))


def ignore_masks(
    output_folder: str | os.PathLike,
    add: Iterable[str] = (),
    *,
    declared: Iterable[str] = (),
) -> tuple[tuple[str, ...], bool]:
    """Add types to the ignore list and take every declared type off it; return list, changed.

    ``declared`` are the ``source_type``s of the published description's masks: a type both
    asked to be ignored and declared is refused; one declared and listed is removed (declaring
    a type uses it again). The file is written under the output folder's lock, atomically, and
    removed when the list becomes empty. Nothing is written when nothing changes.

    Raises
    ------
    IgnoredMasksError
        A refused name, a declared type asked to be ignored, or a file that cannot be read.
    """
    add, declared = tuple(add), set(declared)
    folder = check_ignore(output_folder, add, declared=declared, read=False)
    with output_lock(folder):
        try:
            before = read_ignored(folder).types
        except IgnoredMasksError as exc:
            raise IgnoredMasksError(
                f"The ignored-mask list cannot be read: {exc}. {unreadable_fix(folder)}"
            ) from exc
        after = tuple(sorted((set(before) | set(add)) - declared))
        if after == before:
            return after, False
        path = folder / IGNORED_FILENAME
        if after:
            write_text_atomic(path, ignored_text(after))
        else:
            path.unlink()
    return after, True


def check_ignore(
    output_folder: str | os.PathLike,
    add: Iterable[str] = (),
    *,
    declared: Iterable[str] = (),
    read: bool = True,
) -> Path:
    """Refuse what :func:`ignore_masks` would refuse, writing nothing; return the folder.

    ``declare-masks`` calls it before declaring anything, with the types about to be declared
    in ``declared``, so ``--type`` and ``--ignore`` given together either both apply or
    neither does (review of v0.10.1). With ``read``, the ignore list is read too, so an
    unreadable file is refused first.

    Raises
    ------
    IgnoredMasksError
        A refused name, a declared type asked to be ignored, a missing output folder or (with
        ``read``) an ignore list that cannot be read.
    """
    add, declared = tuple(add), set(declared)
    for name in add:
        if name_problem(name) is not None:
            raise IgnoredMasksError(f"--ignore {name!r}: {name_problem(name)}")
    both = sorted(set(add) & declared)
    if both:
        raise IgnoredMasksError(
            f"--ignore {', '.join(both)}: declared in the description, so the run uses it; a "
            "declared mask type is not ignored"
        )
    folder = Path(output_folder)
    if not folder.is_dir():
        raise IgnoredMasksError(f"The output folder {folder} does not exist.")
    if read:
        try:
            read_ignored(folder)
        except IgnoredMasksError as exc:
            raise IgnoredMasksError(
                f"The ignored-mask list cannot be read: {exc}. {unreadable_fix(folder)}"
            ) from exc
    return folder


__all__ = [
    "check_ignore",
    "DeclaredMasks",
    "MaskDeclaration",
    "MaskDeclarationRefused",
    "declare_masks",
    "declared_types",
    "ignore_masks",
    "with_declared_masks",
]
