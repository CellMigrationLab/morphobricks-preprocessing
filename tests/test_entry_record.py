"""The entry record, the reuse-or-refuse rule and exclusive publication (Spec ADR 0007 RE8-RE10).

Row E6 on a run from Spec fixture v01, with a stand-in brick: a second identical call reuses
(no write), one changed setting is ENTRY_OUTPUT_EXISTS naming it, a changed or extra file is
ENTRY_OUTPUT_INCOMPLETE, an uncertain identity or a moved source not content-verified is
ENTRY_IDENTITY_UNCERTAIN, and of two publications of one output exactly one wins.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import warnings

import pytest
from morphobricks_normalization.contracts import ResolverVersionError

from code_identity_tree import install
from morphobricks_preprocessing import RunInputs, entry_settings
from morphobricks_preprocessing import entry_errors as errors
from morphobricks_preprocessing import entry_record as entry
from morphobricks_preprocessing.entry_errors import EntryError
from morphobricks_preprocessing.entry_settings import read_declaration, resolve_settings
from morphobricks_preprocessing.report_findings import FINDINGS_FILENAME
from morphobricks_preprocessing.run_inputs_request import Request
from morphobricks_preprocessing.testing import make_described_run
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}
DEFAULTS = {
    "settings_version": 1,
    "common": {"patch_size": {"default": 128, "unit": "px", "help": "Patch side."}},
}
DECLARED = {"common.patch_size": {"type": "integer"}}
BRICK = {
    "brick_id": "demo",
    "distribution": "demo",
    "version": "1.0",
    "code": {"record_sha256": "0" * 64, "vcs_commit": None, "verified": True, "reason": None},
    "python": "3.13",
    "machine": "x86_64",
    "libraries": {"numpy": {"version": "2.0", "vcs_commit": None, "record_sha256": "1" * 64}},
    "provider_manifest_sha256": None,
    "weights": {},
    "threads": {"environment": {}},
    "uncertain": None,
}


@pytest.fixture
def run(tmp_path):
    return make_described_run(tmp_path / "run", VALID["v01"].data)


def _record(run, patch_size=128, brick=BRICK, outputs=None, experiment=None, **asked):
    inputs = RunInputs.open(run.output, experiment_root=experiment)
    declaration = read_declaration("demo", DEFAULTS, DECLARED)
    settings = resolve_settings(declaration, {"common": {"patch_size": patch_size}}, inputs=inputs)
    channels = tuple(inputs.fovs()[0].channel_ids)
    resolved = inputs.resolve_request(Request(channels, **asked))
    images = [selection.relative_path for selection in resolved.require()]
    return entry.build_record(
        brick=brick,
        run_folder=entry.run_folder_part(inputs),
        source=entry.source_part(inputs, images),
        resolver=entry.resolver_part(resolved.provenance),
        settings=settings,
        outputs=outputs or {},
        locations={"experiment_root": str(inputs.experiment_root), "masks_root": None},
    )


def _compute(run, output, **changes):
    """Compute into a staging folder (one table), write the record last, publish."""
    staging = entry.staging_folder(output)
    (staging / "table.csv").write_text("a,b\n1,2\n", encoding="utf-8", newline="\n")
    record = _record(run, outputs=entry.output_files(staging), **changes)
    entry.write_entry_record(staging, record)
    return entry.publish(staging, output), record


def test_a_first_run_publishes_then_an_identical_one_reuses(run):
    output = entry.check_output_place(entry.default_output(run.output, "demo"), run.output)
    assert output.name == "output__demo"
    assert entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,)) is None
    published, record = _compute(run, output)
    assert published and not list(output.parent.glob(".output__demo.staging-*"))
    before = {p: p.stat().st_mtime_ns for p in output.iterdir()}
    result = entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,))
    assert result.reused and result.output == output
    assert result.record["identity"] == record["identity"]
    assert {p: p.stat().st_mtime_ns for p in output.iterdir()} == before  # nothing written
    assert entry.check_entry_record(output / entry.ENTRY_FILENAME) == record
    text = (output / entry.ENTRY_FILENAME).read_text(encoding="utf-8")
    assert json.loads(text) == record and text.endswith("}\n")


def _with_findings(run, output, change=None):
    """Compute ``output`` with the run's findings passed on; then ``change`` the run's record."""
    staging = entry.staging_folder(output)
    source = run.output / FINDINGS_FILENAME
    if source.is_file():
        (staging / FINDINGS_FILENAME).write_bytes(source.read_bytes())
    entry.write_entry_record(staging, _record(run, outputs=entry.output_files(staging)))
    assert entry.publish(staging, output)
    if change is not None:
        data = json.loads(source.read_text(encoding="utf-8"))
        change(data)
        source.write_text(json.dumps(data), encoding="utf-8")


def _reused_saying(run, output):
    """Reuse ``output``, which must stay byte for byte; return the warnings given."""
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in output.iterdir()}
    with warnings.catch_warnings(record=True) as given:
        warnings.simplefilter("default")
        for _ in range(2):  # said every time, not once per process
            result = entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,))
            assert result.reused
    assert {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in output.iterdir()} == before
    texts = [str(w.message) for w in given]
    assert texts[::2] == texts[1::2]
    return texts[::2]


def _another_problem(data):
    data["findings"].append(
        dict(code="new", title="New", conditions=None, masks=[], channels=[], images=[])
    )


def test_a_reused_output_with_an_older_list_of_problems_says_so(run, tmp_path):
    output = entry.default_output(run.output, "demo")
    _with_findings(run, output, _another_problem)
    assert _reused_saying(run, output) == [
        "The list of problems to solve first has changed since this output was measured; "
        "MorphoCoverage will show the older list. Measure into a new folder to pass the new one on."
    ]
    _with_findings(run, tmp_path / "new")  # measured again in a new folder: the new list
    assert _reused_saying(run, tmp_path / "new") == []


@pytest.mark.parametrize(
    "change",
    [
        lambda data: None,  # the same list, written with other spaces
        lambda data: data["not_checked"].append("A text, no problem."),
        lambda data: data.update(manifest_sha256="0" * 64),  # not this run's: not comparable
        lambda data: data.pop("findings"),
    ],
)
def test_a_reused_output_is_silent_without_another_list_of_problems(run, change):
    output = entry.default_output(run.output, "demo")
    _with_findings(run, output, change)
    assert _reused_saying(run, output) == []


@pytest.mark.parametrize("missing", ["run", "output"])
def test_a_reused_output_is_silent_when_a_list_is_missing(run, missing):
    output, source = entry.default_output(run.output, "demo"), run.output / FINDINGS_FILENAME
    findings = source.read_bytes()
    if missing == "output":  # an older output: made before the list was passed on
        source.unlink()
    _with_findings(run, output)
    source.unlink() if missing == "run" else source.write_bytes(findings)
    assert _reused_saying(run, output) == []


def test_an_output_of_no_run_folder_is_reused(run):
    # A brick that reads another brick's output names no run manifest in its run_folder part.
    output = entry.default_output(run.output, "demo")
    record = _record(run)
    record["run_folder"] = {"path": "features", "plane_histograms": {}}
    record["identity"] = entry.identity_digest(record)
    staging = entry.staging_folder(output)
    entry.write_entry_record(staging, record)
    assert entry.publish(staging, output)
    assert entry.reuse_or_refuse(output, record, supported_resolver_versions=(5,)).reused


def test_a_changed_setting_is_output_exists_naming_it(run):
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    with pytest.raises(EntryError) as raised:
        entry.reuse_or_refuse(output, _record(run, 64), supported_resolver_versions=(5,))
    assert raised.value.code == "ENTRY_OUTPUT_EXISTS"
    assert "settings.common.patch_size" in raised.value.subjects
    library = copy.deepcopy(BRICK)
    library["libraries"]["numpy"]["record_sha256"] = "2" * 64  # same version, another RECORD
    with pytest.raises(EntryError, match="brick.libraries.numpy.record_sha256"):
        entry.reuse_or_refuse(output, _record(run, brick=library), supported_resolver_versions=(5,))


def test_other_images_are_another_output(run):
    # ADR 0007 "The run record" and ADR 0002 AR12: the record holds the request's fov_scope.
    output = entry.default_output(run.output, "demo")
    _, record = _compute(run, output)
    keys = tuple(fov.key for fov in RunInputs.open(run.output).fovs())
    scope = record["resolver"]["fov_scope"]
    assert (scope["fov_subset"], scope["fovs"]) == ("all", sorted(list(key) for key in keys))
    some = _record(run, fov_subset=keys[:1])
    with pytest.raises(EntryError, match="resolver.fov_scope") as raised:
        entry.reuse_or_refuse(output, some, supported_resolver_versions=(5,))
    assert raised.value.code == "ENTRY_OUTPUT_EXISTS"
    assert "resolver.fov_scope.scope_digest" in raised.value.subjects
    asked = some["resolver"]["fov_scope"]
    assert str(raised.value) == (  # AR12 "Identity": both digests and both modes, in words
        f"ENTRY_OUTPUT_EXISTS: {output} already holds a demo output computed with other inputs: "
        f"resolver.fov_scope (that output was made from all {len(keys)} images; this request "
        f"covers 1 of {len(keys)} images; fov_subset all then explicit, scope_digest "
        f"{scope['scope_digest']} then {asked['scope_digest']}). {raised.value.fix}"
    )


def test_the_order_the_images_are_named_in_is_no_difference(run):
    # Spec ADR 0002 AR12: the same images in another order are the same scope, so the same output.
    output = entry.default_output(run.output, "demo")
    keys = tuple(fov.key for fov in RunInputs.open(run.output).fovs())[:3]
    _, record = _compute(run, output, fov_subset=keys)
    again = _record(run, fov_subset=keys[::-1])
    result = entry.reuse_or_refuse(output, again, supported_resolver_versions=(5,))
    assert result.reused and again["identity"] == record["identity"]
    named = [list(key) for key in keys]
    assert record["resolver"]["request"]["fov_subset"] == named  # recorded as given
    assert again["resolver"]["request"]["fov_subset"] == named[::-1]
    # Without a scope to cover it, the request's own list still counts.
    for part in (record, again):
        part["resolver"]["fov_scope"] = None
    assert entry.identity_digest(record) != entry.identity_digest(again)


def test_the_refusal_says_which_images_and_planes_each_output_covers(run):
    keys = tuple(fov.key for fov in RunInputs.open(run.output).fovs())
    total = len(keys)

    def shown(old, new):
        scopes = [_record(run, **asked)["resolver"]["fov_scope"] for asked in (old, new)]
        return errors.scope_shown(["resolver.fov_scope.fovs", "settings.a"], *scopes)

    first, *others = shown({"fov_subset": keys[:1]}, {"fov_subset": keys[1:2]})
    assert f"from 1 of {total} images; this request covers 1 of {total} images, not the" in first
    assert others == ["settings.a"]
    (first, _) = shown({}, {"fov_subset": keys})
    assert f"covers all {total} images, chosen another way; fov_subset all then explicit" in first
    (first, _) = shown({"z_indices": (0,)}, {})
    assert f"from all {total} images, Z 0; this request covers all {total} images; fov" in first
    assert errors.scope_shown(["resolver.fov_scope"], None, {}) == ["resolver.fov_scope"]
    other = ["resolver.resolver_version"]
    assert errors.scope_shown(other, {}, {}) == other


def test_another_thread_setting_is_recorded_but_reused(run):
    # ADR 0007 RE7 and E6, amended by owner decision 3 (1 December 2026): not identity.
    output = entry.default_output(run.output, "demo")
    _, record = _compute(run, output)
    threads = copy.deepcopy(BRICK)
    threads["threads"] = {"environment": {"OMP_NUM_THREADS": "3"}}
    again = _record(run, brick=threads)
    assert again["brick"]["threads"] == threads["threads"]  # recorded
    assert again["identity"] == record["identity"]
    result = entry.reuse_or_refuse(output, again, supported_resolver_versions=(5,))
    assert result.reused


@pytest.mark.parametrize("damage", ["changed", "extra", "link", "no_record", "bad_record"])
def test_a_damaged_output_is_incomplete_and_kept(run, damage):
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    table, record = output / "table.csv", output / entry.ENTRY_FILENAME
    if damage == "changed":
        table.write_text("a,b\n1,3\n", encoding="utf-8")
    elif damage == "extra":
        (output / "notes.txt").write_text("x", encoding="utf-8")
    elif damage == "link":
        if sys.platform == "win32":
            pytest.skip("symbolic links need privileges on Windows")
        os.symlink(table, output / "again.csv")
    elif damage == "no_record":
        record.unlink()
    else:
        record.write_text(record.read_text(encoding="utf-8").replace("128", "64"), "utf-8")
    with pytest.raises(EntryError) as raised:
        entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,))
    assert raised.value.code == "ENTRY_OUTPUT_INCOMPLETE"
    assert output.exists()  # never deleted


def test_uncertain_identities_are_refused(run):
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    editable = dict(BRICK, uncertain="demo: editable install")
    with pytest.raises(EntryError, match="Install a released demo") as raised:
        entry.reuse_or_refuse(
            output, _record(run, brick=editable), supported_resolver_versions=(5,)
        )
    assert raised.value.code == "ENTRY_IDENTITY_UNCERTAIN"
    data = json.loads((output / entry.ENTRY_FILENAME).read_text(encoding="utf-8"))
    data["entry_version"] = 9
    (output / entry.ENTRY_FILENAME).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(EntryError, match="entry version 9") as raised:
        entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,))
    assert raised.value.code == "ENTRY_IDENTITY_UNCERTAIN"


def test_a_first_run_under_an_uncertain_identity_is_published_and_never_reused(run):
    output = entry.default_output(run.output, "demo")
    editable = dict(BRICK, uncertain="demo: editable install")
    with pytest.warns(entry.EntryIdentityWarning, match="will never be reused") as caught:
        published, record = _compute(run, output, brick=editable)
    assert len(caught) == 1 and "(demo: editable install)" in str(caught[0].message)
    assert "Install a released demo" in str(caught[0].message)
    assert published and record["brick"]["uncertain"] == "demo: editable install"
    with pytest.raises(EntryError, match="computed under an uncertain identity"):
        entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,))


def test_no_warning_when_the_record_is_not_written(run, tmp_path):
    editable = dict(BRICK, uncertain="demo: editable install")
    record = _record(run, brick=editable)
    folder = tmp_path / "out"
    folder.mkdir()
    (folder / entry.ENTRY_FILENAME).write_text("{}", encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error", entry.EntryIdentityWarning)
        with pytest.raises(FileExistsError):
            entry.write_entry_record(folder, record)


def test_a_certain_first_run_warns_nothing(run):
    with warnings.catch_warnings():
        warnings.simplefilter("error", entry.EntryIdentityWarning)
        _compute(run, entry.default_output(run.output, "demo"))


def test_an_uncertain_library_is_named_on_first_write_and_in_the_refusal(run):
    """A released brick with one library installed without RECORD: the fix names the library."""
    libraries = dict(
        BRICK["libraries"],
        eggy={
            "version": "2.0",
            "vcs_commit": None,
            "record_sha256": None,
            "uncertain": "RECORD missing",
        },
    )
    brick = dict(BRICK, libraries=libraries, uncertain="eggy: RECORD missing")
    output = entry.default_output(run.output, "demo")
    with pytest.warns(entry.EntryIdentityWarning) as caught:
        _compute(run, output, brick=brick)
    message = str(caught[0].message)
    assert "Reinstall eggy with pip" in message and "Install a released demo" not in message
    assert entry.identity_warning(_record(run, brick=brick), output).startswith(
        f"The output {output} is written, but its code identity is uncertain"
    )
    with pytest.raises(EntryError) as raised:
        entry.reuse_or_refuse(output, _record(run, brick=brick), supported_resolver_versions=(5,))
    assert raised.value.code == "ENTRY_IDENTITY_UNCERTAIN"
    assert "(eggy: RECORD missing)" in raised.value.message
    assert raised.value.fix.startswith("The library eggy 2.0 is installed without a RECORD file")
    assert "demo itself needs no change" in raised.value.fix


def test_an_unsupported_resolver_version_is_refused(run):
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    with pytest.raises(ResolverVersionError):
        entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(4,))


@pytest.mark.parametrize(("made_with", "word"), [(4, "an earlier"), (6, "a later")])
def test_an_output_of_another_version_is_named_not_the_installation(run, made_with, word):
    """#841: the text sent the user to the installation, although only the folder is old."""
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    path = output / entry.ENTRY_FILENAME
    record = json.loads(path.read_text("utf-8"))
    record["resolver"]["resolver_version"] = made_with
    record["identity"] = entry.identity_digest(record)
    path.write_text(json.dumps(record), "utf-8")
    with pytest.raises(ResolverVersionError) as raised:
        entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,))
    said = str(raised.value)
    assert said.startswith("RESOLVER_VERSION_UNSUPPORTED: the output folder")
    assert str(output) in said and f"made with {word} version" in said
    assert "another --output" in said and "Install the" not in said
    assert (raised.value.found, raised.value.supported) == (made_with, (5,))


def test_an_unsupported_installed_resolver_keeps_its_text(run):
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    with pytest.raises(ResolverVersionError, match="the installed morphobricks-preprocessing"):
        entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(6,))


def test_a_moved_experiment_is_reused_only_when_content_verified(run, tmp_path, monkeypatch):
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    moved = run.experiment.rename(tmp_path / "elsewhere")
    # The run verified content: a moved folder with equal content is reused (E6).
    reused = entry.reuse_or_refuse(
        output, _record(run, experiment=moved), supported_resolver_versions=(5,)
    )
    assert reused.reused
    # Known by fingerprint only: never reused from another location.
    plain = entry.source_part

    def fingerprints(inputs, images, masks=()):
        found = plain(inputs, images, masks)
        return {**found, "images": dict.fromkeys(found["images"], entry.FINGERPRINT_ONLY)}

    monkeypatch.setattr(entry, "source_part", fingerprints)
    with pytest.raises(EntryError, match="was not content-verified") as raised:
        entry.reuse_or_refuse(
            output, _record(run, experiment=moved), supported_resolver_versions=(5,)
        )
    assert raised.value.code == "ENTRY_IDENTITY_UNCERTAIN"


def test_of_two_publications_exactly_one_wins(run):
    output = entry.default_output(run.output, "demo")
    first, _ = _compute(run, output)
    second, _ = _compute(run, output)
    assert (first, second) == (True, False)
    assert not list(output.parent.glob(".output__demo.staging-*"))  # the loser's removed
    assert entry.reuse_or_refuse(output, _record(run), supported_resolver_versions=(5,)).reused


def test_the_output_place_is_checked(run, tmp_path):
    with pytest.raises(EntryError, match="inside the run folder"):
        entry.check_output_place(run.output / "x", run.output)
    with pytest.raises(EntryError, match="inside the experiment folder"):
        entry.check_output_place(run.experiment / "x", run.output, run.experiment)
    output = entry.default_output(run.output, "demo")
    _compute(run, output)
    with pytest.raises(EntryError, match="inside another entry output"):
        entry.check_output_place(output / "nested", run.output)
    a_file = tmp_path / "file"
    a_file.write_text("x", encoding="utf-8")
    with pytest.raises(EntryError, match="ENTRY_OUTPUT_PLACE: .* is inside a file"):
        entry.check_output_place(a_file, run.output)


def test_a_record_is_checked_strictly(run, tmp_path):
    record = _record(run)
    path = tmp_path / entry.ENTRY_FILENAME
    path.write_text('{"entry_version": 1, "entry_version": 1}', encoding="utf-8")
    with pytest.raises(entry.EntryRecordError, match="twice"):
        entry.check_entry_record(path)
    path.write_text(json.dumps(dict(record, identity="0" * 64)), encoding="utf-8")
    with pytest.raises(entry.EntryRecordError, match="not the digest"):
        entry.check_entry_record(path)
    path.write_text(json.dumps(dict(record, extra=1)), encoding="utf-8")
    with pytest.raises(entry.EntryRecordError, match="keys"):
        entry.check_entry_record(path)
    with pytest.raises(FileExistsError):
        entry.write_entry_record(tmp_path, record)  # never replaces a record


def test_a_record_on_a_feature_output_has_an_empty_histogram_part(run, tmp_path):
    """An entry on a feature output (ADR 0007 E8, MorphoCoverage) reads no histogram table: it
    records ``run_folder.plane_histograms`` as ``{}``, and the checker accepts that (owner
    decision of 2 December 2026). The key itself stays required."""
    record = _record(run)
    run_folder = dict(record["run_folder"], plane_histograms={})
    empty = entry.build_record(
        **{k: record[k] for k in ("brick", "source", "resolver", "outputs", "locations")},
        run_folder=run_folder,
        settings=record["settings"],
    )
    entry.write_entry_record(tmp_path, empty)
    assert (
        entry.check_entry_record(tmp_path / entry.ENTRY_FILENAME)["run_folder"]["plane_histograms"]
        == {}
    )
    missing = dict(
        empty, run_folder={k: v for k, v in run_folder.items() if k != "plane_histograms"}
    )
    path = tmp_path / "missing.json"
    path.write_text(json.dumps(missing), encoding="utf-8")
    with pytest.raises(entry.EntryRecordError, match="incomplete"):
        entry.check_entry_record(path)


def test_the_brick_identity_names_its_code_and_libraries(tmp_path, monkeypatch):
    install(tmp_path / "site")
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    identity = entry.brick_identity("fakepkg", "fake", libraries=["numpy", "not-installed-lib"])
    assert identity["uncertain"] is None and identity["code"]["verified"] is True
    assert identity["libraries"]["not-installed-lib"] == {"absent": True}
    assert len(identity["libraries"]["numpy"]["record_sha256"]) == 64


def test_this_checkouts_editable_install_is_uncertain():
    found = entry.brick_identity("morphobricks-preprocessing", "preprocessing")
    if found["code"]["verified"]:
        pytest.skip("installed as a released wheel here")
    assert found["uncertain"].startswith("morphobricks-preprocessing: ")


def test_a_refusal_is_one_json_object():
    error = EntryError("ENTRY_OUTPUT_INCOMPLETE", "ENTRY_OUTPUT_INCOMPLETE: x", "fix", ["/o"])
    assert json.loads(entry.entry_error_json(error)) == {
        "code": "ENTRY_OUTPUT_INCOMPLETE",
        "message": "ENTRY_OUTPUT_INCOMPLETE: x",
        "fix": "fix",
        "subjects": ["/o"],
    }


def test_the_sources_fitted_and_off_are_recorded_and_accepted(run, tmp_path):
    """ADR 0007 A2 and A5 (#663): a brick records a fitted value and a left-out setting itself;
    both sources are in ``SOURCES``, the record check accepts them and they are in the identity."""
    assert (entry_settings.FITTED, entry_settings.OFF) == ("fitted", "off")
    assert {"fitted", "off"} <= set(entry_settings.SOURCES)
    record = _record(run)
    settings = dict(
        record["settings"],
        **{
            "common.patch_size_fitted": {
                "value": 96,
                "source": entry_settings.FITTED,
                "affects_values": True,
            },
            "common.features": {
                "value": None,
                "source": entry_settings.OFF,
                "affects_values": True,
            },
        },
    )
    fitted = entry.build_record(
        **{k: record[k] for k in ("brick", "run_folder", "source", "resolver", "outputs")},
        locations=record["locations"],
        settings=settings,
    )
    entry.write_entry_record(tmp_path, fitted)
    checked = entry.check_entry_record(tmp_path / entry.ENTRY_FILENAME)
    assert checked["settings"]["common.patch_size_fitted"]["source"] == "fitted"
    assert checked["settings"]["common.features"] == {
        "value": None,
        "source": "off",
        "affects_values": True,
    }
    assert checked["identity"] != record["identity"]  # both are in the identity
