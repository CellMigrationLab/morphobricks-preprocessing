"""The command line's consumer options of ``describe`` and ``run`` (Spec ADR 0009, CM2, O7).

- ``--consumer ID``: check the description or the run for this consumer (matched exactly);
- ``--no-consumer``: the explicit *No consumer check*;
- ``--consumer-manifest ID=PATH`` (repeatable): a manifest a LabConstrictor app bundles.

``--consumer`` and ``--no-consumer`` are mutually exclusive, and ``--consumer`` given twice is a
usage error: exit status 2, nothing read or written, never resolved by order. Without either,
nothing is checked (owner answer O1), so existing scripts behave as before. The pick is never
taken from an earlier run and is not a settings key.
"""

from __future__ import annotations

import argparse


class _Once(argparse.Action):
    """Store an option's value, refusing the option given twice (a usage error)."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> None:
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"{option_string} is given once: name one consumer")
        setattr(namespace, self.dest, values)


def _bundle(text: str) -> tuple[str, str]:
    """Return one ``--consumer-manifest ID=PATH`` as ``(ID, PATH)``."""
    consumer, equals, path = text.partition("=")
    if not equals or not consumer or not path:
        raise argparse.ArgumentTypeError(f"give ID=PATH (the consumer ID, then the file): {text!r}")
    return consumer, path


def add_consumer_options(parser: argparse.ArgumentParser) -> None:
    """Add ``--consumer``, ``--no-consumer`` and ``--consumer-manifest`` to a command."""
    pick = parser.add_mutually_exclusive_group()
    pick.add_argument(
        "--consumer",
        metavar="ID",
        action=_Once,
        help="check the images against this consumer's manifest (the next app, for example "
        "morphoobjects) and refuse early, naming the consumer, what it does not accept; "
        "matched exactly. Without it nothing is checked",
    )
    pick.add_argument(
        "--no-consumer",
        action="store_true",
        help="no consumer check (the default, stated explicitly)",
    )
    parser.add_argument(
        "--consumer-manifest",
        metavar="ID=PATH",
        action="append",
        type=_bundle,
        default=[],
        help="a consumer manifest an app bundles, with the consumer ID it is for (repeatable); "
        "a bundled copy must be byte-identical to an installed package's",
    )


def consumer_keywords(args: argparse.Namespace) -> dict[str, object]:
    """Return the Python keywords of the consumer options (``preprocess_dataset``'s)."""
    return {
        "consumer": getattr(args, "consumer", None),
        "consumer_manifests": list(getattr(args, "consumer_manifest", []) or []),
        "no_consumer": bool(getattr(args, "no_consumer", False)),
    }


def consumer_options_given(args: argparse.Namespace) -> list[str]:
    """Return the consumer options given, as the command line spells them."""
    found = consumer_keywords(args)
    given = ["--consumer"] if found["consumer"] is not None else []
    given += ["--no-consumer"] if found["no_consumer"] else []
    given += ["--consumer-manifest"] if found["consumer_manifests"] else []
    return given


__all__ = [
    "add_consumer_options",
    "consumer_keywords",
    "consumer_options_given",
]
