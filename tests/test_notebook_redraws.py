"""An edit in the notebook does not redo work whose inputs did not change (#102, #429).

Counts, not times: how often a picture is compressed and how often the earlier run's manifest is
parsed. What is shown is compared too, and a changed file is still refused or read again.
"""

import os
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import mask_evidence
from morphobricks_preprocessing.axes import AxisMapping, AxisReview
from morphobricks_preprocessing.channel_labels import UnitLayout
from morphobricks_preprocessing.fingerprint import Fingerprint
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.mask_evidence import MaskEvidence
from morphobricks_preprocessing.preview_render import display_panel
from morphobricks_preprocessing.run import planned, reuse
from morphobricks_preprocessing.testing import make_clean_run


def _counted(monkeypatch, module, name):
    """Count the calls of one of a module's functions."""
    calls, real = [], getattr(module, name)
    monkeypatch.setattr(module, name, lambda *a, **k: calls.append(1) or real(*a, **k))
    return calls


def _evidence():
    rng = np.random.default_rng(0)
    panels = tuple(display_panel(rng.integers(0, 255, (32, 32), np.uint8)) for _ in range(3))
    labels = np.zeros((32, 32), np.uint8)
    labels[4:12, 4:12], labels[20:28, 20:28] = 1, 2
    return MaskEvidence("Cells", 1, 1, ("uint8",), picture=panels[0], labels=labels, panels=panels)


def _shown(found):
    kinds = ("instances", "binary", None)
    return [found.image_png(), found.mask_png(), *map(found.overlay_png, kinds)]


def test_the_pictures_of_a_mask_are_compressed_once_whatever_the_answers(monkeypatch):
    calls = _counted(monkeypatch, mask_evidence, "png_bytes")
    overlays = _counted(monkeypatch, mask_evidence, "mask_overlay_png")
    found = _evidence()
    plain, colour = _shown(found), _shown(found.in_colour())
    before = (len(calls), len(overlays))
    assert _shown(replace(found, label="DNA")) == plain
    assert _shown(found.in_colour()) == colour != plain
    assert (len(calls), len(overlays)) == before
    assert _shown(_evidence()) == plain and len(calls) > before[0]  # other evidence is drawn


@pytest.mark.parametrize("backwards", [False, True])
def test_the_picture_kept_for_each_answer_and_colour_is_the_one_drawn_afresh(backwards):
    """An answer or the colour left out of what a picture is kept under shows another's picture."""
    asked = [
        (colour, answer)
        for colour in (False, True)
        for answer in ("instances", "binary", "parent_labels", None)
    ]
    if backwards:
        asked.reverse()

    def drawn(found, colour, answer):
        shown = found.in_colour() if colour else found
        return shown.overlay_png(answer), shown.image_png(), shown.mask_png()

    fresh = {one: drawn(_evidence(), *one) for one in asked}  # nothing kept: a new one each time
    assert fresh[False, "instances"][0] != fresh[False, "binary"][0]
    for answer in ("instances", "binary"):
        assert fresh[False, answer][0] != fresh[True, answer][0]
    assert fresh[False, None][1] != fresh[True, None][1]
    shared = _evidence()
    for _ in range(2):
        assert {one: drawn(shared, *one) for one in asked} == fresh


def test_a_channel_picture_is_compressed_once_and_not_shown_for_a_changed_image(
    tmp_path, monkeypatch
):
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing import notebook_channel_thumbs as thumbs

    path = tmp_path / "a.tif"
    pixels = np.random.default_rng(0).integers(0, 255, (3, 40, 40), np.uint8)
    tifffile.imwrite(path, pixels, metadata={"axes": "CYX"}, photometric="minisblack")
    mapping = AxisMapping("CYX", "CYX")
    review = AxisReview(mapping, {"a.tif": mapping}, ())
    layout = UnitLayout(("ctrl", "rep1", "single"), "a.tif", 3, images=1)
    shown = thumbs.Thumbnails(tmp_path, review, 2**30, {"a.tif": Fingerprint.of(path)})
    calls = _counted(monkeypatch, thumbs, "png_bytes")
    first = [shown.get(layout, 0), shown.get(layout, 1), shown.colour(layout)]
    assert len(calls) == 3 and len({t.png for t in first}) == 3
    assert [shown.get(layout, 0), shown.get(layout, 1), shown.colour(layout)] == first
    assert len(calls) == 3
    os.utime(path, ns=(1, 1))  # another revision: the kept picture is not shown
    assert shown.get(layout, 0).png is None and shown.colour(layout).png is None


def test_the_kept_channel_pictures_of_two_images_are_their_own(tmp_path):
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing import notebook_channel_thumbs as thumbs

    mapping, layouts = AxisMapping("CYX", "CYX"), []
    for number, name in enumerate(("a.tif", "b.tif")):
        pixels = np.random.default_rng(number).integers(0, 255, (3, 40, 40), np.uint8)
        tifffile.imwrite(
            tmp_path / name, pixels, metadata={"axes": "CYX"}, photometric="minisblack"
        )
        layouts.append(UnitLayout(("ctrl", f"rep{number}", "single"), name, 3, images=1))
    names = [layout.image for layout in layouts]
    review = AxisReview(mapping, dict.fromkeys(names, mapping), ())
    bound = {name: Fingerprint.of(tmp_path / name) for name in names}

    def shown(kept, layout):
        return [kept.get(layout, 0), kept.get(layout, 1), kept.colour(layout)]

    fresh = [shown(thumbs.Thumbnails(tmp_path, review, 2**30, bound), one) for one in layouts]
    assert len({thumb.png for found in fresh for thumb in found}) == 6
    shared = thumbs.Thumbnails(tmp_path, review, 2**30, bound)
    for _ in range(2):
        assert [shown(shared, one) for one in layouts] == fresh


def test_the_earlier_manifest_is_parsed_once_until_a_run_replaces_it(tmp_path, monkeypatch):
    made = make_clean_run(tmp_path)
    output = made.output.resolve()
    calls = _counted(monkeypatch, reuse, "read_manifest")
    manifest, problem = planned.earlier_run(output)
    assert problem is None and planned.earlier_run(output)[0] is manifest and len(calls) == 1
    path = output / MANIFEST_FILENAME
    path.write_bytes(path.read_bytes().replace(b'"written_at": "2', b'"written_at": "3', 1))
    assert planned.earlier_run(output)[0].written_at.startswith("3") and len(calls) == 2
    path.write_text("{", encoding="utf-8")
    assert planned.earlier_run(output) == (None, "the earlier run manifest could not be read")
    path.unlink()
    assert planned.earlier_run(output)[0] is None
