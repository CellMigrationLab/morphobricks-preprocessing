"""The findings to solve first, as data: ``report_findings.json`` beside ``report.html``.

The report page lists what to solve before conditions are compared ("Before you compare, solve
these first"). That list is one :class:`ReportFinding` per entry, made here from the page's own
cards; the page draws its list from it (:mod:`.report_page`) and the same findings are written
beside the page (:mod:`.run.report_step`). There is no second list of rules: no check, limit or
sentence is here. A later brick reads the file through ``RunInputs.report_findings``
(:mod:`.run_inputs_findings`). Pure: no file is read or written here.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass

from .report_page_model import About, Action, PageInputs

FINDINGS_FILENAME = "report_findings.json"
FINDINGS_VERSION = "1"
TO_CHECK = ("problem", "observe", "check")
"""The kinds of card to solve before conditions are compared."""


class FindingsFormatError(ValueError):
    """The bytes are no findings record of :data:`FINDINGS_VERSION`; the message says why."""


@dataclass(frozen=True)
class ReportFinding:
    """One finding to solve before conditions are compared, as the report page names it.

    Attributes
    ----------
    code
        What kind of finding it is: a stable short code, a recorded warning's own where the
        finding is about one.
    title
        The title on the page.
    conditions
        The IDs of the conditions it concerns, sorted (``Fov.condition_id``); None when it
        concerns the whole run: every condition, or nothing that names one.
    masks, channels
        The mask and channel IDs it is about; empty when it is about none in particular.
    images
        The images of the run its card names, by path, sorted (all of them, also where the card
        shortens a long list); empty when the card names none.
    """

    code: str
    title: str
    conditions: tuple[str, ...] | None = None
    masks: tuple[str, ...] = ()
    channels: tuple[str, ...] = ()
    images: tuple[str, ...] = ()


def is_to_solve(action: Action) -> bool:
    """Return whether a card is one to solve before conditions are compared."""
    return action.kind in TO_CHECK and action.compare


def findings_of(inputs: PageInputs, cards: Iterable[Action]) -> tuple[ReportFinding, ...]:
    """Return the findings of the ``cards`` to solve first, in the page's order."""
    return tuple(
        ReportFinding(
            code=card.about.code,
            title=card.title,
            conditions=_conditions(inputs, card.about),
            masks=tuple(sorted(set(card.about.masks))),
            channels=tuple(sorted(set(card.about.channels))),
            images=tuple(sorted(set(card.about.images))),
        )
        for card in cards
        if is_to_solve(card)
    )


def _conditions(inputs: PageInputs, about: About) -> tuple[str, ...] | None:
    """Return the IDs of the conditions a finding concerns; None for the whole run."""
    of_image = {f.relative_path: f.labels[0] for f in inputs.manifest.files}
    every = set(of_image.values())
    if about.conditions is not None:
        concerned: set[str | None] = set(about.conditions)
    else:
        concerned = {_folder(p, of_image, every) for p in (*about.images, *about.paths)}
    if not concerned or None in concerned or concerned >= every:
        return None
    described = {} if inputs.description is None else inputs.description.conditions
    ids = {condition.source_folder: key for key, condition in described.items()}
    return tuple(sorted(ids.get(folder, folder) for folder in concerned))


def _folder(path: str, of_image: Mapping[str, str], every: Iterable[str]) -> str | None:
    """Return the condition folder of an image, or of a file or folder in it; None without one."""
    if path in of_image:
        return of_image[path]
    return next((c for c in every if path == c or path.startswith(f"{c}/")), None)


def findings_json(findings: Sequence[ReportFinding], manifest_sha256: str) -> str:
    """Return the record of ``findings``, naming the run manifest it belongs to."""
    record = {
        "findings_version": FINDINGS_VERSION,
        "manifest_sha256": manifest_sha256,
        "findings": [asdict(finding) for finding in findings],
    }
    return json.dumps(record, indent=2, ensure_ascii=False) + "\n"


def parse_findings(data: bytes) -> tuple[str, tuple[ReportFinding, ...]]:
    """Return the manifest SHA-256 a record names, and its findings.

    Raises
    ------
    FindingsFormatError
        For another version, or anything but the keys and types :func:`findings_json` writes.
    """
    try:
        record = json.loads(data.decode("utf-8"))
    except ValueError as exc:
        raise FindingsFormatError("it is not UTF-8 JSON") from exc
    if not isinstance(record, dict) or "findings_version" not in record:
        raise FindingsFormatError("it has no findings version")
    if (version := record["findings_version"]) != FINDINGS_VERSION:
        raise FindingsFormatError(
            f"it is of version {version!r}, and this version of preprocessing reads "
            f"{FINDINGS_VERSION!r}"
        )
    sha256, findings = record.get("manifest_sha256"), record.get("findings")
    if len(record) != 3 or not isinstance(sha256, str) or not isinstance(findings, list):
        raise FindingsFormatError("its keys are not those of a findings record")
    return sha256, tuple(_parsed(finding) for finding in findings)


def _parsed(finding: object) -> ReportFinding:
    """Return one finding of a record, refusing anything :func:`findings_json` does not write."""
    keys = ReportFinding.__dataclass_fields__.keys()
    if not isinstance(finding, dict) or finding.keys() != keys:
        raise FindingsFormatError(f"a finding does not have exactly the keys {', '.join(keys)}")
    lists = {k: finding[k] for k in ("conditions", "masks", "channels", "images")}
    if lists["conditions"] is None:
        del lists["conditions"]
    texts = [finding["code"], finding["title"]]
    for value in lists.values():
        if not isinstance(value, list):
            raise FindingsFormatError("a finding's conditions, masks, channels or images: no list")
        texts += value
    if not all(isinstance(text, str) for text in texts):
        raise FindingsFormatError("a finding holds a value that is not text")
    return ReportFinding(
        finding["code"], finding["title"], **{k: tuple(v) for k, v in lists.items()}
    )


__all__ = [
    "FINDINGS_FILENAME",
    "FINDINGS_VERSION",
    "FindingsFormatError",
    "ReportFinding",
    "findings_json",
    "findings_of",
    "is_to_solve",
    "parse_findings",
]
