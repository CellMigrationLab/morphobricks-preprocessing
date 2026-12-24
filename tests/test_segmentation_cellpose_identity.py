"""The weights file Cellpose loads is the one hashed, or the load is refused (review bc, B6)."""

import os
from pathlib import Path

import pytest

from cellpose_stub import custom_model, install
from morphobricks_preprocessing import segmentation_cellpose as cp
from morphobricks_preprocessing import segmentation_cellpose_model as model_module
from morphobricks_preprocessing import segmentation_cellpose_weights as weights_module
from morphobricks_preprocessing.segmentation_record import SegmentationError


@pytest.fixture
def stub(monkeypatch, tmp_path):
    return install(monkeypatch, tmp_path)


def _same_size_rewrite(path):
    """Rewrite ``path`` in place: same size, the modification time set back."""
    stat = path.stat()
    data = bytearray(path.read_bytes())
    data[0] ^= 0x01
    path.write_bytes(bytes(data))
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))


def test_a_custom_model_gone_before_its_identity_is_taken_is_refused(stub, tmp_path, monkeypatch):
    path = custom_model(tmp_path)
    real = model_module.choose_model

    def choose_then_lose(model):
        found = real(model)
        path.unlink()
        return found

    monkeypatch.setattr(model_module, "choose_model", choose_then_lose)
    with pytest.raises(SegmentationError, match="could not be read"):
        cp.load_model(str(path), "cpu")
    assert stub.constructed == [] and stub.cellpose_downloaded == []


def test_the_identity_holds_the_status_change_time(tmp_path):
    path = tmp_path / "w"
    path.write_bytes(b"x")
    found = os.stat(path)
    assert weights_module.file_identity(path)[-1] == found.st_ctime_ns
    assert len(weights_module.file_identity(path)) == 5


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no status-change time")
@pytest.mark.parametrize("custom", [False, True])
def test_a_rewrite_in_place_while_cellpose_loads_is_refused(stub, tmp_path, custom):
    model = str(custom_model(tmp_path)) if custom else "cpsam"
    stub.on_construct = lambda given: _same_size_rewrite(Path(given))
    with pytest.raises(SegmentationError, match="changed after it was checked"):
        cp.load_model(model, "cpu")


def test_weights_gone_when_cellpose_looks_are_never_replaced_by_others(stub):
    (stub.models_dir / "cpsam_v2").write_bytes(b"another model")
    stub.on_construct = lambda given: Path(given).unlink()
    with pytest.raises(SegmentationError, match="substituted"):
        cp.load_model("cpsam", "cpu")
