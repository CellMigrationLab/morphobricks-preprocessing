"""The schemas of a ``mask_lineage.jsonl`` line, chosen by ``operation`` (Spec ADR 0005).

A line is parsed by :func:`parse_line`, which refuses a key repeated in one JSON object at any
depth (``json.loads`` would keep the last one silently). Its ``operation`` then selects the
schema: ``binary_to_instances`` and ``classes_to_binary`` select BM12's (checked by
:func:`.mask_lineage.read_lineage`, keys :data:`.mask_lineage.LINE_KEYS`), a rule operation of
:data:`BM15_OPERATIONS` selects BM15's (:func:`check_bm15`, keys :data:`BM15_LINE_KEYS`). A line
that matches neither is refused, and so are BM12's keys under a BM15 operation and the reverse.
A ``root`` of ``"experiment"`` is valid only in a BM15 ``source``; every other ``root`` is
``"masks"``.

A BM15 line records the output's ``purpose`` (ADR 0005 as amended on 15 December 2026; ADR 0015
I3, owner answer 1: in the producer record only), one of :data:`PURPOSES`, the one
:data:`PURPOSE_OF` its operation: ``"tissue_region"`` for ``he_tissue_mask``. A line written
before ``purpose`` (:data:`EARLIER_BM15_LINE_KEYS`, the uncompressed masks of preprocessing 0.10)
is still read (ADR 0005, owner decision 13: a version set applies to requests and reuse, not to
reading old records); :func:`is_earlier_bm15` names it, and the helper never reuses it
(:mod:`.he_tissue_reuse`).

:func:`rule_sha256` is the SHA-256 of a rule record's canonical JSON (sorted keys, compact
separators, UTF-8), the digest BM15 lines carry and readers recompute.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from .records_file import unique_object

LINEAGE_ROOT = "masks"
"""The ``root`` of every output and of BM12 sources: the run's standalone masks folder."""
EXPERIMENT_ROOT = "experiment"
"""The ``root`` of a BM15 source: the experiment folder (Spec ADR 0005 choice 15, amended)."""
FILE_KEYS = ("root", "mask_id", "path", "axes", "shape", "dtype", "content_sha256")
"""The keys of a BM12 ``source`` and of every ``output``, in order."""
BM12_OPERATIONS = ("binary_to_instances", "classes_to_binary")
CORES_OPERATION = "tissue_to_cores"
"""BM12's third operation, the numbered cores of a tissue mask (proposed amendment)."""
CORES_LINE_KEYS = (
    "source",
    "output",
    "operation",
    "connectivity",
    "class_value",
    "helper",
    "helper_version",
    "smallest_area_mm2",
    "pixel_size_um",
    "count",
    "touching_border",
)
"""The keys of its line, in order: BM12's, then its own four."""
BM15_OPERATIONS = ("he_tissue_mask",)
"""The operations of the derived region masks (Spec ADR 0005 BM15), one per rule family."""
BM15_LINE_KEYS = (
    "source",
    "output",
    "operation",
    "rule",
    "rule_sha256",
    "code",
    "reusable",
    "numpy_version",
    "scikit_image_version",
    "scipy_version",
    "image_type",
    "rgb_header_override",
    "pixel_size",
    "fractions",
    "helper",
    "helper_version",
    "purpose",
)
"""The keys of a BM15 line, in order (``purpose`` last, Spec ADR 0015 I3)."""
EARLIER_BM15_LINE_KEYS = BM15_LINE_KEYS[:-1]
"""The keys of a BM15 line written before ``purpose`` (preprocessing 0.10): read, never reused."""
PURPOSES = ("tissue_region", "cells", "nuclei", "fibres")
"""The closed list of a registered mask's ``purpose`` (Spec ADR 0015 I3)."""
PURPOSE_OF = {"he_tissue_mask": "tissue_region"}
"""Each BM15 operation's ``purpose``."""
BM15_SOURCE_KEYS = ("root", "image", "axes", "shape", "dtype", "content_sha256")
CODE_KEYS = ("preprocessing", "normalization")
IDENTITY_KEYS = ("distribution", "version", "verified", "record_sha256", "vcs_commit", "reason")
"""The keys of one code identity (Spec ADR 0005 BM15 "Code identity"), in order."""
EDITABLE_INSTALL = "editable install"
RECORD_MISSING = "RECORD missing"
"""Two of its reasons, also a library's ``uncertain`` (:mod:`.entry_identity`)."""
INSTALL_REPLACED = "installation replaced since it was loaded; restart Python"
"""Its reason when Python still runs code of an earlier installation (issue #539)."""
FRACTION_KEYS = ("kept", "nuclei", "red_cells", "background", "od_floored")
OVERRIDE_KEYS = ("declared", "image")


class DuplicateKeyError(ValueError):
    """A JSON object of a lineage line repeats a key."""


def parse_line(text: str) -> object:
    """Return a lineage line's JSON value, refusing a key repeated in any object.

    Raises
    ------
    DuplicateKeyError
        When one object holds a key twice (at any depth); it names the key.
    ValueError
        When the text is not JSON.
    """
    return json.loads(text, object_pairs_hook=_unique_pairs)


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict:
    """Build one JSON object, refusing a repeated key (:func:`.records_file.unique_object`)."""
    return unique_object(
        pairs, lambda key: DuplicateKeyError(f"the key {key!r} appears twice in one object")
    )


def canonical_rule_text(rule: Mapping[str, object]) -> str:
    """Return a rule record's canonical JSON: keys sorted, no spaces (what is hashed)."""
    return json.dumps(rule, sort_keys=True, separators=(",", ":"))


def rule_sha256(rule: Mapping[str, object]) -> str:
    """Return the lower-case hex SHA-256 of a rule record's canonical JSON (UTF-8)."""
    return hashlib.sha256(canonical_rule_text(rule).encode("utf-8")).hexdigest()


def check_bm15(record: Mapping[str, object], where: str) -> None:
    """Refuse a record that is not a complete BM15 lineage line.

    Parameters
    ----------
    record
        The parsed line; its ``operation`` is one of :data:`BM15_OPERATIONS`.
    where
        The file and line number, as the messages name them.

    Raises
    ------
    ValueError
        For other keys or another key order (BM12's ``connectivity`` or ``class_value``
        included; the keys of a line written before ``purpose`` are read too), a ``purpose``
        other than its operation's, a ``source`` that is not an experiment image's record, an
        ``output`` that is not a masks-folder file record, a ``rule_sha256`` that is not the
        digest of ``rule``, or a ``code``, ``reusable``, ``rgb_header_override`` or
        ``fractions`` of another form.
    """
    if tuple(record) not in (BM15_LINE_KEYS, EARLIER_BM15_LINE_KEYS):
        raise ValueError(f"{where} is not a mask lineage record")
    if "purpose" in record and record["purpose"] != PURPOSE_OF[record["operation"]]:
        raise ValueError(
            f"{where} has the purpose {record['purpose']!r}; a {record['operation']} line records "
            f"{PURPOSE_OF[record['operation']]!r} (one of {', '.join(PURPOSES)})"
        )
    source, output = record["source"], record["output"]
    if not isinstance(source, dict) or tuple(source) != BM15_SOURCE_KEYS:
        raise ValueError(f"{where} has no complete source record")
    if source["root"] != EXPERIMENT_ROOT:
        raise ValueError(
            f"{where} has the source root {source['root']!r}; the source of a derived region "
            f"mask is an image of the experiment folder ({EXPERIMENT_ROOT!r})"
        )
    if not isinstance(output, dict) or tuple(output) != FILE_KEYS:
        raise ValueError(f"{where} has no complete output record")
    if output["root"] != LINEAGE_ROOT:
        raise ValueError(
            f"{where} has the output root {output['root']!r}; a lineage path is relative to the "
            f"masks folder ({LINEAGE_ROOT!r}) only"
        )
    rule = record["rule"]
    if not isinstance(rule, dict) or record["rule_sha256"] != rule_sha256(rule):
        raise ValueError(f"{where} has a rule_sha256 that is not the digest of its rule record")
    _check_code(record["code"], where)
    _check_rest(record, where)


def check_cores(record: Mapping[str, object], where: str) -> None:
    """Refuse a :data:`CORES_OPERATION` record whose own four values are not of their form.

    Raises
    ------
    ValueError
        For a limit or a pixel size that is not a number above 0, a count that is not a whole
        number from 0, or border cores that are not numbers from 1 to the count, ascending.
    """

    def whole(value: object) -> bool:
        return isinstance(value, int) and not isinstance(value, bool)

    size, count, touching = (record[k] for k in ("pixel_size_um", "count", "touching_border"))
    sizes = list(size.values()) if isinstance(size, dict) and tuple(size) == ("Y", "X") else [0]
    positive = all(
        (whole(v) or isinstance(v, float)) and 0 < v < float("inf")
        for v in (record["smallest_area_mm2"], *sizes)
    )
    counted = whole(count) and count >= 0 and isinstance(touching, list)
    counted = counted and all(whole(n) and 1 <= n <= count for n in touching)
    if not (positive and counted and touching == sorted(set(touching))):
        raise ValueError(f"{where} has no complete record of its cores")


def _check_code(code: object, where: str) -> None:
    """Refuse a ``code`` that is not two complete code identities."""
    if not isinstance(code, dict) or tuple(code) != CODE_KEYS:
        raise ValueError(f"{where} has no complete code record")
    for name in CODE_KEYS:
        item = code[name]
        if not isinstance(item, dict) or tuple(item) != IDENTITY_KEYS:
            raise ValueError(f"{where} has no complete code identity for {name}")
        if not isinstance(item["verified"], bool):
            raise ValueError(f"{where} has a code identity for {name} without verified status")


def _check_rest(record: Mapping[str, object], where: str) -> None:
    """Refuse ``reusable``, ``rgb_header_override`` or ``fractions`` of another form."""
    verified = all(record["code"][name]["verified"] for name in CODE_KEYS)
    if not isinstance(record["reusable"], bool) or record["reusable"] != verified:
        raise ValueError(f"{where} has reusable {record['reusable']!r} for its code identities")
    override = record["rgb_header_override"]
    if not isinstance(override, dict) or tuple(override) != OVERRIDE_KEYS:
        raise ValueError(f"{where} has no complete rgb_header_override record")
    fractions = record["fractions"]
    if not isinstance(fractions, dict) or tuple(fractions) != FRACTION_KEYS:
        raise ValueError(f"{where} has no complete fractions record")


def is_earlier_bm15(record: Mapping[str, object]) -> bool:
    """Return True for a BM15 line written before ``purpose`` (preprocessing 0.10)."""
    return "purpose" not in record
