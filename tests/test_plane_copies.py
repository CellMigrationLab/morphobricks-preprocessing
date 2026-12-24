"""Neighbouring planes with the same pixels, and what the page and a resumed run make of them."""

from __future__ import annotations

import json

import numpy as np
import pytest

from morphobricks_preprocessing import volume_check as vc
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.plane_copies import ChannelCopies, PlaneCopies, copies_of
from morphobricks_preprocessing.run.volume_staging import evidence, volume_key
from tiff_tree import write_data


def noise(shape, seed=0):
    return np.random.default_rng(seed).integers(1, 900, shape).astype(np.uint16)


def checked(tmp_path, data, axes, **options):
    path = write_data(tmp_path / "v.tif", data, axes=axes)
    return vc.check_volume(path, AxisMapping(axes, axes), **options)


@pytest.mark.parametrize("axes", ["TZCYX", "TCZYX"])
def test_a_repeated_slice_is_found_in_its_channel_whatever_the_order_of_the_file(tmp_path, axes):
    data = noise((2, 5, 2, 32, 48))
    data[1, 3, 1] = data[1, 2, 1]
    data[1, 4, 1] = data[1, 2, 1]
    data[0, 3, 0] = data[0, 1, 0]  # not neighbours
    data = data if axes == "TZCYX" else data.swapaxes(1, 2)
    result = checked(tmp_path, data, axes)
    assert result.copies == (ChannelCopies(channel=1, same=2, pairs=8, t=1, z=2),)
    kept = json.loads(json.dumps(evidence(result)))["copies"]
    assert copies_of(kept) == result.copies


def test_one_different_pixel_is_no_copy_and_empty_slices_are_not_counted(tmp_path):
    data = noise((7, 32, 48))
    data[1] = data[0]
    data[1, 31, 47] += 1
    data[2:4] = 0  # inside the stack
    data[5:] = 7  # fills up its end
    assert checked(tmp_path, data, "ZYX").copies == ()


def test_a_plane_read_in_blocks_or_not_contiguous_gives_the_same_answer():
    data = noise((3, 8, 10))
    data[2] = data[1]
    found = []
    for blocks in ([slice(0, 8)], [slice(0, 3), slice(3, 8)]):
        for view in (data, np.asfortranarray(data)):
            copies = PlaneCopies()
            for z, plane in enumerate(view):
                for rows in blocks:
                    copies.add_block(plane[rows])
                copies.end_plane(None, z, None)
            found.append(copies.result())
    assert found == [(ChannelCopies(0, 1, 2, 0, 1),)] * 4


def test_a_check_kept_by_an_older_version_is_read_again():
    assert volume_key({}, [], 1)["volume_check"] == vc.CHECK_VERSION == "volume-read-check-2"
