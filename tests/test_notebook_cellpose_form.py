"""The Cellpose notebook's forms: every setting a widget, in Colab, JupyterLab and LabConstrictor.

The cells once took their settings through Colab form fields (``# @param``), which are plain
comments elsewhere. Each step's cell now shows a form (``notebook_cellpose_form``); these tests
check that every field reaches the workflow as given, that the safety defaults and refusals are
unchanged, and that the cells run in a plain Jupyter kernel.
"""

import html
import json
from pathlib import Path

import ipywidgets as widgets
import pytest

from cellpose_stub import install
from morphobricks_preprocessing import notebook_cellpose
from morphobricks_preprocessing import notebook_cellpose_fields as fields_module
from morphobricks_preprocessing import notebook_cellpose_form as form_module
from morphobricks_preprocessing import segmentation_cellpose as cp
from morphobricks_preprocessing.notebook_cellpose_form import STOPPED, CellposeNotebook
from morphobricks_preprocessing.segmentation_record import DEVICES, read_record
from test_notebook_cellpose import (
    BATCH,
    CHANNELS,
    DRIVE,
    MODEL,
    NOTEBOOK,
    OPEN,
    open_and_choose,
    run_cell,
    source,
)

ROOT = Path(__file__).parents[1]
NOTEBOOKS = sorted((ROOT / "notebooks").glob("*.ipynb"))


@pytest.fixture
def cells(mixed_run, monkeypatch, tmp_path):
    state = install(monkeypatch, tmp_path)
    return type("C", (), {"ns": {}, "stub": state, "run": mixed_run})()


def shown_forms():
    """Return a workflow with every step's form shown (nothing pressed)."""
    workflow = CellposeNotebook()
    for step in ("open", "channels", "model", "preview", "segment"):
        getattr(workflow, f"{step}_step")()
    return workflow


def walk(widget):
    """Yield ``widget`` and every widget inside it."""
    yield widget
    for child in getattr(widget, "children", ()):
        yield from walk(child)


# no Colab form fields --------------------------------------------------------------------------


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.stem)
def test_no_notebook_has_a_colab_form_field(path):
    """A ``# @param`` is a comment outside Colab: a user there would have to edit code."""
    assert len(NOTEBOOKS) == 3  # Preprocessing, Cellpose, Preprocessing_Cellpose (#441)
    for cell in json.loads(path.read_text(encoding="utf-8"))["cells"]:
        text = "".join(cell["source"])
        assert "@param" not in text and "@markdown" not in text, text[:80]


# the forms ------------------------------------------------------------------------------------


def test_the_forms_start_with_the_former_defaults():
    forms = shown_forms().forms
    value = {name: f.value for form in forms.values() for name, f in form.fields.items()}
    assert value == {
        "run_folder": "",
        "masks_folder": "",
        "output": "cells",
        "mask_type": "Cells",
        "nuclei_mask_type": "Nuclei",  # shown for the output Both (#440)
        "model": "cpsam_v2",
        "custom_model_file": "",
        "device": "cuda",  # never chosen for the user: an unavailable GPU is refused
        "diameter": "",
        "flow_threshold": 0.4,
        "cellprob_threshold": 0.0,
        "batch_size": 8,
        "separate_nuclei": False,  # Both: one model and settings for both by default (#440)
        "nuclei_model": "cpsam_v2",
        "nuclei_custom_model_file": "",
        "nuclei_diameter": "",
        "nuclei_flow_threshold": 0.4,
        "nuclei_cellprob_threshold": 0.0,
        "nuclei_batch_size": 8,
        "preview_image": None,  # no run is open: the dropdown is empty
        "preview_time_point": 1,  # a time-lapse's time point, from 1 (#744)
        "overwrite": False,
    }
    assert set(forms["model"].fields["device"].options) == set(DEVICES)
    assert tuple(forms["model"].fields["model"].options) == cp.BUILTIN_MODELS


def test_every_field_reaches_the_workflow_as_given(monkeypatch):
    calls = []
    steps = ("open", "choose_channels", "set_settings", "load", "preview", "run")
    for name in steps:
        monkeypatch.setattr(
            CellposeNotebook, name, lambda self, *a, name=name, **_: calls.append((name, a))
        )
    forms = shown_forms().forms
    values = {
        "run_folder": " '/data/run' ",  # tidied as pasted (clean_path); the workflow checks it
        "masks_folder": "/data/masks",
        "output": "nuclei",
        "mask_type": "Nuclear",
        "nuclei_mask_type": "Nuclear2",
        "model": "cpdino",
        "custom_model_file": "/models/mine",
        "device": "mps",
        "diameter": "17.5",
        "flow_threshold": 0.7,
        "cellprob_threshold": -1.5,
        "batch_size": 3,
        "separate_nuclei": False,
        "nuclei_model": "cpsam",
        "nuclei_custom_model_file": "",
        "nuclei_diameter": "9",
        "nuclei_flow_threshold": 0.5,
        "nuclei_cellprob_threshold": 0.0,
        "nuclei_batch_size": 2,
        "preview_image": "a/b.tif",
        "preview_time_point": 7,
        "overwrite": True,
    }
    monkeypatch.setattr(CellposeNotebook, "_fill_images", lambda self, dropdown: None)  # no run
    forms["preview"].fields["preview_image"].options = ["a/b.tif", "c.tif"]
    for form in forms.values():
        for name, field in form.fields.items():
            field.value = values[name]
        form.button.click()
        assert form.stopped is None  # (preview and segment stay disabled: no model loaded)
    assert calls == [
        ("open", ("/data/run", "/data/masks")),
        ("choose_channels", ("Nuclear", "nuclei", "Nuclear2")),
        ("set_settings", ("17.5", 0.7, -1.5, 3)),
        ("load", ("cpdino", "/models/mine", "mps")),
        ("preview", ("a/b.tif", 7)),
        ("run", (True,)),
    ]


def test_the_settings_reach_cellpose_and_the_record(cells):
    open_and_choose(cells)
    run_cell(
        cells.ns,
        MODEL,
        device="cpu",
        model="cpsam",
        diameter="12",
        flow_threshold=0.6,
        cellprob_threshold=-2.0,
        batch_size=2,
    )
    run_cell(cells.ns, BATCH)
    (call, *_) = cells.stub.calls
    assert call.kwargs["flow_threshold"] == 0.6 and call.kwargs["cellprob_threshold"] == -2.0
    assert call.kwargs["batch_size"] == 2 and call.kwargs["diameter"] == 12.0
    assert call.kwargs["normalize"]["normalize"] is True  # always Cellpose's own
    batch = read_record(cells.run.masks, "Cells").batches[0]
    assert batch.parameters["batch_size"] == 2 and batch.parameters["diameter"] == 12.0
    assert batch.model_name == "cpsam" and batch.device == "cpu"


def test_a_refusal_is_shown_verbatim_in_a_red_card_and_the_form_can_be_pressed_again(
    cells, tmp_path
):
    missing = str(tmp_path / "nothing")
    with pytest.raises(notebook_cellpose.CellStop) as direct:
        CellposeNotebook().open(missing, str(tmp_path / "m"))
    with pytest.raises(notebook_cellpose.CellStop) as shown:
        run_cell(cells.ns, OPEN, run_folder=missing, masks_folder=str(tmp_path / "m"))
    assert str(shown.value) == str(direct.value)  # the same message as the cell stopped with
    workflow = cells.ns["workflow"]
    form = workflow.forms["open"]
    assert STOPPED in workflow.shown[-1]
    assert html.escape(str(direct.value)) in workflow.shown[-1]
    assert not form.button.disabled
    form.fields["run_folder"].value = str(cells.run.out)
    form.fields["masks_folder"].value = str(cells.run.masks)
    form.button.click()
    assert form.stopped is None and "Run opened" in workflow.shown[-1]


def test_only_the_chosen_models_weights_download_and_only_when_it_loads(cells):
    # Owner (#574): no tick; choosing the model and pressing the button is the consent.
    for name in ("cpsam_v2", "cpsam"):
        cells.stub.models_dir.joinpath(name).unlink()
    open_and_choose(cells)
    assert cells.stub.downloaded == []
    run_cell(cells.ns, MODEL, device="cpu", model="cpsam")
    assert cells.stub.downloaded == ["cpsam"] and cells.stub.cellpose_downloaded == []
    labels = [
        str(getattr(w, "description", ""))
        for w in cells.ns["workflow"].forms["model"].fields.values()
    ]
    assert not any("download" in label.lower() or "DINOv3" in label for label in labels)


def test_an_unavailable_gpu_is_refused_from_the_form_never_replaced_by_the_cpu(cells):
    open_and_choose(cells)
    for device in ("cuda", "mps"):
        with pytest.raises(notebook_cellpose.CellStop, match=f"{device} was asked for"):
            run_cell(cells.ns, MODEL, device=device)
    assert cells.stub.constructed == [] and cells.ns["workflow"].loaded is None


def test_dinov3_is_installed_on_first_use_of_a_cpdino_model_with_no_tick(cells):
    cells.stub.dinov3_commit = None
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu", model="cpsam_v2")
    assert cells.stub.dinov3_installs == []  # a SAM model does not need it
    run_cell(cells.ns, MODEL, device="cpu", model="cpdino")
    assert cells.stub.dinov3_installs == [cp.DINOV3_COMMIT]
    shown = " ".join(cells.ns["workflow"].shown)
    assert (
        "Installing DINOv3" in shown
        and f"DINOv3 installed now at commit {cp.DINOV3_COMMIT}" in shown
    )
    assert cells.ns["workflow"].loaded.dinov3_installed


def test_dinov3_installed_after_cellpose_was_imported_asks_for_a_restart(cells, monkeypatch):
    import sys

    cells.stub.dinov3_commit = None
    monkeypatch.delattr(sys.modules["cellpose.vit"], "dinov3_vitl16")  # Cellpose imported first
    open_and_choose(cells)
    with pytest.raises(notebook_cellpose.CellStop, match="Restart the runtime"):
        run_cell(cells.ns, MODEL, device="cpu", model="cpdino")
    assert cells.stub.dinov3_installs == [cp.DINOV3_COMMIT] and cells.stub.constructed == []


def test_overwrite_stays_off_unless_ticked(cells):
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    run_cell(cells.ns, BATCH)
    run_cell(cells.ns, BATCH)  # the form as it starts: existing masks are skipped
    fovs = cells.run.inputs.fovs()
    assert cells.ns["workflow"].result.counts()["skipped"] == len(fovs)
    run_cell(cells.ns, BATCH, overwrite=True)
    assert cells.ns["workflow"].result.counts()["written"] == len(fovs)


@pytest.mark.parametrize("chosen", [None, "", "/picked/folder"])
def test_browse_fills_the_path_or_says_how_to_paste_it(monkeypatch, chosen):
    monkeypatch.setattr(form_module.ui, "ask_directory", lambda start: chosen)
    form = shown_forms().forms["open"]
    field = form.fields["run_folder"]
    field.value = "typed"
    browse = [w for w in walk(form.widget) if getattr(w, "description", "") == "Browse…"]
    browse[0].click()  # the run folder's
    assert field.value == (chosen or "typed")
    said = any("could not be opened" in str(getattr(w, "value", "")) for w in walk(form.widget))
    assert said == (chosen is None)
    assert len(browse) == 2  # the masks folder has its own


def test_normalisation_is_not_a_choice_and_off_is_refused(cells):
    """Owner, 23 November 2026: images are never sent to Cellpose unnormalised."""
    assert "normalize" not in shown_forms().forms["model"].fields
    for value in (False, None, 0, "yes"):
        with pytest.raises(cp.SegmentationError, match="never sent to Cellpose unnormalised"):
            cp.Settings(normalize=value)
    settings = cp.Settings()
    object.__setattr__(settings, "normalize", False)  # past the check: still never reaches eval
    with pytest.raises(cp.SegmentationError, match="unnormalised"):
        cp.normalization(settings)
    open_and_choose(cells)
    run_cell(cells.ns, MODEL, device="cpu")
    run_cell(cells.ns, BATCH)
    params = read_record(cells.run.masks, "Cells").batches[0].parameters
    assert params["normalize"]["normalize"] is True
    assert params["normalize"]["percentile"] == [1.0, 99.0]
    assert all(call.kwargs["normalize"]["normalize"] is True for call in cells.stub.calls)


# a plain Jupyter kernel -----------------------------------------------------------------------


def test_the_cells_run_in_a_plain_jupyter_kernel(mixed_run):
    """Cells 2 to 4 in a real kernel (not Colab): the forms show, open the run and the channels."""
    nbformat = pytest.importorskip("nbformat")
    pytest.importorskip("ipykernel", reason="the dev extra installs ipykernel")
    from test_notebook_file import _execute

    press = nbformat.v4.new_code_cell(
        "form = workflow.forms['open']\n"
        f"form.fields['run_folder'].value = {str(mixed_run.out)!r}\n"
        f"form.fields['masks_folder'].value = {str(mixed_run.masks)!r}\n"
        "form.button.click()\n"
        "print('REFUSAL', repr(form.refusal))\n"
        "print('SHOWN', workflow.shown[-1])\n"
    )
    choose = nbformat.v4.new_code_cell(
        "form = workflow.forms['channels']\n"
        "form.button.click()\n"
        "print('REFUSAL', repr(form.refusal))\n"
        "print('CHANNELS', workflow.picker.channel_ids)\n"
    )
    code = [nbformat.v4.new_code_cell(source(n)) for n in (DRIVE, OPEN, CHANNELS)]
    notebook = nbformat.v4.new_notebook(cells=[code[0], code[1], press, code[2], choose])
    _execute(notebook)

    def text(cell):
        return "".join(output.get("text", "") for output in cell.outputs)

    errors = [o for c in notebook.cells for o in c.outputs if o.output_type == "error"]
    assert errors == []
    assert text(notebook.cells[0]).startswith("Not Google Colab")
    for cell in (notebook.cells[1], notebook.cells[3]):
        assert any(
            "application/vnd.jupyter.widget-view+json" in o.get("data", {}) for o in cell.outputs
        )
    assert "REFUSAL ''" in text(notebook.cells[2]) and "Run opened" in text(notebook.cells[2])
    assert "REFUSAL ''" in text(notebook.cells[4]) and "CHANNELS (" in text(notebook.cells[4])
    assert NOTEBOOK.exists()


def shown_on_screen(root, target):
    """Return True when ``target`` is inside ``root`` and neither it nor a box above is hidden."""

    def path(widget, trail):
        if widget is target:
            return [*trail, widget]
        for child in getattr(widget, "children", ()):
            found = path(child, [*trail, widget])
            if found:
                return found
        return None

    chain = path(root, [])
    if chain is None:
        return False
    closed = [w for w in chain if isinstance(w, widgets.Accordion) and w.selected_index is None]
    return not closed and all(w.layout.display != "none" for w in chain)


def test_every_setting_has_its_one_line_help_beside_it_shown_with_the_same_defaults():
    # Owner, 25 November 2026: a short visible line per setting saying which way to move it,
    # checked against Cellpose 4.2.1.1's eval docstring and GUI tooltips; nothing folded.
    form = shown_forms().forms["model"]
    names = ("diameter", "flow_threshold", "cellprob_threshold", "batch_size")
    assert not [w for w in walk(form.widget) if isinstance(w, widgets.Accordion)]
    for name in names:
        row = next(
            w for w in walk(form.widget)
            if isinstance(w, widgets.HBox) and form.fields[name] in w.children
        )  # fmt: skip
        (hint,) = [c for c in row.children if "mb-setting-help" in c._dom_classes]
        assert fields_module.SETTING_HELP[name] in html.unescape(hint.value)
        assert shown_on_screen(form.widget, hint)
        assert shown_on_screen(form.widget, form.fields[name])
    help_text = fields_module.SETTING_HELP
    assert (
        "increase if objects are split, decrease if they are merged"
        in help_text["diameter"].casefold()
    )
    assert help_text["flow_threshold"].startswith("Increase to keep more objects")
    assert help_text["cellprob_threshold"].startswith("Decrease to find more and larger objects")
    assert "lower it if the GPU runs out of memory" in help_text["batch_size"]
    assert [form.fields[n].value for n in names] == ["", 0.4, 0.0, 8]


def test_the_output_explanation_is_shown_beside_the_choice_in_full():
    form = shown_forms().forms["channels"]
    (explained,) = [w for w in walk(form.widget) if "mb-output-help" in w._dom_classes]
    assert shown_on_screen(form.widget, explained)
    assert "mb-help" not in explained.value  # not the one-line hint that the stepper clamps
    text = html.unescape(explained.value)
    for name, line in fields_module.OUTPUT_HELP:
        assert f"<b>{name}</b>: {line}" in text
    assert "two mask types, Cells and Nuclei" in text and "same model and settings" in text
    row = next(w for w in walk(form.widget) if form.fields["output"] in getattr(w, "children", ()))
    assert explained in row.children  # right next to the choice
