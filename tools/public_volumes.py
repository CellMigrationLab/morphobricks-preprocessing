#!/usr/bin/env python3
"""Fetch the public Z-stack test data, each file checked against its pinned size and SHA-256.

The Z-stack plan (MorphoFeature ``docs/restart/PLAN-2026-12-17-ZSTACKS.md`` section 8, step Z7;
owner approval of 19 December 2026) tests volumes on three public datasets. Nothing of them is
committed to git: local CI keeps small synthetic volumes, and the tests that need the real data
(``tests/test_public_volumes.py``, run in Colab or on a workstation) download it with this script
into a cache folder.

    python tools/public_volumes.py list
    python tools/public_volumes.py fetch [--cache DIR] [ID ...]    # download, check, unpack
    python tools/public_volumes.py verify [--cache DIR] [ID ...]   # check, no download

The cache is ``--cache``, else ``$MORPHOBRICKS_PUBLIC_VOLUMES``, else
``~/.cache/morphobricks/public_volumes``; each dataset has its own folder ``<cache>/<id>``. A file
already there is checked again, never trusted. A download is written to ``<name>.part`` and kept
only when its size and SHA-256 are the pinned ones; otherwise the run stops with
:class:`FetchError`, naming the URL, what was expected and what came, and nothing is kept. A zip
archive is unpacked into ``<cache>/<id>/<archive name without .zip>`` once checked, refusing any
member outside it. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import urllib.request
import zipfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

ENVIRONMENT = "MORPHOBRICKS_PUBLIC_VOLUMES"
"""The environment variable naming the cache folder (also what turns the public-data tests on)."""
DEFAULT_CACHE = Path.home() / ".cache" / "morphobricks" / "public_volumes"
CHUNK = 1 << 20
TIMEOUT = 120
"""Seconds without data before a download is abandoned."""
UNPACKED = ".unpacked"
"""The marker written in an unpacked folder, holding the archive's SHA-256."""


class FetchError(RuntimeError):
    """A file that is not the pinned one, or an unsafe archive: the run stops."""


@dataclass(frozen=True)
class PinnedFile:
    """One file of a dataset: where it is downloaded from, and its pinned size and SHA-256."""

    name: str
    url: str
    size: int
    sha256: str
    unpack: bool = False


@dataclass(frozen=True)
class Dataset:
    """A public dataset: its files and what it is used for."""

    id: str
    title: str
    source: str
    licence: str
    files: tuple[PinnedFile, ...]
    tests: str
    notes: str = ""


_IDR = (
    "https://ftp.ebi.ac.uk/pub/databases/IDR/idr0062-blin-nuclearsegmentation/"
    "20190429-ftp/Blastocysts"
)
_BBBC = "https://data.broadinstitute.org/bbbc/BBBC050"

DATASETS = (
    Dataset(
        id="idr0062a_6001240",
        title="IDR idr0062A image 6001240 (B1_C1.tif): mouse blastocyst nuclei, NesSys "
        "(Blin et al. 2019)",
        source="https://idr.openmicroscopy.org/webclient/?show=image-6001240",
        licence="CC BY 4.0 (IDR study idr0062)",
        files=(
            PinnedFile(
                "B1_C1.tif",
                f"{_IDR}/B1_C1.tif",
                70834403,
                "511aa00f30248d3d73dd01057fd94efb58a5267c1b7f68b7e28089587269c9c6",
            ),
            PinnedFile(
                "B1_C1_Manual.tif",
                f"{_IDR}/B1_C1_Manual.tif",
                70396211,
                "3175bcd67fd9dfb1e226897307c33720622ca5a76a84b72851a6c2abd19f1d98",
            ),
        ),
        tests="a two-channel confocal Z-stack (Z 236, 275 x 271, X/Y 0.3604 µm, Z 0.5002 µm) "
        "and its "
        "manual 3-D nuclear labels: TIFF volumes, header calibration, a 3-D mask",
        notes="The study's original files from the EBI FTP (their SHA-1 equal the study's "
        "SHASUMS). The OME-Zarr copy "
        "(https://uk1s3.embassy.ebi.ac.uk/idr/zarr/v0.4/idr0062A/6001240.zarr) is not "
        "pinned: its host refused connections from the machine these pins were made on.",
    ),
    Dataset(
        id="bbbc050",
        title="BBBC050: nuclei of mouse embryos, 3-D time series with 3-D label masks "
        "(Tokuoka et al. 2020)",
        source="https://bbbc.broadinstitute.org/BBBC050",
        licence="CC BY 3.0",
        files=(
            PinnedFile(
                "Images.zip",
                f"{_BBBC}/Images.zip",
                134087127,
                "29f100abbfebfb1986b8e87eac091e86d8ec27cd8194f9a1c02c805e76b6dcd8",
                unpack=True,
            ),
            PinnedFile(
                "GroundTruth.zip",
                f"{_BBBC}/GroundTruth.zip",
                2103460,
                "1f19b308730dccf217c4d4dcf5745ad0fcde4eeb9f9c9306b2c8abd1fe73e5d1",
                unpack=True,
            ),
        ),
        tests="TIFF volumes without a Z step in the files (0.8 x 0.8 x 1.75 µm for the training "
        "group and 0.8 x 0.8 x 2.0 µm for the test group, on the page only), 3-D label "
        "masks: an unknown Z step, then calibration.csv",
        notes="The Z step differs by group (see BBBC050_Z_UM, bbbc050_z_um): the archives keep "
        "the groups in their train/ and test/ folders.",
    ),
    Dataset(
        id="ome_tubhiswt_4d",
        title="OME sample tubhiswt-4D: 512 x 512, Z 10, C 2, T 43, a multi-file OME-TIFF set",
        source="https://downloads.openmicroscopy.org/images/OME-TIFF/2016-06/",
        licence="CC BY 4.0 (OME sample data)",
        files=(
            PinnedFile(
                "tubhiswt-4D.zip",
                "https://downloads.openmicroscopy.org/images/OME-TIFF/2016-06/tubhiswt-4D.zip",
                108469270,
                "5302ba69f9ab99743b92b2338f9e46743b71ba3c33a65efc55efc25e1414073c",
                unpack=True,
            ),
        ),
        tests="a linked OME-TIFF set (one file per channel and time point), and one file "
        "alone with Z",
    ),
)
BY_ID = {dataset.id: dataset for dataset in DATASETS}


BBBC050_Z_UM = {"train": 1.75, "test": 2.0}
"""BBBC050's Z step in µm by group, as the dataset page states it (X and Y are 0.8 µm in both)."""


def bbbc050_z_um(path: str | os.PathLike) -> float:
    """Return the Z step (µm) of a BBBC050 image or label file, by the group folder it is in.

    The archives unpack to ``Images/Images/<group>/Images`` and
    ``GroundTruth/GroundTruth/<group>/...`` with ``<group>`` ``train`` or ``test``; the last such
    folder in the path is the group (a cache folder above may be called ``test``). A path in
    neither group raises :class:`ValueError`: no Z step is assumed.
    """
    groups = [part for part in Path(path).parts if part in BBBC050_Z_UM]
    if not groups:
        raise ValueError(f"{path}: not in a BBBC050 group folder {sorted(BBBC050_Z_UM)}")
    return BBBC050_Z_UM[groups[-1]]


def cache_folder(given: str | os.PathLike | None = None) -> Path:
    """Return the cache: ``given``, else ``$MORPHOBRICKS_PUBLIC_VOLUMES``, else the default."""
    found = given if given is not None else os.environ.get(ENVIRONMENT) or DEFAULT_CACHE
    return Path(found).expanduser()


def _digest(handle: BinaryIO, sink: BinaryIO | None = None) -> tuple[int, str]:
    """Return the size and SHA-256 of what ``handle`` gives, copying it to ``sink`` when given."""
    hasher, size = hashlib.sha256(), 0
    while block := handle.read(CHUNK):
        hasher.update(block)
        size += len(block)
        if sink is not None:
            sink.write(block)
    return size, hasher.hexdigest()


def _mismatch(pinned: PinnedFile, where: str, size: int, sha256: str) -> str | None:
    """Return why ``size`` and ``sha256`` are not the pinned ones, or None."""
    if size != pinned.size:
        return f"{where}: {size} bytes, pinned {pinned.size}"
    if sha256 != pinned.sha256:
        return f"{where}: SHA-256 {sha256}, pinned {pinned.sha256}"
    return None


def check_file(pinned: PinnedFile, path: Path) -> None:
    """Refuse a file that is not the pinned one (:class:`FetchError`)."""
    with open(path, "rb") as handle:
        problem = _mismatch(pinned, str(path), *_digest(handle))
    if problem:
        raise FetchError(
            f"{problem}. Delete it and fetch again; if it persists the source has changed."
        )


Opener = Callable[[str], BinaryIO]


def _open_url(url: str) -> BinaryIO:
    """Open ``url`` for reading (HTTPS; a ``file:`` URL in tests)."""
    request = urllib.request.Request(url, headers={"User-Agent": "morphobricks-public-volumes"})
    return urllib.request.urlopen(request, timeout=TIMEOUT)  # noqa: S310 - pinned, checked


def download(pinned: PinnedFile, folder: Path, opener: Opener = _open_url) -> Path:
    """Return the checked file ``folder/pinned.name``, downloading it when it is not there.

    Raises
    ------
    FetchError
        When the download fails, or what came (or what is there) is not the pinned file. A failed
        download leaves nothing behind.
    """
    target = folder / pinned.name
    if target.exists():
        check_file(pinned, target)
        return target
    folder.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    try:
        with opener(pinned.url) as response, open(part, "wb") as sink:
            size, sha256 = _digest(response, sink)
    except OSError as error:
        part.unlink(missing_ok=True)
        raise FetchError(
            f"{pinned.url}: the download failed ({error}). Nothing was kept."
        ) from error
    problem = _mismatch(pinned, pinned.url, size, sha256)
    if problem:
        part.unlink()
        raise FetchError(
            f"{problem}. Nothing was kept: the source has changed or the download is damaged."
        )
    part.replace(target)
    return target


def _members(archive: zipfile.ZipFile, destination: Path) -> list[zipfile.ZipInfo]:
    """Return the archive's members, refusing any outside ``destination`` or a link."""
    root = destination.resolve()
    for member in archive.infolist():
        name = member.filename
        outside = name.startswith(("/", "\\")) or ".." in Path(name).parts or ":" in name
        if outside or not (root / name).resolve().is_relative_to(root):
            raise FetchError(f"{name}: an archive member outside its folder; nothing was unpacked")
        if (member.external_attr >> 16) & 0o170000 == 0o120000:
            raise FetchError(f"{name}: a symbolic link in the archive; nothing was unpacked")
    return archive.infolist()


def unpack(pinned: PinnedFile, archive_path: Path) -> Path:
    """Return the folder ``archive_path`` (checked) is unpacked into, unpacking it once."""
    destination = archive_path.with_suffix("")
    marker = destination / UNPACKED
    if marker.is_file() and marker.read_text(encoding="utf-8").strip() == pinned.sha256:
        return destination
    if destination.exists():
        shutil.rmtree(destination)  # an earlier, interrupted unpacking
    staging = destination.with_name(destination.name + ".unpacking")
    shutil.rmtree(staging, ignore_errors=True)
    try:
        with zipfile.ZipFile(archive_path) as archive:
            archive.extractall(staging, members=_members(archive, staging))
        (staging / UNPACKED).write_text(pinned.sha256 + "\n", encoding="utf-8")
        staging.replace(destination)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return destination


def fetch(dataset: Dataset, cache: Path, opener: Opener = _open_url) -> Path:
    """Download, check and unpack ``dataset`` into ``cache/<id>``; return that folder."""
    folder = cache / dataset.id
    for pinned in dataset.files:
        path = download(pinned, folder, opener)
        if pinned.unpack:
            unpack(pinned, path)
    return folder


def verify(dataset: Dataset, cache: Path) -> list[str]:
    """Return the problems of ``dataset`` in ``cache`` (empty when all is there and pinned)."""
    problems = []
    for pinned in dataset.files:
        path = cache / dataset.id / pinned.name
        if not path.is_file():
            problems.append(f"{path}: missing")
            continue
        try:
            check_file(pinned, path)
        except FetchError as error:
            problems.append(str(error))
    return problems


def _chosen(ids: Iterable[str]) -> list[Dataset]:
    """Return the datasets named (all when none is), refusing an unknown ID."""
    ids = list(ids)
    unknown = sorted(set(ids) - set(BY_ID))
    if unknown:
        raise SystemExit(f"unknown dataset(s) {unknown}; known: {sorted(BY_ID)}")
    return [BY_ID[i] for i in ids] if ids else list(DATASETS)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command; return its exit status (1 when a file is not the pinned one)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="One line per dataset.")
    for name in ("fetch", "verify"):
        command = commands.add_parser(name)
        command.add_argument(
            "--cache", default=None, help=f"Default: ${ENVIRONMENT}, else {DEFAULT_CACHE}."
        )
        command.add_argument("ids", nargs="*", help="Dataset IDs (default: all).")
    args = parser.parse_args(argv)
    if args.command == "list":
        for dataset in DATASETS:
            size = sum(f.size for f in dataset.files) / 1e6
            print(f"{dataset.id}: {size:.0f} MB, {dataset.licence}. {dataset.title}")
        return 0
    cache = cache_folder(args.cache)
    status = 0
    for dataset in _chosen(args.ids):
        if args.command == "fetch":
            try:
                print(f"{dataset.id}: {fetch(dataset, cache)}")
            except FetchError as error:
                print(f"{dataset.id}: {error}", file=sys.stderr)
                status = 1
        else:
            problems = verify(dataset, cache)
            print(f"{dataset.id}: {'ok' if not problems else '; '.join(problems)}")
            status |= bool(problems)
    return status


if __name__ == "__main__":
    sys.exit(main())
