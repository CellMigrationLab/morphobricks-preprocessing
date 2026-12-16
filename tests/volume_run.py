"""A run folder that holds Z-stacks, made from a real run of time-lapses (Spec ADR 0010 tests).

No run writes a Z-stack yet, so this renames the ``T`` of some images to ``Z`` everywhere the run
recorded it, and takes their rows out of the histogram and QC tables, as a run that kept them
would have written it. The files are unchanged: their planes, masks and fingerprints are real.
"""

from __future__ import annotations

from dataclasses import replace

from morphobricks_normalization.parquet_io import (
    content_sha256,
    read_with_content_sha256,
    write_plane_histograms,
)

from morphobricks_preprocessing import RunInputs, run_inputs
from morphobricks_preprocessing._io import file_sha256
from morphobricks_preprocessing.description_file import read_description
from morphobricks_preprocessing.fov_identity import checked_images
from morphobricks_preprocessing.image_qc_table import read_image_qc, write_image_qc
from morphobricks_preprocessing.manifest_checks import compute_checks
from morphobricks_preprocessing.manifest_files import file_from_data
from volume_tree import manifest_data, size, write_manifest_data


def as_volumes(out, paths):
    """Record the time-lapses ``paths`` as Z-stacks; at least one other image stays as it is."""
    data = manifest_data(out)
    for found in data["files"]:
        if found["relative_path"] in paths:
            _as_volume(found)
    for mask in data.get("masks", {}).get("files", ()):
        if mask["image"] in paths:
            mask["roles"] = mask["roles"].replace("T", "Z")
    _without_rows(out, paths, data)
    data["z_handling"] = "kept"
    described = read_description(out / "morphobricks.toml")
    entries = [file_from_data(found) for found in data["files"]]
    data["checks"] = compute_checks(checked_images(described, entries))
    write_manifest_data(out, data)


def _as_volume(found):
    """Rename one entry's T to Z, with everything that follows from it."""
    roles = ["Z" if role == "T" else role for role in found["roles"]]
    found.update(roles=roles, z_count=found["t_count"], t_count=1, statistics_rows=0)
    found.update(image_kind="volume", plane_statistics="not_computed_volume")
    size(found, "Z").update(reason="W_AXIS_UNCALIBRATED")


def _without_rows(out, paths, data):
    """Write both tables without the rows of ``paths``, and their digests into ``data``."""
    table, qc = out / "plane_histograms.parquet", out / "image_qc.csv"
    records = read_with_content_sha256(table)[0].records
    kept = [r for r in records if r.source_relative_path not in paths]
    channels = list(dict.fromkeys(c for r in records for c in r.channels))
    write_plane_histograms(kept, table, channel_ids=channels)
    write_image_qc([r for r in read_image_qc(qc) if r.relative_path not in paths], qc)
    data["histogram_table_sha256"] = file_sha256(table)
    data["histogram_table_content_sha256"] = content_sha256(table)
    data["image_qc"]["sha256"] = file_sha256(qc)


def open_volumes(monkeypatch, out):
    """Open a run that holds Z-stacks, as if ``RunInputs.open`` did not refuse it."""
    with monkeypatch.context() as patch:
        patch.setattr(run_inputs, "refuse_volumes", lambda manifest: None)
        return RunInputs.open(out)


def only(inputs, path):
    """Return an opened run as if it held the one image ``path``."""
    files = tuple(e for e in inputs.manifest.files if e.relative_path == path)
    rows = tuple(r for r in inputs._records if r.source_relative_path == path)
    return replace(inputs, manifest=replace(inputs.manifest, files=files), _records=rows)
