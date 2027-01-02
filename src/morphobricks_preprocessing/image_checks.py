"""Every check of single images on one run, in the order of the page's questions.

:func:`image_checks` is the one place that runs them. What the run recorded is read, no image.
Each check is a module of its own: :mod:`.image_focus`, :mod:`.image_groups`,
:mod:`.image_twice`, :mod:`.image_channels` and :mod:`.image_outlines`. :func:`finding` words one
result for the page and ``report_findings.json`` from ``report_text/image_findings.toml``. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from ._report_text import texts
from .image_channels import exchanged_channels
from .image_check_limits import LESS_SHARP_SHARE
from .image_checks_model import CheckResult, Flag, Pair, result_of
from .image_focus import focus_checks
from .image_groups import UNAVAILABLE, single_images, unlike_others
from .image_outlines import outline_checks
from .image_twice import (
    ALIKE,
    FIELD,
    SAME_FIELD,
    SAME_FILE,
    SAME_PIXELS,
    VERSION,
    same_values,
)
from .intensity import UNLIKE
from .report_page_model import About, Action, PageInputs
from .stack_sum import summed

say = texts("image_findings")
NO_CONTENT = "no_content"
KEPT = "image_checks"


TURNED = 2.0
"""The turn between the two images of a pair is told from so many degrees on."""


@dataclass(frozen=True)
class ImageChecks:
    """The results of one run.

    ``less_sharp_in_one_channel`` is a table for Details and no finding: it gives no mark, and
    :func:`finding` has no words for it.
    """

    channels: CheckResult
    less_sharp: CheckResult
    less_sharp_in_one_channel: CheckResult
    repeats_less_sharp: CheckResult
    unlike: CheckResult
    same_file: CheckResult
    same_pixels: CheckResult
    same_field: CheckResult
    outline_number: CheckResult
    outlines_cut: CheckResult


def image_checks(inputs: PageInputs) -> ImageChecks:
    """Return every check of the single images of a run, made once for a page."""
    if KEPT not in inputs.kept:
        inputs.kept[KEPT] = _checks(inputs)
    return inputs.kept[KEPT]


def _checks(inputs: PageInputs) -> ImageChecks:
    return ImageChecks(
        exchanged_channels(inputs),
        *focus_checks(inputs),
        unlike_others(inputs),
        *twice_checks(inputs),
        *outline_checks(inputs),
    )


def twice_checks(inputs: PageInputs) -> tuple[CheckResult, CheckResult, CheckResult]:
    """Return the images there twice: the same file, the same pixels, the same field.

    Each pair is named once, by the surest of the three; pairs across conditions come first, then
    those across repeats, then across wells or dishes.
    """
    files = {f.relative_path: f for f in inputs.manifest.files}
    contents = {path: f.content_sha256 for path, f in files.items()}
    copies = [
        _pair(files, (paths[0], other), SAME_FILE)
        for paths in same_values(contents)
        for other in paths[1:]
    ]
    unknown = {path: NO_CONTENT for path, sha in contents.items() if sha is None}
    recorded = _searched(inputs)
    if not recorded:
        recorded = {"pairs": [], "not_compared": dict.fromkeys(files, UNAVAILABLE)}
    if len(files) < 2:  # nothing to compare with, whether or not the run looked
        recorded = {"pairs": [], "not_compared": {}}
    apart = single_images(files.values(), inputs.manifest.image_type, summed(inputs.run_report))
    pictures = single_images(files.values(), inputs.manifest.image_type)  # no sum: other pixels
    found: dict[str, list[Flag]] = {SAME_PIXELS: [], SAME_FIELD: []}
    for p in recorded["pairs"]:
        code = SAME_FIELD if p["found"] == SAME_FIELD else SAME_PIXELS
        how = p["how"] or p["found"]
        pair = _pair(files, tuple(p["images"]), how, p["score"], p["channel"])
        found[code].append(replace(pair, spots=p["spots"]))
    why = recorded["not_compared"]
    pixels = {path: reason for path, reason in why.items() if reason == UNAVAILABLE}
    return (
        result_of(SAME_FILE, files, unknown, _ranked(copies)),
        result_of(SAME_PIXELS, files, {**pixels, **pictures}, _ranked(found[SAME_PIXELS])),
        result_of(SAME_FIELD, files, {**why, **apart}, _ranked(found[SAME_FIELD]), ALIKE),
    )


def _searched(inputs: PageInputs) -> Mapping:
    """Return what the run recorded of its search for one field in two images; empty without."""
    recorded = (inputs.run_report or {}).get(FIELD)
    of_now = isinstance(recorded, Mapping) and recorded.get("version") == VERSION
    return recorded if of_now else {}


def pairs_compared(inputs: PageInputs) -> int | None:
    """Return how many pairs of images were compared; None where it was not recorded."""
    return _searched(inputs).get("compared")


def closest_pair(inputs: PageInputs) -> Flag | None:
    """Return the most alike pair that is under the limit; None without one, or with a named one."""
    found, files = _searched(inputs), {f.relative_path: f for f in inputs.manifest.files}
    p = found.get("closest")
    if not p or found["pairs"] or not files.keys() >= set(p["images"]):
        return None
    pair = _pair(files, tuple(p["images"]), p["found"], p["score"], p["channel"])
    return replace(pair, spots=p["spots"])


def _pair(
    files: Mapping, paths: tuple[str, str], how: str, score: float = 1.0, channel: str | None = None
) -> Flag:
    """Return a pair of images as a flag, with where each is."""
    conditions, repeats, wells = zip(*(files[path].labels for path in paths), strict=True)
    return Flag(paths, channel, score, measure=how, pair=Pair(conditions, repeats, wells))


def _ranked(flags: list[Flag]) -> list[Flag]:
    """Return the pairs, those furthest apart in the design first, then the most alike."""
    return sorted(flags, key=lambda f: (f.pair.rank, -f.score, f.images))


def finding(result: CheckResult, body: str = "") -> Action | None:
    """Return the finding of a check as the page's card and ``report_findings.json`` hold it.

    None when it named nothing. ``body`` is the markup of its figure or list.
    """
    if not result.flags:
        return None
    images = tuple(dict.fromkeys(path for flag in result.flags for path in flag.images))
    channels = tuple(dict.fromkeys(flag.channel for flag in result.flags if flag.channel))
    masks = result.code in say("about_masks")
    apart = [f for f in result.flags if result.code == UNLIKE or (f.pair and f.pair.rank < 2)]
    about = About(
        result.code,
        images=images,
        channels=() if masks else channels,
        masks=channels if masks else (),
        pairs=tuple((path, "repeat") for f in apart for path in f.images),
    )
    every = say("findings", n=len(images), pairs=len(result.flags), limit=result.limit or 0)
    words = every[result.code]
    return Action(**words, body=body, about=about)


def beside_text(result: CheckResult) -> str:
    """Return what to read beside a result, also when it named nothing; "" for most checks."""
    return say("beside", sharp=100 * LESS_SHARP_SHARE).get(result.code, "")


def set_apart(inputs: PageInputs) -> set[str]:
    """Return the images that differ from their repeat: no example is one of them.

    The one home of this set: the pictures are planned with it, and the page finds them with it.
    """
    checks, intensity = image_checks(inputs), inputs.findings.intensity
    unlike = {} if intensity is None else intensity.unlike  # the time points of a film too
    return {path for path, of in unlike.items() if of.named} | {
        path
        for result in (checks.channels, checks.less_sharp)
        for flag in result.flags
        for path in flag.images
    }


def not_checked_texts(result: CheckResult) -> tuple[str, ...]:
    """Return why images were not looked at, with their number unless it is all of them."""
    why = say("reasons")
    return tuple(
        why[reason]
        if number == result.total
        else say("not_checked_line", n=number, why=why[reason])
        for reason, number in result.not_checked
    )


def how_found(flag: Flag) -> str:
    """Return in words how the two images of a pair are alike."""
    if flag.spots is None:
        return say("how")[flag.measure]
    by = dict(flag.spots)
    turned = say("turned_by", turn=by["turn"]) if by["turn"] >= TURNED else ""
    told = say("spots_meet", matched=by["matched"], shared=by["shared"], share=by["share"]) + turned
    if by["differ"]:
        alike = ", ".join(by["alike"] or [flag.channel])
        told += say("channels_differ", alike=alike, differ=", ".join(by["differ"]))
    return told


__all__ = [
    "ImageChecks",
    "beside_text",
    "closest_pair",
    "finding",
    "how_found",
    "image_checks",
    "not_checked_texts",
    "pairs_compared",
    "set_apart",
    "twice_checks",
]
