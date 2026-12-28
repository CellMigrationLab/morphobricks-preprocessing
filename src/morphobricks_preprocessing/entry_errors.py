"""The entry refusals of Spec ADR 0007: one constructor per ``ENTRY_*`` code.

The owner placed these constructors in preprocessing (ADR 0007 revision R4, question 11, decided
30 November 2026), beside the ``RUN_FOLDER_*`` family (:mod:`.run_folder_errors`) and the run
record (:mod:`.entry_record`), so every brick that reads a run folder takes them from the pin it
already has. The choice codes are named after ADR 0011's settings (question 13):
``ENTRY_SETTING_MISSING`` and ``ENTRY_SETTING_INVALID``.

Each constructor returns an :class:`EntryError`: a ``ValueError`` with ``code``, ``message``
(its ``str()``), ``fix`` and ``subjects``, the four keys of the one JSON object a brick's command
line writes on stderr when it refuses (ADR 0007 "Command line"; :meth:`EntryError.as_json`). A
brick passes it on with the same code and ``str()``, never reworded (ADR 0005 propagation rule);
MorphoCoverage, which pins no MorphoBricks library, copies the texts and tests them against these
constructors in its test environment.

The texts are ADR 0007's, with its revision R2's mapping applied: a "choice" is a "setting", and
the ways to give one are a settings file (Python ``settings=``, ``--settings FILE``) and
``--set <section>.<key>=<value>``; ``<brick> settings -o FILE --run-folder RUN`` writes a file to
fill (the former ``--write-choices``).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .lineage_schema import INSTALL_REPLACED, RECORD_MISSING

SETTING_MISSING = "ENTRY_SETTING_MISSING"
SETTING_INVALID = "ENTRY_SETTING_INVALID"
OUTPUT_PLACE = "ENTRY_OUTPUT_PLACE"
OUTPUT_EXISTS = "ENTRY_OUTPUT_EXISTS"
OUTPUT_INCOMPLETE = "ENTRY_OUTPUT_INCOMPLETE"
IDENTITY_UNCERTAIN = "ENTRY_IDENTITY_UNCERTAIN"
ENTRY_CODES = (
    SETTING_MISSING,
    SETTING_INVALID,
    OUTPUT_PLACE,
    OUTPUT_EXISTS,
    OUTPUT_INCOMPLETE,
    IDENTITY_UNCERTAIN,
)
"""Every code of the family, in the order of ADR 0007's table."""

UNCERTAIN_CODE = "code"
"""ADR 0007 ``ENTRY_IDENTITY_UNCERTAIN`` cases (a)-(c): the installed code."""
UNCERTAIN_RECORD = "record"
"""Case (d): a record of an unknown entry version, or whose own identity is uncertain."""
UNCERTAIN_MOVED = "moved"
"""Case (e): a moved experiment or masks folder whose content was not verified."""
_UNCERTAIN_CASES = (UNCERTAIN_CODE, UNCERTAIN_RECORD, UNCERTAIN_MOVED)
_NOTHING = "Nothing was read or written."


class EntryError(ValueError):
    """A brick's entry refused: the ADR 0007 code, its message, the fix and what it is about.

    Build one with the constructor of its code, never directly, so its text is the ADR's.

    Attributes
    ----------
    code
        One of :data:`ENTRY_CODES`.
    message
        The full text (also ``str()``), starting with ``"<code>: "``.
    fix
        What to do. ``message`` already holds it, so a command prints ``message`` alone in its
        readable text, never ``message`` and then ``fix`` (issue #626); ``fix`` is for the JSON
        object and for a page that shows it in a place of its own.
    subjects
        What the refusal names (setting keys, the output folder, the differing fields), in
        order. A caller adds its own (MorphoFeature: the provider) with :meth:`with_subjects`,
        never by rewording the message.
    """

    def __init__(self, code: str, message: str, fix: str, subjects: Sequence[str] = ()) -> None:
        if code not in ENTRY_CODES:
            raise ValueError(f"{code!r} is not an ENTRY_* code")
        super().__init__(message)
        self.code = code
        self.message = message
        self.fix = fix
        self.subjects = tuple(subjects)

    def __reduce__(self) -> tuple:
        """Pickle with every field, so a worker can raise it to its parent."""
        return (type(self), (self.code, self.message, self.fix, self.subjects))

    def as_json(self) -> dict[str, object]:
        """Return the one JSON object a command line writes on stderr when it refuses."""
        return {
            "code": self.code,
            "message": self.message,
            "fix": self.fix,
            "subjects": list(self.subjects),
        }

    def with_subjects(self, *subjects: str) -> EntryError:
        """Return the same refusal with ``subjects`` added after its own; the text unchanged."""
        return EntryError(self.code, self.message, self.fix, (*self.subjects, *subjects))


def _split_fix(line: str, fix: str, given: Sequence[str]) -> tuple[str, str]:
    """Return ``(problem, its fix)`` of a message line; ``(line, "")`` when it holds no fix.

    An ``ENTRY_*`` message is one line per problem, ``"<code>: <key>: <problem>. <its fix>"``.
    ``fix`` is what is left of the refusal's: the problems' fixes joined with spaces, each once;
    ``given`` are those of the lines before, which this line may repeat.
    """
    for whole in (fix, *given):
        before, found, after = line.partition(whole) if whole else (line, "", "")
        if found:
            return " ".join(filter(None, (before.strip(), after.lstrip(". ")))), whole
    start = line.find(". ")
    while start != -1:
        candidate = line[start + 2 :]
        if candidate and fix.startswith(candidate):
            return line[: start + 1], candidate
        start = line.find(". ", start + 1)
    return line, ""


def refusal_text(refusal: str) -> str:
    """Return a refusal's JSON object as the text a person reads: what is wrong, then the fix.

    A command line prints this text on stderr, then ``refusal`` itself, unchanged, as the last
    line (Spec ADR 0007 "Command line"). The text is ``Refused: <code>``, then each line of the
    message without its ``<code>: ``, each problem's fix on the line after it (``Fix: ...``); a
    fix that the message does not hold comes last. The words are the refusal's own.

    Parameters
    ----------
    refusal
        The JSON object: :func:`.entry_record.entry_error_json`'s, or a command's own with the
        same ``code``, ``message`` and ``fix``.
    """
    data = json.loads(refusal)
    code, fix = data["code"], data["fix"] or ""
    lines, given = [f"Refused: {code}" if code else "Refused."], []
    for line in str(data["message"]).splitlines():
        problem, own = _split_fix(line.removeprefix(f"{code}: ") if code else line, fix, given)
        lines.append(problem)
        if own:
            lines.append(f"Fix: {own}")
            fix = fix.removeprefix(own).lstrip()
            given.append(own)
    if fix and fix not in data["message"]:
        lines.append(f"Fix: {fix}")
    return "\n".join(lines)


@dataclass(frozen=True)
class MissingSetting:
    """One setting a run needs and nobody gave: its key, allowed values and help.

    Attributes
    ----------
    key
        ``<section>.<name>``.
    allowed
        The allowed values as the message shows them (from the folder or the declaration);
        empty when any value of the type is allowed.
    help
        The declaration's one sentence.
    usual
        The usual value as the message shows it, a suggestion for a setting that must be given
        (``must_give``); empty when there is none.
    """

    key: str
    allowed: tuple[str, ...] = ()
    help: str = ""
    usual: str = ""

    def shown(self) -> str:
        """Return ``key (allowed)``, or ``key (help)`` without a list; last the usual value."""
        detail = " | ".join(self.allowed) if self.allowed else self.help
        if self.usual:
            detail = "; ".join(filter(None, (detail.rstrip("."), f"usual value: {self.usual}")))
        return f"{self.key} ({detail})" if detail else self.key


def entry_setting_missing(
    brick: str, missing: Sequence[MissingSetting], *, writes: str | None = None
) -> EntryError:
    """Return ``ENTRY_SETTING_MISSING``: every required setting that no file gives, at once.

    A setting is missing when it has no default (or one that is only its usual value: ``must_give``)
    and no settings file, earlier output, notebook device or single allowed value gives it (ADR 0007
    RE5), or when the file still holds a ``"<CHOOSE: ...>"`` placeholder.

    ``writes`` is the brick's command that writes a settings file to fill, when it is not
    ``<brick> settings -o FILE --run-folder RUN`` (a brick whose input is no run folder; #636).
    """
    if not missing:
        raise ValueError("ENTRY_SETTING_MISSING names at least one setting")
    fix = (
        "Give each once (settings=, --settings FILE, or --set <section>.<key>=<value>; "
        f"{writes or f'{brick} settings -o FILE --run-folder RUN'} writes one to fill)."
    )
    listed = "; ".join(item.shown() for item in missing)
    return EntryError(
        SETTING_MISSING,
        f"{SETTING_MISSING}: {brick} needs {len(missing)} setting(s) you must choose: "
        f"{listed}. {fix} {_NOTHING}",
        fix,
        tuple(item.key for item in missing),
    )


@dataclass(frozen=True)
class InvalidSetting:
    """One problem of a given setting: its key, why, and what to do.

    Build a recorded fact's with :func:`recorded_fact`.
    """

    key: str
    reason: str
    fix: str

    def line(self) -> str:
        """Return the problem's line of ``ENTRY_SETTING_INVALID``."""
        return f"{SETTING_INVALID}: {self.key}: {self.reason}. {self.fix}"


def recorded_fact(key: str, where: str) -> InvalidSetting:
    """Return the problem of a fact the run records (a channel index, ...) given as a setting."""
    return InvalidSetting(
        key,
        f"{key} is read from the run folder ({where}); it is not a setting",
        "Change it in preprocessing and run it again.",
    )


def entry_setting_invalid(problems: Sequence[InvalidSetting]) -> EntryError:
    """Return ``ENTRY_SETTING_INVALID``: one line per problem, every problem at once.

    An unknown name, a value outside the allowed set or of the wrong type, a fact the run
    records, a setting not applicable to this folder, or a structure refusal of the settings
    file (ADR 0011 ``SettingsError``, its message as the reason).
    """
    if not problems:
        raise ValueError("ENTRY_SETTING_INVALID names at least one problem")
    fixes = " ".join(dict.fromkeys(problem.fix for problem in problems))
    return EntryError(
        SETTING_INVALID,
        "\n".join(problem.line() for problem in problems),
        fixes,
        tuple(dict.fromkeys(problem.key for problem in problems)),
    )


def entry_output_place(output: str | Path, what: str, path: str | Path) -> EntryError:
    """Return ``ENTRY_OUTPUT_PLACE``: the output is inside ``what`` (a run, experiment, ...).

    ``what`` names the place: ``"the run folder"``, ``"the experiment folder"``, ``"the masks
    folder"``, ``"another entry output"`` or ``"a file"`` (the output path is a file).
    """
    fix = "Give another --output."
    return EntryError(
        OUTPUT_PLACE,
        f"{OUTPUT_PLACE}: {output} is inside {what} ({path}); an output is written next to the "
        f"run folder. {fix}",
        fix,
        (str(output), str(path)),
    )


def _covered(scope: Mapping) -> str:
    """Return what a recorded ``fov_scope`` covers: ``"4 of 8 images"``, ``"all 8 images"``."""
    count, total = scope["selected"], scope["run_images"]
    images = "image" if total == 1 else "images"
    text = f"all {total} {images}" if count == total else f"{count} of {total} {images}"
    if scope["z_indices"] is not None:
        text += f", Z {', '.join(map(str, scope['z_indices']))}"
    return text


def scope_shown(differences: Sequence[str], old: Mapping | None, new: Mapping | None) -> list[str]:
    """Return the differences as the message shows them: the images covered said in words.

    Every ``resolver.fov_scope`` field becomes one entry, with what each scope covers, its
    ``fov_subset`` mode and its ``scope_digest`` (Spec ADR 0002 AR12, "Identity"). Fields inside
    it differ only when both records have one; other differences are shown as they are.
    """
    inside = [path for path in differences if path.startswith("resolver.fov_scope.")]
    if not inside:
        return list(differences)
    was, now = _covered(old), _covered(new)
    if was == now:
        now += ", not the same ones" if old["fovs"] != new["fovs"] else ", chosen another way"
    words = (
        f"resolver.fov_scope (that output was made from {was}; this request covers {now}; "
        f"fov_subset {old['fov_subset']} then {new['fov_subset']}, "
        f"scope_digest {old['scope_digest']} then {new['scope_digest']})"
    )
    return [words, *(path for path in differences if path not in inside)]


def entry_output_exists(
    output: str | Path, brick: str, differences: Sequence[str], shown: Sequence[str] = ()
) -> EntryError:
    """Return ``ENTRY_OUTPUT_EXISTS``: a complete output of another identity, each field named.

    ``shown`` is how the message names the differences (:func:`scope_shown`), when not as they
    are; the refusal's ``subjects`` are always the fields.
    """
    if not differences:
        raise ValueError("ENTRY_OUTPUT_EXISTS names at least one difference")
    fix = "Give another --output, or remove that folder yourself; an output is never overwritten."
    return EntryError(
        OUTPUT_EXISTS,
        f"{OUTPUT_EXISTS}: {output} already holds a {brick} output computed with other inputs: "
        f"{', '.join(shown or differences)}. {fix}",
        fix,
        (str(output), *differences),
    )


def other_version_text(code: str, output: str | Path, made_with: object, installed: object) -> str:
    """Return the refusal of an output made with another version of preprocessing, for every brick.

    ``made_with`` and ``installed`` are resolver versions: whole numbers that grow.
    """
    known = type(made_with) is int and type(installed) is int
    which = ("an earlier" if made_with < installed else "a later") if known else "another"
    return (
        f"{code}: the output folder {output} was made with {which} version of MorphoBricks "
        f"preprocessing (resolver version {made_with}; the installed one has {installed}), so its "
        "results cannot be reused. Your installation is fine. Give another --output; the folder "
        "was not changed."
    )


def entry_output_incomplete(output: str | Path, brick: str, reason: str) -> EntryError:
    """Return ``ENTRY_OUTPUT_INCOMPLETE``: no readable record, a file that differs, an extra one."""
    fix = "Remove it yourself or give another --output; it is never overwritten or reused."
    return EntryError(
        OUTPUT_INCOMPLETE,
        f"{OUTPUT_INCOMPLETE}: {output} is not a complete {brick} output ({reason}). {fix}",
        fix,
        (str(output),),
    )


def uncertain_code_fix(
    brick: str = "the brick",
    library: tuple[str, str | None, str] | None = None,
    *,
    reason: str = "",
) -> str:
    """Return the fix of ``ENTRY_IDENTITY_UNCERTAIN`` cases (a)-(c): the installed code.

    Parameters
    ----------
    brick
        The brick's distribution name.
    library
        When a library, not the brick, is what is uncertain: its name, installed version and
        why (``"editable install"`` or ``"RECORD missing"``, from
        :func:`.entry_identity.library_identity`).
        The ADR's text names the brick; telling the user to reinstall a brick that is already a
        released install would not help, so the fix names the library instead. Both library
        fixes force the reinstall: pip leaves an installed version that already satisfies the
        pin (an editable one included) as it is.
    reason
        Why the brick's own code is uncertain, as the record says it (``brick["uncertain"]``).
        A brick replaced while Python runs (:data:`.lineage_schema.INSTALL_REPLACED`, #539) is
        installed as it should be: only Python has to be restarted.
    """
    if library is None and reason.endswith(INSTALL_REPLACED):
        return (
            f"{brick} was installed again while Python was running, and Python still uses the "
            "earlier code; the installation itself needs no change. Restart Python (in a "
            "notebook, restart the kernel), then run again. An output written before the restart "
            "is never reused when it was written with this warning: give another --output for it."
        )
    if library is None:
        return (
            f"Install a released {brick} with pip (not editable, with its RECORD file), "
            "or give another --output."
        )
    name, version, why = library
    pinned = f"{name}=={version}" if version else name
    if why == RECORD_MISSING:
        return (
            f"The library {name} {version or ''}".rstrip()
            + " is installed without a RECORD file (conda and setup.py installs write none), "
            f"so its files cannot be identified; {brick} itself needs no change. Reinstall "
            f'{name} with pip (pip install --force-reinstall --no-deps "{pinned}"), or give '
            "another --output."
        )
    return (
        f"The library {name} is an editable install; {brick} itself needs no change. Install a "
        f'released {name} (pip install --force-reinstall --no-deps "{pinned}"), or give '
        "another --output."
    )


def entry_identity_uncertain(
    output: str | Path,
    reason: str,
    case: str,
    brick: str = "the brick",
    *,
    library: tuple[str, str | None, str] | None = None,
) -> EntryError:
    """Return ``ENTRY_IDENTITY_UNCERTAIN``: the output cannot be compared with this run.

    Parameters
    ----------
    output
        The existing output.
    reason
        Why (for example ``"editable install of cellpatcher"``).
    case
        :data:`UNCERTAIN_CODE` (ADR cases (a)-(c)), :data:`UNCERTAIN_RECORD` ((d)) or
        :data:`UNCERTAIN_MOVED` ((e)); it chooses the fix.
    brick
        The brick's distribution name, for case (a)-(c)'s fix.
    library
        For case (a)-(c), the library that is uncertain when the brick itself is not
        (:func:`.entry_identity.uncertain_library`); the fix then names it
        (:func:`uncertain_code_fix`).
    """
    if case not in _UNCERTAIN_CASES:
        raise ValueError(f"{case!r} is not one of {_UNCERTAIN_CASES}")
    fix = {
        UNCERTAIN_CODE: uncertain_code_fix(brick, library, reason=reason),
        UNCERTAIN_RECORD: "Give another --output.",
        UNCERTAIN_MOVED: (
            "Open the run folder with the experiment and masks folders at the location the "
            "output records, or give another --output."
        ),
    }[case]
    return EntryError(
        IDENTITY_UNCERTAIN,
        f"{IDENTITY_UNCERTAIN}: the output {output} cannot be compared with this run ({reason}), "
        f"so it is neither reused nor overwritten. {fix}",
        fix,
        (str(output),),
    )
