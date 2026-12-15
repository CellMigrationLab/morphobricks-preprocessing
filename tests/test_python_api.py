"""The public Python route of a dataset: scan, describe, register, validate, preprocess.

Workflows A (fast mode), B (per-unit channel layouts, strict answers) and G (a published dataset
reopened) of the Python orchestration assignment.

Each test drives only names importable from ``morphobricks_preprocessing`` (never the command
line's parser), and the parity tests compare the files the command line and Python publish for
two copies of one experiment.
"""

from __future__ import annotations

import shutil
from dataclasses import replace

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main

TOML, DESIGN = "morphobricks.toml", "experiment_design.csv"
DAY = "2026-12-04"


def _ome(path, names=("DAPI", "Actin"), seed=0):
    """Write a small 8-bit OME-TIFF, CYX, whose header names its channels."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.random.default_rng(seed).integers(0, 200, (len(names), 16, 16), dtype=np.uint8)
    tifffile.imwrite(
        path,
        data,
        ome=True,
        photometric="minisblack",
        metadata={"axes": "CYX", "Channel": {"Name": list(names)}},
    )


def _plain(path, channels=2, seed=0):
    """Write a plain stack (no axis names): its roles must be stated."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.random.default_rng(seed).integers(0, 200, (channels, 16, 16), dtype=np.uint8)
    tifffile.imwrite(path, data, photometric="minisblack", metadata=None)


def experiment(root, conditions=("ctrl", "treated"), names=("DAPI", "Actin")):
    """The workflow A tree: two conditions, one repeat, two images each."""
    for i, condition in enumerate(conditions):
        for j in (1, 2):
            _ome(root / condition / "repeat_1" / f"image_0{j}.tif", names, seed=10 * i + j)
    return root


def fast(**changes):
    base = mp.FastStatements(
        channels=("DNA", "ACTIN"),
        image_type="channels",
        comparable=True,
        confirmed_on=DAY,
        accept_ids=True,
    )
    return replace(base, **changes)


def listing(folder):
    return {p: p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


# --- Workflow A: a simple multichannel fluorescence experiment --------------------------------


def test_workflow_a_from_raw_folder_to_an_opened_run(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    scan = mp.scan_dataset(root, out)
    assert scan.ok and scan.published is None
    assert {q.code for q in scan.open_questions} == {"id_pending", "repeat_not_confirmed"}
    assert scan.draft.conditions["ctrl"].proposed == "ctrl"
    assert not out.exists()  # scanning writes nothing

    preview = mp.describe_dataset(scan, fast())
    assert preview.ready and not preview.published and not out.exists()
    assert preview.tagged_unit == ("ctrl", "repeat_1", "single")
    assert preview.header_names == ("DAPI", "Actin")

    registered = mp.register_dataset(scan, fast())
    assert registered.published and registered.path == out / TOML
    assert (out / DESIGN).is_file()
    assert registered.description.channel_layout.channels == ("DNA", "ACTIN")

    check = mp.validate_dataset(root, out)
    assert check.ok, check.issues
    assert check.report is not None and check.report.is_file()
    assert check.suggested_axes.roles_string == "CYX"

    plan = mp.plan_preprocessing(root, out)
    assert plan.ready and plan.axes_source == wf.HEADERS
    result = mp.preprocess_dataset(plan)
    assert result.written, result.issues
    inputs = mp.RunInputs.open(result.output_folder)
    resolved = inputs.resolve_request(mp.Request(channel_ids=("ACTIN", "DNA")))
    assert not resolved.refusals
    assert {s.channel_indices for s in resolved.selections} == {(1, 0)}


def test_preprocess_takes_the_adr_0011_settings(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    settings = mp.settings.update_settings(
        mp.settings.load_settings(), {"common": {"bin_count": 64}}
    )
    result = mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=settings)
    assert result.written
    assert mp.read_manifest(out / mp.MANIFEST_FILENAME).settings.bin_count == 64


# --- Parity with the command line ----------------------------------------------------------


def test_python_and_command_line_publish_the_same_description_and_tables(tmp_path):
    cli_root = experiment(tmp_path / "a" / "experiment")
    py_root = tmp_path / "b" / "experiment"
    shutil.copytree(cli_root, py_root)
    cli_out, py_out = tmp_path / "a" / "out", tmp_path / "b" / "out"
    argv = ["describe", str(cli_root), "--output", str(cli_out), "--channels", "DNA,ACTIN"]
    argv += ["--image-type", "channels", "--accept-ids", "--comparable"]
    assert main([*argv, "--confirmed-on", DAY, "--publish"]) == 0
    assert mp.register_dataset(mp.scan_dataset(py_root, py_out), fast()).published
    for name in (TOML, DESIGN):
        assert (cli_out / name).read_bytes() == (py_out / name).read_bytes()

    assert main(["run", str(cli_root), "--output", str(cli_out)]) == 0
    assert mp.preprocess_dataset(mp.plan_preprocessing(py_root, py_out)).written
    for name in ("plane_histograms.parquet", DESIGN):
        assert (cli_out / name).read_bytes() == (py_out / name).read_bytes()
    cli_manifest = mp.read_manifest(cli_out / mp.MANIFEST_FILENAME)
    py_manifest = mp.read_manifest(py_out / mp.MANIFEST_FILENAME)
    assert cli_manifest.mapping == py_manifest.mapping
    assert cli_manifest.settings == py_manifest.settings
    assert cli_manifest.image_type == py_manifest.image_type == "fluorescence"  # declared


def test_python_and_command_line_check_agree(tmp_path, capsys):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    found = mp.validate_dataset(root, out, write_report=False)
    assert main(["check", str(root), "--output", str(out)]) == 0
    text = capsys.readouterr().out
    assert f"--axes {found.suggested_axes.roles_string}" in text
    assert f"Suggested image type: {found.image_type.suggested}" in text


# --- Refusals: nothing confirmed, nothing written ------------------------------------------


@pytest.mark.parametrize(
    ("changes", "said"),
    [
        ({"comparable": False}, "Comparability has not been confirmed"),
        ({"confirmed_on": "2026-02-30"}, "--confirmed-on"),
        ({"accept_ids": False}, "accept the proposed IDs"),
        ({"channels": ("DNA",)}, "named channels, but --channels lists 1"),
        ({"channels": ("DNA", "DNA")}, "each channel ID once"),
        ({"image_type": ""}, "image type"),
        ({"image_type": "rgb"}, "R,G,B"),
    ],
)
def test_a_missing_statement_publishes_nothing(tmp_path, changes, said):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    result = mp.register_dataset(mp.scan_dataset(root, out), fast(**changes))
    assert not result.published and not result.ready
    assert any(said in item for item in result.blockers), result.blockers
    assert not (out / TOML).exists()


def test_a_header_contradiction_lists_every_image_and_publishes_nothing(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    _ome(root / "treated" / "repeat_1" / "image_03.tif", ("Actin", "DAPI", "Extra"))
    result = mp.register_dataset(mp.scan_dataset(root, out), fast())
    assert not result.published
    assert {i.code for i in result.issues} == {"R_FAST_LAYOUT_CONTRADICTION"}
    assert "treated/repeat_1/image_03.tif" in result.issues[0].paths
    assert not (out / TOML).exists()


def test_ids_are_named_by_the_user_and_checked_with_the_notebooks_rules(tmp_path):
    root, out = experiment(tmp_path / "experiment", conditions=("control", "treated")), tmp_path
    out = out / "out"
    scan = mp.scan_dataset(root, out)
    assert scan.draft.conditions["control"].proposed is None  # a forbidden name: no proposal
    missing = mp.register_dataset(scan, fast())
    assert not missing.published and any("control" in b for b in missing.blockers)
    refused = mp.register_dataset(scan, fast(ids={"control": "NA"}))
    assert not refused.published and "cannot be the ID" in refused.blockers[0]
    named = mp.register_dataset(scan, fast(ids={"control": "ctrl"}))
    assert named.published and "ctrl" in named.description.conditions


def test_fast_statements_never_change_a_published_description(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    before = listing(out)
    with pytest.raises(wf.DescribeRefused) as refused:
        mp.register_dataset(mp.scan_dataset(root, out), fast(channels=("A", "B")))
    assert refused.value.code == wf.ALREADY_PUBLISHED
    assert listing(out) == before


def test_a_non_nfc_folder_is_refused_and_nothing_is_drafted(tmp_path):
    root = experiment(tmp_path / "experiment", conditions=("café", "treated"))
    scan = mp.scan_dataset(root, tmp_path / "out")
    assert not scan.ok and scan.draft is None
    assert "R_FOLDER_NOT_NFC" in {i.code for i in scan.issues}
    with pytest.raises(wf.DescribeRefused):
        mp.describe_dataset(scan, fast())


def test_validate_and_plan_refuse_an_undescribed_dataset_with_its_code(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    check = mp.validate_dataset(root, out)
    assert not check.ok and check.issues[0].code == "A_DESCRIPTION_REQUIRED"
    assert check.issues[0].action
    plan = mp.plan_preprocessing(root, out)
    assert not plan.ready and plan.refusal.code == "A_DESCRIPTION_REQUIRED"
    with pytest.raises(ValueError, match="cannot start"):
        mp.preprocess_dataset(plan)
    assert not out.exists()


def test_plain_stacks_need_stated_axes_never_the_suggestion(tmp_path):
    root, out = tmp_path / "experiment", tmp_path / "out"
    for condition in ("ctrl", "treated"):
        _plain(root / condition / "repeat_1" / "a.tif")
    # A plain stack's header gives no channel count: fast mode cannot check it, so it is
    # described in strict mode with the roles the user confirms.
    fast_try = mp.register_dataset(mp.scan_dataset(root, out), fast())
    assert not fast_try.published and fast_try.unchecked
    scan = mp.scan_dataset(root, out)
    per = {"ctrl": ("DNA", "ACTIN"), "treated": ("DNA", "ACTIN")}
    answers = _strict_answers(scan, per, aliases=None)  # a plain stack names no channel
    waiting = mp.describe_dataset(scan, answers)
    assert not waiting.ready and waiting.suggested_axes is not None
    axes = mp.AxisMapping(waiting.suggested_axes.axes, ("C", "Y", "X"))
    assert mp.register_dataset(scan, answers, axes=axes).published
    plan = mp.plan_preprocessing(root, out)
    assert not plan.ready and plan.axes_problem == wf.AXES_NEEDED
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, axes="CYX")).written


def test_exclusions_none_reuses_and_empty_clears(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    excluded = "ctrl/repeat_1/image_02.tif"
    plan = mp.plan_preprocessing(root, out, exclude=[excluded])
    assert mp.preprocess_dataset(plan).written
    assert mp.validate_dataset(root, out, write_report=False).exclude == (excluded,)
    assert mp.validate_dataset(root, out, exclude=(), write_report=False).exclude == ()
    assert mp.plan_preprocessing(root, out).exclude is None  # the run keeps the recorded one
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    manifest = mp.read_manifest(out / mp.MANIFEST_FILENAME)
    assert tuple(manifest.settings.exclude) == (excluded,)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, exclude=())).written
    assert not mp.read_manifest(out / mp.MANIFEST_FILENAME).settings.exclude


# --- Workflow B: strict answers, different channel layouts ---------------------------------


ALIASES = {"DNA": ("DAPI",), "ACTIN": ("Actin",), "FN": ("FN",)}
"""The header names the user confirms for each channel ID (never matched by similarity)."""


def _strict_answers(scan, per_condition, image_type="channels", aliases=ALIASES):
    """Answers the user gives per unit: every ID confirmed, every repeat confirmed on DAY.

    With several conditions each one's comparison is answered ("" for none), as the save asks.
    """
    draft = scan.draft
    units = {
        (r.condition, r.biological_repeat, r.technical_repeat): wf.UnitAnswer(
            tuple(per_condition[r.condition]), image_type
        )
        for r in draft.unit_rows()
    }
    declared = {c for channels in per_condition.values() for c in channels}
    return wf.DraftAnswers(
        "absent",
        wf.SPEC_COMMIT,
        conditions={
            k: wf.ConditionAnswer(s.proposed, reference="" if len(draft.conditions) > 1 else None)
            for k, s in draft.conditions.items()
        },
        technical_repeats={k: s.proposed for k, s in draft.technical_repeats.items()},
        repeats={k: wf.RepeatAnswer(r.id.proposed, DAY) for k, r in draft.repeats.items()},
        units=units,
        channels={
            c: wf.ChannelAnswer(header_names=aliases.get(c) if aliases else None)
            for c in sorted(declared)
        },
    )


def test_workflow_b_units_with_different_channel_orders_and_an_extra_channel(tmp_path):
    root, out = tmp_path / "experiment", tmp_path / "out"
    for j in (1, 2):
        _ome(root / "ctrl" / "repeat_1" / f"i{j}.tif", ("DAPI", "Actin"), seed=j)
        _ome(root / "treated" / "repeat_1" / f"i{j}.tif", ("Actin", "DAPI", "FN"), seed=5 + j)
    scan = mp.scan_dataset(root, out)
    per = {"ctrl": ("DNA", "ACTIN"), "treated": ("ACTIN", "DNA", "FN")}
    answers = _strict_answers(scan, per)
    axes = mp.AxisMapping("CYX", ("C", "Y", "X"))
    preview = mp.describe_dataset(scan, answers, axes=axes)
    assert preview.ready, (preview.blockers, preview.issues)
    assert not (out / TOML).exists()
    registered = mp.register_dataset(scan, answers, axes=axes)
    assert registered.published and not (out / "morphobricks.draft.json").exists()
    # check judges a described experiment as the run does: the experiment-wide channel-name
    # check (channel_names_differ) is replaced by the description's own; different_channel_counts
    # is kept, since it compares the images of one folder only.
    assert mp.validate_dataset(root, out).ok
    assert main(["check", str(root), "--output", str(out)]) == 0
    result = mp.preprocess_dataset(mp.plan_preprocessing(root, out, axes=axes))
    assert result.written, result.issues
    inputs = mp.RunInputs.open(out)
    shared = inputs.resolve_request(mp.Request(channel_ids=("DNA", "ACTIN")))
    assert not shared.refusals
    by_condition = {s.key[0]: s.channel_indices for s in shared.selections}
    assert by_condition == {"ctrl": (0, 1), "treated": (1, 0)}
    extra = inputs.resolve_request(mp.Request(channel_ids=("FN",)))  # missing stays missing
    assert extra.refusals and not {s.key[0] for s in extra.selections} - {"treated"}


def test_strict_answers_with_a_wrong_channel_count_are_refused(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    scan = mp.scan_dataset(root, out)
    answers = _strict_answers(scan, {"ctrl": ("DNA",), "treated": ("DNA", "ACTIN")})
    result = mp.register_dataset(scan, answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X")))
    assert not result.published
    assert any("unit_channels_stale" in b for b in result.blockers)
    assert not (out / TOML).exists() and not (out / "morphobricks.draft.json").exists()


def test_strict_publication_never_replaces_a_saved_notebook_draft(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    scan = mp.scan_dataset(root, out)
    answers = _strict_answers(scan, {"ctrl": ("DNA", "ACTIN"), "treated": ("DNA", "ACTIN")})
    assert mp.describe_dataset(scan, answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X"))).ready
    out.mkdir()
    (out / "morphobricks.draft.json").write_text("{}", encoding="utf-8")
    with pytest.raises(wf.DraftExists):
        mp.register_dataset(scan, answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X")))
    assert (out / "morphobricks.draft.json").read_text(encoding="utf-8") == "{}"
    assert not (out / TOML).exists()


def test_strict_publication_while_a_run_holds_the_lock_leaves_nothing(tmp_path):
    from morphobricks_preprocessing.run.lock import output_lock  # a run holding the folder

    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    scan = mp.scan_dataset(root, out)
    answers = _strict_answers(scan, {"ctrl": ("DNA", "ACTIN"), "treated": ("DNA", "ACTIN")})
    axes = mp.AxisMapping("CYX", ("C", "Y", "X"))
    out.mkdir()
    with output_lock(out), pytest.raises(wf.OutputLockedError):
        mp.register_dataset(scan, answers, axes=axes)
    assert listing(out) == {}  # no draft file left to be taken for the notebook's
    assert mp.register_dataset(scan, answers, axes=axes).published  # once the run is done


def test_fast_statements_refuse_a_string_or_an_empty_channel(tmp_path):
    with pytest.raises(TypeError, match="not a string"):
        fast(channels="DNA")
    with pytest.raises(ValueError, match="non-empty"):
        fast(channels=("DAPI", "", "Actin"))
    with pytest.raises(TypeError, match="not a string"):
        fast(rgb_header_override="ctrl")
    assert fast(channels=["DAPI", "Actin"]).channels == ("DAPI", "Actin")


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"comparable": "False"}, TypeError),  # never read as true
        ({"accept_ids": "no"}, TypeError),
        ({"comparable": 1}, TypeError),
        ({"image_type": "RGB"}, ValueError),  # never read as channels
        ({"image_type": "fluorescence"}, ValueError),
        ({"confirmed_on": 20261204}, TypeError),
    ],
)
def test_a_statement_of_the_wrong_kind_is_refused_never_coerced(changes, error):
    with pytest.raises(error):
        fast(**changes)


def test_a_path_list_given_as_a_string_is_refused(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    for step in (mp.scan_dataset, mp.validate_dataset, mp.plan_preprocessing):
        with pytest.raises(TypeError, match="not a string"):
            step(root, out, exclude="ctrl/repeat_1/image_01.tif")


def test_a_refused_publication_still_names_the_tagged_unit(tmp_path, capsys):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    argv = ["describe", str(root), "--output", str(out), "--channels", "A,B"]
    argv += ["--image-type", "channels", "--accept-ids", "--comparable"]
    assert main([*argv, "--confirmed-on", DAY, "--publish"]) == 1  # B is a colour token
    said = capsys.readouterr().out
    assert "Not published: " in said
    assert "the order of the tagged unit ctrl / repeat_1" in said  # not "(none)"
    assert not (out / TOML).exists()


# --- Workflow G: reopening a published dataset ---------------------------------------------


def test_workflow_g_a_new_folder_is_reviewed_and_registered_only_when_answered(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    for j in (1, 2):
        _ome(root / "ctrl" / "repeat_2" / f"image_0{j}.tif", seed=40 + j)
        _ome(root / "treated" / "repeat_2" / f"image_0{j}.tif", seed=50 + j)
    scan = mp.scan_dataset(root, out)
    assert scan.changed and len(scan.reconciliation.new) == 2
    before = (out / TOML).read_bytes()

    answers = scan.published_answers
    assert answers.channel_layout.channels == ("DNA", "ACTIN")  # fast mode kept
    waiting = mp.describe_dataset(scan, answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X")))
    assert not waiting.ready  # the new repeat is not named or confirmed by the user
    assert (out / TOML).read_bytes() == before

    answered = replace(
        answers,
        repeats={**answers.repeats, "repeat_2": wf.RepeatAnswer("repeat_2", DAY)},
    )
    axes = mp.AxisMapping("CYX", ("C", "Y", "X"))
    registered = mp.register_dataset(scan, answered, axes=axes)
    assert registered.published, (registered.blockers, registered.issues)
    assert set(registered.description.repeats) == {"repeat_1", "repeat_2"}
    result = mp.preprocess_dataset(mp.plan_preprocessing(root, out))
    assert result.written
    assert mp.RunInputs.open(out).fovs()


def test_a_repeat_whose_layout_changed_is_confirmed_again_never_kept(tmp_path):
    # The notebook's rule of a reopened description (published_answers.reopen), shared.
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    assert mp.register_dataset(mp.scan_dataset(root, out), fast()).published
    for j in (1, 2):  # a third condition joins repeat_1: its layout changes
        _ome(root / "other" / "repeat_1" / f"image_0{j}.tif", seed=70 + j)
    scan = mp.scan_dataset(root, out)
    assert scan.reopened_repeats == ("repeat_1",)
    answers = scan.published_answers
    assert answers.repeats["repeat_1"].confirmed_on is None  # taken back, as the notebook does
    axes = mp.AxisMapping("CYX", ("C", "Y", "X"))
    other = {**answers.conditions, "other": wf.ConditionAnswer("other")}
    kept = replace(
        answers,
        conditions=other,
        repeats={**answers.repeats, "repeat_1": wf.RepeatAnswer("repeat_1", DAY)},  # old date
    )
    found = mp.describe_dataset(scan, kept, axes=axes)
    assert not found.ready
    assert any("repeat repeat_1: its layout changed" in b for b in found.blockers)
    assert any("what other is compared against" in b for b in found.blockers)  # unanswered
    answered = replace(
        kept,
        conditions={**other, "other": wf.ConditionAnswer("other", reference="")},
        repeats={**answers.repeats, "repeat_1": wf.RepeatAnswer("repeat_1", "2026-12-05")},
    )
    registered = mp.register_dataset(scan, answered, axes=axes)
    assert registered.published, (registered.blockers, registered.issues)
    assert registered.description.repeats["repeat_1"].confirmed_on == "2026-12-05"


def test_the_plan_states_every_input_and_the_one_image_type_rule(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    plan = mp.plan_preprocessing(root, out)
    assert (plan.image_type_used, plan.image_type_source) == ("fluorescence", "described")
    assert plan.inputs.exclude == () and plan.inputs.missing_as_singleton is False
    given = mp.plan_preprocessing(root, out, image_type="rgb")
    assert (given.image_type_used, given.image_type_source) == ("rgb", "given")
    excluded = "ctrl/repeat_1/image_01.tif"
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, exclude=[excluded])).written
    again = mp.plan_preprocessing(root, out)  # the earlier run's exclusions, as the run takes
    assert again.inputs.exclude == (excluded,) and again.inputs.taken_over


# --- No pixel is read before the run ---------------------------------------------------------


def test_the_steps_before_the_run_decode_no_pixel(tmp_path):
    from morphobricks_preprocessing.testing_spy import decoder_spy

    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    with decoder_spy() as calls:
        scan = mp.scan_dataset(root, out)
        mp.describe_dataset(scan, fast())
        mp.register_dataset(scan, fast())
        mp.validate_dataset(root, out)
        mp.plan_preprocessing(root, out)
        reopened = mp.scan_dataset(root, out)  # the published file against the headers
        mp.describe_dataset(
            reopened, reopened.published_answers, axes=mp.AxisMapping("CYX", ("C", "Y", "X"))
        )
    assert calls.total == 0, calls.counts
    with decoder_spy() as calls:
        assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    assert calls.total > 0  # the run reads the pixels (the spy sees them)
    from morphobricks_preprocessing.run import report_step

    previews, real = [], report_step.read_pictures

    def counted(*args, **kwargs):  # the report page's previews (#573), bounded and checked
        before = calls.total
        found = real(*args, **kwargs)
        previews.append(calls.total - before)
        return found

    report_step.read_pictures = counted
    try:
        with decoder_spy() as calls:
            assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    finally:
        report_step.read_pictures = real
    # Unchanged images are not read again: the only decodes are the report page's previews.
    assert previews and calls.total == sum(previews), (calls.counts, previews)


def test_a_publication_from_a_stale_scan_is_refused_and_changes_nothing(tmp_path):
    root, out = experiment(tmp_path / "experiment"), tmp_path / "out"
    stale = mp.scan_dataset(root, out)  # no description yet
    assert mp.register_dataset(mp.scan_dataset(root, out), fast()).published  # someone else
    before = listing(out)
    with pytest.raises(wf.PublicationRefused) as refused:
        mp.register_dataset(stale, fast(channels=("A", "B")))
    assert "R_PUBLISHED_FILE_CHANGED" in str(refused.value)
    assert listing(out) == before

    reopened = mp.scan_dataset(root, out)
    answers = reopened.published_answers
    axes = mp.AxisMapping("CYX", ("C", "Y", "X"))
    named = {**answers.conditions, "ctrl": replace(answers.conditions["ctrl"], display_name="Ctl")}
    changed = replace(answers, conditions=named)
    assert mp.register_dataset(mp.scan_dataset(root, out), changed, axes=axes).published
    before = listing(out)
    with pytest.raises(wf.PublicationRefused, match="R_PUBLISHED_FILE_CHANGED"):  # older base
        mp.register_dataset(reopened, answers, axes=axes)
    assert listing(out) == before  # nothing written, no draft file either
