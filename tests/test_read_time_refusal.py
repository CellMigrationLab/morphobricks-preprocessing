"""A run-folder refusal raised while reading, after ``RunInputs.open`` returned (Spec ADR 0007).

The open checks the folder once; each read checks its file's fingerprint again. A file changed
after the open is ``RUN_FOLDER_STALE`` at that read, when other files may already have been read,
so the text ends "The file(s) named were not read." instead of "Nothing was read or written."
The code, the paths, the reasons and the rest of the text are the open's.
"""

import os
import pickle

import pytest

from described_tree import run_described
from morphobricks_preprocessing import RunInputs, RunInputsError
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from morphobricks_preprocessing.run_folder_errors import run_folder_stale
from strict_tree import IMAGES, STRICT, TYX, write_experiment

OPEN_END = "Nothing was read or written."
READ_END = "The file(s) named were not read."


def _opened(tmp_path):
    root, out = write_experiment(tmp_path)
    assert run_described(root, TYX, output_folder=out, mode=STRICT).written
    return root, out, RunInputs.open(out)


def _touch(path):
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))


def test_the_constructor_ends_by_where_it_is_raised():
    at_open = run_folder_stale(["a.tif", "b.tif"], {"a.tif": "content", "b.tif": "touched"})
    at_read = run_folder_stale(
        ["a.tif", "b.tif"], {"a.tif": "content", "b.tif": "touched"}, at_read=True
    )
    assert str(at_open).endswith(OPEN_END) and str(at_read).endswith(READ_END)
    assert str(at_read)[: -len(READ_END)] == str(at_open)[: -len(OPEN_END)]
    for name in ("code", "paths", "reason", "reasons"):
        assert getattr(at_read, name) == getattr(at_open, name)
    again = pickle.loads(pickle.dumps(at_read))
    assert (str(again), again.reasons) == (str(at_read), at_read.reasons)


def test_an_image_touched_after_the_open_is_refused_when_read(tmp_path):
    root, _, inputs = _opened(tmp_path)
    inputs.read_image(IMAGES[0])  # unchanged: read
    _touch(root / IMAGES[1])
    with pytest.raises(RunInputsError) as raised:
        inputs.read_image(IMAGES[1])
    refusal = raised.value
    assert (refusal.code, refusal.paths, refusal.reason) == (
        "RUN_FOLDER_STALE",
        (IMAGES[1],),
        "fingerprint",
    )
    assert str(refusal) == str(run_folder_stale([IMAGES[1]], "fingerprint", at_read=True))


def test_a_description_changed_after_the_open_is_refused_when_read_again(tmp_path):
    _, out, inputs = _opened(tmp_path)
    inputs.description()  # unchanged
    path = out / DESCRIPTION_FILENAME
    path.write_text(path.read_text() + "\n# edited after the run\n")
    with pytest.raises(RunInputsError) as raised:
        inputs.description()
    assert str(raised.value) == str(
        run_folder_stale([DESCRIPTION_FILENAME], "content", at_read=True)
    )


def test_the_same_change_before_the_open_keeps_the_open_ending(tmp_path):
    root, out = write_experiment(tmp_path)
    assert run_described(root, TYX, output_folder=out, mode=STRICT).written
    path = out / DESCRIPTION_FILENAME
    path.write_text(path.read_text() + "\n# edited after the run\n")
    with pytest.raises(RunInputsError) as raised:
        RunInputs.open(out)
    assert raised.value.code == "RUN_FOLDER_STALE"
    assert str(raised.value).endswith(OPEN_END)
