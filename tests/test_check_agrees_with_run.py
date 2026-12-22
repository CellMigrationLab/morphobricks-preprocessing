"""``check`` and ``run`` give the same answer for the same folder and options.

A small permanent form of the grid used to review the Z-stack step (Z3): one folder of each
kind, each checked and then run with the roles of its headers.
"""

from __future__ import annotations

import numpy as np
import pytest

from described_tree import main_described
from morphobricks_preprocessing.cli import main
from volume_tree import CALIBRATED, write_ome

KEEP, SINGLE = "--keep-z-stacks", "--missing-as-singleton"
FOLDERS = {  # images (axes, shape), the mask of the first one, options, accepted
    "planes": (["YX", "YX"], None, [], True),
    "stacks, no choice": (["ZYX", "ZYX"], None, [], False),
    "stacks": (["ZYX", "ZYX"], None, [KEEP], True),
    "stack and plane, no choice": (["ZYX", "YX"], None, [KEEP], False),
    "stack and plane": (["ZYX", "YX"], None, [KEEP, SINGLE], True),
    "mask of a plane": (["YX"], ("YX", ()), [], True),
    "stack mask of a plane": (["YX"], ("ZYX", (5,)), [], False),
    "mask of a stack": (["ZYX"], ("ZYX", (5,)), [KEEP], True),
    "2-D mask of a stack": (["ZYX"], ("YX", ()), [KEEP], False),
    "mask of a stack, 4 slices of 5": (["ZYX"], ("ZYX", (4,)), [KEEP], False),
    "mask of a stack, named as time": (["ZYX"], ("TYX", (5,)), [KEEP], False),
    "mask of a time-lapse": (["TYX"], ("TYX", (3,)), [], True),
    "2-D mask of a time-lapse": (["TYX"], ("YX", ()), [], False),
    "mask of a time-lapse, 2 times of 3": (["TYX"], ("TYX", (2,)), [], False),
    "mask of another size": (["YX"], ("YX", None), [], False),
}
LENGTHS = {"Z": 5, "T": 3}


def _write(tmp_path, images, mask):
    for number, axes in enumerate(images):
        shape = (*(LENGTHS[a] for a in axes[:-2]), 16, 16)
        path = tmp_path / f"exp/ctrl/rep1/{'ab'[number]}.ome.tif"
        write_ome(path, np.full(shape, 7 + number, np.uint16), axes, **CALIBRATED)
    if mask is not None:
        axes, lengths = mask
        shape = (12, 16) if lengths is None else (*lengths, 16, 16)
        path = tmp_path / "masks/Cells/ctrl/rep1/a.ome.tif"
        write_ome(path, np.ones(shape, np.uint8), axes)


@pytest.mark.parametrize("kind", FOLDERS)
def test_check_answers_as_run_does(tmp_path, capsys, kind):
    images, mask, options, accepted = FOLDERS[kind]
    _write(tmp_path, images, mask)
    given = [str(tmp_path / "exp"), "--output", str(tmp_path / "out"), *options]
    given += ["--masks", str(tmp_path / "masks")] if mask else []
    # Described with the roles stated first, so that ``run`` cannot fail for want of one.
    roles = ["--axes", max(images, key=len)]
    checked = main_described(["check", *given])
    said = capsys.readouterr().out
    ran = main(["run", *given, *roles])
    assert (checked, ran) == ((0, 0) if accepted else (1, 1)), said
    lines = [line for line in said.splitlines() if line.startswith(("Error:", "Warning:"))]
    assert len(lines) == len(set(lines))  # one finding is said once


def test_the_advice_for_a_mask_names_the_axes_of_its_image(tmp_path, capsys):
    """A stack's mask needs depth slices (ZYX), a time-lapse's time points (TYX)."""
    for kind, named, other in (
        ("2-D mask of a stack", ("depth slice", "=ZYX"), ("time point of", "TYX")),
        ("2-D mask of a time-lapse", ("time point", "=TYX"), ("depth slice of", "ZYX")),
        ("stack mask of a plane", ("2-D",), ("=ZYX", "=TYX")),
    ):
        folder = tmp_path / kind.replace(" ", "_")
        images, mask, options, _ = FOLDERS[kind]
        _write(folder, images, mask)
        given = [str(folder / "exp"), "--output", str(folder / "out"), *options]
        assert main_described(["check", *given, "--masks", str(folder / "masks")]) == 1
        text = " ".join(capsys.readouterr().out.split())
        advice = text[text.index("of its image") :]
        assert all(word in advice for word in named), advice
        assert not any(word in advice for word in other), advice
