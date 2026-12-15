"""Consumer manifests for the tests of Spec ADR 0009: files, bundles and installed packages.

:func:`manifest_text` writes a ``morphobricks_consumer.toml`` (every rule permissive unless
given); :func:`install_package` lays out a wheel-installed consumer package in a ``site`` folder
(its ``*.dist-info`` with ``METADATA``, ``entry_points.txt`` and ``RECORD``), as an installer
would, so discovery finds it with ``sys.path`` or ``path_entries`` pointing there.
:func:`install_provider` installs a snapshot member (a plug-in with its member file) and
:func:`snapshot_text` writes the ``[snapshot]`` table that lists such members.
"""

from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

GROUP = "morphofeature.providers"
MEMBER_FILE = "morphofeature_provider.json"

PERMISSIVE = {
    "multichannel_support": True,
    "rgb_support": True,
    "time_support": True,
    "volume_support": '"none"',
    "mixed_volume_support": False,
    "requires_calibration": "[]",
}


def _value(value: object) -> str:
    """Return a TOML value: booleans in lower case, text already quoted by the caller."""
    if value is True or value is False:
        return str(value).lower()
    return str(value)


def manifest_text(consumer: str = "toolx", display_name: str = "Tool X", **rules: object) -> str:
    """Return a consumer manifest's text; ``rules`` override the permissive ``[dimensions]``."""
    dimensions = {**PERMISSIVE, **rules}
    lines = [
        'schema = "morphobricks-consumer"',
        "schema_version = 1",
        f'consumer = "{consumer}"',
        f'display_name = "{display_name}"',
        "",
        "[dimensions]",
        *(f"{key} = {_value(value)}" for key, value in dimensions.items() if value is not None),
    ]
    return "\n".join(lines) + "\n"


def write_bundle(folder: Path, text: str, name: str = "bundle.toml") -> Path:
    """Write a bundled manifest; return its path."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(text.encode("utf-8"))
    return path


def install_package(
    site: Path,
    text: str,
    *,
    distribution: str = "tool_x",
    version: str = "1.0",
    package: str = "toolx",
    consumer: str = "toolx",
    record: bool = True,
    hashes: bool = False,
) -> Path:
    """Install a consumer package into ``site`` as a wheel would; return the manifest's path.

    ``hashes``: the ``RECORD`` rows carry each file's ``sha256`` and size, as a wheel's do.
    """
    folder = site / package
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "__init__.py").write_text("", encoding="utf-8")
    manifest = folder / "morphobricks_consumer.toml"
    manifest.write_bytes(text.encode("utf-8"))
    info = site / f"{distribution}-{version}.dist-info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {distribution}\nVersion: {version}\n\n", encoding="utf-8"
    )
    (info / "entry_points.txt").write_text(
        f"[morphobricks.consumers]\n{consumer} = {package}\n", encoding="utf-8"
    )
    if record:
        files = [f"{package}/__init__.py", f"{package}/morphobricks_consumer.toml"]
        rows = [record_row(site, path) if hashes else f"{path},," for path in files]
        rows.append(f"{info.name}/RECORD,,")
        (info / "RECORD").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return manifest


def record_row(site: Path, relative: str) -> str:
    """Return a ``RECORD`` row with the file's ``sha256`` (urlsafe base64) and size."""
    data = (site / relative).read_bytes()
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return f"{relative},sha256={digest},{len(data)}"


def install_provider(
    site: Path,
    name: str = "objects",
    *,
    distribution: str = "objects_provider",
    version: str = "0.9.1",
    package: str = "objectsprov",
    value: str | None = None,
    content: bytes = b'{"rgb_support": true}\n',
    group: str = GROUP,
) -> dict[str, str]:
    """Install a snapshot member as a wheel would; return its ``[[snapshot.members]]`` table."""
    folder = site / package
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "__init__.py").write_text("", encoding="utf-8")
    (folder / MEMBER_FILE).write_bytes(content)
    info = site / f"{distribution}-{version}.dist-info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {distribution}\nVersion: {version}\n\n", encoding="utf-8"
    )
    value = value or f"{package}.provider:create_provider"
    (info / "entry_points.txt").write_text(f"[{group}]\n{name} = {value}\n", encoding="utf-8")
    rows = [
        record_row(site, f"{package}/{MEMBER_FILE}"),
        record_row(site, f"{package}/__init__.py"),
    ]
    (info / "RECORD").write_text(
        "\n".join([*rows, f"{info.name}/RECORD,,"]) + "\n", encoding="utf-8"
    )
    return {
        "name": name,
        "distribution": re.sub(r"[-_.]+", "-", distribution).lower(),
        "version": version,
        "value": value,
        "file_sha256": hashlib.sha256(content).hexdigest(),
    }


def snapshot_text(members: list[dict[str, str]], group: str = GROUP) -> str:
    """Return a ``[snapshot]`` table deriving ``rgb_support`` from ``members``."""
    lines = [
        "",
        "[snapshot]",
        f'entry_point_group = "{group}"',
        f'member_file = "{MEMBER_FILE}"',
        'derives = ["rgb_support"]',
        "members = []" if not members else "",
    ]
    for member in members:
        lines += ["", "[[snapshot.members]]"]
        lines += [f'{key} = "{value}"' for key, value in member.items()]
    return "\n".join(lines) + "\n"
