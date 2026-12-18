"""Small OME-Zarr arrays in every codec and layout, and the ways a copy of one is damaged (#735)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from zarr_tree import Unwritten, write_labels, write_ngff, zarr_major

V2 = ("blosc", "zstd", "gzip", "none")
STORES = [*(f"v2 {c}" for c in V2), *(f"v3 {c}" for c in V2), "v3 shard"]
"""Zarr format and codec; ``none`` is uncompressed, ``shard`` holds gzip chunks in one file."""
DAMAGES = ("cut", "stub", "emptied", "overwritten")


def _v2_codec(name):
    import numcodecs

    return {
        "blosc": numcodecs.Blosc("lz4"),
        "zstd": numcodecs.Zstd(),
        "gzip": numcodecs.GZip(),
        "none": None,
    }[name]


def _v3_codec(name):
    from zarr import codecs

    made = {"blosc": codecs.BloscCodec, "zstd": codecs.ZstdCodec, "gzip": codecs.GzipCodec}
    return made[name]() if name in made else None


def write_store(path, data, axes, store, chunks):
    """Write ``data`` as an OME-Zarr image at ``path``, stored as ``store`` says."""
    zarr = pytest.importorskip("zarr")
    data = np.asarray(data)
    form, codec = store.split()
    version = "0.5" if form == "v3" else "0.4"
    write_ngff(path, Unwritten(data.shape, data.dtype), axes, version=version, chunks=chunks)
    group = zarr.open_group(str(path), mode="a")
    how = {"shape": data.shape, "chunks": chunks, "dtype": data.dtype, "overwrite": True}
    if codec == "shard":
        shards = tuple(2 * n if a in "yx" else n for a, n in zip(axes, chunks, strict=True))
        array = group.create_array("0", **how, shards=shards, compressors=_v3_codec("gzip"))
    elif zarr_major() >= 3:
        used = _v3_codec(codec) if form == "v3" else _v2_codec(codec)
        array = group.create_array("0", **how, compressors=used)
    else:
        array = group.create_dataset("0", **how, compressor=_v2_codec(codec))
    array[...] = data
    return Path(path)


def pieces(path):
    """The files that hold an array's pixels, in order (its metadata left out)."""
    files = (p for p in Path(path, "0").rglob("*") if p.is_file())
    return sorted(p for p in files if p.name not in (".zarray", ".zattrs", "zarr.json"))


def damage(path, how):
    """Damage one file of an array as a bad copy does."""
    content = path.read_bytes()
    made = {
        "cut": lambda: content[: len(content) // 2],
        "stub": lambda: content[:5],
        "emptied": lambda: b"",
        "overwritten": lambda: b"\xff" * len(content),
        "index": lambda: content[:-24] + b"\x07" * 24,
        "chunk": lambda: b"\xff" * 40 + content[40:],
    }
    path.write_bytes(made[how]())


def labelled_experiment(tmp_path):
    """Two images in chunks of 64 x 64 (32 each), each with a label image of 64 objects.

    Returns the experiment folder and an output folder beside it.
    """
    labels = np.kron(np.arange(1, 65).reshape(8, 8), np.ones((32, 32))).astype(np.uint16)
    for name in "ab":
        pixels = np.random.default_rng(1).integers(1, 900, (2, 256, 256)).astype(np.uint16)
        path = tmp_path / "exp/ctrl/rep1" / f"{name}.ome.zarr"
        write_ngff(path, pixels, "cyx", chunks=(1, 64, 64))
        write_labels(path, {"cells": labels}, "yx", chunks=(64, 64))
    return tmp_path / "exp", tmp_path / "out"
