"""The Cellpose notebook file, and its cells run headless on a synthetic run with a stand-in model.

Cellpose is not installed in CI, so the cells run in one namespace (as in a kernel) against the
stand-in of ``tests/cellpose_stub.py``, each step's form filled in and its button pressed; the
install cell is run with the package installer replaced in ``test_notebook_cellpose_install.py``.
Like ``test_notebook_file.py`` this checks the file's shape (code hidden, Markdown above every
code cell, the pins) and what the cells do. The forms themselves:
``test_notebook_cellpose_form.py``.
"""

import html
import json
import re
import urllib.error
from pathlib import Path

import numpy as np
import pytest
import tifffile

from cellpose_stub import custom_model, install
from morphobricks_preprocessing import notebook_cellpose
from morphobricks_preprocessing import segmentation_cellpose as cp
from morphobricks_preprocessing.manifest import MANIFEST_FILENAME
from morphobricks_preprocessing.notebook_cellpose_preview import MaskResult, channel_figure
from morphobricks_preprocessing.segmentation_record import read_record
from notebook_pin import (
    check_pin_holds_this_code,
    code_sources,
    install_setting,
    notebook_modules,
)
from test_segmentation_handoff import MASKS_SECTION

ROOT = Path(__file__).parents[1]
NOTEBOOK = ROOT / "notebooks/MorphoBricks_Cellpose.ipynb"
VERSIONS = ROOT / "notebooks/notebook_latest_versions.yaml"
INSTALL, DRIVE, OPEN, CHANNELS, MODEL, PREVIEW, BATCH = range(7)
LAST = BATCH
"""The last code cell: the closing *What to do next* cell was removed (owner, 25 Nov 2026)."""
FORMS = {
    OPEN: "open",
    CHANNELS: "channels",
    MODEL: "model",
    PREVIEW: "preview",
    BATCH: "segment",
}
"""The form each step's cell shows (:class:`notebook_cellpose_form.CellposeNotebook`)."""
TITLES = (
    "# @title 1. Install Cellpose and MorphoBricks preprocessing",
    "# @title 2. Mount Google Drive",
    "# @title 3. Open the preprocessing run",
    "# @title 4. Choose the output and the channels",
    "# @title 5. Choose the model and the settings, then load the model",
    "# @title 6. Preview one example result",
    "# @title 7. Segment the whole experiment",
)
HEADINGS = (
    "## **1. Install Cellpose and MorphoBricks preprocessing**",
    "## **2. Mount Google Drive**",
    "## **3. Open the preprocessing run**",
    "## **4. Choose the output and the channels**",
    "## **5. Choose the model and the settings, then load the model**",
    "## **6. Preview one example result**",
    "## **7. Segment the whole experiment**",
)


def notebook():
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))


def source(number):
    return code_sources(NOTEBOOK)[number]


def setting(name):
    return install_setting(source(INSTALL), name)


def run_cell(namespace, number, **fields):
    """Run cell ``number``; for a step with a form, set its ``fields`` and press its button.

    Each field must exist, named as the setting it holds. A refusal the form shows under its
    button is raised again here, the very :class:`CellStop` the step stopped with.
    """
    exec(compile(source(number), f"<cell {number + 1}>", "exec"), namespace)
    if number not in FORMS:
        assert not fields, f"cell {number + 1} has no form"
        return
    form = namespace["workflow"].forms[FORMS[number]]
    for name, value in fields.items():
        assert name in form.fields, f"cell {number + 1} has no field {name}"
        form.fields[name].value = value
    form.button.click()
    if form.stopped is not None:
        raise form.stopped


# the file ---------------------------------------------------------------------------------------


def test_the_notebook_is_an_introduction_and_seven_explained_code_cells():
    nb = notebook()
    assert nb["nbformat"] == 4
    cells = nb["cells"]
    assert [c["cell_type"] for c in cells] == ["markdown", *("markdown", "code") * 7, "markdown"]
    intro = "".join(cells[0]["source"])
    for text in (
        "Cellpose 4.2.1.1",
        "Hugging Face",
        "one time point at a time",
        "more than one Z plane fails",
        "at most three",
        "native scale",
    ):
        assert text in intro
    code = [c for c in cells if c["cell_type"] == "code"]
    assert [c["source"][0].rstrip("\n") for c in code] == list(TITLES)
    for position, (heading, cell) in enumerate(zip(HEADINGS, code, strict=True)):
        assert heading in "".join(cells[1 + 2 * position]["source"]).splitlines()
        assert cells[2 + 2 * position] is cell or cells[2 + 2 * position] == cell
        assert cell["outputs"] == [] and cell["execution_count"] is None
        assert cell["metadata"].get("jupyter", {}).get("source_hidden") is True
        assert cell["metadata"].get("cellView") == "form"
    assert all("\\n" not in "".join(c["source"]) for c in cells if c["cell_type"] == "markdown")


def test_the_cells_stay_thin_the_logic_is_in_the_package():
    for number in range(OPEN, LAST + 1):
        text = source(number)
        assert len(text.splitlines()) < 45
        for other in ("import cellpose", "from cellpose", "import torch", "tifffile", "np."):
            assert other not in text  # nothing here reads, computes or writes pixels
    steps = ("open", "channels", "model", "preview", "segment")
    for number, step in zip(range(OPEN, LAST + 1), steps, strict=True):
        assert source(number).rstrip().endswith(f"workflow.{step}_step()")


def test_the_pins_are_cellpose_4_2_1_1_and_one_preprocessing_commit():
    # Every run: what the pins are, read from the file alone (no Git history).
    assert setting("CELLPOSE_VERSION") == cp.CELLPOSE_VERSION == "4.2.1.1"
    assert re.fullmatch(r"[0-9a-f]{40}", setting("RELEASE_REF"))
    assert setting("REPOSITORY").endswith("CellMigrationLab/morphobricks-preprocessing.git")
    assert "DEVELOPMENT_OVERRIDE = False" in source(INSTALL)


PINNED_NOTEBOOKS = {
    # name: how many leading cells are the Preprocessing notebook's (install, Drive, app),
    # whose local checkouts the pin check follows (#441); 0: every cell checked strictly
    # ("MorphoBricks_Cellpose" is retired after the owner's Colab test and dropped from here.)
    "MorphoBricks_Cellpose": 0,
    "MorphoBricks_Preprocessing": 3,  # its three code cells (install, Drive, app) are all its own
    "MorphoBricks_Preprocessing_Cellpose": 3,
}
"""The notebooks whose ``RELEASE_REF`` the pin-scope check covers (#421, #422, #441): every
notebook of ``notebooks/`` that has one (:func:`test_the_gate_names_every_notebook_with_a_pin`)."""


def test_the_gate_names_every_notebook_with_a_pin():
    # Every run: a notebook with a RELEASE_REF that the release-only freshness gate does not
    # list would let a release PR forget to move its pin (the Preprocessing notebook was
    # missed, still installing an older normalization). A new notebook must be listed here.
    pinned = {
        path.stem
        for path in (ROOT / "notebooks").glob("*.ipynb")
        if any("RELEASE_REF" in code for code in code_sources(path))
    }
    assert pinned >= {"MorphoBricks_Preprocessing", "MorphoBricks_Preprocessing_Cellpose"}
    assert set(PINNED_NOTEBOOKS) == pinned


@pytest.mark.parametrize("name", PINNED_NOTEBOOKS)
def test_the_pin_is_one_preprocessing_commit_and_the_cells_scope_is_derived(name):
    # Every run, no Git history: the pin is one commit of this repository, the install is
    # pinned and what the cells run is derived from them (a PinScopeError otherwise).
    path = ROOT / "notebooks" / f"{name}.ipynb"
    install_cell = code_sources(path)[INSTALL]
    assert re.fullmatch(r"[0-9a-f]{40}", install_setting(install_cell, "RELEASE_REF"))
    repository = install_setting(install_cell, "REPOSITORY")
    assert repository.endswith("CellMigrationLab/morphobricks-preprocessing.git")
    assert "DEVELOPMENT_OVERRIDE = False" in install_cell
    assert notebook_modules(code_sources(path), checkout=PINNED_NOTEBOOKS[name])


@pytest.mark.parametrize("name", PINNED_NOTEBOOKS)
def test_release_only_the_preprocessing_pin_is_a_commit_with_this_code(name):
    # Release runs only (owner, 24 November 2026; ``release_run.py``): the notebook installs
    # the package at RELEASE_REF, so that commit must hold the code the notebook's cells run
    # (every module they import, at any depth), the build's inputs and the install-relevant
    # pyproject.toml, exactly as HEAD has them (issue #421). The release PR moves the pin.
    path = ROOT / "notebooks" / f"{name}.ipynb"
    sources = code_sources(path)
    ref = install_setting(sources[INSTALL], "RELEASE_REF")
    check_pin_holds_this_code(ROOT, ref, sources, checkout=PINNED_NOTEBOOKS[name])


def test_the_version_file_names_the_notebooks_current_version():
    index = dict(
        re.fullmatch(r'"([^"]+)": "([^"]+)"', line).groups()
        for line in VERSIONS.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )
    assert (
        index[NOTEBOOK.stem] == setting("current_version")
        and setting("notebook_name") == NOTEBOOK.stem
    )


def test_the_text_warns_about_the_restarts_the_downloads_and_the_unverified_dinov3_pin():
    text = {n: "".join(c["source"]) for n, c in enumerate(notebook()["cells"])}
    assert "Restart session" in text[1] and "numpy" in text[1]
    assert "restart the runtime" in text[9] and "--no-deps" in text[9]
    assert "not verified against `cpdino`" in text[9] and "22 November 2026" in text[9]
    for number in (0, 9):  # the introduction and cell 5
        assert "flow-threshold quality step to the CPU" in text[number]
        assert "not refused" in text[number] or "is **not refused**" in text[number]
    assert "every parameter and buffer" in text[9]


# the cells run on a synthetic run ----------------------------------------------------------


@pytest.fixture
def cells(mixed_run, monkeypatch, tmp_path):
    state = install(monkeypatch, tmp_path)
    namespace = {}
    return type("C", (), {"ns": namespace, "stub": state, "run": mixed_run})()


def open_and_choose(cells, **extra):
    run = cells.run
    run_cell(cells.ns, OPEN, run_folder=str(run.out), masks_folder=str(run.masks))
    run_cell(cells.ns, CHANNELS, mask_type="Cells")
    picker = cells.ns["workflow"].picker
    ids = extra.get("ids", ("TUB", "DNA"))  # the cell channel, the nuclear channel
    for dropdown, value in zip(picker.dropdowns, ids, strict=True):
        dropdown.value = value
    return picker


def test_the_cells_segment_a_mixed_run_end_to_end(cells):
    run = cells.run
    picker = open_and_choose(cells)
    assert picker.channel_ids == ("TUB", "DNA") and picker.plan is not None
    run_cell(cells.ns, MODEL, device="cpu", diameter="30", batch_size=4)
    workflow = cells.ns["workflow"]
    assert workflow.loaded.name == "cpsam_v2" and workflow.loaded.device == "cpu"
    assert workflow.loaded.file == "cpsam_v2"
    run_cell(cells.ns, PREVIEW)
    assert len(cells.stub.calls) == 1 and not run.masks.exists()  # a preview writes nothing
    run_cell(cells.ns, BATCH)
    result = cells.ns["workflow"].result
    fovs = run.inputs.fovs()
    assert result.counts() == {
        "written": len(fovs),
        "skipped": 0,
        "needs_attention": 0,
        "failed": 0,
    }
    assert len(cells.stub.calls) == 1 + len(fovs)
    table, line = workflow.shown[-2:]  # the table, then the one line of what comes next
    assert all(f.relative_path in table for f in fovs) and "written" in table
    assert "Next: declare [masks.Cells]" in line
    batch = read_record(run.masks, "Cells").batches[0]
    assert batch.channel_ids == ("TUB", "DNA") and batch.parameters["diameter"] == 30.0
    assert batch.parameters["batch_size"] == 4 and batch.device == "cpu"
    assert not list(run.masks.rglob("*.png"))  # the preview figure is never saved
    stored = tifffile.imread(run.masks / "Cells" / fovs[0].relative_path)
    assert stored.dtype.name == "int32" and stored.shape == (8, 8)


def test_a_partial_channel_is_refused_and_the_message_is_shown_verbatim(cells):
    picker = open_and_choose(cells, ids=("DNA", "EXTRA"))
    assert picker.plan is None
    assert "A_SCOPE_INCOMPLETE" in picker.refusal and "EXTRA" in picker.refusal
    assert picker.refusal.startswith("The channel 'EXTRA' is present in 4 of 12 images")
    assert html.escape(picker.refusal) in picker.message.value  # shown to the user, unchanged
    options = [label for label, _ in picker.dropdowns[1].options]
    assert any(
        label.startswith("EXTRA (in ") for label in options
    )  # the dropdown says it is partial
    with pytest.raises(notebook_cellpose.CellStop) as stopped:
        run_cell(cells.ns, MODEL, device="cpu")
    assert str(stopped.value) == picker.refusal and cells.stub.constructed == []


def test_a_blank_diameter_is_the_native_scale_in_the_cell_and_the_record(cells):
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    shown = " ".join(cells.ns["workflow"].shown)
    assert "native scale" in shown and "does not estimate" in shown
    run_cell(cells.ns, BATCH)
    assert all(call.kwargs["diameter"] is None for call in cells.stub.calls)
    assert read_record(cells.run.masks, "Cells").batches[0].parameters["diameter"] is None


@pytest.mark.parametrize("diameter", ["0", "-5", "abc"])
def test_a_diameter_of_zero_stops_the_cell_with_the_reason(cells, diameter):
    open_and_choose(cells)
    with pytest.raises(notebook_cellpose.CellStop, match="diameter"):
        run_cell(cells.ns, MODEL, device="cpu", diameter=diameter)
    assert cells.stub.constructed == []


def test_a_gpu_that_is_not_there_stops_the_cell_and_nothing_loads(cells):
    open_and_choose(cells)
    with pytest.raises(notebook_cellpose.CellStop, match="cuda was asked for but is not available"):
        run_cell(cells.ns, MODEL)  # the form's default device is cuda: no silent CPU
    assert cells.stub.constructed == [] and cells.ns["workflow"].loaded is None


def test_an_unknown_or_missing_model_stops_the_cell_with_no_substitution(cells):
    open_and_choose(cells)
    with pytest.raises(notebook_cellpose.CellStop, match="never substitutes"):
        run_cell(cells.ns, MODEL, device="cpu", custom_model_file="/no/such/model")
    assert cells.stub.constructed == []
    path = custom_model(cells.run.out.parent)
    run_cell(cells.ns, MODEL, device="cpu", custom_model_file=str(path))
    assert cells.ns["workflow"].loaded.name == "my_model"


def test_loading_a_model_downloads_its_weights_and_the_cell_shows_it(cells):
    # Owner (#574): choosing the model and pressing the button is the consent; no tick.
    cells.stub.models_dir.joinpath("cpsam_v2").unlink()
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    fields = cells.ns["workflow"].forms["model"].fields
    assert "download_weights" not in fields and "install_dinov3" not in fields
    assert cells.stub.downloaded == ["cpsam_v2"]
    shown = " ".join(cells.ns["workflow"].shown)
    assert (
        "Downloading cpsam_v2 weights…" in shown and "checked against their pinned SHA-256" in shown
    )


def test_a_failed_download_stops_the_cell_naming_the_model_and_the_source(cells):
    cells.stub.models_dir.joinpath("cpsam").unlink()
    cells.stub.download_fail = urllib.error.URLError("blocked")
    open_and_choose(cells)
    with pytest.raises(notebook_cellpose.CellStop, match="weights of cpsam could not be") as caught:
        run_cell(cells.ns, MODEL, model="cpsam", device="cpu")
    assert "https://huggingface.co/mouseland/cellpose-sam/resolve/" in str(caught.value)
    assert cells.ns["workflow"].loaded is None and cells.stub.constructed == []


def test_the_load_card_says_whether_the_weights_were_downloaded_and_from_where(cells):
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    assert "nothing downloaded" in cells.ns["workflow"].shown[-1]
    cells.stub.models_dir.joinpath("cpsam").unlink()
    run_cell(cells.ns, MODEL, model="cpsam", device="cpu")
    url = "https://huggingface.co/mouseland/cellpose-sam/resolve/" + cp.WEIGHTS_REVISION
    assert f"downloaded now from {url}/cpsam" in cells.ns["workflow"].shown[-1]
    run_cell(cells.ns, BATCH)
    params = read_record(cells.run.masks, "Cells").batches[0].parameters
    assert params["weights_downloaded"] is True and params["weights_source"] == url + "/cpsam"
    assert params["weights_revision"] == cp.WEIGHTS_REVISION


@pytest.mark.parametrize("cell", [PREVIEW, BATCH])
def test_a_channel_choice_refused_after_loading_stops_the_cell_once_and_starts_nothing(cells, cell):
    picker = open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    picker.dropdowns[1].value = "EXTRA"  # the dropdowns change after the model is loaded
    assert picker.plan is None
    with pytest.raises(notebook_cellpose.CellStop) as stopped:
        run_cell(cells.ns, cell)
    assert str(stopped.value) == picker.refusal and "A_SCOPE_INCOMPLETE" in str(stopped.value)
    assert (
        stopped.value.__cause__ is not None and stopped.value.__context__ is stopped.value.__cause__
    )
    assert cells.stub.calls == [] and not cells.run.masks.exists()  # no image, no record
    picker.dropdowns[1].value = "DNA"  # a valid choice again: the cell runs
    run_cell(cells.ns, cell)
    assert len(cells.stub.calls) >= 1


def test_the_preview_figure_uses_the_display_contrast_and_shows_non_finite_pixels():
    stack = np.arange(32, dtype=np.float32).reshape(2, 4, 4)
    stack[0, 0, 0] = np.nan
    labels = np.zeros((4, 4), np.uint16)
    labels[1:3, 1:3] = 1
    result = MaskResult("Cell mask", stack, (("A", "cell"), ("B", "nuclear")), labels, None)
    figure = channel_figure(result)  # the display panels: each channel by its ID and role
    assert [axis.get_title() for axis in figure.axes] == [
        "A (cell, display contrast)",
        "B (nuclear, display contrast)",
    ]
    assert result.objects == 1


def test_failures_are_in_the_final_table_and_the_batch_goes_on(cells):
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")

    def fail_third(stack):
        if len(cells.stub.calls) == 3:
            raise RuntimeError("out of memory")

    cells.stub.fail = fail_third
    run_cell(cells.ns, BATCH)
    result, fovs = cells.ns["workflow"].result, cells.run.inputs.fovs()
    assert result.counts() == {
        "written": len(fovs) - 1,
        "skipped": 0,
        "needs_attention": 0,
        "failed": 1,
    }
    table = cells.ns["workflow"].shown[-2]
    assert "RuntimeError: out of memory" in table and "failed" in table
    run_cell(cells.ns, BATCH)  # again: the written images are skipped, the failed one is redone
    assert cells.ns["workflow"].result.counts() == {
        "written": 1,
        "skipped": len(fovs) - 1,
        "needs_attention": 0,
        "failed": 0,
    }


def test_the_batch_summary_reports_stray_backups_and_deletes_none(cells):
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    folder = cells.run.masks / "Cells"
    folder.mkdir(parents=True)
    stray = folder / ".a.tif.previous.k3j2h1"  # left by a killed overwrite
    stray.write_bytes(b"earlier")
    unfinished = folder / ".b.tif.z9y8x7.tmp"  # left by a killed write (#760)
    unfinished.write_bytes(b"x" * 2048)
    run_cell(cells.ns, BATCH)
    shown = cells.ns["workflow"].shown
    assert any("Copies of earlier masks" in card and stray.name in card for card in shown)
    assert any(
        "Unfinished masks" in card and f"{unfinished.name} (2.0 KiB)" in card for card in shown
    )
    assert stray.read_bytes() == b"earlier" and unfinished.stat().st_size == 2048


def test_a_preview_names_an_image_of_the_run_or_is_refused(cells):
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    run_cell(cells.ns, PREVIEW)  # the form offers only the run's images
    with pytest.raises(notebook_cellpose.CellStop, match="not an image of this run"):
        cells.ns["workflow"].preview("nowhere.tif")  # the method still refuses another
    cells.stub.calls.clear()
    name = cells.run.inputs.fovs()[3].relative_path
    run_cell(cells.ns, PREVIEW, preview_image=name)
    assert name in cells.ns["workflow"].shown[-1] and len(cells.stub.calls) == 1


def test_a_cell_run_too_early_says_what_to_do_first(cells):
    with pytest.raises(RuntimeError, match="Run cell 3 first"):  # the notebook's own cell text
        run_cell(cells.ns, CHANNELS)
    run_cell(cells.ns, OPEN, run_folder=str(cells.run.out), masks_folder=str(cells.run.masks))
    # The component names the step's button, never a cell number (#463 review).
    with pytest.raises(RuntimeError, match="Press Choose the channels first"):
        run_cell(cells.ns, MODEL)
    with pytest.raises(RuntimeError, match="Press Load the model first"):
        run_cell(cells.ns, BATCH)


def test_a_run_folder_that_is_not_a_run_stops_the_cell_with_the_reason(cells, tmp_path):
    with pytest.raises(notebook_cellpose.CellStop):
        run_cell(
            cells.ns, OPEN, run_folder=str(tmp_path / "nothing"), masks_folder=str(tmp_path / "m")
        )
    with pytest.raises(notebook_cellpose.CellStop, match="masks folder"):
        run_cell(cells.ns, OPEN, run_folder=str(cells.run.out), masks_folder=" ")
    with pytest.raises(notebook_cellpose.CellStop, match="inside"):
        run_cell(
            cells.ns,
            OPEN,
            run_folder=str(cells.run.out),
            masks_folder=str(cells.run.experiment / "masks"),
        )
        run_cell(cells.ns, CHANNELS, mask_type="Cells")


def test_a_mask_type_preprocessing_would_refuse_stops_the_cell(cells):
    run_cell(cells.ns, OPEN, run_folder=str(cells.run.out), masks_folder=str(cells.run.masks))
    with pytest.raises(notebook_cellpose.CellStop):
        run_cell(cells.ns, CHANNELS, mask_type="NA")


def test_one_line_after_the_batch_says_what_comes_next_and_the_masks_pass_a_rerun(cells):
    # The closing "What to do next" cell is gone (owner, 25 November 2026): one line under the
    # batch keeps what is essential, the declaration and the rerun with the masks folder.
    from described_tree import check_masks, run_described
    from description_tree import MAPPING
    from morphobricks_preprocessing.run_inputs import RunInputs
    from morphobricks_preprocessing.segmentation_handoff import images_to_segment

    run = cells.run
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    run_cell(cells.ns, BATCH)
    text = html.unescape(cells.ns["workflow"].shown[-1])
    for needle in ("Next: declare [masks.Cells]", "representation = ", str(run.masks)):
        assert needle in text
    assert "What to do next" not in text
    (run.out / "morphobricks.toml").write_bytes(run.data + MASKS_SECTION)
    again = run_described(run.experiment, MAPPING, output_folder=run.out, masks_folder=run.masks)
    assert again.written, [(i.code, i.message) for i in again.issues]
    # Nothing about the masks; the example has a stain that two of its repeats lack.
    codes = [i.code for i in again.issues]
    assert codes == ["channel_missing_from_repeats", "W_AXIS_UNCALIBRATED"]
    reopened = RunInputs.open(check_masks(run.out))
    assert reopened.mask_types() == ("Cells",)
    assert images_to_segment(reopened, "Cells", run.masks) == ()
    assert (run.out / MANIFEST_FILENAME).is_file()
