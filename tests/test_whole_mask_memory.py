"""A mask read whole is refused, from its header, over a limit the user gives (#359, #671)."""

from __future__ import annotations

import gc
import tracemalloc

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing.masks.read as read_module
from conversion_tree import APART, CLASSES, run_with, tree
from morphobricks_preprocessing import MaskRequest, Request
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.mask_evidence import _read_bound
from morphobricks_preprocessing.masks import FOLDER, MaskFile
from morphobricks_preprocessing.masks.parts import MaskMemoryError
from morphobricks_preprocessing.masks.read import open_mask
from morphobricks_preprocessing.masks.whole import _size
from morphobricks_preprocessing.notebook_mask_conversion import MaskConversionCard
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook
from morphobricks_preprocessing.planes import PlaneMemoryError

SIDE = 8 * 64
LAYOUTS = [
    {},
    {"compression": "zlib"},
    {"compression": "zlib", "rowsperstrip": 64},
    {"compression": "zlib", "tile": (256, 256)},
]


def peak_of(call):
    """Return the most Python and NumPy memory one call holds, in bytes."""
    gc.collect()
    tracemalloc.start()
    try:
        call()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


@pytest.fixture
def reads(monkeypatch):
    """Every plane read of a mask."""
    seen, real = [], read_module.OpenMask.read
    monkeypatch.setattr(
        read_module.OpenMask, "read", lambda self, *a: seen.append(self.path) or real(self, *a)
    )
    return seen


@pytest.mark.parametrize("dtype", ["u1", "u2", "i4"])
@pytest.mark.parametrize("shape", [(1100, 900), (1, 200_000), (200_000, 1), (37, 53)])
def test_the_header_says_at_least_what_a_whole_read_holds(tmp_path, dtype, shape):
    """The two shapes one pixel wide have no window plan: MorphoFeature measured 1.65 times its."""
    noise = np.random.default_rng(0).integers(0, 200, shape).astype(dtype)  # hardly compresses
    for number, stored in enumerate(LAYOUTS):
        path = tmp_path / f"{number}.tif"
        tifffile.imwrite(path, noise, photometric="minisblack", metadata={"axes": "YX"}, **stored)
        mask = MaskFile("a", "m", path.name, FOLDER, shape, np.dtype(dtype), "YX")

        planned = []

        def read(mask=mask, planned=planned):
            with open_mask(mask, tmp_path, tmp_path) as opened:
                planned.append(opened.read_memory())
                opened.read({"Z": None, "T": None}, 2**40)

        read()  # what is imported and cached once is not the read's
        assert peak_of(read) <= planned[0], stored


def test_read_mask_and_read_objects_refuse_over_their_limit(tmp_path, reads):
    run, image, _ = run_with(tmp_path, np.tile(APART, (64, 64)))
    reads.clear()
    need = run.mask_read_memory(image, "tumor_region")
    assert need >= 4 * SIDE * SIDE and not reads
    whole = run.read_mask(image, "tumor_region", memory_limit=need)
    np.testing.assert_array_equal(whole, np.tile(APART, (64, 64)))
    reads.clear()
    with pytest.raises(PlaneMemoryError, match=r"no pixel was read.*read_mask_window"):
        run.read_mask(image, "tumor_region", memory_limit=need - 1)

    request = Request((), (MaskRequest("TumorRegion", binary_mask_policy="connected_components"),))
    (selection,) = run.resolve_request(request).require()
    plan = run.objects_read_plan(selection, "TumorRegion")
    assert plan.peak_bytes >= max(plan.memory_estimate, need)
    with pytest.raises(PlaneMemoryError, match="whole planes only"):
        run.read_objects(selection, "TumorRegion", 0, 0, memory_limit=plan.peak_bytes - 1)
    assert not reads

    def read():
        run.read_objects(selection, "TumorRegion", 0, 0, memory_limit=plan.peak_bytes)

    read()
    assert peak_of(read) <= plan.peak_bytes + 200_000  # the run's own records, whatever the plane


@pytest.mark.parametrize("t", [1, 3])
def test_a_conversion_to_objects_stays_within_the_limit_it_accepts(tmp_path, reads, t):
    run, image, masks = run_with(tmp_path, np.tile(APART, (64, 64)), t=t)

    def convert(name, limit):
        return run.binary_to_instances(
            image, "TumorRegion", output_mask_id=name, memory_limit=limit
        )

    convert("Warm", 2**30)
    check_the_limit(convert, reads, masks)


def test_a_conversion_of_classes_stays_within_the_limit_it_accepts(tmp_path, reads):
    classes = np.tile(CLASSES, (64, 64))
    run, image, masks = run_with(tmp_path, np.tile(APART, (64, 64)), extra={"Classes": classes})

    def convert(name, limit):
        return run.classes_to_binary(image, "Classes", output_prefix=name, memory_limit=limit)

    convert("Warm", 2**30)
    check_the_limit(convert, reads, masks)


def check_the_limit(convert, reads, masks):
    """The smallest limit accepted holds the conversion; one byte less reads and writes nothing."""
    low, high = 1, 2**30
    before = tree(masks)
    reads.clear()
    while high - low > 1:  # refused before any read, so the search costs headers only
        limit = (low + high) // 2
        try:
            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(read_module.OpenMask, "read", stop)
                convert("Found", limit)
        except Accepted:
            high = limit
        except MaskMemoryError:
            low = limit
    assert high < 2**30 and not reads and tree(masks) == before
    with pytest.raises(MaskMemoryError, match="no pixel was read"):
        convert("Found", low)
    assert tree(masks) == before
    assert peak_of(lambda: convert("Found", high)) <= high + 200_000


class Accepted(Exception):
    """The conversion went on to read the mask."""


def stop(*_):
    raise Accepted


@pytest.fixture
def large(monkeypatch):
    """Every mask counts as one far above 1 GiB, the default of every other memory limit."""
    monkeypatch.setattr(read_module.OpenMask, "read_work", lambda self: 2**40)


def test_a_large_mask_opens_unless_a_limit_is_given(tmp_path, large):
    """Owner decision of 23 December 2026: without a limit, no mask is refused for its size."""
    classes = np.tile(CLASSES, (4, 4))
    run, image, _ = run_with(tmp_path, np.tile(APART, (4, 4)), extra={"Classes": classes})
    assert run.mask_read_memory(image, "tumor_region") > 2**30
    request = Request((), (MaskRequest("TumorRegion", binary_mask_policy="connected_components"),))
    (selection,) = run.resolve_request(request).require()
    calls = [
        lambda **limit: run.read_mask(image, "tumor_region", **limit),
        lambda **limit: run.read_objects(selection, "TumorRegion", 0, 0, **limit),
        lambda **limit: run.binary_to_instances(
            image, "TumorRegion", output_mask_id="Objects", **limit
        ),
        lambda **limit: run.classes_to_binary(image, "Classes", output_prefix="Class", **limit),
    ]
    for call in calls:
        with pytest.raises(MaskMemoryError, match=r"over the limit of .*no pixel was read"):
            call(memory_limit=2**30)
        call()
    np.testing.assert_array_equal(calls[0](), np.tile(APART, (4, 4)))
    assert calls[1]().max() == 32


def test_convert_mask_refuses_a_large_mask_only_with_a_memory_limit(tmp_path, large, capsys):
    run, _, _ = run_with(tmp_path)
    command = ["convert-mask", "--output", str(run.output_folder), "--mask", "TumorRegion"]
    command += ["--to-instances", "Objects"]
    assert main([*command, "--memory-limit", "1GiB"]) == 1
    said = capsys.readouterr().out
    assert "over the limit of 1.00 GiB" in said and "Raise --memory-limit, or convert" in said
    assert "memory_limit" not in said
    assert main(command) == 0


def test_the_notebook_limits_a_mask_only_when_its_memory_limit_was_changed():
    nb = PreprocessingNotebook()
    assert nb._memory_limit() == 2**30 and nb._memory_limit_set() is None
    assert nb.mask_conversion._memory_limit() is None
    nb.memory_gib.value = 0.5
    assert nb._memory_limit_set() == nb.mask_conversion._memory_limit() == 2**29


def test_the_notebook_names_its_own_memory_limit(tmp_path, large):
    run, _, _ = run_with(tmp_path)
    card = MaskConversionCard(lambda: 2**29)
    card.output_folder = run.output_folder
    with pytest.raises(ValueError, match="no pixel was read") as refused:
        card._convert("binary_to_instances", "TumorRegion", "Objects")
    assert 'Raise "Memory limit (GiB)" in step 3, or convert' in str(refused.value)
    assert "memory_limit" not in str(refused.value)


@pytest.mark.parametrize("limit", [1000, 1024, 2**20, 2**30, 2**30 + 7, 5 * 2**30])
def test_a_need_is_never_shown_as_its_limit(limit):
    assert _size(limit + 1, up=True) != _size(limit, up=False)
    assert (_size(2**30, up=True), _size(2**30 + 1, up=True)) == ("1.00 GiB", "1.01 GiB")


def test_the_evidence_of_a_mask_over_the_limit_is_refused_unread(tmp_path, reads):
    """Its exact number of values needs the whole plane: none is shown, never a sampled one."""
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, np.ones((900, 900), np.uint8), metadata={"axes": "YX"})
    mask = MaskFile("a", "m", "a.tif", FOLDER, (900, 900), np.dtype("u1"), "YX")
    with pytest.raises(ValueError, match="do not need it"):
        _read_bound(mask, tmp_path, tmp_path, (None, None), 2 * 900 * 900)
    assert not reads
    assert _read_bound(mask, tmp_path, tmp_path, (None, None), 2**30).all()
    assert _read_bound(mask, tmp_path, tmp_path, (None, None), None).all()
