"""Consumer manifests for the tests of Spec ADR 0009: files, bundles and installed packages.

:func:`manifest_text` writes a ``morphobricks_consumer.toml`` (every rule permissive unless
given); :func:`install_package` lays out a wheel-installed consumer package in a ``site`` folder
(its ``*.dist-info`` with ``METADATA``, ``entry_points.txt`` and ``RECORD``), as an installer
would, so discovery finds it with ``sys.path`` or ``path_entries`` pointing there.
"""

from __future__ import annotations

from pathlib import Path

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
) -> Path:
    """Install a consumer package into ``site`` as a wheel would; return the manifest's path."""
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
        rows = [
            f"{package}/__init__.py,,",
            f"{package}/morphobricks_consumer.toml,,",
            f"{info.name}/RECORD,,",
        ]
        (info / "RECORD").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return manifest
