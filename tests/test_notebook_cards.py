"""PP-10: the notebook's cards for calibration, design, recorded inputs, report and lock.

The notebook catches up with the command line and API of PP-7, PP-8, PP-8b and PP-8c, with
the same functions: the check writes its report; pixel sizes are shown with their source and
stated through ``update_calibration``; the pairing is a draft answer (SWEEP-PP); the run step
shows the mode, the images read at once (worker threads) and the input changes; a run that
stops says what it wrote; a stale lock is removed only on an explicit click, never one of a
process still running here.
"""

import json
import os
import socket

import numpy as np
import pytest
import tifffile

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from described_tree import describe_tree
from morphobricks_preprocessing import notebook_style as ui  # noqa: E402
from morphobricks_preprocessing.calibration import Calibration, calibration_entry  # noqa: E402
from morphobricks_preprocessing.notebook_options import default_max_ram_gib  # noqa: E402
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook  # noqa: E402
from morphobricks_preprocessing.run import LOCK_FILENAME, write_calibration  # noqa: E402
from morphobricks_preprocessing.run.execution import read_execution  # noqa: E402
from run_files import check_outputs, finished_pid  # noqa: E402
from tiff_tree import write_data, write_plain  # noqa: E402

HEADER = {"PhysicalSizeX": 0.5, "PhysicalSizeY": 0.5, "PhysicalSizeZ": 0.43}


@pytest.fixture
def experiment(tmp_path):
    root = tmp_path / "exp"
    rng = np.random.default_rng(0)
    for rel in ["ctrl/rep1/a.tif", "ctrl/rep2/a.tif", "drug/rep1/a.tif", "drug/rep2/a.tif"]:
        write_data(root / rel, rng.integers(0, 200, (2, 16, 16), dtype=np.uint8), axes="TYX")
    return root


def output_of(root):
    return root.parent / f"{root.name}_MorphoBricks_Preprocessing"


def checked(root, **kwargs):
    """Check the folder of an experiment described and saved first (every run is described)."""
    describe_tree(root, kwargs.get("output_folder") or None)
    nb = PreprocessingNotebook(str(root), **kwargs)
    for step in (nb.welcome, nb.folder_step, nb.axis_step, nb.run_step, nb.results_step):
        step()
    nb.check_button.click()
    return nb


def confirm_axes(nb):
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()


def ready(root, **kwargs):
    """Check the described folder and confirm the axis roles: the run is ready."""
    nb = checked(root, **kwargs)
    confirm_axes(nb)
    assert not nb.run_button.disabled
    return nb


def hold_lock(output, pid, host=None):
    output.mkdir(parents=True, exist_ok=True)
    holder = {
        "host": host or socket.gethostname(),
        "pid": pid,
        "started_at": "2026-11-02T10:00:00+00:00",
    }
    (output / LOCK_FILENAME).write_text(json.dumps(holder), encoding="utf-8")


# 4. The check writes its report and the design template, as the command line's check -----


def test_the_check_writes_its_report_and_no_design(experiment):
    nb = checked(experiment)
    output = output_of(experiment)
    assert check_outputs(output, notebook=True)  # the report and the headers record, beside
    # the published description
    assert "The check wrote its report" in nb.check_report.where.value
    assert "discovery_report.txt" in nb.check_report.where.value
    assert ui.is_visible(nb.check_report.box)
    assert "MorphoBricks preprocessing report: check, stopped" in nb.check_report.text.value
    assert not (output / "experiment_design.csv").exists()  # derived by the run only


def test_an_embedded_check_without_the_output_card_writes_nothing(experiment):
    nb = PreprocessingNotebook(str(experiment))
    nb.folder_step(show_output=False, show_design=False)
    nb.check_button.click()
    assert nb.preflight.ok
    assert not output_of(experiment).exists()
    assert nb.check_report.where.value == ""


def test_the_check_without_the_design_card_writes_the_report_only(experiment):
    nb = PreprocessingNotebook(str(experiment))
    nb.folder_step(show_design=False)
    nb.check_button.click()
    output = output_of(experiment)
    assert (output / "discovery_report.json").is_file()
    assert not (output / "experiment_design.csv").exists()


def test_a_check_that_cannot_write_its_report_still_shows_its_results(experiment, monkeypatch):
    from morphobricks_preprocessing import dataset_check  # the notebook writes check's report

    def read_only(*args, **kwargs):
        raise PermissionError("read-only output folder")

    monkeypatch.setattr(dataset_check, "write_check_report", read_only)
    nb = checked(experiment)
    assert nb.preflight.ok and ui.is_visible(nb.labels_card)
    assert "could not write its report" in nb.check_report.where.value
    assert "Cannot write the check report" in nb.details.value


# 2. Design answers through design_edit, saved under the lock ------------------------------


def test_the_check_writes_nothing_in_an_output_folder_inside_the_recorded_masks(
    experiment, monkeypatch
):
    from morphobricks_preprocessing.run import output_guard

    monkeypatch.setattr(output_guard, "recorded_masks_of", lambda folder: output_of(experiment))
    nb = checked(experiment)
    assert not output_of(experiment).exists()
    assert "The check wrote nothing." in nb.check_report.where.value
    assert "inside the masks folder" in nb.check_report.where.value
    assert not ui.is_visible(nb.folder_lock.card)


# 1 and 7. Pixel sizes with their source, stated through update_calibration -------------------


def projections(tmp_path):
    root = tmp_path / "exp"
    rng = np.random.default_rng(0)
    for rel in ["ctrl/a.ome.tif", "drug/a.ome.tif"]:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = rng.integers(0, 4000, (2, 8, 8), dtype=np.uint16)
        tifffile.imwrite(
            path, data, ome=True, photometric="minisblack", metadata={"axes": "CYX", **HEADER}
        )
    return root


def test_the_calibration_card_shows_each_size_with_its_source(tmp_path):
    nb = checked(projections(tmp_path))
    assert ui.is_visible(nb.calibration_card)
    table = nb.calibration_table.value
    assert "0.5 micrometer (header)" in table
    assert "2 images" in table
    # The folder check cannot know the roles yet: the header's z-step is shown, with a note.
    assert "0.43 micrometer (header)" in table
    assert "until the axis roles are confirmed" in table


def test_confirmed_roles_show_no_size_for_an_axis_the_images_lack(tmp_path):
    nb = checked(projections(tmp_path))
    confirm_axes(nb)
    table = nb.calibration_table.value
    assert "0.43" not in table and "no such axis" in table
    assert "With the confirmed axis roles" in table
    nb.confirm_button.click()  # undo: the roles may change again
    assert "0.43 micrometer (header)" in nb.calibration_table.value


def test_a_stated_size_is_written_with_the_calibrate_api_and_shown(tmp_path):
    root = projections(tmp_path)
    nb = checked(root)
    nb.calibration_target.value = "ctrl"
    nb.calibration_axes.value = "XY"
    nb.calibration_size.value = "0.25"
    nb.calibration_state.click()
    text = (output_of(root) / "calibration.csv").read_text(encoding="utf-8")
    assert "ctrl,X,0.25,micrometer" in text and "ctrl,Y,0.25,micrometer" in text
    table = nb.calibration_table.value
    assert "0.25 micrometer (stated)" in table and "0.5 micrometer (header)" in table
    assert "calibration_differs_from_header" in nb.calibration_issues.value.replace(" ", "_")
    assert nb.labels_confirmed.value  # the answers given so far are kept
    nb.calibration_unit.value = "pixels"
    assert nb.calibration_size.disabled
    nb.calibration_target.value = "."
    nb.calibration_axes.value = "Z"
    nb.calibration_state.click()
    assert ".,Z,,pixels" in (output_of(root) / "calibration.csv").read_text(encoding="utf-8")
    assert "pixels (stated)" in nb.calibration_table.value
    confirm_axes(nb)
    assert "calibration axis absent" in nb.calibration_issues.value
    nb.confirm_button.click()
    nb.calibration_axes.value = "XY"
    nb.calibration_target.value = "ctrl"
    nb.calibration_remove.click()
    assert "0.25" not in nb.calibration_table.value


def test_a_wrong_statement_changes_nothing_and_says_why(tmp_path):
    root = projections(tmp_path)
    nb = checked(root)
    nb.calibration_size.value = "-1"
    nb.calibration_state.click()
    assert "Nothing was changed" in nb.calibration_message.value
    assert not (output_of(root) / "calibration.csv").exists()
    nb.calibration_size.value = "0.3"
    nb.calibration_target.value = "elsewhere"
    nb.calibration_state.click()
    assert "calibration target not found" in nb.calibration_issues.value
    assert not nb.preflight.ok


# 3 and 4. Mode, input changes, and what a run wrote --------------------------------------


def test_the_run_step_names_the_mode_and_the_input_changes(experiment):
    # A second image in ctrl/rep1, so excluding one leaves its declared unit an image.
    write_data(experiment / "ctrl/rep1/b.tif", np.zeros((2, 16, 16), np.uint8), axes="TYX")
    nb = ready(experiment)
    assert "No earlier run was found" in nb.plan.value
    nb.mode.value = "full"
    assert "Mode <b>full</b>" in nb.plan.value
    nb.mode.value = "restart"
    result = nb.run()
    assert result.written and "Mode: <b>restart</b>" in nb.run_status.value
    assert nb.report_link.widget.outputs and nb.run_report.where.value == ""  # the page
    nb.exclude.value = "ctrl/rep1/b.tif"
    nb._refresh_run_step()
    assert "Inputs that differ from those of the earlier run" in nb.plan.value
    assert "<b>exclude</b>: none → ctrl/rep1/b.tif" in nb.plan.value
    assert "the rows of newly excluded images are removed" in nb.plan.value
    nb.mode.value = "full"
    result = nb.run()
    assert result.written and result.mode == "full"
    assert "Inputs that differ from the earlier run" in nb.run_status.value
    assert "<b>exclude</b>" in nb.run_status.value and "Mode: <b>full</b>" in nb.run_status.value


def test_the_content_verification_box_is_on_by_default_and_an_opt_out_is_recorded(experiment):
    # Review of rc4 (I3): the notebook exposes the strict reuse rule of the run; on by default
    # (#159), and unticking it is an explicit opt-out the manifest records.
    nb = ready(experiment)
    assert nb.verify_content.value
    nb.verify_content.value = False
    assert "<b>verify_content</b>" not in nb.plan.value  # no earlier run yet
    result = nb.run()
    assert result.written
    manifest = json.loads((output_of(experiment) / "run_manifest.json").read_text("utf-8"))
    assert manifest["settings"]["verify_content"] is False
    assert not any("content_sha256" in entry for entry in manifest["files"])
    nb.verify_content.value = True
    assert "<b>verify_content</b>: False → True" in nb.plan.value
    assert not checked(experiment).verify_content.value  # filled from the earlier run


def _texts(widget):
    """Return the text value of every widget under ``widget``."""
    own = [widget.value] if isinstance(getattr(widget, "value", None), str) else []
    return own + [t for child in getattr(widget, "children", ()) for t in _texts(child)]


def _spy_run(monkeypatch):
    """Record the ``RunMode`` every notebook run passes to ``run_experiment``."""
    import morphobricks_preprocessing.dataset_run as module  # the notebook runs the plan

    modes, real = [], module.run_experiment

    def spy(*args, **kwargs):
        modes.append(kwargs["mode"])
        return real(*args, **kwargs)

    monkeypatch.setattr(module, "run_experiment", spy)
    return modes


def _memory(monkeypatch, available):
    """Make the notebook read ``available`` bytes as this computer's available memory."""
    import morphobricks_preprocessing.notebook_run as module
    import morphobricks_preprocessing.run.workers as workers

    monkeypatch.setattr(module, "available_memory", lambda: available)
    monkeypatch.setattr(workers, "available_memory", lambda: available)  # the run's default


def test_auto_with_half_the_available_memory_is_the_default_and_1_is_serial(
    experiment, monkeypatch
):
    # Issue #107 in the notebook (owner, 16 November 2026): Auto by default, under a cap of
    # half the memory available at start (Auto alone bounds only by the CPUs); the CLI stays 1.
    _memory(monkeypatch, 9 * 2**30)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    assert nb.workers.value == "auto" and [v for _, v in nb.workers.options] == [1, 2, 4, 8, "auto"]
    assert ui.is_visible(nb.max_ram_box) and nb.max_ram_gib.value == 4.5
    shown = _texts(nb.settings_card)
    assert any("outputs are byte-identical" in t and "GIL" in t for t in shown)
    assert any("Default: 4.5 GiB, half of the 9.0 GiB" in t for t in shown)
    auto = nb.run()
    # Review br blocker 1: the notebook shows the default but does not give it; the run plans
    # its own (Auto under half the memory available when it starts) and records it.
    assert (modes[-1].workers, modes[-1].max_ram) == (None, None)
    record = read_execution(auto.output_folder)
    assert (record["workers_chosen"], record["max_ram"]) == ("default", round(4.5 * 2**30))
    assert auto.written and 1 <= auto.workers <= 4
    assert f"Images read at once (worker threads): <b>{auto.workers}</b>" in nb.run_status.value
    table = auto.csv_path.read_bytes()
    nb.mode.value = "full"  # every image read again, one after another
    nb.workers.value = 1
    assert not ui.is_visible(nb.max_ram_box)
    serial = nb.run()
    assert (modes[-1].name, modes[-1].workers, modes[-1].max_ram) == ("full", 1, None)
    assert serial.workers == 1
    assert "Images read at once (worker threads): <b>1</b>" in nb.run_status.value
    assert serial.csv_path.read_bytes() == table  # the same bytes as the Auto run
    nb.workers.value = 4
    four = nb.run()
    assert (modes[-1].workers, modes[-1].max_ram, four.workers) == (4, None, 4)
    assert four.csv_path.read_bytes() == table


@pytest.mark.parametrize("available", [None, 2**29])
def test_without_a_usable_memory_reading_the_notebook_starts_serial(
    experiment, monkeypatch, available
):
    _memory(monkeypatch, available)  # unknown, or a half below 0.5 GiB
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    assert nb.workers.value == 1 and not ui.is_visible(nb.max_ram_box)
    assert nb.max_ram_gib.value == 0
    assert any("starts with one image at a time" in t for t in _texts(nb.settings_card))
    result = nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == (None, None)  # the run's own default
    record = read_execution(result.output_folder)
    reason = "memory_unknown" if available is None else "default_cap_below_minimum"
    assert (record["workers"], record["serial_reason"]) == (1, reason)


def test_the_cap_is_passed_only_with_auto_and_0_is_no_cap(experiment, monkeypatch):
    _memory(monkeypatch, 16 * 2**30)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    nb.max_ram_gib.value = 8
    nb.workers.value = 2
    nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == (2, None)  # the cap is Auto's only
    nb.workers.value = "auto"
    assert ui.is_visible(nb.max_ram_box)
    nb.mode.value = "full"
    nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == ("auto", 8 * 2**30)
    nb.max_ram_gib.value = 0  # no cap: Auto bounded by the CPUs only
    nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == ("auto", None)


def _large_images(monkeypatch, size=300 * 2**20):
    """Make every image's working-memory estimate ``size`` bytes, in the run and the notebook."""
    import morphobricks_preprocessing.run.workers as workers

    monkeypatch.setattr(workers, "layout_memory", lambda layout, bin_count: size)


SERIAL_NOTE = (
    "Images read at once: 1, because the default memory cap (0.5 GiB) is smaller than the "
    "largest image (0.6 GiB); outputs are identical for any number."
)


def test_the_default_starts_at_1_when_its_cap_cannot_hold_the_largest_image(
    experiment, monkeypatch
):
    # D4b: a 1 GiB machine gives a 0.5 GiB default cap; an image needing 300 MiB (and the
    # 256 MiB the run keeps) is over it, so Auto would stop with image_over_max_ram.
    _memory(monkeypatch, 2**30)
    _large_images(monkeypatch)
    modes = _spy_run(monkeypatch)
    nb = ready(experiment)
    assert nb.workers.value == 1 and nb.max_ram_gib.value == 0.5
    assert SERIAL_NOTE in nb.workers_note.value
    serial = nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == (None, None)  # the run decides (br B1)
    assert serial.written and serial.workers == 1
    assert not any(i.code == "image_over_max_ram" for i in serial.issues)
    assert [i.code for i in serial.issues if i.code == "default_cap_read_serially"] == [
        "default_cap_read_serially"
    ]  # decision 36: reported, never silent
    table = serial.csv_path.read_bytes()
    nb.mode.value = "full"
    nb.workers.value = "auto"  # the user's own choice, with a cap that holds the images
    nb.max_ram_gib.value = 4
    assert nb.workers_note.value == ""
    auto = nb.run()
    assert (modes[-1].workers, modes[-1].max_ram) == ("auto", 4 * 2**30)
    assert auto.written and auto.csv_path.read_bytes() == table  # identical for any number


def test_the_default_stays_auto_when_its_cap_holds_the_largest_image(experiment, monkeypatch):
    _memory(monkeypatch, 2 * 2**30)  # a 1 GiB cap holds 300 MiB and the run's 256 MiB
    _large_images(monkeypatch)
    nb = ready(experiment)
    assert nb.workers.value == "auto" and nb.workers_note.value == ""
    assert nb.run().written


@pytest.mark.parametrize("chosen", ["cap", "workers"])
def test_values_the_user_set_are_kept_with_their_refusal(experiment, monkeypatch, chosen):
    _memory(monkeypatch, 2**30)
    _large_images(monkeypatch)
    modes = _spy_run(monkeypatch)
    nb = checked(experiment)
    if chosen == "cap":
        nb.max_ram_gib.value = 0.4  # the user's cap, set before the scan is known
    else:
        nb.workers.value = 2
        nb.workers.value = "auto"  # the user's Auto under the default cap
    confirm_axes(nb)
    assert nb.workers.value == "auto" and nb.workers_note.value == ""
    result = nb.run()
    assert modes[-1].workers == "auto" and not result.written
    assert [i.code for i in result.issues if i.severity == "error"] == ["image_over_max_ram"]


def test_the_cap_line_says_physical_memory_where_that_is_the_figure(experiment, monkeypatch):
    import morphobricks_preprocessing.notebook_run as module

    _memory(monkeypatch, 9 * 2**30)
    monkeypatch.setattr(module, "memory_is_physical", lambda: True)  # macOS
    shown = _texts(ready(experiment).settings_card)
    line = next(t for t in shown if "Default: 4.5 GiB" in t)
    assert "half of the 9.0 GiB of physical memory this computer has" in line
    assert "available" not in line


def test_memory_is_physical_only_without_an_available_figure(tmp_path):
    from morphobricks_preprocessing.run.workers import memory_is_physical

    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal: 100 kB\nMemAvailable: 50 kB\n", encoding="ascii")
    assert not memory_is_physical(meminfo)
    assert memory_is_physical(tmp_path / "none") is (os.name != "nt")


@pytest.mark.parametrize(
    ("available", "expected"),
    [(None, None), (2**30 - 1, None), (2**30, 0.5), (9 * 2**30, 4.5), (int(15.99 * 2**30), 7.9)],
)
def test_the_default_cap_is_half_the_available_memory_rounded_down(available, expected):
    assert default_max_ram_gib(available) == expected


def test_the_plan_reads_the_calibration_the_run_reads(experiment):
    """A ``calibration.csv`` edited after the check (e.g. by ``calibrate``) is in the plan."""
    nb = ready(experiment)
    assert nb.run().written
    output = output_of(experiment)
    write_calibration(Calibration((calibration_entry(".", "X", 0.7, "um"),)), output)
    planned = nb._planned_changes(output.resolve())
    assert [change.name for change in planned] == ["calibration"]
    assert nb.run().input_changes == planned


def test_the_plan_names_the_mask_changes_the_run_names(experiment, tmp_path):
    """The masks folder and mask axes given, changed or dropped: plan and run agree (PP-10c)."""
    first, second = tmp_path / "masks_a", tmp_path / "masks_b"
    for folder in (first, second):
        for rel in ["ctrl/rep1/a.tif", "ctrl/rep2/a.tif", "drug/rep1/a.tif", "drug/rep2/a.tif"]:
            write_plain(folder / "cells" / rel, np.ones((2, 16, 16), np.uint16))  # IYX
    describe_tree(experiment, None, masks_folder=first, mask_axes={"cells": "TYX"})
    nb = PreprocessingNotebook(str(experiment))
    for step in (nb.folder_step, nb.axis_step, nb.run_step):
        step()
    nb.masks_folder.value = str(first)
    nb.check_button.click()
    nb._mask_choices["cells"].value = "TYX"  # stated as --mask-axes cells=TYX
    nb.masks_button.click()
    confirm_axes(nb)
    assert nb.run().written
    output = output_of(experiment).resolve()
    assert nb._planned_changes(output) == ()
    nb.masks_folder.value = str(second)  # a new masks folder: its statements start over
    nb.masks_button.click()  # paired with the new folder: asked again, not preset (#484)
    assert nb._mask_choices["cells"].value == "" and nb.run_button.disabled
    nb._mask_choices["cells"].value = "TYX"
    nb.masks_button.click()
    planned = nb._planned_changes(output)
    # The statement is the new folder's own: named against none kept, not the old folder's.
    assert [(change.name, change.recorded) for change in planned] == [
        ("masks_folder", first.resolve().as_posix()),
        ("mask_axes", "none"),
    ]
    assert nb.run().input_changes == planned
    nb.masks_folder.value = ""
    nb.masks_drop.click()  # explicit, as --no-masks
    nb.masks_button.click()
    planned = nb._planned_changes(output)
    assert [(change.name, change.given) for change in planned] == [
        ("masks_folder", "none (dropped)")
    ]
    assert nb.run().input_changes == planned


def test_a_stopped_run_says_it_wrote_its_report(experiment):
    nb = ready(experiment)
    (experiment / "drug/rep2/a.tif").write_bytes(b"no longer an image")
    result = nb.run()
    assert not result.written and result.report_written
    assert "The run stopped: no table or manifest was written." in nb.run_status.value
    assert "Its report was written" in nb.run_status.value
    assert "The run wrote its report" in nb.run_report.where.value
    assert not (output_of(experiment) / "plane_histograms.parquet").exists()


# 5. The stale-lock button ---------------------------------------------------------------


def test_a_stale_lock_is_removed_only_on_the_button(experiment):
    nb = ready(experiment)
    output = output_of(experiment)
    pid = finished_pid()
    hold_lock(output, pid)
    result = nb.run()
    assert not result.written and not result.report_written
    assert "Nothing was written." in nb.run_status.value
    assert ui.is_visible(nb.run_lock.card)
    holder = nb.run_lock.holder.value
    assert socket.gethostname() in holder and str(pid) in holder and "2026-11-02T10:00" in holder
    assert "one session per output folder" in nb.run_lock.card.children[2].value
    assert (output / LOCK_FILENAME).exists()  # nothing is removed without the click
    nb.run_lock.button.click()
    assert not (output / LOCK_FILENAME).exists()
    assert "The lock of the stopped run was removed" in nb.run_lock.result.value
    assert nb.run().written
    assert not ui.is_visible(nb.run_lock.card)


def test_the_button_removes_only_the_lock_it_names(experiment):
    """A lock taken by another run after the card was shown is named, not removed."""
    nb = ready(experiment)
    output = output_of(experiment)
    hold_lock(output, finished_pid())
    assert not nb.run().written
    hold_lock(output, 4242, host="another-computer")
    nb.run_lock.button.click()
    assert (output / LOCK_FILENAME).exists()
    assert "Nothing was removed" in nb.run_lock.result.value
    assert "another-computer" in nb.run_lock.holder.value and "4242" in nb.run_lock.holder.value
    nb.run_lock.button.click()  # the user has now seen this holder too
    assert not (output / LOCK_FILENAME).exists()


@pytest.mark.skipif(os.name != "posix", reason="only POSIX can tell a process runs")
def test_the_lock_of_a_process_running_here_is_kept(experiment):
    nb = checked(experiment)
    output = output_of(experiment)
    hold_lock(output, os.getpid())
    nb.check_button.click()
    assert ui.is_visible(nb.folder_lock.card)
    nb.folder_lock.button.click()
    assert (output / LOCK_FILENAME).exists()
    assert "The lock was kept" in nb.folder_lock.result.value
    assert str(os.getpid()) in nb.folder_lock.result.value


# 8. The preview of roles not confirmed yet ------------------------------------------------


def test_the_preview_says_whether_its_roles_are_confirmed(experiment):
    nb = checked(experiment)
    nb.preview_button.click()
    assert "Preview of the roles above, not confirmed yet" in nb.preview_caption.value
    assert "Nothing is written" in nb.preview_caption.value
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert "Preview with the confirmed axis roles" in nb.preview_caption.value
