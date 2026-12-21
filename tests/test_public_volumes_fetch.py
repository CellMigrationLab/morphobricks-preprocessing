"""``tools/public_volumes.py``: the pinned public Z-stacks are fetched, checked and unpacked.

Or the run stops. No network: the downloads are ``file:`` URLs of files written here. The pins
themselves are checked for form
(Z-stack plan step Z7: URLs, sizes and SHA-256 pinned in the repository).
"""

from __future__ import annotations

import hashlib
import re
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import public_volumes as pv  # noqa: E402


def _pinned(path: Path, name: str | None = None, unpack: bool = False) -> pv.PinnedFile:
    data = path.read_bytes()
    return pv.PinnedFile(
        name or path.name, path.as_uri(), len(data), hashlib.sha256(data).hexdigest(), unpack
    )


def _source(tmp_path: Path, name: str = "a.tif", data: bytes = b"stack" * 100) -> Path:
    folder = tmp_path / "source"
    folder.mkdir(exist_ok=True)
    (folder / name).write_bytes(data)
    return folder / name


def test_every_pin_is_an_https_url_with_a_size_and_a_sha256():
    assert {d.id for d in pv.DATASETS} == {"idr0062a_6001240", "bbbc050", "ome_tubhiswt_4d"}
    for dataset in pv.DATASETS:
        assert dataset.licence.startswith("CC BY") and dataset.source.startswith("https://")
        assert len({f.name for f in dataset.files}) == len(dataset.files)
        for pinned in dataset.files:
            assert pinned.url.startswith("https://") and pinned.url.endswith("/" + pinned.name)
            assert pinned.size > 0 and re.fullmatch(r"[0-9a-f]{64}", pinned.sha256)
            assert pinned.unpack == pinned.name.endswith(".zip")


def test_bbbc050_z_is_the_group_s_not_one_value_for_the_archive():
    assert pv.BBBC050_Z_UM == {"train": 1.75, "test": 2.0}
    assert pv.bbbc050_z_um("Images/Images/train/Images/Emb1_t001.tif") == 1.75
    assert pv.bbbc050_z_um("GroundTruth/GroundTruth/test/GroundTruth_QCANet/Emb1_t001.tif") == 2.0
    # a cache folder called "test" above the archive's own group folder does not decide
    assert pv.bbbc050_z_um("/home/test/cache/bbbc050/Images/Images/train/Images/a.tif") == 1.75
    with pytest.raises(ValueError, match="BBBC050 group"):
        pv.bbbc050_z_um("/cache/bbbc050/Images/Images/other/a.tif")


def test_a_download_is_kept_when_its_size_and_digest_are_the_pinned_ones(tmp_path):
    source = _source(tmp_path)
    pinned = _pinned(source)
    got = pv.download(pinned, tmp_path / "cache")
    assert got.read_bytes() == source.read_bytes() and not list((tmp_path / "cache").glob("*.part"))


@pytest.mark.parametrize("change", ["sha256", "size"])
def test_a_download_that_is_not_the_pinned_file_stops_the_run_and_keeps_nothing(tmp_path, change):
    pinned = _pinned(_source(tmp_path))
    wrong = (
        replace(pinned, sha256="0" * 64)
        if change == "sha256"
        else replace(pinned, size=pinned.size + 1)
    )
    with pytest.raises(pv.FetchError, match="Nothing was kept") as caught:
        pv.download(wrong, tmp_path / "cache")
    assert pinned.url in str(caught.value) and (
        "SHA-256" if change == "sha256" else "bytes"
    ) in str(caught.value)
    assert not any((tmp_path / "cache").iterdir())


def test_a_failed_download_stops_the_run_and_keeps_nothing(tmp_path):
    pinned = pv.PinnedFile("gone.tif", (tmp_path / "gone.tif").as_uri(), 1, "0" * 64)
    with pytest.raises(pv.FetchError, match="the download failed"):
        pv.download(pinned, tmp_path / "cache")
    assert not any((tmp_path / "cache").iterdir())


def test_a_cached_file_is_checked_again_never_trusted(tmp_path):
    source = _source(tmp_path)
    pinned = _pinned(source)
    cache = tmp_path / "cache"
    cached = pv.download(pinned, cache / "d")
    source.unlink()  # a second fetch does not download
    assert pv.download(pinned, cache / "d") == cached
    cached.write_bytes(b"x" * pinned.size)  # same size, other content
    with pytest.raises(pv.FetchError, match="SHA-256"):
        pv.download(pinned, cache / "d")
    dataset = pv.Dataset("d", "t", "https://x", "CC BY 4.0", (pinned,), "")
    assert "SHA-256" in pv.verify(dataset, cache)[0]
    assert pv.verify(replace(dataset, id="other"), cache) == [
        f"{cache / 'other' / 'a.tif'}: missing"
    ]


def _zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return path


def test_an_archive_is_unpacked_afresh_on_every_fetch_never_trusted(tmp_path):
    archive = _zip(tmp_path / "Images.zip", {"Images/a.tif": b"a", "Images/sub/b.tif": b"b"})
    dataset = pv.Dataset("set", "t", "https://x", "CC BY 3.0", (_pinned(archive, unpack=True),), "")
    folder = pv.fetch(dataset, tmp_path / "cache")
    unpacked = folder / "Images"
    assert (unpacked / "Images" / "sub" / "b.tif").read_bytes() == b"b"
    # Edit, remove and add members after the first fetch: the next fetch restores the archive.
    (unpacked / "Images" / "a.tif").write_bytes(b"changed")
    (unpacked / "Images" / "sub" / "b.tif").unlink()
    (unpacked / "Images" / "extra.tif").write_bytes(b"x")
    pv.fetch(dataset, tmp_path / "cache")
    assert (unpacked / "Images" / "a.tif").read_bytes() == b"a"
    assert (unpacked / "Images" / "sub" / "b.tif").read_bytes() == b"b"
    assert sorted(p.relative_to(unpacked).as_posix() for p in unpacked.rglob("*")) == [
        "Images",
        "Images/a.tif",
        "Images/sub",
        "Images/sub/b.tif",
    ]


def test_a_refused_archive_leaves_no_earlier_unpacked_folder(tmp_path):
    good = _zip(tmp_path / "Images.zip", {"a.tif": b"a"})
    pv.unpack(good)
    assert (tmp_path / "Images" / "a.tif").is_file()
    bad = _zip(tmp_path / "Images.zip", {"a.tif": b"a", "../escape.tif": b"b"})
    with pytest.raises(pv.FetchError, match="outside its folder"):
        pv.unpack(bad)
    assert not (tmp_path / "Images").exists()


def test_an_archive_that_fails_its_crc_leaves_no_partial_folder(tmp_path):
    # The first member is written before the second fails its CRC: the staging folder goes.
    archive = _zip(tmp_path / "Images.zip", {"a.tif": b"a" * 64, "b.tif": b"B" * 64})
    archive.write_bytes(archive.read_bytes().replace(b"B" * 64, b"C" * 64))
    with pytest.raises(zipfile.BadZipFile, match="CRC"):
        pv.unpack(archive)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Images.zip"]


@pytest.mark.parametrize("name", ["../escape.tif", "/abs.tif", "a/../../escape.tif"])
def test_an_archive_member_outside_its_folder_is_refused_and_nothing_is_unpacked(tmp_path, name):
    archive = _zip(tmp_path / "bad.zip", {"ok.tif": b"a", name: b"b"})
    with pytest.raises(pv.FetchError, match="outside its folder"):
        pv.unpack(archive)
    assert not (tmp_path / "bad").exists() and not (tmp_path / "escape.tif").exists()


def test_the_command_fails_on_a_damaged_cache_and_names_the_dataset(tmp_path, capsys, monkeypatch):
    source = _source(tmp_path)
    dataset = pv.Dataset("only", "t", "https://x", "CC BY 4.0", (_pinned(source),), "")
    monkeypatch.setattr(pv, "DATASETS", (dataset,))
    monkeypatch.setattr(pv, "BY_ID", {"only": dataset})
    monkeypatch.setenv(pv.ENVIRONMENT, str(tmp_path / "cache"))
    assert pv.main(["fetch"]) == 0 and pv.main(["verify", "only"]) == 0
    (tmp_path / "cache" / "only" / "a.tif").write_bytes(b"damaged")
    assert pv.main(["verify"]) == 1 and pv.main(["fetch"]) == 1
    assert "only:" in capsys.readouterr().err
    with pytest.raises(SystemExit, match="unknown dataset"):
        pv.main(["fetch", "nope"])
