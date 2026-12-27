"""The run's settings keep the user's intent on every route (review br blockers 1 to 3, L48-L50).

- One worker default: the notebook previews the default but gives the run no workers or cap
  until the user chooses them; the run plans its own, under its lock, with the memory available
  when it starts (br B1).
- Notebook load, save and check again keep what the user chose: a partial file changes only
  the keys it names (the workers and the cap as one choice), a check keeps a valid bin count the
  user chose, and a saved default bin count resets an earlier run's other count (br B2).
- One settings snapshot: the file is read once; the request is bound to the earlier run it was
  resolved against; ``sources`` says ``recorded`` only for a value the run takes over (br B3).
- A settings file is saved without ever replacing a file created in between (br FILE).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import settings as settings_module
from morphobricks_preprocessing.run import workers as workers_module
from morphobricks_preprocessing.run.execution import read_execution
from morphobricks_preprocessing.run_request import (
    DEFAULT,
    RECORDED,
    given_settings,
    resolve_run_request,
)
from test_python_api import experiment as python_experiment
from test_python_api import fast
from tiff_tree import write_data

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_cards import (  # noqa: E402
    _large_images,
    _memory,
    _spy_run,
    confirm_axes,
    experiment,
    output_of,
    ready,
)

__all__ = ["experiment"]  # the fixture, imported to apply to this module


def _settings_file(path: Path, text: str) -> Path:
    path.write_text(f"settings_version = 1\n\n[common]\n{text}\n", encoding="utf-8")
    return path


def _load(nb, path):
    nb.settings_path.value = str(path)
    nb.load_settings_button.click()
    return nb.settings_file_status.value


def _save(nb, path):
    nb.settings_path.value = str(path)
    nb.save_settings_button.click()
    assert "Settings saved" in nb.settings_file_status.value, nb.settings_file_status.value
    return path


# br B1: one worker default -------------------------------------------------------------------


def test_the_run_takes_the_memory_available_when_it_starts_not_when_the_notebook_opened(
    experiment, monkeypatch
):
    # The notebook opened with 1 GiB available and large images: it previews 1 image at a time.
    # Before the run, 16 GiB is available: the run's own default is Auto under 8 GiB (before
    # the fix the notebook gave its preview, 1 worker, as the user's choice).
    _memory(monkeypatch, 2**30)
    _large_images(monkeypatch)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    assert nb.workers.value == 1 and "Images read at once: 1" in nb.workers_note.value
    _memory(monkeypatch, 16 * 2**30)
    # Large in pixels too: the default reads small images one at a time (issue #613).
    monkeypatch.setattr(workers_module, "layout_values", lambda layout: workers_module.SMALL_IMAGE)
    result = nb.run()
    assert result.written
    assert (modes[-1].workers, modes[-1].max_ram) == (None, None)
    record = read_execution(result.output_folder)
    assert record["workers_chosen"] == "default" and record["max_ram"] == 8 * 2**30
    assert result.serial_reason is None


def test_a_cap_the_user_chose_is_given_and_keeps_its_refusal(experiment, monkeypatch):
    _memory(monkeypatch, 16 * 2**30)
    _large_images(monkeypatch)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    nb.max_ram_gib.value = 0.4  # below what the largest image needs
    result = nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == ("auto", round(0.4 * 2**30))
    assert not result.written
    assert [i.code for i in result.issues if i.is_error] == ["image_over_max_ram"]


# br B2: load, save and check again -----------------------------------------------------------


def test_loading_auto_keeps_the_cap_the_user_chose(experiment, tmp_path, monkeypatch):
    # A file naming workers = "auto" over the user's Auto with a 4 GiB cap: the workers and the
    # cap are one choice, laid over the one shown (before: the cap became the app-start one).
    _memory(monkeypatch, 16 * 2**30)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    nb.max_ram_gib.value = 4
    status = _load(nb, _settings_file(tmp_path / "auto.toml", 'workers = "auto"'))
    assert "Settings loaded" in status
    assert (nb.workers.value, nb.max_ram_gib.value) == ("auto", 4)
    assert nb.run().written
    assert (modes[-1].workers, modes[-1].max_ram) == ("auto", 4 * 2**30)


def test_loading_a_number_of_workers_drops_only_the_cap(experiment, tmp_path, monkeypatch):
    _memory(monkeypatch, 16 * 2**30)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    nb.max_ram_gib.value = 4
    nb.mode.value = "full"
    status = _load(nb, _settings_file(tmp_path / "two.toml", "workers = 2"))
    assert nb.workers.value == 2 and nb.mode.value == "full"  # the mode is not named: kept
    # Never silently (owner decision 55): the status names the cap it replaced.
    assert "memory cap 4 GiB → not used (the file sets workers 2)" in status
    assert nb.run().written
    assert (modes[-1].name, modes[-1].workers, modes[-1].max_ram) == ("full", 2, None)


def test_loading_a_cap_over_a_number_of_workers_says_the_number_is_replaced(
    experiment, tmp_path, monkeypatch
):
    _memory(monkeypatch, 16 * 2**30)
    nb = ready(experiment)
    nb.workers.value = 2
    status = _load(nb, _settings_file(tmp_path / "cap.toml", "max_ram = 4294967296"))
    assert (nb.workers.value, nb.max_ram_gib.value) == ("auto", 4)
    assert "workers 2 → Auto (the file sets max_ram)" in status
    # A file that replaces nothing says nothing of it.
    assert "→" not in _load(nb, _settings_file(tmp_path / "same.toml", "max_ram = 4294967296"))


def test_loading_the_default_workers_previews_one_at_a_time_again(
    experiment, tmp_path, monkeypatch
):
    # Review finding 7: a file setting the workers back to the default shows the default's
    # preview for these images (1 at a time with 1 GiB), not Auto.
    _memory(monkeypatch, 2**30)
    _large_images(monkeypatch)
    nb = ready(experiment)
    assert nb.workers.value == 1
    nb.workers.value = 2
    _load(nb, _settings_file(tmp_path / "auto.toml", 'workers = "auto"'))
    assert nb.workers.value == 1 and "Images read at once: 1" in nb.workers_note.value


def test_a_loaded_byte_count_reaches_the_run_exactly(experiment, tmp_path, monkeypatch):
    # Review br B2: no float GiB round-trip of a byte setting (every byte count the fields
    # take is a float that multiplies back exactly).
    _memory(monkeypatch, 16 * 2**30)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    cap, limit = 3 * 2**30 + 12345, 2**30 + 7
    text = f'workers = "auto"\nmax_ram = {cap}\nmemory_limit = {limit}'
    _load(nb, _settings_file(tmp_path / "bytes.toml", text))
    saved = _save(nb, tmp_path / "saved.toml")
    assert nb.run().written
    assert modes[-1].max_ram == cap
    manifest = mp.read_manifest(nb.result.output_folder / "run_manifest.json")
    assert manifest.settings.memory_limit == limit
    named = given_settings(saved)
    assert (named["max_ram"], named["memory_limit"]) == (cap, limit)


def _rewrite(root, dtype):
    rng = np.random.default_rng(1)
    for rel in ["ctrl/rep1/a.tif", "ctrl/rep2/a.tif", "drug/rep1/a.tif", "drug/rep2/a.tif"]:
        write_data(root / rel, rng.integers(0, 200, (2, 16, 16)).astype(dtype), axes="TYX")


def test_a_check_keeps_the_bin_count_the_user_chose(experiment):
    nb = ready(experiment)
    nb.recommended.value = False
    nb.bins.value = 64
    nb.check_button.click()  # the folder checked again (same pixel type)
    confirm_axes(nb)
    assert nb.bins.value == 64  # before: set back to the pixel type's default, 256
    result = nb.run()
    assert result.written
    assert mp.read_manifest(result.output_folder / "run_manifest.json").settings.bin_count == 64


def test_a_loaded_bin_count_is_kept_by_a_check(experiment, tmp_path):
    nb = ready(experiment)
    _load(nb, _settings_file(tmp_path / "bins.toml", "bin_count = 32"))
    nb.check_button.click()
    confirm_axes(nb)
    assert nb.bins.value == 32
    result = nb.run()
    assert mp.read_manifest(result.output_folder / "run_manifest.json").settings.bin_count == 32


def test_a_chosen_bin_count_the_new_pixel_type_cannot_take_stops_the_run(experiment):
    _rewrite(experiment, np.uint16)
    nb = ready(experiment)
    nb.recommended.value = False
    nb.bins.value = 1000  # fine for 16-bit images
    _rewrite(experiment, np.uint8)  # now 8-bit: 1 to 256 bins
    nb.check_button.click()
    confirm_axes(nb)
    assert "The bin count you chose (1000)" in nb.bins_hint.value
    assert nb.run() is None  # refused, naming it; nothing written
    # A plain refusal, not an "unexpected problem" (review finding 2).
    assert "The settings cannot be used." in nb.run_status.value
    assert "1000" in nb.run_status.value and "unexpected" not in nb.run_status.value.lower()
    assert not (output_of(experiment) / "run_manifest.json").exists()
    nb.bins.value = 128  # chosen again
    result = nb.run()
    assert result.written
    assert mp.read_manifest(result.output_folder / "run_manifest.json").settings.bin_count == 128


def test_another_output_folder_keeps_a_chosen_bin_count(experiment, tmp_path):
    # Owner decision 58: an output folder with an earlier run on the defaults ticks
    # "recommended" again, which set the bin count back. A chosen count is kept.
    nb = ready(experiment)
    other = _described_copy(output_of(experiment), tmp_path / "other_out")
    assert mp.preprocess_dataset(mp.plan_preprocessing(experiment, other)).written
    nb.recommended.value = False
    nb.bins.value = 64
    nb.output.value = str(tmp_path / "empty_out")  # no earlier run: nothing set back
    assert nb.bins.value == 64
    nb.output.value = str(other)
    assert nb.bins.value == 64 and not nb.recommended.value
    result = nb.run()
    assert result.written
    assert mp.read_manifest(result.output_folder / "run_manifest.json").settings.bin_count == 64


def test_a_press_is_bound_to_the_earlier_run_the_widgets_show(experiment, tmp_path):
    # Review finding 1: a run published from Python after the notebook showed the earlier
    # run's values is not silently reverted to them by the next press.
    nb = ready(experiment)
    first = nb.run()
    assert first.written
    out = first.output_folder
    robust = _settings_file(tmp_path / "robust.toml", 'histogram_range = "robust"')
    assert mp.preprocess_dataset(mp.plan_preprocessing(experiment, out), settings=robust).written
    manifest = (out / "run_manifest.json").read_bytes()
    nb.verify_content.value = not nb.verify_content.value  # any edit: a next run
    refused = nb.run()
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert (out / "run_manifest.json").read_bytes() == manifest  # nothing written
    assert nb.histogram_range.value == "robust"  # now showing the run recorded
    again = nb.run()
    assert again.written
    histogram = mp.read_manifest(out / "run_manifest.json").settings.histogram
    assert histogram.histogram_range == "robust"


def test_a_saved_default_bin_count_resets_an_earlier_other_count(experiment, tmp_path):
    # The first run uses 64 bins; the user ticks the recommended settings (256 bins, the
    # default) and saves. Run from Python over the same folder, the file must give 256 bins:
    # left out (before), the run kept the recorded 64.
    nb = ready(experiment)
    nb.recommended.value = False
    nb.bins.value = 64
    first = nb.run()
    assert first.written
    nb.recommended.value = True
    assert nb.bins.value == 256
    saved = _save(nb, tmp_path / "reset.toml")
    assert given_settings(saved)["bin_count"] == 256
    out = first.output_folder
    result = mp.preprocess_dataset(mp.plan_preprocessing(experiment, out), settings=saved)
    assert result.written
    assert mp.read_manifest(out / "run_manifest.json").settings.bin_count == 256
    # The table is the one a first run with the default bin count writes.
    fresh = tmp_path / "fresh"
    reference = mp.preprocess_dataset(
        mp.plan_preprocessing(experiment, _described_copy(out, fresh)), settings=saved
    )
    assert reference.written
    pd.testing.assert_frame_equal(
        pd.read_parquet(out / "plane_histograms.parquet"),
        pd.read_parquet(fresh / "plane_histograms.parquet"),
    )


def _described_copy(out: Path, fresh: Path) -> Path:
    """A new output folder holding only ``out``'s published description."""
    fresh.mkdir()
    (fresh / "morphobricks.toml").write_bytes((out / "morphobricks.toml").read_bytes())
    return fresh


# br B3: one snapshot, bound to the earlier run ------------------------------------------------


@pytest.fixture
def described(tmp_path):
    root, out = python_experiment(tmp_path / "experiment"), tmp_path / "out"
    assert mp.register_dataset(mp.scan_dataset(root, out), fast()).published
    return root, out


def test_the_settings_file_is_read_once(described, tmp_path, monkeypatch):
    path = _settings_file(tmp_path / "run.toml", "outlier_limit = 4.0")
    reads, real = [], Path.read_bytes

    def counting(self, *args, **kwargs):
        if self == path:
            reads.append(self)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", counting)
    assert given_settings(path) == {"outlier_limit": 4.0}
    assert len(reads) == 1  # before: read to check it, then again to take its values


def test_a_file_replaced_while_it_is_read_is_not_applied_unchecked(tmp_path, monkeypatch):
    # The values applied are the values checked: a file that changes between two reads can no
    # longer be checked as A and applied as B.
    path = _settings_file(tmp_path / "run.toml", "outlier_limit = 4.0")
    real = Path.read_bytes

    def replaced_after_the_first_read(self, *args, **kwargs):
        data = real(self, *args, **kwargs)
        if self == path:
            path.write_text("settings_version = 1\n\n[common]\noutlier_limit = -1.0\n")
        return data

    monkeypatch.setattr(Path, "read_bytes", replaced_after_the_first_read)
    assert given_settings(path) == {"outlier_limit": 4.0}


def test_a_run_is_refused_when_its_earlier_run_changed_after_the_plan(described, tmp_path):
    root, out = described
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    plan = mp.plan_preprocessing(root, out)  # resolved against this earlier run
    partial = _settings_file(tmp_path / "partial.toml", "outlier_limit = 4.0")
    other = _settings_file(tmp_path / "other.toml", 'histogram_range = "robust"')
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=other).written
    manifest = (out / "run_manifest.json").read_bytes()
    result = mp.preprocess_dataset(plan, settings=partial)
    assert not result.written
    assert [i.code for i in result.issues] == ["earlier_run_changed"]
    assert (out / "run_manifest.json").read_bytes() == manifest  # nothing written
    # Planned again: the other run's robust range is kept, and only the limit changes.
    again = mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=partial)
    assert again.written
    written = mp.read_manifest(out / "run_manifest.json")
    assert written.settings.histogram.histogram_range == "robust"
    assert written.intensity_checks.outlier_limit == 4.0


def test_a_plan_serves_one_run(described):
    root, out = described
    plan = mp.plan_preprocessing(root, out)
    assert mp.preprocess_dataset(plan).written
    again = mp.preprocess_dataset(plan)  # the earlier run is now the one it published
    assert [i.code for i in again.issues] == ["earlier_run_changed"]


def test_a_command_line_run_mode_given_to_python_stays_bound(described, tmp_path):
    root, out = described
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    plan = mp.plan_preprocessing(root, out)
    other = _settings_file(tmp_path / "other.toml", 'histogram_range = "robust"')
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=other).written
    result = mp.preprocess_dataset(
        plan, run_options={"mode": "full"}
    )  # a mode given as run_options
    assert [i.code for i in result.issues] == ["earlier_run_changed"]


def test_sources_say_recorded_only_for_values_the_run_takes_over(described, tmp_path):
    root, out = described
    first = _settings_file(tmp_path / "first.toml", "bin_count = 64")
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=first).written
    plan = mp.plan_preprocessing(root, out)
    request = resolve_run_request(plan)
    assert request.sources["bin_count"] == RECORDED  # recorded for this pixel type
    assert request.sources["outlier_limit"] == RECORDED
    # Another pixel type: the recorded bin count is not taken over (the run's own rule).
    other = SimpleNamespace(metadata=SimpleNamespace(dtype=np.dtype("float32")))
    changed = resolve_run_request(SimpleNamespace(**{**vars(plan), "preflight": other}))
    assert changed.sources["bin_count"] == DEFAULT
    # An earlier run that recorded no intensity limits: the limits are the defaults.
    manifest = SimpleNamespace(**{**vars(plan.recorded), "intensity_checks": None})
    legacy = resolve_run_request(SimpleNamespace(**{**vars(plan), "recorded": manifest}))
    assert legacy.sources["outlier_limit"] == DEFAULT
    assert legacy.sources["histogram_range"] == RECORDED


# br FILE: no replacement of a file created in between -----------------------------------------


def test_saving_without_overwrite_never_replaces_a_file_created_in_between(tmp_path, monkeypatch):
    path = tmp_path / "run.toml"
    path.write_text("theirs\n", encoding="utf-8")
    real_exists, real_link = Path.exists, Path.is_symlink
    # The file appears just after the check: exists() still says no.
    monkeypatch.setattr(Path, "exists", lambda self: False if self == path else real_exists(self))
    monkeypatch.setattr(Path, "is_symlink", lambda self: False if self == path else real_link(self))
    with pytest.raises(FileExistsError):
        settings_module.write_settings({"common": {"outlier_limit": 4.0}}, path)
    assert path.read_text(encoding="utf-8") == "theirs\n"
    assert [p.name for p in tmp_path.iterdir()] == ["run.toml"]  # no checked copy left


def test_saving_without_overwrite_writes_a_new_file(tmp_path):
    path = settings_module.write_settings({"common": {"outlier_limit": 4.0}}, tmp_path / "a.json")
    assert json.loads(path.read_text(encoding="utf-8"))["common"]["outlier_limit"] == 4.0
    assert [p.name for p in tmp_path.iterdir()] == ["a.json"]


def test_a_folder_without_hard_links_still_creates_exclusively(tmp_path, monkeypatch):
    import os

    def no_links(*args, **kwargs):
        raise OSError("hard links not supported")

    monkeypatch.setattr(os, "link", no_links)
    # Review finding 8: the content arrives by one rename over the empty claim, never by
    # writing into the file in place.
    real_replace, seen = os.replace, []

    def replace(src, dst):
        if Path(dst).name == "a.toml":
            seen.append((Path(src).name, Path(dst).read_bytes()))
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    path = settings_module.write_settings({"common": {"outlier_limit": 4.0}}, tmp_path / "a.toml")
    assert "outlier_limit = 4.0" in path.read_text(encoding="utf-8")
    assert len(seen) == 1 and seen[0][0].startswith(".a.") and seen[0][1] == b""
    assert [p.name for p in tmp_path.iterdir()] == ["a.toml"]
    with pytest.raises(FileExistsError):
        settings_module.write_settings({"common": {}}, path)
