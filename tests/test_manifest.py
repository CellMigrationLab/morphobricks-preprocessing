import hashlib
import json
import os
from dataclasses import replace

import numpy as np
import pytest

from described_tree import description_entry
from morphobricks_preprocessing import (
    FileEntry,
    ManifestFormatError,
    RunManifest,
    RunSettings,
    prefill_mapping,
    read_manifest,
    write_manifest,
)
from morphobricks_preprocessing.image_names import position_id
from morphobricks_preprocessing.image_qc_record import image_qc_entry
from morphobricks_preprocessing.manifest import (
    file_entry_for,
    file_sha256,
    package_versions,
    parse_manifest,
)
from morphobricks_preprocessing.manifest_versions import MANIFEST_VERSION
from morphobricks_preprocessing.recorded_sizes import SIZE_ROLES, RecordedSize
from older_manifests import as_version_6
from tiff_tree import write_tiff


def entry(path="cond/rep/a.tif", **kwargs):
    values = {
        "relative_path": path,
        "size": 100,
        "mtime_ns": 1_700_000_000_123_456_789,
        "labels": ("cond", "rep", "single"),
        "axes": "ZYX",
        "plane_count": 1,
        "shape": (1, 6, 8),  # a one-slice Z is a plane image (Spec ADR 0010)
        "roles": ("Z", "Y", "X"),
        "axes_from": "header",
        "position_id": position_id(path),
        "channel_ids": ("DNA",),
        "pixel_sizes": tuple(RecordedSize(role) for role in SIZE_ROLES),  # one per role (#389)
    }
    return FileEntry(**{**values, **kwargs}).with_acquisition()


def manifest(**kwargs):
    values = {
        "experiment_root": "/data/exp",
        "dtype": "uint16",
        "settings": RunSettings(65_536, 2**30, False, ("b.tif", "a.tif", "a.tif")),
        "mapping": prefill_mapping("ZYX"),
        "files": (
            entry(),
            entry("cond/rep/b.tif", channel_names=("DAPI", None), significant_bits=12),
            entry("other/c.tif", labels=("other", "single", "single"), singleton_roles=("C",)),
        ),
        "histogram_table_sha256": "0" * 64,
        "histogram_table_content_sha256": "1" * 64,
        "versions": {"numpy": "2.0"},
        "written_at": "2026-10-17T12:00:00+00:00",
        "experiment_description": description_entry(),
        "consumer_check": {"consumer": None, "available": []},
        "image_qc": image_qc_entry("2" * 64),
        "checks": (),
        "statistics_artifacts": {"state": "computed"},
    }
    return RunManifest(**{**values, **kwargs})


def test_settings_sort_and_deduplicate_exclusions():
    assert RunSettings(10, 20, exclude=("b", "a", "b")).exclude == ("a", "b")


def test_round_trip(tmp_path):
    original = manifest()
    path = write_manifest(original, tmp_path / "run_manifest.json")
    assert read_manifest(path) == original


def test_written_json_is_readable_and_stable(tmp_path):
    path = write_manifest(manifest(), tmp_path / "m.json")
    raw = path.read_bytes()
    assert b"\r\n" not in raw and raw.endswith(b"\n")
    data = json.loads(raw)
    assert data["manifest_version"] == MANIFEST_VERSION and data["schema_version"] == "6"
    assert "csv_sha256" not in data and data["histogram_table_content_sha256"] == "1" * 64
    assert data["axis_mapping"] == {"axes": "ZYX", "roles": ["Z", "Y", "X"]}
    assert data["settings"]["exclude"] == ["a.tif", "b.tif"]
    assert data["labels"] == [
        {
            "folder": "cond/rep",
            "condition": "cond",
            "biological_repeat": "rep",
            "technical_repeat": "single",
        },
        {
            "folder": "other",
            "condition": "other",
            "biological_repeat": "single",
            "technical_repeat": "single",
        },
    ]
    assert data["files"][1]["channel_names"] == ["DAPI", None]
    assert data["files"][1]["significant_bits"] == 12
    # Nanosecond times survive JSON exactly.
    assert data["files"][0]["mtime_ns"] == 1_700_000_000_123_456_789
    assert not list(tmp_path.glob("*.tmp"))


def test_leaves_and_file_lookup():
    m = manifest()
    assert m.leaves == {
        "cond/rep": ("cond", "rep", "single"),
        "other": ("other",) + ("single",) * 2,
    }
    assert m.file("other/c.tif").singleton_roles == ("C",)
    assert m.file("missing.tif") is None


def test_root_level_files_have_root_as_folder():
    m = manifest(files=(entry("a.tif", labels=("single",) * 3),))
    assert m.leaves == {".": ("single", "single", "single")}


@pytest.mark.parametrize(
    "change",
    [
        {"size": 101},
        {"mtime_ns": 1},
        {"axes": "CYX"},
        {"singleton_roles": ("C",)},
        {"labels": ("x", "rep", "single")},
    ],
)
def test_same_source_detects_changes(change):
    assert entry().same_source(entry())
    assert not entry().same_source(entry(**change))


def test_same_source_ignores_informational_fields():
    assert entry().same_source(entry(plane_count=9, channel_names=("A",), significant_bits=12))
    assert entry().same_source(entry(read_in_blocks=True))


def test_read_in_blocks_round_trips_and_is_required(tmp_path):
    original = manifest(files=(entry(read_in_blocks=True), entry("cond/rep/b.tif")))
    path = write_manifest(original, tmp_path / "m.json")
    assert read_manifest(path) == original
    data = json.loads(path.read_bytes())
    assert [f["read_in_blocks"] for f in data["files"]] == [True, False]
    del data["files"][0]["read_in_blocks"]  # always written: never defaulted when absent
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestFormatError, match="read_in_blocks"):
        read_manifest(path)


def test_position_id_round_trips(tmp_path):
    original = manifest(files=(entry(position_id="a"), entry("cond/rep/b.tif", position_id="b")))
    path = write_manifest(original, tmp_path / "m.json")
    assert read_manifest(path) == original
    data = json.loads(path.read_bytes())
    assert [f["position_id"] for f in data["files"]] == ["a", "b"]


def test_image_type_round_trips_and_is_none_when_absent(tmp_path):
    original = manifest(image_type="rgb", channels_from_rgb_samples=True)
    path = write_manifest(original, tmp_path / "m.json")
    assert read_manifest(path) == original
    data = json.loads(path.read_bytes())
    assert (data["image_type"], data["channels_from_rgb_samples"]) == ("rgb", True)
    assert data["manifest_version"] == MANIFEST_VERSION
    as_version_6(data)  # version 7 always records them
    del data["image_type"], data["channels_from_rgb_samples"]  # written before P4
    path.write_text(json.dumps(data), encoding="utf-8")
    read = read_manifest(path)
    assert read.image_type is None and read.channels_from_rgb_samples is None


def test_intensity_check_limits_round_trip_and_are_none_when_absent(tmp_path):
    from morphobricks_normalization.checks import IntensityCheckSettings

    limits = IntensityCheckSettings(outlier_limit=4.5, saturation_limit=0.02, min_images=3)
    path = write_manifest(manifest(intensity_checks=limits), tmp_path / "m.json")
    assert read_manifest(path).intensity_checks == limits
    data = json.loads(path.read_bytes())
    assert data["intensity_checks"]["outlier_limit"] == 4.5
    assert "library_version" in data["intensity_checks"]
    as_version_6(data)  # version 7 always records them
    del data["intensity_checks"]  # written before P5
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_manifest(path).intensity_checks is None


def test_histogram_settings_and_narrow_ranges_round_trip(tmp_path):
    import numpy as np
    from morphobricks_normalization.ranges import HistogramSettings, RangeCheck

    from morphobricks_preprocessing.manifest import NarrowRange

    settings = RunSettings(
        4096, 2**30, histogram=HistogramSettings("robust", (0.1, 99.9), min_central_bins=50)
    )
    check = RangeCheck(
        histogram_range="minmax",
        central_percentiles=(1.0, 99.8),
        central_bins=np.int64(1),
        robust_quantiles=(0.01, 99.99),
        robust_limits=(np.float32(61.5), np.float32(140.25)),
        outside_robust_count=np.int64(2),
        robust_central_bins=6971,
        min_central_bins=100,
    )
    narrow = (NarrowRange("cond/rep/a.tif", "cond/rep/a.tif::z=0,t=0", "DNA", check),)
    path = write_manifest(manifest(settings=settings, narrow_ranges=narrow), tmp_path / "m.json")
    read = read_manifest(path)
    assert read.settings.histogram == settings.histogram and read.narrow_ranges == narrow
    data = json.loads(path.read_bytes())
    assert data["settings"]["histogram"]["histogram_range"] == "robust"
    assert data["narrow_histogram_ranges"][0]["robust_limits"] == [61.5, 140.25]
    del data["settings"]["histogram"]  # always written: never the default when absent
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestFormatError, match="histogram"):
        read_manifest(path)


def test_file_entry_for_reads_size_and_time(tmp_path):
    path = write_tiff(tmp_path / "a.tif")
    found = file_entry_for(tmp_path, "a.tif", ("single",) * 3, prefill_mapping("YX"))
    stat = os.stat(path)
    assert (found.size, found.mtime_ns, found.axes) == (stat.st_size, stat.st_mtime_ns, "YX")
    assert found.position_id == "a"


def test_file_sha256(tmp_path):
    path = tmp_path / "x.bin"
    path.write_bytes(b"abc" * 1_000_000)
    assert file_sha256(path) == hashlib.sha256(b"abc" * 1_000_000).hexdigest()


def test_package_versions():
    versions = package_versions()
    assert set(versions) == {
        "morphobricks-preprocessing",
        "morphobricks-normalization",
        "pyarrow",  # writes the Parquet table: recorded (Spec ADR 0008), never compared
        "numpy",
        "tifffile",
        "python",
    }
    assert all(versions.values())


@pytest.mark.parametrize(
    "content",
    ["", "{not json", "[1, 2]", '{"manifest_version": "1"}', '{"manifest_version": "99"}'],
    ids=["empty", "invalid", "list", "incomplete", "future-version"],
)
def test_malformed_manifests_are_refused(tmp_path, content):
    path = tmp_path / "m.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ManifestFormatError):
        read_manifest(path)


def _parse(raw):
    return parse_manifest(raw, "m.json")


def test_a_malformed_manifest_with_crlf_reports_the_position_of_its_lf_text():
    """#497: CR LF is one newline character in the position, as when ``read_text`` decoded it."""
    with pytest.raises(ManifestFormatError) as crlf:
        _parse(b'{\r\n"a": x}')
    with pytest.raises(ManifestFormatError) as lf:
        _parse(b'{\n"a": x}')
    assert str(crlf.value) == str(lf.value)
    assert "line 2 column 6 (char 7)" in str(crlf.value)  # the raw bytes would say char 8
    with pytest.raises(ManifestFormatError, match=r"line 2 column 6 \(char 7\)"):
        _parse(b'{\r"a": x}')  # a lone CR is a newline too


def test_a_manifest_with_crlf_is_accepted_as_it_is_and_hashes_its_own_bytes(tmp_path):
    path = tmp_path / "m.json"
    write_manifest(manifest(), path)
    lf = path.read_bytes()
    crlf = lf.replace(b"\n", b"\r\n")
    assert crlf != lf and b"\r\n" in crlf
    assert _parse(crlf) == _parse(lf)
    path.write_bytes(crlf)
    assert file_sha256(path) == hashlib.sha256(crlf).hexdigest()  # the bytes are not normalised


def test_a_manifest_that_is_not_utf8_is_refused():
    with pytest.raises(ManifestFormatError, match="is not a valid manifest: .*utf-8"):
        _parse(b'{"manifest_version": "\xff\xfe"}')


def test_a_manifest_with_a_utf8_byte_order_mark_is_refused():
    with pytest.raises(ManifestFormatError, match="Unexpected UTF-8 BOM"):
        _parse(b"\xef\xbb\xbf" + json.dumps(manifest().to_dict()).encode("utf-8"))


def test_bad_role_in_manifest_is_refused():
    data = manifest().to_dict()
    data["axis_mapping"]["roles"] = ["W", "Y", "X"]
    with pytest.raises(ManifestFormatError):
        RunManifest.from_dict(data)


# Data-flow audit, issue #39 -----------------------------------------------------------


@pytest.mark.parametrize(
    ("where", "key"),
    [
        ("settings", "missing_as_singleton"),
        ("file", "read_in_blocks"),
        ("file", "channel_names_trimmed"),
        ("top", "channels_from_rgb_samples"),
    ],
)
@pytest.mark.parametrize("value", ["false", "true", 0, 1])
def test_flags_must_be_json_booleans(where, key, value):
    data = manifest(channels_from_rgb_samples=False).to_dict()
    target = {"settings": data["settings"], "file": data["files"][0], "top": data}[where]
    target[key] = value  # "false" was read as True with bool()
    with pytest.raises(ManifestFormatError, match="expected true or false"):
        RunManifest.from_dict(data)


def _with_flag(key, value):
    if key in ("read_in_blocks", "channel_names_trimmed"):
        return manifest(files=(entry(**{key: value}),))
    if key == "channels_from_rgb_samples":
        return manifest(channels_from_rgb_samples=value)
    return manifest(settings=replace(RunSettings(65_536, 2**30, False, ()), **{key: value}))


@pytest.mark.parametrize(
    "key",
    [
        "missing_as_singleton",
        "read_in_blocks",
        "channel_names_trimmed",
        "channels_from_rgb_samples",
    ],
)
@pytest.mark.parametrize("value", ["false", 0, 1, np.bool_(True)])
def test_the_writer_refuses_flags_that_are_not_booleans(tmp_path, key, value):
    # Review of #44: the writer is as strict as the reader. It used to write "false" or 0
    # as given, leaving a manifest the reader refuses (or that bool() turned around).
    path = tmp_path / "m.json"
    with pytest.raises(ValueError, match=f"expected true or false for {key}"):
        write_manifest(_with_flag(key, value), path)
    assert not path.exists()


def test_the_writer_keeps_null_for_an_unknown_rgb_flag(tmp_path):
    path = write_manifest(manifest(channels_from_rgb_samples=None), tmp_path / "m.json")
    assert json.loads(path.read_bytes())["channels_from_rgb_samples"] is None


def test_each_files_axis_roles_round_trip_and_are_required(tmp_path):
    original = manifest(
        files=(
            entry(roles=("Z", "Y", "X")),
            entry("cond/rep/b.zarr", axes="CYX", roles=(None,) * 3),
        )
    )
    path = write_manifest(original, tmp_path / "m.json")
    assert read_manifest(path) == original
    data = json.loads(path.read_bytes())
    assert [f["roles"] for f in data["files"]] == [["Z", "Y", "X"], [None, None, None]]
    del data["files"][0]["roles"]
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestFormatError, match="has no roles or axes_from"):
        read_manifest(path)  # required
    data["files"][0]["roles"] = ["Z", "Y", "X"]
    data["files"][1]["roles"] = ["Z", "Y"]  # not one role per axis
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestFormatError):
        read_manifest(path)


def test_file_entry_for_records_the_files_own_roles(tmp_path):
    write_tiff(tmp_path / "a.tif")
    mapping = prefill_mapping("ZYX").with_role(0, None)
    assert file_entry_for(tmp_path, "a.tif", ("c", "b", "t"), mapping).roles == (None, "Y", "X")


@pytest.mark.parametrize(
    "where, key",
    [
        ("settings", "histogram"),
        ("settings", "verify_content"),
        ("file", "singleton_roles"),
        ("file", "channel_names"),
        ("file", "significant_bits"),
        ("file", "channel_names_trimmed"),
        ("file", "pixel_sizes"),
    ],
)
def test_a_missing_always_written_key_is_refused_naming_it_and_the_fix(tmp_path, where, key):
    # PP-05: nothing is defaulted; the refusal names the key and the fix, not a bare KeyError.
    path = write_manifest(manifest(), tmp_path / "m.json")
    data = json.loads(path.read_bytes())
    del (data["settings"] if where == "settings" else data["files"][0])[key]
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestFormatError) as refused:
        read_manifest(path)
    message = str(refused.value)
    assert f"has no {key!r}" in message
    assert "Run preprocessing again" in message
